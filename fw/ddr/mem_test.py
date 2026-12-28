"""Load the DDR2 test (temporary, FPGA only; the EEPROM is never written) and test both 128 MB chips.

    python mem_test.py              load, calibrate, whole memory with four patterns, retention, repeated calibration
    python mem_test.py --soak 60    then random data over the whole memory for that many seconds
"""
import argparse
import random
import sys
import time
from pathlib import Path
H = Path(__file__).resolve().parent
sys.path[:0] = [str(H.parent / "sla"), str(H.parent.parent / "re/fpga_check")]
from sla import SLA                                                             # noqa: E402

ALL, WR, RD, INJ = 1 << 18, 4, 8, 0x80
NAMES = ("chip 0 (bank 3)", "chip 1 (bank 1)")


def load(s, mhz=250):
    raw = (H / f"build/ddr_{mhz}.bit").read_bytes()
    data = b"\xff" * 256 + raw[raw.index(bytes.fromhex("AA995566")):]
    s.cmd([1])
    for i in range(0, len(data), 250):
        c = data[i:i + 250]
        s.cmd([2, len(c)] + list(c))
    time.sleep(0.05)
    assert s.rr(21) == 0x44445231, "our bitstream does not answer"


def calibrate(s):
    s.wr(30, 0x40); s.wr(30, 0)
    t = time.time()
    while s.rr(34) & 0x13 != 0x13:
        if time.time() - t > 1:
            return s.rr(34)
    return s.rr(34)


def run(s, mode, first=0, count=ALL, seed=0):
    """Both chips at once. Returns per chip (wrong, compared, first wrong word, pins, beats, write clocks, read clocks)"""
    s.wr(33, seed); s.wr(31, first); s.wr(32, count); s.wr(30, mode); s.wr(30, mode | 3)
    t = time.time()
    while s.rr(34) & 0x0C:
        if time.time() - t > 3:
            raise TimeoutError(f"status {s.rr(34):08x}")
    out = []
    for b in (40, 48):
        r = [s.rr(b + i) for i in range(6)]
        out.append((r[0], r[1], r[2], r[3] & 0xFFFF, r[3] >> 16, r[4], r[5]))
    return out


def good(res, words=ALL * 32, wrong=0):
    return all(r[0] == wrong and r[1] == words for r in res)


def show(name, res, ok):
    print(f"{'OK  ' if ok else 'FAIL'} {name}")
    if not ok:
        for n, r in zip(NAMES, res):
            print(f"     {n}: {r[0]} of {r[1]} words wrong, first at word {r[2]:06x}, pins {r[3]:04x}, beats {r[4]:02x}")
    return ok


def main():
    a = argparse.ArgumentParser(); a.add_argument("--soak", type=float, default=0); a.add_argument("--mhz", type=int, default=250, choices=(250, 312)); a.add_argument("--no-load", action="store_true")
    a = a.parse_args()
    s = SLA(); ok = True
    if not a.no_load:
        load(s, a.mhz)
    st = calibrate(s)
    print(f"status {st:08x}: " + ", ".join(f"{n} {'calibrated' if st >> i & 1 else 'NOT CALIBRATED'}" for i, n in enumerate(NAMES)))
    if st & 0x13 != 0x13:
        sys.exit("stopped: no calibration")
    seed = random.getrandbits(32)
    for p, name in enumerate(("random data", "random data, inverted", "all pins toggling", "address")):
        res = run(s, WR | RD | p << 4, seed=seed)
        ok &= show(f"whole memory, {name}", res, good(res))
        if p == 0:
            for n, r in zip(NAMES, res):
                print(f"     {n}: write {ALL * 512 / (r[5] * 8e-9) / 1e6:.0f} MB/s, read {ALL * 512 / (r[6] * 8e-9) / 1e6:.0f} MB/s")
    res = run(s, WR | RD | INJ, seed=seed)
    ok &= show("one wrong bit put in on purpose is found", res, good(res, wrong=1) and all(r[2] == 5 and r[3] == 1 << 13 for r in res))
    run(s, WR, seed=seed); time.sleep(5)
    res = run(s, RD, seed=seed); ok &= show("data kept for 5 s", res, good(res))
    res = run(s, RD, seed=seed ^ 1); ok &= show("wrong expectation gives only wrong words", res, good(res, wrong=ALL * 32))
    bad = 0
    for i in range(20):
        st = calibrate(s); res = run(s, WR | RD, random.randrange(ALL - 4096), 4096, random.getrandbits(32))
        bad += not (st & 0x13 == 0x13 and good(res, 4096 * 32))
    print(f"{'FAIL' if bad else 'OK  '} 20 new calibrations, {bad} bad"); ok &= not bad
    t = time.time(); n = bad = 0
    while time.time() - t < a.soak:
        res = run(s, WR | RD | random.randrange(4) << 4, seed=random.getrandbits(32)); n += 1
        if not good(res):
            bad += 1; show(f"soak round {n}", res, False)
    if n:
        print(f"{'FAIL' if bad else 'OK  '} soak: {n} rounds, {n * 2 * 128} MB written and read back, {bad} bad rounds"); ok &= not bad
    st = s.rr(34); ok &= not st >> 8
    print(f"controller faults {st >> 8 & 0xFF:02x}\n{'ALL OK' if ok else 'FAILED'}")
    sys.exit(not ok)


if __name__ == "__main__":
    main()
