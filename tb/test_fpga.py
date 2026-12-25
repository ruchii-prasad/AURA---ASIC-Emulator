"""The FPGA wrapper with its serial bridge, driven bit by bit as a USB serial adapter would."""
import cocotb, sys
from cocotb.clock import Clock
from cocotb.triggers import ClockCycles, FallingEdge, Timer
import aura_frames as F, characterize as K
from aura_asm import *
from test_core import note
D=54
class Ser:
    def __init__(s,d): s.d=d; s.rx=[]; cocotb.start_soon(s.listen())
    async def listen(s):
        while True:
            await FallingEdge(s.d.ext_tx); await ClockCycles(s.d.clk27,D+D//2); v=0
            for i in range(8): v|=int(s.d.ext_tx.value)<<i; await ClockCycles(s.d.clk27,D)
            assert int(s.d.ext_tx.value)==1; s.rx.append(v)
    async def xfer(s,f):
        for b in bytes([len(f)])+bytes(f):
            for x in [0]+[b>>i&1 for i in range(8)]+[1]: s.d.ext_rx.value=x; await ClockCycles(s.d.clk27,D)
        for _ in range(400*len(f)+4000):
            if len(s.rx)>=len(f): break
            await ClockCycles(s.d.clk27,8)
        r,s.rx=s.rx[:len(f)],s.rx[len(f):]; assert len(r)==len(f),r; return bytes(r)
@cocotb.test()
async def b1_bridge(dut):
    """Reset, identity, loading in split frames, then one UART byte checked bit by bit at uo0."""
    import board
    cocotb.start_soon(Clock(dut.clk27,18,"ns").start()); dut.btn_n.value=1; dut.usb_rx.value=1; dut.ext_rx.value=1; dut.ui.value=31; await ClockCycles(dut.clk27,66500); s=Ser(dut)
    r=F.parse_status(await s.xfer(F.status())); assert r["id"]==0xA1,r
    log=[]
    class B(board.Board):
        def __init__(b): pass
        def xfer(b,f): assert len(f)<=255; log.append(bytes(f)); return bytes(len(f))
    B().load({**uart_tx(128,60),**i2c_read(0,34)},{(1,0):"uo0"})
    for f in log: await s.xfer(f)
    got=[]
    async def listen():
        while int(dut.uo.value)&1: await ClockCycles(dut.clk27,1)
        await ClockCycles(dut.clk27,90); v=0
        for i in range(8): v|=(int(dut.uo.value)&1)<<i; await ClockCycles(dut.clk27,60)
        got.append((v,int(dut.uo.value)&1))
    cocotb.start_soon(listen()); await s.xfer(F.send(1,[0x5A])); await ClockCycles(dut.clk27,1200); assert got==[(0x5A,1)],got
    r=F.parse_status(await s.xfer(F.status(1))); assert r["run"] and r["tx_level"]==0; note("b1",{"frames":len(log)+3})
