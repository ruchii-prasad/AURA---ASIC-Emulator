#!/usr/bin/env python3
"""AURA Margin Map: how late may each signal edge be before a real device fails?

  marginmap.py map PORT --target i2c-eeprom --device "AT24C256 no. 1" --bitstream aura.fs     everything in one go: baseline, map, stress, replay, report
  marginmap.py map PORT ... --analyser                  also checks the injected delays with a logic analyser (sigrok-cli)
  marginmap.py replay PORT runs/.../failures/x.json     repeats one recorded failure with the same timing
  marginmap.py verify PORT runs/...                     only the logic analyser check, added to a finished run
  marginmap.py report runs/...                          builds report.html again

Targets: i2c-eeprom (SCL uio0 = FPGA pin 25, SDA uio1 = 26), spi-flash (SCK uo1 = 51, MOSI uo2 = 53, MISO ui1 = 34, CS uo3 = 54). Options with --set name=value.
Nothing is written to the device. Every run gets its own folder. Ctrl+C keeps what was measured so far."""
import argparse, datetime, hashlib, json, os, pathlib, re, subprocess, sys, time
import aura_frames as F
import mm_engine as E
import mm_physical as P
import mm_report
import mm_targets as T
HERE = pathlib.Path(__file__).resolve().parent

def sha(path): return hashlib.sha256(pathlib.Path(path).read_bytes()).hexdigest()
def evidence(port):
    """Decided from the port, not by the user: only a USB serial device counts as hardware. The simulated chip sits behind a pseudo terminal."""
    return "hardware" if re.match(r"/dev/(cu\.|tty\.)?(usb|wch|SLAB)|/dev/tty(USB|ACM)\d|COM\d", port if port.upper().startswith("COM") else os.path.realpath(port), re.I) else "simulation"
def tools():
    """Which software made this file."""
    f = sorted(HERE.glob("mm_*.py")) + [HERE / n for n in ("marginmap.py", "aura_asm.py", "aura_frames.py", "bench.py", "board.py")]
    try: c = subprocess.run(["git", "-C", str(HERE), "describe", "--always", "--dirty"], capture_output=True, text=True, timeout=5).stdout.strip() or None
    except (OSError, subprocess.SubprocessError): c = None
    return dict(commit=c, files_sha256=hashlib.sha256(b"".join(x.read_bytes() for x in f)).hexdigest())
def value(x):
    for f in (lambda v: int(v, 0), float):
        try: return f(x)
        except ValueError: pass
    return x

class Run:
    """One folder: trials.jsonl grows line by line, results.json is written again after every step."""
    def __init__(s, folder, meta):
        s.dir = pathlib.Path(folder); (s.dir / "failures").mkdir(parents=True, exist_ok=True); s.log = open(s.dir / "trials.jsonl", "a")
        s.res = dict(schema=E.SCHEMA, **meta, status="running", baseline=None, edges=[], stress=[], replays=[], physical=[], recoveries=[], blind=[]); s.t0 = time.time()
    def emit(s, r): s.log.write(json.dumps(dict(r, t=round(time.time() - s.t0, 3), evidence=s.res["evidence"])) + "\n"); s.log.flush()
    def save(s, **k): s.res.update(k); write(s.dir / "results.json", s.res)
def write(path, obj): t = pathlib.Path(str(path) + ".new"); t.write_text(json.dumps(obj, indent=1) + "\n"); t.replace(path)

# ---------------------------------------------------------------- failure files
def failure(meta, kind, rec):
    """All that is needed to repeat one failure: who, what, which bitstream, which program, and the exact delays."""
    return dict(schema=E.SCHEMA + "/failure", evidence=meta["evidence"], created=meta["created"], device=meta["device"], notes=meta["notes"], protocol=meta["config"]["protocol"], config=meta["config"],
                bitstream=meta["bitstream"], tools=meta["tools"], timing=dict(mode=kind, edge=rec["edge"], injected_clocks=rec["injected_clocks"], window_clocks=rec["window_clocks"], seed=rec["seed"],
                sequence_clocks=rec.get("injected_sequence_clocks")), observed=dict(tries=rec["tries"], fails=rec["fails"], reasons=rec["reasons"], conflict=rec["conflict"]))
