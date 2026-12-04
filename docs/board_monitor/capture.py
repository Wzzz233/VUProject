import serial, struct, sys, time

SYNC = b"\xa5\x5a\x4d\x31"
END = b"\x5a\xa5"
LEN = 533
PORT = sys.argv[1] if len(sys.argv) > 1 else "COM12"

def parse(b):
    h26, y8, y5 = struct.unpack(">III", b[4:16])
    return dict(h26=h26, y8=y8, y5=y5, btn=b[16], flags=b[17], idle=b[18],
                a=bytes(b[19:275]), b=bytes(b[275:531]))

def ascii_field(x):
    s = bytes(c for c in x if 32 <= c < 127).decode(errors="replace").strip()
    return s or "-"

def show(name, e):
    ident = e[0]
    tag = " (QSFP)" if ident in (0x0C, 0x0D) else ""
    print(f"\n[{name}] identifier=0x{ident:02x}{tag}")
    print(f"  vendor={ascii_field(e[148:164])!r}")
    print(f"  part  ={ascii_field(e[168:184])!r}")
    print(f"  rev   ={ascii_field(e[184:186])!r}")
    print(f"  serial={ascii_field(e[196:212])!r}")
    print(f"  date  ={ascii_field(e[212:228])!r}")
    # SFF-8636 page 00h, byte 195 "Options": this is the only bit that decides
    # whether the PAM4 monitoring pages are worth chasing on this part.
    opt = e[195]
    print(f"  Options[195]=0x{opt:02x}  pages 20h/21h supported={opt & 1}")
    if not (opt & 1):
        print("    -> 0b: module does NOT implement pages 20h/21h;")
        print("       no pre-FEC BER telemetry is available from this part.")
    print(f"  Extended Spec Compliance[192]=0x{e[192]:02x}"
          f"  (byte192/116 pair identifies 100GBASE-DR family)")
    print(f"  Spec Compliance[131..138]={e[131:139].hex()}")
    print("  bytes 128..227:")
    for off in range(128, 228, 16):
        row = e[off:off+16]
        print(f"   {off:3d}: " + " ".join(f"{x:02x}" for x in row) + "  " + ascii_field(row))

def main():
    ser = serial.Serial(PORT, 9600, timeout=0.5)
    buf = bytearray()
    deadline = time.time() + 12
    frames = []
    while time.time() < deadline:
        buf += ser.read(1024)
        while True:
            i = buf.find(SYNC)
            if i < 0 or len(buf) - i < LEN:
                break
            f = bytes(buf[i:i+LEN])
            if f[-2:] == END:
                frames.append(parse(f))
                del buf[:i+LEN]
            else:
                del buf[:i+1]
    ser.close()
    print(f"frames={len(frames)}")
    if not frames:
        print("NO FRAME: raw head =", bytes(buf[:64]).hex())
        return
    f = frames[-1]
    print(f"H26={f['h26']} Hz  Y8={f['y8']} Hz  Y5={f['y5']} Hz")
    print(f"BTN={f['btn']}  FLAGS=0x{f['flags']:02x}  IDLE=0x{f['idle']:02x}")
    fl = f['flags']
    print(f"  A present={fl & 1} A NACK={(fl>>1)&1}  B present={(fl>>2)&1} B NACK={(fl>>3)&1}")
    il = f['idle']
    print(f"  idle before I2C: A_SDA={(il>>0)&1} A_SCL={(il>>1)&1} B_SDA={(il>>2)&1} B_SCL={(il>>3)&1}")
    show("QSFP A", f['a'])
    show("QSFP B", f['b'])

main()
