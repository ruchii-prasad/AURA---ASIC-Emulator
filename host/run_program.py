#!/usr/bin/env python3
"""Load protocol programs into AURA and send text with them. The FPGA is not rebuilt, only the program changes.
  run_program.py PORT uart HELLO        one protocol
  run_program.py PORT spi HELLO
  run_program.py PORT ps2 hello         keyboard scan codes, letters a-z only
  run_program.py PORT all hello         all three at the same time, on three threads
No wires. AURA reads its own pins while it sends, so this shows that the program runs. It does not show that another device understands it."""
import sys
import aura_frames as F
from aura_asm import *
CLK = 27e6
# ---- the programs. b = start address (128 x thread). Thread pins 0-3 are connected to pads in PADS below.
def uart_echo(b, B):
    """UART send, 8N1, on pin 0. Samples the pin in the middle of every bit."""
    h = B // 2
    return prog(b, [setp(1, 1), 's', pull(), setp(1, 0), ldx(8), wdl(h),              # start bit
        'l', wdl(B - h), out(0), wdl(h), inp(0), djnz('l'),                           # 8 data bits, lowest first
        wdl(B - h), setp(1, 1), wdl(B), push(), jmp('s')])                            # stop bit, then report
def spi_echo(b, H):
    """SPI controller, mode 0. Pins 0 = SCK, 1 = MOSI, 3 = CS. Samples MOSI at every rising clock."""
    return prog(b, [setp(1, 0), setp(8, 8), 's', pull(), setp(8, 0), wdl(H), ldx(8),
        'l', out(1, 1), wdl(H), setp(1, 1), inp(1, 1), wdl(H), setp(1, 0), djnz('l'), # highest bit first
        wdl(H), setp(8, 8), wdl(2 * H), push(), jmp('s')])
def ps2_echo(b, Q):
    """PS/2 keyboard. Pins 0 = CLOCK, 1 = DATA. Send two bytes: the code, then parity + 2 x stop bit. Data is sampled after every falling clock."""
    low = [wdl(Q), setp(1, 0), wdl(Q)]; high = [wdl(Q), setp(1, 1), wdl(Q)]
    return prog(b, [setp(3, 3), 's', pull(), setp(2, 0)] + low + high +               # start bit
        [ldx(8), 'l', out(1)] + low + [inp(1)] + high + [djnz('l'), push(),           # 8 data bits, lowest first
         pull(), ldx(2), 'p', out(1)] + low + [inp(1)] + high + [djnz('p'), push(), setp(2, 2)] + wait(4 * Q) + [jmp('s')])
# ---- what the PC does
KEYS = dict(zip("abcdefghijklmnopqrstuvwxyz", bytes.fromhex("1c3221232 42b34334 33b424b3a31444d152d1b2c3c2a1d22351a".replace(" ", ""))))
def codes(name, ch):
    if name != "ps2": return [ord(ch)]
    k = KEYS[ch.lower()]; return [k, (bin(k).count("1") + 1) % 2 | 2]                 # odd parity
def answer(name, r): return r if name != "ps2" else [r[0], r[1] >> 6]                 # the last 2 bits sit at the top of the second byte
ALL = {  # name: (thread, program, {thread pin: pad})
    "uart": (0, lambda b: uart_echo(b, round(CLK / 115200)), {0: "uio4"}),
    "spi": (1, lambda b: spi_echo(b, 40), {0: "uio5", 1: "uio6", 3: "uo1"}),
    "ps2": (2, lambda b: ps2_echo(b, round(CLK / 12500 / 4)), {0: "uio7", 1: "uio3"})}
def play(names, text):
    from bench import load, take
    words, pads = {}, {}
    for n in names:
        t, p, pins = ALL[n]; words.update(p(128 * t)); pads.update({(t, k): v for k, v in pins.items()})
    yield from load(words, pads, tuple(v for v in pads.values() if v.startswith("uio"))); out = []
    for ch in text:
        for n in names: yield F.send(ALL[n][0], codes(n, ch))                         # all start before any answer is read
        for n in names:
            want = codes(n, ch); got = answer(n, (yield from take(ALL[n][0], len(want)))); out.append((n, ch, want, got))
    return out
def main():
    if len(sys.argv) != 4 or sys.argv[2] not in (*ALL, "all"): sys.exit(__doc__)
    names = list(ALL) if sys.argv[2] == "all" else [sys.argv[2]]; text = sys.argv[3]
    if "ps2" in names and not all(c.lower() in KEYS for c in text): sys.exit("PS/2: use the letters a-z only, without spaces")
    if not text.isascii(): sys.exit("Use plain English letters and signs")
    from board import Board
    bad = 0
    for n, ch, want, got in Board(sys.argv[1]).run(play(names, text)):
        ok = got == want; bad += not ok; print("OK  " if ok else "BAD ", f"{n:5}{ch!r}  sent", " ".join(f"{x:02x}" for x in want), " pins showed", " ".join(f"{x:02x}" for x in got))
    print("All correct." if not bad else f"{bad} wrong.")
if __name__ == "__main__": main()