def differences(f, target, bitstream):
    """What is not as it was. An empty list means that the same timing will be produced."""
    c = target.config(); o = [f"{k}: recorded {f['config'].get(k)}, now {c[k]}" for k in c if f["config"].get(k) != c[k]]
    if (f["bitstream"] or {}).get("sha256") != (bitstream or {}).get("sha256"): o.append(f"bitstream: recorded {str((f['bitstream'] or {}).get('sha256'))[:12]}, now {str((bitstream or {}).get('sha256'))[:12]}")
    t = f["timing"]
    if t["mode"] == "stress" and F.random_delays(t["seed"], target.draws, t["injected_clocks"], t["window_clocks"]) != t["sequence_clocks"]: o.append("the recorded delay sequence does not follow from the seed")
    return o
def replay(session, f, times):
    """Generator. The injected timing is the same by construction; whether the device fails again is the measurement."""
    t = f["timing"]; r = yield from session.group("replay", times, t["edge"], t["injected_clocks"], t["window_clocks"], t["seed"])
    return dict(timing=t, same_sequence=t["mode"] != "stress" or r["injected_sequence_clocks"] == t["sequence_clocks"], tries=times, fails=r["fails"], reasons=r["reasons"], was=f["observed"],
                same_outcome=(r["fails"] == times) if f["observed"]["fails"] == f["observed"]["tries"] else None)

# ---------------------------------------------------------------- the whole campaign, independent of the transport
def campaign(run, session, o, progress=print):
    """Generator. Baseline, map, stress, replay, baseline again."""
    R = run.res; meta = R
    progress(f"baseline, {o.baseline} transactions"); R["baseline"] = yield from session.baseline(o.baseline); run.save()
    progress("looking for edges that cannot be judged"); B = yield from session.blind_edges(); R["blind"] = [e for e in session.t.edges() if e["index"] in B]
    if R["blind"]: progress(f"  {len(R['blind'])} left out: {', '.join(e['label'] for e in R['blind'])}")
    todo = [e for e in session.t.edges() if e["moves"] and e["index"] not in B and (o.edges is None or e["index"] in o.edges)]; runs = {e["index"]: [] for e in todo}
    for r in range(1, o.rounds + 1):
        for n, e in enumerate(todo):
            progress(f"round {r} of {o.rounds}, edge {n + 1} of {len(todo)}: {e['label']}, {e['direction']}")
            runs[e["index"]].append((yield from session.threshold(e["index"], o.tries, o.confirm, r))); run.save(edges=[E.summarise(x, runs[x["index"]]) for x in todo if runs[x["index"]]], recoveries=session.recoveries)
    lim = [x["limit_clocks"] for x in R["edges"] if x["limit_clocks"] is not None and not x["open"]]; saved = []
    for x in R["edges"]:                                            # one failure file for each edge: the smallest delay that failed every time
        d = x["rounds"][0]["fails_all_from"]
        if d is not None: saved.append((f"edge{x['edge']['index']:02}_delay{d}", "single-edge", dict(edge=x["edge"]["index"], injected_clocks=d, window_clocks=0, seed=None, tries=o.confirm, fails=o.confirm, reasons={}, conflict=x["conflict"])))
    if o.stress and lim:
        base, w = E.stress_setting(min(lim)); progress(f"stress: {o.stress} seeds, {base} to {base + w} clocks on every edge")
        S = yield from session.stress(range(1, o.stress + 1), base, w, o.stress_repeats); R["stress"] = S; saved += [(f"seed{r['seed']}", "stress", r) for r in S if r["fails"] == r["tries"]][:10]
    for n, k, r in saved: write(run.dir / "failures" / f"{n}.json", failure(meta, k, r))
    pick = [x for x in saved if x[1] == "stress"][:3] + [x for x in saved if x[1] == "single-edge"][:2]
    for n, k, r in pick: progress(f"replay {n}"); R["replays"].append(dict(file=f"failures/{n}.json", **(yield from replay(session, failure(meta, k, r), o.replay))))
    progress("baseline again"); R["baseline_after"] = yield from session.baseline(o.baseline, "baseline_after"); yield from session.quiet(); run.save(recoveries=session.recoveries, transactions=session.transactions)

