"""Characterization extension: single-edge mode and per-draw random delays. Device models are mine; nothing here is a real part."""
import cocotb, random, sys, pathlib, statistics
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent.parent/"host"))
import aura_frames as F
import test_core as C
from test_core import new,clock,note,prog,S,setpin,SpiTarget,uart_tx,word
from test_overlay import i2c_tagged,spi_tagged,TAGD,SetupTarget
from asm import *
CODE=(0,1,3,7,15,31)
def frame(f): return (f[0]&7,f[1],f[2])                      # host frame -> table port write
@cocotb.test()
async def e1_lockstep(dut):
    """Random programs with random table, seed, flag-clear and experiment writes while running, against the golden model."""
    clock(dut); tot=0; N=int(C.os.environ.get("LONG","60000")); seeds=int(C.os.environ.get("LSEEDS","6"))
    for seed in range(seeds):
        random.seed(52000+seed); pr=[(random.randrange(64),random.choice(CODE)) for _ in range(3)]; tab={t:random.choice(pr) for t in range(1,8)}
        b=await new(dut,{a:word(a,True) for a in range(512)},lock=True,table=tab,seed=random.randrange(4096)); b.live_cfg=1; hist=[]
        def m(b):
            if b.n>16:
                if random.random()<.8: b.pin^=1<<random.randrange(16)
                b.rxr=random.getrandbits(4); b.txv_mask=random.getrandbits(4)
                if random.random()<.02:
                    a=random.choice((0,1,2,3,4,5,6,7,7,7)); b.cfg=(a,random.randrange(64) if a!=7 or random.random()<.3 else random.randrange(6),random.randrange(64) if a!=7 else random.choice((0,16,32,48,48,33))); hist.append((b.n,b.cfg))
            for q in b.tx:
                if len(q)<4: q.append(random.randrange(256))
        b.dev=[m]
        try: await b.run(N)
        except AssertionError: cocotb.log.info(f"CFGS seed {seed} {hist} pr {pr} tab {tab} model n {b.gm.n} one {b.gm.one} dm {b.gm.dm} slow {b.gm.slow} now {b.now}"); raise
        tot+=N
    note("e1_lockstep_clocks",tot)
def edges(tr,p): return [(i,v>>p&1) for i,(v,u) in enumerate(zip(tr[1:],tr),1) if (v^u)>>p&1]
@cocotb.test()
async def e2_only_the_chosen_edge_moves(dut):
    """24 data-bit writes in three SPI bytes. For each N, write N moves and nothing else does. A UART thread using profile 2 keeps all its delays."""
    clock(dut); ref=None; n=0; ut=prog(S[0],['s',pull(),setp(1,0),ldx(8),'l',wdl(87),out(0,tag=5),djnz('l'),wdl(87),setp(1,1),wdl(87),jmp('s')])
    async def go(N,dl):
        b=await new(dut,{**ut,**spi_tagged(S[2],48)},table={TAGD:(dl,0),5:(63,0)} if dl<63 else {}); b.live_cfg=1; b.cfg=frame(F.experiment(N)); tr=[]; await b.run(3)
        b.dev=[lambda b: tr.append(b.po)]; b.tx=[[0x55]*3,[],[0x55,0x55,0x55],[]]; await b.run(3300); return tr
    base=await go(255,20)                                        # armed, but no write is chosen
    for N in range(24):
        tr=await go(N,20)
        for p in (0,8,9,11):
            e0,e1=edges(base,p),edges(tr,p); assert len(e0)==len(e1); d=[a-b for (a,_),(b,_) in zip(e1,e0)]
            if p==9: assert d.count(20)==1 and d.count(0)==len(d)-1 and d.index(20)==N,(N,d)
            else: assert not any(d),(p,d)
            n+=len(d)
    note("e2_edges_checked",n)
@cocotb.test()
async def e3_same_delays_when_the_device_changes_pace(dut):
    """One seed, a device that stretches the clock differently each time. Clock-driven random against per-draw random."""
    clock(dut); out={}
    b=await new(dut,i2c_tagged(S[3],40)); d=SetupTarget(12,0,stretch=300); b.dev=[d]; b.tx[3]=[0xAA,0xAA]; await b.run(6500); Z=d.setups     # setup of each bit with no delay
    assert len(Z)==16
    for mode in ("clock-driven (Version 7)","per-draw (extension)"):
        seqs=set(); hits=0
        for trial in range(20):
            random.seed(trial); sd=0x3A5; b=await new(dut,i2c_tagged(S[3],40),table={TAGD:(0,31)},seed=sd); b.live_cfg=1
            if mode[0]=="p": b.cfg=frame(F.experiment(None,True)); await b.run(2); b.cfg=frame(F.seed(sd)); await b.run(2)
            d=SetupTarget(12,0,stretch=300); tr=[]; b.dev=[d,lambda b:tr.append((b.oe>>12&3)|(b.po>>12&3)<<2)]; b.tx[3]=[0xAA,0xAA]; await b.run(6500)          # every bit changes the line
            su=tuple(d.setups); seqs.add(su)
            want=F.random_delays(sd,16,0,31); hits+=[z-x for z,x in zip(Z,su)]==want
        out[mode]={"different delay sequences in 20 runs":len(seqs),"runs that match the host's prediction":hits}
    note("e3",out); assert out["per-draw (extension)"]["different delay sequences in 20 runs"]==1 and out["per-draw (extension)"]["runs that match the host's prediction"]==20
