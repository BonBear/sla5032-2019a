"""Measure the ESP32-C3's known signals (main/main.c) with the analyzer and check every edge, SPI byte and UART character.

    python check.py [wiring 0-3] [COM7]

The eight wires (GPIO 6 7 10 4 0 1 5 3) go to the channels in WIRING. Last, all pins give the same clock, which shows the time between channels.
"""
import sys
import time
from pathlib import Path

import numpy as np
import serial
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "sla"))
import sla_capture as C                                                         # noqa: E402
import sla_test as T                                                            # noqa: E402

#          SCK MOSI CS fast clock, 1 MHz twice, pulses, UART
WIRING = ((1, 2, 3, 8, 15, 16, 24, 31), (4, 5, 6, 7, 9, 10, 11, 12), (13, 14, 17, 18, 19, 20, 21, 22), (23, 25, 26, 27, 28, 29, 30, 0))
USED = WIRING[0]
# Drive strength (0 on all other pins): with loose wires the strong settings disturb the neighbours (2-3: many false edges), the weakest is too slow for 80 MHz
#        analyzer rate, fast clock, SPI clock, UART baud, SPI drive strength, samples
CASES = [(500e6, 10e6, 20e6, 2e6, 0, 10 << 20), (400e6, 10e6, 20e6, 2e6, 0, 10 << 20), (500e6, 40e6, 40e6, 5e6, 0, 10 << 20),
         (400e6, 40e6, 40e6, 5e6, 0, 10 << 20), (500e6, 20e6, 80e6, 5e6, 1, 10 << 20), (400e6, 20e6, 80e6, 5e6, 1, 10 << 20),
         (100e6, 5e6, 10e6, 115200, 0, 8 << 20)]


class Capture:
    def __init__(self, runs, rate):
        self.v, n = runs
        self.start = np.concatenate(([0], np.cumsum(n)[:-1])); self.ns = 1e9 / rate; self.total = int(n.sum())

    def edges(self, ch):
        """Sample numbers of the channel's edges, and the level after each"""
        b = (self.v >> ch & 1).astype(np.int8); i = np.flatnonzero(np.diff(b)) + 1
        return self.start[i], b[i]

    def level(self, ch, at):
        return (self.v[np.searchsorted(self.start, at, "right") - 1] >> ch & 1).astype(np.uint8)


def clock(c, ch, hz):
    at, lev = c.edges(ch)
    if len(at) < 4:
        return f"CH{ch}: NO CLOCK", 1
    r = at[lev == 1]; period = np.diff(r) * c.ns; high = np.diff(at)[lev[:-1] == 1] * c.ns
    f = (len(r) - 1) / ((r[-1] - r[0]) * c.ns * 1e-9)
    bad = abs(f / hz - 1) > 1e-4 or np.abs(period - 1e9 / hz).max() > 2.01 * c.ns + 2 or abs(high.mean() - 5e8 / hz) > 4
    return (f"CH{ch}: {f / 1e6:.5f} MHz ({(f / hz - 1) * 1e6:+.0f} ppm), {len(r)} periods of {period.min():g}-{period.max():g} ns, "
            f"high {high.min():g}-{high.max():g} ns (mean {high.mean():.2f})"), int(bad)


# Edges are up to 4 ns off at the weakest drive strength: they are slow, and the threshold is not in the middle
def spi(c, hz):
    cs, lev = c.edges(USED[2]); sck, sl = c.edges(USED[0]); sck = sck[sl == 1]
    if not len(cs) or not len(sck):
        return "SPI: NO SIGNAL", 1
    a = cs[lev == 0]; b = cs[lev == 1]; b = b[b > a[0]]; a = a[:len(b)]
    i, j = np.searchsorted(sck, a), np.searchsorted(sck, b)
    wrong = int((j - i != 256).sum()); i = i[j - i == 256]
    if not len(i):
        return f"SPI: NO COMPLETE FRAME in {len(a)}, clocks per frame {np.unique(j)[:5]}", 1
    # up to 1 % may be split: a false edge on CS when two neighbours are fast at once (one split = two
    # wrong frames and one counter step; crosstalk, grows with the drive strength)
    d = np.packbits(c.level(USED[1], sck[i[:, None] + np.arange(256)]), axis=1).astype(np.int64)
    n = d[:, 0] << 24 | d[:, 1] << 16 | d[:, 2] << 8 | d[:, 3]
    k = np.arange(4, 32); bytes_bad = int((d[:, 4:] != (n[:, None] * 7 + k * 29) % 256).sum()); jumps = int((np.diff(n) != 1).sum())
    f = 255e9 / np.mean(sck[i + 255] - sck[i]) / c.ns
    return (f"SPI: {len(n)} frames = {len(n) * 32} bytes at {f / 1e6:.3f} MHz, wrong: {bytes_bad} bytes, {jumps} counter steps, "
            f"{wrong} frames with the wrong number of clocks"), int(bytes_bad or max(jumps, wrong / 2) > .01 * len(a) or abs(f / hz - 1) > .005)


