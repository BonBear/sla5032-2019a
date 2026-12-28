"""Unpack an FX2 'C2' EEPROM image into a flat 8051 code image."""
import struct, sys
img = open(sys.argv[1], "rb").read()
assert img[0] == 0xC2, hex(img[0])
vid, pid, did = struct.unpack_from("<HHH", img, 1)
print(f"C2 boot: VID {vid:04X} PID {pid:04X} DID {did:04X} cfg {img[7]:02X}")
code = bytearray(b"\xff" * 0x4000)
off = 8
while True:
    ln, addr = struct.unpack_from(">HH", img, off)
    last, ln = ln & 0x8000, ln & 0x3FF
    data = img[off + 4: off + 4 + ln]
    print(f"record @{off:04X}: addr {addr:04X} len {ln}{' LAST' if last else ''} {data[:8].hex(' ')}")
    off += 4 + ln
    if last: break
    code[addr:addr + ln] = data
end = max(i for i, b in enumerate(code) if b != 0xFF) + 1
open(sys.argv[2], "wb").write(code[:end])
print(f"code image: {end} bytes -> {sys.argv[2]}")
