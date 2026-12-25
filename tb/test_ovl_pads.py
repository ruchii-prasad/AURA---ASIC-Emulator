"""Sprint 2: the timing overlay measured at the pads, as intervals between edges. No internal register is read."""
import cocotb, random
from test_chip import Chip,start,F
from test_core import note,S
from aura_asm import *
class Scope:
    def __init__(s,c): s.c=c
    async def run(s,n): s.c.log=[]; await s.c.step(n); L=[x[0] for x in s.c.log]; s.c.log=None; return L
def edges(L,i): return [k+1 for k,(a,b) in enumerate(zip(L,L[1:])) if (a^b)>>i&1]
def one(k,tag): return prog(S[k],['s',setp(3,0),pull(),wdl(60),setp(2,2),wdl(60),setp(1,1,tag=tag),wdl(240),setp(3,0),jmp('s')])  # uo1 marker, uo0 tagged edge
async def fresh(c,p,pads,**kw): c.pads={}; await c.load(p,pads,**kw); await c.step(40)
async def shoot(c,k): c.log=[]; await c.xfer(F.send(k,[0])); await c.step(420); L=[x[0] for x in c.log]; c.log=None; m,e=edges(L,1),edges(L,0); return e[0]-m[0]
@cocotb.test()
async def v1_every_tag_every_profile(dut):
    """7 tags x 3 profiles x 4 delays: marker edge to tagged edge on real pads."""
    c=start(dut); await c.boot(); n=0
    for t in range(1,8):
        k=t%4; await fresh(c,one(k,t),{(k,0):"uo0",(k,1):"uo1"}); z=await shoot(c,k)
        for pr in (1,2,3):
            for f in F.choose({t:pr}): await c.xfer(f)
            for q in (1,2,3): await c.xfer(F.profile(q,50 if q!=pr else 0))
            for dl in (0,1,17,63): await c.xfer(F.profile(pr,dl)); d=await shoot(c,k); assert d==z+dl,(t,pr,dl,d,z); n+=1
    note("v1",dict(cases=n,marker_to_edge_without_delay=z))
@cocotb.test()
async def v2_seeds(dut):
    """Per-draw random. Same seed: same intervals every time, whatever pause the host makes. Other seeds: other intervals. All equal to what the PC computes."""
    c=start(dut); await c.boot(); await fresh(c,one(0,1),{(0,0):"uo0",(0,1):"uo1"}); z=await shoot(c,0)
    for f in F.choose({1:1})+[F.profile(1,5,31),F.experiment(None,per_draw=True)]: await c.xfer(f)
    async def seq(sd): await c.xfer(F.seed(sd)); r=[]; [r.append(await shoot(c,0)-z) or await c.step(random.randrange(90)) for _ in range(8)]; return tuple(r)
    a=[await seq(77) for _ in range(5)]; assert set(a)=={tuple(F.random_delays(77,8,5,31))},(a,F.random_delays(77,8,5,31)); D={}
    for sd in range(1,25): D[sd]=await seq(sd); assert D[sd]==tuple(F.random_delays(sd,8,5,31))
    note("v2",dict(repeats_of_one_seed=5,different_seeds=24,different_sequences=len(set(D.values())),smallest=min(map(min,D.values())),largest=max(map(max,D.values())))); assert len(set(D.values()))==24
@cocotb.test()
async def v3_longest_delay(dut):
    c=start(dut); await c.boot(); await fresh(c,one(1,2),{(1,0):"uo0",(1,1):"uo1"}); z=await shoot(c,1)
    for f in F.choose({2:3})+[F.profile(3,63,31),F.experiment(None,per_draw=True)]: await c.xfer(f)
    sd=next(s for s in range(4096) if F.random_delays(s,1,63,31)==[94]); lo=next(s for s in range(4096) if F.random_delays(s,1,63,31)==[79]); r=[]
    for s in (sd,lo): await c.xfer(F.seed(s)); r.append(await shoot(c,1)-z)
    assert r==[94,79],r; first={F.random_delays(s,1,0,31)[0] for s in range(4096)}; assert first==set(range(16,32));   # a seed always sets the top bit, so the FIRST draw lies in the upper half of the 31-clock window. Later draws do not
    assert not (await c.st())["clash"]; note("v3_longest_and_shortest",r)
