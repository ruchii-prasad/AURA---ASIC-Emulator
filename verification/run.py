#!/usr/bin/env python3
"""python3 verification/run.py [reference|pipeline|floors|external|all] [-k text]     default: reference and pipeline. Exit code 0 = all as expected."""
import argparse, json, os, pathlib, subprocess, sys
H = pathlib.Path(__file__).resolve().parent; R = H.parent; a = argparse.ArgumentParser(); a.add_argument("what", nargs="?", default="default", choices=["default", "reference", "pipeline", "floors", "external", "all"]); a.add_argument("-k", default="", help="only pipeline entries whose name contains this text"); o = a.parse_args()
env = {**os.environ, "PYTHONPATH": str(H / "tests") + os.pathsep + os.environ.get("PYTHONPATH", ""), "ONLY": o.k, "EXT_TOOLS": os.environ.get("EXT_TOOLS", str(H / "ext"))}; on = lambda *k: o.what in k or o.what == "all"; bad = []
def sim(top, mod):
    print(f"== {mod}", flush=True); r = subprocess.run([sys.executable, "scripts/run.py", top, mod, "-s", "icarus", "-t", mod], cwd=R, env=env).returncode; r and bad.append(mod)
def table():
    f = R / "build/verification.json"
    if not f.exists(): return
    d = json.load(open(f)); c = lambda v, k: "-" if k not in v.get("checks", {}) else "yes" if v["checks"][k]["ok"] else "**no**"; L = ["| Protocol | Result | sigrok | Waveform | Second decoder | Timing limits | Reply | Broken variant rejected by |", "|" + "---|" * 8]
    for n, v in d.items():
        m = [x for k, x in v.get("checks", {}).items() if k.startswith("limit ")]; L.append(f"| {n} | {v['result']} | {c(v, 'sigrok')} | {c(v, 'waveform')} | {c(v, 'second_decoder')} | {'-' if not m else 'yes' if all(x['ok'] for x in m) else '**no**'} | {c(v, 'reply')} | {', '.join(v.get('broken_rejected_by', [])) or '**nobody**'} |")
    L += [""] + [f"- **{n}:** {v.get('error') or v['known'] or ''} {'; '.join(k + ': ' + x['why'] for k, x in v.get('checks', {}).items() if x.get('why'))}".rstrip() for n, v in d.items() if v['result'] != 'PASS']
    L += ["", f"{sum(v['result'] == 'PASS' for v in d.values())} pass, {sum(v['result'] == 'KNOWN FAIL' for v in d.values())} known failures, {sum(v['result'] in ('FAIL', 'UNEXPECTED PASS') for v in d.values())} unexpected."]
    t = "\n".join(L) + "\n"; (R / "build/verification.md").write_text(t); print(t)
if on("default", "reference"): subprocess.run([sys.executable, str(H / "tests/test_reference.py")]).returncode and bad.append("reference")
if on("default", "pipeline"): (R / "build/verification.json").unlink(missing_ok=True); sim("core", "v_pipeline"); table()
if on("floors"): sim("core", "v_floors"); sim("chip", "v_floors_chip")
if on("external"): sim("core", "v_external")
print("NOT AS EXPECTED: " + ", ".join(bad) if bad else "All as expected."); sys.exit(bool(bad))
