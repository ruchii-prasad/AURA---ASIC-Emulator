"""AURA core tests. Results are written to build/result_<TAG>.json."""
import json, os, random, cocotb
from cocotb.clock import Clock
from cocotb.triggers import RisingEdge, ReadOnly, NextTimeStep
from asm import *
from model import Model
TAG=os.environ.get("TAG","rtl"); PHASE=int(os.environ.get("PHASE","1")); FULL=os.environ.get("FULL","1")=="1"
SEEDS=int(os.environ.get("SEEDS","5" if FULL else "1")); LOCK=int(os.environ.get("LOCK","20000" if FULL else "3000"))
VER=int(os.environ.get("OVERLAY","7"))
S=[k*128 for k in range(4)]; RES={}
def note(k,v):
    RES[k]=v; os.makedirs("build",exist_ok=True); json.dump(RES,open(f"build/result_{TAG}.json","w"),indent=1); cocotb.log.info(f"RESULT {k} = {v}")
def full(p): return {a:p.get(a,7<<12|(a&~127)) for a in range(512)}
class Bench:
    """One loop drives inputs and samples outputs. Device models are called once per clock."""
    def __init__(s,d,p,lock=False,table=None,seed=1):
        s.table,s.seed=table or {},seed
        s.d,s.p=d,full(p); s.cfg=s.cfgq=None; s.live_cfg=0; s.pin=0xffff; s.dev=[]; s.n=0; s.po,s.oe=0xffff,0
        s.tx=[[] for _ in S]; s.rx=[[] for _ in S]; s.rxr=15; s.txv_mask=15
        s.gm=Model(s.p,PHASE,table=s.table,seed=s.seed,ver=VER) if lock else None
    async def boot(s):
        d=s.d
        for sig,v in ((d.rst,1),(d.run,0),(d.iwe,0),(d.iwa,0),(d.iwd,0),(d.txv,0),(d.txd,0),(d.rxr,15),(d.ov_we,0),(d.ov_addr,0),(d.ov_base,0),(d.ov_mask,0),(d.pin_in,0xffff)): sig.value=v
        for _ in range(8): await RisingEdge(d.clk)
        for a,w in s.p.items():
            d.iwe.value=1; d.iwa.value=a; d.iwd.value=w; await RisingEdge(d.clk)
        d.iwe.value=0
        for _ in range(4): await RisingEdge(d.clk)
        d.rst.value=0
        W={0:0,1:1,3:2,7:3,15:4,31:5}
        if VER>=6:                      # three profiles, then the choice of profile for each tag
            pr=sorted(set(s.table.values())); assert len(pr)<=3; mp=sum((pr.index(v)+1)<<2*(k-1) for k,v in s.table.items())
            w=[(i+1,lo,W[mk]|(getattr(s,"half",0)<<3)) for i,(lo,mk) in enumerate(pr)]+[(4,mp&63,mp>>6&63),(5,mp>>12,0),(0,s.seed>>6&63,s.seed&63)]
        else: w=[(tg,*s.table.get(tg,(0,0))) for tg in range(8)]; w=[(g,lo,W[mk]) for g,lo,mk in w] if VER==5 else w
        w+=[(6,0,0)]*(8-len(w))
        for g,lo,mk in w:
            d.ov_we.value=1; d.ov_addr.value=g; d.ov_base.value=lo; d.ov_mask.value=mk; await RisingEdge(d.clk)
        d.ov_we.value=0; await RisingEdge(d.clk); await NextTimeStep(); d.run.value=1; s.cur=(0xffff,1,0,0,15)
    async def run(s,cycles):
        d=s.d
        for _ in range(cycles):
            await RisingEdge(d.clk); await ReadOnly(); s.n+=1
            s.po,s.oe=int(d.po.value),int(d.oe.value); tp,rp,rd=int(d.txp.value),int(d.rxp.value),int(d.rxd.value); s.now=int(d.now.value)
            if s.gm:
                want=s.gm.step(s.n,s.now,*s.cur,cfg=s.cfgq); got=(s.po,s.oe,tp,rp,rd)
                if VER: assert int(d.ov_clash.value)==s.gm.clash,f"clock {s.n}: clash {d.ov_clash.value} model {s.gm.clash}"
                assert got==want,f"clock {s.n}: core {[hex(x) for x in got]} model {[hex(x) for x in want]}"
            for i in range(4):
                if tp>>i&1: s.tx[i].pop(0)
                if rp>>i&1: s.rx[i].append(rd>>8*i&255)
            for f in s.dev: f(s)
            v=w=0
            for i in range(4):
                if s.tx[i] and s.txv_mask>>i&1: v|=1<<i; w|=s.tx[i][0]<<8*i
            await NextTimeStep(); s.cur=(s.pin,1,w,v,s.rxr)
            if s.cfg: d.ov_we.value=1; d.ov_addr.value,d.ov_base.value,d.ov_mask.value=s.cfg; s.cfgq=s.cfg; s.cfg=None
            elif s.live_cfg: d.ov_we.value=0; s.cfgq=None
            d.pin_in.value=s.pin; d.txv.value=v; d.txd.value=w; d.rxr.value=s.rxr
