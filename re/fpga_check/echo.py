# Read-only: does READ_REG just echo the FX2's scratch buffer?
from sla import SLA
s=SLA()
for a in (0x0000,0x0010,0x0123,0x0A00):
    m=s.mem(a,4); print(f"EEPROM[{a:04X}] = {m.hex()}   then  " + "  ".join(f"reg{r}={s.rr(r):08x}" for r in (2,1,0,5)))
s.close()
