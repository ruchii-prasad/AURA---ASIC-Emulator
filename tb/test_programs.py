"""Standard protocol settings at the 60 MHz target clock, and AURA in the peripheral role. Models are mine, not real parts."""
import cocotb, random
from test_core import new,clock,note,S,UartSink,UartSource,setpin,I2cTarget
from aura_asm import *
CLK=60e6
@cocotb.test()
async def p1_uart_standard_rates(dut):
    clock(dut); r=[]
    for baud in (9600,19200,38400,57600,115200,230400,460800,921600,3000000):
        B=round(CLK/baud); d=[0x55,0x00,0xA7]; b=await new(dut,{**uart_tx(S[0],B),**uart_rx(S[1],B)}); u,x=UartSink(0,B),UartSource(4,B,d); x.t0=100; b.dev=[u,x]; b.tx[0]=list(d); await b.run(B*34+400); assert u.out==d and b.rx[1]==d and set(u.err)=={0},(baud,u.out,b.rx[1],set(u.err)); r.append([baud,round((CLK/B/baud-1)*1e6)])
    note("p1_baud_and_rate_error_ppm",r)
class SpiPeer:
    def __init__(s,mode,data): s.pol,s.pha=mode>>1,mode&1; s.data=data; s.c=s.pol; s.cs=1; s.got=[]; s.q=0; s.bad=0
    def __call__(s,b):
        c,m,cs=b.po>>8&1,b.po>>9&1,b.po>>11&1
        if s.cs and not cs:
            s.n=0; s.v=0; s.bad+=c!=s.pol; s.bits=[x>>(7-i)&1 for x in s.data for i in range(8)]
            if not s.pha: s.q=s.bits[0]
        if not cs and c!=s.c:
            lead=c!=s.pol
            if lead!=bool(s.pha):
                s.v=s.v<<1|m; s.n+=1
                if s.n%8==0: s.got.append(s.v&255)
            elif s.pha: s.q=s.bits[min(s.n,len(s.bits)-1)]
            elif s.n<len(s.bits): s.q=s.bits[s.n]
        s.c,s.cs=c,cs; setpin(b,10,s.q)
@cocotb.test()
async def p2_spi_all_modes(dut):
    clock(dut); mn={}
    for mode in range(4):
        for H in (14,16,18,20,30):
            ok=True
            for sd in range(3):
                random.seed(sd); tx=[random.randrange(256) for _ in range(3)]; rx=[random.randrange(256) for _ in range(3)]; b=await new(dut,spi_mode(S[2],H,mode,3)); d=SpiPeer(mode,rx); d.cs=1; await b.run(20); b.dev=[d]; b.tx[2]=list(tx); await b.run(H*70+700); ok&=d.got==tx and b.rx[2]==rx and not d.bad
            if ok: mn.setdefault(mode,2*H)
        assert ok,mode
    note("p2_fastest_tested_clocks_per_bit",mn)
@cocotb.test()
async def p3_spi_peripheral(dut):
    clock(dut); res={}
    for H in (40,30,24,20,16,14,12):
        ok=True
        for sd in range(4):
            random.seed(sd); rep=random.randrange(256); cmd=random.randrange(256); b=await new(dut,spi_target(S[2])); setpin(b,8,0); setpin(b,11,1); b.tx[2]=[rep]; got=[]; t0=200+sd
            def ctl(b):
                t=b.n-t0
                if t==0: setpin(b,11,0)
                if t>=0 and t<=H*18:
                    k,ph=divmod(t-H,2*H) if t>=H else (-1,0)
                    if t<H: setpin(b,9,cmd>>7&1)
                    elif k<8:
                        if ph==0: got.append(b.po>>10&1); setpin(b,8,1)
                        if ph==H: setpin(b,8,0); setpin(b,9,cmd>>(6-k)&1 if k<7 else 0)
                if t==H*18: setpin(b,11,1)
            b.dev=[ctl]; await b.run(t0+H*20+100); ok&=b.rx[2]==[cmd] and int("".join(map(str,got)),2)==rep
        res[2*H]=ok
    note("p3_works_at_clocks_per_bit",res); assert res[80] and res[60]
