"""Third set of protocols. The same checks as test_protocols.py: sigrok's decoders read the pins, edges are timed, tagged edges move and others do not, and a broken version must fail.
Device models (SD card, CEC follower, game pad) are this project's own. Simulation at the core's pins."""
import cocotb, random
from test_core import new, clock, note, setpin
from protocols2 import *
from sigrok import *
edges = lambda d, bit: [i for i in range(1, len(d)) if (d[i] ^ d[i - 1]) >> bit & 1]
text = lambda l: [x.split(": ", 1)[1] for x in l]
def moved(a, b): return [y - x for x, y in zip(a, b)] if len(a) == len(b) else None
# ---------------------------------------------------------------- 1
@cocotb.test()
async def usb_low_speed(dut):
    """Two threads drive D+ and D-. They must change in the same clock, and the overlay can then open a gap between them."""
    clock(dut); CLK = 60e6; B = 40; N = 13; pk = [usb_token(0xD, 5, 1), usb_data(0x3, [0x80, 6, 0, 1, 0, 0, 18, 0])]
    async def go(pk, table=None):
        b = await new(dut, usb_pair(0, B, N), table=table); r = Record(po(0), po(4)); b.dev = [r]; b.tx[0] = []; b.tx[1] = []
        for p in pk: x, y = usb_lines(p, N); b.tx[0] += x; b.tx[1] += y
        await b.run(len(pk) * (N * 8 * B + 200) + 200); return r
    def dec(r): return [x for x in text(decode(r, "usb", CLK, "usb_signalling:dp=0:dm=1:signalling=low-speed,usb_packet:signalling=low-speed", "usb_packet")) if "SYNC" in x or "SETUP" in x or "DATA0" in x or "ddress" in x or "ndpoint" in x or "CRC" in x or "rror" in x or "Databyte" in x]
    r = await go(pk); o = dec(r); print("USB", o); p, m = edges(r.d, 0), edges(r.d, 1)
    both = [x for x in p if x in set(m)]; single = sorted(set(p) ^ set(m)); assert len(both) > 60 and len(single) <= 4 * len(pk) , (len(both), single)       # single edges only around the end of a packet, where both wires are low
    f = p[1]; q = [x for x in p[1:] if x < f + (N * 8 - 2) * B]; assert {(x - f) % B for x in q} == {0}
    assert not any("rror" in x or "nvalid" in x for x in o) and any("SETUP ADDR 5 EP 1" in x for x in o) and any("DATA0" in x and "80 06 00 01 00 00 12 00" in x for x in o), o
    r3 = await go(pk, {2: (3, 0)}); assert set(moved(p, edges(r3.d, 0))) == {0} and set(moved(m, edges(r3.d, 1))) == {3}                                          # D- alone, 3 clocks = 50 ns late
    bad = usb_token(0xD, 5, 1); bad[-1] ^= 1; assert dec(await go([bad, pk[1]])) != o; note("usb", {"edges_together": len(both), "bit_clocks": B})
# ---------------------------------------------------------------- 2
class SdCard:
    """Answers CMD8 with R7 after `wait` clocks. Samples on rising CLK, changes CMD after falling CLK."""
    def __init__(s, wait): s.w = wait; s.c = 0; s.rx = []; s.tx = []; s.bus = 1; s.d = None; s.clash = 0; s.ok = None
    def __call__(s, b):
        c = b.po & 1; m = b.oe >> 1 & 1; s.clash += bool(m and s.d is not None); s.bus = b.po >> 1 & 1 if m else 1 if s.d is None else s.d
        if c and not s.c and m and (s.rx or not s.bus):
            s.rx.append(s.bus)
            if len(s.rx) == 48:
                v = int("".join(map(str, s.rx)), 2).to_bytes(6, "big"); s.got = v; s.ok = v[5] == sd_crc7(v[:5]); t = sd_token(8, int.from_bytes(v[1:5], "big")); s.tx = [None] * s.w + [x >> i & 1 for x in t for i in range(7, -1, -1)] + [None]
        if s.c and not c and s.tx: s.d = s.tx.pop(0)
        s.c = c; setpin(b, 1, s.bus)
