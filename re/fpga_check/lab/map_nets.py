"""Find which FPGA ball each FX2 net is wired to, without ISE and without following tracks.

The original bitstream is loaded with every ball in bank 0 and 2 turned into either a plain input (floats) or
unused (FPGA pull-down after start-up). Which balls are "unused" follows a 7-bit code, once straight and once
inverted. The nets that get a pull-down in each round spell out the code of their ball.

Corrected later by fw/pinfinder: FD0 is R9 and FD1 is T9 (this method gave L10 and M10, which are FLAGB and SCL).
The table in fx2_fpga_nets.csv holds the corrected balls; running this script again overwrites it.

Safe: no ball in bank 0 or 2 can drive anything, the DDR2 banks are left as in the original. Volatile only.
"""
import csv
import os
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent.parent / "bitstream")]
import pin_test_lib as t  # noqa: E402
from iob_decode import decode, find_fdri  # noqa: E402

INPUT, UNUSED = bytes.fromhex("070100000024000b"), bytes(8)
CRC_DEFAULT = bytes.fromhex("9876DEFC")         # value to use together with COR1 CRC_BYPASS (fpgatools bit.h)
NETS = [(0, 0, "PA0 DIN"), (0, 2, "PA2 SLOE + PA5 FIFOADR1")]
NETS += [(1, b, f"PB{b} FD{b}") for b in range(8)] + [(3, b, f"PD{b} FD{b + 8}") for b in range(8)]
NETS += [(5, 0, "RDY0 SLRD (passive)"), (5, 1, "RDY1 SLWR (passive)")]

raw = (Path(os.environ["LOCALAPPDATA"]) / "sigrok-firmware/sysclk-sla5032.bit").read_bytes()
balls = [r for r in decode(raw) if r["bank"] in (0, 2)]
code = {r["ball"]: i for i, r in enumerate(balls, 1)}
off, size = find_fdri(raw)
start = raw.index(bytes.fromhex("AA995566"))


def crc_offsets():
    """Every CRC value in the file: 4 bytes after each FDRI block, plus the final write to the CRC register."""
    i, found = start + 4, []
    while i + 2 <= len(raw):
        h = int.from_bytes(raw[i:i + 2], "big")
        i += 2
        reg, kind = h >> 5 & 63, h >> 13
        if h in (0x2000, 0xFFFF):
            continue
        if kind == 1:
            if reg == 0:
                found.append(i)
            i += 2 * (h & 31)
        elif kind == 2:
            i += 4 + 2 * int.from_bytes(raw[i:i + 4], "big")
            found.append(i)
            i += 4
        else:
            raise ValueError(f"unexpected packet {h:04x} at {i:#x}")
    return found


CRCS = crc_offsets()
assert len(CRCS) == 7 and CRCS[0] == off + size, CRCS


def build(unused):
    """unused: set of balls to blank, or None to keep the original table."""
    b = bytearray(raw)
    cor1 = raw.index(bytes.fromhex("31413D00"), start, start + 64)
    b[cor1 + 3] |= 0x10                          # COR1 CRC_BYPASS
    for i in CRCS:
        b[i:i + 4] = CRC_DEFAULT
    for r in balls if unused is not None else ():
        b[r["offset"]:r["offset"] + 8] = UNUSED if r["ball"] in unused else INPUT
    return bytes(b[start:])


def measure(d, data):
    t.ask(d, ord("S"), 0x0B, 0x0B, 1)
    t.ask(d, ord("C"))
    t.shift(d, data)
    t.ask(d, ord("S"), 0x08, 0x08, 5)
    r = t.ask(d, ord("Q"))
    hi = r[6:12]                                 # ~30 us after being charged to 1
    return {name: not hi[port] >> bit & 1 for port, bit, name in NETS}


s = t.start()
try:
    t0 = time.time()
    base = measure(s.d, build(None))
    print("CRC bypassed, table unchanged -> pull-down on:", [n for n, v in base.items() if v])
    print("all inputs                    -> pull-down on:", [n for n, v in measure(s.d, build(set())).items() if v])
    allun = measure(s.d, build(set(code)))
    print("all unused                    -> pull-down on:", [n for n, v in allun.items() if v])
    if not any(allun.values()):
        sys.exit("patched bitstream does not start")
    rounds = []
    for bit in range(7):
        ones = {b for b, c in code.items() if c >> bit & 1}
        rounds.append((measure(s.d, build(ones)), measure(s.d, build(set(code) - ones))))
    print(f"17 uploads in {time.time() - t0:.0f} s\n")
finally:
    t.finish(s)

by_code = {i: r for r, i in ((r, code[r["ball"]]) for r in balls)}
rows = []
print(f"{'FX2 net':26s} {'ball':5s} {'pad':5s} {'function':14s} original design uses it as")
for _, _, name in NETS:
    pairs = [(a[name], b[name]) for a, b in rounds]
    if all(a != b for a, b in pairs):
        r = by_code.get(sum(a << i for i, (a, _) in enumerate(pairs)))
        if r:
            rows.append(dict(net=name, ball=r["ball"], bank=r["bank"], pad=r["pad"], function=r["function"], original_use=r["use"]))
            print(f"{name:26s} {r['ball']:5s} {r['pad']:5s} {r['function']:14s} {r['use']}")
            continue
    print(f"{name:26s} not resolved  " + " ".join(f"{a:d}{b:d}" for a, b in pairs))
with (HERE / "fx2_fpga_nets.csv").open("w", newline="") as f:
    w = csv.DictWriter(f, ["net", "ball", "bank", "pad", "function", "original_use"])
    w.writeheader()
    w.writerows(rows)
