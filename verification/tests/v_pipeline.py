"""For every manifest entry: assemble, simulate the RTL, record the pins, decode with sigrok, compare with the intended message,
compare the waveform with an independent one, check the timing limits, then repeat with a broken variant that must be rejected."""
import cocotb, json, os
from test_core import new, clock, setpin
from sigrok import Record, decode
from manifest import P
RES = {}
class Dev:
    """Smallest possible partners. They answer; they never judge."""
    def __init__(s, kind): s.k = kind or ''; s.c = s.n = s.low = s.on = s.pull = s.w = 0; s.sd = s.sc = 1; s.t = None
    def __call__(s, b):
        k = s.k; b.bus = b.pin
        if k == 'spi_not': setpin(b, 2, 1 - (b.po >> 1 & 1))
        if k.startswith('i2c'):
            low = b.oe & ~b.po; scl = 1 - (low & 1); sda = int(not low >> 1 & 1 and not s.pull)
            if s.sc and scl and s.sd != sda: s.on = 1 - sda; s.n = 0
            elif s.on and scl and not s.sc: s.n = s.n % 9 + 1
            elif s.on and s.sc and not scl: s.pull = int(s.n == 8 and k == 'i2c_ack')
            s.sc, s.sd = scl, sda; b.bus = scl | sda << 1; b.pin = b.pin & ~3 | b.bus
        if k.startswith('ow'):                                       # 4 clocks per microsecond
            m = (b.oe & ~b.po) & 1
            if m: s.low += 1
            elif s.low: s.t = b.n if s.low > 1600 else None; s.low = 0
            here = s.t is not None and k == 'ow_present' and 120 <= b.n - s.t < 600; b.bus = int(not m and not here); b.pin = b.pin & ~1 | b.bus
        if k == 'mw_rom':                                            # 93C46: word 0x15 holds 0xBEEF, all others 0xFFFF
            cs, c, d = b.po >> 3 & 1, b.po & 1, b.po >> 1 & 1
            if not cs: s.n = s.w = s.on = 0
            elif c and not s.c:
                if not s.on: s.on = d; s.n = 0
                else:
                    s.n += 1
                    if s.n <= 8: s.w = s.w << 1 | d; setpin(b, 2, 0)
                    else: setpin(b, 2, 0xBEEF >> (24 - s.n) & 1 if s.n <= 24 and s.w == 0x95 else 1)
            s.c = c
async def once(dut, name, c, tag):
    b = await new(dut, c['prog']()); b.bus = 0xFFFF; await b.run(60); dev = Dev(c.get('dev')); dev(b); r = Record(*c['rec']); b.dev = [dev, r]; await b.run(40); b.tx[0] = list(c['tx']() if callable(c['tx']) else c['tx']); await b.run(c['run'])
    d = bytes(r.d); J = dict(all_sent=dict(ok=not b.tx[0]))
    if 'reply' in c: J['reply'] = dict(ok=b.rx[0] == c['reply'])
    if 'wave' in c: J['waveform'] = c['wave'](d, c['clk'])
    if 'second' in c: J['second_decoder'] = dict(ok=c['second'](d, c['clk']))
    for k, f in c.get('limits', {}).items(): J['limit ' + k] = f(d, c['clk'])
    if c.get('trim'): k = next(i for i in range(1, len(r.d)) if r.d[i] != r.d[i - 1]); r.d = bytearray([r.d[0]]) * c['trim'] + r.d[k:]      # the S/PDIF decoder learns the rate from the first pulses
    try: l = decode(r, "v_" + "".join(x if x.isalnum() else "_" for x in name) + tag, c['clk'], c['dec'], c['ann'])
    except AssertionError as x: l = [f"decoder stopped: {str(x)[-80:]}"]
    t = [x.split(": ", 1)[1] if ": " in x else x for x in l]; J['sigrok'] = dict(ok=judge(c, t), seen=t[:8]); return J
def judge(e, t):
    w = list(e['want'])
    if e.get('sort'): return sorted(t) == sorted(w)                  # two lines at once: the order between them is free
    if not e.get('loose'): return t == w
    i = 0                                                            # all expected items in this order, others may stand between
    for x in t: i += i < len(w) and w[i] in x
    return i == len(w)
@cocotb.test()
async def everything(dut):
    clock(dut)
    for name, e in P.items():
        if os.environ.get("ONLY", "") not in name: continue
        R = dict(words=len(e['prog']()))
        try:
            J = await once(dut, name, e, ''); B = await once(dut, name, {**e, **e['bad']}, '_broken'); R['checks'] = J; seers = ['sigrok'] + [k for k in ('waveform', 'second_decoder') if k in J and 'dev' not in e['bad']]
            R['broken_rejected_by'] = [k for k in seers if not B[k]['ok']]; R['pass'] = all(v['ok'] for v in J.values()) and R['broken_rejected_by'] == seers
        except Exception as x: R['error'] = f"{type(x).__name__}: {x}"[:300]; R['pass'] = False
        R['known'] = e.get('known'); R['result'] = ('UNEXPECTED PASS' if R['pass'] else 'KNOWN FAIL') if e.get('known') and 'error' not in R else 'PASS' if R['pass'] else 'FAIL'; RES[name] = R; cocotb.log.info(f"REPORT {name}: {R['result']}")
    json.dump(RES, open("build/verification.json", "w"), indent=1)
    wrong = [k for k, v in RES.items() if v['result'] in ('FAIL', 'UNEXPECTED PASS')]; assert RES and not wrong, wrong
