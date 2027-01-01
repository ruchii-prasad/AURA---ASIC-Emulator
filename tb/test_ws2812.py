"""WS2812 timing against data sheet limits, at the byte ends too. The limits meet both the older WS2812B sheet (0.4/0.8/0.85/0.45 us, each +-150 ns)
and the V5 sheet of 2019 (high 220-380 and 580-1000 ns, low 580-1000 ns), in ns."""
import cocotb
from test_core import new, clock, note, S
from sigrok import Record, po, decode
from aura_asm import *
LIMITS = {(0, 1): (250, 380), (1, 1): (650, 950), (0, 0): (700, 1000), (1, 0): (580, 600)}      # (bit, level) -> shortest, longest
DATA_ = [0x12, 0x34, 0x56, 0xFF, 0x00, 0x80, 0x01, 0xFE, 0xA5]                                   # bytes that end in 0 and in 1, next to 0x00 and 0xFF
async def send(dut, clk, thread=0, table=None):
    b = await new(dut, ws2812(S[thread], clk), table=table); r = Record(po(4 * thread)); await b.run(40); b.dev = [r]; b.tx[thread] = list(DATA_); await b.run(round(len(DATA_) * 8 * 1.5e-6 * clk + 60e-6 * clk)); return r
def pulses(d):
    e = [i for i in range(1, len(d)) if d[i] != d[i - 1]]; h = [b - a for a, b in zip(e[::2], e[1::2])]; l = [b - a for a, b in zip(e[1::2], e[2::2])]; return h, l, e
@cocotb.test()
async def w1_limits(dut):
    """Every high and low time of 72 bits, at the chip's 60 MHz and at the FPGA board's 27 MHz"""
    clock(dut); bits = [v >> k & 1 for v in DATA_ for k in range(7, -1, -1)]; R = {}
    for clk in (60e6, 27e6):
        h, l, _ = pulses((await send(dut, clk)).d); assert len(h) == len(bits); seen = {}
        for i, x in enumerate(bits):
            for v, q in ((1, h), (0, l)):
                if i < len(q): seen.setdefault((x, v), set()).add(round(q[i] / clk * 1e9))
        R[f"{clk / 1e6:g} MHz"] = {f"bit {k[0]} {'high' if k[1] else 'low'}": sorted(v) for k, v in seen.items()}
        bad = [(f"{clk / 1e6:g} MHz", k, x) for k, v in seen.items() for x in v if not LIMITS[k][0] <= x <= LIMITS[k][1]]; note("ws2812_ns", R); assert not bad, bad
@cocotb.test()
async def w2_sigrok(dut):
    clock(dut)
    for clk in (60e6, 27e6):
        o = [x.split(": ", 1)[1] for x in decode(await send(dut, clk), f"ws2812_{clk / 1e6:g}", clk, "rgb_led_ws281x:din=0", "rgb_led_ws281x=rgb")]
        assert o == ["#341256", "#00ff80", "#fe01a5"], (clk, o)                                   # the decoder prints green, red, blue as red, green, blue
@cocotb.test()
async def w3_overlay(dut):
    """A delay on the DATA tag moves the falling edge of each 0 and nothing else"""
    clock(dut); a = pulses((await send(dut, 60e6)).d)[2]; b = pulses((await send(dut, 60e6, table={DATA: (5, 0)})).d)[2]; bits = [v >> k & 1 for v in DATA_ for k in range(7, -1, -1)]
    assert len(a) == len(b) == 2 * len(bits) and [y - x for x, y in zip(a, b)] == [q for x in bits for q in (0, 0 if x else 5)]