# ---------------------------------------------------------------- logic analyser
def record(board, session, path, channels, edge, delay, o, window=0, seed=None):
    """Repeats one setting while sigrok-cli records."""
    c = ["sigrok-cli", "-d", o.sigrok_driver, "--config", f"samplerate={o.rate}", "--samples", str(o.samples), "-C", ",".join(channels), "-o", str(path)]; p = subprocess.Popen(c, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True); end = time.time() + o.capture_timeout
    def one():
        yield F.profile(1, delay, window)
        if seed is not None: yield F.experiment(None, True); yield F.seed(seed)
        else: yield F.experiment(edge)
        return (yield from session.once())
    while p.poll() is None:
        if time.time() > end: p.kill(); p.wait(); raise RuntimeError("the logic analyser did not finish. Unplug it, plug it in, try again")
        board.run(one())
    if p.returncode or not pathlib.Path(path).exists(): raise RuntimeError("sigrok-cli: " + p.stdout.read()[-300:])
def physical(board, session, run, o, progress=print):
    """Records the signal without and with an injected delay and measures how far the edge really moved."""
    names = o.channels.split(","); want = session.t.channels; ch = {n: int(re.sub(r"\D", "", c)) for n, c in zip(want, names)}
    if len(names) != len(want): raise SystemExit(f"--channels needs {len(want)} names for {', '.join(want)}")
    E_ = {x["edge"]["index"]: x for x in run.res["edges"]}; rise = [i for i, x in E_.items() if x["edge"]["direction"] == "rising" and (x["limit_clocks"] or 0) >= 2]; fall = [i for i, x in E_.items() if x["edge"]["direction"] == "falling" and (x["limit_clocks"] or 0) >= 2]
    jobs = [(e, d) for g in (rise[:2], fall[:2]) for e in g for d in sorted({2, max(2, min(E_[e]["limit_clocks"], E_[e]["edge"]["nominal_clocks"] - 1))})]; (run.dir / "recordings").mkdir(exist_ok=True)
    ref = run.dir / "recordings" / "no_delay.sr"; progress("analyser: no delay"); record(board, session, ref, names, None, 0, o); a = P.Trace.sigrok(ref, ch); base_setups = session.t.setups(a)
    for e, d in jobs:
        f = run.dir / "recordings" / f"edge{e:02}_delay{d}.sr"; progress(f"analyser: edge {e}, {d} clocks"); record(board, session, f, names, e, d, o); t = P.Trace.sigrok(f, ch)
        run.res["physical"].append(P.shift(base_setups, session.t.setups(t), e, d, session.t.clk, t.rate, o.instrument, [ref.name, f.name])); run.save()
    run.res["physical_replay"] = []; w = 7; base = min([x["limit_clocks"] for x in E_.values() if x["limit_clocks"] is not None] + [x["edge"]["nominal_clocks"] for x in E_.values()]) - 1 - w
    if base < 0: progress("no replay recording: the limits are too small for seeded delays that all pass"); return
    for seed in (1, 2):                                          # delays that all pass: a failing transaction cannot be read bit by bit
        q = F.random_delays(seed, session.t.draws, base, w); R = []; N = []
        for k in "ab":
            f = run.dir / "recordings" / f"seed{seed}_{k}.sr"; progress(f"analyser: seed {seed}, recording {k}"); record(board, session, f, names, None, base, o, w, seed); R.append(session.t.setups(P.Trace.sigrok(f, ch))); N.append(f.name)
        run.res["physical_replay"].append(dict(seed=seed, base_clocks=base, window_clocks=w, recordings=N, instrument=o.instrument, edges=P.sequence(base_setups, *R, q, sorted(E_), session.t.clk, a.rate))); run.save()

