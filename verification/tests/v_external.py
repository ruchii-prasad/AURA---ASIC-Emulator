"""Third-party receivers outside sigrok: IRremoteESP8266 (infrared) and rtl_433 (on-off keyed radio sensors, digital envelope only)."""
import cocotb, subprocess, json
from test_core import new, clock, note, setpin
from sigrok import Record
from protocols2 import *
from test_protocols import po
import os
X = os.environ.get("EXT_TOOLS", "verification/ext") + "/"; lsbf = lambda v, n: [v >> i & 1 for i in range(n)]; msbf = lambda v, n: lsbf(v, n)[::-1]
def unit_prog(b, clk, us):
    """ir_unit with a chosen unit: one byte per unit, 0xFF = carrier on"""
    U = 4 * round(clk * us * 1e-6 / 4); H = round(clk / 38000 / 2); w = 16; n = (U - w - 8) // (2 * H)
    return U, prog(b, [setp(3, 0), 's', pull(), out(1), wdl(w), jpin(1, 1, 'm')] + wait(U - w - 8) + [jmp('s'), 'm', ldx(n), 'c', setp(1, 1), wdl(H), setp(1, 0), wdl(H), djnz('c')] + wait(U - w - 2 * H * n - 8) + [jmp('s')])
def dist(head, bits, zero, one, stop=1): return [1] * head[0] + [0] * head[1] + [y for x in bits for y in [1] + [0] * (one if x else zero)] + [1] * stop
IR = {  # unit in us, units of carrier (1) and dark (0), what the receiver must say
 "Sony SIRC 12": (600, lambda c: [1] * 4 + [y for x in lsbf(c, 7) + lsbf(1, 5) for y in [0] + [1] * (2 if x else 1)], 21, 20, "SONY bits=12 ", "address=0x1 command=0x15"),
 "Samsung": (560, lambda c: dist((8, 8), lsbf(7, 8) * 2 + lsbf(c, 8) + lsbf(c ^ 255, 8), 1, 3), 2, 3, "SAMSUNG bits=32 ", "address=0x7 command=0x2"),
 "JVC": (525, lambda c: dist((16, 8), msbf(0xC5, 8) + msbf(c, 8), 1, 3), 0xE8, 0xE9, "JVC bits=16 value=0xc5e8", ""),
 "Panasonic": (432, lambda c: dist((8, 4), msbf(0x4004, 16) + msbf(c, 32), 1, 3), 0x0100BCBD, 0x0100BCBC, "PANASONIC bits=48 value=0x40040100bcbd", "")}
@cocotb.test()
async def infrared(dut):
    clock(dut); CLK = 1.9e6; R = {}
    async def go(us, units):
        U, p = unit_prog(0, CLK, us); b = await new(dut, p); r = Record(po(0)); b.dev = [lambda b: setpin(b, 1, b.po >> 1 & 1), r]; b.tx[0] = [255 * u for u in units] + [0] * 3; await b.run(U * (len(units) + 2)); d = r.d; gap = CLK / 38000 * 3; out_ = []; st = None; last = None
        for i, v in enumerate(d):                                      # envelope, as a 38 kHz receiver part makes it
            if v:
                if st is None: st = i; (out_.append(round((i - end) / CLK * 1e6)) if last is not None else None)
                last = i
            elif st is not None and i - last > gap: end = last + CLK / 38000 / 2; out_.append(round((end - st) / CLK * 1e6)); st = None
        return subprocess.run([X + "irdec"], input=" ".join(map(str, out_)), capture_output=True, text=True).stdout.strip(), len(out_)
    for name, (us, enc, good, bad, w1, w2) in IR.items():
        o, n = await go(us, enc(good)); o2, _ = await go(us, enc(bad)); R[name] = {"receiver": o, "pass": w1 in o and w2 in o, "broken_rejected": not (w1 in o2 and w2 in o2)}
    note("infrared", R); assert all(v["pass"] and v["broken_rejected"] for v in R.values()), R
@cocotb.test()
async def rf_sensor(dut):
    """Nexus / FT007 style weather sensor: 500 us pulse, gap 1000 us = 0, 2000 us = 1, 36 bits, sent four times"""
    clock(dut); CLK = 0.2e6; R = {}
    def bits(t10, h, k=15): return msbf(0xA3, 8) + [1, 0] + msbf(1, 2) + msbf(t10 & 0xFFF, 12) + msbf(k, 4) + msbf(h, 8)
    async def go(bs):
        u = [y for _ in range(4) for y in [y for x in bs for y in [1] + [0] * (4 if x else 2)] + [1] + [0] * 8]; b = await new(dut, line(0, 100, 0)); r = Record(po(0)); b.dev = [r]; b.tx[0] = pack(u, 0); await b.run(100 * len(u) + 900)
        e = [i for i in range(1, len(r.d)) if r.d[i] != r.d[i - 1]] + [len(r.d)]; e = e[1:] if r.d[e[0] - 1] else e; us = [round((y - x) / CLK * 1e6) for x, y in zip(e, e[1:])]; us[-1] = 20000
        open("build/nexus.ook", "w").write(";pulse data\n;version 1\n;timescale 1us\n;ook %d pulses\n" % (len(us) // 2) + "".join(f"{a} {b}\n" for a, b in zip(us[::2], us[1::2])) + ";end\n")
        return subprocess.run([X + "rtlb/src/rtl_433", "-c", "/dev/null", "-R", "19", "-F", "json", "-r", "build/nexus.ook"], capture_output=True, text=True).stdout.strip().splitlines()
    o = await go(bits(213, 55)); o2 = await go(bits(213, 55, 7)); j = json.loads(o[0]) if o else {}
    R = {"receiver": j, "pass": j.get("temperature_C") == 21.3 and j.get("humidity") == 55 and j.get("id") == 0xA3, "broken_rejected": not o2}; note("nexus", R); assert R["pass"] and R["broken_rejected"], R
