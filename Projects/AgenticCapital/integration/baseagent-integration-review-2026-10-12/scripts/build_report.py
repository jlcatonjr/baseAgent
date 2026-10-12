"""Build report/baseagent-integration-review.html from data/*.json (python3 scripts/build_report.py).

The JSON is canonical; the page is generated, static (it reads from disk, over HTTP and in print with JavaScript
off) and embeds the summary data once. It refuses to build (fail-closed) if a component lacks evidence, a depth is
out of range, or a gap, pathway step or claim names a component that does not exist. Standard library only.
"""
from __future__ import annotations

import html
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
OUT = ROOT / "report" / "baseagent-integration-review.html"
DEPTH_ID = {3: "native", 2: "adapted", 1: "parallel", 0: "unused", -1: "hosted"}
DEPTH_LABEL = {3: "Native", 2: "Adapted", 1: "Parallel", 0: "Not used", -1: "Hosted"}
SHORT = {  # component id -> map label (two lines max)
    "C-01": ["Agents and", "endowments"], "C-02": ["Per-agent", "RNG streams"], "C-03": ["Model", "construction"],
    "C-04": ["Agent", "behaviour"], "C-05": ["Activation", "order"], "C-06": ["Run loop"],
    "C-07": ["Order book and", "market handle"], "C-08": ["LLM capability", "(manager)"], "C-09": ["Decision", "protocol"],
    "C-10": ["Sealed backends,", "uniformity"], "C-11": ["Decider, journal,", "call log"], "C-12": ["Code identity", "and checks"],
    "C-13": ["Trace format"], "C-14": ["Validity", "gates"], "C-15": ["Confinement"], "C-16": ["models/cda"],
    "C-17": ["WASM worlds,", "ports"], "C-18": ["Lean", "alignment"], "C-19": ["What decisions", "may read"],
    "C-20": ["Period lifecycle,", "settlement"],
}
BANDS = [  # (title, kind, members)
    ("Experiment 1:|its own code", "exp", [["Strategies", "ZI-C … GD"], ["Period", "driver"], ["Prompts"],
                                            ["Event record,", "replay"], ["Analysis"]]),
    ("Kevin's production layer|(hosted in baseAgent's repo)", "c", ["C-11"]),
    ("baseAgent augmentation", "c", ["C-08", "C-09", "C-10", "C-14"]),
    ("baseAgent institution", "c", ["C-07", "C-20"]),
    ("baseAgent core", "c", ["C-01", "C-19", "C-02", "C-03", "C-04", "C-05", "C-06"]),
    ("baseAgent provenance", "c", ["C-12", "C-13"]),
    ("Elsewhere in baseAgent|and the project", "c", ["C-15", "C-16", "C-17", "C-18"]),
]
NEVER_CANDIDATES = [  # (module, function, what it is)
    ("baseagent/model.py", "Model.step", "the core run loop"), ("baseagent/model.py", "Model.run", "the core run loop"),
    ("baseagent/scheduler.py", "Scheduler.step", "stepping the population"),
    ("models/zi_traders.py", "ZITrader.step", "the harness's trader rule"),
    ("models/zi_traders.py", "ZIMarketModel.run_period", "the harness's period loop"),
    ("models/zi_traders.py", "LLMTrader.step", "the harness's LLM trader"),
    ("augment/llm_choice.py", "request_value", "the fail-closed decision call"),
    ("baseagent/trace.py", "Trace.__init__", "the baseagent-trace/v1 builder"),
    ("baseagent/capability.py", "Endowment.augmented", "putting the LLM capability in an endowment"),
    ("augment/validity.py", "mechanism_report", "the validity gates"),
]


def esc(s) -> str:
    return html.escape("" if s is None else str(s), quote=True)


def code(s) -> str:
    s = esc(s)
    s = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", s)
    return re.sub(r"`([^`]+)`", r"<code>\1</code>", s)


def load(n):
    return json.loads((DATA / n).read_text())