@cocotb.test()
async def sd_card(dut):
    clock(dut); CLK = 25e6; H = 16
    async def go(tx, wait, table=None):
        b = await new(dut, sd_command(0, H), table=table); k = SdCard(wait); r = Record(lambda b: k.bus, po(0)); b.dev = [k, r]; b.tx[0] = list(tx); await b.run((48 * 2 + wait + 12) * (2 * H + 16) + 300); return r, k, b.rx[0]
    dec = lambda r: [x for x in text(decode(r, "sd", CLK, "sdcard_sd:cmd=0:clk=1")) if "CMD8" in x or "Reply" in x or "CRC:" in x or "Argument" in x]; t = sd_token(0x48, 0x1AA); first = None
    for w in (2, 5, 40, 64):                           # the card may take 2 to 64 clocks to answer. The program looks for the start bit
        r, k, back = await go(t, w); assert k.ok and not k.clash and back == sd_token(8, 0x1AA), (w, back); o = dec(r); first = first or o; assert o == first
    print("SD", first); assert any("0x000001aa" in x.lower() for x in first) and any("Reply" in x for x in first); r5, _, b5 = await go(t, 64, {CLOCK: (4, 0)}); assert set(moved(edges(r.d, 1), edges(r5.d, 1))) == {0, 4} and b5 == back
    bad = t[:5] + [t[5] ^ 2]; assert (await go(bad, 5))[1].ok is False; note("sd_answer_waits", [2, 5, 40, 64])
# ---------------------------------------------------------------- 3
@cocotb.test()
async def hdmi_cec(dut):
    clock(dut); CLK = 1e6; msg = [0x04, 0x36]           # from the TV to player 1: standby
    async def go(msg, ack=1, raw=None):
        b = await new(dut, cec(0, CLK)); s = {"bus": 1, "n": -1, "t": None}
        def player(b):                                 # pulls the acknowledge bit low for 1.5 ms
            m = (b.oe & ~b.po) & 1
            if m and not s.get("m"): s["n"] += 1; s["t"] = b.n
            s["m"] = m; hold = ack and s["n"] > 0 and s["n"] % 10 == 0 and b.n - s["t"] < 1500; s["bus"] = int(not (m or hold)); setpin(b, 0, s["bus"]); setpin(b, 1, b.po >> 1 & 1)
        r = Record(lambda b: s["bus"]); b.dev = [player, r]; b.tx[0] = raw or cec_send(msg); await b.run(4600 + 24500 * len(msg) + 4000); return r, b.rx[0]
    dec = lambda r: [x for x in text(decode(r, "cec", CLK, "cec:cec=0")) if "HDR" in x or "nvalid" in x or "ERR" in x or "xceed" in x]
    r, back = await go(msg); o = dec(r); print("CEC", o, back); assert len(o) == 1 and "Standby" in o[0].title() and o[0].endswith("R: ACK"), o; assert cec_reply(back) == (msg, [0, 1], [1, 1]), cec_reply(back)
    r, back = await go(msg, 0); assert dec(r)[-1].endswith("NACK") and cec_reply(back)[2] == [0, 0]
    e = edges((await go(msg))[0].d, 0); assert abs(e[1] - e[0] - 3700) <= 8 and abs(e[2] - e[0] - 4500) <= 120, e[:4]
    assert dec((await go(msg, 1, cec_send(msg)[1:]))[0]) != o; note("cec", o)
