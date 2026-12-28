"""SLA5032 FPGA unlock test: mirrors libsigrok sysclk-sla5032, but lets us choose the key.

Usage: python sla5032_keytest.py <bitstream.bit> [dump]
Only volatile FPGA registers are written; EEPROM is only read.
"""
import struct
import sys

import usb.backend.libusb0
import usb.core

VID, PID = 0x2961, 0x66B0
EP_CMD, EP_REPLY = 0x04, 0x88
KNOWN_KEY = (0x641381F6, 0x00000000)

be = usb.backend.libusb0.get_backend()
dev = usb.core.find(idVendor=VID, idProduct=PID, backend=be)
if dev is None:
    sys.exit("SLA5032 (2961:66b0) not found")
dev.set_configuration(1)
usb.util.claim_interface(dev, 0)


def cmd(pkt):
    n = dev.write(EP_CMD, bytes(pkt), timeout=5000)
    assert n == len(pkt), n


def read_reg(reg):
    cmd([3, reg * 4, 4])
    return struct.unpack(">I", bytes(dev.read(EP_REPLY, 4, timeout=5000)))[0]


def write_reg(reg, val):
    cmd([4, reg * 4, 4] + list(struct.pack(">I", val)))


def read_mem(addr, n):
    cmd([5, (addr >> 8) & 0xFF, addr & 0xFF, n])
    return bytes(dev.read(EP_REPLY, n, timeout=5000))


def load_bitstream(path):
    raw = open(path, "rb").read()
    assert struct.unpack(">I", raw[0x69:0x6D])[0] == 0xAA995566, "bad sync word"
    return b"\xff" * 0x100 + raw[0x69:]


print(f"reg2 before: {read_reg(2):08X}")

if "dump" in sys.argv:
    print("EEPROM scan 0x0000-0x1FFF (non-FF 8-byte rows):")
    for a in range(0, 0x2000, 64):
        blk = read_mem(a, 64)
        for o in range(0, 64, 8):
            row = blk[o:o + 8]
            if row != b"\xff" * 8:
                print(f"  {a + o:04X}: {row.hex(' ')}")

eep = read_mem(4000, 8)
print(f"EEPROM key @4000: {eep.hex(' ')}  (LE k0={struct.unpack('<I', eep[:4])[0]:08X})")

stream = load_bitstream(sys.argv[1])
cmd([1])
for i in range(0, len(stream), 250):
    chunk = stream[i:i + 250]
    cmd([2, len(chunk)] + list(chunk))
print(f"bitstream sent ({len(stream)} bytes)")

for name, (k0, k1) in [("eeprom", struct.unpack("<II", eep)), ("known", KNOWN_KEY)]:
    write_reg(16, k0)
    write_reg(17, k1)
    r2 = read_reg(2)
    ok = (r2 & 0xFFFFFFF1) == 0xA5A5A5A1
    print(f"key {name:6s} k0={k0:08X} k1={k1:08X} -> reg2={r2:08X}  {'CONFIGURED' if ok else 'not configured'}")
    if ok:
        break

write_reg(14, 0)
print(f"reg2 final: {read_reg(2):08X}")
usb.util.release_interface(dev, 0)