# ---------------------------------------------------------------- command line
def span(t):
    if t == "all": return None
    return {i for x in t.split(",") for a, _, b in [x.partition("-")] for i in range(int(a), int(b or a) + 1)}
def connect(o):
    from board import Board
    ev = evidence(o.port)
    if ev == "hardware" and not o.bitstream: raise SystemExit("--bitstream is needed on hardware: a result without the exact bitstream cannot be repeated")
    bit = dict(file=pathlib.Path(o.bitstream).name, sha256=sha(o.bitstream)) if o.bitstream else None
    return Board(o.port), ev, bit
def start(board, config_or_args, o, emit=lambda r: None):
    """Builds the target, loads it, and learns the right answer if it was not given."""
    if isinstance(config_or_args, dict): t = T.build(config_or_args); learned = False
    else:
        opt = dict(x.split("=", 1) for x in o.set); opt = {k: v if k == "identity" else value(v) for k, v in opt.items()}; cls = T.TARGETS[o.target]; t = cls(o.clock, **opt); learned = cls.learned not in opt
    s = E.Session(t, emit, o.polls); board.run(s.start())
    if learned:
        v = board.run(s.learn()); t = type(t)(o.clock, **dict(opt, **{t.learned: v})); s = E.Session(t, emit, o.polls); board.run(s.start()); print(f"the device answers {t.learned} = {v:#04x}" if isinstance(v, int) else f"the device answers {t.learned} = {v}")
        if v in (0xFF, 0x00): print("  note: this value is also what an idle line gives. Write another one with experiment.py PORT prepare for a stronger check")
    s.learned = learned; return s
