"""What the analyser must show, from the simulated chip's pads."""
import cocotb
from test_chip import start
from test_core import note
from sigrok import Record, decode
import analyser as A
@cocotb.test()
async def v1_signals(dut):
    c = start(dut); await c.boot(); c.pads = {}
    async def run(g):
        try: f = next(g)
        except StopIteration as e: return e.value
        while True:
            r = await c.xfer(f)
            try: f = g.send(bytes(r))
            except StopIteration as e: return e.value
    await run(A.spi_setup()); await c.step(300); r = Record(*[lambda c, i=i: c.uo >> i & 1 for i in (1, 2, 3)]); c.dev = [r]; assert len(await run(A.spi_once())) == 4; await c.step(300); c.dev = []
    o = [x.split(": ")[1] for x in decode(r, "ana_spi", 3.375e6, "spi:clk=0:mosi=1:cs=2", "spi=mosi-data")]; assert o == ["A5", "3C", "0F", "81"], o
    e = [i for i in range(1, len(r.d)) if (r.d[i] ^ r.d[i - 1]) & 1]; assert min(y - x for x, y in zip(e, e[1:])) == 1 and len(e) == 64
    await run(A.delay_setup()); await c.step(300); R = {}
    for d in (0, 24):
        r = Record(lambda c: c.uo >> 4 & 1, lambda c: c.uo >> 5 & 1); c.dev = [r]; await run(A.delay_once(d)); await c.step(300); c.dev = []
        up = lambda b: next(i for i in range(1, len(r.d)) if r.d[i] >> b & 1 and not r.d[i - 1] >> b & 1); R[d] = up(1) - up(0)
    assert R == {0: 4, 24: 28}, R; note("v1_clocks_between_edges", R)