# ---------------------------------------------------------------- 4
@cocotb.test()
async def wiegand_card(dut):
    clock(dut); CLK = 1e6; f, tx = wiegand26(0x5A, 0xBEEF)
    async def go(tx, table=None):
        b = await new(dut, wiegand(0, CLK), table=table); r = Record(po(0), po(1)); b.dev = [lambda b: setpin(b, 2, b.po >> 2 & 1), r]; b.tx[0] = list(tx); await b.run(2000 * 26 + 6000); return r
    dec = lambda r: [x for x in text(decode(r, "wiegand", CLK, "wiegand:d0=0:d1=1:active=low:bitwidth_ms=4")) if "bits" in x]
    r = await go(tx); o = dec(r); assert o == ["26 bits " + "".join(map(str, f))], o
    a = sorted(edges(r.d, 0) + edges(r.d, 1)); assert {y - x for x, y in zip(a[::2], a[1::2])} == {50} and all(abs(y - x - 2000) <= 12 for x, y in zip(a[::2], a[2::2])), a[:8]
    r5 = await go(tx, {DATA: (5, 0)}); a5 = sorted(edges(r5.d, 0) + edges(r5.d, 1)); assert moved(a, a5) == [5, 0] * 26
    assert dec(await go([tx[0] ^ 128] + tx[1:])) != o; note("wiegand", o)
# ---------------------------------------------------------------- 5
@cocotb.test()
async def nes_gamepad(dut):
    clock(dut); CLK = 4e6
    async def go(buttons, skip=0):
        b = await new(dut, nes_pad(0, CLK)); s = {"v": 0xff, "c": 1}
        def pad(b):                                    # 4021 shift register: loads while latch is high, shifts on rising clock
            l, c = b.po & 1, b.po >> 1 & 1
            if l: s["v"] = buttons
            elif c and not s["c"] and not skip: s["v"] = (s["v"] << 1 | 1) & 255
            s["c"] = c; setpin(b, 2, s["v"] >> 7)
        r = Record(po(1), lambda b: b.pin >> 2 & 1); b.dev = [pad, r]; b.tx[0] = [1]; await b.run(700); return r, b.rx[0]
    dec = lambda r: text(decode(r, "nes", CLK, "spi:clk=0:miso=1:cpol=1:cpha=0,nes_gamepad", "nes_gamepad"))
    for v, want in ((0x6F, "A + Start"), (0xB7, "B + North"), (0xFE, "East"), (0xFF, "No button is pressed")):
        r, back = await go(v); assert back == [v] and dec(r) == [want], (v, back, dec(r))
    assert (await go(0x6F, 1))[1] != [0x6F]; c = edges(r.d, 0); assert {y - x for x, y in zip(c, c[1:])} <= {20, 24, 28, 32}, {y - x for x, y in zip(c, c[1:])}; note("nes", 4)
# ---------------------------------------------------------------- 6 to 10
async def play(dut, sym, B, idle=0, table=None, tail=0):
    d = pack(sym, idle); b = await new(dut, line(0, B, idle), table=table); r = Record(po(0)); b.dev = [r]; b.tx[0] = list(d); await b.run(B * 8 * len(d) + 300); r.d += bytes([idle]) * tail; e = edges(r.d, 0)
    e = [x for x in e if x > 12]; assert {(x - e[0]) % B for x in e} == {0}, {(x - e[0]) % B for x in e}; return r, e
@cocotb.test()
async def usb_power_delivery(dut):
    clock(dut); CLK = 24e6; caps = [pd_fixed(5, 3), pd_fixed(9, 3), pd_fixed(20, 2.25)]
    dec = lambda r: text(decode(r, "pd", CLK, "usb_power_delivery:cc1=0:fulltext=yes")); s = usb_pd(1, caps); r, e = await play(dut, s, 40, tail=60000); o = dec(r); print("PD", [x for x in o if len(x) > 6]); t = " ".join(o)
    assert "SOURCE CAP" in t and "Bad CRC" not in t and "EOP" in t and "No EOP" not in t and "CRC:" in t and all(k in t for k in ("5V 3A", "9V 3A", "20V 2.25A")), t[-600:]
    r6, e6 = await play(dut, s, 40, table={DATA: (6, 0)}, tail=60000); assert set(moved(e, e6)) == {6}
    w = list(s); i = 2 * 100; w[i:] = [1 - x for x in w[i:]]; r, _ = await play(dut, w, 40, tail=60000); assert dec(r) != o; note("usb_pd", "source capabilities 5 V, 9 V, 20 V")
