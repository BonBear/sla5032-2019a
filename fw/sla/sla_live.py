"""Live view of all channels while wires are being moved. Ctrl+C stops.

    python sla_live.py [--seconds N]      prints a line when something changes: steady high channels, signals and spikes
"""
import sys
import time

import sla_capture as C
import sla_test as T


def look(s):
    runs, _, _ = C.run(s, 10e6, 200_000)                    # 20 ms with 0.1 us resolution
    (v, n), out = runs, []
    total = int(n.sum())
    for ch in range(32):
        b = v >> ch & 1; high = int(n[b == 1].sum())
        rises = int(((b[1:] == 1) & (b[:-1] == 0)).sum())
        if high == total:
            out.append(f"CH{ch} HIGH")
        elif high and high / max(rises, 1) <= 2:
            out.append(f"CH{ch} only spikes")
        elif high:
            out.append(f"CH{ch} SIGNAL, about {rises / total * 10e6:.0f} Hz, high {100 * high / total:.0f} %")
    return out


if __name__ == "__main__":
    end = time.time() + (float(sys.argv[sys.argv.index("--seconds") + 1]) if "--seconds" in sys.argv else 1e9)
    s, last = T.SLA(), None
    try:
        if s.rr(21) != T.ID:
            print("loading the bitstream ..."); T.load(s)
        s.wr(20, 0)
        print("Move the wire and watch. Ctrl+C stops.")
        while time.time() < end:
            now = look(s)
            key = [x.split(",")[0] for x in now]
            if key != last:
                print(time.strftime("%H:%M:%S"), "; ".join(now) or "all channels low", flush=True)
                last = key
    except KeyboardInterrupt:
        print("stopped")
    finally:
        s.close()