def setpin(b,i,v): b.pin=b.pin&~(1<<i)|v<<i
async def new(dut,p,lock=False,table=None,seed=1):
    b=Bench(dut,p,lock,table,seed); await b.boot(); return b
def clock(dut): cocotb.start_soon(Clock(dut.clk,20,"ns").start())
rnd=lambda n:[random.randrange(256) for _ in range(n)]
# ---------------------------------------------------------------- device models
class UartSink:
    """Independent receiver. Also records every edge against its ideal place in the frame."""
    def __init__(s,pin,B): s.i,s.B=pin,B; s.last=1; s.st=None; s.out=[]; s.err=[]; s.bad=0
    def __call__(s,b):
        v=b.po>>s.i&1; n=b.n
        if s.st is None:
            if s.last and not v: s.st=n; s.bits=[]
        else:
            if v!=s.last: k=round((n-s.st)/s.B); s.err.append(n-s.st-k*s.B)
            q=n-s.st-s.B//2
            if q>=0 and q%s.B==0:
                k=q//s.B
                if 1<=k<=8: s.bits.append(v)
                if k==9: s.bad+=v!=1; s.out.append(sum(x<<j for j,x in enumerate(s.bits))); s.st=None
        s.last=v
class UartSource:
    def __init__(s,pin,B,data): s.i,s.B,s.d=pin,B,list(data); s.t0=60+random.randrange(40)
    def __call__(s,b):
        if not s.d or b.n<s.t0: return setpin(b,s.i,1)
        k=int((b.n-s.t0)/s.B); setpin(b,s.i,0 if k==0 else s.d[0]>>(k-1)&1 if k<=8 else 1)
        if k>=10: s.d.pop(0); s.t0=b.n+random.randrange(40)
class SpiTarget:
    def __init__(s,base,resp): s.o=base; s.r=list(resp); s.c=0; s.cs=1; s.got=[]; s.per=[]
    def __call__(s,b):
        p=b.po>>s.o; c,m,cs=p&1,p>>1&1,p>>3&1
        if s.cs and not cs: s.n=s.v=0; s.sh=s.r.pop(0); setpin(b,s.o+2,s.sh>>7)
        if not cs and c and not s.c:
            s.v=s.v<<1|m; s.n+=1
            if s.n>1: s.per.append(b.n-s.t)
            s.t=b.n
        if not cs and s.c and not c and s.n<8: setpin(b,s.o+2,s.sh>>(7-s.n)&1)
        if cs and not s.cs: s.got.append(s.v if s.n==8 else None)
        s.c,s.cs=c,cs
class I2cTarget:
    """ACKs every byte, stretches SCL at random, flags SDA changes while SCL is high mid-byte."""
    def __init__(s,base): s.o=base; s.sc=s.sd=1; s.hold=s.pull=0; s.on=0; s.got=[]; s.stops=0; s.viol=0; s.stretched=0
    def __call__(s,b):
        low=(b.oe&~b.po)>>s.o; scl=int(not low&1 and s.hold==0); sda=int(not low>>1&1 and not s.pull)
        if s.hold and not low&1: s.hold-=1; s.stretched+=1
        if s.sc and scl and s.sd!=sda:
            if not sda: s.viol+=s.on; s.on=1; s.n=s.v=0
            else: s.viol+=s.n<9; s.on=0; s.stops+=1
        elif s.on and scl and not s.sc:
            s.n+=1
            if s.n<=8: s.v=s.v<<1|sda
        elif s.on and s.sc and not scl:
            s.pull=int(s.n==8)
            if s.n==8: s.got.append(s.v)
            if s.n<9: s.hold=random.randrange(1,60)
        s.sc,s.sd=scl,sda; setpin(b,s.o,scl); setpin(b,s.o+1,sda)
