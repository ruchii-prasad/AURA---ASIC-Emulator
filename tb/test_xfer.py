"""V2 shift engine at the core's pins: random programs against the golden model, then line signals read by sigrok or by an independent receiver."""
import cocotb, random, os, zlib
from test_core import new, clock, note, setpin, word, S, rnd
from protocols3 import *
from sigrok import *
edges = lambda d, bit: [i for i in range(1, len(d)) if (d[i] ^ d[i - 1]) >> bit & 1]
text = lambda l: [x.split(": ", 1)[1] for x in l]
N = int(os.environ.get("XLOCK", "60000"))
async def warm(b, *dev):
    """let the program set its idle levels first, so that power-up edges are not counted"""
    await b.run(40); b.dev = list(dev)
def busy(a):
    """a random word, rich in engine instructions"""
    r = random.random()
    if r < .35: return xfer(random.randrange(4), random.choice([1, 1, 2, 3, 5, random.randrange(1, 17)]), random.randrange(1, 9), random.getrandbits(1), random.getrandbits(1))
    if r < .45: return xrd(random.getrandbits(1))
    if r < .55: return ldo(random.randrange(256))
    if r < .62: return wdl(random.randrange(30))
    if r < .70: return setp(random.choice([1, 2, 3, 15]), random.randrange(16), tag=random.randrange(8))
    return word(a, True)
