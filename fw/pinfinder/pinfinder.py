"""Load the pin finder bitstreams (temporarily) and report what every bank 0/2 ball is connected to.

    python pinfinder.py --selftest     decode a simulated frame, no hardware needed
    python pinfinder.py --fx2-only     check the FX2 side without loading any bitstream
    python pinfinder.py                full run -> result.csv and a summary
    python pinfinder.py --channels     guided: put 3.3 V on one channel at a time -> channels.csv
    python pinfinder.py --channels --otii  the same, with an Otii Arc as the 3.3 V source (20 mA limit)
    python pinfinder.py --channels-test  the same, but the FX2 plays the user with FLAGB and FLAGC

Volatile only: runs lab.bin from FX2 RAM, loads the FPGA, then puts the original FX2 firmware back.
Refuses to load a bitstream unless ISE's own pad report shows sdo and beat as the only outputs.
"""
import os
import csv
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent.parent / "re/fpga_check/lab"))
PINS = list(csv.DictReader((HERE / "pins.csv").open()))
N = len(PINS)
NBYTES = (88 + 3 * N + 7) // 8
OUTPUTS = {"sdo": "P4", "beat": "N5"}
GATE = 0.055                                    # two counter gates (2 x 21 ms) and some margin


def parse(data):
    """Frame bytes -> dict, or None if the magic word is missing."""
    v = int.from_bytes(data, "big") >> (8 * len(data) - 88 - 3 * N)
    mask = (1 << N) - 1
    if v >> (56 + 3 * N) != 0xA55A5032 or (v >> (40 + 3 * N)) & 0xFF != N:
        return None
    return dict(sel=v >> (48 + 3 * N) & 0xFF, fast=256 * (v >> (16 + 3 * N) & 0xFFFFFF), slow=v >> (3 * N) & 0xFFFF,
                value=v >> (2 * N) & mask, seen1=v >> N & mask, seen0=v & mask)


def pad_directions(pull):
    """Ball -> (signal, direction) from ISE's pad report."""
    out = {}
    for line in (HERE / f"build/{pull}.pad").read_text(errors="replace").splitlines():
        c = [x.strip() for x in line.split("|")]
        c = c[1:] if c and not c[0] else c
        if len(c) > 5 and c[1] and c[4] in ("INPUT", "OUTPUT", "BIDIR", "TRISTATE"):
            out[c[0]] = (c[1], c[4])
    return out


def bitstream(pull):
    d = pad_directions(pull)
    drivers = {sig: ball for ball, (sig, way) in d.items() if way != "INPUT"}
    if drivers != OUTPUTS or len(d) != N + 5:
        sys.exit(f"refusing to load {pull}: driving balls {drivers}, {len(d)} balls in use")
    raw = (HERE / f"build/pinfinder_{pull}.bit").read_bytes()
    return raw[raw.index(bytes.fromhex("AA995566")):]


def bits(mask):
    return {i for i in range(N) if mask >> i & 1}


def names(s):
    return ", ".join(PINS[i]["ball"] + (f" ({PINS[i]['known_net']})" if PINS[i]["known_net"] else "") for i in sorted(s)) or "-"


def selftest():
    # printed by tb.v: right-aligned 307 bits, ball 5 toggles, the others hold a fixed pattern
    v = int("52ad281902a48000020229c8d159e26af37bc040e468acf13579bde0246dcba9876543210fefc", 16)
    f = parse((v << (8 * NBYTES - 88 - 3 * N)).to_bytes(NBYTES, "big"))
    fixed = 0x1234567_89ABCDEF0123 & ((1 << N) - 1)
    assert f and f["sel"] == 5 and f["slow"] == 1107 and f["fast"] == 1024, f
    assert (f["value"] ^ fixed) & ~(1 << 5) == 0 and f["seen1"] & f["seen0"] == 1 << 5
    assert parse(bytes(NBYTES)) is None and parse(b"\xff" * NBYTES) is None
    print("selftest OK")


