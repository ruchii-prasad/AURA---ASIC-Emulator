#!/usr/bin/env python3
"""Board test of the V2 shift engines. AURA times its own pads, so the results are exact clock counts that simulation predicts.
  bench_xfer.py PORT --bitstream fpga/build/aura.fs --out v2.json          no wires needed
  bench_xfer.py PORT --wire --bitstream fpga/build/aura.fs --out v2w.json  one jumper: uo2 (FPGA pin 53) to ui1 (FPGA pin 34)
Nothing else on uio4 to uio7 (FPGA pins 29 to 32). Every line must say PASS."""
import argparse, hashlib, json, random, sys, time
from bench import load, take, B
from aura_asm import *
from protocols3 import spi_fast
import aura_frames as F
def version(rep):
    """XFER and XRD do nothing on the frozen design, so its answer is 0. An engine with no input pad connected reads ones."""
    yield from load(prog(0, ['s', pull(), xfer(0, 1), xrd(), push(), jmp('s')]), {}); yield F.send(0, [0]); r = yield from take(0, 1, 50); return r, r == [255]
def widths(rep):
    """One thread starts a byte and times a pulse of it on the same pad. Plain data: 4 bits high. Clock: one half bit high, measured from 4 clocks up."""
    o = {}
    for name, pin, mk, want in (("data", 1, lambda c: [ldo(0x78), clr(RISE + 1), clr(FALL + 1), xfer(0, c)], lambda c: 4 * c), ("clock", 0, lambda c: [clr(RISE), clr(FALL), xfer(2, c, 1)], lambda c: c)):
        for c in range(1 if pin else 4, 17):
            for k in range(4):
                p = prog(B[k], [setp(3, 0), 's', pull(), wdl(40)] + mk(c) + [wev(RISE + pin), wev(FALL + pin, 1), push()] + [xrd(), jmp('s')]); yield from load(p, {(k, pin): f"uio{4 + k}"}, (f"uio{4 + k}",)); v = set()
                for _ in range(rep): yield F.send(k, [0]); v |= set((yield from take(k, 1)))
                if v != {want(c)}: o[f"{name} thread {k} clocks {c}"] = sorted(v)
    return o or "all exact", not o
def four_senders(rep):
    """All four engines send at once, 16 clocks per bit. Each program samples its own pad in the middle of every bit."""
    p = {}; pads = {(k, 1): f"uio{4 + k}" for k in range(4)}; r = random.Random(1); bad = n = 0
    for k in range(4): p.update(prog(B[k], ['s', pull(), xfer(0, 16), wdl(4), ldx(8), 'l', wdl(16), inp(1, 1), djnz('l'), push(), jmp('s')]))
    yield from load(p, pads, tuple(pads.values()))
    for _ in range(5 * rep):
        d = [[r.randrange(256) for _ in range(4)] for _ in B]
        for k in range(4): yield F.send(k, d[k])
        for k in range(4): bad += (yield from take(k, 4)) != d[k]; n += 4
    return dict(bytes=n, wrong_groups=bad), bad == 0
def spi_loop(rep):
    """Needs the wire. Data out to data in, all four SPI modes, half bits of 1 to 16 clocks: 13.5 MHz down to 0.84 MHz at 27 MHz."""
    o = {}; r = random.Random(2)
    for m in range(4):
        for h in (1, 2, 3, 4, 8, 16):
            yield from load(spi_fast(B[2], h, 4, m), {(2, 0): "uo1", (2, 1): "uo2", (2, 2): "ui1", (2, 3): "uo3"}); bad = 0
            for _ in range(rep): d = [r.randrange(256) for _ in range(4)]; yield F.send(2, d); bad += (yield from take(2, 4)) != d
            o[f"mode {m} half {h}"] = bad
    return o, not any(o.values())
TESTS, WIRE = [version, widths, four_senders], [spi_loop]
def main():
    from board import Board
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); a.add_argument("port"); a.add_argument("--wire", action="store_true"); a.add_argument("--bitstream", required=True); a.add_argument("--out", required=True); a.add_argument("--repeat", type=int, default=10); o = a.parse_args()
    b = Board(o.port); R = {}; good = True
    for t in TESTS + (WIRE if o.wire else []):
        v, ok = b.run(t(o.repeat)); R[t.__name__] = dict(result=v, passed=ok); good &= ok; print("PASS" if ok else "FAIL", t.__name__, str(v)[:300], flush=True)
        if t is version and not ok: print("This is not a V2 bitstream. Load the one built from branch aura-v2."); break
    json.dump(dict(bitstream_sha256=hashlib.sha256(open(o.bitstream, "rb").read()).hexdigest(), time=time.strftime("%Y-%m-%d %H:%M:%S"), wire=o.wire, repeat=o.repeat, results=R), open(o.out, "w"), indent=1); print("saved", o.out); sys.exit(not good)
if __name__ == "__main__": main()
