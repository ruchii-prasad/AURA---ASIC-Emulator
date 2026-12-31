"""Second set of protocols. Every one gets the same four checks:
  1 decode   sigrok's decoder reads the pins and finds exactly the data that was sent. The decoder was not written by this project.
  2 timing   every edge sits on its exact clock.
  3 overlay  delaying the tagged edges moves them, and only them, by exactly the chosen number of clocks (one test for each way of making edges).
  4 broken   a deliberately wrong version must fail check 1, so the check is known to work.
Simulation at the core's pins. Says nothing about a real device or board."""
import cocotb, random
from test_core import new, clock, note, setpin
from aura_asm import *
from protocols import *
from run_program import ps2_echo, codes
from sigrok import *
def words(l, *keys): return [x.split(": ", 1)[1] for x in l if any(k in x for k in keys)]
def edges(d, bit): return [i for i in range(1, len(d)) if (d[i] ^ d[i - 1]) >> bit & 1]
# ---------------------------------------------------------------- PS/2
@cocotb.test()
async def ps2(dut):
    clock(dut); CLK = 27e6; Q = round(CLK / 12500 / 4); text = "aura"
    async def go(wrong=0):
        b = await new(dut, ps2_echo(0, Q)); r = Record(po(0), po(1)); b.dev = [r]; b.tx[0] = [x ^ (wrong and i % 2) for i, x in enumerate(x for c in text for x in codes("ps2", c))]
        await b.run(4 * Q * len(text) * 13); return r
    r = await go(); f = [i for i in edges(r.d, 0) if not r.d[i] & 1]; assert len(f) == 11 * len(text)
    assert all(f[i + 1] - f[i] in (4 * Q, 4 * Q + 12) for i in range(len(f) - 1) if i % 11 != 10)       # +12 once per key: the second PULL
    def keys(r):                                       # sigrok 0.7.2 uses 12 clock edges per key, so give it one key at a time plus one extra edge
        o = []
        for k in range(len(text)):
            a = f[11 * k] - Q; z = f[11 * k + 10] + 2 * Q; q = Record(); q.d = r.d[a:z] + b"\3" * Q + b"\2" * Q; o.append(words(decode(q, "ps2", CLK, "ps2:clk=0:data=1"), "Data:", "Parity"))
        return o
    want = [[f"Data: {codes('ps2', c)[0]:02x}", "Parity OK"] for c in text]
    assert keys(r) == want; assert all("Parity error" in k for k in keys(await go(1))); note("ps2_keys", len(text))
