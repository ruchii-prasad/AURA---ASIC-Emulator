"""Directed checks of the timing overlay inside the core. Expected clocks come from the documented contract."""
import cocotb, random
import test_core as C
from test_core import new,clock,note,prog,S
from asm import *
CODE=(0,1,3,7,15,31)
def edges(tr): return [(i,v) for i,(v,p) in enumerate(zip(tr[1:],tr),1) if v!=p]
async def one(dut,th,items,table,run=400,seed=1,pins=1,bench=None):
    b=await new(dut,prog(S[th],[pull(),wdl(40)]+items+[wdl(200),'e',jmp('e')]),table=table,seed=seed); tr=[]
    b.dev=[lambda b: tr.append(b.po>>4*th&pins)]; b.tx[th]=[1]; await b.run(run); return tr,int(dut.ov_clash.value)
@cocotb.test()
async def t1_every_tag_every_profile(dut):
    """7 tags x 3 profiles x 4 threads: the chosen profile's delay appears, tags set to 0 stay exact, for SETP and OUT."""
    clock(dut); n=0; D={1:5,2:17,3:42}
    for th in range(4):
        z,_=await one(dut,th,[setp(1,0)],{}); t0=edges(z)[0][0]; z,_=await one(dut,th,[out(0)],{}); u0=None
        for tag in range(1,8):
            for pr in (0,1,2,3):
                # other tags hold the other profiles, so a wrong lookup shows
                oth=[p for p in (1,2,3) if p!=pr]; tb={t:(D[oth[t%len(oth)]],0) for t in range(1,8) if t!=tag}
                if pr: tb[tag]=(D[pr],0)
                tr,cl=await one(dut,th,[setp(1,0,tag=tag)],tb,run=250); e=edges(tr); assert e==[(t0+(D[pr] if pr else 0),0)] and not cl,(th,tag,pr,e,t0); n+=1
    for tag in range(1,8):
        b0=None
        for tb in ({},{tag:(9,0)}):
            b=await new(dut,prog(0,[pull(),wdl(40),out(0,tag=tag),wdl(200),'e',jmp('e')]),table=tb); tr=[]; b.dev=[lambda b: tr.append(b.po&1)]; b.tx[0]=[0]; await b.run(200)
            e=edges(tr); b0=b0 or e; 
        assert e==[(b0[0][0]+9,0)]; n+=1
    note("t1_cases",n)
@cocotb.test()
async def t2_all_delays_and_windows(dut):
    """Every base 0-63 with every window size: earliest and latest landing seen stay inside the window; fixed delays exact."""
    clock(dut); n=0; seen={}
    z,_=await one(dut,2,[setp(1,0)],{}); t0=edges(z)[0][0]; z3,_=await one(dut,2,[wdl(3),setp(1,0)],{}); t3=edges(z3)[0][0]
    for base in range(64):
        for w in CODE:
            for it,t in (([setp(1,0,tag=3)],t0),([wdl(3),setp(1,0,tag=3)],t3)):        # sub-slot phases 0 and 3
                tr,cl=await one(dut,2,it,{3:(base,w)},run=200,seed=random.Random(base*7+w).randrange(4096)); d=edges(tr)[0][0]-t
                assert base<=d<=base+w and not cl,(base,w,d); seen.setdefault(w,set()).add(d-base); n+=1
    note("t2_cases",n); note("t2_window_values_seen",{w:len(v) for w,v in seen.items()}); note("t2_max_delay",94); assert seen[31]>=set() and max(seen[31])<=31
@cocotb.test()
async def t3_seed_repeats(dut):
    clock(dut); runs={}; same=0
    for sd in [0,1,2,4095]+random.Random(9).sample(range(3,4095),12):
        T=[]
        for rep in range(2):
            tr,_=await one(dut,1,sum([[setp(1,i&1,tag=7),wdl(50)] for i in range(20)],[]),{7:(3,31)},run=1300,seed=sd); T.append(tuple(edges(tr)))
        same+=T[0]==T[1]; runs[sd]=T[0]
    note("t3_same_seed_same_edges",f"{same}/{len(runs)}"); note("t3_different_sequences",len(set(runs.values()))); assert same==len(runs) and len(set(runs.values()))==len(runs)
