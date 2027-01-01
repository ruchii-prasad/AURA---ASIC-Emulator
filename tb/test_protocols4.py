"""Fourth set of protocols. Decode, timing, and a broken version that must fail, as in test_protocols.py. DShot has no sigrok decoder: its receiver is this project's own.
The EEPROM and the Modbus device are this project's models. Simulation at the core's pins."""
import cocotb
from test_core import new, clock, note, setpin
from aura_asm import uart_rx_checked
from protocols4 import *
from sigrok import *
edges = lambda d, bit: [i for i in range(1, len(d)) if (d[i] ^ d[i - 1]) >> bit & 1]
text = lambda l: [x.split(": ", 1)[1] for x in l]
def demodulate(d, hold):
    """like an infrared receiver part: low while the carrier is there, high again 3 carrier periods after it stops"""
    r = Record(); r.d = bytearray(b"\1" * 3000); q = 9999; last = 0
    for v in d: q = 0 if v and not last else q + 1; last = v; r.d.append(int(q >= hold))
    return r
async def infrared(dut, unit, tx, name, dec):
    CLK = 2e6; U = 4 * round(CLK * unit * 1e-6 / 4); b = await new(dut, ir_units(0, CLK, unit)); r = Record(po(0)); await b.run(40); b.dev = [lambda b: setpin(b, 1, b.po >> 1 & 1), r]; b.tx[0] = list(tx); await b.run(U * (len(tx) + 1))
    up = [i for i in edges(r.d, 0) if r.d[i]]; s = [up[0]] + [y for x, y in zip(up, up[1:]) if y - x > 100]; assert {(x - s[0]) % U for x in s} == {0}
    return text(decode(demodulate(r.d, 168), name, CLK, dec))
@cocotb.test()
async def rc5_remote(dut):
    clock(dut); go = lambda t: infrared(dut, 889, t, "rc5", "ir_rc5:ir=0"); o = await go(rc5(5, 35, 1)); print("RC5", o)
    assert any(x.startswith("Address: 5 ") for x in o) and any(x.startswith("Command: 35 ") for x in o) and "Togglebit: 1" in o; t = rc5(5, 35, 1); t[20], t[21] = t[21], t[20]; assert await go(t) != o; note("rc5", o[-2:])
@cocotb.test()
async def rc6_remote(dut):
    clock(dut); go = lambda t: infrared(dut, 444.4, t, "rc6", "ir_rc6:ir=0:polarity=active-low"); o = await go(rc6(0x27, 0x5C)); print("RC6", o)
    assert "Address: 27" in o and "Data: 5C" in o and "Field: 0" in o; t = rc6(0x27, 0x5C); t[32], t[33] = t[33], t[32]; assert await go(t) != o; note("rc6", o[-2:])
class Eeprom93:
    """93C46, 64 words of 16 bits. Takes DI on rising SK, changes DO after rising SK. A 0 comes before the data."""
    def __init__(s, mem): s.m = mem; s.c = s.cs = 0; s.i = []; s.o = []
    def __call__(s, b):
        c, d, cs = b.po & 1, b.po >> 1 & 1, b.po >> 3 & 1
        if cs and not s.cs: s.i = []; s.o = []
        if cs and c and not s.c:
            if s.o: setpin(b, 2, s.o.pop(0))
            elif s.i or d:
                s.i.append(d)
                if len(s.i) == 9 and s.i[1:3] == [1, 0]: w = s.m[int("".join(map(str, s.i[3:])), 2)]; s.o = [w >> k & 1 for k in range(15, -1, -1)]; setpin(b, 2, 0)
        s.c, s.cs = c, cs
@cocotb.test()
async def microwire_eeprom(dut):
    clock(dut); mem = [(i * 0x1357 + 0xBEE5) & 0xFFFF for i in range(64)]; H = 30
    async def go(tx):
        b = await new(dut, microwire_read(0, H)); r = Record(po(3), po(0), po(1), lambda b: b.pin >> 2 & 1); await b.run(30); b.dev = [Eeprom93(mem), r]; b.tx[0] = list(tx); await b.run(3200)
        return text(decode(r, "mw", 60e6, "microwire:cs=0:sk=1:si=2:so=3,eeprom93xx:addresssize=6:wordsize=16", "eeprom93xx")), b.rx[0]
    for a in (0, 1, 0x2A, 63):
        o, back = await go(mw_address(a)); assert "Read word" in o and f"Address: 0x{a:04x}" in o and f"Data: 0x{mem[a]:04x}" in o and back == [mem[a] >> 8, mem[a] & 255], (a, o, back)
    t = mw_address(63); t[0] ^= 1; assert (await go(t))[0] != o; note("microwire", o)
