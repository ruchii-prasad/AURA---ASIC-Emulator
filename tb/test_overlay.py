"""Timing overlay experiments. Device models hide a parameter; the harness must recover it from pass/fail alone."""
import cocotb, random
import test_core as C
from test_core import (new,clock,note,prog,S,setpin,SpiTarget,uart_tx,word)
from asm import *
TAGD=1; TAGC=2
def i2c_tagged(b,Q): return prog(b,[setp(3,0),'s',pull(),clr(RISE),setp(2,2,1),wdl(Q),setp(1,1,1),ldx(8),
   'b',out(1,1,1,TAGD),wdl(Q),setp(1,0,1),wev(RISE),wdl(2*Q),setp(1,1,1),wdl(Q),djnz('b'),
   setp(2,0,1),wdl(Q),setp(1,0,1),wev(RISE),wdl(2*Q),inp(1,1),setp(1,1,1),wdl(Q),
   setp(2,2,1),wdl(Q),setp(1,0,1),wev(RISE),wdl(Q),setp(2,0,1),push(),jmp('s')])
def uart_tagged(b,B): return prog(b,['s',pull(),setp(1,0),ldx(8),'l',wdl(B),out(0,tag=TAGD),djnz('l'),wdl(B),setp(1,1),wdl(B),jmp('s')])
def spi_tagged(b,H): return prog(b,[setp(1,0),'s',pull(),setp(8,0),ldx(8),'l',out(1,1,tag=TAGD),wdl(H),setp(1,1,tag=TAGC),inp(2,1),wdl(H),setp(1,0),djnz('l'),push(),setp(8,8),jmp('s')])
class SetupTarget:
    """I2C target with a hidden setup need. If SDA moved less than `need` clocks before SCL rose, it reads the OLD level.
    `hole` makes it fail only for a narrow band of setup times. It stretches SCL by a random time after each ACK."""
    def __init__(s,base,need,hole=None,stretch=300): s.o,s.need,s.hole,s.st=base,need,hole,stretch; s.sc=s.sd=1; s.old=1; s.ch=-999; s.hold=s.pull=0; s.on=0; s.got=[]; s.setups=[]
    def lines(s,po,oe):
        low=(oe&~po)>>s.o; scl=int(not low&1 and s.hold==0); sda=int(not low>>1&1 and not s.pull)
        if s.hold and not low&1: s.hold-=1
        return scl,sda
    def tick(s,n,po,oe):
        scl,sda=s.lines(po,oe)
        if sda!=s.sd: s.old=s.sd; s.ch=n
        if s.sc and scl and s.sd!=sda:
            s.on=int(not sda); s.n=s.v=0
        elif s.on and scl and not s.sc:
            s.n+=1
            if s.n<=8:
                su=n-s.ch; bad=su<s.need or (s.hole and s.hole[0]<=su<=s.hole[1])
                if su<80: s.setups.append(su)
                s.v=s.v<<1|(s.old if bad else sda)
        elif s.on and s.sc and not scl:
            s.pull=int(s.n==8)
            if s.n==8: s.got.append(s.v)
            if s.n==9 and s.st: s.hold=random.randrange(1,s.st)
        s.sc,s.sd=scl,sda; return scl,sda
    def __call__(s,b):
        scl,sda=s.tick(b.n,b.po,b.oe); setpin(b,s.o,scl); setpin(b,s.o+1,sda)
async def shot(dut,need,off,data,hole=None,mask=0,seed=1,trace=None,stretch=300,seedpy=0):
    random.seed(seedpy); b=await new(dut,{**uart_tx(S[0],87),**i2c_tagged(S[3],40)},table={TAGD:(off,mask)},seed=seed)
    d=SetupTarget(12,need,hole,stretch); b.dev=[d]
    if trace is not None: b.dev.append(lambda b: trace.append((b.po&15,b.oe&15,b.po>>12,b.oe>>12)))
    b.tx=[[0x5A,0x33,0xC1],[],[],list(data)]; await b.run(len(data)*2300+300)
    return d,b
