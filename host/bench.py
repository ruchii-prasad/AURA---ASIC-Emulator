#!/usr/bin/env python3
"""Same measurements on two FPGA builds. AURA times its own pads, so most results are exact clock counts that a simulation predicts.
  bench.py PORT run --name frozen --bitstream fpga/build/aura.fs --out frozen.json [--slow] [--repeat 20]
  bench.py compare frozen.json r1.json        prints every difference, exit code 1 if there is one
Three jumper wires: uo4 (FPGA pin 55) to ui0 (33), uo5 (56) to ui2 (35), uo2 (53) to ui1 (34). Nothing else on uio4-uio7 (pins 29-32).
A result file is evidence only together with the bitstream hash it holds and a photo or analyser capture of the setup."""
import argparse,hashlib,json,random,sys,time
import aura_frames as F
from aura_asm import *
B=[128*k for k in range(4)]
def load(words,pads,drive=(),table=()):
    yield F.control(0,1); yield F.control(0); yield bytes([0x30,0])+bytes(20)      # a core reset keeps old pad connections, so clear all 20
    full={**{b:7<<12|b for b in B},**words}
    for f in F.program(full):
        a=f[1]<<8|f[2]; d=f[3:]
        for i in range(0,len(d),240): yield bytes([0x10,(a+i//2)>>8,(a+i//2)&255])+d[i:i+240]
    for (t,p),pad in pads.items(): yield F.connect(pad,t,p,int(pad in drive))
    for f in table: yield f
    yield F.control(1)
def take(t,n,tries=2000):
    o=[]
    while len(o)<n and tries:
        c=F.parse_status((yield F.status(t)))["rx_level"]; tries-=1
        if c: o+=list((yield F.receive(t,c))[2:])
    return o
def identity(rep): r=F.parse_status((yield F.status())); return dict(id=r["id"])
def overlay_delay(rep):
    """One thread raises a tagged edge on uio4 and times it on the same pad. The reading must grow by exactly one per step of delay."""
    o={}
    for name,first,ev in (("rise",0,RISE),("fall",1,FALL)):
        p=prog(0,['s',setp(1,first),pull(),wdl(60),clr(ev),setp(1,1-first,tag=1),wev(ev,1),push(),jmp('s')]); yield from load(p,{(0,0):"uio4"},("uio4",),F.choose({1:1})); L=[]
        for d in range(64):
            yield F.profile(1,d); v=set()
            for _ in range(rep): yield F.send(0,[0]); v|=set((yield from take(0,1)))
            L.append(sorted(v))
        o[name]=L
    return o
def single_edge(rep):
    """Four tagged edges, only number N may be late. Four, because a fifth reading would stall the thread on a full queue."""
    p=prog(0,[setp(1,0),'s',pull()]+[x for i in range(2) for x in (wdl(60),clr(RISE),setp(1,1,tag=1),wev(RISE,1),push(),wdl(60),clr(FALL),setp(1,0,tag=1),wev(FALL,1),push())]+[jmp('s')]); yield from load({**p},{(0,0):"uio4"},("uio4",),F.choose({1:1})+[F.profile(1,21)]); o=[]
    for n in range(4): yield F.experiment(n); yield F.send(0,[0]); o.append((yield from take(0,4)))
    yield F.experiment(None); return o
def pulse_width(rep):
    """Thread 0 makes pulses on uo4, thread 1 times them on ui0 through the wire: every edge age and slot phase."""
    o={}
    for w in list(range(12,45))+[63,100,127,128,200,254,255,256,300]:
        p={**prog(0,['s',setp(1,0),pull(),wdl(40),setp(1,1),wdl(w),setp(1,0),jmp('s')]),**prog(128,['s',clr(RISE),wev(RISE),clr(FALL),wev(FALL,1),push(),jmp('s')])}; yield from load(p,{(0,0):"uo4",(1,0):"ui0"}); v=set()
        for _ in range(rep): yield F.send(0,[0]); v|=set((yield from take(1,1)))
        o[str(w)]=sorted(v)
    return o
def four_threads(rep):
    """Four threads send bytes out on uio4-uio7 and read them back at once. Counts wrong bytes."""
    p={}
    for k in range(4): p.update(prog(B[k],['s',pull(),ldx(8),'l',out(0),wdl(40+k),inp(0),djnz('l'),push(),jmp('s')]))
    pads={(k,0):f"uio{4+k}" for k in range(4)}; yield from load(p,pads,tuple(pads.values())); r=random.Random(1); bad=n=0
    for _ in range(5*rep):
        d=[[r.randrange(256) for _ in range(4)] for _ in B]
        for k in range(4): yield F.send(k,d[k])
        for k in range(4): bad+=(yield from take(k,4))!=d[k]; n+=4
    return dict(bytes=n,wrong_groups=bad)
def resets(rep):
    """Core reset in the middle of traffic: queues empty, flag clear, stopped, and the program works again."""
    ok=0
    for _ in range(rep):
        yield from load(prog(0,['s',pull(),push(),jmp('s')]),{}); yield F.send(0,[1,2,3,4]); yield F.control(1,1); a=F.parse_status((yield F.status())); yield F.control(0); yield F.control(1); yield F.send(0,[9,9]); b=yield from take(0,2)
        ok+=not a["run"] and a["tx_level"]==a["rx_level"]==0 and not a["tx_dropped"] and len(b)==2
    return dict(good=ok,of=rep)
def uart_loopback(rep):
    """Thread 1 sends on uo5, thread 3 receives on ui2, 469 clocks per bit (57,600 baud at 27 MHz), all 256 byte values."""
    yield from load({**uart_tx(B[1],469),**uart_rx_checked(B[3],469)},{(1,0):"uo5",(3,0):"ui2"}); bad=[]
    for i in range(0,256,4): d=list(range(i,i+4)); yield F.send(1,d); g=yield from take(3,4); bad+=d if g!=d else []
    return dict(bytes=256,wrong=bad)
def spi_loopback(rep):
    """MOSI wired to MISO, all four modes, three bytes per frame."""
    o={}
    for m in range(4):
        yield from load(spi_mode(B[2],20,m,3),{(2,0):"uo1",(2,1):"uo2",(2,2):"ui1",(2,3):"uo3"}); r=random.Random(m); bad=0
        for _ in range(rep): d=[r.randrange(256) for _ in range(3)]; yield F.send(2,d); bad+=(yield from take(2,3))!=d
        o[str(m)]=bad
    return dict(wrong_frames_per_mode=o)
TESTS=[identity,overlay_delay,single_edge,pulse_width,four_threads,resets,uart_loopback,spi_loopback]
NO_WIRES=[identity,overlay_delay,single_edge,four_threads,resets]
def main():
    if sys.argv[1:2]==["compare"]:
        a,b=(json.load(open(x)) for x in sys.argv[2:4]); print(a["name"],a["bitstream_sha256"][:8],"against",b["name"],b["bitstream_sha256"][:8]); bad=0
        if a["bitstream_sha256"]==b["bitstream_sha256"]: sys.exit("Both files come from the SAME bitstream. Nothing was compared.")
        for k in a["results"]: same=a["results"][k]==b["results"].get(k); bad+=not same; print(f"{k:15}","identical" if same else f"DIFFERENT\n   {a['results'][k]}\n   {b['results'].get(k)}")
        sys.exit(bad>0)
    from board import Board
    p=argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter); p.add_argument("port"); p.add_argument("cmd",choices=["run"]); p.add_argument("--name",required=True); p.add_argument("--bitstream",required=True); p.add_argument("--out",required=True); p.add_argument("--slow",action="store_true"); p.add_argument("--no-wires",action="store_true",help="only the tests that need no jumper wires"); p.add_argument("--repeat",type=int,default=20); o=p.parse_args()
    b=Board(o.port); R={}
    for t in (NO_WIRES if o.no_wires else TESTS): R[t.__name__]=b.run(t(o.repeat)); print(t.__name__,str(R[t.__name__])[:150])
    json.dump(dict(name=o.name,bitstream_sha256=hashlib.sha256(open(o.bitstream,"rb").read()).hexdigest(),time=time.strftime("%Y-%m-%d %H:%M:%S"),slow=o.slow,no_wires=o.no_wires,repeat=o.repeat,results=R),open(o.out,"w"),indent=1); print("saved",o.out)
if __name__=="__main__": main()
