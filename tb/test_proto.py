"""Sprint 2: complete protocol transactions through program memory, execute stage, pad map and pads. Device models are mine, not real parts."""
import cocotb, random
from test_chip import Chip,start,F
from test_core import note,S,UartSink,UartSource,SpiTarget,I2cTarget,rnd
from test_programs import SpiPeer
from test_demo import Eeprom
import characterize as K
from aura_asm import *
class Line:
    """plays a list of (level, clocks) on a pin"""
    def __init__(s,pin,wave): s.i=pin; s.w=[v for v,n in wave for _ in range(n)]; s.k=0
    def __call__(s,b): v=s.w[s.k] if s.k<len(s.w) else 1; s.k+=1; b.pin=b.pin&~(1<<s.i)|v<<s.i
def frame(x,B,stop=1): return [(0,B)]+[(x>>i&1,B) for i in range(8)]+[(stop,B)]
@cocotb.test()
async def u1_uart_patterns_back_to_back(dut):
    """All 256 bytes out and in with no idle time between frames, start and stop bits checked. 87 clocks per bit = 690 kbaud. At 40 clocks per bit the host port of this test (clk/10) could not empty the four-byte queue in time."""
    c=start(dut); await c.boot(); B=87; await c.load({**uart_tx(0,B),**uart_rx(S[1],B)},{(0,0):"uo0",(1,0):"ui0"}); await c.step(100); u=UartSink(0,B); D=list(range(256)); random.Random(1).shuffle(D); W=[]
    for x in D: W+=frame(x,B)
    c.dev=[u,Line(4,[(1,20)]+W)]; got=[]; q=list(D)
    while len(got)<256 or len(u.out)<256:
        x=await c.st(0); f=4-x["tx_level"]
        if q and f: await c.xfer(F.send(0,q[:f])); q=q[f:]
        n=(await c.st(1))["rx_level"]
        if n: got+=list((await c.xfer(F.receive(1,n)))[2:])
        assert c.n<900000,(len(got),len(u.out))
    assert got==D and u.out==D and not u.bad and set(u.err)=={0}; note("u1_bytes_each_way",256)
@cocotb.test()
async def u2_uart_rate_error(dut):
    """How far may the sender's bit time be off? 0x55, 0x00, 0xFF and 0x80 back to back at each error."""
    c=start(dut); await c.boot(); B=100; r={}
    for e in (-6,-5,-4,-3,-2,2,3,4,5,6):
        c.dev=[]; await c.load(uart_rx(0,B),{(0,0):"ui0"}); await c.step(50); d=[0x55,0,0xFF,0x80]; c.dev=[Line(0,[(1,30)]+[y for x in d for y in frame(x,B+e)])]; await c.step(4600); n=(await c.st())["rx_level"]; r[e]=list((await c.xfer(F.receive(0,4)))[2:2+n])==d
    note("u2_percent_error_works",r); assert all(r[e] for e in (-4,-3,-2,2,3,4))