PAT=[0x55,0xAA,0x5A]
@cocotb.test()
async def o1_lockstep_with_overlay(dut):
    """Random programs AND random tables, fixed and random delays, against the golden model."""
    clock(dut); tot=0
    for seed in range(5):
        random.seed(9000+seed); pick=lambda: (random.randrange(64 if seed&1 else 12),random.choice([0,0,1,3,7,15,31])); pr=[pick() for _ in range(3)]
        tab={t:(random.choice(pr) if C.VER>=6 else pick()) for t in range(1,8) if C.VER<6 or random.random()<.8}
        b=await new(dut,{a:word(a,True) for a in range(512)},lock=True,table=tab,seed=random.randrange(1,65536))
        def m(b):
            if b.n>16:
                for i in range(16):
                    if random.random()<0.12: b.pin^=1<<i
                b.rxr=random.getrandbits(4); b.txv_mask=random.getrandbits(4)
            for q in b.tx:
                if len(q)<4: q.append(random.randrange(256))
        b.dev=[m]; await b.run(20000); tot+=20000
    note("o1_lockstep_clocks_random_tables",tot)
@cocotb.test()
async def o2_only_the_tagged_edge_moves(dut):
    clock(dut); base={}; n=0
    def edges(tr,i,which=0):
        o=[]; l=1
        for t,x in enumerate(tr):
            v=x[which]>>i&1
            if v!=l: o.append((t,v)); l=v
        return o
    for d in [0]+list(range(1,40)):
        b=await new(dut,{**uart_tx(S[0],87),**spi_tagged(S[2],48)},table={TAGD:(d,0)}); t=SpiTarget(8,[0x3C]*3); tr=[]
        b.dev=[lambda b: tr.append((b.po,b.oe))]; b.tx=[[0x5A,0x0F],[],[0xA5,0x96,0x5B],[]]; await b.run(4200)
        assert int(dut.ov_clash.value)==0
        for pin in (0,8,9,11):
            e=edges(tr,pin)
            if d==0: base[pin]=e
            want=[(t0+(d if pin==9 else 0),v) for t0,v in base[pin]]
            assert e==want,(d,pin,e[:4],want[:4]); n+=len(e)
    note("o2_shift_exact",f"39 delays, {n} edges checked; MOSI edges moved by exactly the delay, SCK, CS and the other thread's UART by 0")
@cocotb.test()
async def o3_find_hidden_setup_time(dut):
    """20 devices, hidden setup need, random clock stretching. Binary search on pass/fail only."""
    clock(dut); d,_=await shot(dut,0,0,PAT); s0=min(d.setups); ok=0; shots=0; rows=[]; ref=None; same=True
    R=random.Random(77); hidden=[R.randrange(3,s0-1) for _ in range(20)]
    for i,h in enumerate(hidden):
        lo,hi=0,s0-1                    # lo passes, hi assumed to fail
        while hi-lo>1:
            mid=(lo+hi)//2; tr=[]; dv,b=await shot(dut,h,mid,PAT,trace=tr,seedpy=i*100+mid); shots+=1
            good=dv.got==PAT and [x&1 for x in b.rx[3]]==[0]*3
            u=[x[0] for x in tr]; ref=ref or u; same&=u==ref
            lo,hi=(mid,hi) if good else (lo,mid)
        found=s0-lo; ok+=found==h; rows.append((h,found))
    note("o3_setup_at_zero_delay",s0); note("o3_hidden_vs_found",rows); note("o3_exact",f"{ok}/20 in {shots} transactions"); note("o3_uart_thread_unchanged",same)
    assert ok==20 and same
@cocotb.test()
async def o4_open_loop_replay_baseline(dut):
    """Same stimulus recorded once and replayed blind, as a waveform player would, to the same stretching device."""
    clock(dut); tr=[]; d,_=await shot(dut,0,0,PAT,trace=tr,stretch=0); assert d.got==PAT; out={}
    for lim in (60,300):
        live=blind=0
        for i in range(20):
            dv,bb=await shot(dut,0,0,PAT,seedpy=500+i,stretch=lim); live+=dv.got==PAT and [x&1 for x in bb.rx[3]]==[0]*3
            random.seed(500+i); r=SetupTarget(12,0,stretch=lim)
            for n,x in enumerate(tr): r.tick(n,x[2]<<12,x[3]<<12)
            blind+=r.got==PAT
        out[f"stretch up to {lim-1} clocks"]={"live firmware":f"{live}/20","blind replay":f"{blind}/20"}
    note("o4_correct_transactions",out)
