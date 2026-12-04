import argparse
import time

import serial


SYNC = bytes.fromhex('a5 5a 44 33')
END = bytes.fromhex('5a a5')
FRAME_SIZE = 533


def read_frame(source, seconds):
    buffer = bytearray()
    latest = None
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        buffer.extend(source.read(512))
        while (offset := buffer.find(SYNC)) >= 0 and len(buffer) - offset >= FRAME_SIZE:
            frame = buffer[offset:offset + FRAME_SIZE]
            if frame[-2:] != END:
                del buffer[:offset + 1]
                continue
            latest = bytes(frame)
            del buffer[:offset + FRAME_SIZE]
    return latest


def describe_port(name, early, late, present, done, nack, bus_fault, data):
    def levels(bits):
        return f'SCL={(bits >> 1) & 1}, SDA={bits & 1}'

    print(f'{name}: present={present}; 10.5 ms: {levels(early)}; 2.5 s: {levels(late)}')
    if not present:
        print('  No module detected; EEPROM result not used.')
    elif not done:
        print('  No completed transaction. Keep the module fitted and reconfigure the diagnostic bitstream.')
    elif bus_fault:
        if late != 3:
            print('  BUS FAULT: SCL or SDA low before START; no EEPROM read.')
        else:
            print('  BUS FAULT: SCL did not rise after release; discard EEPROM data.')
    elif nack:
        print('  NACK: clock observed high during ACK, but the module did not acknowledge.')
    elif data[0] not in (0x0C, 0x0D, 0x11):
        print(f'  Unrecognized QSFP identifier: 0x{data[0]:02X}. Verify EEPROM content.')
    elif not (data[2] & 0x04) and data[127] != 0:
        print(f'  Page select is 0x{data[127]:02X}. Upper page 00h identification was not decoded.')
    else:
        vendor = data[148:164].decode('ascii', errors='backslashreplace').strip(' \x00')
        part = data[168:184].decode('ascii', errors='backslashreplace').strip(' \x00')
        base_ok = (sum(data[128:191]) & 0xFF) == data[191]
        ext_ok = (sum(data[192:223]) & 0xFF) == data[223]
        print(f'  EEPROM: identifier=0x{data[0]:02X}; vendor={vendor!r}; part={part!r}')
        print(f'  First 12 bytes: {data[:12].hex(" ").upper()}')
        print(f'  Upper first 12 bytes: {data[128:140].hex(" ").upper()}')
        print(f'  CC_BASE={"PASS" if base_ok else "FAIL"}; CC_EXT={"PASS" if ext_ok else "FAIL"}')


def main():
    parser = argparse.ArgumentParser(description='Read the QSFP I2C diagnostic stream.')
    parser.add_argument('port', nargs='?', default='COM12')
    args = parser.parse_args()
    source = serial.Serial(baudrate=9600, timeout=0.25)
    source.port = args.port
    source.dtr = False
    source.rts = False
    try:
        with source:
            frame = read_frame(source, seconds=5)
    except serial.SerialException as error:
        parser.exit(1, f'{error}\n')
    if frame is None:
        parser.exit(1, 'No diagnostic frame. Check the selected COM port and loaded bitstream.\n')
    flags, sample = frame[17:19]
    print(f'FLAGS=0x{flags:02X}; IDLE=0x{sample:02X}')
    for name, bit, offset, fault, start in [('A', 0, 4, 6, 19), ('B', 2, 5, 7, 275)]:
        describe_port(name, (sample >> bit) & 3, (sample >> (bit + 4)) & 3,
                      (flags >> bit) & 1, (flags >> offset) & 1,
                      (flags >> (bit + 1)) & 1, (flags >> fault) & 1,
                      frame[start:start + 256])


if __name__ == '__main__':
    main()
