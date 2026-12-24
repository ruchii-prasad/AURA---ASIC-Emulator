"""Whole chip through its Tiny Tapeout pins only: the host SPI port loads everything, the GPIO map connects device models."""
import cocotb, random, sys, pathlib, os, json
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent.parent/"host"))
import aura_frames as F
from cocotb.clock import Clock
from cocotb.triggers import RisingEdge, ReadOnly, NextTimeStep
from asm import *
from test_core import UartSink, UartSource, SpiTarget, I2cTarget, note, S, rnd
class Chip:
    """Device models use the same 16 thread-pin view as the core tests; `pads` says which pad carries each thread pin."""
    def __init__(s,d,half=5): s.d=d; s.half=half; s.n=0; s.pads={}; s.dev=[]; s.po=0xffff; s.oe=0; s.pin=0xffff; s.ui=0x10; s.log=None; s.drivers={}
    async def boot(s,low=6):
        d=s.d; d.ena.value=1; d.rst_n.value=0; d.ui_in.value=0x9f; d.uio_in.value=255; s.miso=0
        for _ in range(low): await RisingEdge(d.clk)
        d.rst_n.value=1; await s.step(6)
    async def step(s,c=1):
        d=s.d
        for _ in range(c):
            await RisingEdge(d.clk); await ReadOnly(); s.n+=1
            uo,uio,oe=int(d.uo_out.value),int(d.uio_out.value),int(d.uio_oe.value); s.uo,s.uio,s.uoe=uo,uio,oe; s.miso=uo>>7
            for tp,pad in s.pads.items():
                i=F.PADS[pad]
                if i<8: v,e=uio>>i&1,oe>>i&1
                elif i<15: v,e=uo>>(i-8)&1,1
                else: continue
                s.po=s.po&~(1<<tp)|v<<tp; s.oe=s.oe&~(1<<tp)|e<<tp
            for f in s.dev: f(s)
            if s.log is not None: s.log.append((uo&127,uio,oe))
            ui=s.ui&0x70; uin=0
            for i in range(8): uin|=(uio>>i&1 if oe>>i&1 else 1-s.floor)<<i            # undriven pads read as pulled up
            for tp,pad in s.pads.items():
                i=F.PADS[pad]; b=s.pin>>tp&1
                if i<8:
                    if not oe>>i&1 or tp in s.wired: uin=uin&~(1<<i)|b<<i
                elif i>=15: ui=ui&~(1<<(i-15 if i<19 else 7))|b<<(i-15 if i<19 else 7)
            for i in (0,1,2,3,7):
                if not any(F.PADS[p]==(15+i if i<4 else 19) for p in s.pads.values()) and not s.floor: ui|=1<<i
            await NextTimeStep(); d.ui_in.value=ui; d.uio_in.value=uin
    wired=(); floor=0
    async def xfer(s,data):
        h=s.half; s.ui=0; await s.step(h); r=[]
        for b in data:
            v=0
            for i in range(8):
                s.ui=(b>>(7-i)&1)<<6; await s.step(h); s.ui|=0x20; v=v<<1|s.miso; await s.step(h)
            r.append(v)
        s.ui&=0x40; await s.step(h); s.ui=0x10; await s.step(h); return bytes(r)
    async def load(s,prog,pads,table=(),drive=(),wired=(),seed=None,run=1):
        """pads {(thread,pin): pad}"""
        await s.xfer(F.control(0,1)); await s.xfer(F.control(0,0))
        for f in F.program({a:prog.get(a,7<<12|(a&~127)) for a in range(512) if a in prog or a%128==0}): await s.xfer(f)
        for (t,p),pad in pads.items(): await s.xfer(F.connect(pad,t,p,int(pad in drive))); s.pads[4*t+p]=pad
        s.wired=wired
        for f in table: await s.xfer(f)
        if seed is not None: await s.xfer(F.seed(seed))
        if run: await s.xfer(F.control(1))
    async def st(s,t=0): return F.parse_status(await s.xfer(F.status(t)))
    async def send(s,t,data):
        data=list(data)
        while data:
            free=4-(await s.st(t))["tx_level"]
            if free: await s.xfer(F.send(t,data[:free])); data=data[free:]
    async def recv(s,t,n,tries=4000):
        o=[]
        while len(o)<n and tries:
            c=(await s.st(t))["rx_level"]; tries-=1
            if c: r=await s.xfer(F.receive(t,c)); o+=list(r[2:2+c]); assert r[1]>=c
        return o
