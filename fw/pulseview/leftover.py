"""Leaves the USB buffer in a bad state on purpose, as when a program is stopped in the middle of a read-out."""
import sys
import threading
import time
from pathlib import Path
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "sla")]
import sla_test as T                                                            # noqa: E402


def begin(s):
    """Capture, then ask for 6 MB without reading them"""
    real = T.read
    try:
        T.read = lambda s: None
        T.capture(s, 1 << 20)
    finally:
        T.read = real
    s.wr(5, 8); s.wr(5, 0x28); s.cmd([7, 3]); s.wr(3, T.CHUNK); T.bit(s, 4, 0); T.bit(s, 4, 1)


def leave(n=1 << 20):
    """Stops after n bytes: whole packets are left"""
    s = T.SLA()
    try:
        begin(s); s.d.read(0x86, n, timeout=2000)
    finally:
        s.close()


def half_packet(reload=True):
    """Clears the FPGA while data is flowing: part of a packet is left in the FX2, where the PC cannot see it. Then loads it again."""
    s = T.SLA()

    def reader():
        try:
            s.d.read(0x86, T.CHUNK * 2, timeout=1000)
        except T.usb.core.USBError:
            pass
    try:
        begin(s)
        t = threading.Thread(target=reader); t.start(); time.sleep(0.05); s.cmd([1]); t.join()
        if reload:
            T.load(s)
    finally:
        s.close()
