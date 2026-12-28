"""Load the read-only I2C scanner into SLA5032 FX2 RAM and scan the I2C bus.

Temporary: only FX2 RAM is written (vendor request 0xA0, built into the FX2
silicon). Unplug/replug the analyzer to get the original firmware back.
"""
import sys
import time
from pathlib import Path

import usb.backend.libusb0
import usb.core
import usb.util

VID, PID = 0x2961, 0x66B0
OUT = 0x40  # vendor, host-to-device
IN = 0xC0   # vendor, device-to-host

fw = (Path(__file__).parent / "i2cscan.bin").read_bytes()
dev = usb.core.find(idVendor=VID, idProduct=PID, backend=usb.backend.libusb0.get_backend())
if dev is None:
    sys.exit("SLA5032 (2961:66b0) not found")

try:
    print("ping:", bytes(dev.ctrl_transfer(IN, 0xB2, 0, 0, 4, timeout=200)))
    print("scanner already running")
except usb.core.USBError:
    print(f"loading {len(fw)} bytes into FX2 RAM ...")
    dev.ctrl_transfer(OUT, 0xA0, 0xE600, 0, b"\x01")      # CPUCS: hold 8051 in reset
    for a in range(0, len(fw), 64):
        dev.ctrl_transfer(OUT, 0xA0, a, 0, fw[a:a + 64])
    dev.ctrl_transfer(OUT, 0xA0, 0xE600, 0, b"\x00")      # release reset
    usb.util.dispose_resources(dev)
    print("waiting for re-enumeration ...")
    time.sleep(4)
    dev = None
    for _ in range(20):
        dev = usb.core.find(idVendor=VID, idProduct=PID, backend=usb.backend.libusb0.get_backend())
        if dev is not None:
            break
        time.sleep(0.5)
    if dev is None:
        sys.exit("device did not come back - unplug/replug to restore")
    print("ping:", bytes(dev.ctrl_transfer(IN, 0xB2, 0, 0, 4, timeout=1000)))

ports = bytes(dev.ctrl_transfer(IN, 0xB3, 0, 0, 10))
print("IOA-IOE:", ports[:5].hex(" "), " OEA-OEE:", ports[5:].hex(" "))

scan = bytes(dev.ctrl_transfer(IN, 0xB0, 0, 0, 128, timeout=5000))
found = [a for a in range(128) if scan[a]]
print("I2C devices (7-bit):", ", ".join(f"0x{a:02X}" for a in found) or "none")

for a in found:
    try:
        data = bytes(dev.ctrl_transfer(IN, 0xB1, a, 0, 16, timeout=2000))
        print(f"  read 0x{a:02X}: {data.hex(' ')}")
    except usb.core.USBError as e:
        print(f"  read 0x{a:02X}: error {e}")
