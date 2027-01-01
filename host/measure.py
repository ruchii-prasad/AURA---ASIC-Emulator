"""Timing from sigrok recordings.  measure.py spi spi.sr    or    measure.py delay delay.sr"""
import sys, zipfile, re
from collections import Counter
z = zipfile.ZipFile(sys.argv[2]); rate = re.search(r"samplerate=([\d.]+) *(\w*)Hz", z.read("metadata").decode()); f = float(rate[1]) * {"": 1, "k": 1e3, "M": 1e6}[rate[2]]
names = sorted((n for n in z.namelist() if n.startswith("logic-1")), key=lambda n: [int(x) for x in re.findall(r"\d+", n)]); d = b"".join(z.read(n) for n in names)
def rises(bit): m = bytes((v >> bit) & 1 for v in range(256)); t = d.translate(m); return [x.start() + 1 for x in re.finditer(b"\x00\x01", t)]
clk = 1e9 / 3.375e6; print(f"{len(d)} samples at {f/1e6:g} MHz, one sample = {1e9/f:.1f} ns")
if sys.argv[1] == "spi":
    r = rises(0); g = [y - x for x, y in zip(r, r[1:]) if y - x < 20]; w = Counter(g); a = sum(g) / len(g) * 1e9 / f
    print("clock period within a byte, samples: count", dict(w)); print(f"average {a:.2f} ns, expected {2*clk:.2f} ns, {len(g)} periods")
else:
    a, b = rises(0), rises(2); c = Counter(); j = 0
    for x in a:
        while j < len(b) and b[j] <= x: j += 1
        if j < len(b) and b[j] - x < 400: c[b[j] - x] += 1
    for k, n in sorted(c.items()): print(f"{k/f*1e6:.3f} us = {k/f*1e9/clk:.2f} AURA clocks, seen {n} times")
    print("expected: 4 clocks (1.185 us) and 28 clocks (8.296 us)")
