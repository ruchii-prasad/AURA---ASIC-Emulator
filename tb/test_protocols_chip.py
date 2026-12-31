"""The ten added protocols on the whole chip, through its Tiny Tapeout pins only: programs, pin map and bytes all arrive over the host SPI port.
Up to four protocols run at the same time. Same device models and same sigrok decoders as test_protocols.py. Zero-delay RTL simulation."""
import cocotb
from test_chip import start, F
from test_core import note
from test_protocols import Tap, Phy, Record, po, low, words, decode, setpin, codes, ps2_echo          # not *, that would run the core tests here
from protocols import *
class View:
    """One thread's four pins of the chip, so that the core-level models can be used unchanged."""
    def __init__(s, c, k): s.c = c; s.k = 4 * k
    n = property(lambda s: s.c.n); po = property(lambda s: s.c.po >> s.k & 15); oe = property(lambda s: s.c.oe >> s.k & 15)
    pin = property(lambda s: s.c.pin >> s.k & 15, lambda s, v: setattr(s.c, "pin", s.c.pin & ~(15 << s.k) | (v & 15) << s.k))
async def play(c, jobs, clocks):
    """jobs: thread -> (program, {pin: pad}, bytes to send, pads that always drive, [models and recorders])"""
    c.dev = []; words = {}; pads = {}; drive = []
    for k, (p, pm, tx, dr, dv) in jobs.items(): words.update(p); pads.update({(k, a): x for a, x in pm.items()}); drive += dr
    await c.xfer(bytes([0x30, 0]) + bytes(20)); c.pads = {}; await c.load(words, pads, drive=drive, run=0)
    for k, j in jobs.items(): await c.xfer(F.send(k, j[2][:4]))
    c.dev = [lambda _, f=f, v=View(c, k): f(v) for k, j in jobs.items() for f in j[4]]; await c.xfer(F.control(1)); left = {k: list(j[2][4:]) for k, j in jobs.items()}; got = {k: [] for k in jobs}; t = c.n
    while c.n - t < clocks:
        for k in jobs:
            s = await c.st(k); assert not s["tx_dropped"] and not s["clash"]
            if left[k] and s["tx_level"] < 4: n = 4 - s["tx_level"]; await c.xfer(F.send(k, left[k][:n])); left[k] = left[k][n:]
            if s["rx_level"]: got[k] += (await c.xfer(F.receive(k, s["rx_level"])))[2:]
    assert not any(left.values()), left; return got
