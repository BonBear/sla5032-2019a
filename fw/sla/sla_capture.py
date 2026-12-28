"""Capture with the SLA5032 (own bitstream) and save a file that PulseView opens.

    python sla_capture.py out.sr                              20 MS/s, 1 M samples, starts at once
    python sla_capture.py out.sr --rate 200M --samples 100k --trigger 0=r,3=1 --pre 25 --view

Trigger per channel: r = rising, f = falling, 1 = high, 0 = low. All conditions must hold in the same sample.
Rates are 500 or 400 MHz divided by a whole number (not 3). The analyzer has 256 MB: at least 64 M samples whatever the signals do. Our bitstream is loaded into the FPGA if needed. Nothing permanent is written to the analyzer.
"""
import argparse
import subprocess
import sys
import time
import zipfile

import numpy as np

import sla_test as T

PULSEVIEW = r"C:\Program Files\sigrok\PulseView\pulseview.exe"


def number(t):
    return round(float(t.rstrip("kKmM")) * {"k": 1e3, "m": 1e6}.get(t[-1].lower(), 1))


def triggers(text):
    val = edge = mask = 0
    for item in filter(None, text.split(",")):
        ch, c = item.lower().removeprefix("ch").split("=")
        b = 1 << int(ch)
        if not 0 <= int(ch) < 32 or c not in ("r", "f", "0", "1"):
            raise SystemExit(f"bad trigger: {item}")
        mask |= b
        val |= b if c in "r1" else 0
        edge |= b if c in "rf" else 0
    return val, edge, mask


def run(s, rate, samples, trg=(0, 0, 0), pre_pct=0):
    """Returns ((values, run lengths), index of the trigger sample, number of samples lost to a full memory)"""
    bits = T.rate_bits(rate)
    if not bits:
        raise SystemExit("the rate must be 500 or 400 MHz divided by a whole number (1-131072, not 3)")
    pre = (samples * pre_pct // 100 + 255) // 256 * 256 if trg[2] else 0
    end = pre + -(-(samples - pre) // 256) * 256
    v, n = T.capture(s, max(end, pre + 256), bits[1] + 1, pre, trg, timeout=1e9, base=bits[0])
    total, after = int(n.sum()), s.rr(23)
    at = total - after if trg[2] else 0
    have_pre = min(at, pre)
    drop = at - have_pre                                    # the device's smallest pre part may be longer than wanted
    end = np.clip(np.cumsum(n) - drop, 0, samples)          # cut the unwanted samples off both ends
    n = np.diff(end, prepend=0)
    return (v[n > 0], n[n > 0]), have_pre, samples - int(end[-1])


def save(name, runs, rate):
    meta = ["[global]", "sigrok version=0.6.0", "", "[device 1]", "capturefile=logic-1", "total probes=32",
            f"samplerate={rate} Hz", "total analog=0"] + [f"probe{i + 1}=CH{i}" for i in range(32)] + ["unitsize=4", ""]
    with zipfile.ZipFile(name, "w", zipfile.ZIP_DEFLATED, compresslevel=1) as z:
        z.writestr("version", "2")
        z.writestr("metadata", "\n".join(meta))
        v, n = runs
        end, total, size = np.cumsum(n), int(n.sum()), 1 << 20
        for k, a in enumerate(range(0, total, size), 1):
            b = min(a + size, total)
            i, j = np.searchsorted(end, a, "right"), np.searchsorted(end, b, "left") + 1
            e = np.clip(end[i:j], a, b)
            z.writestr(f"logic-1-{k}", np.repeat(v[i:j], np.diff(e, prepend=a)).astype("<u4").tobytes())


if __name__ == "__main__":
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("out"); a.add_argument("--rate", type=number, default=20_000_000)
    a.add_argument("--samples", type=number, default=1_000_000); a.add_argument("--trigger", type=triggers, default=(0, 0, 0))
    a.add_argument("--pre", type=int, default=10, help="percent before the trigger"); a.add_argument("--view", action="store_true")
    a.add_argument("--pattern", type=int, choices=(0, 1, 2, 3), default=0, help="1-3 = built-in counter instead of the channels")
    a = a.parse_args()
    if not 256 <= a.samples <= 64 << 20 or not 0 <= a.pre <= 90:
        raise SystemExit("samples: 256 to 67108864, pre: 0 to 90")
    s = T.SLA()
    try:
        if s.rr(21) != T.ID:
            print("loading the bitstream ..."); T.load(s)
        s.wr(20, a.pattern)
        if a.trigger[2]:
            print("waiting for the trigger, Ctrl+C stops ...")
        runs, at, lost = run(s, a.rate, a.samples, a.trigger, a.pre)
    except KeyboardInterrupt:
        sys.exit("stopped")
    finally:
        s.wr(20, 0); s.close()
    n = int(runs[1].sum())
    ones, zeros = int(np.bitwise_or.reduce(runs[0])), int(np.bitwise_and.reduce(runs[0]))
    save(a.out, runs, a.rate)
    active = [i for i in range(32) if (ones & ~zeros) >> i & 1]
    print(f"{n} samples = {n / a.rate * 1e3:.3f} ms, {len(runs[0])} changes stored -> {a.out}")
    if a.trigger[2]:
        print(f"trigger at {at / a.rate * 1e3:.3f} ms")
    if lost:
        print(f"NOTE: the memory was full, {lost} of the wanted samples are missing at the end")
    print("channels that changed:", ", ".join(f"CH{i}" for i in active) or "none",
          "| steady high:", ", ".join(f"CH{i}" for i in range(32) if zeros >> i & 1) or "none")
    if a.view:
        subprocess.Popen([PULSEVIEW, a.out])
