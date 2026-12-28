"""Prove sigrok's own driver against the analyzer: sigrok-cli (copy with our libusbK.dll) loads the bitstream into an empty FPGA,
then captures the built-in counter at every rate, with and without trigger. Nothing permanent is written; the EEPROM is only read.

    python sigrok_test.py [folder]     folder = an unpacked and installed release package, instead of the repository
"""
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path
import numpy as np
R = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(R / "fw/sla")]
import sla_test as T                                                            # noqa: E402
PKG = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else None
CLI = (PKG / "sigrok" if PKG else R / "pulseview") / "sigrok-cli/sigrok-cli.exe"
ENV = dict(os.environ, SIGROK_FIRMWARE_DIR=str(PKG / "firmware" if PKG else R / "fw/sla/build/firmware"))
OUT = Path(tempfile.gettempdir()) / "sigrok_test.bin"
MHZ = 10**6


def cli(*args, timeout=60):
    OUT.unlink(missing_ok=True); t = time.time()
    p = subprocess.run([str(CLI), "-l", "3", "-d", "sysclk-sla5032", *args], env=ENV, capture_output=True, text=True, timeout=timeout)
    return p.returncode, (p.stdout + p.stderr).strip(), time.time() - t


def device(f):
    s = T.SLA()
    try:
        return f(s)
    finally:
        s.close()


def main():
    bad = 0
    ee = device(lambda s: bytes(s.mem(0, 32))[:32])
    device(lambda s: s.cmd([1])); time.sleep(0.2)                                # clears the FPGA
    rc, log, dt = cli("--config", "samplerate=100m", "--samples", "1024", "-O", "binary", "-o", str(OUT))
    n = OUT.stat().st_size // 4 if OUT.exists() else 0
    ident = device(lambda s: s.rr(21))
    ok = rc == 0 and n == 1024 and ident == T.ID; bad += not ok
    print(f"{'OK  ' if ok else 'FAIL'} sigrok loads an empty FPGA itself: rc {rc}, {n} samples, ID {ident:08x}, {dt:.1f} s {log[:300]}")
    try:
        import leftover
        device(lambda s: s.wr(20, 3))                                           # counter at 500 MHz, ahead of the rate divider
        rates = [500 * MHZ, 400 * MHZ, 250 * MHZ, 200 * MHZ, 100 * MHZ, 50 * MHZ, 25 * MHZ, 20 * MHZ, 10 * MHZ, 5 * MHZ, 2 * MHZ, MHZ, 500000, 200000, 100000]
        for rate, count, trg in [(r, 20000, None) for r in rates] + [(500 * MHZ, 10_000_000, None), (100 * MHZ, 100_000, "CH20=r"), (500 * MHZ, 1_000_000, "CH24=f")]:
            a = ["--config", f"samplerate={rate}" + (":captureratio=50" if trg else ""), "--samples", str(count), "-O", "binary", "-o", str(OUT)]
            rc, log, dt = cli(*a, *(["-t", trg] if trg else []))
            d = np.fromfile(OUT, "<u4") if OUT.exists() else np.zeros(0, "<u4")
            step = (400 if rate in (400 * MHZ, 200 * MHZ) else 500) * MHZ // rate
            want = count // 256 * 256                                           # sigrok's driver rounds down to whole 256
            ok = rc == 0 and want <= len(d) <= count and (np.diff(d) == step).all(); note = ""
            if trg:
                b, up = int(trg[2:4]), trg[-1] == "r"
                x = d >> b & 1; e = np.flatnonzero(np.diff(x.astype(int)) == (1 if up else -1)) + 1
                hit = len(e) > 0 and abs(int(e[np.abs(e - count / 2).argmin()]) - count / 2) <= 256
                ok &= bool(hit); note = f", edge at sample {e[:3]}"
            bad += not ok
            print(f"{'OK  ' if ok else 'FAIL'} {rate / MHZ:g} MS/s, {len(d)} of {count} samples{note}, {dt:.1f} s {'' if ok else log[:300]}", flush=True)
        def half():                                                             # part of a packet left
            leftover.half_packet(); device(lambda s: s.wr(20, 3))
        cases = [(f"stopped after {n} bytes", lambda n=n: leftover.leave(n)) for n in (512, 1 << 20, 5 << 20)] + [("FPGA cleared while sending", half)] * 6
        for name, spoil in cases:
            spoil(); res = []
            for i in range(2):
                rc, log, dt = cli("--config", "samplerate=500m", "--samples", "20000", "-O", "binary", "-o", str(OUT))
                n = OUT.stat().st_size // 4 if OUT.exists() else 0
                d = np.fromfile(OUT, "<u4", count=30000) if n else np.zeros(0, "<u4")
                ok = rc == 0 and n == 19968 and (np.diff(d) == 1).all(); bad += not ok; res.append(f"{'OK' if ok else 'FAIL'} {n} samples {dt:.1f} s")
            print(f"{name}: {', then '.join(res)}", flush=True)
    finally:
        device(lambda s: s.wr(20, 0)); OUT.unlink(missing_ok=True)
    same = device(lambda s: bytes(s.mem(0, 32))[:32]) == ee; bad += not same
    print("EEPROM start unchanged" if same else "EEPROM START DIFFERS"); print("ALL OK" if not bad else f"FAILED ({bad})")
    sys.exit(bool(bad))


if __name__ == "__main__":
    main()