class WeakBit(SetupTarget):
    """Needs `need` clocks of setup on every bit, but `weak` clocks on one hidden bit of the first (address) byte. A wrong address byte gets no ACK and no other clue."""
    def __init__(s,base,need,addr,bit,weak): super().__init__(base,need,stretch=120); s.addr,s.bit,s.weak=addr,bit,weak; s.acks=0
    def tick(s,n,po,oe):
        scl,sda=s.lines(po,oe)
        if sda!=s.sd: s.old=s.sd; s.ch=n
        if s.sc and scl and s.sd!=sda: s.on=int(not sda); s.n=s.v=0
        elif s.on and scl and not s.sc:
            s.n+=1
            if s.n<=8: need=s.weak if s.n-1==s.bit else s.need; s.v=s.v<<1|(s.old if n-s.ch<need else sda)
        elif s.on and s.sc and not scl:
            s.pull=int(s.n==8 and s.v==s.addr); s.acks+=s.pull
            if s.n==9: s.hold=random.randrange(1,s.st)
        s.sc,s.sd=scl,sda; return scl,sda
@cocotb.test()
async def e4_which_bit_is_weak(dut):
    """Hidden weak bit in the address byte. Outcome per try is one ACK bit. Find the bit and both limits; count tries."""
    clock(dut); R=random.Random(4); ok=glob=0; T1=T2=0
    b=await new(dut,i2c_tagged(S[3],40)); d=SetupTarget(12,0,stretch=120); b.dev=[d]; b.tx[3]=[0xAA]; await b.run(2400); Z=d.setups; assert len(Z)==8     # setup of each bit with no delay
    async def ack(dv,dl,N):
        random.seed(dl*31+(N or 0)); b=await new(dut,i2c_tagged(S[3],40),table={TAGD:(dl,0)}); b.live_cfg=1
        if N is not None: b.cfg=frame(F.experiment(N)); await b.run(2)
        d=WeakBit(12,*dv); b.dev=[d]; b.tx[3]=[dv[1]]; await b.run(2400); assert len(b.rx[3])==1; return b.rx[3][0]&1==0
    async def limit(dv,N):
        nonlocal tries; lo,hi=0,36 if N is None else Z[N]
        while hi-lo>1: m=(lo+hi)//2; tries+=1; lo,hi=(m,hi) if await ack(dv,m,N) else (lo,m)
        return lo
    for trial in range(12):
        need=R.randrange(3,9); weak=need+R.randrange(4,16); bit=R.randrange(8); addr=0xAA; dv=(need,addr,bit,weak)
        tries=0; g=await limit(dv,None); T1+=tries                                 # all edges together: only the worst limit
        tries=0; per=[await limit(dv,k) for k in range(8)]; T2+=tries
        L=[z-p for z,p in zip(Z,per)]; got=max(range(8),key=lambda k:L[k]); ok+=got==bit and L[got]==weak and all(L[k]==need for k in range(8) if k!=bit); glob+=Z[bit]-g==weak
    note("e4",{"devices":12,"all edges together: worst limit found":glob,"tries each":round(T1/12,1),"single-edge: bit and both limits exact":ok,"tries each ":round(T2/12,1)}); assert ok==12
@cocotb.test()
async def e5_random_quality(dut):
    """Per-draw generator, all 4096 seeds, 64 draws each: spread and dependence between neighbours. No simulation of the core needed."""
    clock(dut); c=[0]*32; lag={}; A=[F.random_delays(s,64,0,31) for s in range(0,4096,8)]
    for a in A:
        for x in a: c[x]+=1
    for k in (1,2,3,4,5,6,8):
        x=[a[i] for a in A for i in range(64-k)]; y=[a[i+k] for a in A for i in range(64-k)]; lag[k]=round(statistics.correlation(x,y),3)
    note("e5",{"count of each value, min and max":[min(c),max(c)],"correlation by lag":lag})
