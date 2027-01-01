"""V2 programs for the shift engine: signals with less than 24 clocks per symbol, which the frozen AURA cannot make. Checked by tb/test_xfer.py.
Engine pins: 1 data out, 0 clock or second wire, 2 data in. Bytes sent to `symbols` programs hold ready-made line levels, first one highest."""
import zlib
from protocols2 import *
# ---- SPI controller. h = clocks per half bit: 1 is 30 MHz at a 60 MHz clock. Pin 3 is the chip select
def spi_fast(b, h, n, mode=0, read=1):
    """n bytes per chip select. read=1: every byte is returned."""
    pol, pha = mode >> 1, mode & 1; x = xfer(2, h, var=pha); p = [setp(9, 8 | pol), 's', pull(), setp(8, 0), x]
    if read: p += [y for _ in range(n - 1) for y in (pull(), x, xrd(), push())] + [xrd(), push()]
    else: p += [y for _ in range(n - 1) for y in (pull(), x)] + wait(16 * h + 24)
    return prog(b, p + [setp(8, 8), jmp('s')])
def spi_stream(b, h): return prog(b, [setp(1, 0), 's', pull(), xfer(2, h), jmp('s')])
# ---- 10BASE-T transmitter. Pins 1 TD+, 0 TD-. Needs a line driver and a transformer outside the chip
def ethernet(data, src=b'\x02AURA1', dst=b'\xff' * 6, kind=0x88B5):
    f = dst + src + kind.to_bytes(2, 'big') + bytes(data); f += bytes(60 - len(f)); return f + zlib.crc32(f).to_bytes(4, 'little')
def tenbase_t(frame, live, half=3):
    """One program that sends a whole frame. Send: one byte of any value to start, then the bytes whose positions are in `live`. All other bytes sit in the program.
    Spans the memory of all four threads: start it in thread 0 and leave the others idle. half = clocks per half bit, 3 at 60 MHz."""
    d = [0x55] * 7 + [0xD5] + list(frame); m = xfer(3, half, msb=0); p = [setp(3, 0), 's', pull()]
    for i, v in enumerate(d): p += [pull() if i - 8 in live else ldo(v), m]
    return prog(0, p + [ldo(255), xfer(1, 16, 1), ldo(0), xfer(1, 16, 1, var=1), jmp('s')])      # end of frame: high for 16 clocks, then both wires low
# ---- USB full speed, sending. Pins 1 D+, 0 D-. 5 clocks per bit at 60 MHz
GATE = [clr(RISE + 3), wev(RISE + 3)]                            # wait for a rising edge on pin 3, so that the queue can be filled first
def usb_fs(b, n, tail=0, c=5, gate=0):
    """One packet of 8 n + tail line levels (D+), then end of packet: both wires low for 2 bits, then J for 1."""
    p = [setp(3, 2), 's'] + GATE * gate
    for i in range(n): p += [pull(), xfer(1, c)]
    if tail: p += [pull(), xfer(1, c, tail)]
    return prog(b, p + [ldo(0), xfer(1, c, 2, var=1), ldo(255), xfer(1, c, 1)] + wait(64) + [jmp('s')])
def usb_fs_lines(bits):
    """sync, bit stuffing, NRZI -> D+ levels. Full speed idles at J = D+ high"""
    o = []; ones = 0
    for x in [0] * 7 + [1] + list(bits):
        o.append(x); ones = ones + 1 if x else 0
        if ones == 6: o.append(0); ones = 0
    lv = 1; r = []
    for x in o: lv ^= 1 - x; r.append(lv)
    return r
# ---- ready-made symbols, 1 to 16 clocks each, no gaps while the queue has data: FlexRay at 10 Mbit/s (6 clocks), S/PDIF at 48 kHz (10 clocks at 61.44 MHz)
def symbols(b, c, idle=1, gate=0): return prog(b, [setp(2, 2 * idle)] + GATE * gate + ['s', pull(), xfer(0, c), jmp('s')])
def spdif(samples, lv=0):
    """24-bit stereo pairs -> biphase mark half bits, with the Z, Y and X preambles. Channel status and user bits are 0."""
    o = []; P = {'Z': [1, 1, 1, 0, 1, 0, 0, 0], 'X': [1, 1, 1, 0, 0, 0, 1, 0], 'Y': [1, 1, 1, 0, 0, 1, 0, 0]}
    for i, pair in enumerate(samples):
        for ch, v in enumerate(pair):
            o += [x ^ lv for x in P['Y' if ch else 'X' if i % 192 else 'Z']]; lv = o[-1]; d = lsb(v, 24) + [0, 0, 0]; d += [sum(d) & 1]
            for x in d: lv ^= 1; o.append(lv); lv ^= x; o.append(lv)
    return o