def main(argv=None):
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); sub = a.add_subparsers(dest="cmd", required=True)
    def common(p):
        p.add_argument("port"); p.add_argument("--bitstream"); p.add_argument("--polls", type=int, default=400, help="host polls before a transaction counts as hung")
    def analyser(p):
        p.add_argument("--channels", default="D0,D1,D2"); p.add_argument("--sigrok-driver", default="fx2lafw"); p.add_argument("--rate", default="24m"); p.add_argument("--samples", type=int, default=12_000_000); p.add_argument("--capture-timeout", type=float, default=60); p.add_argument("--instrument", default="sigrok logic analyser")
    m = sub.add_parser("map"); common(m); analyser(m); m.add_argument("--target", choices=sorted(T.TARGETS), required=True); m.add_argument("--set", action="append", default=[], metavar="NAME=VALUE", help="target option, for example khz=100 or mem=0x1234"); m.add_argument("--clock", type=float, default=27e6)
    m.add_argument("--device", required=True, help="a name for this one part"); m.add_argument("--notes", default="", help="supply, pull-ups, cable: anything that changes the result"); m.add_argument("--spec", help="datasheet file, for example host/specs/at24c256c.json"); m.add_argument("--out")
    m.add_argument("--edges", type=span, default=None); m.add_argument("--rounds", type=int, default=3); m.add_argument("--tries", type=int, default=10); m.add_argument("--confirm", type=int, default=20); m.add_argument("--baseline", type=int, default=1000); m.add_argument("--stress", type=int, default=50); m.add_argument("--stress-repeats", type=int, default=3)
    m.add_argument("--replay", type=int, default=20); m.add_argument("--analyser", action="store_true"); m.add_argument("--max-minutes", type=float, default=60)
    r = sub.add_parser("replay"); common(r); r.add_argument("file"); r.add_argument("--times", type=int, default=20); r.add_argument("--force", action="store_true", help="run although something differs from the recording")
    v = sub.add_parser("verify"); common(v); analyser(v); v.add_argument("run")
    p = sub.add_parser("report"); p.add_argument("run"); o = a.parse_args(argv)
    if o.cmd == "report": print("report:", mm_report.build(o.run)); return 0
    board, ev, bit = connect(o)
    if o.cmd == "replay":
        f = json.load(open(o.file)); s = start(board, f["config"], o); d = differences(f, s.t, bit)
        if f["evidence"] != ev: d.append(f"evidence: recorded in {f['evidence']}, now {ev}")
        for x in d: print("DIFFERENT -", x)
        if d and not o.force: print("Not repeated, because the timing or the set-up would not be the same. --force runs it anyway"); return 2
        x = board.run(replay(s, f, o.times)); board.run(s.quiet()); x.update(evidence=ev, differences=d, device=f["device"]); out = pathlib.Path(o.file).with_suffix(f".replay-{time.strftime('%H%M%S')}.json"); write(out, x)
        print(f"{ev}: same injected timing: {'yes' if x['same_sequence'] else 'NO'}. Failed {x['fails']} of {x['tries']} times, {f['observed']['fails']} of {f['observed']['tries']} when recorded\nsaved {out}"); return 0
    if o.cmd == "verify":
        run = Run(o.run, {}); run.res = json.load(open(run.dir / "results.json"))
        if (run.res["bitstream"] or {}).get("sha256") != (bit or {}).get("sha256") or run.res["evidence"] != ev: raise SystemExit("this run was made with another bitstream or not on this kind of board")
        s = start(board, run.res["config"], o); run.res["physical"] = []; physical(board, s, run, o); board.run(s.quiet()); print("report:", mm_report.build(run.dir)); return 0
    if ev == "simulation": print("The port is a simulated chip: everything in this run is marked SIMULATION")
    first = start(board, None, o); created = datetime.datetime.now().astimezone().isoformat(timespec="seconds"); name = re.sub(r"[^A-Za-z0-9._-]+", "-", o.device).strip("-"); folder = o.out or f"runs/{time.strftime('%Y%m%d-%H%M%S')}-{name}"
    meta = dict(evidence=ev, created=created, device=o.device, notes=o.notes, bitstream=bit, tools=tools(), config=first.t.config(), answer_learned=first.learned, spec=json.load(open(o.spec)) if o.spec else None,
                settings=dict(rounds=o.rounds, tries=o.tries, confirm=o.confirm, baseline=o.baseline, stress=o.stress, stress_repeats=o.stress_repeats))
    run = Run(folder, meta); s = E.Session(first.t, run.emit, o.polls, deadline=time.time() + 60 * o.max_minutes); code = 0; run.save()
    try:
        board.run(campaign(run, s, o, lambda t: print("  " + t, flush=True)))
        if o.analyser: physical(board, s, run, o, lambda t: print("  " + t, flush=True))
        run.save(status="complete")
    except E.BaselineDirty as e: run.save(status="stopped: baseline not clean", error=str(e)); code = 3
    except E.DeviceLost as e: run.save(status="stopped: device lost", error=str(e)); code = 4
    except E.OutOfTime: run.save(status="stopped: time limit", error=f"{o.max_minutes} minutes are over"); code = 5
    except KeyboardInterrupt: run.save(status="stopped by the user"); code = 130
    except (OSError, RuntimeError, ValueError) as e: run.save(status="stopped: connection or instrument", error=str(e)); code = 6
    run.save(recoveries=s.recoveries, transactions=s.transactions)
    try: board.run(E.Session(first.t, polls=o.polls).quiet())
    except OSError: pass
    print(run.res["status"] + (": " + run.res["error"] if run.res.get("error") else "")); print("report:", mm_report.build(run.dir)); return code
if __name__ == "__main__": sys.exit(main())
