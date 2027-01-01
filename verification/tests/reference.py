"""Independent reference side. Imports nothing from host/ or tb/, so a mistake in AURA's encoders cannot hide here.
  waveforms  what a pin should do, written from the specification: list of (level, nanoseconds)
  compare    recorded pin against that waveform, edge by edge
  limits     pulse widths, set-up and hold times against data sheet numbers
  decoders   second opinion beside sigrok: UART, SPI, WS2812"""
import math
def merge(segs):
    o = []
    for v, t in segs:
        if o and o[-1][0] == v: o[-1][1] += t
        else: o.append([v, t])
    return [tuple(x) for x in o]
def edges(d, ch): return [(i, d[i] >> ch & 1) for i in range(1, len(d)) if (d[i] ^ d[i - 1]) >> ch & 1]
# ---------------------------------------------------------------- waveforms
def uart_char(v, baud, bits=8, parity=None, stop=1):
    """RS-232 style character, line level. Start 0, least significant bit first, optional parity, stop 1."""
    t = 1e9 / baud; b = [(v >> i) % 2 for i in range(bits)]; p = [] if parity is None else [(sum(b) + (parity == 'odd')) % 2]
    return merge([(x, t) for x in [0] + b + p] + [(1, t * stop)])
def rc5_detector(addr, cmd, toggle):
    """Receiver output, carrier = low. Philips RC-5: 14 bits of 1.778 ms, a 1 has its carrier in the second half."""
    w = (3 << 12) + (toggle << 11) + (addr << 6) + cmd; h = 889000
    return merge([s for i in reversed(range(14)) for s in (((1, h), (0, h)) if w // 2 ** i % 2 else ((0, h), (1, h)))])
def rc6_detector(addr, cmd, toggle=0):
    """RC-6 mode 0, carrier = low. t = 444.4 us. Leader 6t + 2t, start 1, mode 000, toggle of double width, 8 + 8 bits. A 1 has its carrier first."""
    t = 444444; o = [(0, 6 * t), (1, 2 * t)]
    for x, w in [(1, t), (0, t), (0, t), (0, t), (toggle, 2 * t)] + [(int(c), t) for c in f"{addr:08b}{cmd:08b}"]: o += [(1 - x, w), (x, w)]
    return merge(o)
def spdif_line(frames, rate):
    """IEC 60958 subframes of 24-bit samples. Cells of 1 / (128 x rate). Only the transitions are listed, then turned into levels."""
    cell = 1e9 / (128 * rate); flips = []; n = 0
    for i, pair in enumerate(frames):
        for ch in (0, 1):
            flips += [n + k for k in {'B': (0, 3, 4, 5), 'M': (0, 3, 6, 7), 'W': (0, 3, 5, 6)}['W' if ch else 'M' if i % 192 else 'B']]; n += 8
            slots = [pair[ch] // 2 ** k % 2 for k in range(24)] + [0, 0, 0]; slots.append(sum(slots) % 2)
            for s in slots: flips += [n] + [n + 1] * s; n += 2
    return [(1 - k % 2, (b - a) * cell) for k, (a, b) in enumerate(zip(flips, flips[1:] + [n]))]
def _remainder(value, nbits, poly, width, init):
    """CRC by long division of the whole message, first bits xor-ed with the start value"""
    v = (value ^ init << nbits - width) << width; g = 1 << width | poly
    for k in reversed(range(nbits)):
        if v >> k + width & 1: v ^= g << k
    return v
def flexray_line(ident, cycle, data, mbit):
    """FlexRay 2.1 static frame: TSS of 8 bits, FSS, each byte after a 1-0 start, FES"""
    part = ident << 7 | len(data) // 2; head = 0b00100 << 18 | part; crc = _remainder(part, 20, 0x385, 11, 0x1A); h = 0b001 << 37 | part << 17 | crc << 6 | cycle
    body = h << 8 * len(data) | int.from_bytes(bytes(data), 'big'); n = 40 + 8 * len(data); whole = body << 24 | _remainder(body, n, 0x5D6DCB, 24, 0xFEDCBA); s = '0' * 8 + '1'
    for byte in whole.to_bytes((n + 24) // 8, 'big'): s += '10' + format(byte, '08b')
    return merge([(int(c), 1000 / mbit) for c in s + '01'])
def servo_line(us, n): return merge([(1, us * 1000), (0, (20000 - us) * 1000)] * n)
# ---------------------------------------------------------------- comparison
def compare(d, ch, segs, clk, tol):
    """Every edge of the recording against the waveform, from the first edge on. tol in clocks. Equal levels at the end are ignored."""
    e = edges(d, ch); first = segs[0][0]; k = 0
    if e and e[0][1] != first: first = e[0][1]; k = 1                     # the first stretch equals the idle level and cannot be seen
    want = []; t = 0
    for v, ns in segs[k:]: want.append((t, v)); t += ns * clk / 1e9
    if not e or len(e) < len(want): return dict(ok=False, why=f"{len(e)} edges, expected {len(want)}")
    worst = 0
    for i, ((w, v), (g, u)) in enumerate(zip(want, e)):
        err = g - e[0][0] - w
        if u != v or abs(err) > tol + 1e-6: return dict(ok=False, why=f"edge {i}: {err:+.1f} clocks from its place, limit {tol}")
        worst = max(worst, abs(err))
    extra = [g for g, _ in e[len(want):] if g - e[0][0] < t - tol]
    return dict(ok=not extra, edges=len(want), worst_error_clocks=round(worst, 2), **(dict(why=f"{len(extra)} extra edges") if extra else {}))
def compare_chars(d, ch, data, clk, tol, **fmt):
    """Serial characters one by one: gaps between them are allowed, errors inside them are not."""
    i = 0; worst = 0; n = 0
    for v in data:
        while i < len(d) and d[i] >> ch & 1: i += 1
        if i >= len(d): return dict(ok=False, why=f"only {n} of {len(data)} characters")
        seg = uart_char(v, **fmt); span = round(sum(x for _, x in seg) * clk / 1e9); r = compare(bytes([255]) + bytes(d[i:i + span - 2]), ch, seg, clk, tol)
        if not r['ok']: return dict(ok=False, why=f"character {n}: {r['why']}")
        worst = max(worst, r['worst_error_clocks']); i += span - math.ceil(tol) - 1; n += 1
        while i < len(d) and not d[i] >> ch & 1: return dict(ok=False, why=f"character {n - 1}: no stop bit")
    return dict(ok=True, edges=n, worst_error_clocks=round(worst, 2))
# ---------------------------------------------------------------- limits
def widths(d, ch, clk, limits, ignore_low_over=None):
    """limits: {'high': (min ns, max ns), 'low': (min, max)}, None = open. First and last stretch are not judged."""
    e = edges(d, ch); m = {}; bad = []
    for (a, v), (b, _) in zip(e, e[1:]):
        k = 'high' if v else 'low'; ns = (b - a) * 1e9 / clk
        if k == 'low' and ignore_low_over and ns > ignore_low_over: continue
        m.setdefault(k, set()).add(round(ns)); lo, hi = limits.get(k, (None, None))
        if (lo is not None and ns < lo) or (hi is not None and ns > hi): bad.append(f"{k} {ns:.0f} ns")
    return dict(ok=bool(m) and not bad, seen={k: [min(v), max(v)] for k, v in m.items()}, **(dict(why=", ".join(sorted(set(bad))[:4])) if bad else {}))
def setup_hold(d, clock, data, clk, setup, hold, rising=True, when=lambda x: True):
    """Shortest time the data line is still before and after each sampling clock edge, in ns"""
    de = [i for i, _ in edges(d, data)]; ce = [i for i, v in edges(d, clock) if v == rising and when(d[i])]; s = h = 1e9
    for c in ce:
        b = [x for x in de if x <= c]; a = [x for x in de if x > c]
        if b: s = min(s, c - b[-1])
        if a: h = min(h, a[0] - c)
    s, h = round(s * 1e9 / clk), round(h * 1e9 / clk); return dict(ok=bool(ce) and s >= setup and h >= hold, setup_ns=s, hold_ns=h, **({} if s >= setup and h >= hold else dict(why=f"needs {setup} / {hold} ns")))
# ---------------------------------------------------------------- decoders
def read_uart(d, ch, clk, baud):
    B = clk / baud; o = []; i = 1
    while i < len(d):
        if d[i - 1] >> ch & 1 and not d[i] >> ch & 1:
            p = [round(i + B * (k + .5)) for k in range(10)]
            if p[9] >= len(d): break
            b = [d[x] >> ch & 1 for x in p]
            if b[0] or not b[9]: return None
            o.append(sum(x << k for k, x in enumerate(b[1:9]))); i = p[9]
        i += 1
    return o
def read_spi(d, sck, data, cs, mode):
    """Takes data at the sampling edge of the mode, most significant bit first, while cs is low"""
    edge = mode in (0, 3); b = []
    for i, v in edges(d, sck):
        if v == edge and not d[i] >> cs & 1: b.append(d[i - 1] >> data & 1)          # the level just before the clock edge
    return [int("".join(map(str, b[k:k + 8])), 2) for k in range(0, len(b) // 8 * 8, 8)]
def read_ws2812(d, ch, clk, threshold=500):
    """By high time alone, as the LED does: longer than the threshold is a 1"""
    e = edges(d, ch); b = [int((y - x) * 1e9 / clk > threshold) for (x, v), (y, _) in zip(e, e[1:]) if v]; return [int("".join(map(str, b[k:k + 8])), 2) for k in range(0, len(b) // 8 * 8, 8)]
