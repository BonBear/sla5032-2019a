"""The ESP32-C3's signals (main/main.c): triggers on real edges, and sigrok's own SPI and UART decoders through our DLL.

    python sigrok_check.py
"""
import re
import sys
import time
from pathlib import Path

import numpy as np
import serial
sys.path[:0] = [str(Path(__file__).resolve().parent.parent / "pulseview")]
import check as K                                                               # noqa: E402
import sigrok_test as G                                                         # noqa: E402

p=serial.Serial(); p.port="COM7"; p.baudrate=115200; p.timeout=.3; p.dtr=p.rts=False; p.open(); time.sleep(1); p.write(b"\n")
K.configure(p,10e6,20e6,2e6,0)
s=K.T.SLA(); bad=0
for name,trg,ch,lev in (("CS falling","3=f",3,0),("CH24 rising","24=r",24,1),("CH16 rising while CS low","16=r,3=0",16,1),("UART start","31=f",31,0)):
    for rate in (500e6,400e6):
        runs,at,lost=K.C.run(s,round(rate),1<<20,K.C.triggers(trg),25); c=K.Capture(runs,rate); e,l=c.edges(ch); hit=e[l==lev]
        d=int(hit[np.abs(hit-at).argmin()]-at); ok=abs(d)<=1 and ("3=0" not in trg or c.level(3,at)==0); bad+=not ok
        print("ok  " if ok else "BAD ",f"trigger {name} at {rate/1e6:g} MS/s: sample {at}, nearest such edge {d:+d} samples away")
s.close()
base=["--config","samplerate=500m","--samples","5000000"]
def sig(*a):
    rc,log,dt=G.cli(*base,*a); assert rc==0,(rc,log[-600:]); return log
o=sig("-P","spi:clk=CH1:mosi=CH2:cs=CH3","-A","spi"); x=[int(v,16) for v in re.findall(r'spi-1: "([0-9A-F]{2})"\s*$',o,re.M)]
def frames(x):
    best=(0,0)
    for off in range(32):
        f=np.array(x[off:off+(len(x)-off)//32*32],dtype=np.int64).reshape(-1,32)
        n=f[:,0]<<24|f[:,1]<<16|f[:,2]<<8|f[:,3]; g=((f[:,4:]==(n[:,None]*7+np.arange(4,32)*29)%256).all(1)).sum()
        best=max(best,(int(g),len(f)))
    return best
g=frames(x); ok=g[0]==g[1]>20; bad+=not ok; print("ok  " if ok else "BAD ",f"sigrok SPI decoder: {len(x)} bytes, {g[0]} of {g[1]} frames right")
o=sig("-P","uart:rx=CH31:baudrate=2000000:format=ascii","-A","uart=rx-data"); t="".join(re.findall(r'uart-1: "(.+?)"\s*$',o,re.M)).replace("[0D]","\r").replace("[0A]","\n")
n=[int(v,16) for v in re.findall(r"SLA5032 ([0-9a-f]{8})\r\n",t)]; ok=len(n)>20 and all(b-a==1 for a,b in zip(n,n[1:])); bad+=not ok
print("ok  " if ok else "BAD ",f"sigrok UART decoder: {len(n)} lines in a row, {t[20:60]!r}")
print("ALL OK" if not bad else f"{bad} BAD")
