"""Host side of lab.c: load it into FX2 RAM, configure the FPGA and watch every FX2 pin.

    python lab.py [bitstream]

PROG_B is held high from upload to measurement, unlike rundiag.py. Volatile only: FX2 RAM and
FPGA RAM are written, the EEPROM never. The original firmware is put back in RAM at the end.
"""
import os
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
BIT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(os.environ["LOCALAPPDATA"]) / "sigrok-firmware/sysclk-sla5032.bit"
PORTS = ["PA", "PB", "PC", "PD", "PE", "RDY"]


def rd(d, a, n):
    return b"".join(bytes(d.ctrl_transfer(0xC0, 0xA0, a + o, 0, min(64, n - o), 1000)) for o in range(0, n, 64))


def wr(d, a, b):
    for o in range(0, len(b), 64):
        d.ctrl_transfer(0x40, 0xA0, a + o, 0, b[o:o + 64], 1000)


def load(d, code):
    wr(d, 0xE600, b"\x01")
    wr(d, 0, code)
    if rd(d, 0, len(code)) != code:
        sys.exit("RAM read-back differs - stopping. Unplug and replug the analyzer.")
    wr(d, 0xE600, b"\x00")


class Lab:
    def __init__(self, dev):
        self.d = dev

    def tx(self, *parts):
        pkt = b"".join(p if isinstance(p, bytes) else bytes([p]) for p in parts)
        assert self.d.write(0x04, pkt, timeout=5000) == len(pkt)

    def ask(self, *parts):
        self.tx(*parts)
        r = bytes(self.d.read(0x88, 512, timeout=5000))
        assert r[0] == 0xA5 and r[1] == (parts[0][0]), r[:16].hex(" ")
        return r[2:]


def bits(b):
    return "  ".join(f"{p}={v:08b}" for p, v in zip(PORTS, b))


def show_monitor(lab, label):
    r = lab.ask(b"M")
    lo, hi = r[:6], r[6:12]
    print(f"{label}:")
    for p, a, b in zip(PORTS, lo, hi):
        print("   ", f"{p:4s}", "".join("1" if a >> i & 1 else "~" if b >> i & 1 else "0" for i in range(7, -1, -1)))
    return lo, hi


def acks(lab):
    r = lab.ask(b"I")
    return ", ".join(f"0x{a:02X}" for a in range(128) if r[a] != 0xEE and r[a] & 2) or "none"


s = SLA()
load(s.d, LAB)
time.sleep(0.2)
lab = Lab(s.d)
try:
    r = lab.ask(b"P")
    print("lab firmware runs:", bits(r), " OE:", r[6:11].hex(" "))

    print("\n=== 1. Can the FX2 drive the config pins? (readback, PROG_B stays high) ===")
    for name, ioa in (("DIN0 CCLK0", 0x08), ("DIN1 CCLK0", 0x09), ("DIN0 CCLK1", 0x0A), ("DIN1 CCLK1", 0x0B)):
        r = lab.ask(b"S", ioa, 0x0B, 1)
        print(f"  drive {name}: DIN={r[0] & 1} CCLK={r[0] >> 1 & 1} PROG={r[0] >> 3 & 1}", "ok" if r[0] & 0x0B == ioa else "MISMATCH")
    for ioa in (0x08, 0x0B):
        lab.ask(b"S", ioa, 0x0B, 1)
        r = lab.ask(b"S", ioa, 0x08, 1)
        print(f"  released after driving {ioa & 3:02b}: DIN={r[0] & 1} CCLK={r[0] >> 1 & 1}  (pull-up shows as 1)")

    print("\n=== 2. PROG_B pulse: does any pin (INIT_B/DONE) follow? ===")
    lab.ask(b"S", 0x0B, 0x0B, 1)
    r = lab.ask(b"C")
    prev = None
    for i in range(32):
        v = r[6 * i:6 * i + 6]
        when = f"PROG low  +{i + 1} ms" if i < 8 else f"PROG high #{i - 8}" if i < 16 else f"PROG high +{i - 15} ms"
        if v != prev:
            print(f"  {when:20s} {bits(v)}")
        prev = v

    a = show_monitor(lab, "\n=== 3. Before upload ===")
    print("    I2C ACK:", acks(lab))

    raw = BIT.read_bytes()
    off = raw.index(bytes.fromhex("AA995566"))
    data = b"\xff" * 64 + raw[off:]
    lab.ask(b"C")
    t = time.time()
    for i in range(0, len(data), 500):
        lab.tx(b"D", data[i:i + 500])
    r = lab.ask(b"K", 0x40, 0x00)
    print(f"\nuploaded {len(data)} bytes from {BIT.name} in {time.time() - t:.1f} s, then 16384 extra clocks")
    b = show_monitor(lab, "=== 4. After upload (PROG_B never released) ===")
    print("    I2C ACK:", acks(lab))
    diff = [f"{p}:{(a[0][i] ^ b[0][i]) | (a[1][i] ^ b[1][i]):08b}" for i, p in enumerate(PORTS)]
    print("\npins that differ before/after:", "  ".join(diff))
finally:
    load(s.d, ORIG)
    usb.util.dispose_resources(s.d)
    time.sleep(3)
    for _ in range(10):
        try:
            s = SLA()
            print("original firmware back, EEPROM[0] =", s.mem(0, 4).hex())
            s.close()
            break
        except (SystemExit, usb.core.USBError):
            time.sleep(0.5)
    else:
        print("device did not come back - unplug and replug it")