def start(dut,half=5): cocotb.start_soon(Clock(dut.clk,20,"ns").start()); return Chip(dut,half)
ALL={(0,0):"uo0",(1,0):"ui0",(2,0):"uo1",(2,1):"uo2",(2,2):"ui1",(2,3):"uo3",(3,0):"uio0",(3,1):"uio1"}
@cocotb.test()
async def h1_identity_and_status(dut):
    c=start(dut); await c.boot(); r=await c.st(); assert r["id"]==0xA1 and not r["run"] and not r["clash"]; assert c.uoe==0 and c.uo==0; note("h1_status",r)
@cocotb.test()
async def h2_four_protocols_through_the_pads(dut):
    """UART out, UART in, SPI and I2C with clock stretching, together, loaded and fed through the host port."""
    c=start(dut); tot=0
    for sd in range(3):
        random.seed(sd); c.dev=[]; await c.boot(); d=[rnd(8) for _ in S]; rs=rnd(8); c.dev=[]
        u,r,sp,i=UartSink(0,87),UartSource(4,87,d[1]),SpiTarget(8,rs),I2cTarget(12)
        await c.load({**uart_tx(S[0],87),**uart_rx(S[1],87),**spi(S[2],40),**i2c(S[3],60)},ALL,wired=(12,13)); await c.step(400)
        r.t0=c.n+300; sp.cs=1; sp.c=0; u.last=1; c.dev=[u,r,sp,i]; q=[list(d[0]),[],list(d[2]),list(d[3])]; got=[[] for _ in S]
        for _ in range(4000):
            for t in range(4):
                x=await c.st(t); f=4-x["tx_level"]
                if q[t] and f: await c.xfer(F.send(t,q[t][:f])); q[t]=q[t][f:]
                if x["rx_level"]: k=x["rx_level"]; got[t]+=list((await c.xfer(F.receive(t,k)))[2:2+k])
            if not any(q) and len(got[1])==8 and len(got[2])==8 and len(got[3])==8 and len(u.out)==8: break
        await c.step(200); assert u.out==d[0] and not u.bad and set(u.err)=={0},(u.out,d[0],set(u.err)); assert got[1]==d[1]; assert sp.got==d[2] and got[2]==rs,(sp.got,d[2]); assert i.got==d[3] and not i.viol and all(x&1==0 for x in got[3]); tot+=32
        assert not (await c.st())["tx_dropped"]
    note("h2_bytes",tot)
@cocotb.test()
async def h3_any_pin_anywhere(dut):
    """UART output of every thread pin... on every output pad, and UART input from every input pad."""
    c=start(dut); await c.boot(); n=0
    for k,pad in enumerate([f"uio{i}" for i in range(8)]+[f"uo{i}" for i in range(7)]):
        t=k%4; p=k//4%4; P=prog(S[t],['s',pull(),setp(1<<p,0),ldx(8),'l',wdl(40),out(p),djnz('l'),wdl(40),setp(1<<p,15),wdl(40),jmp('s')]); c.pads={}; c.dev=[]
        await c.load(P,{(t,p):pad},drive=(pad,)); await c.step(20); u=UartSink(4*t+p,40); c.dev=[u]; await c.xfer(F.send(t,[0xA0+k,k])); await c.step(1000); assert u.out==[0xA0+k,k] and set(u.err)=={0},(pad,u.out); assert k>=8 or c.uoe==1<<k,(pad,c.uoe); c.dev=[]; await c.xfer(F.disconnect(pad)); n+=1
    for k,pad in enumerate([f"uio{i}" for i in range(8)]+["ui0","ui1","ui2","ui3","ui7"]):
        t=k%4; c.pads={}; c.dev=[]; await c.load(uart_rx(S[t],60),{(t,0):pad}); await c.step(100); r=UartSource(4*t,60,[0x51+k]); r.t0=c.n+50; c.dev=[r]; await c.step(1200); assert await c.recv(t,1,50)==[0x51+k],pad; c.dev=[]; await c.xfer(F.disconnect(pad)); n+=1
    note("h3_pads_checked",n)