@cocotb.test()
async def o5_random_window_finds_hidden_hole(dut):
    """A device that fails only for a 2-clock band of setup times. Nominal timing never sees it."""
    clock(dut); d,_=await shot(dut,0,0,PAT); s0=min(d.setups); R=random.Random(3); res=[]; nom=0; rep=0; bis=0
    for i in range(10):
        a=R.randrange(18,29); hole=(a,a+1)
        for k in range(3):
            dv,_=await shot(dut,4,0,PAT,hole=hole,seedpy=k); nom+=dv.got!=PAT
        lo,hi=0,s0-1
        while hi-lo>1:
            mid=(lo+hi)//2; dv,_=await shot(dut,4,mid,PAT,hole=hole,seedpy=mid); lo,hi=(mid,hi) if dv.got==PAT else (lo,mid)
        bis+= s0-lo==4
        for t in range(1,41):
            sd=1000*i+t; dv,_=await shot(dut,4,0,PAT,hole=hole,mask=15,seed=sd,seedpy=t)
            if dv.got!=PAT:
                res.append(t); dv2,_=await shot(dut,4,0,PAT,hole=hole,mask=15,seed=sd,seedpy=t); rep+=dv2.got==dv.got; break
        else: res.append(None)
        good,_=await shot(dut,4,0,PAT,mask=15,seed=sd,seedpy=t); assert good.got==PAT
    note("o5_nominal_timing_failures",f"{nom}/30"); note("o5_transactions_until_found",res); note("o5_same_seed_reproduces",f"{rep}/{sum(r is not None for r in res)}"); note("o5_bisection_reports_no_problem",f"{bis}/10")
@cocotb.test()
async def o6_measure_device_response(dut):
    """WEV with bit 4 set returns edge time minus last deadline: the device's own output delay."""
    clock(dut); off=set(); n=0
    for th in range(4):
        b=await new(dut,prog(S[th],['s',setp(1,0),pull(),wdl(80),clr(RISE+1),setp(1,1),wev(RISE+1,1),push(),jmp('s')])); hid=[8+7*j for j in range(24)]; st={"l":1,"at":None}; q=list(hid); setpin(b,4*th+1,0)
        def m(b):
            v=b.po>>4*th&1
            if v and not st["l"]: st["at"]=b.n+q.pop(0)
            if b.n==st["at"]: setpin(b,4*th+1,1)
            if not v and st["l"]: setpin(b,4*th+1,0)
            st["l"]=v
        b.dev=[m]; b.tx[th]=[0]*24; await b.run(24*420)
        for h,g in zip(hid,b.rx[th]): off.add(g-h); n+=1
        assert len(b.rx[th])==24
    note("o6_response_offsets",{"samples":n,"measured minus true":sorted(off)}); assert len(off)==1

@cocotb.test()
async def o7_overtaken_edges(dut):
    """A tagged write is overtaken by an untagged write to the same pin `gap` clocks later. Count writes that never reach the pin."""
    clock(dut); lost=late=runs=flag=0; exact=True
    for th in range(4):
        for gap in (4,9,17,30):
            for dl in (0,3,8,16,29,50):
                b=await new(dut,prog(S[th],[pull(),wdl(40),setp(1,0,tag=TAGD),wdl(gap),setp(1,1),wdl(200),'e',jmp('e')]),table={TAGD:(dl,0)}); tr=[]
                b.dev=[lambda b: tr.append(b.po>>4*th&1)]; b.tx[th]=[1]; await b.run(260); runs+=1
                e=[(i,v) for i,(v,p) in enumerate(zip(tr[1:],tr),1) if v!=p]; lost+=len(e)<2; flag+=int(dut.ov_clash.value)
                b=await new(dut,prog(S[th],[pull(),wdl(40),setp(1,0),wdl(gap),setp(1,1),wdl(200),'e',jmp('e')])); r=[]
                b.dev=[lambda b: r.append(b.po>>4*th&1)]; b.tx[th]=[1]; await b.run(260)
                up=[i for i,(v,p) in enumerate(zip(r[1:],r),1) if v and not p]
                if len(e)==2: exact&=[e[1][0]]==up
    note("o7_overtake",{"runs":runs,"pulse lost":lost,"clash flag set":flag,"untagged edge on its clock whenever visible":exact})