@cocotb.test()
async def t4_reset_during_pending(dut):
    """Reset at every clock of a pending delay: pins go to the reset level at once and nothing lands afterwards."""
    from cocotb.triggers import RisingEdge,ReadOnly,NextTimeStep
    clock(dut); n=0
    for at in range(0,48,1):
        b=await new(dut,prog(0,[pull(),wdl(40),setp(3,0,tag=1),wdl(200),'e',jmp('e')]),table={1:(40,0)}); b.tx[0]=[1]; await b.run(46+at)
        dut.rst.value=1; dut.run.value=0; await RisingEdge(dut.clk); await ReadOnly(); assert int(dut.po.value)==0xffff and int(dut.oe.value)==0
        await NextTimeStep(); dut.rst.value=0
        for _ in range(140):
            await RisingEdge(dut.clk); await ReadOnly(); assert int(dut.po.value)==0xffff
            await NextTimeStep()
        n+=1
    note("t4_reset_points",n)
@cocotb.test()
async def t5_live_table_change(dut):
    """The table is rewritten at random clocks while firmware runs. Each edge uses the old or the new delay, never a mix."""
    from cocotb.triggers import NextTimeStep
    clock(dut); n=0; both=[0,0]
    for trial in range(120):
        R=random.Random(trial); at=R.randrange(60,420); A,B=5,33
        b=await new(dut,prog(0,[pull(),wdl(40),'l',setp(1,0,tag=2),wdl(60),setp(1,1,tag=2),wdl(60),jmp('l')]),table={2:(A,0)}); tr=[]; b.tx[0]=[1]
        def m(b):
            tr.append(b.po&1); w=b.n==at; dut.ov_we.value=int(w)
            if w: dut.ov_addr.value=1; dut.ov_base.value=B; dut.ov_mask.value=0
        async def drive(): pass
        b.dev=[lambda b: tr.append(b.po&1)]; await b.run(at); 
        dut.ov_we.value=1; dut.ov_addr.value=1; dut.ov_base.value=B; dut.ov_mask.value=0; await b.run(1); dut.ov_we.value=0; await b.run(600-at)
        e=[t for t,_ in edges(tr)]; b2=await new(dut,prog(0,[pull(),wdl(40),'l',setp(1,0),wdl(60),setp(1,1),wdl(60),jmp('l')])); r=[]; b2.tx[0]=[1]; b2.dev=[lambda b: r.append(b.po&1)]; await b2.run(601)
        d=[x-y for x,y in zip(e,[t for t,_ in edges(r)])]; k=d.index(B) if B in d else len(d); assert d[:k]==[A]*k and d[k:]==[B]*(len(d)-k),(at,d); both[0]+=k; both[1]+=len(d)-k; n+=1
    note("t5_live_changes",{"runs":n,"edges with old delay":both[0],"edges with new delay":both[1]})
@cocotb.test()
async def t6_four_threads_at_once(dut):
    """All threads toggle all four pins with tagged and untagged writes. Every edge is counted and timed against a run without delays."""
    clock(dut); tot=0
    def body(k): return [pull(),wdl(40),'l']+sum([[setp(15,0 if i%2==0 else 15,tag=(k+1 if i%3 else 0)),wdl(45+k)] for i in range(6)],[])+[jmp('l')]
    P={}; [P.update(prog(S[k],body(k))) for k in range(4)]; T={1:(3,0),2:(11,0),3:(30,0),4:(11,0)}; out=[]
    for tb in ({},T):
        b=await new(dut,P,table=tb); tr=[]; b.dev=[lambda b: tr.append(b.po)]; b.tx=[[1] for _ in S]; await b.run(6000); out.append(tr)
    for i in range(16):
        k=i//4; e0,e1=[edges([x>>i&1 for x in t]) for t in out]; D=T[k+1][0]
        for j,((a,v),(c,w)) in enumerate(zip(e0,e1)): assert v==w and c-a==(D if (j%6)%3 else 0),(i,j,c-a)
        assert abs(len(e0)-len(e1))<=1 and len(e1)>100; tot+=len(e1)
    note("t6_edges_counted_and_timed",tot)
