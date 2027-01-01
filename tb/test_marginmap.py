"""AURA Margin Map against the simulated chip and device models whose limits are known. A model is NOT a device: these tests show that the method finds the truth
when the truth is known, that replay and recovery work, and that simulated results cannot pass as measured ones."""
import cocotb, json, pathlib, random, subprocess, types
import aura_frames as F
import marginmap as M, mm_engine as E, mm_physical as P, mm_report, mm_targets as T
from test_chip import start
from test_core import note
from test_demo import Eeprom, Flash, run
CLK = 27e6; OUT = pathlib.Path("build/marginmap"); MEM = 0x1234; VAL = (7 * MEM + 3 + (MEM >> 8) * 29) & 255
class Link(Eeprom):
    """An EEPROM behind real wires. need_r, need_f: data setup it needs, in clocks. rise: clocks a released line takes to go up, or (SCL, SDA).
    freeze: numbers of the bad bits after which it holds SCL low. thaw: clocks without any activity after which it lets go, None = never."""
    def __init__(s, need_r=5, need_f=2, rise=0, freeze=(), thaw=600): super().__init__(need_r, need_f, 2); s.r = rise if isinstance(rise, tuple) else (rise, rise); s.t = [-999, -999]; s.fz = set(freeze); s.thaw = thaw; s.bad = 0; s.frozen = False; s.idle = 0
    def __call__(s, b):
        low = b.oe & ~b.po & 3
        for i in (0, 1):
            if low >> i & 1: s.t[i] = b.n
        ext = sum(1 << i for i in (0, 1) if b.n - s.t[i] <= s.r[i] and s.t[i] >= 0); k = len(s.setup)
        v = types.SimpleNamespace(n=b.n, oe=ext, po=0, pin=b.pin); super().__call__(v); b.pin = v.pin
        if len(s.setup) > k and s.setup[-1] < (s.nr if s.sd else s.nf):
            s.bad += 1
            if s.bad in s.fz: s.frozen = True
        if s.frozen:
            s.idle = 0 if low else s.idle + 1; b.pin &= ~1
            if s.thaw and s.idle > s.thaw: s.frozen = False; s.on = s.pull = 0
def host_bits(ee, k):
    """Setup times of the 32 bits AURA sent in the transaction that began at entry k. The model also logs the clock of the repeated start, which is no data bit."""
    x = ee.setup[k:k + 33]; return x[:24] + x[25:]
async def bring(dut, target, *models):
    c = start(dut, 4); await c.boot(); c.pads = {4 * t + p: pad for (t, p), pad in target.pads.items()}; c.wired = (0, 1) if target.protocol.startswith("I2C") else (); c.dev = list(models); return c
i2c = lambda **k: T.I2cEeprom(CLK, mem=MEM, value=VAL, **k)
def limits(m, d): return sorted({x["limit_clocks"] for x in m if x["edge"]["direction"] == d})
@cocotb.test()
async def g1_known_limits_are_found(dut):
    """Every moving edge of an I2C read, two rounds. Nominal time minus limit must be exactly what the model needs."""
    t = i2c(); ee = Link(5, 2); c = await bring(dut, t, ee); log = []; s = E.Session(t, log.append); await run(c, s.start()); await run(c, s.baseline(3)); z = len(ee.setup); await run(c, s.once()); z = host_bits(ee, z)
    for e in t.edges():
        if e["moves"]: assert z[e["index"]] == e["nominal_clocks"], (e, z)          # the calculated time is what the pads show
    B = await run(c, s.blind_edges()); assert B == [8], B                # address bit 15: a 32 Kbyte part ignores it
    m = await run(c, s.margin_map({e["index"] for e in t.edges()} - set(B), rounds=2, tries=1, confirm=2)); n = t.q - 4
    assert limits(m, "rising") == [n - 5] and limits(m, "falling") == [n - 2], m; assert all(x["spread_clocks"] == 0 and not x["conflict"] for x in m) and {E.remaining_setup(x) for x in m} == {5, 2}
    note("g1", {"edges": len(m), "rising": limits(m, "rising"), "falling": limits(m, "falling"), "transactions": s.transactions})