def chip(depth: int) -> str:
    return f'<span class="chip d-{DEPTH_ID[depth]}">{DEPTH_LABEL[depth]}</span>'


def ev_list(evs) -> str:
    items = []
    for e in evs:
        loc = esc(e["path"]) + (f":{esc(e['lines'])}" if e.get("lines") else "")
        items.append(f"<li><code>{loc}</code>{' — ' + code(e['note']) if e.get('note') else ''}</li>")
    return f"<ul class='ev'>{''.join(items)}</ul>" if items else ""


def tokens(matrix, trace) -> dict:
    base = [r for r in matrix if r["depth"] >= 0]
    def calls(run, mod, fn):
        return sum(f["calls"] for f in trace["runs"][run]["by_module"].get(mod, []) if f["function"] == fn)
    tk = {"n_total": len(base), "n_native": sum(r["depth"] == 3 for r in base), "n_adapted": sum(r["depth"] == 2 for r in base),
          "n_parallel": sum(r["depth"] == 1 for r in base), "n_unused": sum(r["depth"] == 0 for r in base),
          "t_submissions": calls("control", "models/zi_traders.py", "Market.submit_bid") + calls("control", "models/zi_traders.py", "Market.submit_ask"),
          "t_draws": calls("control", "baseagent/model.py", "RNGStream.randint"),
          "t_llm": calls("llm_stub", "experiments/agenticcapital_production/decider.py", "Decider.decide")}
    words = {0: "none", 1: "one", 2: "two", 3: "three", 4: "four", 5: "five", 6: "six", 7: "seven", 8: "eight", 9: "nine"}
    return {k: (words[v] if k.startswith("n_") and k != "n_total" and v in words else f"{v:,}") for k, v in tk.items()}


def fill(obj, tk):
    if isinstance(obj, str):
        def sub(m):
            if m.group(1) not in tk:
                sys.exit(f"unknown token ${{{m.group(1)}}}")
            return tk[m.group(1)]
        return re.sub(r"\$\{(\w+)\}", sub, obj)
    if isinstance(obj, list):
        return [fill(x, tk) for x in obj]
    if isinstance(obj, dict):
        return {k: fill(v, tk) for k, v in obj.items()}
    return obj


def validate(matrix, gaps, pathway, claims, scale):
    ids = {r["id"] for r in matrix}
    bad = []
    for r in matrix:
        if r["depth"] not in DEPTH_ID:
            bad.append(f"{r['id']}: depth {r['depth']}")
        if not r.get("evidence"):
            bad.append(f"{r['id']}: no evidence")
        if r["id"] not in SHORT:
            bad.append(f"{r['id']}: no map label")
    for g in gaps:
        bad += [f"{g['id']}: unknown component {c}" for c in g["components"] if c not in ids]
        if not g.get("evidence"):
            bad.append(f"{g['id']}: no evidence")
    for p in pathway:
        bad += [f"step {p['n']}: unknown component {c}" for c in p["components"] if c not in ids]
    for c in claims["supportable"] + claims["avoid"]:
        bad += [f"claim: unknown component {x}" for x in c["components"] if x not in ids]
    placed = {m for _, k, ms in BANDS if k == "c" for m in ms}
    bad += [f"{i}: not on the map" for i in ids - placed]
    if [l["level"] for l in scale["levels"]] != [3, 2, 1, 0, -1]:
        bad.append("depth scale must be 3..0 then -1 (hosted)")
    return bad


