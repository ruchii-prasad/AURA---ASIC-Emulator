"""V2 shift engine on the whole chip, through its Tiny Tapeout pins only. Programs, pin map and data arrive over the host SPI port, which limits how long a fast signal can last.
Zero-delay RTL simulation. Device delays are added in whole clocks."""
import cocotb, zlib
from test_chip import start, F
from test_core import note, rnd
from test_xfer import Record, decode, text, edges, manchester, pack
from protocols3 import *
import random
po = lambda i: lambda c: c.po >> i & 1
async def setup(c, prog, pads, drive=()):
    c.dev = []; await c.xfer(bytes([0x30, 0]) + bytes(20)); c.pads = {}; c.pin = 0xFFFF; await c.load(prog, pads, drive=drive, run=0)
async def stream(c, thread, data, period, pin=None, prefill=4, hold=None):
    """One long SPI frame that delivers a byte every `period` clocks. After `prefill` bytes the host lifts the gate pin."""
    h = c.half; c.ui = 0; await c.step(h); t0 = None
    for n, v in enumerate([0x40 | thread] + list(data)):
        if hold and n >= 6: await c.step(max(0, t0 + hold(n - 6) - c.n))      # not before the queue has room again
        for i in range(7, -1, -1): c.ui = (v >> i & 1) << 6; await c.step(h); c.ui |= 0x20; await c.step(h)
        c.ui &= 0x40
        if n == 1: t0 = c.n                                                    # the program starts with the first byte
        if n == min(prefill, len(data)) and pin is not None: c.pin |= 1 << pin
        if period > 16 * h and (n >= prefill): await c.step(period - 16 * h)
    await c.step(h); c.ui = 0x10; await c.step(h)
class Echo:
    """SPI device, mode 0: its answer reaches the pad `lag` clocks after the clock cycle in which SCK fell there"""
    def __init__(s, k, ans, lag): s.k = 4 * k; s.bits = [x >> i & 1 for x in ans for i in range(7, -1, -1)] + [1]; s.c = 0; s.cs = 1; s.i = 0; s.q = [s.bits[0]] * lag; s.got = []
    def __call__(s, c):
        p = c.po >> s.k; k, cs = p & 1, p >> 3 & 1
        if s.cs and not cs: s.i = 0
        if not cs and k and not s.c: s.got.append(p >> 1 & 1)
        if not cs and s.c and not k: s.i = min(s.i + 1, len(s.bits) - 1)
        s.q.append(s.bits[s.i]); v = s.q.pop(0); c.pin = c.pin & ~(4 << s.k) | v << s.k + 2; s.c, s.cs = k, cs
SPI4 = lambda k: {(k, 0): f"uio{k}", (k, 1): f"uo{k}", (k, 3): f"uio{4 + k}", (k, 2): f"ui{k}"}
@cocotb.test()
async def y1_four_spi_at_once(dut):
    """Four SPI controllers, each with its own clock, all at full speed in both directions in the same microsecond."""
    c = start(dut); await c.boot(); tot = 0
    for h in (1, 2, 3):
        p = {}; pads = {}
        for k in range(4): p.update(spi_fast(128 * k, h, 4)); pads.update(SPI4(k))
        await setup(c, p, pads, [f"uio{i}" for i in range(8)]); tx = [rnd(4) for _ in range(4)]; ans = [rnd(4) for _ in range(4)]; d = [Echo(k, ans[k], 0) for k in range(4)]; r = [Record(po(4 * k)) for k in range(4)]
        for k in range(4): await c.xfer(F.send(k, tx[k]))
        await c.xfer(F.control(1)); c.dev = d + r; c.run = 1; await c.step(40 + 80 * h + 120); c.dev = []
        for k in range(4):
            assert pack(d[k].got) == tx[k], (h, k); got = await c.recv(k, 4, 50); assert got == ans[k], (h, k, got, ans[k]); tot += 4
            e = edges(r[k].d, 0)[-64:]; assert min(y - x for x, y in zip(e, e[1:])) == h
        st = await c.st(); assert not st["tx_dropped"] and not st["clash"]
    note("y1_bytes_each_way", tot)
@cocotb.test()
async def y2_round_trip_margin(dut):
    """How late may the device's answer be? Whole clocks between the falling clock edge at the pad and the new level at the pad."""
    c = start(dut); await c.boot(); R = {}
    for h in (1, 2, 3, 4):
        ok = -1
        for lag in range(0, 10):
            await setup(c, spi_fast(0, h, 4), SPI4(0), ["uio0", "uio4"]); tx, ans = rnd(4), [0x35, 0xCA, 0x5A, 0xA6]; d = Echo(0, ans, lag); await c.xfer(F.send(0, tx)); c.dev = [d]; await c.xfer(F.control(1)); await c.step(600); c.dev = []
            if await c.recv(0, 4, 20) != ans: break
            ok = lag
        R[h] = ok
    note("y2_answer_delay_allowed", R); assert R[1] >= 1 and all(R[h] == 2 * h - 1 for h in R), R