# ---------------------------------------------------------------- tests
@cocotb.test()
async def uart_edge_error(dut):
    """Every UART edge against its ideal clock, over many bit periods, four threads at once."""
    clock(dut)
    Bs=list(range(8,72))+[87,104,217,434,521,868,1302,2604] if FULL else [16,17,18,19,87,104,217,434]
    worst={}
    for g in range(0,len(Bs),4):
        q=Bs[g:g+4]; p={}
        for s0,B in zip(S,q): p.update(uart_tx(s0,B))
        b=await new(dut,p); snk=[UartSink(4*i,B) for i,B in enumerate(q)]; b.dev=snk; data=[rnd(3) for _ in q]; b.tx=[list(x) for x in data]
        await b.run(max(q)*34+300)
        for B,u,x in zip(q,snk,data): worst[B]=max(map(abs,u.err)) if u.out==x and not u.bad else None
    ok=[B for B in Bs if worst[B]==0]; bad={B:w for B,w in worst.items() if w!=0}
    note("uart_bit_periods_tested",len(Bs)); note("uart_zero_error_periods",len(ok)); note("uart_nonzero_or_failed",bad)
    if PHASE: assert all(worst[B]==0 for B in Bs if B>=12),bad
@cocotb.test()
async def reaction_time(dut):
    """Pin edge to pin response while the thread is waiting: 4 threads x 2 edges x 4 slot phases."""
    clock(dut); lat={}
    for th in range(4):
        for ev in (RISE,FALL):
            idle_lvl=0 if ev==RISE else 1
            b=await new(dut,prog(S[th],['s',setp(1,0),clr(ev+1),wev(ev+1),setp(1,1),wdl(60),jmp('s')]))
            st={"t":None,"next":200,"l":0,"c":0}; pin=4*th+1; setpin(b,pin,idle_lvl)
            def m(b):
                v=b.po>>4*th&1
                if b.n==st["next"]: setpin(b,pin,1-idle_lvl); st["t"]=b.n; st["ph"]=b.now&3
                if b.n==st["next"]+40: setpin(b,pin,idle_lvl); st["next"]+=201
                if v and not st["l"] and st["t"]: lat.setdefault((th,ev,st["ph"]),[]).append(b.n-st["t"]); st["t"]=None
                st["l"]=v
            b.dev=[m]; await b.run(200+201*(12 if FULL else 5))
    al=[x for v in lat.values() for x in v]
    note("reaction_cases",len(lat)); note("reaction_samples",len(al)); note("reaction_min_max",[min(al),max(al)])
    assert len(lat)==32
    if PHASE: assert set(al)=={13}
@cocotb.test()
async def anchored_deadline(dut):
    """Edge, then WDL d, then a pin write: must land d+10 clocks after the edge for every thread and slot phase."""
    clock(dut); got={}
    for th in range(4):
        for d in ((16,17,18,19,40) if FULL else (17,40)):
            b=await new(dut,prog(S[th],['s',setp(1,0),clr(RISE+1),wev(RISE+1),wdl(d),setp(1,1),wdl(60),jmp('s')]))
            st={"t":None,"next":200,"l":0}; pin=4*th+1; setpin(b,pin,0)
            def m(b):
                v=b.po>>4*th&1
                if b.n==st["next"]: setpin(b,pin,1); st["t"]=b.n; st["ph"]=b.now&3
                if b.n==st["next"]+100: setpin(b,pin,0); st["next"]+=257
                if v and not st["l"] and st["t"]: got.setdefault((th,d,st["ph"]),set()).add(b.n-st["t"]-d); st["t"]=None
                st["l"]=v
            b.dev=[m]; await b.run(200+257*5)
    al=sorted(set().union(*got.values())); note("anchored_deadline_offset",{"cases":len(got),"offsets":al})
    if PHASE: assert al==[10]
@cocotb.test()
async def reaction_limits(dut):
    """Outside the claim: two edges 2 clocks apart, and an edge that arrives while the thread is busy."""
    clock(dut); out={}
    for name in ("double_edge","busy_thread"):
        body=['s',setp(1,0),clr(RISE+1),wev(RISE+1),setp(1,1),wdl(60),jmp('s')] if name=="double_edge" else \
             ['s',setp(1,0),clr(RISE+1),ldx(12),'l',djnz('l'),wev(RISE+1),setp(1,1),wdl(60),jmp('s')]
        b=await new(dut,prog(0,body)); setpin(b,1,0); st={"next":200,"t":None,"l":1}; lat=set()
        def m(b):
            v=b.po&1; d=b.n-st["next"]
            if name=="double_edge":
                if d in(0,2): setpin(b,1,1)
                if d==0: st["t"]=b.n
                if d in(1,40): setpin(b,1,0)
                if d==41: st["next"]+=201
            else:
                if st["l"] and not v: st["arm"]=b.n+20
                if b.n==st.get("arm"): setpin(b,1,1); st["t"]=b.n
                if v and not st["l"]: setpin(b,1,0)
            if v and not st["l"] and st["t"]: lat.add(b.n-st["t"]); st["t"]=None
            st["l"]=v
        b.dev=[m]; await b.run(3000); out[name]=sorted(lat)
    note("reaction_outside_claim",out)