@cocotb.test()
async def g1b_blank_device_is_noticed(dut):
    """All memory cells equal, as in a new part: a wrong address reads the right value. Without the check every address edge would look perfect."""
    t = i2c(); ee = Link(5, 2); ee.mem = [VAL] * len(ee.mem); c = await bring(dut, t, ee); s = E.Session(t); await run(c, s.start()); B = await run(c, s.blind_edges()); mv = {e["index"] for e in t.edges() if e["moves"]}; assert set(B) == {i for i in mv if 8 <= i < 24}, B
    x = await run(c, s.threshold(11, 1, 1)); assert x["passes"] > t.q - 4 - 5, x; note("g1b_blind", B)      # measured anyway, the limit would be too good
class SecondAddress(Link):
    """Also answers when its address is written as 0xB0, like parts with an identification page. Seen on real hardware on 1 January 2027."""
    def __call__(s, b):
        if s.n == 8 and s.byte == 0 and not s.rd and s.v == 0xB0: s.v = 0xA0
        super().__call__(b)
@cocotb.test()
async def g1c_passing_again_is_no_proof(dut):
    """Edge 3 very late reads as 0xB0, which this part accepts. The largest delay passes, shorter ones fail: the edge must not be reported as perfect."""
    t = i2c(); ee = SecondAddress(5, 2); ee.n = ee.v = ee.byte = ee.rd = 0; c = await bring(dut, t, ee); s = E.Session(t); await run(c, s.start()); x = await run(c, s.group("search", 2, 3, t.max_delay)); assert x["fails"] == 0, x
    x = await run(c, s.threshold(3, 1, 2)); assert not x["open"] and t.q - 4 - 2 <= x["passes"] <= t.q - 4 and x["reasons"], x; B = await run(c, s.blind_edges()); assert B == [3, 8], B; note("g1c", x)
@cocotb.test()
async def g2_slow_pullup_shows(dut):
    """Same device, slower rising lines. Both pull-ups weak: the clock rises late as well, so rising data keeps its limit and falling data gains the rise time.
    Only the SDA pull-up weak: rising data loses exactly the rise time and falling data keeps its limit."""
    R = {}
    for rise in (0, 4, 8, (0, 4)):
        t = i2c(); c = await bring(dut, t, Link(5, 2, rise)); s = E.Session(t); await run(c, s.start()); m = await run(c, s.margin_map({0, 1, 2, 3}, 1, 1, 1)); R[rise] = (limits(m, "rising"), limits(m, "falling"))
    n = t.q - 4; assert R == {0: ([n - 5], [n - 2]), 4: ([n - 5], [n + 2]), 8: ([n - 5], [n + 6]), (0, 4): ([n - 9], [n - 2])}, R; note("g2_rise_time_to_limits", {str(k): v for k, v in R.items()})
@cocotb.test()
async def g3_same_engine_other_protocol(dut):
    """SPI flash through the same engine, without a line of engine code for SPI. The identity is learned."""
    t = T.SpiFlash(CLK, half=12); c = await bring(dut, t, Flash(3)); c.dev[0].cs = 1; s = E.Session(t); await run(c, s.start()); v = await run(c, s.learn()); assert v == "ef4016"
    t = T.SpiFlash(CLK, identity=v, half=12); s = E.Session(t); await run(c, s.start()); m = await run(c, s.margin_map(None, 2, 1, 2)); assert {x["limit_clocks"] for x in m} == {12 - 4 - 3} and not any(x["conflict"] for x in m), m; note("g3_spi_edges", len(m))
