"""Chip-level constrained-random and corner tests, through the Tiny Tapeout pins only. The older tests drive the host port in step with the
clock, never abort a send, never stop a running program and never compare the drop flag with what was really lost.
Tests marked DEFECT state the documented behaviour and fail on the frozen RTL. Set FIXED=1 on a branch that repairs them."""
import cocotb, random, os
from cocotb.triggers import RisingEdge
from test_chip import Chip,start,F,Clock
from asm import *
from test_core import note,S
FIXED=os.environ.get("FIXED","0")=="1"; N=int(os.environ.get("EPISODES","60"))
R=random.Random(int(os.environ.get("ASEED","1")))
class Loose(Chip):
    """Host port with uneven half periods of 5-9 clocks. Each wire's change may arrive one more clock late, on its own (up to 16.7 ns of skew or pad delay)."""
    lo=5; hi=9
    async def xfer(s,data,cut=None):
        """cut = number of bits after which CSn rises"""
        w=[]; h=lambda: R.randint(s.lo,s.hi); bits=[b>>(7-i)&1 for b in data for i in range(8)][:cut]; m=0
        w+=[(0,0,m,0)]*h()
        for b in bits: w+=[(0,0,b,0)]*h(); w+=[(0,1,b,1)]; w+=[(0,1,b,0)]*(h()-1); m=b
        w+=[(0,0,m,0)]*h()+[(1,0,m,0)]*(h()+2); p=[1,0,0]; got=[]
        for x in w:
            if x[3]: got.append(s.miso)
            for i in range(3):
                if x[i]!=p[i] and (s.lag[i] or R.random()<.5): p[i]=x[i]; s.lag[i]=0
                elif x[i]!=p[i]: s.lag[i]=1
            s.ui=p[0]<<4|p[1]<<5|p[2]<<6; await s.step(1)
        return bytes(sum(got[8*k+i]<<(7-i) for i in range(8)) for k in range(len(got)//8))
    lag=[0,0,0]
def go(dut): cocotb.start_soon(Clock(dut.clk,20,"ns").start()); return Loose(dut)
def echo(k,gap): return prog(S[k],['s',pull(),ldx(8),'l',out(0),wdl(gap),inp(0),djnz('l'),push(),jmp('s')])   # byte leaves on a pad, is read back from it and returned
LOOP={(k,0):f"uio{k}" for k in range(4)}
async def setup(c,gaps,**kw): c.pads={}; await c.load({a:w for k in range(4) for a,w in echo(k,gaps[k]).items()},LOOP,drive=tuple(LOOP.values()),**kw)
async def drain(c,k):
    o=[]; idle=0
    while idle<3:
        x=await c.st(k)
        if x["rx_level"]: o+=list((await c.xfer(F.receive(k,x["rx_level"])))[2:]); idle=0
        else: idle+=x["tx_level"]==0; await c.step(200)
    return o
def subseq(a,b): it=iter(b); return all(x in it for x in a)
@cocotb.test()
async def a1_random_host_traffic(dut):
    """Gap: no random test at chip level. Random sends (also too long and cut off), reads, cut-off reads, status, live table writes; four echo threads.
    No byte may be lost, repeated or moved to another thread, and the drop flag must be set exactly when a byte was lost."""
    c=go(dut); await c.boot(); tot=drops=cuts=0; full=[0]*4
    for ep in range(N):
        await setup(c,[R.randint(32,60) for _ in range(4)]); sent=[[] for _ in S]; got=[[] for _ in S]
        for _ in range(40):
            k=R.randrange(4); op=R.random()
            if op<.45:
                x=await c.st(k); room=4-x["tx_level"]; n=R.randint(0,room) if ep%3 else R.randint(1,5); d=[R.randrange(256) for _ in range(n)]
                if R.random()<.25 and n: b=R.randrange(1,8*n+8); cuts+=1; await c.xfer(F.send(k,d),cut=b); d=d[:max(0,b//8-1)]
                else: await c.xfer(F.send(k,d))
                sent[k]+=d; full[k]+=x["tx_full"]>>k&1
            elif op<.85:
                x=await c.st(k); n=x["rx_level"]
                if n and R.random()<.25: b=R.randrange(1,8*n+16); cuts+=1; q=(await c.xfer(F.receive(k,n),cut=b)); got[k]+=list(q[2:])
                elif n: got[k]+=list((await c.xfer(F.receive(k,n)))[2:])
            elif op<.95: await c.xfer(R.choice([F.profile(1,R.randrange(64)),F.choose({R.randint(1,7):1})[0],F.clear_flag()]))
            else: await c.step(R.randrange(300))
        fl=(await c.st())["tx_dropped"]; lost=0
        for k in range(4):
            got[k]+=await drain(c,k); assert subseq(got[k],sent[k]),(ep,k,sent[k],got[k]); lost+=len(sent[k])-len(got[k]); tot+=len(got[k])
        assert fl==(lost>0),(ep,"flag",fl,"lost",lost); drops+=lost
    note("a1",dict(episodes=N,bytes=tot,dropped_and_flagged=drops,cut_frames=cuts,sends_to_full=full))
@cocotb.test(expect_fail=not FIXED)
async def a2_DEFECT_drop_flag_race(dut):
    """Gap: h6 fills a queue only while nothing leaves it. Send one byte to a full queue at every clock offset from the thread's PULL."""
    c=start(dut); await c.boot(); bad=[]
    for off in range(140):
        c.pads={}; await c.load(prog(0,['s',pull(),wdl(2000),'w',push(),jmp('s')]),{},run=0); await c.xfer(F.send(0,[1,2,3,4])); await c.xfer(F.control(1)); await c.step(20)
        await c.xfer(F.send(0,[5])); await c.step(1130+off)     # queue full again; the next PULL is near
        assert (await c.st())["tx_dropped"]==0; await c.xfer(F.send(0,[6])); n=0; fl=(await c.st())["tx_dropped"]
        for _ in range(60):
            x=await c.st()
            if x["rx_level"]: await c.xfer(F.receive(0,x["rx_level"])); n+=x["rx_level"]
            await c.step(100)
        if fl!=(n<6): bad.append((off,fl,n))
    note("a2_wrong_flag_at_offsets",bad); assert not bad
@cocotb.test()
async def a3_reset_at_any_time(dut):
    """Gap: t4 resets the core only. Reset the whole chip, or only the core, at a random clock of random traffic; pads must let go and the chip must work again."""
    c=go(dut); await c.boot(); n=0
    for ep in range(N//2):
        await setup(c,[R.randint(32,60) for _ in range(4)])
        async def traffic():
            for _ in range(4): await c.xfer(F.send(R.randrange(4),[R.randrange(256) for _ in range(3)]),cut=R.choice([None,R.randrange(1,32)]))
        await traffic(); await c.step(R.randrange(60))
        if ep%2:
            d=c.d; d.rst_n.value=0; await c.step(R.randint(3,9)); assert c.uoe==0 and c.uo&127==0; c.ui=0x10; d.rst_n.value=1; await c.step(8)
            x=await c.st(); assert x["id"]==0xA1 and not x["run"] and x["tx_level"]==0 and not x["tx_dropped"],x
        else:
            await c.xfer(F.control(R.randrange(2),1)); x=await c.st(); assert not x["run"] and x["tx_level"]==0 and x["rx_waiting"]==0,x
        await setup(c,[32]*4)
        for k in range(4): d=[R.randrange(256) for _ in range(3)]; await c.xfer(F.send(k,d)); assert await drain(c,k)==d; n+=1
    note("a3_recoveries",n)
@cocotb.test()
async def a4_stop_and_resume(dut):
    """Gap: no test ever stops a running program. Stop at a random clock, wait, run again without a reset: no byte may be lost or repeated.
    Deadlines keep running while stopped, so the bit in progress may be sampled too early after the restart. That is counted, not hidden."""
    c=go(dut); await c.boot(); n=wrong=0
    for ep in range(N):
        await setup(c,[R.randint(32,60) for _ in range(4)]); sent=[[R.randrange(256) for _ in range(4)] for _ in S]
        for k in range(4): await c.xfer(F.send(k,sent[k]))
        for _ in range(3): await c.step(R.randrange(200)); await c.xfer(F.control(0)); await c.step(R.randrange(100)); await c.xfer(F.control(1))
        for k in range(4): g=await drain(c,k); assert len(g)==4,(ep,k,sent[k],g); n+=4; wrong+=sum(a!=b for a,b in zip(g,sent[k]))
    note("a4_bytes_across_stops",dict(bytes=n,changed_by_the_stop=wrong))
@cocotb.test(expect_fail=True)
async def a5_DEFECT_connecting_a_pad_makes_an_event(dut):
    """Gap: programs in the tests always CLR first. Connect a pad that is low, then run a program that waits for a falling edge without CLR. No edge was ever on the pad."""
    c=start(dut); await c.boot(); c.pin&=~1; c.pads={}; await c.load(prog(0,['s',wev(FALL),push(),jmp('s')]),{(0,0):"ui0"}); await c.step(100); x=await c.st(); note("a5_false_events",x["rx_level"]); assert x["rx_level"]==0
@cocotb.test()
async def a6_connect_then_core_reset(dut):
    """Work-around for a5: core reset after the pads are connected forgets the false edge and keeps the pad map."""
    c=start(dut); await c.boot(); c.pin&=~1; c.pads={}; await c.load(prog(0,['s',wev(FALL),push(),jmp('s')]),{(0,0):"ui0"},run=0); await c.step(20)
    for f in (F.control(0,1),F.control(0,0),F.control(1)): await c.xfer(f)
    await c.step(100); assert (await c.st())["rx_level"]==0; c.pin|=1; await c.step(20); c.pin&=~1; await c.step(40); assert (await c.st())["rx_level"]==1
@cocotb.test(expect_fail=True)
async def a7_DEFECT_long_gap_reads_short(dut):
    """Gap: the model wraps like the RTL. ISA.md: gap 'at most 255'. Two edges 65,536 + 20 clocks apart must read 255."""
    c=start(dut); await c.boot(); c.pads={}; await c.load(prog(0,['s',clr(RISE),wev(RISE),clr(FALL),wev(FALL,1),push(),jmp('s')]),{(0,0):"ui0"}); c.pin&=~1; await c.step(50); res={}
    for g in (20,200,300,40000,65535+21,65536+200):
        c.pin|=1; await c.step(g); c.pin&=~1; await c.step(60); r=await c.recv(0,1); res[g]=r[0]
    note("a7_gap_read",res); assert all(v==min(g,255) for g,v in res.items()),res
async def late(c,stall,fix):
    """Thread hands over bytes until the queue is full, host reads late, thread then waits 40 clocks and pulses a pad."""
    c.pads={}; await c.load(prog(0,[setp(1,0),pull(),push(),push(),push(),push(),push()]+([raise_(3),wev(FLAG+3)] if fix else [])+[wdl(40),setp(1,1),'e',jmp('e')]),{(0,0):"uo0"}); await c.xfer(F.send(0,[0])); await c.step(stall)
    assert not c.po&1; await c.xfer(F.receive(0,4)); n=0
    while not c.po&1 and n<70000: await c.step(1); n+=1
    return n
@cocotb.test(expect_fail=True)
async def a8_DEFECT_wait_after_long_stall(dut):
    """Gap: no test stalls a PUSH for long. A deadline more than 32,767 clocks old looks like one in the future, so WDL waits instead of passing."""
    c=start(dut); await c.boot(); r={s:await late(c,s,0) for s in (1000,30000,34000,50000,64000)}; note("a8_clocks_until_the_pulse",r); assert all(v<100 for v in r.values()),r
@cocotb.test()
async def a9_raise_and_wait_cures_a8(dut):
    c=start(dut); await c.boot(); r={s:await late(c,s,1) for s in (1000,34000,50000)}; note("a9_clocks_until_the_pulse",r); assert all(v<100 for v in r.values()),r
@cocotb.test()
async def b1_host_clock_margin(dut):
    """Gap: h7 has no outside delay at all. Pins change just after a clock edge, which is already the worst phase. Here each edge may arrive one clock later on top, standing for pads and cable."""
    c=go(dut); await c.boot(); res={}
    for h in (7,6,5,4,3):
        await setup(c,[40]*4); c.lo=c.hi=h; bad=0; back=0
        for _ in range(300): bad+=(await c.xfer(F.status(0)))[4]!=0xA1
        for _ in range(10):
            d=[R.randrange(256) for _ in range(4)]; await c.xfer(F.send(1,d)); await c.step(2200); back+=(await c.xfer(F.receive(1,4)))[1:]!=bytes([4]+d)
        res[f"clk/{2*h}"]=dict(wrong_status=bad,wrong_loopbacks=back); c.lo=c.hi=8; c.d.rst_n.value=0; await c.step(5); c.d.rst_n.value=1; await c.step(8)
    note("b1_errors",res); assert all(res[f"clk/{2*h}"]==dict(wrong_status=0,wrong_loopbacks=0) for h in (7,6,5))
@cocotb.test()
async def c1_gap_whole_range(dut):
    """Gap: two planted bugs in the saturation survived every older test. Every boundary, and long gaps with only one high bit set."""
    c=start(dut); await c.boot(); c.pads={}; await c.load(prog(0,['s',clr(RISE),wev(RISE),clr(FALL),wev(FALL,1),push(),jmp('s')]),{(0,0):"ui0"}); c.pin&=~1; await c.step(50); n=0
    for g in [9,63,64,127,128,129,200,254,255,256,257,511,512,1024,2048,4096+5,8192+5,16384+5,32768+5,61440+5]:
        c.pin|=1; await c.step(g); c.pin&=~1; await c.step(60); r=await c.recv(0,1); assert r[0]==min(g,255),(g,r); n+=1
    note("c1_gaps",n)
@cocotb.test()
async def c2_new_program_after_stop(dut):
    """Gap: programs were only ever loaded after a core reset. Stop, replace one instruction, run again."""
    c=start(dut); await c.boot(); c.pads={}; P=prog(0,['s',ldx(1),pull(),setp(1,0),wdl(40),setp(1,1),jmp('s')]); await c.load(P,{(0,0):"uo0"}); await c.step(60)
    for w in (40,90,55):
        await c.xfer(F.control(0)); await c.xfer(F.program({3:wdl(w)})[0]); await c.xfer(F.control(1)); c.log=[]; await c.xfer(F.send(0,[1])); await c.step(300); v=[x[0]&1 for x in c.log]; c.log=None; assert v.count(0)==w,(w,v.count(0))