@cocotb.test()
async def h4_live_delay_sweep(dut):
    """The host sweeps the delay of SPI data while the firmware keeps running. Only MOSI moves."""
    from test_overlay import spi_tagged
    c=start(dut); await c.boot(); t=SpiTarget(8,[0x3C]*70); await c.load({**uart_tx(S[0],87),**spi_tagged(S[2],60)},{**ALL},table=F.choose({1:1})); await c.step(200); c.dev=[t]; t.cs=1; t.c=0; base=None; n=0; sent=[]; await c.xfer(F.send(2,[0x96])); await c.step(1300)
    for dl in range(0,51,5):                                     # data still settles before the clock edge
        await c.recv(2,1); await c.xfer(F.profile(1,dl)); c.log=[]; b=random.Random(dl).randrange(256)|0x81; sent.append(b); await c.xfer(F.send(2,[0x96])); await c.step(1300); L=c.log; c.log=None
        def e(i): return [k for k,(x,y) in enumerate(zip(L[1:],L),1) if (x[0]^y[0])>>i&1]
        ck,mo,cs=e(1),e(2),e(3); k0=cs[0]; cur=([x-k0 for x in ck],[x-k0 for x in mo],[x-k0 for x in cs]); base=base or cur
        assert cur[0]==base[0] and cur[2]==base[2] and cur[1]==[x+dl for x in base[1]],(dl,cur,base); n+=1
    assert t.got==[0x96]*(n+1),(len(t.got),n,[hex(x or 0) for x in t.got[-4:]]); assert not (await c.st())["clash"]; note("h4_live_settings",n)
@cocotb.test()
async def h5_same_seed_same_pads(dut):
    """Data waits in the queue before run. The pad waveform must repeat exactly even though the host starts at a different clock phase."""
    from test_overlay import spi_tagged
    c=start(dut); await c.boot(); W=[]
    for rep in range(8):
        c.dev=[]; await c.step(rep); await c.load(spi_tagged(S[2],60),ALL,table=F.choose({1:1})+[F.profile(1,2,31)],seed=0x5A5 if rep<7 else 0x5A6,run=0); await c.xfer(F.send(2,[0x55,0xAA,0x55])); await c.step(rep); c.log=[]; await c.xfer(F.control(1)); await c.step(4200)
        L=c.log; c.log=None; k=next(i for i,x in enumerate(L) if not x[0]>>3&1); W.append(tuple(x[0]&14 for x in L[k:k+3500]))
    assert len(set(W[:7]))==1 and W[7]!=W[0]; note("h5_identical_runs",7)
