"""Load our own bitstream (temporary, FPGA only) and prove the data path. The EEPROM is only read.

    python sla_test.py            load both variants (400 and 500 MHz), check registers, counter, rate divider and trigger
"""
import struct
import sys
import time
from pathlib import Path
H = Path(__file__).resolve().parent
sys.path.insert(0, str(H.parent.parent / "re/fpga_check"))
from sla import SLA                                                             # noqa: E402

ID, CHUNK = 0x534C4103, 0x300000


def sigrok_file(base=500):
    """sigrok expects the sync word at offset 0x69, so the variable bitgen header is replaced by a fixed one."""
    raw = (H / f"build/sla_{base}.bit").read_bytes()
    out = b"SLA5032 own capture bitstream".ljust(0x69, b"\xff") + raw[raw.index(bytes.fromhex("AA995566")):]
    if base == 500:
        f = H / "build/firmware/sysclk-sla5032.bit"
        f.parent.mkdir(exist_ok=True)
        f.write_bytes(out)
    return out


def load(s, base=500):
    data = b"\xff" * 256 + sigrok_file(base)[0x69:]
    s.cmd([1])
    for i in range(0, len(data), 250):
        c = data[i:i + 250]
        s.cmd([2, len(c)] + list(c))
    time.sleep(0.05)
    for r in (16, 17, 14):
        s.wr(r, 0)
    assert s.rr(21) == ID and s.rr(24) == base, "our bitstream does not answer"


def rate_bits(rate):
    """(base, R4, R5 bit 0, R5 bit 7) in sigrok's terms for a rate in Hz, or None. 500 MHz base when possible."""
    for base in (500, 400):
        div = round(base * 1e6 / rate)
        if div < 1 or div == 3 or div > 1 << 17 or abs(base * 1e6 / div - rate) > 1e-6 * rate:
            continue
        if base == 500:
            return (500, div - 1, 1, 0)
        return (400, div - 1, 1, 1)
    return None


def bit(s, b, v):
    x = s.rr(5)
    s.wr(5, x | 1 << b if v else x & ~(1 << b))


def capture(s, samples, div=1, pre=0, trg=(0, 0, 0), timeout=5):
    """At the base rate / div. Returns [(value, run length)]"""
    s.wr(7, max(pre // 256, 1) - 1); s.wr(6, max((samples - pre) // 256, 1) - 1)
    for r, v in zip((0, 1, 2), trg):
        s.wr(r, v)
    s.wr(4, div - 1); bit(s, 0, 1); bit(s, 7, s.rr(24) == 400); bit(s, 2, 0); bit(s, 2, 1)
    t = time.time()
    while not s.rr(2) & 8:
        if time.time() - t > timeout:
            raise TimeoutError("no trigger")
    return read(s)


def read(s):
    s.wr(5, 8); s.wr(5, 0x28); s.cmd([7, 3]); s.wr(3, CHUNK); bit(s, 4, 0); bit(s, 4, 1)
    t = time.time()
    raw = bytes(s.d.read(0x86, CHUNK * 2, timeout=3000))
    s.rate = len(raw) / (time.time() - t) / 1e6
    assert len(raw) == CHUNK * 2, f"short read: {len(raw)}"
    out = []
    for v, n in struct.iter_unpack("<IH", raw):
        if n == 0xFFFF:
            break
        out.append((v, n + 1))
    assert raw[len(out) * 6:].count(0xFF) == len(raw) - len(out) * 6, "padding damaged"
    return out


def test(s, base):
    bad = 0
    print(f"--- {base} MHz variant: ID {s.rr(21):08x}  status {s.rr(2):08x}  channels now {s.rr(1):08x}")
    for v in (0, 0xFFFFFFFF, 0x12345678, 0xA5A55A5A):
        for _ in range(10):
            s.wr(3, v & 0xFFFFFF); bad += s.rr(3) != v & 0xFFFFFF
    print(f"register write/read: {bad} errors in 40")
    try:
        s.wr(20, 1)
        n, rates = 0, []
        for div in (1, 1, 1, 2, 5):
            c = capture(s, 65536, div)
            bad += [v for v, _ in c] != list(range(len(c))) or any(k != 1 for _, k in c) or len(c) < 8140
            n += len(c); rates.append(s.rate)
        print(f"counter: {n} entries in 5 captures, {bad} errors so far, USB {min(rates):.1f}-{max(rates):.1f} MB/s")
        s.wr(20, 3)
        for div in (1, 2, 4, 5, 7, 10, 25, 1000, 99999):
            c = capture(s, 1024, div)
            bad += {(b - a) & 0xFFFFFFFF for (a, _), (b, _) in zip(c, c[1:])} != {div} or {k for _, k in c} != {1}
        print(f"rate divider 1-99999: {bad} errors so far")
        s.wr(20, 2)
        c = capture(s, 131072)                       # the driver's smallest pre-trigger part (256 samples) comes on top
        bad += [v for v, _ in c] != list(range((131072 + 256) // 32)) or {k for _, k in c} != {32}
        s.wr(20, 1)
        for at in (0x1000, 0x1001, 0x1002, 0x1003):  # all four lanes: the counter value itself as level trigger
            c = capture(s, 1024, 1, 512, (at, 0, 0xFFFFFFFF))
            pos = [v for v, _ in c].index(at)
            bad += pos != 512 or sum(k for _, k in c) - s.rr(23) != 512
        print(f"trigger on four neighbouring samples: {bad} errors so far")
    finally:
        s.wr(20, 0)
    return bad


if __name__ == "__main__":
    s = SLA()
    ee, bad = bytes(s.mem(0, 4)), 0
    for base in (400, 500):
        t = time.time(); load(s, base); print(f"loaded in {time.time() - t:.1f} s")
        bad += test(s, base)
    ok = bytes(s.mem(0, 4)) == ee
    print("EEPROM start unchanged" if ok else "EEPROM START DIFFERS")
    print("ALL OK" if not bad and ok else f"FAILED ({bad})")
    s.close()