def otii_on():
    """3.3 V, 20 mA from the Otii Arc. The setpoint is confirmed before the output is switched on."""
    sys.path.insert(0, os.environ["OTII_TOOLS"])       # folder with otii_power.py
    import otii_power
    import json
    core = otii_power.Core()
    try:
        core.main_off()
        otii_power.send(core.h, f"device {core.arc} set_float mainvolt 3.3")
        otii_power.send(core.h, f"device {core.arc} set_float maxcur 0.02")
        time.sleep(1)
        otii_power.read(core.h, 0.3)
        volts = []
        for line in otii_power.read(core.h, 3).splitlines():
            try:
                m = json.loads(line)
            except ValueError:
                continue
            if m.get("type") == "monitor" and m["data"]["device_id"] == core.arc:
                c = m["data"]["channels"]
                volts.append(dict(zip(c[::2], c[1::2]))[1])
        if not volts or not all(3.2 < v < 3.4 for v in volts):
            raise SystemExit(f"Otii setpoint not confirmed ({volts}), output stays off")
        otii_power.send(core.h, f"device {core.arc} set_bool main on")
        time.sleep(0.5)
        print(f"Otii ON: {volts[-1]:.2f} V, limit 20 mA")
    except BaseException:
        core.main_off()
        core.close()
        raise

    def check():
        otii_power.read(core.h, 0.001)               # keep the pipe empty
        if core.new_alerts():
            raise SystemExit("\nOVER-CURRENT: the Otii cut the output. The wire is probably on a GND pin. Move it and start again.")

    def off():
        core.main_off()
        core.close()
        print("Otii OFF")
    return check, off


