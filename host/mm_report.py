"""AURA Margin Map, report. results.json -> one self-contained report.html. Reads only what was saved; it measures and decides nothing."""
import html, json, pathlib
h = lambda x: html.escape(str(x))
CSS = """:root{color-scheme:light;--bg:#fff;--ink:#191919;--mute:#666;--line:#e3e3e3;--s1:#257de0;--s2:#f47230;--free:#e9edf2;--grey:#9aa3ad;--warn:#8a5a00;--warnbg:#fff4dc;--okbg:#e8f3ea;--ok:#17632a;--bad:#a12622;--badbg:#fdeceb}
@media(prefers-color-scheme:dark){:root{color-scheme:dark;--bg:#191919;--ink:#efefef;--mute:#9c9c9c;--line:#363636;--s1:#338ced;--s2:#e76624;--free:#2b3037;--grey:#7d8791;--warn:#f0c674;--warnbg:#3a2f16;--okbg:#1d3323;--ok:#8fd6a0;--bad:#ff9d97;--badbg:#3d2120}}
@media print{:root{color-scheme:light}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.5 system-ui,sans-serif}main{max-width:1040px;margin:auto;padding:24px 16px 64px}h1{font-size:28px;line-height:1.2;margin:16px 0 4px}h2{font-size:20px;margin:40px 0 8px}p{max-width:72ch}
.ev{padding:12px 16px;border-radius:6px;font-weight:600}.sim{background:var(--warnbg);color:var(--warn)}.hw{background:var(--okbg);color:var(--ok)}.stop{background:var(--badbg);color:var(--bad);margin-top:8px}
.mute{color:var(--mute)}.kpi{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:16px 24px;margin:24px 0}.kpi b{display:block;font-size:26px;line-height:1.25}.kpi span{color:var(--mute);font-size:14px}
.scroll{overflow-x:auto}table{border-collapse:collapse;width:100%;font-size:14px;font-variant-numeric:tabular-nums}th,td{text-align:left;padding:6px 12px 6px 0;border-bottom:1px solid var(--line);vertical-align:top}th{color:var(--mute);font-weight:500}td.n,th.n{text-align:right}
svg text{fill:var(--ink);font:13px system-ui,sans-serif}svg .m{fill:var(--mute)}.key{display:flex;gap:20px;flex-wrap:wrap;font-size:14px;margin:8px 0}.key i{display:inline-block;width:12px;height:12px;border-radius:3px;margin-right:6px;vertical-align:-1px}code{font-size:13px;overflow-wrap:anywhere}
#tip{position:fixed;pointer-events:none;background:var(--ink);color:var(--bg);padding:6px 10px;border-radius:4px;font-size:13px;display:none;max-width:280px}"""
JS = """const t=document.getElementById('tip');document.querySelectorAll('[data-t]').forEach(e=>{const s=v=>{t.textContent=e.dataset.t;t.style.display='block';const x=v.clientX??e.getBoundingClientRect().right,y=v.clientY??e.getBoundingClientRect().top;t.style.left=Math.min(x+12,innerWidth-t.offsetWidth-8)+'px';t.style.top=Math.max(8,y-t.offsetHeight-8)+'px'};e.onpointermove=s;e.onfocus=s;e.onpointerleave=e.onblur=()=>t.style.display='none'})"""

