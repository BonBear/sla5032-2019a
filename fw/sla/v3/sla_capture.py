"""Capture with the SLA5032 (own bitstream) and save a file that PulseView opens.

    python sla_capture.py out.sr                              20 MS/s, 1 M samples, starts at once
    python sla_capture.py out.sr --rate 200M --samples 100k --trigger 0=r,3=1 --pre 25 --view

Trigger per channel: r = rising, f = falling, 1 = high, 0 = low. All conditions must hold in the same sample.
Rates are 500 or 400 MHz divided by a whole number (not 3). The analyzer stores 8192 changes; a busy signal ends the capture early
(this is reported). Our bitstream is loaded into the FPGA if needed. Nothing permanent is written to the analyzer.
"""
import argparse
import struct
import subprocess
import sys
import time
import zipfile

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
    """Returns ([(value, run length)], index of the trigger sample, number of samples lost to a full memory)"""
    bits = T.rate_bits(rate)
    if not bits:
        raise SystemExit("the rate must be 500 or 400 MHz divided by a whole number (1-131072, not 3)")
    if s.rr(21) != T.ID or s.rr(24) != bits[0]:
        print(f"loading the {bits[0]} MHz variant ..."); keep = s.rr(20) if s.rr(21) == T.ID else 0
        T.load(s, bits[0]); s.wr(20, keep)
    pre = (samples * pre_pct // 100 + 255) // 256 * 256 if trg[2] else 0
    end = pre + -(-(samples - pre) // 256) * 256
    c = T.capture(s, max(end, pre + 256), bits[1] + 1, pre, trg, timeout=1e9)
    total, after = sum(n for _, n in c), s.rr(23)
    at = total - after if trg[2] else 0
    have_pre = min(at, pre)
    drop = at - have_pre                                    # the device's smallest pre part may be longer than wanted
    out, left = [], samples
    for v, n in c:
        d = min(drop, n); drop -= d; n -= d
        n = min(n, left); left -= n
        if n:
            out.append((v, n))
    return out, have_pre, left


def save(name, runs, rate):
    meta = ["[global]", "sigrok version=0.6.0", "", "[device 1]", "capturefile=logic-1", "total probes=32",
            f"samplerate={rate} Hz", "total analog=0"] + [f"probe{i + 1}=CH{i}" for i in range(32)] + ["unitsize=4", ""]
    with zipfile.ZipFile(name, "w", zipfile.ZIP_DEFLATED, compresslevel=1) as z:
        z.writestr("version", "2")
        z.writestr("metadata", "\n".join(meta))
        buf, k = bytearray(), 1
        for v, n in runs:
            buf += struct.pack("<I", v) * n
            while len(buf) >= 4 << 20:
                z.writestr(f"logic-1-{k}", bytes(buf[:4 << 20])); del buf[:4 << 20]; k += 1
        if buf or k == 1:
            z.writestr(f"logic-1-{k}", bytes(buf))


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
    n = sum(k for _, k in runs)
    save(a.out, runs, a.rate)
    active = [i for i in range(32) if len({v >> i & 1 for v, _ in runs}) == 2]
    print(f"{n} samples = {n / a.rate * 1e3:.3f} ms, {len(runs)} entries stored -> {a.out}")
    if a.trigger[2]:
        print(f"trigger at {at / a.rate * 1e3:.3f} ms")
    if lost:
        print(f"NOTE: the memory was full, {lost} of the wanted samples are missing at the end")
    print("channels that changed:", ", ".join(f"CH{i}" for i in active) or "none",
          "| steady high:", ", ".join(f"CH{i}" for i in range(32) if all(v >> i & 1 for v, _ in runs)) or "none")
    if a.view:
        subprocess.Popen([PULSEVIEW, a.out])
