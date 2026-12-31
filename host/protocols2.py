"""Protocol programs, third set. Five new mechanisms and one line-code engine for five more formats. Checked by tb/test_protocols2.py."""
import zlib
from protocols import *
# ================ 1. two threads as one differential pair: low-speed USB. Thread k drives D+, thread k+1 drives D-. Pin 0 of each
def usb_pair(k, B, n, tags=(1, 2)):
    """n bytes on each wire without a gap, D+ and D- change in the same clock. The bytes are line levels, highest bit first. Load thread k+1's bytes first.
    Thread k raises flag 0, both wait for it. The later thread's turn comes one clock later, so the earlier one keeps a phase of 1."""
    def one(b, first, tag):
        j = 1 if first else 0; p = [setp(1, 0 if first else 1), 's', pull()] + ([wdl(48), raise_(0)] if first else []) + [wev(FLAG)]
        for i in range(n): p += ([pull()] if i else []) + [wdl(4 + j), ldx(7), f'l{i}', out(0, 1, tag=tag), wdl(B), djnz(f'l{i}'), out(0, 1, tag=tag), wdl(B - 8)]
        return prog(b, p + [jmp('s')])
    assert B % 4 == 0 and 24 <= B; return {**one(128 * k, 1, tags[0]), **one(128 * k + 128, 0, tags[1])}
def usb_crc(bits, n, poly):
    c = (1 << n) - 1
    for x in bits: t = (c >> n - 1 & 1) ^ x; c = (c << 1 & (1 << n) - 1) ^ (poly if t else 0)
    c ^= (1 << n) - 1; return [c >> i & 1 for i in range(n - 1, -1, -1)]
lsb = lambda v, n: [v >> i & 1 for i in range(n)]
def usb_token(pid, addr, ep): d = lsb(addr, 7) + lsb(ep, 4); return lsb(pid | (~pid & 15) << 4, 8) + d + usb_crc(d, 5, 5)
def usb_data(pid, data): d = [x for v in data for x in lsb(v, 8)]; return lsb(pid | (~pid & 15) << 4, 8) + d + usb_crc(d, 16, 0x8005)
def usb_lines(bits, n):
    """packet bits -> n bytes for D+, n bytes for D-: sync, stuffing, NRZI, end of packet, idle"""
    o = []; ones = 0
    for x in [0] * 7 + [1] + list(bits):
        o.append(x); ones = ones + 1 if x else 0
        if ones == 6: o.append(0); ones = 0
    lv = 0; dp = []; dm = []                                      # low speed: idle J = D- high
    for x in o: lv ^= 1 - x; dp.append(lv); dm.append(1 - lv)
    dp += [0, 0]; dm += [0, 0]; k = 8 * n - len(dp); assert k >= 1; return pack(dp + [0] * k), pack(dm + [1] * k)
# ================ 2. decide on the answer: SD card command line. Pins 0 CLK, 1 CMD
def sd_crc7(d):
    c = 0
    for v in d:
        for i in range(7, -1, -1): t = (c >> 6 & 1) ^ (v >> i & 1); c = (c << 1 & 127) ^ (9 if t else 0)
    return c << 1 | 1
def sd_token(first, arg): d = [first] + list(arg.to_bytes(4, 'big')); return d + [sd_crc7(d)]
def sd_command(b, H):
    """Send 6 bytes, keep the clock running until the card pulls CMD low, then read its 6 bytes, then 8 idle clocks."""
    lo = [setp(1, 1, tag=CLOCK), wdl(H), setp(1, 0)]; p = [setp(3, 2), setp(2, 2, 1), 's']
    for i in range(6): p += [pull(), ldx(8), f'o{i}', out(1, 1, tag=DATA), wdl(H)] + lo + [djnz(f'o{i}')]
    p += [setp(2, 0, 1), ldx(8), 'w', wdl(H), jpin(1, 0, 'g')] + lo + [jmp('w')]        # 'g' is inside the first read loop: the start bit found here is its first bit
    for i in range(6): p += ([ldx(8)] if i else []) + [f'i{i}', wdl(H)] + ([] if i else ['g']) + [inp(1, 1)] + lo + [djnz(f'i{i}'), push()]
    return prog(b, p + [setp(2, 2, 1), ldx(8), 'e', wdl(H)] + lo + [djnz('e'), jmp('s')])
