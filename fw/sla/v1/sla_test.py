"""Load our own bitstream (temporary, FPGA only) and prove the data path. The EEPROM is only read.

    python sla_test.py            load, check registers, then gap-free counter captures
    python sla_test.py --no-load  the same without loading
"""
import struct
import sys
import time
from pathlib import Path
H = Path(__file__).resolve().parent
sys.path.insert(0, str(H.parent.parent / "re/fpga_check"))
from sla import SLA                                                             # noqa: E402

ID, CHUNK = 0x534C4102, 0x300000


def sigrok_file():
    """sigrok expects the sync word at offset 0x69, so the variable bitgen header is replaced by a fixed one."""
    raw = (H / "build/sla_top.bit").read_bytes()
    out = b"SLA5032 own capture bitstream".ljust(0x69, b"\xff") + raw[raw.index(bytes.fromhex("AA995566")):]
    f = H / "build/firmware/sysclk-sla5032.bit"
    f.parent.mkdir(exist_ok=True)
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


def bit(s, b, v):
    x = s.rr(5)
    s.wr(5, x | 1 << b if v else x & ~(1 << b))


def capture(s, samples, div=0, pre=0, trg=(0, 0, 0), timeout=5):
    """200 MS/s / (div + 1). Returns [(value, run length)]"""
    s.wr(7, max(pre // 256, 1) - 1); s.wr(6, max((samples - pre) // 256, 1) - 1)
    for r, v in zip((0, 1, 2), trg):
        s.wr(r, v)
    s.wr(4, div); bit(s, 0, 0); bit(s, 7, 1); bit(s, 2, 0); bit(s, 2, 1)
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


if __name__ == "__main__":
    s = SLA()
    ee = bytes(s.mem(0, 4))
    if "--no-load" not in sys.argv:
        t = time.time(); load(s); print(f"loaded in {time.time() - t:.1f} s")
    print(f"ID {s.rr(21):08x}  status {s.rr(2):08x}  channels now {s.rr(1):08x}")
    assert s.rr(21) == ID, "our bitstream does not answer"
    bad = 0
    for v in (0, 0xFFFFFFFF, 0x12345678, 0xA5A55A5A):
        for _ in range(25):
            s.wr(3, v & 0xFFFFFF); bad += s.rr(3) != v & 0xFFFFFF
    print(f"register write/read: {bad} errors in 100")
    try:
        s.wr(20, 1)
        entries, rates = 0, []
        for div in (0, 0, 0, 1, 9):
            c = capture(s, 65536, div)
            bad += [v for v, _ in c] != list(range(len(c))) or any(n != 1 for _, n in c)
            entries += len(c); rates.append(s.rate)
        print(f"counter: {entries} entries in 5 captures, {bad} errors so far, USB {min(rates):.1f}-{max(rates):.1f} MB/s")
        s.wr(20, 2)
        c = capture(s, 131072)
        # the driver's smallest pre-trigger part (256 samples) comes on top
        bad += [v for v, _ in c] != list(range((131072 + 256) // 32)) or {n for _, n in c} != {32}
        c = capture(s, 1024, 0, 512, (0x1000, 0x1000, 0x1000))
        at = sum(n for v, n in c if v < 0x1000)
        print(f"trigger: {sum(n for _, n in c)} samples, trigger at sample {at} (want 512)")
        bad += at != 512
    finally:
        s.wr(20, 0)
    ok = bytes(s.mem(0, 4)) == ee
    print("EEPROM start unchanged" if ok else "EEPROM START DIFFERS")
    print("ALL OK" if not bad and ok else f"FAILED ({bad})")
    s.close()
