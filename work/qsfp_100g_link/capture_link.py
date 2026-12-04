"""Capture the QSFP A 100G link status frame from COM12 / COM21.

Frame (15 bytes, 9600 8N1):
    A5 5A 4C 31 | status | err | fcs | code | ber | heartbeat[31:0] | 5A A5
status bits:
    0 tx_done, 1 tx_busy, 2 rx_gt_locked, 3 rx_aligned,
    4 rx_done, 5 rx_data_fail, 6 rx_busy, 7 stat_reg_compare
"""
import argparse
import sys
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


def show(port, frame):
    status = frame[4]
    err, fcs, code, ber = frame[5], frame[6], frame[7], frame[8]
    hb = int.from_bytes(frame[9:13], "big")
    bits = " ".join(n for b, n in enumerate(NAMES) if status >> b & 1)
    print(f"{port} status=0x{status:02X} [{bits or '-'}] err={err} fcs={fcs} code={code} ber={ber} heartbeat={hb}")


def capture(port, seconds, raw=False):
    ser = serial.Serial(port, 9600, timeout=0.2)
    buf = b""
    end = time.time() + seconds
    try:
        while time.time() < end:
            chunk = ser.read(256)
            if not chunk:
                continue
            if raw:
                sys.stdout.write(chunk.hex(" ") + "\n")
                continue
            buf += chunk
            frames, buf = parse(buf)
            for f in frames:
                show(port, f)
    finally:
        ser.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("ports", nargs="+", help="COM12 COM21 ...")
    ap.add_argument("--seconds", type=float, default=5.0)
    ap.add_argument("--raw", action="store_true")
    a = ap.parse_args()
    capture(a.ports[0], a.seconds, a.raw)
    for p in a.ports[1:]:
        capture(p, a.seconds, a.raw)


if __name__ == "__main__":
    main()
