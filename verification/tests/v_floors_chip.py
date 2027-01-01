"""Audit probes on the whole chip: host bandwidth, queue starvation."""
import cocotb
from test_chip import start, F
from test_core import note, rnd
from v_floors import txk, E1, bits
from protocols import *
async def stream(c,thread,data,gap=0):
    h=c.half; c.ui=0; await c.step(h)
    for v in [0x40|thread]+list(data):
        for i in range(7,-1,-1): c.ui=(v>>i&1)<<6; await c.step(h); c.ui|=0x20; await c.step(h)
        c.ui&=0x40
        if gap: await c.step(gap)
    await c.step(h); c.ui=0x10; await c.step(h)
def gated(b,B):
    """like txk, but waits for pin 3 so the queue is full at the start"""
    f=B//4-1; p=[setp(1,1),clr(RISE+3),wev(RISE+3),pull(),jmp('q'),'p',out(0,1)]+[pull()]+[NOP]*(f-1)+['q']
    for i in range(6): p+=[out(0,1)]+[NOP]*f
    return prog(b,p+[out(0,1)]+[NOP]*(f-1)+[jmp('p')])
@cocotb.test()
async def c1_starvation(dut):
    """gap-free bytes on one line while the host streams one endless frame, by bit time and SCK"""
    c=start(dut); await c.boot(); R={}
    for half in (4,5):
        for B in (8,12,16,20):
            c.half=half; best=0
            for n in (4,6,8,12,16,24,40):
                if 8*B>16*half and n>8: gap=8*B-16*half          # pace the host to the line, so the queue never overflows
                else: gap=max(0,8*B-16*half)
                c.dev=[]; await c.xfer(bytes([0x30,0])+bytes(20)); c.pads={}; c.pin=0xFFFF; await c.load(gated(0,B),{(0,0):"uo0",(0,3):"ui3"},run=0); c.pin&=~8; await c.xfer(F.control(1)); await c.step(30)
                d=[0x55]*n; r=[]; k=[0]
                def dev(c): r.append(c.po&1)
                c.dev=[dev]
                async def go():
                    h=c.half; c.ui=0; await c.step(h)
                    for m,v in enumerate([0x40]+d):
                        for i in range(7,-1,-1): c.ui=(v>>i&1)<<6; await c.step(h); c.ui|=0x20; await c.step(h)
                        c.ui&=0x40
                        if m==min(3,n): c.pin|=8
                        if gap and m>=3: await c.step(gap)
                    await c.step(h); c.ui=0x10; await c.step(h)
                await go(); await c.step(64*B+100); c.dev=[]; e=E1(r); ok=len(e)==8*n and {y-x for x,y in zip(e,e[1:])}=={B}
                if not ok: break
                best=n
            R[f"SCK clk/{2*half}, {B} clocks per bit"]=best
    note("c1_gap_free_bytes_of_40",R)
@cocotb.test()
async def c2_host_receive(dut):
    """a thread pushes a running count as fast as the queue allows; the host polls with 4-byte reads. Clocks per byte delivered"""
    c=start(dut); await c.boot(); R={}
    for half in (4,5):
        c.half=half; c.dev=[]; c.pads={}; await c.load(prog(0,['s',pull(),'l',push(),jmp('l')]),{},run=0); await c.xfer(F.send(0,[1])); await c.xfer(F.control(1)); await c.step(100); t=c.n; n=0
        for _ in range(40): r=await c.xfer(F.receive(0,4)); n+=min(4,r[1])
        R[f"clk/{2*half}"]={"bytes":n,"clocks_per_byte":round((c.n-t)/n,1)}
    note("c2_host_receive",R)
@cocotb.test()
async def c3_host_send(dut):
    c=start(dut); await c.boot(); R={}
    for half in (4,5):
        c.half=half; c.dev=[]; c.pads={}; await c.load(prog(0,['s',pull(),jmp('s')]),{},run=1); t=c.n; await stream(c,0,rnd(100)); st=await c.st(0); R[f"clk/{2*half}"]={"clocks_per_byte":round((c.n-t)/100,1),"dropped":st["tx_dropped"]}
    note("c3_host_send",R)
