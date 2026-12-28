"""Load our own bitstream (temporary, FPGA only) and prove the data path. The EEPROM is only read.

    python sla_test.py            load, then test at 500 and 400 MS/s; or name one
"""
import sys
import time
from pathlib import Path

import numpy as np
import usb.core
H = Path(__file__).resolve().parent
sys.path.insert(0, str(H.parent.parent / "re/fpga_check"))
from sla import SLA                                                             # noqa: E402

ID, CHUNK = 0x534C4105, 0x300000
FULL = 252 << 18                                            # samples that always fit, however busy the signals are


def sigrok_file():
    """sigrok expects the sync word at offset 0x69, so the variable bitgen header is replaced by a fixed one."""
    raw = (H / "build/sla.bit").read_bytes()
    out = b"SLA5032 own capture bitstream".ljust(0x69, b"\xff") + raw[raw.index(bytes.fromhex("AA995566")):]
    f = H / "build/firmware/sysclk-sla5032.bit"
    f.parent.mkdir(exist_ok=True)
    if not f.exists() or f.read_bytes() != out:
        f.write_bytes(out)
    return out


def load(s):
    data = b"\xff" * 256 + sigrok_file()[0x69:]
    s.cmd([1])
    for i in range(0, len(data), 250):
        c = data[i:i + 250]
        s.cmd([2, len(c)] + list(c))
    time.sleep(0.05)
    for r in (16, 17, 14):
        s.wr(r, 0)
    assert s.rr(21) == ID, "our bitstream does not answer"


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


