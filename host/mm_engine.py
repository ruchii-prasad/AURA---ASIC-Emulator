"""AURA Margin Map, measurement engine. It knows nothing about any protocol: a target (mm_targets.py) supplies the transaction, the judgement and the edges.

Every function that talks to AURA is a generator: it yields one host frame and receives the reply. The same code therefore drives a simulated chip and a real
board. Delays here are INJECTED delays, in AURA clocks: what the overlay was told to do. Delays measured by an instrument live in mm_physical.py and are never
written into the same field."""
import time
import aura_frames as F

SCHEMA = "aura-margin-map/1"
MAX_DELAY = 63
STEP = 4              # clocks between two delays of the first search

class Hang(Exception):
    """AURA gave no complete answer within the limit of host polls."""
class DeviceLost(Exception):
    """Recovery failed. The run stops and keeps what it has."""
class BaselineDirty(Exception):
    """The link fails without any injected delay, so limits would mean nothing."""
class OutOfTime(Exception):
    """The time limit for the whole run was reached."""

def transact(thread, data, n_reply, polls):
    """Send bytes and collect the reply. Raises Hang instead of waiting for ever."""
    data = list(data); got = []
    for _ in range(polls):
        s = F.parse_status((yield F.status(thread))); free = 4 - s["tx_level"]
        if s["id"] != 0xA1: raise Hang("the host port does not answer as AURA")
        if data and free: yield F.send(thread, data[:free]); data = data[free:]
        if s["rx_level"]: k = s["rx_level"]; got += list((yield F.receive(thread, k)))[2:2 + k]
        if len(got) >= n_reply and not data: return got[:n_reply]
    raise Hang(f"{len(got)} of {n_reply} reply bytes after {polls} polls")