@cocotb.test()
async def p4_i2c_rate(dut):
    clock(dut); r={}
    for khz in (100,400):
        Q=i2c_q(CLK,khz); b=await new(dut,i2c(S[3],Q)); d=I2cTarget(12); d.st=1; rise=[]; last=[1]
        def w(b):
            c=b.pin>>12&1
            if c and not last[0]: rise.append(b.n)
            if not c and last[0]: fall.append(b.n)
            last[0]=c
        fall=[]; b.dev=[d,w]; b.tx[3]=[0xA0]; await b.run(round(CLK/khz/1000)*14+400); p=max(y-x for x,y in zip(rise[:7],rise[1:8])); pm=min(y-x for x,y in zip(rise[:7],rise[1:8])); hi=min(f-x for x in rise[:8] for f in fall if f>x) if 0 else min(next(f for f in fall if f>x)-x for x in rise[:8]); lo=min(next(x for x in rise if x>f)-f for f in fall[1:8])
        r[khz]={"Q":Q,"kHz":round(CLK/pm/1e3,1),"high ns":round(hi/CLK*1e9),"low ns":round(lo/CLK*1e9)}; assert CLK/pm<=khz*1e3 and d.got==[0xA0]
    note("p4_i2c",r); assert r[400]["low ns"]>=1300 and r[400]["high ns"]>=600
@cocotb.test()
async def p5_i2c_peripheral_against_our_controller(dut):
    """Thread 0 is the controller, thread 3 the peripheral, on one open-drain bus. Writes, repeated-start reads, a wrong address, 100 and 400 kHz."""
    clock(dut); n=0
    for khz in (100,400):
        Q=i2c_q(CLK,khz)
        def bus(b):
            low=b.oe&~b.po; scl=not (low|low>>12)&1; sda=not (low>>1|low>>13)&1
            for p in (0,12): setpin(b,p,scl)
            for p in (1,13): setpin(b,p,sda)
        for sd in range(6):
            random.seed(sd); A=random.randrange(8,120); w=[random.randrange(256),random.randrange(256)]; rep=random.randrange(256)
            b=await new(dut,{**i2c_write(0,Q),**i2c_target(S[3],A)}); b.dev=[bus]; b.tx[0]=[A<<1]+w; await b.run(150*Q+2500); assert b.rx[3]==w and b.rx[0][0]&7==0,(khz,A,w,b.rx); n+=1
            b=await new(dut,{**i2c_read(0,Q),**i2c_target(S[3],A)}); b.dev=[bus]; b.tx[0]=[A<<1,w[0],A<<1|1]; b.tx[3]=[rep]; await b.run(200*Q+3500); assert b.rx[3]==[w[0]] and b.rx[0][0]&7==0 and b.rx[0][1]==rep,(khz,A,w,rep,b.rx); n+=1
            b=await new(dut,{**i2c_write(0,Q),**i2c_target(S[3],A)}); b.dev=[bus]; b.tx[0]=[(A^1)<<1]+w; await b.run(150*Q+2500); assert b.rx[3]==[] and b.rx[0][0]&7==7; n+=1
    note("p5_transactions",n)
@cocotb.test()
async def p6_ws2812_and_onewire(dut):
    clock(dut); b=await new(dut,ws2812(S[1],CLK)); tr=[]; b.dev=[lambda b: tr.append(b.po>>4&1)]; d=[0xA5,0x0F,0xC3]; b.tx[1]=list(d); await b.run(2300); h=[]; k=0
    for v in tr:
        if v: k+=1
        elif k: h.append(k); k=0
    h=h[-24:]; assert [int("".join('1' if x>30 else '0' for x in h[i:i+8]),2) for i in (0,8,16)]==d; hi=sorted(set(h)); note("p6_ws2812_high_ns",[round(x/CLK*1e9) for x in hi])
    us=60; dev={"t":None,"n":0,"pull":0,"got":[],"rst":0}; send=[1,0,1,1,0,0,1,0]
    def part(b):
        low=(b.oe&~b.po)&1; q=dev
        if low and q["t"] is None: q["t"]=b.n; q["slot"]=b.n
        if not low and q["t"] is not None:
            w=b.n-q["t"]; q["t"]=None
            if w>400*us: q["rst"]=b.n
            elif q["n"]<16: q["got"].append(int(w<15*us)); q["n"]+=1
        q["pull"]=(q["rst"] and 20*us<b.n-q["rst"]<120*us) or (q["n"]>=7 and "slot" in q and q["n"]<16 and b.n-q["slot"]<30*us and len(q["got"])>=8 and not send[(len(q["got"])-(0 if low or b.n-q["slot"]<7*us else 1))%8])
        setpin(b,0,int(not low and not q["pull"]))
    b=await new(dut,onewire(0,us)); b.dev=[part]; b.tx[0]=[0,0xCC]; await b.run(us*1700); assert b.rx[0][0]>>7==0 and int("".join(map(str,dev["got"][:8][::-1])),2)==0xCC,(b.rx[0],dev["got"]); note("p6_onewire","reset, presence and byte write")