def capture(s, samples, div=1, pre=0, trg=(0, 0, 0), timeout=5, base=500):
    """At base / div MS/s; the FPGA changes its clock when the base (500 or 400) changes. Returns (values, run lengths) as arrays"""
    s.wr(7, max(pre // 256, 1) - 1); s.wr(6, max((samples - pre) // 256, 1) - 1)
    for r, v in zip((0, 1, 2), trg):
        s.wr(r, v)
    s.wr(4, div - 1); bit(s, 0, 1); bit(s, 7, base == 400); bit(s, 2, 0); bit(s, 2, 1)
    t = time.time()
    while not s.rr(2) & 8:
        if time.time() - t > timeout:
            raise TimeoutError(f"not finished, status {s.rr(2):08x}, memory {s.rr(25):08x}")
    return read(s)


def empty(s):
    """Throws away what an interrupted read-out left in the FX2; otherwise it would shift the next one. Part of a packet cannot be read,
    so the FPGA first fills the FX2 to a packet border. One packet at a time: longer reads never complete. Needs a finished capture."""
    s.cmd([7, 3]); s.wr(3, CHUNK); s.wr(5, 8); s.wr(5, 0x28); s.wr(5, 0x38); time.sleep(0.01); s.wr(5, 8); s.wr(5, 0x28); time.sleep(0.005)
    def get():
        try:
            return len(s.d.read(0x86, 512, timeout=50))
        except usb.core.USBTimeoutError:
            return 0
    for _ in range(64):
        if not get():
            break
    s.wr(3, 256); s.wr(5, 0x38); get()                      # one extra packet: puts the packet counts (DATA0/1) of the PC and the FX2 in step


def read(s):
    """The whole capture, 6 MB at a time like sigrok, until the end marker"""
    empty(s); s.wr(5, 8); s.wr(5, 0x28); s.cmd([7, 3]); s.wr(3, CHUNK)
    vals, lens, n, t = [], [], 0, time.time()
    while True:
        bit(s, 4, 0); bit(s, 4, 1)
        raw = s.d.read(0x86, CHUNK * 2, timeout=5000)
        assert len(raw) == CHUNK * 2, f"short read: {len(raw)}"
        e = np.frombuffer(raw, dtype=[("v", "<u4"), ("n", "<u2")]); n += len(raw)
        end = np.flatnonzero(e["n"] == 0xFFFF)
        k = end[0] if len(end) else len(e)
        assert (np.frombuffer(raw, "u1")[k * 6:] == 0xFF).all(), "padding damaged"
        vals.append(e["v"][:k].copy()); lens.append(e["n"][:k].astype(np.int64) + 1)
        if k < len(e):
            break
    s.rate = n / (time.time() - t) / 1e6
    return np.concatenate(vals), np.concatenate(lens)


def steps(c, first=None, step=1, length=1):
    """1 if the entries are not a counter with this step, and with this run length everywhere"""
    v, n = c
    ok = len(v) and (n == length).all() and (np.diff(v) == step).all() and first in (None, int(v[0]))
    return int(not ok)


def test(s, base):
    bad = 0
    capture = lambda *a, **k: globals()["capture"](*a, base=base, **k)     # noqa: E731
    print(f"--- {base} MHz: ID {s.rr(21):08x}  status {s.rr(2):08x}  memory {s.rr(25):08x}  channels now {s.rr(1):08x}")
    bad += s.rr(25) != 3
    for v in (0, 0xFFFFFFFF, 0x12345678, 0xA5A55A5A):
        for _ in range(10):
            s.wr(3, v & 0xFFFFFF); bad += s.rr(3) != v & 0xFFFFFF
    print(f"register write/read: {bad} errors in 40")
    try:
        s.wr(20, 1)
        for div in (1, 1, 2, 5):
            c = capture(s, 65536, div); bad += steps(c, 0) or c[1].sum() != 65536 + 256
        print(f"counter, short: {bad} errors so far")
        for n in (1 << 24, 65_999_872, 1 << 26):             # every sample different: the most the memory ever has to take
            c = capture(s, n); got = int(c[1].sum()); e = steps(c, 0); bad += e
            bad += got != n + 256 if n < 1 << 26 else not FULL - 1000 <= got <= FULL      # the last one must stop at a full memory
            print(f"counter, {got} of {n + 256} samples in a row at {base} MS/s: {'WRONG' if e else 'all right'}, {s.rr(22)} of 262144 blocks, USB {s.rate:.1f} MB/s")
        at, pre, post = 0x0C000003, 1 << 24, 1 << 22        # 200 M samples before the trigger: the ring has wrapped three times
        c = capture(s, pre + post, 1, pre, (at, 0, 0xFFFFFFFF)); e = steps(c, at - pre) or c[1].sum() - s.rr(23) != pre; bad += e
        print(f"trigger after {at} samples with {pre} before it: {'WRONG' if e else 'all right'}")
        s.wr(20, 3)
        for div in (1, 2, 4, 5, 7, 10, 25, 1000, 99999):
            bad += steps(capture(s, 1024, div), step=div)
        print(f"rate divider 1-99999: {bad} errors so far")
        s.wr(20, 2)
        for n in (131072, 1 << 25):                         # the driver's smallest pre-trigger part (256 samples) comes on top
            c = capture(s, n); bad += steps(c, 0, 1, 32) or len(c[0]) != (n + 256) // 32
        s.wr(20, 1)
        for at in (0x1000, 0x1001, 0x1002, 0x1003):         # all four lanes: the counter value itself as level trigger
            c = capture(s, 1024, 1, 512, (at, 0, 0xFFFFFFFF))
            bad += steps(c, at - 512) or c[1].sum() - s.rr(23) != 512
        print(f"runs of 32, trigger on four neighbouring samples: {bad} errors so far")
        bad += s.rr(25) != 3 or s.rr(24) != base
    finally:
        s.wr(20, 0)
    return bad


if __name__ == "__main__":
    s = SLA()
    ee, bad = bytes(s.mem(0, 4)), 0
    t = time.time(); load(s); print(f"loaded in {time.time() - t:.1f} s")
    for base in [int(x) for x in sys.argv[1:]] or (500, 400):
        bad += test(s, base)
    s.wr(20, 3); n = 0                                      # the clock change itself, back and forth
    for i in range(40):
        b = (500, 400)[i & 1]; n += steps(capture(s, 4096, 1, base=b)) or s.rr(24) != b
    s.wr(20, 0); bad += n; print(f"40 clock changes: {n} bad")
    ok = bytes(s.mem(0, 4)) == ee
    print("EEPROM start unchanged" if ok else "EEPROM START DIFFERS")
    print("ALL OK" if not bad and ok else f"FAILED ({bad})")
    s.close()
