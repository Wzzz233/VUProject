"""Long-soak capture and summary for the QSFP A 100G link.

Frame: A5 5A 4C 31 | status | err | fcs | code | ber | heartbeat[31:0] | 5A A5
status bits: 0 tx_done, 1 tx_busy, 2 rx_gt_locked, 3 rx_aligned,
             4 rx_done, 5 rx_data_fail, 6 rx_busy, 7 stat_reg_compare
"""
import argparse
import json
import time

import serial

HEADER = b"\xA5\x5A\x4C\x31"
TRAILER = b"\x5A\xA5"
NAMES = [
    "tx_done", "tx_busy", "rx_gt_locked", "rx_aligned",
    "rx_done", "rx_data_fail", "rx_busy", "stat_reg_compare",
]


def parse(buf):
    frames = []
    while True:
        i = buf.find(HEADER)
        if i < 0:
            return frames, buf[-3:]
        buf = buf[i:]
        if len(buf) < 15:
            return frames, buf
        if buf[13:15] == TRAILER:
            frames.append(buf[:15])
            buf = buf[15:]
        else:
            buf = buf[1:]


def run_port(port, seconds):
    ser = serial.Serial(port, 9600, timeout=0.2)
    buf = b""
    frames = []
    end = time.time() + seconds
    try:
        while time.time() < end:
            buf += ser.read(256)
            got, buf = parse(buf)
            frames.extend(got)
    finally:
        ser.close()

    if len(frames) < 2:
        return {"port": port, "frames": len(frames), "error": "no_frames"}

    err_total = 0
    fcs_total = 0
    code_total = 0
    ber_total = 0
    prev = None
    prev_f = prev_c = prev_b = None
    aligned_all = True
    locked_all = True
    hb0 = int.from_bytes(frames[0][9:13], "big")
    hb1 = hb0
    for f in frames:
        e, fe, ce, be = f[5], f[6], f[7], f[8]
        if prev is not None:
            err_total  += (e - prev) & 0xFF
            fcs_total  += (fe - prev_f) & 0xFF
            code_total += (ce - prev_c) & 0xFF
            ber_total  += (be - prev_b) & 0xFF
        prev, prev_f, prev_c, prev_b = e, fe, ce, be
        st = f[4]
        aligned_all &= bool(st & (1 << 3))
        locked_all &= bool(st & (1 << 2))
        hb1 = int.from_bytes(f[9:13], "big")

    elapsed = (hb1 - hb0) * 0.2
    if elapsed <= 0:
        elapsed = seconds
    return {
        "port": port,
        "frames": len(frames),
        "elapsed_s": round(elapsed, 3),
        "rx_gt_locked_always": locked_all,
        "rx_aligned_always": aligned_all,
        "err_events_total": err_total,
        "err_events_per_s": round(err_total / elapsed, 2),
        "fcs_events_total": fcs_total,
        "fcs_events_per_s": round(fcs_total / elapsed, 2),
        "code_events_total": code_total,
        "code_events_per_s": round(code_total / elapsed, 2),
        "ber_events_total": ber_total,
        "ber_events_per_s": round(ber_total / elapsed, 2),
        "status_last": f"0x{frames[-1][4]:02X}",
        "bits_last": [n for b, n in enumerate(NAMES) if frames[-1][4] >> b & 1],
        "ber_bound": (1.0 / (100e9 * elapsed)) if err_total == 0 else None,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("ports", nargs="+")
    ap.add_argument("--seconds", type=float, default=60.0)
    ap.add_argument("--json", default=None)
    a = ap.parse_args()
    out = [run_port(p, a.seconds) for p in a.ports]
    for r in out:
        print(json.dumps(r, ensure_ascii=False))
    if a.json:
        with open(a.json, "w", encoding="utf-8") as fh:
            json.dump(out, fh, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()