@cocotb.test()
async def v4_four_threads_together(dut):
    """Every thread sends an untagged and a tagged edge train. Turning random delays on must not move one untagged edge, and each tagged edge must stay inside its own window."""
    c=start(dut); await c.boot(); p={}; pads={}
    for k in range(4): p.update(prog(S[k],[raise_(k),wev(FLAG+k),'s',wdl(150+2*k),setp(1,1),setp(2,2,tag=k+1),wdl(150),setp(1,0),setp(2,0,tag=k+1),jmp('s')]))
    pads={(0,0):"uo0",(0,1):"uo1",(1,0):"uo2",(1,1):"uo3",(2,0):"uo4",(2,1):"uo5",(3,0):"uio0",(3,1):"uio1"}; W=[(5,15),(20,31),(60,0),(0,0)]; sc=Scope(c)
    async def shot(table):
        c.pads={}; await c.load(p,pads,drive=("uio0","uio1"),run=0,table=table,seed=9); await c.xfer(F.control(1)); c.log=[]; await c.step(6000); L=[x[0]|(x[1]&3)<<7 for x in c.log]; c.log=None; t0=edges(L,0)[0]; return [[x-t0 for x in edges(L,i)] for i in (0,1,2,3,4,5,7,8)]   # the host starts the run at any of four phases, so time counts from thread 0's first edge
    a=await shot([]); b=await shot(F.choose({1:1,2:2,3:3,4:0})+[F.profile(1,5,15),F.profile(2,20,31),F.profile(3,60,0)]); n=0; sp={}
    for k in range(4):
        m=min(len(a[2*k]),len(b[2*k])); assert m>20 and abs(len(a[2*k])-len(b[2*k]))<2 and a[2*k][:m]==b[2*k][:m],(k,a[2*k][:6],b[2*k][:6]); d=[y-x for x,y in zip(a[2*k+1],b[2*k+1])]; assert all(W[k][0]<=x<=W[k][0]+W[k][1] for x in d),(k,d); n+=len(a[2*k]); sp[k]=[min(d),max(d),len(set(d))]
    note("v4",dict(untagged_edges_unmoved=n,delay_min_max_kinds=sp)); assert not (await c.st())["clash"]
@cocotb.test()
async def v5_back_to_back(dut):
    """Tagged writes every four clocks with a delay of 20: each waiting write is pushed out early by the next. No edge is lost, order is kept, the flag is set. The last one gets its full delay."""
    c=start(dut); await c.boot(); p=prog(0,['s',setp(3,0),pull(),wdl(80),setp(2,2)]+[setp(1,(i+1)&1,tag=1) for i in range(8)]+[wdl(200),jmp('s')]); await fresh(c,p,{(0,0):"uo0",(0,1):"uo1"}); L=[]
    for dl in (0,20):
        for f in F.choose({1:1})+[F.profile(1,dl),F.clear_flag()]: await c.xfer(f)
        c.log=[]; await c.xfer(F.send(0,[0])); await c.step(380); Q=[x[0] for x in c.log]; c.log=None; m=edges(Q,1)[0]; L.append([x-m for x in edges(Q,0) if x>m][:8]); L.append((await c.st())["clash"])
    assert L[0]==[4*(i+1) for i in range(8)] and not L[1] and L[3] and len(L[2])==8 and L[2][-1]==L[0][-1]+20,L; assert [y-x for x,y in zip(L[2],L[2][1:])][:6]==[4]*6,L; note("v5",L)
@cocotb.test()
async def v6_chosen_edge_only(dut):
    """Single-edge mode on a train of 12 edges: for every N only edge N moves, by exactly the set delay."""
    c=start(dut); await c.boot(); p=prog(0,['s',setp(1,0),setp(2,0),pull(),wdl(60),setp(2,2),ldx(6),'l',wdl(80),setp(1,1,tag=1),wdl(80),setp(1,0,tag=1),djnz('l'),wdl(80),jmp('s')]); await fresh(c,p,{(0,0):"uo0",(0,1):"uo1"}); ref=None
    async def shot(): c.log=[]; await c.xfer(F.send(0,[0])); await c.step(1250); Q=[x[0] for x in c.log]; c.log=None; m=edges(Q,1)[0]; return [x-m for x in edges(Q,0) if x>m]
    ref=await shot(); assert len(ref)==12
    for f in F.choose({1:1})+[F.profile(1,33)]: await c.xfer(f)
    for N in range(12): await c.xfer(F.experiment(N)); e=await shot(); assert e==[x+33*(i==N) for i,x in enumerate(ref)],(N,e,ref)
    note("v6_edges",12)
@cocotb.test()
async def v7_reset_with_edges_waiting(dut):
    """Core reset and chip reset while tagged edges are waiting: they must never appear later."""
    c=start(dut); await c.boot(); n=0
    for chip in (0,1):
        for off in range(0,60,7):
            await fresh(c,one(0,1),{(0,0):"uo0",(0,1):"uo1"},table=F.choose({1:1})+[F.profile(1,63,31)]); await c.xfer(F.send(0,[0])); await c.step(60+off)
            if chip: c.d.rst_n.value=0; await c.step(4); assert c.uo&127==0; c.d.rst_n.value=1
            else: await c.xfer(F.control(0,1))
            await c.step(4); a=c.uo&3; c.log=[]; await c.step(200); assert all(x[0]&3==a for x in c.log),(chip,off); c.log=None; n+=1; c.pads={}
    note("v7",n)
@cocotb.test()
async def v8_known_limits(dut):
    """Shared by design: one write counter and one random generator. Two threads that use them together disturb each other. Kept as a test so that the documents stay true."""
    c=start(dut); await c.boot(); p={**one(0,1),**prog(S[1],['s',wdl(53),setp(1,1,tag=2),wdl(53),setp(1,0,tag=2),jmp('s')])}; pads={(0,0):"uo0",(0,1):"uo1"}; r={}
    for name,tab in (("alone",{1:1}),("other thread draws too",{1:1,2:1})):
        await fresh(c,p,pads); z=await shoot(c,0)
        for f in F.choose(tab)+[F.profile(1,5,31),F.experiment(None,per_draw=True),F.seed(77)]: await c.xfer(f)
        r[name]=[await shoot(c,0)-z for _ in range(6)]
    assert r["alone"]==F.random_delays(77,6,5,31) and r["other thread draws too"]!=r["alone"]; note("v8",r)