@cocotb.test()
async def g4_replay_gives_the_same_timing(dut):
    """A failing seed is saved to a file, read back, and repeated. The delays are read from the pads and must equal the recorded ones."""
    t = i2c(); ee = Link(5, 2); c = await bring(dut, t, ee); s = E.Session(t); await run(c, s.start()); S = await run(c, s.stress(range(1, 25), *E.stress_setting(8), 2)); bad = [r for r in S if r["fails"]]; assert 0 < len(bad) < len(S) and all(r["fails"] in (0, 2) for r in S), S
    meta = dict(evidence="simulation", created="now", device="model", notes="", config=t.config(), bitstream=None, tools=M.tools()); OUT.mkdir(parents=True, exist_ok=True); p = OUT / "seed.json"; M.write(p, M.failure(meta, "stress", bad[0])); f = json.loads(p.read_text())
    for k in ("device", "protocol", "config", "bitstream", "tools", "timing", "observed", "evidence"): assert k in f
    t2 = T.build(f["config"]); assert M.differences(f, t2, None) == []; s2 = E.Session(t2); await run(c, s2.start()); k = len(ee.setup); seen = []
    L = []; tap = lambda b: L.append(b.pin & 3); c.dev.append(tap); await run(c, s2.once()); cut = len(L); x = await run(c, M.replay(s2, f, 1)); c.dev.remove(tap); ch = {"SCL": 0, "SDA": 1}      # read at the pads: the device itself stops listening after a wrong bit
    z = t2.setups(P.Trace(L[:cut], CLK, ch)); got = t2.setups(P.Trace(L[cut:], CLK, ch)); seq = f["timing"]["sequence_clocks"]; mv = [e["index"] for e in t2.edges() if e["moves"]]
    assert [z[i][0] - got[i][0] for i in mv] == [seq[i] for i in mv], (z, got, seq); assert x["fails"] == 1 and x["same_sequence"]
    assert M.differences(f, t2, dict(sha256="0" * 64)) and M.differences(f, i2c(khz=100), None); f["timing"]["sequence_clocks"][0] += 1; assert M.differences(f, t2, None)
    note("g4", {"seeds": len(S), "failing": len(bad), "edges_compared": len(mv)})
@cocotb.test()
async def g5_hang_is_survived(dut):
    """The device holds the clock line after two chosen bad bits, so AURA's program waits for ever. The map must still be complete and right."""
    t = i2c(); ee = Link(5, 2, freeze=(2, 7), thaw=20000); c = await bring(dut, t, ee); log = []; s = E.Session(t, log.append, polls=25); await run(c, s.start()); m = await run(c, s.margin_map({0, 1, 2}, 1, 1, 2)); n = t.q - 4
    assert limits(m, "rising") == [n - 5] and limits(m, "falling") == [n - 2], m; assert len(s.recoveries) == 2 and all(r["after"] == "hang" for r in s.recoveries) and any("hang" in r.get("reasons", {}) for r in log); note("g5_recoveries", s.recoveries)
@cocotb.test()
async def g6_dead_device_stops_the_run(dut):
    """A device that never lets go: the run ends by itself, says why, and keeps what it had."""
    t = i2c(); ee = Link(5, 2, freeze=(3,), thaw=None); c = await bring(dut, t, ee); log = []; s = E.Session(t, log.append, polls=15); await run(c, s.start()); c0 = c.n
    try: await run(c, s.margin_map({0, 1}, 1, 1, 1)); assert 0, "must stop"
    except E.DeviceLost as e: assert "no right answer" in str(e)
    assert any(r["kind"] == "search" for r in log); note("g6_clocks_until_stop", c.n - c0)
    t = T.I2cEeprom(CLK, mem=MEM, value=VAL ^ 1); c = await bring(dut, t, Link()); s = E.Session(t)
    try: await run(c, s.start()); await run(c, s.baseline(2)); assert 0
    except (E.BaselineDirty, E.DeviceLost): pass
def sr(path, samples, rate):
    b = path.with_suffix(".bin"); b.write_bytes(bytes(samples)); subprocess.run(["sigrok-cli", "-i", str(b), "-I", f"binary:numchannels=8:samplerate={int(rate)}", "-o", str(path)], check=True, env={"PATH": "/usr/bin:/bin", "HOME": "/tmp"})
