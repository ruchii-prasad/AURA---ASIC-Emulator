"""Sprint 2: four threads as a system, through the pads. The reference is always the same thread running alone, compared clock for clock."""
import cocotb, random
from test_chip import Chip,start,F
from test_core import note,S,word,UartSink,UartSource,SpiTarget,I2cTarget,rnd
from aura_asm import *
IDLE=[jmp('s')]
PADS={0:("uio0","uio1"),1:("uo0","uo1"),2:("uio2","uio3"),3:("uio4","uio5")}
def victims(k):
    """four quite different jobs, all on two pads of thread k"""
    b=S[k]; return {"uart":uart_tx(b,37),"open drain":prog(b,[setp(3,0),'s',pull(),ldx(8),'l',out(1,1,1),wdl(23),setp(1,1,1),wdl(31),setp(1,0,1),djnz('l'),push(),jmp('s')]),
      "tagged":prog(b,['s',pull(),ldx(8),'l',out(0,tag=3),setp(2,2),wdl(70),setp(2,0),wdl(45),djnz('l'),push(),jmp('s')]),"counter":prog(b,['s',pull(),ldx(200),'l',setp(1,1),setp(1,0),djnz('l'),push(),jmp('s')])}
async def capture(c,k,n):
    """what a scope on thread k's two pads would show"""
    ix=[F.PADS[p] for p in PADS[k]]; L=[]
    for _ in range(n):
        await c.step(1); o=(c.uoe<<16)|(c.uo&127)<<8|c.uio; L.append(tuple(o>>i&1 for i in ix)+tuple(c.uoe>>i&1 for i in ix if i<8))
    return L
async def start_all(c,p,k,table):
    """program, pads, table and data first, then run: every trial starts at the same clock of the thread rotation"""
    c.pads={}; await c.load(p,{(k,0):PADS[k][0],(k,1):PADS[k][1]},run=0,table=table,seed=5); await c.xfer(F.send(k,[0x35,0xC6]))
    for t in range(4):
        if t!=k: await c.xfer(F.send(t,rnd(4)))
    await c.xfer(F.control(1))
@cocotb.test()
async def t1_no_thread_disturbs_another(dut):
    """Every thread in turn does one of four jobs while the other three run random programs on random pads with random tagged writes."""
    c=start(dut); await c.boot(); n=0; moved=0
    for k in range(4):
        others=[p for t in range(4) if t!=k for p in PADS[t]]
        for name,v in victims(k).items():
            tab=F.choose({t:1 for t in range(1,8)})+[F.profile(1,9)]; ref=None
            for trial in range(4):
                random.seed(100*k+trial); p={a:7<<12|(a&~127) for a in range(512)}; p.update({a:7<<12|S[k] for a in range(S[k],S[k]+128)}); p.update(v)
                if trial:
                    for t in range(4):
                        if t!=k: p.update({a:word(a) for a in range(S[t],S[t]+128)})
                for i in range(20): await c.xfer(bytes([0x30,i,0]))
                if trial:
                    for t in range(4):
                        if t!=k:
                            for j in (0,1): await c.xfer(F.connect(PADS[t][j],t,j,j))
                await start_all(c,p,k,tab); L=await capture(c,k,2600); st=await c.st(k)
                if trial==0: ref=L; moved+=sum(a!=b for a,b in zip(L,L[1:])); assert moved
                assert L==ref,(k,name,trial,next(i for i,(a,b) in enumerate(zip(L,ref)) if a!=b)); n+=1
    note("t1",dict(runs=n,clocks_compared=n*2600,edges_in_reference_runs=moved))
