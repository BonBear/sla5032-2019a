"""Read-only diagnostic: does the FX2 core answer 0xA0 RAM reads on this unit?

Run right after plugging the analyzer in (original firmware running).
Reads FX2 RAM 0x0000.. and compares it with the code unpacked from the EEPROM
backup. Writes nothing.
"""
import sys
from pathlib import Path

import usb.backend.libusb0
import usb.core

code = (Path(__file__).parent.parent / "fx2_code.bin").read_bytes()
dev = usb.core.find(idVendor=0x2961, idProduct=0x66B0, backend=usb.backend.libusb0.get_backend())
if dev is None:
    sys.exit("SLA5032 not found")

for addr in (0x0000, 0x0040, 0x0400):
    try:
        ram = bytes(dev.ctrl_transfer(0xC0, 0xA0, addr, 0, 16, timeout=1000))
        exp = code[addr:addr + 16]
        print(f"RAM {addr:04X}: {ram.hex(' ')}  {'== EEPROM code' if ram == exp else '!= ' + exp.hex(' ')}")
    except usb.core.USBError as e:
        print(f"RAM {addr:04X}: error {e}")