@cocotb.test()
async def x1_lockstep(dut):
    """Every output in every clock, 16 random program sets."""
    clock(dut); tot = 0; acc = 0
    for seed in range(16):
        random.seed(900 + seed); b = await new(dut, {a: busy(a) for a in range(512)}, lock=True, table={2: (3, 0), 5: (1, 7)}); cnt = [0]
        def m(b):
            if b.n > 16:
                for i in range(16):
                    if random.random() < .25: b.pin ^= 1 << i
                b.rxr = random.getrandbits(4) | random.getrandbits(4); b.txv_mask = random.getrandbits(4) | random.getrandbits(4)
            for q in b.tx:
                if len(q) < 4: q.append(random.randrange(256))
        o = b.gm.xfer
        def count(*a): cnt[0] += 1; o(*a)
        b.gm.xfer = count; b.dev = [m]; await b.run(N // 4); tot += N // 4; acc += cnt[0]
    note("x1_lockstep_clocks", tot); note("x1_bytes_through_engines", acc); assert acc > 1000
@cocotb.test()
async def x2_rate_and_gap(dut):
    """Clocks per bit for every format and speed, and no gap between bytes wherever the program can keep up."""
    clock(dut); R = {}
    for c in (1, 2, 3, 5, 16):
        b = await new(dut, symbols(0, c)); r = Record(po(1)); await warm(b, r); b.tx[0] = [0x55] * 12; await b.run(12 * 8 * c + 60); e = edges(r.d, 0); g = {y - x for x, y in zip(e, e[1:])}; R[f"plain {c}"] = sorted(g)
        if 8 * c >= 12: assert g == {c}, (c, g)
        b = await new(dut, spi_stream(1 * 128, c)); r = Record(po(4)); await warm(b, r); b.tx[1] = [0xA5] * 12; await b.run(12 * 16 * c + 60); e = edges(r.d, 0); assert len(e) == 12 * 16 and {y - x for x, y in zip(e, e[1:])} == {c}, c
    note("x2_symbol_clocks", R)
@cocotb.test()
async def x3_spi_modes(dut):
    """All four SPI modes at every speed from 1 clock per half bit, read by sigrok, echoed by a device that answers with the previous byte."""
    clock(dut); n = 0
    for mode in range(4):
        for h in (1, 2, 3, 4, 7):
            b = await new(dut, spi_fast(0, h, 4, mode)); tx = rnd(4); ans = rnd(4); s = {"c": mode >> 1, "cs": 1, "i": 0}; bits = [x >> k & 1 for x in ans for k in range(7, -1, -1)]
            def dev(b):
                c, cs = b.po & 1, b.po >> 3 & 1; lead = c != (mode >> 1)
                if s["cs"] and not cs: s["i"] = 0; (mode & 1) or setpin(b, 2, bits[0])
                if not cs and c != s["c"]:
                    if mode & 1 and lead: setpin(b, 2, bits[s["i"]]); s["i"] += 1
                    if not mode & 1 and not lead: s["i"] += 1; setpin(b, 2, bits[min(s["i"], 31)])
                s["c"], s["cs"] = c, cs
            r = Record(po(0), po(1), po(2), po(3), lambda b: b.pin >> 2 & 1); await warm(b, dev, r); b.tx[0] = list(tx); await b.run(4 * 16 * h + 300)
            o = text(decode(r, "spi", 60e6, f"spi:clk=0:mosi=1:cs=3:cpol={mode >> 1}:cpha={mode & 1}", "spi=mosi-data"))
            assert [int(x, 16) for x in o] == tx and b.rx[0] == ans, (mode, h, tx, o, ans, b.rx[0]); n += 1
    note("x3_spi_cases", n)
def manchester(rec, half):
    """Independent receiver: takes TD+ minus TD- three quarters into each bit after locking to the first edge. Returns the bytes after the start delimiter."""
    d = [(x & 1) - (x >> 1 & 1) for x in rec]; i = next(k for k, v in enumerate(d) if v); bits = []; k = i
    while k + 2 * half <= len(d):
        a, z = d[k + half // 2], d[k + half + half // 2]
        if a == 0 or a == z: break
        bits.append(int(z > a)); k += 2 * half
    j = next(q for q in range(len(bits)) if bits[q:q + 2] == [1, 1]) + 2; body = bits[j:]; assert len(body) % 8 == 0
    return bytes(int("".join(map(str, body[q:q + 8][::-1])), 2) for q in range(0, len(body), 8)), i, k, bits[:j]
@cocotb.test()
async def x4_ethernet(dut):
    """A whole 64-byte 10BASE-T frame: preamble, delimiter, content, checksum, end of frame. 14 bytes come from the host while the frame is running."""
    clock(dut); live = [14, 15, 16, 17, 18, 19, 20, 21, 22, 23] + [60, 61, 62, 63]
    fr = ethernet(b"0123456789 hello from AURA"); p = tenbase_t(fr, live); note("x4_program_words", len(p))
    b = await new(dut, p)
    async def go(f):
        r = Record(po(1), po(0)); b.dev = [r]; b.tx[0] += [0] + [f[i] for i in live]; await b.run(72 * 48 + 300); return bytes(r.d)
    for msg in (b"0123456789", b"abcdefghij"):
        f = ethernet(msg + b" hello from AURA"); d = await go(f); g, i, k, pre = manchester(d, 3); assert g == f and zlib.crc32(g[:-4]) == int.from_bytes(g[-4:], "little"), (g, f); assert pre == [1, 0] * 31 + [1, 1], pre
        assert set(d[k:k + 16]) == {1} and set(d[k + 16:k + 100]) == {0}, d[k:k + 40]         # end of frame, then silence
        t = [x for x in range(i, k) if d[x] != d[x - 1]]; assert {(x - i) % 3 for x in t} == {0} and max(y - x for x, y in zip(t, t[1:])) == 6
    bad = bytearray(f); bad[16] ^= 1; g = manchester(await go(bad), 3)[0]; assert zlib.crc32(g[:-4]) != int.from_bytes(g[-4:], "little"); note("x4_frame_bits", 72 * 8)
@cocotb.test()
async def x5_usb_full_speed(dut):
    clock(dut); sel = "usb_signalling:dp=0:dm=1:signalling=full-speed,usb_packet:signalling=full-speed"
    async def go(bits):
        L = usb_fs_lines(bits); n, t = divmod(len(L), 8); b = await new(dut, usb_fs(0, n, t)); r = Record(po(1), po(0)); await warm(b, r); b.tx[0] = pack(L); await b.run(len(L) * 5 + 200)
        return r, [x for x in text(decode(r, "usbfs", 60e6, sel, "usb_packet"))], len(L)
    r, o, n = await go(usb_token(0x9, 5, 1)); assert any("IN ADDR 5 EP 1" in x for x in o) and not any("rror" in x or "nvalid" in x for x in o), o
    e0, e1 = edges(r.d, 0), edges(r.d, 1); assert {(x - e0[0]) % 5 for x in e0 + e1} == {0}; se0 = [i for i, v in enumerate(r.d) if v == 0]; assert len(se0) == 10 and se0[-1] - se0[0] == 9, len(se0)
    d = [1, 2, 3, 4, 0xFF, 0xFF, 0x7F, 8]; _, o2, _ = await go(usb_data(0x3, d)); assert any("DATA0" in x and "01 02 03 04 FF FF 7F 08" in x for x in o2) and not any("rror" in x or "nvalid" in x for x in o2), o2
    _, o3, _ = await go(lsb(0xD2, 8)); assert any("ACK" in x for x in o3), o3
    b = usb_token(0x9, 5, 1); b[-1] ^= 1; _, o4, _ = await go(b); assert o4 != o; note("x5_usb", [x for x in o if "IN ADDR" in x]); note("x5_line_bits", n)
@cocotb.test()
async def x6_flexray_10M(dut):
    clock(dut)
    async def go(s): b = await new(dut, symbols(0, 6)); r = Record(po(1)); await warm(b, r); b.tx[0] = pack(s); await b.run(len(s) * 6 + 200); return r
    s = flexray(5, 9, [0xDE, 0xAD, 0xBE, 0xEF]); dec = lambda r: text(decode(r, "fr10", 60e6, "flexray:channel=0:bitrate=10000000"))
    r = await go(s); o = dec(r); print("FLEXRAY", o); assert any("Identifier: 5" in x or "Slot ID: 5" in x or "ID: 5" in x for x in o) and not any("rror" in x or "nvalid" in x for x in o), o
    e = edges(r.d, 0); assert {(x - e[0]) % 6 for x in e} == {0}
    bad = list(s); k = 9 + 10 * 5 + 4; bad[k] ^= 1; assert dec(await go(bad)) != o; note("x6_flexray", len(s))
@cocotb.test()
async def x7_spdif(dut):
    clock(dut); w = [(0x123456 + i, 0x0ABCDE - i) for i in range(6)]
    async def go(s): b = await new(dut, symbols(0, 10, 0)); r = Record(po(1)); await warm(b, r); b.tx[0] = pack(s, 0); await b.run(len(s) * 10 + 200); k = edges(r.d, 0)[0]; r.d = bytearray([r.d[0]]) * 10 + r.d[k:]; return r      # sigrok measures the first pulses to find the rate, so the silence before the signal is cut off
    s = spdif(w); dec = lambda r: text(decode(r, "spdif", 61.44e6, "spdif:data=0")); r = await go(s); o = dec(r); print("SPDIF", [x for x in o if len(x) > 1]); got = [int(x.split()[1], 16) for x in o if x.startswith('Audio 0x')]; want = [v for q in w for v in q][1:]; assert len(got) >= 10 and got == want[:len(got)], ([hex(x) for x in got], [hex(x) for x in want])     # sigrok uses up the first half frame to find the rate
    e = edges(r.d, 0); assert {y - x for x, y in zip(e, e[1:])} == {10, 20, 30}
    bad = list(s); i = 64 * 5 + 20; bad[i] ^= 1; r = await go(bad)
    try: same = dec(r) == o
    except AssertionError: same = False                           # sigrok's decoder stops with an error on this line code violation
    assert not same