@cocotb.test()
async def o8_two_tagged_pins(dut):
    """Two tagged writes to different pins of one thread, 12 clocks apart, both delayed by d."""
    clock(dut); out={}
    for dl in (0,6,11,12,13,20,40):
        b=await new(dut,prog(S[1],[pull(),wdl(40),setp(1,0,tag=1),wdl(12),setp(2,0,tag=1),wdl(200),'e',jmp('e')]),table={1:(dl,0)}); tr=[]
        b.dev=[lambda b: tr.append(b.po>>4&3)]; b.tx[1]=[1]; await b.run(200)
        t0=[i for i,v in enumerate(tr) if not v&1][0]; t1=[i for i,v in enumerate(tr) if not v&2][0]
        if dl==0: z=(t0,t1)
        out[dl]=[t0-z[0],t1-z[1],int(dut.ov_clash.value)]
    note("o8_requested: [first moved, second moved, clash]",out)
@cocotb.test(skip=C.VER>3)
async def x1_original_wraps(dut):
    """Largest table entry of the original: base 63, mask 63. Compare where the edge lands with what was asked for."""
    clock(dut); bad=n=0; ex=[]
    for sd in range(1,41):
        got=[]
        for tab in ({},{1:(63,0)},{1:(63,63)}):
            b=await new(dut,prog(S[1],[pull(),wdl(43),setp(1,0,tag=1),wdl(300),'e',jmp('e')]),table=tab,seed=sd*977&0xffff); tr=[]
            b.dev=[lambda b: tr.append(b.po>>4&1)]; b.tx[1]=[1]; await b.run(260); got.append(tr.index(0))
        n+=1; short=got[2]-got[0]<63; bad+=short; ex+= [got[2]-got[0]] if short else []
    note("x1_wrapped",{"seeds":n,"landed earlier than the 63-clock minimum":bad,"examples":ex[:4]})
@cocotb.test(skip=C.VER not in (9,10))
async def f1_half_clock(dut):
    """Both clock edges are sampled. Every half-clock step from -0.5 to 39 clocks on SPI data; SCK, CS and UART must not move."""
    from cocotb.triggers import FallingEdge, RisingEdge, ReadOnly
    clock(dut); base=None; n=0; log=[]
    async def watch():
        t=0
        while True:
            await RisingEdge(dut.clk); await ReadOnly(); log.append(int(dut.po.value) if dut.po.value.is_resolvable else 0)
            await FallingEdge(dut.clk); await ReadOnly(); log.append(int(dut.po.value) if dut.po.value.is_resolvable else 0)
    w=cocotb.start_soon(watch())
    for d2 in [0]+list(range(-1,79)):
        C.Bench.half=d2&1; d=(d2+1)//2
        b=await new(dut,{**uart_tx(S[0],87),**spi_tagged(S[2],48)},table={TAGD:(d,0)}); b.dev=[SpiTarget(8,[0x3C]*2)]; b.tx=[[0x5A],[],[0xA5,0x96],[]]
        log.clear(); await b.run(2600); L=list(log); C.Bench.half=0
        e={p:[(i,x>>p&1) for i,(x,y) in enumerate(zip(L[1:],L),1) if (x^y)>>p&1] for p in (0,8,9,11)}
        if base is None: base=e
        else:
            for p in e:
                want=[(i+(d2 if p==9 else 0),v) for i,v in base[p]]; assert e[p]==want,(d2,p,e[p][:4],want[:4]); n+=len(want)
    w.cancel(); note("f1_half_clock",f"80 settings, {n} edges, all on the requested half clock")
