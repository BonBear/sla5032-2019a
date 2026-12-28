# Volatile FPGA config upload with timing variants. EEPROM is only read.
import sys, time
from sla import SLA
raw=open(sys.argv[1],'rb').read(); off=0x69
assert raw[off:off+4]==bytes.fromhex('AA995566')
body=raw[off:]
def probe(s,tag):
    out=[]
    for a in (0x0000,0x0010):
        m=s.mem(a,4).hex(); out.append((m,[f"{s.rr(r):08x}" for r in (2,1,0,5)]))
    alive=any(v!=m for m,vs in out for v in vs)
    print(f"{tag:42s} {'*** FPGA ANSWERS ***' if alive else 'no answer (echo)'}  {out}",flush=True)
    return alive
def upload(s,delay,lead,tail,chunk):
    data=b'\xff'*lead+body+b'\xff'*tail
    t=time.time(); s.cmd([1])
    if delay: time.sleep(delay)
    for i in range(0,len(data),chunk):
        c=data[i:i+chunk]; s.cmd([2,len(c)]+list(c))
    t=time.time()-t; time.sleep(0.2); return t
s=SLA(); probe(s,"before")
for name,delay,lead,tail,chunk in [("A sigrok timing",0,256,0,250),("B 100ms after PROG_B",0.1,256,0,250),("C 100ms + 4096 trailing clocks bytes",0.1,256,4096,250),("D 500ms + small chunks 60 + tail",0.5,64,4096,60)]:
    t=upload(s,delay,lead,tail,chunk)
    if probe(s,f"{name} ({t:.2f}s)"): break
s.close()
