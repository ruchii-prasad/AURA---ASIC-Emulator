"""The board test of the shift engines, run against the simulated chip with and without the jumper wire."""
import cocotb
from test_chip import start
from test_core import note
import bench_xfer as X
async def serve(dut, wire):
    c = start(dut); await c.boot(); base = c.step; c.pads = {}
    async def step(n=1):
        for _ in range(n):
            await base(1)
            if wire: c.pin = c.pin & ~(1 << 90) | (c.uo >> 2 & 1) << 90
    if wire: c.pads[90] = "ui1"
    c.step = step
    async def run(g):
        try: f = next(g)
        except StopIteration as e: return e.value
        while True:
            r = await c.xfer(f); await c.step(300)
            try: f = g.send(bytes(r))
            except StopIteration as e: return e.value
    return run
@cocotb.test()
async def w1_no_wires(dut):
    run = await serve(dut, 0)
    for t in X.TESTS: v, ok = await run(t(1)); print("BENCH", t.__name__, ok, str(v)[:600]); assert ok, (t.__name__, v)
@cocotb.test()
async def w2_wire(dut):
    run = await serve(dut, 1); v, ok = await run(X.spi_loop(1)); print("BENCH", v); assert ok, v
@cocotb.test()
async def w3_missing_wire_is_seen(dut):
    run = await serve(dut, 0); v, ok = await run(X.spi_loop(1)); assert not ok; note("w3", "fails without the wire, as it must")
