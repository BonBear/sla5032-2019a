"""Per-pin pull-up test of the FX2 <-> FPGA nets, using lab.c in FX2 RAM.

Each pin is driven for about 2 us to the opposite level, released and watched.
Returns quickly -> something pulls it (resistor or FPGA pull-up). Stays -> floating net.
A second pin that follows along -> short between the nets.
Run with the FPGA in reset, empty, and after the bitstream upload. Volatile only.
"""
import os
import sys
import time
from pathlib import Path

import usb.core
import usb.util

sys.argv = sys.argv[:1]
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from sla import SLA  # noqa: E402

ORIG = (HERE.parent.parent / "fx2_code.bin").read_bytes()
LAB = (HERE / "lab.bin").read_bytes()
TIMES = ["driven", "~0.3us", "~0.7us", "~2us", "~10us", "1ms", "21ms"]
NAMES = {(0, 0): "PA0 DIN", (0, 1): "PA1 CCLK", (0, 2): "PA2 SLOE", (0, 5): "PA5 FIFOADR1", (0, 6): "PA6 PKTEND"}
PINS = [(0, b) for b in (0, 1, 2, 5, 6)] + [(1, b) for b in range(8)] + [(3, b) for b in range(8)]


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


def verdict(level, r, bit):
    """level = driven level; r = samples while driven and after release."""
    s = [x >> bit & 1 for x in r]
    if s[0] != level:
        return "CANNOT DRIVE (held by something)"
    back = next((t for t, v in zip(TIMES[1:], s[1:]) if v != level), None)
    return f"returns after {back}" if back else "stays (21 ms)"


def upload(d):
    raw = BIT.read_bytes()
    data = b"\xff" * 64 + raw[raw.index(bytes.fromhex("AA995566")):]
    ask(d, ord("S"), 0x0B, 0x0B, 1)
    ask(d, ord("C"))
    for i in range(0, len(data), 500):
        d.write(0x04, b"D" + data[i:i + 500], timeout=5000)
    ask(d, ord("K"), 0x40, 0x00)


STAGES = [(0, "FPGA held in reset"), (1, "FPGA empty"), (1, "after upload")]
BIT = Path(os.environ["LOCALAPPDATA"]) / "sigrok-firmware/sysclk-sla5032.bit"
s = SLA()
load(s.d, LAB)
time.sleep(0.2)
try:
    for prog, title in STAGES:
        if title == "after upload":
            upload(s.d)
            r = ask(s.d, ord("I"))
            print("\nI2C ACK after upload:", ", ".join(f"0x{a:02X}" for a in range(128) if r[a] != 0xEE and r[a] & 2) or "none")
        print(f"\n=== PROG_B {'low' if prog == 0 else 'high'}: {title} ===")
        print(f"{'pin':14s} {'driven to 0':34s} {'driven to 1':34s} other pins that moved")
        for port, bit in PINS:
            res, moved = [], 0
            for level in (0, 1):
                ask(s.d, ord("S"), 0x08, 0x08, 1)
                idle = ask(s.d, ord("P"))[port]
                r = ask(s.d, ord("F"), port, 1 << bit, level, prog)[:7]
                res.append(verdict(level, r, bit))
                moved |= (r[0] ^ idle) & ~(1 << bit) & (0xF7 if port == 0 else 0xFF)
            name = NAMES.get((port, bit), f"P{'ABCD'[port]}{bit} FD{bit + (8 if port == 3 else 0)}")
            print(f"{name:14s} {res[0]:34s} {res[1]:34s} {f'{moved:08b}' if moved else '-'}")
finally:
    load(s.d, ORIG)
    usb.util.dispose_resources(s.d)
    time.sleep(3)
    for _ in range(10):
        try:
            s = SLA()
            print("\noriginal firmware back, EEPROM[0] =", s.mem(0, 4).hex())
            s.close()
            break
        except (SystemExit, usb.core.USBError):
            time.sleep(0.5)
    else:
        print("device did not come back - unplug and replug it")