def uart(c, baud):
    at, lev = c.edges(USED[7]); bit = 1e9 / baud / c.ns; out = bytearray(); frames = 0
    falls = at[lev == 0]
    if not len(falls):
        return "UART: NO SIGNAL", 1
    gap = np.flatnonzero(np.diff(at) > 10.5 * bit)              # begin after a pause, when we know that a start bit comes
    p = at[gap[0] + 1] if len(gap) else falls[0]; gaps = bool(len(gap))
    if not gaps:                                                # no pause: find the start bit whose frames all have a right stop bit
        for p in falls[:40]:
            if all(c.level(USED[7], int(p + (10 * k + 9.5) * bit)) for k in range(16)) and not any(c.level(USED[7], int(p + (10 * k + .5) * bit)) for k in range(16)):
                break
    while p + 10 * bit < c.total:
        x = c.level(USED[7], (p + (np.arange(10) + .5) * bit).astype(np.int64)); frames += int(x[0] != 0 or x[9] != 1)
        out.append(int(np.packbits(x[1:9], bitorder="little")[0]))
        k = np.searchsorted(falls, p + 9.4 * bit)
        if k == len(falls):
            break
        p = falls[k]
    lines = bytes(out).split(b"\r\n")[1:-1]
    try:
        n = [int(x.removeprefix(b"SLA5032 "), 16) for x in lines]; ok = all(len(x) == 16 for x in lines)
    except ValueError:
        n, ok = [], False
    bad = not n or not ok or any(b - a != 1 for a, b in zip(n, n[1:])) or frames
    return f"UART: {len(out)} characters at {baud:g} baud, {len(lines)} lines in a row, framing errors {frames}, e.g. {bytes(out[20:36])!r}", int(bool(bad))


def pulses(c):
    at, lev = c.edges(USED[6]); w = np.diff(at) * c.ns; l = lev[:-1]
    first = np.flatnonzero((l == 0) & (w > 9000)) + 1; first = first[first + 9 < len(w)]
    if not len(first):
        return "pulses: NO SIGNAL", 1
    whole = np.diff(first, append=first[-1] + 10) == 10         # two fast signals at once sometimes cut a pulse in two for 2 ns (crosstalk)
    broken = int((~whole).sum()); groups = len(first); first = first[whole]
    high = w[first[:, None] + np.arange(0, 10, 2)]; want = np.array([25, 37.5, 50, 100, 200])
    text = " ".join(f"{a:g}-{b:g}" for a, b in zip(high.min(0), high.max(0)))
    return f"pulses: {groups} groups, {broken} with a false edge, 25/37.5/50/100/200 ns measured as {text}", int(broken > groups * .005 or np.abs(high - want).max() > c.ns + 4)


def skew(c):
    a, la = c.edges(USED[4]); b, lb = c.edges(USED[5]); out = []
    for lev, name in ((1, "rising"), (0, "falling")):
        x, y = a[la == lev], b[lb == lev]; y = y[np.clip(np.searchsorted(y, x - 100e0 / c.ns), 0, len(y) - 1)]
        d = ((y - x) * c.ns)[1:-1]; out.append((name, d.min(), d.max(), d.mean()))
    return f"CH{USED[5]} after CH{USED[4]}: " + ", ".join(f"{n} {a:g} to {b:g} ns (mean {m:+.2f})" for n, a, b, m in out), int(max(max(abs(o[1]), abs(o[2])) for o in out) > max(5, 1.01 * c.ns))


