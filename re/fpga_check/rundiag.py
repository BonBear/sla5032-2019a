"""Does the FPGA really configure? Compares FX2 pin levels before and after the bitstream upload.

    python rundiag.py read       only read FX2 RAM (nothing is written)
    python rundiag.py run <bit>  full test; temporary, only FX2 RAM and FPGA RAM are written

The EEPROM is never written. Unplugging the analyzer always restores it.
"""
import sys, time
from pathlib import Path
import usb.core
from sla import SLA
H = Path(__file__).resolve().parent
ORIG = (H.parent / "fx2_code.bin").read_bytes()
DIAG = (H / "diag.bin").read_bytes()
PORTS = ["PA", "PB", "PC", "PD", "PE", "RDY"]

def rd(d, a, n):
    return b"".join(bytes(d.ctrl_transfer(0xC0, 0xA0, a + o, 0, min(64, n - o), 1000)) for o in range(0, n, 64))
def wr(d, a, b):
    for o in range(0, len(b), 64):
        d.ctrl_transfer(0x40, 0xA0, a + o, 0, b[o:o + 64], 1000)
def halt(d, on): wr(d, 0xE600, bytes([1 if on else 0]))
def load(d, code, name):
    halt(d, True); wr(d, 0, code)
    if rd(d, 0, len(code)) != code:
        sys.exit(f"{name}: RAM read-back differs - stopping. Unplug and replug the analyzer.")
def measure(d, label):
    load(d, DIAG, "diag"); halt(d, False); time.sleep(3); halt(d, True)
    r = rd(d, 0x1800, 256)
    if r[0] != 0xA5: sys.exit(f"{label}: diagnostic did not finish ({r[:8].hex()}). Unplug and replug.")
    print(f"\n== {label}   chip rev {r[1]:02x}")
    for i, p in enumerate(PORTS):
        lo, hi = r[16 + i], r[24 + i]
        print(f"  {p:4s} always-1 {lo:08b}  always-0 {~hi & 255:08b}  toggling {lo ^ hi:08b}")
    print("  I2C ACK at:", ", ".join(f"0x{a:02X}" for a in range(128) if r[128 + a] != 0xEE and r[128 + a] & 2) or "none")
    return r
def restore(s):
    load(s.d, ORIG, "original"); halt(s.d, False); usb.util.dispose_resources(s.d); time.sleep(3)
    for _ in range(10):
        try: return SLA()
        except SystemExit: time.sleep(0.5)
    sys.exit("device did not come back - unplug and replug it")
def upload(s, path):
    raw = open(path, "rb").read(); assert raw[0x69:0x6D] == bytes.fromhex("AA995566")
    data = b"\xff" * 256 + raw[0x69:] + b"\xff" * 1024
    s.cmd([1]); time.sleep(0.1)
    for i in range(0, len(data), 250):
        c = data[i:i + 250]; s.cmd([2, len(c)] + list(c))
    time.sleep(0.3)

s = SLA(); print("opened via", s.backend, " EEPROM[0]:", s.mem(0, 4).hex())
for a in (0x0000, 0x0400, 0x0DB0):
    r = rd(s.d, a, 16); print(f"RAM {a:04X}: {r.hex(' ')}  {'== original code' if r == ORIG[a:a+16] else '!= original code'}")
if sys.argv[1:2] == ["run"]:
    s.cmd([1]); time.sleep(0.1)
    a = measure(s.d, "FPGA empty"); s = restore(s)
    upload(s, sys.argv[2]); b = measure(s.d, "after bitstream upload"); s = restore(s)
    diff = [f"{p}:{(a[16+i]^b[16+i])|(a[24+i]^b[24+i]):08b}" for i, p in enumerate(PORTS)]
    print("\npins that changed:", "  ".join(diff)); print("original firmware running again, EEPROM[0]:", s.mem(0, 4).hex())
s.close()
