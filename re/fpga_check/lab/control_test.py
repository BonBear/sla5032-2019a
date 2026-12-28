"""Control experiment: do the pull-downs seen after the upload really mean "FPGA configured"?

Runs bad-ID / truncated / good uploads in turn and checks a few FX2 pins for a fast pull-down.
A wrong IDCODE is rejected by the FPGA before any configuration data is accepted. Volatile only.
"""
import os
import time
from pathlib import Path

import usb.core
import usb.util

import pin_test_lib as t

GOOD = (Path(os.environ["LOCALAPPDATA"]) / "sigrok-firmware/sysclk-sla5032.bit").read_bytes()
GOOD = GOOD[GOOD.index(bytes.fromhex("AA995566")):]
ID = bytes.fromhex("04002093")
assert GOOD.count(ID, 0, 64) == 1
BAD_ID = GOOD.replace(ID, bytes.fromhex("04004093"), 1)     # claims to be an XC6SLX25-class ID, not ours
SHORT = GOOD[:-400]                                         # everything except the last part with START
PINS = [(0, 0, "DIN"), (0, 2, "SLOE"), (1, 0, "FD0"), (3, 0, "FD8"), (3, 1, "FD9"), (3, 2, "FD10"), (3, 3, "FD11"), (3, 4, "FD12")]


def pulldowns(d):
    out = []
    for port, bit, name in PINS:
        t.ask(d, ord("S"), 0x08, 0x08, 1)
        r = t.ask(d, ord("F"), port, 1 << bit, 1, 1)
        out.append(f"{name}={'PULLDOWN' if not r[2] >> bit & 1 else '-'}")
    return "  ".join(out)


s = t.start()
try:
    t.ask(s.d, ord("C"))
    print(f"{'empty (after PROG_B pulse)':32s}", pulldowns(s.d))
    for name, data in (("wrong IDCODE", BAD_ID), ("truncated, no START", SHORT), ("good #1", GOOD), ("PROG_B pulse only", None),
                       ("good #2", GOOD), ("wrong IDCODE #2", BAD_ID), ("good #3", GOOD)):
        t.ask(s.d, ord("S"), 0x0B, 0x0B, 1)
        t.ask(s.d, ord("C"))
        if data:
            t.shift(s.d, data)
        print(f"{name:32s}", pulldowns(s.d))
finally:
    t.finish(s)
