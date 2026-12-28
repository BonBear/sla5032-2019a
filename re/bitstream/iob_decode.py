"""Read which FPGA balls a Spartan-6 XC6SLX16-FTG256 bitstream uses, and in which direction.

    python iob_decode.py [bitstream] [out.csv]

The I/O table is the last part of the FDRI block: 268 slots of 8 bytes, bank 2, 3, 0, 1, P before N, with a
6-slot gap in the middle of each bank. Pair order follows fpgatools' xc6slx9 table (libs/parts.c): rising, except
10-8, 23-16 and 45-41. L1 is always first and L65 last in bank 2.
Banks 0 and 2 also have 3 die pairs that no package brings out. Their positions are not documented, so every
possible placement is tried and only those where all used slots land on real FTG256 balls are kept.
"""
import csv
import itertools
import os
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SLOTS, ENTRY, TAIL = 268, 8, 2
GAP = "gap"
# die pairs = pairs bonded in CSG324 (AMD 6slx16csg324pkg.txt), split at the gap
DIE = {
    2: ([1, 2, 3, 5, 12, 13, 14, 15, 23, 19, 20, 22, 16, 29, 30], [31, 32, 45, 40, 41, 43, 44, 46, 47, 48, 49, 62, 63, 64, 65], 72),
    3: ([1, 2, *range(31, 43)], [*range(43, 56), 83], 62),
    0: ([1, 2, 3, 4, 5, 6, 7, 10, 8, 9, 11, 32, 33, 34, 35], [36, 37, 38, 39, 40, 41, 42, 47, 50, 51, 62, 63, 64, 65, 66], 72),
    1: ([1, *range(29, 42)], [*range(42, 54), 61, 74], 62),
}
KIND = {"0701": "in", "8001": "out", "8701": "bidir", "8501": "bidir", "8600": "bidir", "8603": "bidir", "4001": "vref"}


def load_pins():
    pins = {}
    for line in (HERE / "ftg256_xc6slx16_pins.txt").read_text().splitlines():
        m = re.match(r"B(\d) (.*)", line)
        for item in m[2].split() if m else ():
            p = item.split(":")
            pins[int(m[1]), int(p[0][:-1]), p[0][-1]] = (p[1], p[2] if len(p) > 2 else "")
    assert len(pins) == 186 and len({b for b, _ in pins.values()}) == 186
    return pins


def find_fdri(raw):
    """Offset and length of the big FDRI block (type 2 packet)."""
    start = raw.index(bytes.fromhex("AA995566"))
    at = raw.index(bytes.fromhex("5060"), start)            # type 2 write to FDRI
    words = int.from_bytes(raw[at + 2:at + 6], "big")
    return at + 6, words * 2


def placements(before, after, extra):
    """All ways to insert `extra` unknown (None) pairs into the two halves, keeping the order."""
    n = len(before) + len(after) + extra
    for k in range(extra + 1):
        for a in itertools.combinations(range(len(before) + k), k):
            for b in itertools.combinations(range(len(after) + extra - k), extra - k):
                ia, ib = iter(before), iter(after)
                yield ([None if i in a else next(ia) for i in range(len(before) + k)],
                       [None if i in b else next(ib) for i in range(len(after) + extra - k)])
    assert n


def decode(raw):
    pins = load_pins()
    off, size = find_fdri(raw)
    base = off + size - TAIL - SLOTS * ENTRY
    slot = [raw[base + i * ENTRY:base + (i + 1) * ENTRY].hex() for i in range(SLOTS)]
    result, pos = [], 0
    for bank, (before, after, count) in DIE.items():
        cells = slot[pos:pos + count]
        extra = (count - 6) // 2 - len(before) - len(after)
        good = set()
        for a, b in placements(before, after, extra):
            if a[0] is None or b[-1] is None:
                continue
            keys = [(p, s) for p in a for s in "PN"] + [GAP] * 6 + [(p, s) for p in b for s in "PN"]
            if all(int(c, 16) == 0 or ((bank, *k) in pins and c[:4] in KIND if k != GAP else c[:4] not in KIND)
                   for k, c in zip(keys, cells)):
                good.add(tuple((bank, *k, i) for i, k in enumerate(keys) if k != GAP and (bank, *k) in pins))
        # number of distinct ball -> content assignments that remain
        contents = {tuple((k[:3], cells[k[3]]) for k in g) for g in good}
        print(f"bank {bank}: {extra} unknown pair(s), {len(good)} slot assignment(s), {len(contents)} distinct result(s)")
        for i, c in enumerate(contents if len(contents) > 1 else ()):
            common = set.intersection(*map(set, contents))
            print(f"  option {i}: " + " ".join(f"{pins[k][0]}({k[1]}{k[2]} {pins[k][1]})={KIND.get(v[:4], 'unused')}" for k, v in c if (k, v) not in common))
        if len(contents) != 1:
            sys.exit("not unique - cannot decode")
        for b, pair, side, i in sorted(good)[0]:
            ball, func = pins[b, pair, side]
            v = cells[i]
            kind = "unused" if int(v, 16) == 0 else KIND.get(v[:4], "?")
            result.append(dict(ball=ball, bank=b, pad=f"L{pair}{side}", function=func, use=kind,
                               std="sstl18" if "cc0077" in v else "" if kind == "unused" else "lvcmos/vref", raw=v,
                               offset=base + (pos + i) * ENTRY))
        pos += count
    assert pos == SLOTS
    return result


if __name__ == "__main__":
    bit = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(os.environ["LOCALAPPDATA"]) / "sigrok-firmware/sysclk-sla5032.bit"
    out = Path(sys.argv[2]) if len(sys.argv) > 2 else HERE / "original_pins.csv"
    rows = decode(bit.read_bytes())
    with out.open("w", newline="") as f:
        w = csv.DictWriter(f, rows[0])
        w.writeheader()
        w.writerows(rows)
    print(f"\n{len(rows)} balls -> {out}")

    # DDR2 cross-check: the function name of every MCB ball must fit its table entry
    bad = n = 0
    for r in rows:
        m = re.search(r"M[13](DQ\d+|[UL]DQSN?|[UL]DM|A\d+|BA\d|CKE|CLKN?|WE|ODT|RASN|CASN|RESET)$", r["function"])
        if m:
            sig, n = m[1], n + 1
            want = ("unused" if sig in ("RESET", "A13", "A14") else "bidir" if sig.startswith(("DQ", "UDQ", "LDQ")) else "out")
            dqs = "DQS" in sig
            if r["use"] != want or (r["raw"][:4] in ("8600", "8603")) != dqs:
                bad += 1
                print("  MISMATCH", r)
    vref = [r["ball"] for r in rows if r["use"] == "vref"]
    print(f"DDR2 check: {n - bad}/{n} balls fit a 1 Gbit x16 DDR2 on both sides; VREF balls {vref}")
    for bank in (0, 2, 1, 3):
        for use in ("in", "out", "bidir", "vref", "unused"):
            b = [r["ball"] for r in rows if r["bank"] == bank and r["use"] == use]
            if b and (bank in (0, 2) or use in ("vref", "unused")):
                print(f"bank {bank} {use:7s}{len(b):3d}: {' '.join(b)}")