def chart(R, ns):
    """One bar for each edge: injected delay that still passes, then the grey zone, on a shared axis in clocks."""
    E = R["edges"]; top = max([(x["rounds"][0]["fails_all_from"] or x["limit_clocks"] or 0) for x in E] + [8]); nom = {x["edge"]["nominal_clocks"] for x in E}; top = max([top] + [n for n in nom if n]) + 1
    L, W, rh = 265, 1000, 26; H = 34 + rh * len(E) + 40; X = lambda c: L + (W - L - 74) * c / top; o = [f'<svg viewBox="0 0 {W} {H}" style="width:100%;min-width:680px" role="img" aria-label="Largest passing injected delay for each edge">']; step = next(s for s in (1, 2, 5, 10, 20) if top / s <= 12)
    for c in range(0, top + 1, step): o.append(f'<line x1="{X(c):.1f}" x2="{X(c):.1f}" y1="28" y2="{H - 38}" stroke="var(--line)"/><text class="m" x="{X(c):.1f}" y="{H - 22}" text-anchor="middle">{c * ns:.0f}</text>')
    for i, x in enumerate(E):
        y = 32 + rh * i; e = x["edge"]; l = x["limit_clocks"]; col = "var(--s1)" if e["direction"] == "rising" else "var(--s2)"; f = max([r["fails_all_from"] for r in x["rounds"] if r["fails_all_from"] is not None], default=None)
        t = f"{e['label']}, {e['direction']}: " + ("fails at every delay tried" if l is None else f"no failure up to {l} clocks ({l * ns:.0f} ns)" if x["open"] else f"passes up to {l} clocks = {l * ns:.0f} ns injected" + (f", fails every time from {f} clocks" if f is not None else ""))
        o.append(f'<g tabindex="0" data-t="{h(t)}"><rect x="0" y="{y - 3}" width="{W}" height="{rh}" fill="transparent"/><text x="{L - 10}" y="{y + 14}" text-anchor="end">{h(e["label"])} {"↑" if e["direction"] == "rising" else "↓"}</text>')
        if f is not None and l is not None: o.append(f'<rect x="{X(l):.1f}" y="{y + 7}" width="{max(0, X(f) - X(l)):.1f}" height="6" fill="var(--grey)"/>')
        if l: o.append(f'<rect x="{L}" y="{y + 2}" width="{X(l) - L:.1f}" height="16" rx="4" fill="{col}"/>')
        o.append(f'<text x="{X(max(l or 0, f or 0)) + 8:.1f}" y="{y + 14}">{"-" if l is None else ("≥ " if x["open"] else "") + format(l * ns, ".0f")}</text></g>')
    if len(nom) == 1 and None not in nom: n = nom.pop(); o.append(f'<line x1="{X(n):.1f}" x2="{X(n):.1f}" y1="22" y2="{H - 38}" stroke="var(--ink)" stroke-dasharray="4 4"/><text x="{X(n):.1f}" y="16" text-anchor="middle">{h(E[0]["edge"]["reference"])}</text>')
    o.append(f'<text class="m" x="{(L + W - 74) / 2:.0f}" y="{H - 4}" text-anchor="middle">injected delay, ns</text></svg>'); return "".join(o)

def table(head, rows, num=()):
    return '<div class="scroll"><table><tr>' + "".join(f'<th{" class=n" if i in num else ""}>{h(x)}</th>' for i, x in enumerate(head)) + "</tr>" + "".join("<tr>" + "".join(f'<td{" class=n" if i in num else ""}>{h(x)}</td>' for i, x in enumerate(r)) + "</tr>" for r in rows) + "</table></div>"

def split(R):
    """Mean limit of rising and of falling edges, in clocks"""
    g = {d: [x["limit_clocks"] for x in R["edges"] if x["edge"]["direction"] == d and x["limit_clocks"] is not None and not x["open"]] for d in ("rising", "falling")}; return {d: sum(v) / len(v) for d, v in g.items() if v}