class Session:
    """One device under test. `emit(record)` receives every trial group as soon as it is finished, so that a crash loses nothing."""
    def __init__(s, target, emit=lambda r: None, polls=400, max_recoveries=25, deadline=None, clock=time.time):
        s.t = target; s.emit = emit; s.polls = polls; s.max_recoveries = max_recoveries; s.deadline = deadline; s.clock = clock
        s.recoveries = []; s.seq = 0; s.transactions = 0

    # ---- one transaction, always with a verdict
    def once(s, stimulus=None):
        """-> (passed, reason). Reasons come from the target, plus 'hang'."""
        if s.deadline and s.clock() > s.deadline: raise OutOfTime()
        s.transactions += 1
        try: reply = yield from transact(s.t.thread, stimulus or s.t.stimulus, s.t.n_reply, s.polls)
        except Hang: return False, "hang"
        why = s.t.judge(reply); return why is None, why

    def quiet(s):
        """No injected delay."""
        yield F.profile(1, 0); yield F.experiment(None)

    def start(s):
        """Load the program and make sure that the device answers."""
        yield from s.t.setup(); yield from s.quiet()

    def recover(s, reason):
        """After a failure the device may be in an unknown state. Light step first: undelayed transactions until one is right.
        If that does not help, or after a hang: reset AURA, let the target clear its bus, load the program again. Three rounds, then give up."""
        rung = 0
        if reason != "hang":
            yield from s.quiet()
            for _ in range(3):
                if (yield from s.once())[0]: return 0
        for rung in (1, 2, 3):
            yield F.control(0, 1); yield F.control(0)
            yield from s.t.clear_bus(); yield from s.start()
            for _ in range(2):
                if (yield from s.once())[0]:
                    s.recoveries.append(dict(after=reason, rounds=rung)); s.emit(dict(kind="recovery", after=reason, rounds=rung))
                    if len(s.recoveries) > s.max_recoveries: raise DeviceLost(f"more than {s.max_recoveries} recoveries: the link is not stable enough to measure")
                    return rung
        raise DeviceLost(f"no right answer without delay after three resets (first failure: {reason}). Switch the device off and on, check the wiring")

    def group(s, kind, tries, edge=None, delay=0, window=0, seed=None, **extra):
        """`tries` transactions with one setting. Returns the record. The delay is armed again before every transaction."""
        fails = 0; why = {}; rec = 0; yield F.clear_flag()
        for _ in range(tries):
            yield F.profile(1, delay, window)
            if seed is not None: yield F.experiment(None, True); yield F.seed(seed)
            else: yield F.experiment(edge)
            ok, reason = yield from s.once()
            if not ok: fails += 1; why[reason] = why.get(reason, 0) + 1; rec = max(rec, (yield from s.recover(reason)))
        conflict = F.parse_status((yield F.status(s.t.thread)))["clash"]; s.seq += 1
        r = dict(kind=kind, seq=s.seq, edge=edge, injected_clocks=delay, window_clocks=window, seed=seed, tries=tries, fails=fails, reasons=why,
                 recovery=rec, conflict=conflict, **extra)
        if seed is not None: r["injected_sequence_clocks"] = F.random_delays(seed, s.t.draws, delay, window)
        s.emit(r); return r

    def learn(s, tries=8):
        """Reads the device without delay and lets the target take its answer as the right one. The answer must be the same every time."""
        seen = []
        for _ in range(tries): seen.append((yield from transact(s.t.thread, s.t.stimulus, s.t.n_reply, s.polls)))
        v = {s.t.learnable(r) for r in seen}
        if len(v) != 1: raise BaselineDirty(f"the device gives different answers without any delay: {sorted(map(str, v))}")
        v = v.pop()
        if v is None: raise BaselineDirty("the device does not acknowledge. Check wiring, address and pull-ups")
        return v

    # ---- measurements
    def baseline(s, tries, kind="baseline"):
        r = yield from s.group(kind, tries)
        if r["fails"]: raise BaselineDirty(f"{r['fails']} of {tries} transactions failed without any delay: {r['reasons']}. Fix wiring, pull-ups or speed first")
        return r

    def blind_edges(s):
        """Edges whose failure would go unnoticed. A late edge makes the device see the bit before it. If the device gives the same answer to that wrong bit,
        no delay can ever look like a failure, and the edge would be reported as perfect. Found by sending the wrong bit on purpose, without any delay."""
        out = []; yield from s.quiet()
        for e in s.t.edges():
            w = s.t.wrong_bit(e["index"]) if e["moves"] else None
            if w is None: continue
            ok, why = yield from s.once(w)
            if ok: out.append(e["index"])
            else: yield from s.recover(why)
        s.emit(dict(kind="blind_edges", edges=out)); return out

    def threshold(s, edge, tries=10, confirm=20, rnd=1):
        """Largest injected delay that passes, for one edge. Goes up from zero in steps of `STEP` to the first failure, bisects that step, then tries every delay around the limit `confirm` times.
        It does not start from the top: a device can fail at 20 clocks and pass again at 60, where the wrong bit happens to be harmless. Failures narrower than STEP clocks can be missed.
        Returns a dictionary; passes=None: fails even at the smallest delay tried. open=True: no failure up to the largest delay this target allows."""
        hi = min(MAX_DELAY, s.t.max_delay); bad = lambda d, n, k: s.group(k, n, edge, d, round=rnd)
        lo, up = 0, None
        for d in [*range(STEP, hi, STEP), hi]:
            if (yield from bad(d, tries, "search"))["fails"]: up = d; break
            lo = d
        if up is None: return dict(edge=edge, passes=hi, open=True, fails_all_from=None, conflict=False)
        while up - lo > 1:
            m = (lo + up) // 2
            if (yield from bad(m, tries, "search"))["fails"]: up = m
            else: lo = m
        g = {}; d = lo
        while d >= 0:                                            # go down until two neighbours pass every time
            g[d] = yield from bad(d, confirm, "confirm")
            if not g[d]["fails"] and (d == 0 or (d + 1 in g and not g[d + 1]["fails"])): break
            d -= 1
        d = lo + 1
        while d <= hi:                                           # go up until it fails every time: the width of the grey zone
            g[d] = yield from bad(d, confirm, "confirm")
            if g[d]["fails"] == confirm: break
            d += 1
        clean = [d for d in sorted(g) if all(not g[x]["fails"] for x in g if x <= d)]
        return dict(edge=edge, passes=clean[-1] if clean else None, open=False, fails_all_from=next((d for d in sorted(g) if g[d]["fails"] == confirm), None),
                    curve={str(d): [g[d]["fails"], confirm] for d in sorted(g)}, reasons={str(d): g[d]["reasons"] for d in sorted(g) if g[d]["fails"]}, conflict=any(x["conflict"] for x in g.values()))

    def margin_map(s, edges=None, rounds=2, tries=10, confirm=20, progress=lambda t: None):
        """Limits of every edge that really changes the line, `rounds` times. Edges are taken in turn, so a slow drift shows up as a difference between rounds."""
        todo = [e for e in s.t.edges() if e["moves"] and (edges is None or e["index"] in edges)]; res = {e["index"]: [] for e in todo}
        for r in range(1, rounds + 1):
            for n, e in enumerate(todo):
                progress(f"round {r} of {rounds}, edge {n + 1} of {len(todo)}: {e['label']}")
                res[e["index"]].append((yield from s.threshold(e["index"], tries, confirm, r)))
        return [summarise(e, res[e["index"]]) for e in todo]

    def stress(s, seeds, base, window, repeats=1):
        """Seeded random delays on all edges at once. One record per seed."""
        o = []
        for x in seeds: o.append((yield from s.group("stress", repeats, None, base, window, x)))
        return o

def stress_setting(limit):
    """(base, window) whose largest delay is one clock beyond the lowest limit: some seeds then pass and some fail, which is what makes them worth repeating."""
    w = next((w for w in (7, 3, 1) if w <= limit + 1), 1); return max(0, limit + 1 - w), w

def summarise(edge, runs):
    """Joins the rounds of one edge. The limit is the lowest of all rounds, so it errs on the safe side."""
    p = [r["passes"] for r in runs]; known = [x for x in p if x is not None]
    return dict(edge=edge, rounds=runs, limit_clocks=min(known) if len(known) == len(p) else None, spread_clocks=max(known) - min(known) if known and len(known) == len(p) else None,
                open=all(r["open"] for r in runs), conflict=any(r["conflict"] for r in runs))

def remaining_setup(summary):
    """Setup time left at AURA's own pads at the largest passing delay, in clocks. CALCULATED from the program and the injected delay, not measured."""
    n, l = summary["edge"]["nominal_clocks"], summary["limit_clocks"]
    return None if n is None or l is None or summary["open"] else n - l
