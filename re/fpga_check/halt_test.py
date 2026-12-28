"""Can the host halt the FX2 CPU (CPUCS via 0xA0) and then read its RAM correctly?

Only CPUCS (0xE600) is written: 1 = hold CPU in reset, 0 = run. No code is loaded and the
EEPROM is not touched. Unplugging the analyzer restores everything.
"""
import time
from pathlib import Path

import usb.core
import usb.util

from sla import SLA

ORIG = (Path(__file__).resolve().parent.parent / "fx2_code.bin").read_bytes()


def rd(d, a, n):
    return b"".join(bytes(d.ctrl_transfer(0xC0, 0xA0, a + o, 0, min(64, n - o), 1000)) for o in range(0, n, 64))


def cpucs(d, v):
    d.ctrl_transfer(0x40, 0xA0, 0xE600, 0, bytes([v]), 1000)


s = SLA()
print("running: EEPROM[0] =", s.mem(0, 4).hex())
print("running: RAM 0000  =", rd(s.d, 0, 16).hex(" "))
cpucs(s.d, 1)
time.sleep(0.1)
try:
    ram = rd(s.d, 0, len(ORIG))
    bad = [i for i in range(len(ORIG)) if ram[i] != ORIG[i]]
    print("halted : RAM 0000  =", ram[:16].hex(" "))
    print("halted : expected  =", ORIG[:16].hex(" "))
    print(f"halted : {len(ORIG) - len(bad)}/{len(ORIG)} bytes match the EEPROM code; first diffs:",
          [(f"{i:04X}", f"{ram[i]:02x}", f"{ORIG[i]:02x}") for i in bad[:8]])
    print("halted : CPUCS     =", rd(s.d, 0xE600, 1).hex())
    print("halted : scratch E000 =", rd(s.d, 0xE000, 16).hex(" "))
finally:
    cpucs(s.d, 0)
usb.util.dispose_resources(s.d)
time.sleep(3)
for _ in range(10):
    try:
        s = SLA()
        print("restarted: EEPROM[0] =", s.mem(0, 4).hex(), "via", s.backend)
        s.close()
        break
    except (SystemExit, usb.core.USBError) as e:
        last = e
        time.sleep(0.5)
else:
    print("device did not come back:", last, "- unplug and replug it")
