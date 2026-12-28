"""Does the FPGA answer READ_REG at all, or does the FX2 just echo its scratch buffer?

The FX2 firmware uses one RAM buffer (0xE000) for READ_MEM, READ_REG and WRITE_REG
(re/fx2_code.asm: 0B26, 0C52, 0CBB). If I2C address 0x70 does not ACK, READ_REG returns
whatever the previous command left there.

Safe: the EEPROM is only read (cmd 5, never cmd 6). Only the volatile key register 16 is written.
"""
import struct

import libusb_package
import usb.core
import usb.util

EP_CMD, EP_DATA, EP_REPLY = 0x04, 0x86, 0x88

dev = usb.core.find(idVendor=0x2961, idProduct=0x66B0,
                    backend=libusb_package.get_libusb1_backend())
if dev is None:
    raise SystemExit("SLA5032 not found")
usb.util.claim_interface(dev, 0)


def cmd(*b):
    assert dev.write(EP_CMD, bytes(b), timeout=2000) == len(b)


def reply():
    return bytes(dev.read(EP_REPLY, 512, timeout=2000))


def read_reg(reg, n=4):
    cmd(3, reg * 4, n)
    return reply()


def write_reg(reg, val):
    cmd(4, reg * 4, 4, *struct.pack(">I", val))


def read_mem(addr, n):
    cmd(5, addr >> 8, addr & 0xFF, n)
    return reply()


try:
    print("=== 1. Stale replies queued before we send anything ===")
    stale = 0
    while stale < 8:
        try:
            print(f"  stale EP8: {bytes(dev.read(EP_REPLY, 512, timeout=300)).hex(' ')}")
            stale += 1
        except usb.core.USBError:
            break
    print(f"  -> {stale} stale packet(s)")

    print("=== 2. reg2 before anything else touches the buffer ===")
    print(f"  reg2 = {read_reg(2).hex(' ')}   8 bytes: {read_reg(2, 8).hex(' ')}")

    print("=== 3. EEPROM read ===")
    print(f"  mem[0000] = {read_mem(0x0000, 8).hex(' ')}   (expect c2 61 29 a0 66 00 00 04)")
    print(f"  mem[0FA0] = {read_mem(0x0FA0, 8).hex(' ')}   (key area)")

    print("=== 4. Echo test: EEPROM read, then registers ===")
    echoes = total = 0
    for addr in (0x0000, 0x0010, 0x0123, 0x0A00):
        m = read_mem(addr, 4)
        regs = {r: read_reg(r) for r in (2, 1, 0, 5)}
        total += len(regs)
        echoes += sum(v == m for v in regs.values())
        print(f"  mem[{addr:04X}] = {m.hex()}  ->  " + "  ".join(f"reg{r}={v.hex()}" for r, v in regs.items()))

    print("=== 5. Echo test: write reg16, then read reg2 ===")
    for val in (0x12345678, 0xCAFEBABE):
        write_reg(16, val)
        r = read_reg(2)
        total += 1
        echoes += r == struct.pack(">I", val)
        print(f"  wrote reg16={val:08x}  ->  reg2={r.hex()}")

    print(f"\nRESULT: {echoes}/{total} register reads are just an echo of the buffer")
finally:
    usb.util.release_interface(dev, 0)
    usb.util.dispose_resources(dev)
