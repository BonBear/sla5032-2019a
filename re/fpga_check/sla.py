import struct, time, libusb_package, usb.core, usb.util, usb.backend.libusb1 as b1, usb.backend.libusb0 as b0
class SLA:
    def __init__(s):
        err=[]
        for name,be in (("libusb1",b1.get_backend(find_library=libusb_package.find_library)),("libusb0",b0.get_backend())):
            if be is None: continue
            d=usb.core.find(idVendor=0x2961,idProduct=0x66B0,backend=be)
            if d is None: err.append(name+": not found"); continue
            try:
                if name=="libusb0": d.set_configuration(1)
                usb.util.claim_interface(d,0); s.d=d; s.backend=name; break
            except usb.core.USBError as e: err.append(f"{name}: {e}")
        else: raise SystemExit("cannot open SLA5032: "+"; ".join(err))
        s.drain()
    def drain(s):
        for n in range(8):
            try: s.d.read(0x88,512,timeout=100)
            except usb.core.USBError: return n
    def cmd(s,p): assert s.d.write(4,bytes(p),timeout=5000)==len(p)
    def rr(s,r): s.cmd([3,r*4,4]); return struct.unpack('>I',bytes(s.d.read(0x88,512,timeout=3000)))[0]
    def wr(s,r,v): s.cmd([4,r*4,4]+list(struct.pack('>I',v)))
    def mem(s,a,n): s.cmd([5,a>>8,a&255,n]); return bytes(s.d.read(0x88,512,timeout=3000))
    def close(s): usb.util.release_interface(s.d,0); usb.util.dispose_resources(s.d)
