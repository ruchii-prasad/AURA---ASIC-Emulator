"""Protocol programs, second set. Each function returns a program; the encoders below it run on the computer.
Thread pins 0-3. clk = AURA clock in Hz. Every program is checked by tb/test_protocols.py with sigrok's decoders, which this project did not write."""
from aura_asm import *
def fit4(clk, rate):
    """Clocks per bit, rounded to a multiple of 4. PULL restarts the deadline in a slot, so only multiples of 4 join two bytes without a step."""
    return max(16, 4 * round(clk / rate / 4))
def stream(b, B, msb=1, echo=1):
    """Endless bit stream on pin 0, B clocks per bit, no gap between bytes while the queue has data. B must be a multiple of 4.
    echo: pin 1 is sampled in the middle of every bit and each byte is returned. Bits carry the DATA tag, so the overlay can move them."""
    assert B % 4 == 0 and B >= 32; h = B // 2 // 4 * 4
    bit = [out(0, msb, tag=DATA), wdl(h), inp(1, msb)]
    return prog(b, [setp(1, 1), 's', pull(), ldx(7), 'l'] + bit + [wdl(B - h), djnz('l')] + bit +
                ([push(), wdl(B - h - 8), jmp('s')] if echo else [wdl(B - h - 8), jmp('s')]))
def pack(bits, fill=1):
    """bits -> bytes, first bit highest"""
    bits = list(bits); bits += [fill] * (-len(bits) % 8); return [int("".join(map(str, bits[i:i + 8])), 2) for i in range(0, len(bits), 8)]
# ---- CAN 2.0A: the computer adds CRC and stuff bits, AURA times the bits and samples the bus
def can_frame(ident, data):
    f = [0] + [ident >> i & 1 for i in range(10, -1, -1)] + [0, 0, 0] + [len(data) >> i & 1 for i in range(3, -1, -1)] + [x >> i & 1 for x in data for i in range(7, -1, -1)]
    c = 0
    for x in f: c = (c << 1 ^ (0x4599 if (c >> 14 & 1) ^ x else 0)) & 0x7fff
    f += [c >> i & 1 for i in range(14, -1, -1)]; o = []; run = 0
    for x in f:
        run = run + 1 if o and o[-1] == x else 1; o.append(x)
        if run == 5: o.append(1 - x); run = 1
    return o + [1, 1, 1] + [1] * 7 + [1] * 3                      # CRC delimiter, ACK slot, ACK delimiter, end of frame, idle