def page(R):
    ns = 1e9 / R["config"]["clk_hz"]; hw = R["evidence"] == "hardware"; E = R["edges"]; lim = [x for x in E if x["limit_clocks"] is not None and not x["open"]]; o = []
    o.append(f'<div class="ev {"hw" if hw else "sim"}">{"PHYSICAL HARDWARE: measured on a real device, AURA running on an FPGA" if hw else "SIMULATION: a model of a device, not a measurement of a real one"}</div>')
    if R["status"] != "complete": o.append(f'<div class="ev stop">Incomplete run. {h(R["status"])}. {h(R.get("error", ""))}</div>')
    o.append(f'<h1>Margin map: {h(R["device"])}</h1><p class="mute">{h(R["config"]["protocol"])}. {h(R["created"])}. One AURA clock is {ns:.1f} ns.{" " + h(R["notes"]) if R["notes"] else ""}</p>')
    if E:
        k = []; B = R["baseline"]; worst = min(lim, key=lambda x: x["limit_clocks"], default=None)
        k.append((f'{B["tries"] - B["fails"]} of {B["tries"]}', "transactions right without any delay"))
        if worst: k.append((f'{worst["limit_clocks"] * ns:.0f} ns', f'smallest margin: {worst["edge"]["label"]}, {worst["edge"]["direction"]}'))
        sp = [x["spread_clocks"] for x in E if x["spread_clocks"] is not None]; n = len(E[0]["rounds"])
        if sp and n > 1: k.append((f'{max(sp)} clock{"s" if max(sp) != 1 else ""}', f"largest difference between {n} rounds"))
        k.append((len(R["recoveries"]), "resets needed after failures")); o.append('<div class="kpi">' + "".join(f"<div><b>{h(a)}</b><span>{h(b)}</span></div>" for a, b in k) + "</div>")
        o.append('<h2>How late may each edge be?</h2><p>Only the named edge was moved; the program and all other edges stayed as they were. The bar ends at the largest injected delay that never failed.</p><div class="key"><span><i style="background:var(--s1)"></i>rising edge</span><span><i style="background:var(--s2)"></i>falling edge</span><span><i style="background:var(--grey)"></i>up to the first delay that always fails</span><span>dashed: AURA\'s next reference edge</span></div><div class="scroll">' + chart(R, ns) + "</div>")
        m = split(R)
        if len(m) == 2 and "I2C" in R["config"]["protocol"]:
            d = (m["falling"] - m["rising"]) * ns; o.append(f'<h2>Rising against falling edges</h2><p>Falling edges may be {abs(d):.0f} ns {"later" if d >= 0 else "earlier"} than rising ones on average. On an I2C bus a falling edge is driven, a rising one is only pulled up by a resistor and takes longer. If both lines have the same pull-up, the difference grows with its rise time. It also contains any asymmetry inside the device, and this map alone cannot tell the two apart: compare runs with different resistors.</p>')
        rows = []
        for x in E:
            e = x["edge"]; l = x["limit_clocks"]; left = None if l is None or x["open"] or e["nominal_clocks"] is None else e["nominal_clocks"] - l
            rows.append([e["index"], e["label"], e["direction"], "-" if l is None else f"{'≥ ' if x['open'] else ''}{l}", "-" if l is None else f"{l * ns:.0f}", " / ".join("-" if r["passes"] is None else str(r["passes"]) for r in x["rounds"]), "-" if left is None else f"{left * ns:.0f}", "yes" if x["conflict"] else "no", ", ".join(sorted({k for r in x["rounds"] for v in r.get("reasons", {}).values() for k in v})) or "-"])
        o.append("<h2>All edges</h2>" + table(["Edge", "What it is", "Direction", "Passes up to, clocks", "ns injected", "Each round, clocks", "Calculated time left, ns", "Delay cut short", "How it failed"], rows, (0, 3, 4, 6)) + f'<p class="mute">Calculated time left: from the delayed edge to "{h(E[0]["edge"]["reference"])}" at AURA\'s pads, from the program and the injected delay. It is not a measurement and does not include wires, pull-ups or the switching level of the device. Resolution: one clock, {ns:.1f} ns.</p>' + ("<p class=\"mute\">A limit is not always a setup time. SDA changing while SCL is high means start or stop on I2C, and the device then stops listening. \"No acknowledge\" on a memory address bit points to this, because a wrong memory address alone would still be acknowledged.</p>" if "I2C" in R["config"]["protocol"] else ""))
    if R.get("blind"): o.append("<h2>Edges that cannot be judged</h2><p>The device gives the same answer when this bit is wrong, so a failure would not be noticed. Either it ignores the bit, or both addresses hold the same value. They are left out of the map rather than shown as perfect.</p>" + table(["Edge", "What it is", "Direction"], [[e["index"], e["label"], e["direction"]] for e in R["blind"]], (0,)))
    o.append("<h2>Delays checked with an instrument</h2>")
    if R["physical"]:
        o.append(f'<p>{"Read from logic analyser recordings" if hw else "Read from recordings of the SIMULATED pads, as a test of the method"}. These numbers were not used for the map above.</p>' + table(["Edge", "Injected, ns", "Measured, ns", "Standard error, ns", "Largest move of any other edge, ns", "Readings", "Within one sample"], [[x["edge"], f'{x["injected_ns"]:.1f}', f'{x["measured_shift_ns"]:.1f}', f'{x["standard_error_ns"]:.1f}', f'{x["largest_shift_of_other_edges_ns"]:.1f}', " and ".join(map(str, x["readings"])), "yes" if x["agrees"] else "NO"] for x in R["physical"]], (1, 2, 3, 4)) + f'<p class="mute">Instrument: {h(R["physical"][0]["instrument"])}, one sample is {R["physical"][0]["sample_ns"]} ns. It switches at its own voltage level, which differs from the device\'s.</p>')
    else: o.append("<p>Not done in this run. All delays in this report are what AURA was told to inject.</p>")
    for x in R.get("physical_replay", []):
        g = x["edges"]; o.append(f'<h2>Replay checked with an instrument, seed {x["seed"]}</h2><p>The seed was recorded twice. It moves all {len(g)} edges at once, each by its own delay. {sum(y["agrees"] for y in g)} of {len(g)} edges are within one sample of the injected delay in both recordings.</p>' + table(["Edge", "Injected, ns", "First recording, ns", "Second recording, ns", "Within one sample"], [[y["edge"], f'{y["injected_ns"]:.1f}', *("-" if v is None else f"{v:.1f}" for v in y["measured_ns"]), "yes" if y["agrees"] else "NO"] for y in g], (0, 1, 2, 3)))
    if R["stress"]:
        S = R["stress"]; f = [x for x in S if x["fails"]]; a = [x for x in f if x["fails"] == x["tries"]]; o.append(f'<h2>Random timing that repeats</h2><p>{len(S)} seeds, {S[0]["tries"]} times each, every edge delayed by {S[0]["injected_clocks"]} to {S[0]["injected_clocks"] + S[0]["window_clocks"]} clocks. {len(a)} seeds failed every time, {len(f) - len(a)} sometimes, {len(S) - len(f)} never.</p>')
    if R["replays"]: o.append("<h2>Failures repeated</h2>" + table(["Recorded failure", "Same injected timing", "Failed when recorded", "Failed again"], [[x["file"], "yes" if x["same_sequence"] else "NO", f'{x["was"]["fails"]} of {x["was"]["tries"]}', f'{x["fails"]} of {x["tries"]}'] for x in R["replays"]]) + '<p class="mute">The same seed gives the same delays by construction. Whether the device fails again is its own behaviour: close to a limit it may not.</p>')
    if R.get("spec"):
        s = R["spec"]; q = [(n, v) for n, v in s["parameters"].items()]; o.append(f'<h2>Datasheet, for reference only</h2><p><b>This report does not assess compliance.</b> {"" if s.get("verified_for_this_device") else "These values have not been verified for this exact part. "}The datasheet\'s conditions differ from this set-up, and the limits above are injected delays at AURA\'s pads, not setup times at the device.</p>' + table(["Parameter", "Meaning", "Minimum, ns", "AURA clocks"], [[n, v["meaning"], v["min_ns"], f'{v["min_ns"] / ns:.1f}'] for n, v in q], (2, 3)) + f'<p class="mute">{h(s["device"])}. {h(s["source"])}. Conditions: {h(s["conditions"])}.</p>')
    b = R["bitstream"]; c = R["config"]; o.append("<h2>To repeat this</h2>" + table(["Item", "Value"], [["Bitstream", f'{b["file"]}, SHA-256 {b["sha256"]}' if b else "none (simulation)"], ["Target and options", f'{c["target"]} {json.dumps(c["options"])}'], ["Program, SHA-256", c["program_sha256"]], ["Right answer", "learned from the device before the run" if R["answer_learned"] else "given by the user"], ["Pads", json.dumps(c["pads"])], ["Settings", json.dumps(R["settings"])], ["Software", f'commit {R["tools"]["commit"]}, files {R["tools"]["files_sha256"]}'], ["Transactions", R.get("transactions", "-")], ["Raw data", "trials.jsonl, results.json, failures/"]]))
    return f'<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Margin map: {h(R["device"])}</title><style>{CSS}</style><main>{"".join(o)}</main><div id="tip" role="status"></div><script>{JS}</script></html>'

def build(folder):
    f = pathlib.Path(folder); R = json.loads((f / "results.json").read_text()); (f / "report.html").write_text(page(R), encoding="utf-8"); return f / "report.html"