@cocotb.test()
async def four_protocols(dut):
    """UART TX + UART RX + SPI + I2C with random clock stretching, all at once, several seeds."""
    clock(dut); tot=0; st=0
    for seed in range(SEEDS):
        random.seed(1000+seed); N=8 if FULL else 3
        b=await new(dut,{**uart_tx(S[0],87),**uart_rx(S[1],87),**spi(S[2],24),**i2c(S[3],40)}); d=[rnd(N) for _ in S]; rs=rnd(N)
        u,r,s,i=UartSink(0,87),UartSource(4,87,d[1]),SpiTarget(8,rs),I2cTarget(12); b.dev=[u,r,s,i]
        b.tx=[list(d[0]),[],list(d[2]),list(d[3])]; await b.run(N*3000+2000)
        assert u.out==d[0] and not u.bad and max(map(abs,u.err))<=(0 if PHASE else 3); assert b.rx[1]==d[1]; assert s.got==d[2] and b.rx[2]==rs
        assert i.got==d[3] and i.stops==N and not i.viol and len(b.rx[3])==N and all(x&1==0 for x in b.rx[3]),(i.got,d[3],i.stops,i.viol)
        tot+=4*N; st+=i.stretched
    note("four_protocols",f"{SEEDS} seeds, {tot} bytes sent, all correct; {st} clocks of I2C stretching")
@cocotb.test()
async def spi_fastest(dut):
    clock(dut)
    for Hh in range(4,33):
        random.seed(Hh); b=await new(dut,spi(S[2],Hh)); a,r=rnd(4),rnd(4); t=SpiTarget(8,r); b.dev=[t]; b.tx[2]=list(a); await b.run(4*(16*Hh+120)+200)
        if t.got==a and b.rx[2]==r and set(t.per)=={2*Hh}: break
    else: Hh=None
    note("spi_fastest_clocks_per_bit",Hh and 2*Hh); assert Hh
@cocotb.test()
async def isolation(dut):
    """Thread 0's pins must match a quiet run clock for clock while the others run random code."""
    clock(dut); random.seed(5); data=rnd(4); ref=None; T=16 if FULL else 3
    for trial in range(T+1):
        random.seed(50+trial); p=uart_tx(0,37)
        if trial:
            for a in range(128,512): p[a]=word(a)
        b=await new(dut,p); tr=[]
        def m(b):
            tr.append((b.po&15,b.oe&15)); b.pin=random.getrandbits(16)|15 if trial else 0xffff
        b.dev=[m]; b.tx=[list(data)]+[rnd(400) for _ in range(3)]; await b.run(1900)
        ref=ref or tr; assert tr==ref,f"trial {trial}"
    assert len(set(ref))==2; note("isolation",f"{T} random program sets, 1900 clocks each, identical")
def word(a,flags=False):
    op=random.choice([0,1,2,3,3,4,5,6,7,8,9,10,12]*2+[13,14,15]+([11]*2 if flags else [])); r=random.randrange(4096); base=a&~127
    if op in(6,7): return op<<12|base|random.randrange(128)
    if op==8: return op<<12|random.randrange(8)<<9|base|random.randrange(128)
    if op==3: return op<<12|random.randrange(40)
    if op in(4,12): return op<<12|random.randrange(12 if flags else 8)
    return op<<12|r
@cocotb.test()
async def golden_lockstep(dut):
    """Random programs, pins and handshakes: every output, every clock, against model.py."""
    clock(dut); tot=0
    for seed in range(SEEDS):
        random.seed(7000+seed); b=await new(dut,{a:word(a,True) for a in range(512)},lock=True)
        def m(b):
            if b.n>16:
                for i in range(16):
                    if random.random()<0.12: b.pin^=1<<i
                b.rxr=random.getrandbits(4); b.txv_mask=random.getrandbits(4)
                # a word already offered may be withdrawn only because the core samples txv once per slot
            for q in b.tx:
                if len(q)<4: q.append(random.randrange(256))
        b.dev=[m]; await b.run(LOCK); tot+=LOCK
    note("golden_lockstep_clocks",tot)