@cocotb.test()
async def t2_four_different_protocols_one_is_stuck(dut):
    """UART out, UART in, SPI and I2C together. Then each one in turn is blocked for good (full queue, empty queue or a dead bus) and the other three must finish."""
    c=start(dut); res={}
    for stuck in (None,0,1,2,3):
        random.seed(3); c.dev=[]; c.pads={}; await c.boot(); d=[rnd(4) for _ in S]; rs=rnd(4); P={**uart_tx(S[0],87),**uart_rx(S[1],87),**spi(S[2],40),**i2c(S[3],60)}
        A={(0,0):"uo0",(1,0):"ui0",(2,0):"uo1",(2,1):"uo2",(2,2):"ui1",(2,3):"uo3",(3,0):"uio0",(3,1):"uio1"}
        if stuck==0: P.update(prog(S[0],['s',push(),jmp('s')]))              # fills its queue and stops there
        if stuck==1: P.update(prog(S[1],['s',wev(RISE+3),jmp('s')]))          # waits for an edge that never comes
        if stuck==2: P.update(prog(S[2],['s',pull(),jmp('s')]))              # waits for data that never comes
        await c.load(P,A,wired=(12,13)); await c.step(400); u,r,sp,i=UartSink(0,87),UartSource(4,87,d[1]),SpiTarget(8,rs),I2cTarget(12); r.t0=c.n+300; sp.cs=1; sp.c=0; u.last=1
        class Dead:
            def __call__(s,b): b.pin&=~(1<<12)                                # SCL held low for ever
        c.dev=[u,r,sp,Dead() if stuck==3 else i]
        for t,x in ((0,d[0]),(2,d[2]),(3,d[3])):
            if t!=stuck: await c.xfer(F.send(t,x))
        if stuck==3: await c.xfer(F.send(3,d[3]))
        await c.step(16000); ok={0:u.out==d[0] and set(u.err)=={0},1:None,2:sp.got==d[2],3:i.got==d[3]}; ok[1]=(await c.recv(1,4,60))==d[1]; got2=await c.recv(2,4,60) if stuck!=2 else rs; ok[2]=ok[2] and got2==rs or stuck==2
        res["none" if stuck is None else stuck]={t:bool(ok[t]) for t in range(4) if t!=stuck}; assert all(ok[t] for t in range(4) if t!=stuck),(stuck,ok)
    note("t2_others_finished",res)
@cocotb.test()
async def t3_fair_turns(dut):
    """Four endless SETP loops: every thread changes its pad at the same steady rate, whatever the others do."""
    c=start(dut); await c.boot(); res={}
    for mix in range(3):
        p={}
        for k in range(4): p.update(prog(S[k],['s',setp(1,1),setp(1,0),jmp('s')] if mix==0 or k%2==0 else ['s',wev(RISE+3),jmp('s')] if mix==1 else ['s',pull(),jmp('s')]))
        c.pads={}; await c.load(p,{(k,0):f"uo{k}" for k in range(4)}); await c.step(50); c.log=[]; await c.step(1200); L=[x[0] for x in c.log]; c.log=None
        for k in range(4):
            e=[i for i,(a,b) in enumerate(zip(L,L[1:])) if (b&~a)>>k&1]; g={y-x for x,y in zip(e,e[1:])}
            if mix==0 or k%2==0: assert g=={12},(mix,k,g)                    # three instructions, four clocks each
            else: assert not e
        res[mix]="12 clocks per loop"
    note("t3",res)
@cocotb.test()
async def t4_flags_between_threads(dut):
    """The one intended link: a raised flag reaches all four threads. Waiting threads answer on the same clock distance, the raiser included."""
    c=start(dut); await c.boot(); p=prog(S[0],[setp(3,0),'s',pull(),setp(1,1),raise_(2),clr(FLAG+1),wdl(80),setp(1,0),jmp('s')])
    for k in (1,2,3): p.update(prog(S[k],['s',setp(1,0),clr(FLAG+2),wev(FLAG+2),setp(1,1),wdl(60),jmp('s')]))
    c.pads={}; await c.load(p,{(k,0):f"uo{k}" for k in range(4)}); await c.step(100); D=[]
    for i in range(12):
        c.log=[]; await c.xfer(F.send(0,[0])); await c.step(150+i); L=[x[0] for x in c.log]; c.log=None; t=[next(j for j,v in enumerate(L) if v>>k&1) for k in range(4)]; D.append(tuple(x-t[0] for x in t[1:]))
    assert len(set(D))==1,D; note("t4_clocks_from_the_raisers_edge",D[0])
@cocotb.test()
async def t5_restart_needs_all_four(dut):
    """What the host can and cannot do: a program may restart itself, but stop and core reset act on all threads."""
    c=start(dut); await c.boot(); p={}
    for k in range(4): p.update(prog(S[k],[setp(1,0),'s',wdl(100),setp(1,1),wdl(100),setp(1,0),jmp('s')]))
    c.pads={}; await c.load(p,{(k,0):f"uo{k}" for k in range(4)}); await c.step(500); await c.xfer(F.control(0)); await c.step(20); a=c.uo&15; await c.step(500); assert c.uo&15==a
    await c.xfer(F.control(0,1)); await c.xfer(F.control(0)); await c.xfer(F.control(1)); c.log=[]; await c.step(700); L=[x[0]&15 for x in c.log]; c.log=None; assert all(any((x^y)>>k&1 for x,y in zip(L,L[1:])) for k in range(4)); note("t5","stop and reset are global; all four restart")