@cocotb.test()
async def qi_charger(dut):
    clock(dut); CLK = 400e3; dec = lambda r: [x for x in text(decode(r, "qi", CLK, "qi:qi=0")) if len(x) > 3]; n = []
    for h, d, want in ((0x01, [200], "Signal Strength: 200"), (0x03, [0xFB], "Control Error: -5"), (0x04, [77], "Received Power: 77")):
        r, _ = await play(dut, qi_packet(h, d), 100, tail=2000); o = dec(r); assert want in o and "Checksum OK" in o and not any("rror" in x and x != want for x in o), o; n.append(want)
    s = qi_packet(1, [200]); s[60:] = [1 - x for x in s[60:]]; r, _ = await play(dut, s, 100, tail=2000); assert "Signal Strength: 200" not in dec(r); note("qi", n)
@cocotb.test()
async def nfc_reader(dut):
    clock(dut); CLK = 27.12e6; dec = lambda r: [x.replace(" ", "") for x in text(decode(r, "nfc", CLK, "miller:data=0")) if len(x) > 4]
    for data, short in (([0x26], 1), ([0x93, 0x20], 0)):
        r, _ = await play(dut, nfc_a(data, short), 64, 1, tail=3000); want = "0" + ("".join(map(str, lsb(data[0], 7))) if short else "".join("".join(map(str, lsb(v, 8))) + str(1 ^ sum(lsb(v, 8)) & 1) for v in data)) + "0"; o = dec(r); assert o and o[0].rstrip("0") == want.rstrip("0") and len(want) <= len(o[0]) <= len(want) + 1, (o, want)
    s = nfc_a([0x26], 1); s[8:12] = [1, 1, 1, 1]; r, _ = await play(dut, s, 64, 1, tail=3000); assert dec(r) != ["00110010" + "0"]; note("nfc", ["REQA", "anticollision"])
@cocotb.test()
async def flexray_frame(dut):
    clock(dut); CLK = 60e6; data = [0xCA, 0xFE, 0x12, 0x34]; dec = lambda r: [x for x in text(decode(r, "flexray", CLK, "flexray:channel=0:bitrate=2500000")) if any(k in x for k in ("Frame ID", "length", "CRC", "Cycle", "Data byte"))]
    r, e = await play(dut, flexray(77, 9, data), 24, 1, tail=4000); o = dec(r); print("FLEXRAY", o); assert "Frame ID: 77" in o and "Cycle: 9" in o and "Payload length: 2" in o and sum("(OK)" in x for x in o) == 2 and [x for x in o if "Data byte" in x] == [f"Data byte {i}: 0x{v:02x}" for i, v in enumerate(data)], o
    s = flexray(77, 9, data); s[34] ^= 1; r, _ = await play(dut, s, 24, 1, tail=4000); assert any("bad" in x for x in dec(r)); note("flexray_Mbit", 2.5)
@cocotb.test()
async def rfid_em4100(dut):
    clock(dut); CLK = 250e3; tag = 0x1F00A4C3D2; dec = lambda r: [x for x in text(decode(r, "em4100", CLK, "em4100:data=0")) if "Tag" in x or "ERROR" in x]
    r, _ = await play(dut, em4100(tag) * 3, 64); o = dec(r); assert o and set(o) == {f"Tag: {tag:010X}"}, o
    s = em4100(tag); s[40], s[41] = s[41], s[40]; r, _ = await play(dut, s * 3, 64); assert f"Tag: {tag:010X}" not in dec(r); note("em4100", o[0])
