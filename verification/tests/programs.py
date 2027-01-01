"""Programs and frame builders used only by this folder. Nothing here is part of host/."""
from protocols2 import *
def halves(bits, one): return [h for x in bits for h in (one if x else one[::-1])]
msb = lambda v, n: [v >> i & 1 for i in range(n - 1, -1, -1)]
def txk(b,B,idle=1):
    """gapless B clocks per bit (multiple of 4, 8 to 24), unrolled with free slots only"""
    f=B//4-1; p=[setp(1,idle),pull(),jmp('q'),'p',out(0,1)]+[pull()]+[NOP]*(f-1)+['q']
    for i in range(6): p+=[out(0,1)]+[NOP]*f
    return prog(b,p+[out(0,1)]+[NOP]*(f-1)+[jmp('p')])
# ---- new programs (firmware only)
def servo_n(b, clk, n):
    """hobby servo PWM: pulse 1000 us + 4 us x n, period 20 ms, one pulse per byte sent. 8 clocks are taken off for PULL and JMP"""
    us = clk / 1e6
    return prog(b, [setp(1, 0), 's', pull(), setp(1, 1)] + wait(round((1000 + 4 * n) * us)) + [setp(1, 0)] + wait(round((19000 - 4 * n) * us) - 8) + [jmp('s')])
def microwire(b, H, nout, nin):
    """pins 0 SK, 1 DI, 2 DO, 3 CS (active high). Sends nout bytes, then reads nin bytes, sampling at the falling clock"""
    p = [setp(11, 0), 's', pull(), setp(10, 10), wdl(H), setp(1, 1, tag=CLOCK), wdl(H), setp(1, 0)]      # start bit made here
    for i in range(nout): p += ([pull()] if i else []) + [ldx(8), f'o{i}', out(1, 1, tag=DATA), wdl(H), setp(1, 1, tag=CLOCK), wdl(H), setp(1, 0), djnz(f'o{i}')]
    p += [setp(2, 0)]
    for i in range(nin): p += [ldx(8), f'i{i}', wdl(H), setp(1, 1, tag=CLOCK), wdl(H), inp(2, 1), setp(1, 0), djnz(f'i{i}'), push()]
    return prog(b, p + [wdl(H), setp(8, 0), wdl(2 * H), jmp('s')])
def tdm(b, H, nbytes):
    """pins 0 BCLK, 1 FSYNC, 2 data. FSYNC is high for the one bit before the first data bit (one-bit delay, as in DSP mode A)"""
    bit = [out(2, 1, tag=DATA), wdl(H), setp(1, 1, tag=CLOCK), wdl(H)]
    p = [setp(7, 2), wdl(H), setp(1, 1), wdl(H), setp(3, 0), 's']
    for i in range(nbytes):
        last = i == nbytes - 1
        p += [pull(), ldx(7), f'l{i}'] + bit + [setp(1, 0), djnz(f'l{i}')] + ([setp(2, 2)] if last else []) + bit + [setp(3, 0)]
    return prog(b, p + [jmp('s')])
# ---- frame builders
def rc5(addr, cmd, t=0): return halves([1, 1, t] + msb(addr, 5) + msb(cmd, 6), [1, 0])              # IR detector output, active low: 1 = high then low
def rc6(addr, cmd): 
    o = [1] * 6 + [0] * 2                                                                            # leader: 6 + 2 units of 444 us
    for i, x in enumerate([1, 0, 0, 0, 0] + msb(addr, 8) + msb(cmd, 8)): o += [x] * (2 if i == 4 else 1) + [1 - x] * (2 if i == 4 else 1)
    return o
def dsi(level): return [x for v in [1] + msb(level, 8) for x in ((0, 1) if v else (1, 0))]
def crc_modbus(d):
    c = 0xFFFF
    for v in d:
        c ^= v
        for _ in range(8): c = c >> 1 ^ (0xA001 if c & 1 else 0)
    return [c & 255, c >> 8]
# copied from host/protocols3.py on branch aura-v2
def spdif(samples, lv=0):
    """24-bit stereo pairs -> biphase mark half bits, with the Z, Y and X preambles. Channel status and user bits are 0."""
    o = []; P = {'Z': [1, 1, 1, 0, 1, 0, 0, 0], 'X': [1, 1, 1, 0, 0, 0, 1, 0], 'Y': [1, 1, 1, 0, 0, 1, 0, 0]}
    for i, pair in enumerate(samples):
        for ch, v in enumerate(pair):
            o += [x ^ lv for x in P['Y' if ch else 'X' if i % 192 else 'Z']]; lv = o[-1]; d = lsb(v, 24) + [0, 0, 0]; d += [sum(d) & 1]
            for x in d: lv ^= 1; o.append(lv); lv ^= x; o.append(lv)
    return o
