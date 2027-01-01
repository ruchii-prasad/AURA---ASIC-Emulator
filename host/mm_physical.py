"""AURA Margin Map, physical side: edge positions read from a logic analyser recording. Nothing in here knows what AURA was told to do until the very last
step, where the measured shift is set beside the injected delay. The instrument sees its own switching level, not the one of the device under test."""
import math, re, zipfile

class Trace:
    """Digital recording. channels: name -> bit number."""
    def __init__(s, data, rate, channels, source=""): s.d = bytes(data); s.rate = float(rate); s.ch = channels; s.source = source
    @classmethod
    def sigrok(cls, path, channels):
        z = zipfile.ZipFile(path); m = z.read("metadata").decode(); r = re.search(r"samplerate=([\d.]+) *(\w?)Hz", m); unit = int((re.search(r"unitsize=(\d+)", m) or [0, 1])[1])
        names = sorted((n for n in z.namelist() if n.startswith("logic-1")), key=lambda n: [int(x) for x in re.findall(r"\d+", n)])
        return cls(b"".join(z.read(n) for n in names)[::unit], float(r[1]) * {"": 1, "k": 1e3, "M": 1e6, "G": 1e9}[r[2]], channels, str(path))
    def edges(s, name):
        """[(sample, new level)] of one channel"""
        b = s.ch[name]; t = s.d.translate(bytes(v >> b & 1 for v in range(256))); o = [(m.start() + 1, 1) for m in re.finditer(b"(?=\0\1)", t)] + [(m.start() + 1, 0) for m in re.finditer(b"(?=\1\0)", t)]
        return sorted(o)
    def _level(s, name, i): return s.d[i] >> s.ch[name] & 1

    def i2c(s, first, last):
        """Host bits of every complete transaction: bytes of 9 clocks after a start (`first`), then a repeated start and `last` bits. -> edge -> [setup in samples]
        Both lines in one sample: data counts as first when the clock rises. Dropping such readings would make short setups look longer than they are."""
        ev = sorted([(t, "C", v) for t, v in s.edges("SCL")] + [(t, "D", v) for t, v in s.edges("SDA")], key=lambda e: (e[0], {("C", 0): 0, ("C", 1): 2}.get(e[1:], 1))); out = {}; scl = s._level("SCL", 0); want = [sum(first), last]; seg = None; got = {}
        for t, k, v in ev:
            if k == "D" and scl:
                if v == 0:                                        # start
                    if seg is None: seg, n, got = 0, 0, {}
                    elif seg == 0 and n == want[0] + 1: seg, n = 1, 0
                    else: seg, n, got = 0, 0, {}
                else: seg = None                                  # stop
                change = None
            elif k == "D": change = t                             # the last change before the clock rises counts
            else:
                scl = v
                if v and seg is not None:
                    n += 1; idx = None
                    if seg == 0 and n <= want[0] and n % 9: idx = (n - 1) // 9 * 8 + (n - 1) % 9
                    if seg == 1 and n <= want[1]: idx = len(first) * 8 + n - 1
                    if idx is not None and change is not None: got[idx] = t - change
                    if seg == 1 and n == want[1]:
                        for i, x in got.items(): out.setdefault(i, []).append(x)
                elif not v: change = None
        return out

    def spi(s, bits):
        """Mode 0: the first `bits` data bits after the select line falls. -> edge -> [setup in samples]"""
        ev = sorted([(t, "S", v) for t, v in s.edges("CS")] + [(t, "D", v) for t, v in s.edges("MOSI")] + [(t, "C", v) for t, v in s.edges("SCK")]); out = {}; on = False
        for t, k, v in ev:
            if k == "S": on, n, change = not v, 0, None
            elif not on: continue
            elif k == "D": change = t
            elif v:
                if n < bits and change is not None: out.setdefault(n, []).append(t - change)
                n += 1
            else: change = None
        return out

def stats(x):
    m = sum(x) / len(x); sd = math.sqrt(sum((v - m) ** 2 for v in x) / (len(x) - 1)) if len(x) > 1 else 0.0; return m, sd

def shift(reference, delayed, edge, injected_clocks, clk_hz, rate, instrument, files=None):
    """Measured movement of one edge, beside what was injected. Both recordings must come from the same set-up."""
    if edge not in reference or edge not in delayed: raise ValueError(f"edge {edge} is not in both recordings. Check the channels, and that the device was being read")
    ns = 1e9 / rate; a, sa = stats(reference[edge]); b, sb = stats(delayed[edge]); m = (a - b) * ns; inj = injected_clocks * 1e9 / clk_hz
    err = ns * math.sqrt(max(sa, .29) ** 2 / len(reference[edge]) + max(sb, .29) ** 2 / len(delayed[edge]))
    others = [(stats(reference[e])[0] - stats(delayed[e])[0]) * ns for e in reference if e != edge and e in delayed]
    return dict(edge=edge, injected_clocks=injected_clocks, injected_ns=round(inj, 2), measured_shift_ns=round(m, 2), standard_error_ns=round(err, 2), setup_before_ns=round(a * ns, 1),
                setup_after_ns=round(b * ns, 1), readings=[len(reference[edge]), len(delayed[edge])], largest_shift_of_other_edges_ns=round(max(map(abs, others), default=0), 2),
                sample_ns=round(ns, 2), agrees=abs(m - inj) <= ns and max(map(abs, others), default=0) <= ns, rule="within one sample, and no other edge moves by more than one sample", instrument=instrument, recordings=files or [])

def sequence(reference, first, second, delays, edges, clk_hz, rate):
    """One seed recorded twice: every edge has its own delay at the same time. -> per edge the injected and the two measured movements."""
    ns = 1e9 / rate; out = []
    for e in edges:
        m = [(stats(reference[e])[0] - stats(r[e])[0]) * ns if e in reference and e in r else None for r in (first, second)]; inj = delays[e] * 1e9 / clk_hz
        out.append(dict(edge=e, injected_clocks=delays[e], injected_ns=round(inj, 2), measured_ns=[None if x is None else round(x, 2) for x in m], agrees=all(x is not None and abs(x - inj) <= ns for x in m)))
    return out