def svg_map(matrix, desc) -> str:
    by = {r["id"]: r for r in matrix}
    W, x0, label_w, gap, bh, row_gap = 1000, 8, 220, 8, 56, 12
    y = 8
    parts = []
    for title, kind, members in BANDS:
        n = len(members)
        avail = W - x0 - label_w - 8
        bw = min(170, (avail - gap * (n - 1)) / n)
        tl = title.split("|")
        ty0 = y + bh / 2 + 4 - (len(tl) - 1) * 8
        parts.append(f'<text class="m-band" x="{x0}" y="{ty0:.1f}">'
                     + "".join(f'<tspan x="{x0}" dy="{0 if j == 0 else 16}">{esc(s)}</tspan>' for j, s in enumerate(tl)) + "</text>")
        for i, m in enumerate(members):
            bx = x0 + label_w + i * (bw + gap)
            if kind == "exp":
                lines, cls, sub, tip = m, "m-exp", "", " ".join(m)
            else:
                r = by[m]
                lines, cls = SHORT[m], f"m-{DEPTH_ID[r['depth']]}"
                sub = DEPTH_LABEL[r["depth"]]
                tip = f"{m}: {r['component']} — {DEPTH_LABEL[r['depth']]}"
            dash = ' stroke-dasharray="5 4"' if kind != "exp" and by[m]["depth"] == 0 else ""
            link_open = (f'<a href="#{m}" aria-label="{esc(m)}, {esc(by[m]["component"].replace("`", ""))}: '
                         f'{DEPTH_LABEL[by[m]["depth"]]}. Go to its table row.">' if kind != "exp" else "")
            link_close = "</a>" if kind != "exp" else ""
            ty = y + (bh / 2 - (len(lines) - 1) * 7 - (5 if sub else 0))
            texts = "".join(f'<tspan x="{bx + bw / 2:.1f}" dy="{0 if j == 0 else 14}">{esc(t)}</tspan>' for j, t in enumerate(lines))
            subtxt = f'<text class="m-sub {cls}-t" x="{bx + bw / 2:.1f}" y="{y + bh - 8:.1f}" text-anchor="middle">{esc(sub)}</text>' if sub else ""
            parts.append(f'{link_open}<g><title>{esc(tip)}</title><rect class="{cls}" x="{bx:.1f}" y="{y}" width="{bw:.1f}" height="{bh}" rx="6"{dash}/>'
                         f'<text class="m-lab {cls}-t" x="{bx + bw / 2:.1f}" y="{ty + 4:.1f}" text-anchor="middle">{texts}</text>{subtxt}</g>{link_close}')
        y += bh + row_gap
    return (f'<svg class="map" viewBox="0 0 {W} {y}" role="group" aria-labelledby="map-title" aria-describedby="map-desc">'
            f'<title id="map-title">Integration map</title><desc id="map-desc">{esc(desc)}</desc>{"".join(parts)}</svg>')


