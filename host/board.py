#!/usr/bin/env python3
"""Talk to AURA on the Tang Nano 9K through its serial bridge.   pip install pyserial
  board.py PORT id                          read status
  board.py PORT uart  [--pin uo0]           send test bytes from thread 1 (check with a CP2102 or the logic analyser)
  board.py PORT eeprom [--addr 0] [--dev 0xA0]           random read of an EEPROM, two address bytes; --abytes 1 for a 24C02 (SCL uio0, SDA uio1)
  board.py PORT i2c-map  --out file.csv     global limit, per-edge limits and failure counts for the EEPROM
  board.py PORT flash                       read the SPI flash identity (SCK uo1, MOSI uo2, MISO ui1, CS uo3)
  board.py PORT spi-map  --out file.csv     limits for the eight command bits
  board.py PORT edges  --delay 20 --edge 3  repeat one EEPROM read for the logic analyser, with one edge moved
Frames: one length byte, then the SPI frame; the same number of bytes comes back."""
import argparse,csv,sys,time
import aura_frames as F, characterize as K
from aura_asm import *
CLK=27e6
class Board:
    def __init__(s,port,baud=115200):
        import serial; s.p=serial.Serial(port,baud,timeout=2); s.drain()
    def drain(s,quiet=.5,limit=20):
        """The board's USB chip can hold old bytes from an earlier design. Read until the line has been quiet for a while."""
        n=0; end=time.time()+limit; last=time.time()
        while time.time()-last<quiet:
            k=len(s.p.read(s.p.in_waiting)) if s.p.in_waiting else 0; n+=k
            if k: last=time.time()
            if time.time()>end: raise IOError("the port keeps sending data: load the AURA bitstream again")
            time.sleep(.01)
        s.drained=n
    def xfer(s,f):
        f=bytes(f); s.p.write(bytes([len(f)])+f); r=s.p.read(len(f))
        if len(r)!=len(f): raise IOError("no reply from the bridge: check port, baud rate and reset")
        return r
    def frames(s,fs):
        for f in fs: s.xfer(f if len(f)<=255 else f)
    def run(s,g):
        try: f=next(g)
        except StopIteration as e: return e.value
        while True:
            r=s.xfer(f)
            try: f=g.send(r)
            except StopIteration as e: return e.value
    def load(s,words,pads,table=(),drive=()):
        s.xfer(F.control(0,1)); s.xfer(F.control(0))
        full={a:words.get(a,7<<12|(a&~127)) for a in range(512) if a in words or a%128==0}
        for f in F.program(full):
            a=f[1]<<8|f[2]; d=f[3:]
            for i in range(0,len(d),240): s.xfer(bytes([0x10,(a+i//2)>>8,(a+i//2)&255])+d[i:i+240])
        for (t,p),pad in pads.items(): s.xfer(F.connect(pad,t,p,int(pad in drive)))
        s.frames(table); s.xfer(F.control(1))
I2C={(0,0):"uio0",(0,1):"uio1"}; SPI={(2,0):"uo1",(2,1):"uo2",(2,2):"ui1",(2,3):"uo3"}
def main():
    a=argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter); a.add_argument("port"); a.add_argument("cmd"); a.add_argument("--pin",default="uo0"); a.add_argument("--addr",type=lambda x:int(x,0),default=0); a.add_argument("--dev",type=lambda x:int(x,0),default=0xA0); a.add_argument("--abytes",type=int,default=2); a.add_argument("--out",default="aura.csv")
    a.add_argument("--slow",action="store_true",help="board runs the 3.375 MHz build"); a.add_argument("--khz",type=float,default=400); a.add_argument("--tries",type=int,default=50); a.add_argument("--delay",type=int,default=20); a.add_argument("--edge",type=int,default=0); o=a.parse_args(); b=Board(o.port)
    global CLK
    if o.slow: CLK=27e6/8; o.khz=min(o.khz,20)
    if o.cmd=="id": print(F.parse_status(b.xfer(F.status()))); return
    if o.cmd=="uart":
        b.load(uart_tx(128,round(CLK/(9600 if o.slow else 115200))),{(1,0):o.pin}); b.run(K.transact(1,b"AURA\r\n",0)); print("sent at",9600 if o.slow else 115200,"baud on",o.pin); return
    Q=round(CLK/(o.khz*1e3)/4); READ=[o.dev]+([o.addr>>8] if o.abytes==2 else [])+[o.addr&255,o.dev|1]; AK=(1<<len(READ))-1; H=12 if not o.slow else 20; CMD=[0x9F,0,0,0]
    b.load({**i2c_read(0,Q,o.abytes),**spi_frame(256,H,4)},{**I2C,**SPI},F.choose({DATA:1})); b.xfer(F.profile(1,0)); b.xfer(F.experiment(None)); time.sleep(.01)
    if o.cmd in("eeprom","i2c-map","edges"):
        r=[b.run(K.transact(0,READ,2)) for _ in range(20)]; print("acknowledge bits",r[0][0]&AK,"(0 = all good)  data",hex(r[0][1]),"  20 reads equal:",len({(x[0]&AK,x[1]) for x in r})==1)
        if o.cmd=="eeprom": return
        if r[0][0]&AK: sys.exit("The part does not answer without any delay. Check wiring, pull-ups and address first.")
        good=[(0,AK),r[0][1]]
        if o.cmd=="edges":
            b.xfer(F.profile(1,o.delay))
            while True: b.xfer(F.experiment(o.edge)); b.run(K.transact(0,READ,2)); time.sleep(.02)
        th,data,edges=0,READ,range(8*len(READ))
    else:
        r=b.run(K.transact(2,CMD,4)); print("identity",[hex(x) for x in r[1:]]); 
        if o.cmd=="flash": return
        good=[(0,0)]+r[1:]; th,data,edges=2,CMD,range(8)
    t=time.time(); g,_=b.run(K.limit(th,data,good,0,63,None,o.tries)); print(f"all edges together: passes up to {g} clocks = {g/CLK*1e9:.0f} ns")
    m=b.run(K.edge_map(th,data,good,63,edges,o.tries)); rows=[]
    for e,v in m.items():
        c=b.run(K.sweep(th,data,good,range(max(0,v-3),min(63,v+4)),o.tries,e)); rows.append([e,data[e//8]>>(7-e%8)&1,v,round(v/CLK*1e9,1)]+[f"{d}:{n}" for d,n in c.items()]); print(rows[-1])
    csv.writer(open(o.out,"w",newline="")).writerows([["edge","bit","last passing delay (clocks)","ns",f"delay:failures of {o.tries} ..."]]+rows); print("saved",o.out,f"in {time.time()-t:.1f} s. 63 means no failure was seen.")
if __name__=="__main__": main()