@cocotb.test()
async def y3_ethernet(dut):
    """A complete 10BASE-T frame through the pads, with a 64-byte frame body of which the host supplies `n` bytes while it runs."""
    c = start(dut, 4); await c.boot(); best = 0
    for n in (14, 16, 18, 20, 22, 24, 28):
        live = list(range(60 - n + 4, 60)) + [60, 61, 62, 63]; f = ethernet(bytes(rnd(46))); await setup(c, tenbase_t(f, live), {(0, 1): "uo0", (0, 0): "uo1"}); await c.xfer(F.control(1)); await c.step(40)
        r = Record(po(1), po(0)); c.dev = [r]; await stream(c, 0, [0] + [f[i] for i in live], 64, prefill=99, hold=lambda k: 48 * (8 + live[k]) - 96 - 40); await c.step(800); c.dev = []
        try: g = manchester(bytes(r.d), 3)[0]
        except AssertionError: g = b""
        ok = g == f and zlib.crc32(g[:-4]) == int.from_bytes(g[-4:], "little"); best = n if ok else best; cocotb.log.info(f"live bytes {n}: {'good frame' if ok else 'gap in the frame'}")
        if n == 14: assert ok
    note("y3_host_bytes_per_frame", best)
@cocotb.test()
async def y4_longest_burst(dut):
    """The host port carries one byte per 64 clocks. How many bytes can a faster signal last before the 4-byte queue runs dry?"""
    c = start(dut, 4); await c.boot(); R = {}
    for clk in (2, 3, 5, 6, 7, 8):
        good = 0
        for n in range(4, 41):
            await setup(c, symbols(0, clk, gate=1), {(0, 1): "uo0", (0, 3): "ui3"}); c.pin &= ~8; await c.xfer(F.control(1)); await c.step(30); r = Record(po(1)); c.dev = [r]; await stream(c, 0, [0x55] * n, 64, pin=3); await c.step(64 * clk + 100); c.dev = []
            e = edges(r.d, 0); g = {y - x for x, y in zip(e, e[1:])}
            if g != {clk} or len(e) != 8 * n: break
            good = n
        R[clk] = good
    note("y4_gap_free_bytes", R); assert R[8] == 40 and R[5] >= 5, R
@cocotb.test()
async def y5_usb_and_spdif(dut):
    c = start(dut, 4); await c.boot()
    L = usb_fs_lines(usb_token(0x9, 5, 1)); n, t = divmod(len(L), 8); await setup(c, usb_fs(0, n, t, gate=1), {(0, 1): "uio0", (0, 0): "uio1", (0, 3): "ui3"}, ["uio0", "uio1"]); c.pin &= ~8; await c.xfer(F.control(1)); await c.step(40)
    r = Record(po(1), po(0)); c.dev = [r]; await stream(c, 0, pack(L), 64, pin=3); await c.step(300); c.dev = []
    o = text(decode(r, "chip_usb", 60e6, "usb_signalling:dp=0:dm=1:signalling=full-speed,usb_packet:signalling=full-speed", "usb_packet")); assert any("IN ADDR 5 EP 1" in x for x in o) and not any("rror" in x or "nvalid" in x for x in o), o
    w = [(0x100000 * i + 0x123, 0xABCDE - i) for i in range(1, 9)]; s = spdif(w); await setup(c, symbols(0, 10, 0, gate=1), {(0, 1): "uo0", (0, 3): "ui3"}); c.pin &= ~8; await c.xfer(F.control(1)); await c.step(40)
    r = Record(po(1)); c.dev = [r]; await stream(c, 0, pack(s, 0), 80, pin=3); await c.step(800); c.dev = []; e = edges(r.d, 0); assert {y - x for x, y in zip(e, e[1:])} == {10, 20, 30}; assert e[-1] - e[0] > 10 * (len(s) - 4)
    r.d = bytearray([r.d[0]]) * 10 + r.d[e[0]:]; o = text(decode(r, "chip_spdif", 61.44e6, "spdif:data=0")); got = [int(x.split()[1], 16) for x in o if x.startswith("Audio 0x")]; want = [v for q in w for v in q][1:]; assert got == want[:len(got)]; note("y5_spdif_subframes", len(got)); assert len(got) >= 12