def render():
    scale, matrix, paths = load("depth-scale.json"), load("integration-matrix.json")["rows"], load("decision-paths.json")["paths"]
    pathway, gaps, claims = load("pathway.json"), load("gaps.json")["gaps"], load("paper-claims.json")
    meta, audit, trace, imp = load("report-meta.json"), load("report-audit.json"), load("runtime-trace.json"), load("import-graph.json")
    bad = validate(matrix, gaps, pathway["steps"] if isinstance(pathway, dict) else pathway, claims, scale)
    if bad:
        sys.exit("VALIDATION FAILED (fail-closed):\n  " + "\n  ".join(bad))
    tk = tokens(matrix, trace)
    meta = fill(meta, tk)
    counts = {k: sum(1 for r in matrix if r["depth"] == k) for k in (3, 2, 1, 0, -1)}
    nbase = sum(counts[k] for k in (3, 2, 1, 0))
    tiles = "".join(f'<div class="tile"><div class="n">{counts[k]}</div><div class="l">components judged {chip(k)}</div></div>' for k in (3, 2, 1, 0))
    tiles += f'<div class="tile"><div class="n">{counts[-1]}</div><div class="l">{chip(-1)}: experiment code in baseAgent\'s repository</div></div>'
    scale_rows = "".join(f"<dt>{chip(l['level'])}</dt><dd>{code(l['meaning'])}</dd>" for l in scale["levels"])
    scale_rule = code(scale.get("rule", ""))
    legend = " ".join(chip(k) for k in (3, 2, 1, 0, -1)) + ' <span class="small">· plain grey: Experiment 1\'s own code · dashed: not used</span>'
    desc = (f"{nbase} baseAgent components: {counts[3]} Native, {counts[2]} Adapted, {counts[1]} Parallel, {counts[0]} Not used; "
            f"plus {counts[-1]} hosted. The table in Component by component gives the same information.")

    mrows = "".join(
        f'<tr id="{esc(r["id"])}" data-depth="{r["depth"]}"><td><code>{esc(r["id"])}</code><br><span class="small">{esc(r["layer"])}</span></td>'
        f'<td><strong>{code(r["component"])}</strong><br><span class="small">{code(r["provides"])}</span></td>'
        f'<td>{chip(r["depth"])}</td>'
        f'<td>{code(r["use"])}'
        + (f'<p class="deliberate"><strong>Deliberate design:</strong> {code(r["deliberate"])}</p>' if r.get("deliberate") else "")
        + f'<p class="small"><strong>At runtime:</strong> {code(r["runtime"])}. <strong>Checked by:</strong> {code(r["verified"])}.</p>'
        f'<p class="small"><strong>For a scholar:</strong> {code(r["scholar_note"])}</p>{ev_list(r["evidence"])}</td></tr>'
        for r in sorted(matrix, key=lambda r: r["id"]))

    def path_html(p):
        rows = "".join(f'<li><span class="who w-{esc(s["who"].split()[0])}">{esc(s["who"])}</span> {code(s["what"])}'
                       f'<span class="small"> · <code>{esc(s["where"])}</code> · {code(s["calls"])}</span></li>' for s in p["steps"])
        return f'<div class="path"><h3>{esc(p["title"])}</h3><ol class="steps">{rows}</ol></div>'

    tr_rows = []
    layers = ["baseagent core", "models/zi_traders", "augment", "production layer", "experiment1/sim"]
    names = {"baseagent core": "baseAgent core", "models/zi_traders": "baseAgent market (models/zi_traders.py)",
             "augment": "baseAgent augmentation", "production layer": "Production layer", "experiment1/sim": "Experiment 1 simulation"}
    for l in layers:
        c = trace["runs"]["control"]["by_layer"].get(l, {"functions": 0, "calls": 0})
        m = trace["runs"]["llm_stub"]["by_layer"].get(l, {"functions": 0, "calls": 0})
        tr_rows.append(f'<tr><th scope="row">{esc(names[l])}</th><td class="num">{c["functions"]}</td><td class="num">{c["calls"]:,}</td>'
                       f'<td class="num">{m["functions"]}</td><td class="num">{m["calls"]:,}</td></tr>')
    ran = {(mod, f["function"]) for run in trace["runs"].values() for mod, fs in run["by_module"].items() for f in fs}
    never = "".join(f"<li><code>{esc(fn)}</code> ({esc(what)}, <code>{esc(mod)}</code>)</li>"
                    for mod, fn, what in NEVER_CANDIDATES if (mod, fn) not in ran)
    exp_imports = sorted({e["module"] for e in imp["edges"] if e["kind"] == "source" and e["from_component"].startswith("experiment1")})

    routes = "".join(f'<div class="route"><h3>{esc(r["title"])}</h3><p>{code(r["what"])}</p></div>' for r in pathway["routes"])
    pathway = pathway["steps"]
    steps = "".join(
        f'<li class="pstep"><h3>{esc(s["title"])}</h3><dl class="kv"><dt>Use</dt><dd>{code(s["api"])}</dd>'
        f'<dt>Documented</dt><dd>{code(s["documented"])}</dd><dt>Experiment 1</dt><dd>{code(s["experiment1"])}</dd>'
        f'<dt>Advice</dt><dd>{code(s["advice"])}</dd></dl><p class="small">Components: '
        + " ".join(f'<a href="#{c}"><code>{c}</code></a>' for c in s["components"]) + "</p></li>" for s in pathway)

    gap_html = "".join(
        f'<article class="gap p-{esc(g["priority"])}" id="{esc(g["id"])}"><header><span class="kid">{esc(g["id"])}</span> '
        f'<span class="pri">{esc(g["priority"].capitalize())} priority</span><h3>{code(g["title"])}</h3></header>'
        f'<p>{code(g["finding"])}</p><p><strong>Recommendation.</strong> {code(g["recommendation"])}</p>'
        f'<p class="small"><strong>When:</strong> {code(g["timing"])}</p>'
        f'<p class="small">Decision: {esc(g["owner"])} · Components: ' + " ".join(f'<a href="#{c}"><code>{c}</code></a>' for c in g["components"])
        + f"</p>{ev_list(g['evidence'])}</article>" for g in gaps)

    sup = "".join(f'<li>{code(c["claim"])}{ev_list(c["evidence"])}</li>' for c in claims["supportable"])
    avoid = "".join(f'<li>{code(c["claim"])} <span class="small">{code(c["why"])}</span></li>' for c in claims["avoid"])
    ra = "".join(f'<tr><td><code>{esc(x["id"])}</code></td><td>{esc(x["by"])}</td><td>{code(x["finding"])}</td><td>{code(x["revision"])}</td></tr>' for x in audit["items"])
    prose = lambda k: "".join(f"<p>{code(p)}</p>" for p in meta[k])  # noqa: E731

    summary = {"depth_counts": {DEPTH_LABEL[k]: v for k, v in counts.items()}, "components": len(matrix), "baseagent_components": nbase, "gaps": len(gaps),
               "pathway_steps": len(pathway), "trace_runs": list(trace["runs"])}
    (DATA / "report-summary.json").write_text(json.dumps(summary, indent=1) + "\n")
    t = (ROOT / "scripts" / "report_template.html").read_text()
    fills = {
        "TITLE": esc(meta["title"]), "SUBTITLE": esc(meta["subtitle"]), "DATE": esc(meta["date"]), "STATUS": code(meta["status"]),
        "SUMMARY": prose("summary"), "TILES": tiles, "SCALEINTRO": code(meta["scale_intro"]), "SCALE": scale_rows,
        "MAPINTRO": code(meta["map_intro"]), "MAP": svg_map(matrix, desc), "LEGEND": legend, "SCALERULE": scale_rule,
        "ROUTES": routes, "NROWS": f"{len(matrix)} rows: {nbase} baseAgent components and {counts[-1]} hosted", "MATRIX": mrows, "TRACEINTRO": code(meta["trace_intro"]),
        "TRACE": "".join(tr_rows), "NEVER": never, "IMPORTS": ", ".join(f"<code>{esc(m)}</code>" for m in exp_imports),
        "PATHSINTRO": code(meta["paths_intro"]), "PATHS": "".join(path_html(p) for p in paths),
        "PATHWAYINTRO": code(meta["pathway_intro"]), "PATHWAY": steps, "GAPS": gap_html,
        "PAPERINTRO": code(meta["paper_intro"]), "PARAGRAPH": code(meta["paper_paragraph"]), "SUPPORT": sup, "AVOID": avoid,
        "METHOD": prose("method"), "LIMITS": "".join(f"<li>{code(x)}</li>" for x in meta["limitations"]),
        "FILES": "".join(f"<li><code>{esc(f['path'])}</code>: {esc(f['what'])}</li>" for f in meta["files"]),
        "AUDIT": ra, "DATA": json.dumps(summary).replace("</", "<\\/"),
    }
    for k, v in fills.items():
        t = t.replace("{{" + k + "}}", v)
    left = re.findall(r"\{\{[A-Z]+\}\}", t)
    if left:
        sys.exit(f"unfilled placeholders: {left}")
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(t)
    print(f"ok: {len(matrix)} rows {summary['depth_counts']}, {len(gaps)} gaps, {len(pathway)} steps -> {OUT}")


if __name__ == "__main__":
    render()