@cocotb.test()
async def modbus_rs485(dut):
    """Request from thread 0, answer received by thread 1. The device answers only after the driver is off; both on at once would be a clash."""
    clock(dut); CLK = 5e6; B = round(CLK / 115200); q = modbus([0x11, 3, 0, 0x6B, 0, 2]); a = modbus([0x11, 3, 4, 0xAE, 0x41, 0x56, 0x52])
    async def go(q):
        b = await new(dut, {**rs485_send(0, B), **uart_rx_checked(128, B)}); s = {"off": None, "was": 0, "clash": 0}; bits = [x for v in a for x in [0] + lsb(v, 8) + [1]]
        def dev(b):
            de = b.po >> 1 & 1
            if s["was"] and not de: s["off"] = b.n
            s["was"] = de; k = (b.n - s["off"] - 40 * B) // B if s["off"] else -1; on = 0 <= k < len(bits); s["clash"] += on and de; setpin(b, 4, bits[k] if on else 1)
        r = Record(po(0), lambda b: b.pin >> 4 & 1, po(1)); await b.run(40); b.dev = [dev, r]; b.tx[0] = list(q); await b.run(B * (82 + 40 + 95 + 60)); return r, b.rx[1], s
    dec = lambda r: text(decode(r, "modbus", CLK, "uart:tx=0:rx=1:baudrate=115200,modbus", "modbus")); r, back, s = await go(q); o = dec(r); print("MODBUS", o); assert back == a and not s["clash"], (back, a, s)
    assert sum("CRC correct" in x for x in o) == 2 and not any("rror" in x or "ncorrect" in x for x in o), o
    f, z = [i for i in edges(r.d, 2)][:2]; e = edges(r.d, 0); assert f < e[0] - B // 2 and z > e[-1] + B and r.d[z - B // 4] & 1, (f, e[0], e[-1], z)
    bad = list(q); bad[6] ^= 1; assert dec((await go(bad))[0]) != o; note("modbus", back)
@cocotb.test()
async def maple_bus(dut):
    clock(dut); Q = 16; f = maple_frame(1, 0x20)
    async def go(f): b = await new(dut, maple_send(0, Q, len(f))); await b.run(40); r = Record(po(0), po(1)); b.dev = [r]; b.tx[0] = list(f); await b.run(len(f) * 16 * Q + 30 * Q + 400); return r
    dec = lambda r: text(decode(r, "maple", 60e6, "maple_bus:sdcka=0:sdckb=1")); r = await go(f); o = [x for x in dec(r) if not x.startswith("Bit")]; print("MAPLE", o)
    assert o == ["Start pattern", "Size: 00", "SrcAP: 00", "DstAP: 20", "Cmd: 01", "Cksum: 21", "End pattern"], o
    bad = list(f); bad[4] ^= 4; assert any("Cksum error" in x for x in dec(await go(bad))); note("maple", {"kbit_at_60MHz": round(60e3 * 2 / (4 * Q)), "fields": o})
@cocotb.test()
async def pt2262_remote(dut):
    clock(dut); CLK = 1e6; B = 348
    async def go(c): b = await new(dut, line(0, B)); await b.run(40); r = Record(po(0)); b.dev = [r]; b.tx[0] = pt2262(c); await b.run(B * 8 * 16 + 300); return [x for x in text(decode(r, "pt2262", CLK, "rc_encode:data=0")) if len(x) == 1]
    c = "0f1f0011ff01"; o = await go(c); assert "".join(o[:12]) == c, o; assert (await go("1" + c[1:]))[:12] != o[:12]; note("pt2262", c)
@cocotb.test()
async def dshot_motor(dut):
    clock(dut); CLK = 60e6; B = 100
    async def go(tx):
        b = await new(dut, dshot(0, CLK)); await b.run(40); r = Record(po(0)); b.dev = [r]; b.tx[0] = list(tx); await b.run(2 * 20 * B + 800); e = edges(r.d, 0); up, dn = e[::2], e[1::2]; v = []
        for k in range(0, len(up), 16):
            assert {y - x for x, y in zip(up[k:k + 16], up[k + 1:k + 16])} == {B}, up; w = [y - x for x, y in zip(up[k:k + 16], dn[k:k + 16])]; assert set(w) <= {38, 76}, w; v.append(int("".join(str(int(x > B // 2)) for x in w), 2))
        return v
    ok = lambda v: (v >> 4 ^ v >> 8 ^ v >> 12) & 15 == v & 15
    v = await go(dshot_frame(1046) + dshot_frame(48, 1)); assert [x >> 5 for x in v] == [1046, 48] and [x >> 4 & 1 for x in v] == [0, 1] and all(map(ok, v)), v
    t = dshot_frame(1046); t[0] ^= 4; assert not ok((await go(t))[0]); note("dshot600", {"bit_clocks": B, "values": v})
