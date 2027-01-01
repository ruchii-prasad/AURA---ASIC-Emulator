#!/usr/bin/env python3
"""Repeats a known V2 signal so that a logic analyser can confirm it. Use the 3.375 MHz build: one AURA clock is then 296.3 ns.
  analyser.py PORT spi       shift engine, SPI mode 0, 1 clock per half bit: SCK 1.6875 MHz, bytes A5 3C 0F 81
  analyser.py PORT delay     two edges from one program; the second one is moved by the overlay, 0 and 24 clocks in turn
Ctrl+C stops it."""
import sys, time
from bench import load, take
from aura_asm import *
from protocols3 import spi_fast
import aura_frames as F
DATA4 = [0xA5, 0x3C, 0x0F, 0x81]
def spi_setup(): yield from load(spi_fast(256, 1, 4), {(2, 0): "uo1", (2, 1): "uo2", (2, 2): "ui1", (2, 3): "uo3"})
def spi_once(): yield F.send(2, DATA4); return (yield from take(2, 4, 50))
def delay_setup():
    """uo4 is the reference, uo5 follows 4 clocks later plus the delay from the table"""
    yield from load(prog(0, [setp(3, 0), 's', pull(), wdl(40), setp(1, 1), setp(2, 2, tag=1), wdl(120), setp(3, 0), push(), jmp('s')]), {(0, 0): "uo4", (0, 1): "uo5"}, table=F.choose({1: 1}))
def delay_once(d): yield F.profile(1, d); yield F.send(0, [0]); return (yield from take(0, 1, 50))
def main():
    from board import Board
    if len(sys.argv) != 3 or sys.argv[2] not in ("spi", "delay"): sys.exit(__doc__)
    b = Board(sys.argv[1]); spi = sys.argv[2] == "spi"; b.run(spi_setup() if spi else delay_setup()); n = 0
    print("running, start the capture now. Ctrl+C stops", flush=True)
    try:
        while True:
            r = b.run(spi_once() if spi else delay_once(24 * (n & 1))); n += 1; time.sleep(.01)
            if not r: sys.exit("AURA stopped answering")
            if n == 1 and spi: print("read back:", " ".join(f"{x:02X}" for x in r), "(A5 3C 0F 81 with the wire from 53 to 34, FF or 00 without)", flush=True)
    except KeyboardInterrupt: print("\nstopped after", n, "repeats")
if __name__ == "__main__": main()