# ---- infrared, NEC: one byte per 562.5 us unit, 0xFF = 38 kHz carrier, 0 = dark. Pin 0 = LED, pin 1 = the unit's value, read back by JPIN
def ir_unit(b, clk):
    U = 4 * round(clk * 562.5e-6 / 4); H = round(clk / 38000 / 2); w = 16; n = min(21, (U - w - 8) // (2 * H))
    return prog(b, [setp(3, 0), 's', pull(), out(1), wdl(w), jpin(1, 1, 'm')] + wait(U - w - 8) + [jmp('s'),
                'm', ldx(n), 'c', setp(1, 1), wdl(H), setp(1, 0), wdl(H), djnz('c')] + wait(U - w - 2 * H * n - 8) + [jmp('s')])
def nec_units(addr, cmd):
    o = [1] * 16 + [0] * 8
    for x in (addr, addr ^ 255, cmd, cmd ^ 255):
        for i in range(8): o += [1] + [0] * (3 if x >> i & 1 else 1)
    return [255 * u for u in o + [1] + [0] * 4]
NOP = setp(0, 0)                                                  # a pin write with an empty mask: uses one slot, does nothing
# ---- JTAG: walk the test port with 16 TMS bits, then read 32 data bits. Pins 0 TCK, 1 TMS, 2 TDI, 3 TDO
JTAG_TO_ID = [0xFF, 0x2F]                                         # lowest bit first: 12 ones (reset), then 0 1 0 0 = idle, select, capture, shift
def jtag_id(b, H):
    """Send JTAG_TO_ID. Reply: 4 bytes, lowest first. A chip with an identity register returns it, bit 0 is always 1."""
    clk = [wdl(H), setp(1, 1, tag=CLOCK), wdl(H), setp(1, 0)]; rd = [wdl(H), inp(3), setp(1, 1, tag=CLOCK), wdl(H), setp(1, 0)]
    p = [setp(15, 6), 's']
    for k in 'ab': p += [pull(), ldx(8), k, out(1, tag=DATA)] + clk + [djnz(k)]
    for k in 'cde': p += [ldx(8), k] + rd + [djnz(k), push()]
    p += [ldx(7), 'f'] + rd + [djnz('f'), setp(2, 2)] + rd + [push()] + clk + [setp(2, 0)] + clk       # last bit leaves the shift state, then update and idle
    return prog(b, p + [setp(2, 2), jmp('s')])
# ---- MDIO, clause 22: management port of Ethernet chips. Pins 0 MDC, 1 MDIO
def mdio_head(phy, reg, read=1): v = (1 << 14 | (2 if read else 1) << 12 | phy << 7 | reg << 2 | 2) & 0xffff; return [v >> 8, v & 255]
def mdio(b, H, read=1):
    """Read: send mdio_head(phy, reg), reply 2 bytes. Write: send mdio_head(phy, reg, 0) and 2 data bytes."""
    clk = [wdl(H), setp(1, 1, tag=CLOCK), wdl(H), setp(1, 0)]
    def send(k, n): return [pull(), ldx(n), k, out(1, 1, tag=DATA)] + clk + [djnz(k)]
    def get(k): return [ldx(8), k, wdl(H), inp(1, 1), setp(1, 1, tag=CLOCK), wdl(H), setp(1, 0), djnz(k), push()]
    p = [setp(3, 2), 's', pull(), setp(2, 2, 1), ldx(32), 'p'] + clk + [djnz('p')] + send('a', 8)[1:]
    if read: p += send('b', 6) + [setp(2, 0, 1)] + clk + clk + get('c') + get('d')
    else: p += send('b', 8) + send('c', 8) + send('d', 8) + [setp(2, 0, 1)]
    return prog(b, p + [setp(2, 2), jmp('s')])
# ---- DHT22 / AM2302 sensor on one wire with a pull-up. Pin 0
def dht22(b, clk):
    """Send any byte. Reply: 5 bytes = humidity x10, temperature x10, checksum. Waits for ever if no sensor answers, so the computer needs a time limit."""
    us = clk / 1e6; p = [setp(1, 0), 's', pull(), setp(1, 1, 1)] + wait(round(1100 * us)) + [setp(1, 0, 1, CLOCK), clr(FALL), wev(FALL), clr(RISE), wev(RISE)]
    for k in 'abcde': p += [ldx(8), k, wev(RISE)] + wait(round(48 * us)) + [inp(0, 1), djnz(k), push()]
    return prog(b, p + [jmp('s')])
def dht22_value(r): t = (r[2] & 127) << 8 | r[3]; return (r[0] << 8 | r[1]) / 10, (-t if r[2] >> 7 else t) / 10, sum(r[:4]) & 255 == r[4]
# ---- serial line with break: one program for DMX512 and for LIN. Pin 0 line, pin 1 = marker, read back by JPIN
def serial_break(b, B, brk, mark, stop):
    """Send 0xFF for a break, or 0x00 and then a byte. brk, mark: break and pause after it, in clocks. stop: number of stop bits."""
    return prog(b, [setp(3, 1), 's', pull(), out(1), wdl(16), jpin(1, 1, 'k'), pull(), setp(1, 0), ldx(8), 'l'] + wait(B) + [out(0, tag=DATA), djnz('l')] + wait(B) +
                [setp(1, 1)] + wait(stop * B) + [jmp('s'), 'k', setp(1, 0)] + wait(brk + 4) + [setp(1, 1)] + wait(mark) + [jmp('s')])
def with_break(data): return [255] + [x for d in data for x in (0, d)]
def dmx512(b, clk): return serial_break(b, round(clk * 4e-6), round(clk * 100e-6), round(clk * 12e-6), 2)
def dmx_frame(channels): return with_break([0] + list(channels))
def lin(b, clk, baud=19200): B = round(clk / baud); return serial_break(b, B, 14 * B, 2 * B, 1)
def lin_id(i): x = lambda *k: sum(i >> j & 1 for j in k) & 1; return i | x(0, 1, 2, 4) << 6 | (1 ^ x(1, 3, 4, 5)) << 7
def lin_sum(i, data):
    s = lin_id(i)
    for d in data: s += d; s -= 255 * (s > 255)
    return 255 - s
def lin_frame(i, data=()): return with_break([0x55, lin_id(i)] + (list(data) + [lin_sum(i, data)] if data else []))
# ---- DALI forward frame. AURA makes the Manchester code itself: 1 = low then high, 0 = high then low. Pin 0 line, pin 1 = the bit, read back by JPIN
def dali(b, clk):
    """Send 2 bytes: address, command. The start bit and the two stop bits are added here."""
    T = 4 * round(clk / 2400 / 4)                                 # half a bit
    def half(k, one): return [jpin(1, 1, k + '1'), setp(1, 1 - one, tag=DATA), jmp(k + '0'), k + '1', setp(1, one, tag=DATA), NOP, k + '0']
    def bits(k): return ['x' + k, out(1, 1), wdl(16)] + half(k + 'p', 0) + wait(T) + half(k + 'q', 1) + wait(T - 24) + [djnz('r' + k)]
    # both ways into a bit reach its OUT in the same slot with the same T: through PULL and LDX, or through WDL 8 and one more slot
    return prog(b, [setp(3, 3), 's', pull(), wdl(16), NOP, setp(1, 0, tag=DATA)] + wait(T) + [NOP, setp(1, 1, tag=DATA)] + wait(T - 24) +
                [ldx(8), 'ra', wdl(8), NOP] + bits('a') + [pull(), ldx(8)] + bits('b') + [wdl(24), NOP, setp(1, 1)] + wait(4 * T) + [jmp('s'), 'rb', wdl(8), jmp('xb')])
# ---- I2S: 16-bit stereo, highest bit first, word select one bit early. Pins 0 SCK, 1 WS, 2 SD
def i2s(b, B):
    """Endless. Send left high, left low, right high, right low, and so on. B = clocks per bit, a multiple of 8, at least 40. If the queue runs empty the clock pauses."""
    assert B % 8 == 0 and B >= 40; H = B // 2; p = [setp(7, 2), wdl(H), setp(2, 0), wdl(H), setp(1, 1), wdl(H), 's', pull(), setp(1, 0)]
    for k, ws in (('a', None), ('b', 1), ('c', None), ('d', 0)):
        p += [ldx(7), k, out(2, 1, tag=DATA), wdl(H), setp(1, 1, tag=CLOCK), wdl(H), setp(1, 0), djnz(k), out(2, 1, tag=DATA)] + ([setp(2, 2 * ws)] if ws is not None else []) + [wdl(H), setp(1, 1, tag=CLOCK), wdl(H - 4 if k != 'd' else H - 8)]
        if k != 'd': p += [pull(), setp(1, 0)]
    return prog(b, p + [jmp('s')])