# ================ 3. handshake on a shared wire: HDMI-CEC. Pin 0 line (open drain), pin 1 marker, read back by JPIN
def cec(b, clk):
    """Send 0xFF for a start bit, or 0x00 and then 5 bits (highest first). Each group of 5 is returned as read from the wire. A CEC block is 10 bits: byte, end flag, acknowledge."""
    ms = lambda x: round(clk * x / 1000)
    def far(n, l): q = -(-n // 4000); return [ldx(q), l, wdl(n // q), djnz(l)]          # long wait with X
    return prog(b, [setp(3, 0), 's', pull(), out(1), wdl(16), jpin(1, 1, 'k'), pull(), ldx(5), 'l', setp(1, 1, 1, CLOCK)] + wait(ms(.6)) + [out(0, 1, 1, DATA)] + wait(ms(.45)) + [inp(0, 1)] + wait(ms(.45)) +
                [setp(1, 0, 1)] + wait(ms(.9)) + [djnz('l'), push(), jmp('s'), 'k', setp(1, 1, 1)] + far(ms(3.7), 'x') + [setp(1, 0, 1)] + far(ms(.8), 'y') + [jmp('s')])
def cec_send(data):
    o = [255]
    for i, v in enumerate(data): w = v << 2 | (i == len(data) - 1) << 1 | 1; o += [0, w >> 5 << 3, 0, (w & 31) << 3]
    return o
def cec_reply(r): w = [(r[i] & 31) << 5 | r[i + 1] & 31 for i in range(0, len(r), 2)]; return [x >> 2 for x in w], [x >> 1 & 1 for x in w], [1 - (x & 1) for x in w]     # bytes, end flags, acknowledged
# ================ 4. the data picks the wire: Wiegand card reader. Pins 0 D0, 1 D1, 2 the bit, read back by JPIN
def wiegand(b, clk):
    """Each byte carries 2 bits (highest first). A 0 is a 50 us low pulse on D0, a 1 on D1, one bit every 2 ms."""
    us = lambda x: round(clk * x / 1e6)
    return prog(b, [setp(7, 3), 's', pull(), ldx(2), 'l', out(2, 1), wdl(16), jpin(2, 1, 'o'), setp(3, 2, tag=DATA), jmp('n'), 'o', setp(3, 1, tag=DATA), NOP, 'n'] + wait(us(50)) + [NOP, setp(3, 3)] + wait(us(1950) - 16) + [djnz('l'), jmp('s')])
def wiegand26(site, card):
    v = lambda x: x & 1; d = [site >> i & 1 for i in range(7, -1, -1)] + [card >> i & 1 for i in range(15, -1, -1)]
    f = [v(sum(d[:12]))] + d + [1 ^ v(sum(d[12:]))]; return f, [f[i] << 7 | f[i + 1] << 6 for i in range(0, 26, 2)]
# ================ 5. poll a peripheral: NES game pad. Pins 0 latch, 1 clock, 2 data
def nes_pad(b, clk):
    """Send any byte. Reply: one byte, highest bit first: A B Select Start Up Down Left Right, 0 = pressed."""
    h = 4 * round(clk * 6e-6 / 4); return prog(b, [setp(3, 2), 's', pull(), setp(1, 1)] + wait(2 * h) + [setp(1, 0), ldx(8), 'l'] + wait(h) + [inp(2, 1), setp(2, 0, tag=CLOCK)] + wait(h) + [setp(2, 2), djnz('l'), push(), jmp('s')])
# ================ 6 to 10. one engine for ready-made line codes, 24 clocks per symbol or more
def line(b, B, idle=0):
    """Symbols on pin 0 without gaps, highest bit first."""
    assert B % 4 == 0 and B >= 24; return prog(b, [setp(1, idle), 's', pull(), ldx(7), 'l', out(0, 1, tag=DATA)] + wait(B) + [djnz('l'), out(0, 1, tag=DATA)] + wait(B - 8) + [jmp('s')])
def biphase(bits, lv=0):
    """two halves per bit: the level changes at every bit start, and once more in the middle of a 1"""
    o = []
    for x in bits: lv ^= 1; o.append(lv); lv ^= x; o.append(lv)
    return o
B5 = [0x1E, 0x09, 0x14, 0x15, 0x0A, 0x0B, 0x0E, 0x0F, 0x12, 0x13, 0x16, 0x17, 0x1A, 0x1B, 0x1C, 0x1D]
def usb_pd(kind, objects=(), msgid=0, source=1):
    """USB Power Delivery message as half bits at 600 kHz"""
    h = kind | 1 << 6 | source << 8 | msgid << 9 | len(objects) << 12 | (source << 5); d = h.to_bytes(2, 'little') + b''.join(x.to_bytes(4, 'little') for x in objects); d += zlib.crc32(d).to_bytes(4, 'little')
    b = [0, 1] * 32
    for s in [0x18, 0x18, 0x18, 0x11] + [B5[n] for v in d for n in (v & 15, v >> 4)] + [0x0D]: b += lsb(s, 5)
    o = biphase(b); return o + ([1 - o[-1], 0] if o[-1] == 0 else [0])
def pd_fixed(volts, amps): return round(volts * 20) << 10 | round(amps * 100)
def qi_packet(head, data):
    d = [head] + list(data); c = 0
    for v in d: c ^= v
    b = [1] * 14
    for v in d + [c]: b += [0] + lsb(v, 8) + [1 ^ sum(lsb(v, 8)) & 1, 1]
    return biphase(b)
def nfc_a(data, short=0):
    """ISO 14443A reader to card, modified Miller code, quarter bits: 0 = pause in the field"""
    b = [0] + (lsb(data[0], 7) if short else [x for v in data for x in lsb(v, 8) + [1 ^ sum(lsb(v, 8)) & 1]]) + [0]; o = []; last = 0
    for x in b: o += [1, 1, 0, 1] if x else [1] * 4 if last else [0, 1, 1, 1]; last = x
    return o + [1] * 12
def flexray(ident, cycle, data):
    def crc(bits, poly, n, c):
        for x in bits: t = (c >> n - 1 & 1) ^ x; c = (c << 1 & (1 << n) - 1) ^ (poly if t else 0)
        return c
    m = lambda v, n: [v >> i & 1 for i in range(n - 1, -1, -1)]
    s = [0, 0] + m(ident, 11) + m(len(data) // 2, 7); h = [0, 0, 1] + s + m(crc(s, 0x385, 11, 0x1A), 11) + m(cycle, 6) + [x for v in data for x in m(v, 8)]; h += m(crc(h, 0x5D6DCB, 24, 0xFEDCBA), 24)
    o = [0] * 8 + [1]
    for i in range(0, len(h), 8): o += [1, 0] + h[i:i + 8]
    return o + [0, 1] + [1] * 12
def em4100(tag):
    """125 kHz tag, 64 bits as half bits: 1 = high then low"""
    r = [[tag >> 36 - 4 * i >> 3 - j & 1 for j in range(4)] for i in range(10)]; b = [1] * 9
    for q in r: b += q + [sum(q) & 1]
    b += [sum(q[j] for q in r) & 1 for j in range(4)] + [0]; return [y for x in b for y in (x, 1 - x)]