def configure(p, clk, sp, baud, drive):
    send(p, f"k{clk:.0f}", f"s{sp:.0f}", f"u{baud:.0f}", f"d{drive}", "e0")


def send(p, *commands):
    """Waits for each answer: the ESP32 looks for commands only every 0.4 s when the UART is slow"""
    p.reset_input_buffer()
    for x in commands:
        p.write(x.encode() + b"\n"); t = time.time()
        while time.time() - t < 3 and f"ok {x}".encode() not in p.readline():
            pass
        assert time.time() - t < 3, f"the ESP32 did not answer {x}"
    time.sleep(.05)


def together(c, hz):
    """The same clock on all eight channels: no edge may be missing, and all must come within 4 ns of the average channel"""
    e = [c.edges(ch) for ch in USED]; out, bad = [], 0
    for lev in (1, 0):
        r = [at[l == lev] for at, l in e]; ref = r[0][2:-2]; near = []
        for x in r:
            if len(x) < 10:
                return "same clock: NO SIGNAL on " + ", ".join(f"CH{ch}" for ch, (at, _) in zip(USED, e) if len(at) < 20), 1
            k = np.searchsorted(x, ref - .25e9 / hz / c.ns); near.append(x[np.minimum(k, len(x) - 1)])
        d = (np.array(near) - np.mean(near, 0)) * c.ns; bad += np.abs(d).max() > 4 + c.ns; out.append(d.mean(1))
    n = [len(at) for at, _ in e]; bad += max(n) - min(n) > 2
    return (f"same {hz / 1e6:g} MHz clock, {min(n)}-{max(n)} edges, average time from the mean in ns, rising/falling: "
            + "  ".join(f"CH{ch} {a:+.1f}/{b:+.1f}" for ch, a, b in zip(USED, *out))), int(bad)


if __name__ == "__main__":
    USED = WIRING[int(next((a for a in sys.argv[1:] if a.isdigit()), 0))]
    p = serial.Serial(); p.port = next((a for a in sys.argv[1:] if a.startswith("COM")), "COM7"); p.baudrate = 115200; p.timeout = .3; p.dtr = p.rts = False; p.open()
    s, bad = T.SLA(), 0
    try:
        time.sleep(1); p.write(b"\nx1\n"); time.sleep(2); p.write(b"\n")   # restart: it may still give the same clock everywhere
        if s.rr(21) != T.ID:
            print("loading the bitstream ..."); T.load(s)
        s.wr(20, 0)
        for rate, clk, sp, baud, drive, samples in CASES:
            configure(p, clk, sp, baud, drive)
            runs, _, lost = C.run(s, round(rate), samples); c = Capture(runs, rate)
            print(f"--- {rate / 1e6:g} MS/s, {c.total} samples = {c.total * c.ns / 1e6:.2f} ms, {len(runs[0])} changes, {lost} lost")
            res = [clock(c, USED[3], clk), clock(c, USED[4], 1e6), clock(c, USED[5], 1e6), skew(c), pulses(c), spi(c, sp), uart(c, baud)]
            other = {ch: len(c.edges(ch)[0]) for ch in range(32) if ch not in USED}; other = {k: v for k, v in other.items() if v}
            res.append(("nothing lost", 0) if not lost else ("SAMPLES LOST", 1))
            for text, b in res:
                print("  ok  " if not b else "  BAD ", text); bad += int(b > 0)
            print("       channels without a signal, edges picked up from the neighbours:", other or "none")
        send(p, "a10000000", "d2", "e2")
        for rate in (500e6, 400e6):
            text, b = together(Capture(C.run(s, round(rate), 4 << 20)[0], rate), 10e6); bad += b
            print(f"--- {rate / 1e6:g} MS/s\n" + ("  BAD  " if b else "  ok   ") + text)
    finally:
        p.write(b"x1\n"); time.sleep(1.5); p.write(b"\n"); configure(p, *CASES[0][1:5]); s.close(); p.close()
    print("ALL OK" if not bad else f"{bad} BAD")