# ---------------------------------------------------------------- CAN 2.0A
@cocotb.test()
async def can(dut):
    clock(dut); CLK = 27e6; B = fit4(CLK, 250e3); ident, data = 0x123, [0xDE, 0xAD, 0xBE, 0xEF]; f = can_frame(ident, data); at = len(f) - 12
    async def go(bits, table=None):
        d = pack(bits); b = await new(dut, stream(0, B), table=table); s = {"t": None, "v": 1}
        def bus(b):                                    # a second node pulls the bus low in the acknowledge slot
            v = b.po & 1
            if s["t"] is None and not v: s["t"] = b.n
            k = (b.n - s["t"]) / B if s["t"] is not None else -1; s["v"] = 0 if at <= k < at + 1 else v; setpin(b, 1, s["v"])
        r = Record(po(0), lambda b: s["v"]); b.dev = [bus, r]; b.tx[0] = list(d); await b.run(B * len(d) * 8 + 600); return r, d, b.rx[0]
    dec = lambda r: words(decode(r, "can", CLK, "can:can_rx=1:nominal_bitrate=250000"), "Identifier: ", "Data byte", "ACK slot", "CRC-15", "rror", "End of")
    r, d, back = await go(f); out = dec(r); e = edges(r.d, 0)
    assert out[0] == f"Identifier: {ident} (0x{ident:x})" and [x for x in out if "Data" in x] == [f"Data byte {i}: 0x{x:02x}" for i, x in enumerate(data)] and "ACK slot: ACK" in out and "End of frame" in out, out
    assert {(x - e[0]) % B for x in e} == {0}          # no drift, also across the 11 bytes
    diff = [i for i in range(8 * len(d)) if (back[i // 8] ^ d[i // 8]) >> (7 - i % 8) & 1]; assert diff == [at]       # AURA itself saw the acknowledge bit
    r6, _, _ = await go(f, {DATA: (6, 0)}); assert [a - b for a, b in zip(edges(r6.d, 0), e)] == [6] * len(e)
    g = list(f); k = next(i for i in range(5, len(f) - 12) if len(set(g[i - 5:i])) == 1); assert dec((await go(g[:k] + g[k + 1:] + [1]))[0]) != out      # one stuff bit left out
    note("can", {"bit_clocks": B, "edges": len(e), "ack_bit_index": at})
# ---------------------------------------------------------------- infrared, NEC
@cocotb.test()
async def infrared_nec(dut):
    clock(dut); CLK = 3.375e6; U = 4 * round(CLK * 562.5e-6 / 4)
    async def go(u):
        b = await new(dut, ir_unit(0, CLK)); r = Record(po(0)); b.dev = [lambda b: setpin(b, 1, b.po >> 1 & 1), r]; b.tx[0] = list(u); await b.run(U * (len(u) + 1) + 100); return r
    def receiver(d):                                   # like a TSOP part: low while the carrier is there, high again 4 periods after it stops
        out = bytearray(b"\1" * 3000); q = 9999; last = 0
        for v in d: q = 0 if v and not last else q + 1; last = v; out.append(int(q >= 350))
        r = Record(); r.d = out; return r
    dec = lambda r: words(decode(receiver(r.d), "nec", CLK, "ir_nec:ir=0"), "Leader", "Address", "Command", "rror")
    u = nec_units(0x04, 0x08); r = await go(u); want = ["Leader code", "Address: 0x04", "Address#: 0xFB", "Command: 0x08", "Command#: 0xF7"]; assert dec(r) == want, dec(r)
    up = [i for i in edges(r.d, 0) if r.d[i]]; per = {b - a for a, b in zip(up, up[1:]) if b - a < 100}; start = [up[0]] + [b for a, b in zip(up, up[1:]) if b - a > 100]
    assert per <= {84, 88} and {(x - start[0]) % U for x in start} == {0}, (per, {(x - start[0]) % U for x in start})
    v = list(u); v[27] ^= 255; assert dec(await go(v)) != want; note("nec", {"unit_clocks": U, "carrier_period_clocks": sorted(per)})
# ================================================================ protocols 4 to 10
def grid(e, step): return {(x - e[0]) % step for x in e}
def moved(a, b): return {y - x for x, y in zip(a, b)} if len(a) == len(b) else None
def low(b, i): return (b.oe & ~b.po) >> i & 1
# ---------------------------------------------------------------- JTAG
class Tap:
    """Test access port of a chip, written from the state table of IEEE 1149.1. Shifts on rising TCK, changes TDO on falling TCK."""
    N = dict(reset=("idle", "reset"), idle=("idle", "seldr"), seldr=("capdr", "selir"), capdr=("shdr", "ex1dr"), shdr=("shdr", "ex1dr"), ex1dr=("padr", "updr"), padr=("padr", "ex2dr"), ex2dr=("shdr", "updr"),
             updr=("idle", "seldr"), selir=("capir", "reset"), capir=("shir", "ex1ir"), shir=("shir", "ex1ir"), ex1ir=("pair", "upir"), pair=("pair", "ex2ir"), ex2ir=("shir", "upir"), upir=("idle", "seldr"))
    def __init__(s, ident): s.id = ident; s.st = "padr"; s.sh = 0; s.c = 0; s.o = 1; s.path = []
    def __call__(s, b):
        c, tms, tdi = b.po & 1, b.po >> 1 & 1, b.po >> 2 & 1
        if c and not s.c:
            if s.st == "capdr": s.sh = s.id
            if s.st == "shdr": s.sh = s.sh >> 1 | tdi << 31
            s.st = s.N[s.st][tms]; s.path.append(s.st)
        if s.c and not c: s.o = s.sh & 1 if s.st == "shdr" else 1
        s.c = c; setpin(b, 3, s.o)
@cocotb.test()
async def jtag(dut):
    clock(dut); CLK = 27e6; H = 14; ident = 0x4BA00477
    async def go(cmd=JTAG_TO_ID, table=None):
        b = await new(dut, jtag_id(0, H), table=table); t = Tap(ident); r = Record(po(2), lambda b: b.pin >> 3 & 1, po(0), po(1)); b.dev = [t, r]; b.tx[0] = list(cmd); await b.run(50 * 2 * (H + 12) + 400); return r, t, b.rx[0]
    dec = lambda r: words(decode(r, "jtag", CLK, "jtag:tdi=0:tdo=1:tck=2:tms=3"), "DR TDO"); r, t, back = await go()
    want = [f"DR TDO: {ident:032b} (0x{ident:x}), 32 bits"]; assert dec(r) == want, dec(r); assert int.from_bytes(bytes(back), "little") == ident and t.st == "idle", (back, t.st)
    c, d = edges(r.d, 2), edges(r.d, 3); r5, _, b5 = await go(table={DATA: (5, 0)}); assert moved(c, edges(r5.d, 2)) == {0} and moved(d, edges(r5.d, 3)) <= {0, 5} and 5 in moved(d, edges(r5.d, 3)) and b5 == back
    assert dec((await go([0xFF, 0x4F]))[0]) != want; note("jtag", hex(ident))
# ---------------------------------------------------------------- MDIO
class Phy:
    """Ethernet PHY, clause 22. Samples on rising MDC, changes its answer 10 clocks after rising MDC."""
    def __init__(s, addr, regs): s.a = addr; s.r = regs; s.c = 0; s.ones = 0; s.n = None; s.v = 0; s.drv = None; s.q = []; s.writes = []; s.bus = 1
    def __call__(s, b):
        c = b.po & 1; m = b.oe >> 1 & 1; s.fight = getattr(s, "fight", 0) + int(bool(m and s.drv is not None)); s.bus = b.po >> 1 & 1 if m else 1 if s.drv is None else s.drv
        if c and not s.c:
            if s.n is None:
                if s.bus: s.ones += 1
                else: s.n = 1 if s.ones >= 32 else None; s.v = 0; s.ones = 0
            else:
                s.v = s.v << 1 | s.bus; s.n += 1
                if s.n == 14: s.rd = s.v >> 10 & 3 == 2; s.me = s.v >> 5 & 31 == s.a; s.reg = s.v & 31; s.w = s.r.get(s.reg, 0xffff)
                if s.rd and s.n >= 15 and s.me: s.q.append((b.n + 10, 0 if s.n == 15 else s.w >> (31 - s.n) & 1 if s.n < 32 else None))
                if s.n == 32:
                    if not s.rd and s.me: s.writes.append((s.reg, s.v & 0xffff))
                    s.n = None; s.ones = 0
            if s.n is None: s.rd = 0
        if s.q and b.n >= s.q[0][0]: s.drv = s.q.pop(0)[1]
        s.c = c; setpin(b, 1, s.bus)
@cocotb.test()
async def mdio_port(dut):
    clock(dut); CLK = 27e6; H = 16; val = 0x0141
    async def go(p, tx, table=None):
        b = await new(dut, p, table=table); y = Phy(1, {2: val}); r = Record(po(0), lambda b: y.bus); b.dev = [y, r]; b.tx[0] = list(tx); await b.run(70 * 2 * (H + 12) + 400); return r, y, b.rx[0]
    dec = lambda r: words(decode(r, "mdio", CLK, "mdio:mdc=0:mdio=1"), "READ", "WRITE", "nvalid", "SHORT")
    R = lambda r: [x.split("mdio-1: ")[1] for x in decode(r, "mdio", CLK, "mdio:mdc=0:mdio=1") if "PHYAD" in x and "REGAD" in x or "nvalid" in x]
    r, y, back = await go(mdio(0, H), mdio_head(1, 2)); assert R(r) == [f"READ:  {val:04X} PHYAD: 01 REGAD: 02"], R(r); assert back == [val >> 8, val & 255] and y.fight == 0
    w, y, _ = await go(mdio(0, H, 0), mdio_head(1, 0, 0) + [0x91, 0x40]); assert R(w) == ["WRITE: 9140 PHYAD: 01 REGAD: 00"] and y.writes == [(0, 0x9140)], (R(w), y.writes)
    w5, _, _ = await go(mdio(0, H, 0), mdio_head(1, 0, 0) + [0x91, 0x40], {DATA: (5, 0)}); assert moved(edges(w.d, 0), edges(w5.d, 0)) == {0} and moved(edges(w.d, 1), edges(w5.d, 1)) <= {0, 5} and 5 in moved(edges(w.d, 1), edges(w5.d, 1))
    assert R((await go(mdio(0, H), mdio_head(1, 3)))[0]) != R(r); note("mdio", {"clock_MHz_at_60": round(60 / (len(r.d) and (edges(r.d, 0)[4] - edges(r.d, 0)[2])), 2)})
# ---------------------------------------------------------------- DHT22
@cocotb.test()
async def dht22_sensor(dut):
    clock(dut); CLK = 3.375e6; us = CLK / 1e6; hum, temp = 652, 351; d = [hum >> 8, hum & 255, temp >> 8, temp & 255]; d.append(sum(d) & 255)
    async def go(d, late=0, one=70):                   # sensor: 30 us after release: 80 low, 80 high, then per bit 50 low and 26 or 70 high
        b = await new(dut, dht22(0, CLK)); s = {"low": 0, "t": None, "bus": 1}; tl = []; t = 30 + late
        for v, w in [(0, 80), (1, 80)] + [q for x in d for i in range(7, -1, -1) for q in ((0, 50), (1, one if x >> i & 1 else 26))] + [(0, 50)]: tl.append((round(t * us), v)); t += w
        tl.append((round(t * us), 1))
        def sensor(b):
            m = low(b, 0)
            if m: s["low"] += 1
            elif s["low"] and s["t"] is None: s["t"] = b.n; s["host"] = s["low"]
            v = 1
            if s["t"] is not None:
                for a, l in tl:
                    if b.n - s["t"] >= a: v = l
                    else: break
            s["bus"] = 0 if m else v; setpin(b, 0, s["bus"])
        r = Record(lambda b: s["bus"]); b.dev = [sensor, r]; b.tx[0] = [1]; await b.run(round(6600 * us)); return r, b.rx[0], s
    dec = lambda r: words(decode(r, "dht22", CLK, "am230x:sda=0"), "Humidity", "Temperature", "Checksum"); want = ["Humidity: 65.2 %", "Temperature: 35.1 °C", "Checksum: OK"]
    r, back, s = await go(d); assert dec(r) == want, dec(r); assert back == d and dht22_value(back) == (65.2, 35.1, True); assert s["host"] / us >= 1000 and round(s["host"] / us) == 1100, s["host"] / us
    r, back, _ = await go(d[:4] + [d[4] ^ 1]); assert dec(r)[2] == "Checksum: not OK" and not dht22_value(back)[2]
    for one, late in ((66, 0), (75, 10)): assert (await go(d, late, one))[1] == d
    neg = [2, 0x8C, 0x80, 101]; neg.append(sum(neg) & 255); r, back, _ = await go(neg); assert dht22_value(back) == (65.2, -10.1, True) and dec(r)[1] == "Temperature: -10.1 °C"; note("dht22", want)
# ---------------------------------------------------------------- DMX512 and LIN
def marker(b): setpin(b, 1, b.po >> 1 & 1)
@cocotb.test()
async def dmx(dut):
    clock(dut); CLK = 10e6; B = 40
    async def go(ch, tx=None, table=None):
        b = await new(dut, dmx512(0, CLK), table=table); r = Record(po(0)); b.dev = [marker, r]; b.tx[0] = list(tx or dmx_frame(ch)); await b.run((len(ch) + 1) * (11 * B + 40) + 2500); r.d = r.d[8:]; return r
    def dec(r): return [int(x.split("/")[0].split(":")[1]) for x in decode(r, "dmx", CLK, "dmx512:dmx=0") if " / 0x" in x], [x for x in decode(r, "dmx", CLK, "dmx512:dmx=0") if "nvalid" in x]
    ch = [random.randrange(256) for _ in range(512)]; r = await go(ch); v, bad = dec(r); assert v == [0] + ch and not bad, (len(v), bad[:3])
    e = edges(r.d, 0); assert e[1] - e[0] == 1000 and e[2] - e[1] >= 120, e[:4]             # break 100 us, then at least 12 us high
    few = ch[:6]; r = await go(few); r5 = await go(few, table={DATA: (5, 0)}); assert dec(r5)[0] == [0] + few and moved(edges(r.d, 0), edges(r5.d, 0)) <= {0, 5} and 5 in moved(edges(r.d, 0), edges(r5.d, 0))
    i = edges(r.d, 0)[2]; s = [x - i for x in edges(r.d, 0)[2:]]; k = 0
    for x in s:                                        # inside a slot every edge is a whole number of bits after its start edge
        if x - k > 10 * B: k = x
        assert (x - k) % B == 0, (x, k)
    assert dec(await go(few, dmx_frame(few)[1:]))[0] != [0] + few; note("dmx_channels", len(ch))
@cocotb.test()
async def lin_bus(dut):
    clock(dut); CLK = 2e6; B = round(CLK / 19200); data = [0x12, 0x34, 0xAB]
    async def go(tx, answer=None):                     # thread 0 sends, thread 1 listens on the same bus, a second node may answer
        b = await new(dut, {**lin(0, CLK), **uart_rx_checked(128, B)}); s = {"bus": 1, "t": None}; n = [0]
        bits = [x for d in answer or () for x in [0] + [d >> i & 1 for i in range(8)] + [1, 1]]
        def bus(b):
            if not b.tx[0] and s["t"] is None: s["t"] = b.n + 14 * B
            k = (b.n - s["t"]) // B if s["t"] else -1; v = bits[k] if 0 <= k < len(bits) else 1; s["bus"] = v & b.po & 1; marker(b); setpin(b, 4, s["bus"])
        r = Record(lambda b: s["bus"]); b.dev = [bus, r]; b.tx[0] = list(tx); await b.run(B * 130); return r, b.rx[1]
    dec = lambda r: words(decode(r, "lin", CLK, "uart:rx=0:baudrate=19200,lin", "lin"), "ID", "Data", "Checksum", "rror", "0x55", "P !=")
    want = ["ID: 10 Parity: 1 (ok)"] + [f"Data: 0x{x:02X}" for x in data] + [f"Checksum: 0x{lin_sum(0x10, data):02X}"]
    tail = lambda r: r.d.extend(b"\1" * (40 * B)); r, heard = await go(lin_frame(0x10, data)); tail(r); assert dec(r) == want, dec(r); assert heard == [0x55, lin_id(0x10)] + data + [lin_sum(0x10, data)], heard
    r, heard = await go(lin_frame(0x10), data + [lin_sum(0x10, data)]); tail(r); assert dec(r) == want, dec(r); assert heard[2:] == data + [lin_sum(0x10, data)]       # header from AURA, answer from the other node
    bad = lin_frame(0x10, data); bad[-1] ^= 1; r, _ = await go(bad); tail(r); assert dec(r) != want; note("lin", want)
# ---------------------------------------------------------------- DALI
@cocotb.test()
async def dali_forward(dut):
    clock(dut); CLK = 1.2e6; T = 500
    async def go(p, tx, table=None):
        b = await new(dut, p, table=table); r = Record(po(0)); b.dev = [marker, r]; b.tx[0] = list(tx); await b.run(T * 2 * 22 * (len(tx) // 2) + 200); return r
    dec = lambda r: words(decode(r, "dali", CLK, "dali:dali=0:polarity=active-low"), "Raw data"); p = dali(0, CLK)
    for tx in ((0x05, 0xA0), (0xFE, 0x01), (0x55, 0xFF), (0x00, 0x00)):
        r = await go(p, tx); assert dec(r) == [f"Raw data: {x:02X}" for x in tx], (tx, dec(r)); e = edges(r.d, 0); assert grid(e, T) == {0}, (tx, grid(e, T))
    r = await go(p, (0x05, 0xA0)); r7 = await go(p, (0x05, 0xA0), {DATA: (7, 0)}); m = [y - x for x, y in zip(edges(r.d, 0), edges(r7.d, 0))]; assert set(m[:-1]) == {7} and m[-1] == 0, m          # the stop edge carries no tag, so it must stay
    q = {a: (w ^ 1 if w >> 12 == 0 and w >> 9 == DATA else w) for a, w in p.items()}; assert dec(await go(q, (0x05, 0xA0))) != ["Raw data: 05", "Raw data: A0"]          # every edge turned round
    note("dali", {"half_bit_clocks": T, "words_at_60MHz": len(dali(0, 60e6))})
# ---------------------------------------------------------------- I2S
@cocotb.test()
async def i2s_audio(dut):
    clock(dut); CLK = 60e6
    async def go(B, s, table=None):
        b = await new(dut, i2s(0, B), table=table); r = Record(po(0), po(1), po(2)); b.dev = [r]; b.tx[0] = [x for v in s for x in (v >> 8, v & 255)]; await b.run(B * 16 * len(s) + 3 * B); return r
    def dec(r): l = decode(r, "i2s", CLK, "i2s:sck=0:ws=1:sd=2"); return [(x.split(": ")[1][0], int(x.split(": ")[2], 16)) for x in l if "channel" in x], [x for x in l if "expected" in x]
    s = [random.randrange(65536) for _ in range(12)]; want = [("LR"[i % 2], v) for i, v in enumerate(s)][:-1]         # the decoder reports a word when the next one starts
    for B in (40, 48, 80):
        r = await go(B, s); v, bad = dec(r); assert v == want and not bad, (B, v, want, bad); up = [i for i in edges(r.d, 0) if r.d[i] & 1]; assert {y - x for x, y in zip(up[1:], up[2:])} == {B}, {y - x for x, y in zip(up, up[1:])}
    r6 = await go(80, s, {DATA: (6, 0)}); assert dec(r6)[0] == want and moved(edges(r.d, 0), edges(r6.d, 0)) == {0} and moved(edges(r.d, 2), edges(r6.d, 2)) <= {0, 6} and 6 in moved(edges(r.d, 2), edges(r6.d, 2))
    assert dec(await go(80, [s[0] ^ 1] + s[1:]))[0] != want; note("i2s_max_kHz_at_60MHz", round(60e3 / 40 / 32, 1))
