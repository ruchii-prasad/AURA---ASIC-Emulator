"""Record pins in simulation and let sigrok's own protocol decoders read them. Needs sigrok-cli (0.7 or later)."""
import subprocess, pathlib, os
class Record:
    """pins: list of functions bench -> 0/1. One byte per clock, channel k = pins[k]."""
    def __init__(s, *pins): s.pins = pins; s.d = bytearray()
    def __call__(s, b): s.d.append(sum((f(b) & 1) << k for k, f in enumerate(s.pins)))
def po(i): return lambda b: b.po >> i & 1
def decode(rec, name, clk, dec, ann=None):
    """dec: e.g. 'ps2:clk=0:data=1'. Returns the annotation lines."""
    p = pathlib.Path("build/sigrok"); p.mkdir(parents=True, exist_ok=True); f = p / f"{name}.bin"; f.write_bytes(bytes(rec.d))
    c = ["sigrok-cli", "-i", str(f), "-I", f"binary:numchannels=8:samplerate={int(clk)}", "-P", dec] + (["-A", ann] if ann else [])
    env = {k: v for k, v in os.environ.items() if not k.startswith(("PYTHON", "LD_", "COCOTB", "VIRTUAL"))}
    r = subprocess.run(c, capture_output=True, text=True, env=env); (p / f"{name}.txt").write_text(r.stdout + r.stderr)
    assert r.returncode == 0 and "rror" not in r.stderr, r.stderr[-500:]
    return r.stdout.splitlines()