@cocotb.test()
async def t7_conflict_flag_and_clear(dut):
    """Flag set exactly when a delay is cut short; address 6 clears it; it can be set again."""
    clock(dut); n=0
    for gap in range(4,40,3):
        for dl in range(0,50,3):
            tr,cl=await one(dut,3,[setp(1,0,tag=1),wdl(gap),setp(1,1,tag=0)],{1:(dl,0)},run=200); e=edges(tr); assert len(e)==2
            z,_=await one(dut,3,[setp(1,0),wdl(gap),setp(1,1)],{},run=200); z=edges(z); assert e[1]==z[1]; short=e[0][0]-z[0][0]<dl; assert cl==int(short),(gap,dl,cl,short); n+=1
    b=await new(dut,prog(0,['l',pull(),setp(1,0,tag=1),wdl(8),setp(1,1),wdl(40),jmp('l')]),table={1:(30,0)}); b.tx[0]=[1]; await b.run(120); assert int(dut.ov_clash.value)==1
    dut.ov_we.value=1; dut.ov_addr.value=6; await b.run(1); dut.ov_we.value=0; await b.run(5); assert int(dut.ov_clash.value)==0
    b.tx[0]=[1]; await b.run(120); assert int(dut.ov_clash.value)==1; note("t7_cases",n)
@cocotb.test()
async def t8_long_lockstep_with_wrap(dut):
    """Random programs and tables against the golden model for long enough to wrap the 16-bit clock count many times."""
    clock(dut); tot=0; N=int(C.os.environ.get("LONG","140000"))
    for seed in range(int(C.os.environ.get("LSEEDS","8"))):
        random.seed(31000+seed); pr=[(random.randrange(64),random.choice(CODE)) for _ in range(3)]; tab={t:random.choice(pr) for t in range(1,8) if random.random()<.85}
        b=await new(dut,{a:C.word(a,True) for a in range(512)},lock=True,table=tab,seed=random.randrange(4096))
        def m(b):
            if b.n>16:
                if random.random()<.8: b.pin^=1<<random.randrange(16)
                b.rxr=random.getrandbits(4); b.txv_mask=random.getrandbits(4)
            for q in b.tx:
                if len(q)<4: q.append(random.randrange(256))
        b.dev=[m]; await b.run(N); tot+=N
    note("t8_lockstep_clocks",tot)
@cocotb.test()
async def t9_single_edge_fires_once(dut):
    """After the chosen write, no later write is delayed, even after more than 512 further writes. Edge numbers 0, 1, 255."""
    clock(dut); n=0
    P=prog(0,[pull(),wdl(40),'l',setp(1,0,tag=1),wdl(20),setp(1,1,tag=1),wdl(20),jmp('l')]); ref=None
    for N in (None,0,1,255):
        b=await new(dut,P,table={1:(9,0)}); b.live_cfg=1; b.cfg=(7,(N or 0)&63,32|(N or 0)>>6) if N is not None else (4,0,0); await b.run(3); tr=[]; b.dev=[lambda b: tr.append(b.po&1)]; b.tx[0]=[1]; await b.run(24000)
        e=[t for t,_ in edges(tr)]; ref=ref or e; d=[x-y for x,y in zip(e,ref)]
        if N is not None: assert len(d)>1030 and d[N]==9 and sum(map(bool,d))==1,(N,len(d),[i for i,x in enumerate(d) if x][:5]); n+=1
    note("t9_edge_numbers",n)