@cocotb.test()
async def four_at_once(dut):
    """CAN, JTAG, MDIO and LIN together."""
    CLK = 10e6; c = start(dut); await c.boot(); B = fit4(CLK, 50e3); f = can_frame(0x2A5, [0x11, 0x00, 0xFF]); at = len(f) - 12; s = {"t": None, "v": 1}
    def can_bus(b):
        v = b.po & 1
        if s["t"] is None and not v: s["t"] = b.n
        k = (b.n - s["t"]) / B if s["t"] else -1; s["v"] = 0 if at <= k < at + 1 else v; setpin(b, 1, s["v"])
    tap = Tap(0x4BA00477); phy = Phy(1, {2: 0x0141}); rc = Record(lambda b: s["v"]); rj = Record(po(2), lambda b: b.pin >> 3 & 1, po(0), po(1)); rm = Record(po(0), lambda b: phy.bus); rl = Record(po(0)); data = [0x12, 0x34, 0xAB]
    got = await play(c, {0: (stream(0, B), {0: "uo0", 1: "ui0"}, pack(f), [], [can_bus, rc]), 1: (jtag_id(128, 20), {0: "uo1", 1: "uo2", 2: "uo3", 3: "ui1"}, JTAG_TO_ID, [], [tap, rj]),
        2: (mdio(256, 20), {0: "uo4", 1: "uio0"}, mdio_head(1, 2), [], [phy, rm]), 3: (lin(384, CLK), {0: "uo5", 1: "uio1"}, lin_frame(0x10, data), ["uio1"], [rl])}, 62000); rl.d.extend(b"\1" * 20000)
    out = words(decode(rc, "chip_can", CLK, "can:can_rx=0:nominal_bitrate=50000"), "Identifier: ", "Data byte", "ACK slot"); assert out == ["Identifier: 677 (0x2a5)", "Data byte 0: 0x11", "Data byte 1: 0x00", "Data byte 2: 0xff", "ACK slot: ACK"], out
    assert words(decode(rj, "chip_jtag", CLK, "jtag:tdi=0:tdo=1:tck=2:tms=3"), "DR TDO") == [f"DR TDO: {0x4BA00477:032b} (0x4ba00477), 32 bits"]
    assert any("READ:  0141 PHYAD: 01 REGAD: 02" in x for x in decode(rm, "chip_mdio", CLK, "mdio:mdc=0:mdio=1"))
    out = words(decode(rl, "chip_lin", CLK, "uart:rx=0:baudrate=19200,lin", "lin"), "ID", "Data", "Checksum", "rror"); assert out == ["ID: 10 Parity: 1 (ok)"] + [f"Data: 0x{x:02X}" for x in data] + [f"Checksum: 0x{lin_sum(0x10, data):02X}"], out
    assert int.from_bytes(bytes(got[1]), "little") == 0x4BA00477 and got[2] == [0x01, 0x41]; assert [i for i in range(8 * len(got[0])) if (got[0][i // 8] ^ pack(f)[i // 8]) >> (7 - i % 8) & 1] == [at]; note("chip_four", "CAN JTAG MDIO LIN")
@cocotb.test()
async def four_more(dut):
    """Infrared, DALI, DHT22 and DMX512 together."""
    CLK = 4e6; us = 4; c = start(dut); await c.boot(); rn, rd, rx, rh = Record(po(0)), Record(po(0)), Record(po(0)), Record(lambda b: h["bus"]); d = [2, 140, 1, 95, 238]; h = {"low": 0, "t": None, "bus": 1}; tl = []; t = 30
    for v, w in [(0, 80), (1, 80)] + [q for x in d for i in range(7, -1, -1) for q in ((0, 50), (1, 70 if x >> i & 1 else 26))] + [(0, 50), (1, 1)]: tl.append((t * us, v)); t += w
    def sensor(b):
        m = low(b, 0); v = 1
        if m: h["low"] += 1
        elif h["low"] and h["t"] is None: h["t"] = b.n
        if h["t"] is not None:
            for a, l in tl:
                if b.n - h["t"] >= a: v = l
                else: break
        h["bus"] = 0 if m else v; setpin(b, 0, h["bus"])
    ch = [1, 128, 255, 0]; u = nec_units(0x04, 0x08); U = 4 * round(CLK * 562.5e-6 / 4)
    got = await play(c, {0: (ir_unit(0, CLK), {0: "uo0", 1: "uio0"}, u, ["uio0"], [rn]), 1: (dali(128, CLK), {0: "uo1", 1: "uio1"}, [0x05, 0xA0], ["uio1"], [rd]),
        2: (dht22(256, CLK), {0: "uio2"}, [1], [], [sensor, rh]), 3: (dmx512(384, CLK), {0: "uo2", 1: "uio3"}, dmx_frame(ch), ["uio3"], [rx])}, U * (len(u) + 2))
    out = bytearray(b"\1" * 4000); q = 9999; last = 0
    for v in rn.d: q = 0 if v and not last else q + 1; last = v; out.append(int(q >= 420))
    rn.d = out; assert words(decode(rn, "chip_nec", CLK, "ir_nec:ir=0"), "Leader", "Address", "Command") == ["Leader code", "Address: 0x04", "Address#: 0xFB", "Command: 0x08", "Command#: 0xF7"]
    rd.d = rd.d[:round(CLK * .04)]; assert words(decode(rd, "chip_dali", CLK, "dali:dali=0:polarity=active-low"), "Raw data") == ["Raw data: 05", "Raw data: A0"]
    assert words(decode(rh, "chip_dht", CLK, "am230x:sda=0"), "Humidity", "Checksum") == ["Humidity: 65.2 %", "Checksum: OK"] and got[2] == d
    i = rx.d.index(0); rx.d = rx.d[max(0, i - 50):]; v = [int(x.split("/")[0].split(":")[1]) for x in decode(rx, "chip_dmx", CLK, "dmx512:dmx=0") if " / 0x" in x]; assert v == [0] + ch, v; note("chip_four_more", "NEC DALI DHT22 DMX512")
@cocotb.test()
async def last_two(dut):
    """I2S and PS/2 together."""
    CLK = 10e6; c = start(dut); await c.boot(); ri, rp = Record(po(0), po(1), po(2)), Record(po(0), po(1)); s = [0x1234, 0xABCD, 0x8001, 0x7FFE, 0x0F0F]
    got = await play(c, {0: (i2s(0, 400), {0: "uo0", 1: "uo1", 2: "uo2"}, [x for v in s for x in (v >> 8, v & 255)], [], [ri]), 1: (ps2_echo(128, 200), {0: "uio0", 1: "uio1"}, codes("ps2", "k"), ["uio0", "uio1"], [rp])}, 36000)
    out = [int(x.split(": ")[2], 16) for x in decode(ri, "chip_i2s", CLK, "i2s:sck=0:ws=1:sd=2") if "channel" in x]; assert out == s[:-1], out
    rp.d = rp.d + b"\3" * 500 + b"\2" * 500; assert words(decode(rp, "chip_ps2", CLK, "ps2:clk=0:data=1"), "Data:", "Parity") == [f"Data: {codes('ps2', 'k')[0]:02x}", "Parity OK"]; note("chip_two", "I2S PS/2")
@cocotb.test()
async def usb_sd_nes(dut):
    """Third set: USB on two threads, SD card and game pad on the other two, together."""
    from protocols2 import usb_pair, usb_token, usb_lines, sd_command, sd_token, nes_pad
    from test_protocols2 import SdCard, edges, text
    CLK = 60e6; c = start(dut); await c.boot(); x, y = usb_lines(usb_token(0xD, 5, 1), 5); u = bytearray(); k = SdCard(5); rs = Record(lambda b: k.bus, po(0)); g = {"v": 0xff, "c": 1}
    def pad(b):
        l, q = b.po & 1, b.po >> 1 & 1
        if l: g["v"] = 0x6F
        elif q and not g["c"]: g["v"] = (g["v"] << 1 | 1) & 255
        g["c"] = q; setpin(b, 2, g["v"] >> 7)
    w = usb_pair(0, 40, 5); await c.load({**w, **sd_command(256, 60), **nes_pad(384, CLK)}, {(0, 0): "uo0", (1, 0): "uo1", (2, 0): "uo2", (2, 1): "uio0", (3, 0): "uo3", (3, 1): "uo4", (3, 2): "ui0"}, run=0)
    c.dev = [lambda _: u.append((c.po & 1) | (c.po >> 4 & 1) << 1), lambda _: (k(View(c, 2)), rs(View(c, 2))), lambda _: pad(View(c, 3))]; await c.xfer(F.control(1)); t = sd_token(0x48, 0x1AA)
    await c.xfer(F.send(1, y[:4])); await c.xfer(F.send(2, t[:4])); await c.xfer(F.send(3, [1])); await c.xfer(F.send(0, x[:4])); await c.xfer(F.send(1, y[4:])); await c.xfer(F.send(0, x[4:])); await c.send(2, t[4:]); assert await c.recv(2, 6) == sd_token(8, 0x1AA) and await c.recv(3, 1) == [0x6F]
    r = Record(); r.d = u; p, m = edges(u, 0), edges(u, 1); d = [i for i in range(len(u)) if u[i] != 2 and i > 0]; both = [i for i in p if i in m]; assert len(both) >= 20
    o = text(decode(r, "chip_usb", CLK, "usb_signalling:dp=0:dm=1:signalling=low-speed,usb_packet:signalling=low-speed", "usb_packet")); assert "SETUP ADDR 5 EP 1" in o, o
    assert any("Reply: R7" in x for x in decode(rs, "chip_sd", CLK, "sdcard_sd:cmd=0:clk=1")); note("chip_third_set", "USB SD NES")
