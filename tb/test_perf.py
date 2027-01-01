"""Measures how the execute slots are used. Works on the frozen core and on V2. A slot is `waiting` when the instruction keeps its PC, `working` otherwise."""
import cocotb, random
from test_core import new, clock, note, S, rnd, SpiTarget
from aura_asm import *
async def use(dut, prog, tx, clocks, dev=()):
    b = await new(dut, prog); c = {"work": 0, "wait": 0, "idle": 0}
    def m(b):
        if int(dut.go.value): c["wait" if int(dut.npc.value) == int(dut.pc.value) else "work"] += 1
        else: c["idle"] += 1
    b.dev = [m] + list(dev); b.tx = [list(t) for t in tx]; await b.run(clocks); return c, b
@cocotb.test()
async def slots(dut):
    clock(dut); random.seed(1); R = {}
    for name, f in {"four UART senders, 115200 at 60 MHz": lambda k: uart_tx(S[k], 521), "four SPI, 28 clocks per bit": lambda k: spi_frame(S[k], 14, 1), "four WS2812": lambda k: ws2812(S[k], 60e6)}.items():
        p = {}; [p.update(f(k)) for k in range(4)]; c, _ = await use(dut, p, [rnd(200)] * 4, 6000); n = sum(c.values()); R[name] = {k: round(v / n, 3) for k, v in c.items()}
    try:
        from protocols3 import spi_fast
        p = {}; [p.update(spi_fast(S[k], 2, 4)) for k in range(4)]; c, _ = await use(dut, p, [rnd(400)] * 4, 6000); n = sum(c.values()); R["V2: four SPI, 4 clocks per bit"] = {k: round(v / n, 3) for k, v in c.items()}
    except ImportError: pass
    note("slot_use", R)
@cocotb.test()
async def bytes_per_clock(dut):
    """one thread, SPI bytes moved in 6000 clocks with the queue always full"""
    clock(dut); R = {}
    def count(b): return len(b.rx[0])
    _, b = await use(dut, spi_frame(0, 14, 4), [rnd(900), [], [], []], 6000); R["frozen program, 28 clocks per bit"] = count(b)
    try:
        from protocols3 import spi_fast
        for h in (1, 2): _, b = await use(dut, spi_fast(0, h, 4), [rnd(900), [], [], []], 6000); R[f"engine, {2*h} clocks per bit"] = count(b)
    except ImportError: pass
    note("spi_bytes_in_6000_clocks", R)