@cocotb.test()
async def h6_queues(dut):
    """Overfilled send queue drops and flags; a full receive queue stalls the thread and loses nothing; an aborted read keeps the byte."""
    c=start(dut); await c.boot(); await c.load(prog(0,['s',pull(),ldx(8),'l',inp(0),djnz('l'),push(),jmp('s')]),{},run=0)
    await c.xfer(F.send(0,[1,2,3,4])); assert (await c.st())["tx_full"]==1; await c.xfer(F.send(0,[5])); assert (await c.st())["tx_dropped"]
    await c.xfer(F.control(0,1)); await c.xfer(F.control(0)); assert not (await c.st())["tx_dropped"] and (await c.st())["tx_level"]==0
    await c.xfer(F.control(1))
    await c.send(0,[0]*4); await c.step(400); await c.send(0,[0]*4); await c.step(400); x=await c.st(); assert x["rx_level"]==4 and x["tx_level"]==3,x   # one byte is inside the stalled thread
    h=c.half; c.ui=0; await c.step(h)                              # raise CSn in the middle of a data byte
    for i in range(20): c.ui=((0x50>>(7-i)&1) if i<8 else 0)<<6; await c.step(h); c.ui|=0x20; await c.step(h)
    c.ui=0x10; await c.step(20); assert (await c.st())["rx_level"]==4; o=await c.recv(0,8); assert o==[255]*8; note("h6_received_after_stall",len(o))
@cocotb.test()
async def h7_fastest_host_clock(dut):
    res={}
    for half in (6,5,4,3,2):
        c=start(dut,half) if half==6 else c; c.half=half; await c.boot(); ok=True
        try:
            for r in range(12):
                x=await c.st(); ok&=x["id"]==0xA1
            await c.load(prog(0,['s',pull(),push(),jmp('s')]),{}); d=[1,2,3,4]; await c.xfer(F.send(0,d)); await c.step(100); ok&=(await c.st())["rx_level"]==4
        except Exception: ok=False
        res[f"clk/{2*half}"]=ok
    note("h7_host_clock_works",res); assert res["clk/8"]
@cocotb.test()
async def h8_programs_protected_while_running(dut):
    c=start(dut); await c.boot(); P=prog(0,['s',pull(),setp(1,0),wdl(20),setp(1,1),jmp('s')]); await c.load(P,{(0,0):"uo0"}); await c.step(20)
    for f in F.program({a:0 for a in range(0,8)}): await c.xfer(f)
    c.log=[]; await c.xfer(F.send(0,[1])); await c.step(200); v=[x[0]&1 for x in c.log]; assert v.count(0)==20; note("h8","program unchanged")
@cocotb.test()
async def h9_queue_order_and_unconnected_pads(dut):
    """A fifth byte is refused and the first four stay intact. A low level on unconnected pads is invisible to every thread."""
    c=start(dut); await c.boot(); await c.load(uart_tx(0,40),{(0,0):"uo0"},run=0); await c.xfer(F.send(0,[1,2,3,4])); await c.xfer(F.send(0,[5]))
    u=UartSink(0,40); await c.xfer(F.control(1)); c.po|=1; u.last=1; c.dev=[u]; await c.step(2500); assert u.out==[1,2,3,4],u.out
    c.dev=[]; c.pads={}; await c.xfer(F.disconnect("uo0")); await c.load(prog(0,['s',pull(),ldx(4),'l',inp(0),inp(1),djnz('l'),push(),jmp('s')]),{}); c.floor=1; await c.step(20)
    await c.xfer(F.send(0,[0])); r=await c.recv(0,1); c.floor=0; assert r==[255],r; note("h9","ok")
@cocotb.test()
async def h10_pad_to_pad_reaction(dut):
    """Edge on an input pad to the answering edge on an output pad, thread already waiting."""
    c=start(dut); await c.boot(); await c.load(prog(0,['s',setp(1,0),clr(RISE+1),wev(RISE+1),setp(1,1),wdl(60),jmp('s')]),{(0,0):"uo0",(0,1):"ui0"}); c.pin&=~2; await c.step(100); lat=set()
    for i in range(24):
        c.pin|=2; n=0; await c.step(1)
        while not c.po&1: await c.step(1); n+=1; assert n<60
        lat.add(n); c.pin&=~2; await c.step(90+i%7)
    note("h10_pad_reaction_clocks",sorted(lat)); assert len(lat)==1
