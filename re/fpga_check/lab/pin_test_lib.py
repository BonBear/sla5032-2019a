"""Shared helpers: run lab.bin in FX2 RAM and put the original firmware back afterwards."""
import sys
import time
from pathlib import Path

import usb.core
import usb.util

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from sla import SLA  # noqa: E402

ORIG = (HERE.parent.parent / "fx2_code.bin").read_bytes()
LAB = (HERE / "lab.bin").read_bytes()


def rd(d, a, n):
    return b"".join(bytes(d.ctrl_transfer(0xC0, 0xA0, a + o, 0, min(64, n - o), 1000)) for o in range(0, n, 64))


def load(d, code):
    d.ctrl_transfer(0x40, 0xA0, 0xE600, 0, b"\x01", 1000)
    for o in range(0, len(code), 64):
        d.ctrl_transfer(0x40, 0xA0, o, 0, code[o:o + 64], 1000)
    if rd(d, 0, len(code)) != code:
        sys.exit("RAM read-back differs - stopping. Unplug and replug the analyzer.")
    d.ctrl_transfer(0x40, 0xA0, 0xE600, 0, b"\x00", 1000)


def ask(d, *b):
    d.write(0x04, bytes(b), timeout=5000)
    r = bytes(d.read(0x88, 512, timeout=5000))
    assert r[0] == 0xA5 and r[1] == b[0], r[:16].hex(" ")
    return r[2:]


def shift(d, data):
    data = b"\xff" * 64 + data
    for i in range(0, len(data), 500):
        d.write(0x04, b"D" + data[i:i + 500], timeout=5000)
    ask(d, ord("K"), 0x40, 0x00)


def start():
    s = SLA()
    load(s.d, LAB)
    time.sleep(0.2)
    return s


def finish(s):
    load(s.d, ORIG)
    usb.util.dispose_resources(s.d)
    time.sleep(3)
    for _ in range(10):
        try:
            s = SLA()
            print("\noriginal firmware back, EEPROM[0] =", s.mem(0, 4).hex())
            s.close()
            return
        except (SystemExit, usb.core.USBError):
            time.sleep(0.5)
    print("device did not come back - unplug and replug it")