def channels(frame, fake=None, check=lambda: None, count=32):
    """Ask for one channel at a time and note which ball goes high. fake(k) drives FLAGB (1), FLAGC (2) or none (3),
    so the test must find L10, then R7, then skip the third."""
    import msvcrt

    def poll():
        """Balls that were high in every one of 6 frames (about 0.1 s), and all that were high at some point."""
        check()
        fs = []
        for _ in range(6):
            fs.append(frame())
            time.sleep(0.015)
        steady, some = fs[0]["value"], 0
        for f in fs[1:]:                             # the flags of the first frame reach back before this poll
            steady &= f["value"] & ~f["seen0"]
            some |= f["seen1"]
        return bits(steady), bits(some)

    if fake:
        fake(3)
    base = {i for i in range(N) if (PINS[i]["known_net"] and not fake) or PINS[i]["ball"] == "T10"}  # T10 is weakly high by itself
    base |= poll()[1] if fake else set()
    csv_path = HERE / ("channels_test.csv" if fake else "channels.csv")
    old = {}
    if csv_path.exists() and not fake:               # continue where the last run stopped
        by_ball = {q["ball"]: i for i, q in enumerate(PINS)}
        for row in csv.DictReader(csv_path.open()):
            old.setdefault(int(row["channel"]), set()).add(by_ball[row["ball"]])
    print("Known signals, ignored:", names(base))
    print("Put 3.3 V on the channel named below, hold for half a second, let go.")
    print("Keys: S = skip this channel, B = back one, Q = quit (always quit with Q or Ctrl+C so the original firmware returns).\n")
    found, ch, last_ch = old, 0, (3 if fake else count)
    while ch < last_ch:
        if ch in old and not fake:
            print(f"CH{ch}: {names(found[ch])} (from the last run, delete channels.csv to start over)")
            old = {k: v for k, v in old.items() if k != ch}
            ch += 1
            continue
        print(f"CH{ch}: ", end="", flush=True)
        if fake:
            fake(ch + 1)
        t0, hit = time.time(), set()
        while True:
            key = msvcrt.getwch().lower() if msvcrt.kbhit() else ""
            if key in ("s", "b", "q", "\x03") or (fake and time.time() - t0 > 5):
                break
            hit = poll()[0] - base - set().union(*found.values())      # a wire left on a finished channel is ignored
            if hit:
                break
        if key in ("q", "\x03"):
            print("stopped")
            break
        if key == "b":
            print("back")
            ch = max(0, ch - 1)
            found.pop(ch, None)
            continue
        if not hit or key:
            print("skipped")
            ch += 1
            continue
        found[ch] = hit
        print(names(hit) + ("   <- more than one ball!" if len(hit) > 1 else ""), flush=True)
        if fake:
            fake(3)
        ch += 1
        with csv_path.open("w", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(["channel", "ball", "bank", "pad", "function"])
            for c, h in sorted(found.items()):
                for i in sorted(h):
                    w.writerow([c] + [PINS[i][k] for k in ("ball", "bank", "pad", "function")])
    print(f"\n{len(found)} channels found")
    return found


def main():
    import pin_test_lib as t

    fx2_only, test = "--fx2-only" in sys.argv, "--channels-test" in sys.argv
    watch = test or "--channels" in sys.argv
    streams = {} if fx2_only else {p: bitstream(p) for p in (("float",) if watch else ("up", "down"))}
    s = t.start()
    d = s.d
    W = lambda reg, val: t.ask(d, ord("W"), reg >> 8, reg & 0xFF, val)           # noqa: E731
    raw_frame = lambda sel=0: t.ask(d, ord("X"), NBYTES, sel)                    # noqa: E731

    def frame(sel=0):
        r = raw_frame(sel)
        f = parse(r)
        if not f:
            raise RuntimeError("no valid frame: " + r.hex())
        return f

    def active():
        f = frame()
        return bits(f["seen1"] & f["seen0"])

    def ctl(level):                              # GPIF idle state of CTL0-2 (FLAGA-C): outputs of the FX2 in every mode
        W(0xE6C3, 0x00)
        W(0xE6C2, level)
        W(0xE601, 0xC2)

    def run(action):
        """Balls that moved during action. The bus is quiet in between, so 'moved' means caused by it."""
        frame()
        action()
        return active()

    def stimuli():
        out = {"PKTEND (PA6)": run(lambda: t.ask(d, ord("F"), 0, 0x40, 0, 1)),
               "I2C SCL/SDA": run(lambda: t.ask(d, ord("I")))}
        for k in range(16):                          # 2 us pulses, both polarities, on one FD line at a time
            pulse = lambda k=k: [t.ask(d, ord("F"), 1 if k < 8 else 3, 1 << k % 8, v, 1) for v in (0, 1)]  # noqa: E731
            out[f"FD{k}"] = run(pulse)
        ctl(0)
        for k in range(3):
            out[f"FLAG{'ABC'[k]} (CTL{k})"] = run(lambda k=k: (ctl(1 << k), ctl(0)))
        W(0xE601, 0xC0)
        # IFCLK as output for ~2 us only: nothing else should drive it (U10 is 100 MHz, IFCLK takes 48 at most), but be careful
        out["IFCLK"] = run(lambda: t.ask(d, ord("J"), 0xE6, 0x01, 0xE0))
        return out

    try:
        if fx2_only:
            t0 = time.time()
            r = raw_frame()
            print(f"X: {len(r)} bytes in {1000 * (time.time() - t0):.1f} ms, valid frame: {parse(r) is not None} (expected False, FPGA is empty)")
            i2c = t.ask(d, ord("I"))
            print("I: ACK from", [hex(a) for a, v in enumerate(i2c) if v & 2 and v != 0xEE])
            ctl(0), ctl(7), ctl(0), W(0xE601, 0xC0)
            print("W: OK, FX2 still answers:", len(t.ask(d, ord("P"))) > 0)
            return
        res = {}
        for pull, data in streams.items():
            t.ask(d, ord("S"), 0x0B, 0x0B, 1)
            t.ask(d, ord("C"))
            t.shift(d, data)
            t.ask(d, ord("S"), 0x08, 0x08, 5)
            frame()
            print(f"{pull}: own bitstream runs and answers")
            if watch:
                n = int(sys.argv[sys.argv.index("--count") + 1]) if "--count" in sys.argv else 32
                if "--otii" in sys.argv:
                    check, off = otii_on()
                    try:
                        channels(frame, None, check, n)
                    finally:
                        off()
                else:
                    channels(frame, (lambda k: ctl(1 << k)) if test else None, count=n)
                return
            time.sleep(0.05)
            frame()
            time.sleep(0.2)
            f = frame()
            moving = bits(f["seen1"] & f["seen0"])
            freq = {}
            for i in sorted(moving):
                frame(i)
                time.sleep(GATE)
                g = frame(i)
                assert g["sel"] == i
                freq[i] = (g["fast"], g["slow"])
            stim = stimuli()
            idle = bits(frame()["value"])            # address an unused I2C device and stop halfway: SCL is held low
            W(0xE678, 0x80)
            W(0xE679, 0x10 << 1)
            time.sleep(0.002)
            held = bits(frame()["value"])
            W(0xE678, 0x40)
            time.sleep(0.002)
            after = bits(frame()["value"])
            scl = {i: (i in idle, i in held, i in after) for i in stim["I2C SCL/SDA"] - moving}
            fd1 = {(v, n): names(run(lambda: t.ask(d, ord("F"), 1, 2, v, 1))) for v in (0, 1) for n in range(3)}
            periods = 122
            r = t.ask(d, ord("B"), periods)          # internal clock / 65536 against the FX2 crystal
            clk = (r[0] << 8 | r[1]) * 65536 / (periods * 65536 * 12 / 48e6)
            res[pull] = dict(clk=clk, scl=scl, fd1=fd1, value=bits(f["value"]), moving=moving, freq=freq, stim=stim)
    except KeyboardInterrupt:
        return
    finally:
        t.finish(s)

    up, down = res["up"], res["down"]
    rows = []
    for i, p in enumerate(PINS):
        a, b = i in up["value"], i in down["value"]
        kind = ("moving" if i in up["moving"] & down["moving"] else "moving in one run" if i in up["moving"] | down["moving"]
                else "floating" if a and not b else "held high" if a and b else "held low" if not a and not b else "odd")
        stim = [n for n in up["stim"] if i in up["stim"][n] & down["stim"][n] and i not in up["moving"] | down["moving"]]
        rows.append({**p, "state": kind, "reacts_to": "; ".join(stim),
                     "edges_per_gate": max(up["freq"].get(i, (0, 0))), "gate_clocks": 1 << 20})
    with (HERE / "result.csv").open("w", newline="") as fh:
        w = csv.DictWriter(fh, rows[0].keys())
        w.writeheader()
        w.writerows(rows)
    for kind in dict.fromkeys(r["state"] for r in rows):
        print(f"{kind:18s}", names({int(r["bit"]) for r in rows if r["state"] == kind}))
    print()
    for n in up["stim"]:
        print(f"{n:18s}", names({int(r["bit"]) for r in rows if n in r["reacts_to"]}))
    for r in rows:
        if r["edges_per_gate"]:
            f = [res[p]["freq"][int(r["bit"])][0] * res[p]["clk"] / 2**20 / 1e6 for p in res if int(r["bit"]) in res[p]["freq"]]
            print(f"{r['ball']}: {', '.join(f'{x:.3f}' for x in f)} MHz (internal clock {', '.join(f'{res[p]["clk"] / 1e6:.3f}' for p in res)} MHz, measured against the FX2 crystal)")
    for p in res:
        print(p, "I2C idle/held/after:", {PINS[i]["ball"]: v for i, v in res[p]["scl"].items()}, "-> SCL is the one held low")
        for (v, n), who in res[p]["fd1"].items():
            print(p, f"FD1 pulsed to {v}, try {n}:", who)


if __name__ == "__main__":
    selftest() if "--selftest" in sys.argv else main()