@cocotb.test()
async def u3_uart_bad_frames(dut):
    """Unsupported in the simple receiver: a low stop bit and a short glitch both give a byte. The checked receiver, firmware only, rejects both."""
    c=start(dut); await c.boot(); B=60; r={}
    for name,P in (("simple",uart_rx),("checked",uart_rx_checked)):
        for bad,w in (("good",frame(0x5A,B)),("low stop bit",frame(0x5A,B,0)+[(0,B)]),("glitch",[(0,B//4)])):
            c.dev=[]; await c.load(P(0,B),{(0,0):"ui0"}); await c.step(50); c.dev=[Line(0,[(1,30)]+w+[(1,14*B)]+frame(0x33,B))]; await c.step(40*B); n=(await c.st())["rx_level"]; r[name,bad]=list((await c.xfer(F.receive(0,4)))[2:2+n])
    note("u3",{f"{a}: {b}":[hex(x) for x in v] for (a,b),v in r.items()}); assert r["checked","good"]==[0x5A,0x33] and r["checked","low stop bit"]==[0x33] and r["checked","glitch"]==[0x33] and r["simple","good"]==[0x5A,0x33] and len(r["simple","glitch"])>=1
@cocotb.test()
async def s1_spi_modes(dut):
    """Modes 0-3, full duplex, three bytes per chip select, five frames in a row. Clock idle level and chip select are checked by the peer."""
    c=start(dut); await c.boot(); n=0; A={(2,0):"uo1",(2,1):"uo2",(2,2):"ui1",(2,3):"uo3"}; gaps={}
    for mode in range(4):
        c.dev=[]; await c.load(spi_mode(S[2],20,mode,3),A); await c.step(60); cs=[]; last=[1]
        def w(b):
            v=b.po>>11&1
            if v!=last[0]: cs.append(b.n)
            last[0]=v
        for fr in range(5):
            tx,rx=rnd(3),rnd(3); d=SpiPeer(mode,rx); d.cs=1; c.dev=[d,w]; await c.xfer(F.send(2,tx)); g=await c.recv(2,3); assert d.got==tx and g==rx and not d.bad,(mode,fr); n+=1; await c.step(80)
        assert len(cs)==10; gaps[mode]=min(b-a for a,b in zip(cs[1::2],cs[2::2]))
    note("s1",dict(frames=n,bytes_each_way=3*n)); 
OD={(0,0):"uio0",(0,1):"uio1"}
class Bus(I2cTarget):
    """answers only to its own address"""
    def __init__(s,base,addr): super().__init__(base); s.addr=addr; s.mine=0
    def __call__(s,b):
        super().__call__(b)
        if s.on and s.n==8 and s.pull and len(s.got)%3==1 and s.got[-1]>>1!=s.addr: s.pull=0; s.on=0
@cocotb.test()
async def i1_i2c_transactions(dut):
    """Write, random read with repeated start, read back, and a wrong address, on an AT24C256-style model."""
    c=start(dut); await c.boot(); ee=Eeprom(6,6,2); Q=38; n=0
    async def tr(P,data,k):
        c.dev=[]; await c.load(P,OD,wired=(0,1)); await c.step(50); c.dev=[ee]; await c.send(0,data); return await c.recv(0,k)
    for a,v in ((0x1234,0x5A),(0,0xFF),(0x7FFF,0)):
        r=await tr(i2c_write(0,Q,2),[0xA0,a>>8,a&255,v],1); assert r[0]&15==0 and ee.mem[a]==v; r=await tr(i2c_read(0,Q,2),[0xA0,a>>8,a&255,0xA1],2); assert r[0]&15==0 and r[1]==v,(a,r); n+=2
    r=await tr(i2c_write(0,Q,2),[0xA2,0,0,1],1); assert r[0]&15==15; note("i1",dict(transactions=n+1,wrong_address_reply=bin(r[0]&15)))
@cocotb.test()
async def i2_i2c_stretch_and_dead_bus(dut):
    """Clock stretching works. A clock held low for ever stops this thread only; it goes on when the bus is released. No time-out and no arbitration exist: a foreign low on SDA is only seen as a wrong bit."""
    c=start(dut); await c.boot(); t=I2cTarget(0); await c.load(i2c(0,40),OD,wired=(0,1)); await c.step(50); c.dev=[t]; await c.send(0,[0x12,0x34]); r=await c.recv(0,2); assert t.got==[0x12,0x34] and t.stretched>0 and not t.viol and all(x&1==0 for x in r)
    hold=[1]
    def dead(b):
        low=(b.oe&~b.po)&3; b.pin=b.pin&~3|(int(not low&1 and not hold[0]))|(int(not low>>1&1)<<1)
    c.dev=[dead]; await c.send(0,[0x55]); await c.step(5000); assert (await c.st())["rx_level"]==0; hold[0]=0; r=await c.recv(0,1); assert len(r)==1 and r[0]&1==1; note("i2",dict(stretched_clocks=t.stretched,after_release="finished with NACK, no target present"))
class Arm:
    """SWD target model: needs 50 clocks with data high, the 0xE79E switch word, again 50, then answers a DPIDR read."""
    def __init__(s,idc,pc,pd): s.id=idc; s.c=0; s.ones=0; s.sw=0; s.hist=0; s.st="jtag"; s.pc,s.pd=pc,pd; s.drive=None; s.bits=[]; s.log=[]
    def __call__(s,b):
        ck=b.po>>s.pc&1; host=b.oe>>s.pd&1; d=(b.po>>s.pd&1) if host else (s.drive if s.drive is not None else 1)
        assert not (host and s.drive is not None),"both sides drive SWDIO"
        if ck and not s.c:
            if s.bits: s.drive=s.bits.pop(0)
            elif s.drive is not None: s.drive=None
            if host:
                s.ones=s.ones+1 if d else 0; s.hist=(s.hist>>1|d<<15)&0xffff
                if s.st=="jtag" and s.hist==0xE79E and s.sw: s.st="swd"; s.ones=0
                if s.ones>=50: s.sw=1; s.rst=1; s.st="reset" if s.st in("swd","reset") else s.st; s.req=[]
                elif s.st=="reset": s.st="ready"; s.req=[]
                if s.st=="ready":
                    if d or s.req: s.req.append(d)
                    if len(s.req)==8:
                        v=sum(x<<i for i,x in enumerate(s.req)); s.log.append(v); s.req=[]
                        if v==0xA5: s.bits=[1,0,0]+[s.id>>i&1 for i in range(32)]+[bin(s.id).count("1")&1]; s.wait=1; s.st="done"
        s.c=ck; b.pin=b.pin&~(1<<s.pd)|(d if not host else b.po>>s.pd&1)<<s.pd
@cocotb.test()
async def x1_new_protocol_swd(dut):
    """A protocol AURA was not built for, added as firmware only: read the identity register of an ARM debug port."""
    c=start(dut); await c.boot(); P=swd_id(0,10); used=len(P); res=[]
    for idc in (0x2BA01477,0x0BC12477,0x6BA02477):
        c.dev=[]; await c.load(P,{(0,0):"uo1",(0,1):"uio0"},wired=(1,)); await c.step(50); a=Arm(idc,0,1); c.dev=[a]; await c.send(0,[0x9E,0xE7,0x00,0xA5]); r=await c.recv(0,5); k=swd_parse(r); res.append((k[0],hex(k[1]),k[2])); assert k==(1,idc,True),(k,hex(idc),[hex(x) for x in r],a.st,[hex(x) for x in a.log])
    note("x1",dict(program_words=used,results=res))
@cocotb.test()
async def x2_leds_and_onewire(dut):
    """WS2812 bit times and a 1-Wire reset, presence and byte, at the pads."""
    c=start(dut); await c.boot(); await c.load({**ws2812(S[1],60e6),**onewire(S[2],60)},{(1,0):"uo4",(2,0):"uio3"},wired=(8,)); await c.step(100); H=[]; L=[]; s={"k":0,"v":0}
    def led(b):
        v=b.uo>>4&1
        if v==s["v"]: s["k"]+=1
        else: (H if s["v"] else L).append(s["k"]); s["v"]=v; s["k"]=1
    ow={"t":None,"rst":0,"got":[]}; us=60
    def part(b):
        low=(b.oe&~b.po)>>8&1
        if low and ow["t"] is None: ow["t"]=b.n
        if not low and ow["t"] is not None:
            w=b.n-ow["t"]; ow["t"]=None
            if w>400*us: ow["rst"]=b.n
            else: ow["got"].append(int(w<15*us))
        pull=ow["rst"] and 20*us<b.n-ow["rst"]<120*us; b.pin=b.pin&~256|int(not low and not pull)<<8
    c.dev=[led,part]; await c.send(2,[0,0xCC]); await c.send(1,[0xA5,0x0F,0xC3]); await c.step(1700*us); h=H[-24:]; assert [int("".join("1" if x>30 else "0" for x in h[i:i+8]),2) for i in (0,8,16)]==[0xA5,0x0F,0xC3]
    r=await c.recv(2,1); assert r[0]>>7==0 and sum(x<<i for i,x in enumerate(ow["got"][:8]))==0xCC; note("x2",dict(led_high_ns=sorted({round(x/.06) for x in h}),onewire="reset, presence, write 0xCC"))