@cocotb.test()
async def g7_instrument_side(dut):
    """Recordings of the simulated pads, sampled at 24 MHz like the real analyser, give back the injected delay without being told."""
    t = i2c(); ee = Link(5, 2, 2); c = await bring(dut, t, ee); s = E.Session(t); await run(c, s.start()); OUT.mkdir(parents=True, exist_ok=True); tr = {}
    async def take(edge, d, seed=None, w=0, tag=""):
        L = []; f = lambda b: L.append(b.pin & 3); c.dev.append(f)
        for _ in range(12):
            await c.xfer(F.profile(1, d, w)); await c.xfer(F.experiment(edge, seed is not None))
            if seed is not None: await c.xfer(F.seed(seed))
            await run(c, s.once()); await c.step(random.Random(len(L)).randrange(40))
        c.dev.remove(f); p = OUT / f"e{edge}_{d}{tag}.sr"; sr(p, [L[int(i * CLK / 24e6)] for i in range(int(len(L) * 24e6 / CLK))], 24e6); return p
    ch = {"SCL": 0, "SDA": 1}; a = P.Trace.sigrok(await take(None, 0), ch); ref = t.setups(a); mv = {e["index"] for e in t.edges() if e["moves"]}; assert set(ref) >= mv and a.rate == 24e6, (sorted(ref), sorted(mv)); R = []
    for e, d in ((0, 3), (1, 6), (10, 7)):
        if e not in mv: e = min(mv)
        x = P.shift(ref, t.setups(P.Trace.sigrok(await take(e, d), ch)), e, d, CLK, 24e6, "simulated pads, 24 MHz"); assert x["agrees"], x; R.append((x["injected_ns"], x["measured_shift_ns"]))
    bad = P.shift(ref, t.setups(P.Trace.sigrok(OUT / f"e{e}_{d}.sr", ch)), e, d - 2, CLK, 24e6, "x"); assert not bad["agrees"]
    A, B = [t.setups(P.Trace.sigrok(await take(None, 0, 2, 7, g), ch)) for g in "ab"]; q = F.random_delays(2, t.draws, 0, 7); Q = P.sequence(ref, A, B, q, sorted(mv), CLK, 24e6); assert all(x["agrees"] for x in Q) and len(Q) == len(mv) and len({x["injected_clocks"] for x in Q}) > 3, Q
    wrong = P.sequence(ref, A, B, F.random_delays(3, t.draws, 0, 7), sorted(mv), CLK, 24e6); assert not all(x["agrees"] for x in wrong)          # another seed is noticed
    note("g7_replay_edges", len(Q)); note("g7_injected_and_measured_ns", R)
@cocotb.test()
async def g8_campaign_and_report(dut):
    """The whole campaign as the command line runs it, then the report."""
    t = i2c(); c = await bring(dut, t, Link(5, 2, 3)); d = OUT / "run"; subprocess.run(["rm", "-rf", str(d)]); o = types.SimpleNamespace(baseline=5, edges={0, 1, 2, 3, 11, 16}, rounds=2, tries=1, confirm=2, stress=12, stress_repeats=2, replay=2)
    meta = dict(evidence=M.evidence("/dev/pts/3"), created="2027-01-01T00:00:00", device="Model <EEPROM>", notes="rise 3 clocks", bitstream=None, tools=M.tools(), config=t.config(), answer_learned=False, spec=json.load(open("host/specs/at24c256c.json")), settings=vars(o) | {"edges": sorted(o.edges)}); R = M.Run(d, meta); s = E.Session(t, R.emit); await run(c, s.start()); await run(c, M.campaign(R, s, o, lambda t: None)); R.save(status="complete"); h = mm_report.build(d).read_text(); r = json.loads((d / "results.json").read_text())
    assert r["evidence"] == "simulation" and "SIMULATION: a model" in h and "PHYSICAL HARDWARE" not in h and "does not assess compliance" in h and "have not been verified" in h and "Model &lt;EEPROM&gt;" in h
    assert [e["index"] for e in r["blind"]] == [8] and "cannot be judged" in h and len(r["edges"]) == 6 and r["replays"] and all(x["same_sequence"] for x in r["replays"]) and list((d / "failures").glob("seed*.json")) and list((d / "failures").glob("edge*.json")); L = [json.loads(x) for x in open(d / "trials.jsonl")]; assert all(x["evidence"] == "simulation" for x in L)
    assert all("measured" not in k for x in L for k in x) and r["physical"] == [] and "Not done in this run" in h
    assert [M.evidence(p) for p in ("/dev/cu.usbserial-101", "/dev/ttyUSB0", "COM3", "/dev/pts/4", "/tmp/port")] == ["hardware"] * 3 + ["simulation"] * 2; note("g8", {"transactions": s.transactions, "records": len(L)})
