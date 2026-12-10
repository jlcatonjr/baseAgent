#!/usr/bin/env python3
"""Deterministic directed WORKFLOW graphs for each BASE (no-LLM) baseAgent model.

Renders one control-flow DAG per model — the per-tick pipeline (perceive -> decide-by-rule -> act ->
update, plus decision branches) — as a fixed-coordinate SVG. PURE STDLIB, NO auto-layout engine, so the
output bytes are stable across runs (a double-run byte-diff is the determinism gate). The visual grammar
mirrors Projects/LLMWorkflowReliabilityABM/figures/experiment_graphs.py so the base-model graphs and the
experiment graphs read as one family.

Each SPEC node carries an explicit (row, lane) so layout is a pure function of the spec — no randomness,
no measurement, no time. The green "decide-rule" node marks the deterministic decision an LLM would stand
in for (the workflow the LLM must reproduce).

Run:  python3 viz/model_workflow_graphs.py      # writes viz/docs/workflow-graphs/<model>.svg
"""
from pathlib import Path

FONT = 'font-family="-apple-system,BusinessSans,Segoe UI,Helvetica,Arial,sans-serif"'
COL = dict(
    ink="#0f172a", sub="#475569",
    proc_f="#ffffff", proc_s="#64748b",                       # perceive / plain step
    rule_f="#ecfdf5", rule_s="#0f9d6e", rule_t="#064e3b",     # decide-by-rule (the LLM-replaceable node)
    act_f="#eef2ff", act_s="#3b4cca", act_t="#1e1b4b",        # act / mutate world
    upd_f="#f0fdfa", upd_s="#0d9488", upd_t="#134e4a",        # update / metric
    loop_f="#f8fafc", loop_s="#94a3b8", loop_t="#334155",     # loop frame
    amber_f="#fef3c7", amber_s="#d69e2e", amber_t="#713f12",  # decision diamond
    edge="#475569", frame="#94a3b8",
)
KIND = {  # kind -> (fill, stroke, text, tag)
    "perceive": (COL["proc_f"], COL["proc_s"], COL["ink"], "perceive"),
    "rule":     (COL["rule_f"], COL["rule_s"], COL["rule_t"], "decide · rule"),
    "act":      (COL["act_f"], COL["act_s"], COL["act_t"], "act"),
    "update":   (COL["upd_f"], COL["upd_s"], COL["upd_t"], "update"),
    "loop":     (COL["loop_f"], COL["loop_s"], COL["loop_t"], "loop"),
    "proc":     (COL["proc_f"], COL["proc_s"], COL["ink"], None),
}

# ----- layout constants (fixed => deterministic) --------------------------------------------------
NW, NH = 280, 66          # node box (wider + taller so wrapped titles never clip)
ROW_H = 120               # vertical pitch per row
LANE_W = 320              # horizontal pitch per lane
TOP = 108                 # first row y (below header)
MARGIN = 44
TSIZE = 12.5              # node title font
SSIZE = 9.6               # node sub font
LEG_W, LEG_H = 404, 96    # legend box (placed at the bottom, never over content)


def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def wrap(text, maxc):
    words, lines, cur = text.split(), [], ""
    for w in words:
        if len(cur) + len(w) + 1 <= maxc:
            cur = (cur + " " + w).strip()
        else:
            lines.append(cur); cur = w
    if cur:
        lines.append(cur)
    return lines


def node_box(x, y, w, h, title, sub="", kind="proc"):
    """A node. Kind is conveyed by COLOUR (defined in the legend) — no in-box tag chip, so nothing
    overlaps the title. Title wraps to as many lines as needed; the title+sub block is vertically
    centred so the box never clips its text."""
    fill, stroke, tcol, _ = KIND[kind]
    cx = x + w / 2
    tlines = wrap(title, max(6, int((w - 22) / (TSIZE * 0.60))))
    slines = wrap(sub, max(6, int((w - 22) / (SSIZE * 0.55)))) if sub else []
    th = len(tlines) * (TSIZE + 3)
    sh = len(slines) * (SSIZE + 2.4)
    top = y + (h - th - sh) / 2 + TSIZE
    out = [f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="9" fill="{fill}" '
           f'stroke="{stroke}" stroke-width="1.7"/>']
    ly = top
    for line in tlines:
        out.append(f'<text x="{cx}" y="{ly}" text-anchor="middle" {FONT} font-size="{TSIZE}" '
                   f'font-weight="700" fill="{tcol}">{esc(line)}</text>')
        ly += TSIZE + 3
    ly += 1
    for line in slines:
        out.append(f'<text x="{cx}" y="{ly}" text-anchor="middle" {FONT} font-size="{SSIZE}" '
                   f'fill="{tcol}">{esc(line)}</text>')
        ly += SSIZE + 2.4
    return "\n".join(out)


def diamond(cx, cy, w, h, label, sub=""):
    p = f"M {cx} {cy-h/2} L {cx+w/2} {cy} L {cx} {cy+h/2} L {cx-w/2} {cy} Z"
    out = [f'<path d="{p}" fill="{COL["amber_f"]}" stroke="{COL["amber_s"]}" stroke-width="2"/>',
           f'<text x="{cx}" y="{cy+4}" text-anchor="middle" {FONT} font-size="11.5" '
           f'font-weight="700" fill="{COL["amber_t"]}">{esc(label)}</text>']
    if sub:  # branch note, placed BELOW the diamond so it never overlaps the shape
        out.append(f'<text x="{cx}" y="{cy+h/2+13}" text-anchor="middle" {FONT} font-size="9.2" '
                   f'fill="{COL["sub"]}">{esc(sub)}</text>')
    return "\n".join(out)


def edge(x1, y1, x2, y2, label=None, dash=False, lx=None, ly=None):
    d = "5 4" if dash else "none"
    s = [f'<path d="M {x1} {y1} L {x2} {y2}" fill="none" stroke="{COL["edge"]}" '
         f'stroke-width="1.8" stroke-dasharray="{d}" marker-end="url(#arrow)"/>']
    if label:
        mx = lx if lx is not None else (x1 + x2) / 2
        my = ly if ly is not None else (y1 + y2) / 2
        tw = 8 + len(label) * 6
        s.append(f'<rect x="{mx-tw/2}" y="{my-11}" width="{tw}" height="15" rx="4" '
                 f'fill="#ffffff" opacity="0.92"/>'
                 f'<text x="{mx}" y="{my}" text-anchor="middle" {FONT} font-size="10" '
                 f'fill="{COL["edge"]}">{esc(label)}</text>')
    return "\n".join(s)


def elbow(x1, y1, x2, y2, label=None, dash=False):
    d = "5 4" if dash else "none"
    midy = (y1 + y2) / 2
    path = f"M {x1} {y1} L {x1} {midy} L {x2} {midy} L {x2} {y2}"
    s = [f'<path d="{path}" fill="none" stroke="{COL["edge"]}" stroke-width="1.8" '
         f'stroke-dasharray="{d}" marker-end="url(#arrow)"/>']
    if label:
        s.append(f'<text x="{(x1+x2)/2}" y="{midy-5}" text-anchor="middle" {FONT} '
                 f'font-size="10" fill="{COL["edge"]}">{esc(label)}</text>')
    return "\n".join(s)


def svg_open(W, H):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" '
            f'height="{H}" {FONT}><defs>'
            f'<marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" '
            f'markerHeight="7" orient="auto-start-reverse"><polygon points="0,0 10,5 0,10" '
            f'fill="{COL["edge"]}"/></marker></defs>'
            f'<rect x="0" y="0" width="{W}" height="{H}" fill="#ffffff"/>')


def header(title, subtitle):
    return (f'<text x="40" y="36" {FONT} font-size="20" font-weight="800" fill="{COL["ink"]}">'
            f'{esc(title)}</text>'
            f'<text x="40" y="58" {FONT} font-size="12" fill="{COL["sub"]}">{esc(subtitle)}</text>')


def legend(x, y):
    items = [("perceive", "perceive world"), ("rule", "decide · rule (LLM-replaceable seam)"),
             ("act", "act on world"), ("update", "update / record metric"),
             ("loop", "per-agent / period loop"), ("proc", "◇ diamond = decision branch")]
    out = [f'<rect x="{x}" y="{y}" width="{LEG_W}" height="{LEG_H}" rx="8" fill="#ffffff" '
           f'stroke="{COL["frame"]}" stroke-width="1.1"/>',
           f'<text x="{x+16}" y="{y+21}" {FONT} font-size="11" font-weight="700" '
           f'fill="{COL["ink"]}">Visual grammar (same in every graph)</text>']
    iy = y + 42
    for i, (k, txt) in enumerate(items):
        fil, stk = KIND[k][0], KIND[k][1]
        col = x + 16 + (i % 2) * (LEG_W / 2 - 4)
        row = iy + (i // 2) * 20
        out.append(f'<rect x="{col}" y="{row-11}" width="15" height="14" rx="3" fill="{fil}" '
                   f'stroke="{stk}" stroke-width="1.6"/>'
                   f'<text x="{col+21}" y="{row}" {FONT} font-size="9.3" fill="{COL["sub"]}">'
                   f'{esc(txt)}</text>')
    return "\n".join(out)


# ==================================================================================================
#  SPECS — one per base model. Populated from the faithful per-tick extraction (file:line grounded).
#  A node: (id, kind, title, sub, row, lane)  lane 0=spine, -1=left, +1=right.
#  An edge: (from_id, to_id, label|None, dash?)  A "decision" is a node with kind marker "diamond".
#  Placeholder until the extraction lands; render_model is generic over any spec.
# ==================================================================================================
def N(id, kind, title, sub, row, lane=0, diamond=False):
    return {"id": id, "kind": kind, "title": title, "sub": sub, "row": row, "lane": lane,
            "diamond": diamond}

SPECS = {
  # ---- Schelling (models/schelling.py) — relocate branch offset into the left lane -------------
  "schelling": {
    "title": "Schelling — base workflow (no LLM)",
    "subtitle": "per tick: activate agents (random) → satisfaction test → relocate-by-rule → record",
    "nodes": [
      N("S0", "loop", "for each agent", "random activation order", 0),
      N("S1", "perceive", "count same / other neighbours", "NeighbourCensus.same_other_counts", 1),
      N("S2", "proc", "% same ≥ threshold?", "isolated ⇒ content", 2, diamond=True),
      N("S3", "perceive", "list empty cells ≤ move_radius", "NeighbourCensus.empty_cells", 3, lane=-1),
      N("S4", "rule", "pick random empty cell", "rng.choice — LLM-replaceable seam", 4, lane=-1),
      N("S5", "act", "relocate", "move_to(cell)", 5, lane=-1),
      N("S6", "update", "record segregation, unhappy", "after full sweep", 6),
    ],
    "edges": [("S0","S1"),("S1","S2"),("S2","S3","no · unhappy"),("S2","S6","yes · stay"),
              ("S3","S4"),("S4","S5"),("S5","S6")],
  },
  # ---- Sugarscape single-good base (exchange/reproduction/LLM off) -----------------------------
  "sugarscape": {
    "title": "Sugarscape (single-good) — base workflow (no LLM)",
    "subtitle": "per tick: regrow → for each agent [look → Rule-M move → eat → metabolize → die?] → reap → record",
    "nodes": [
      N("G0", "update", "Rule G: regrow sugar → capacity", "SugarField.grow", 0),
      N("G1", "loop", "for each agent", "random activation order", 1),
      N("G2", "perceive", "look N/S/E/W to vision", "SugarView.look", 2),
      N("G3", "rule", "Rule-M: max sugar → nearest → tie(rng)", "rule_m_choice — LLM-replaceable seam", 3),
      N("G4", "act", "move + harvest sugar", "move_to / harvest", 4),
      N("G5", "update", "pay metabolism", "sugar −= metabolism", 5),
      N("G6", "proc", "sugar < 0 ? ⇒ die", "mark dead (else: continue)", 6, diamond=True),
      N("G7", "update", "reap dead agents", "_reap (before reproduce)", 7),
      N("G8", "update", "record population, Gini", "collectors", 8),
    ],
    "edges": [("G0","G1"),("G1","G2"),("G2","G3"),("G3","G4"),("G4","G5"),("G5","G6"),
              ("G6","G7"),("G7","G8")],
  },
  # ---- ZI traders (models/zi_traders.py) -------------------------------------------------------
  "zi_traders": {
    "title": "ZI traders — base workflow (no LLM)",
    "subtitle": "per period: reset → each tick activate traders → random no-loss quote → post → settle → record vs CE=105",
    "nodes": [
      N("Z0", "update", "reset book + traders", "start of period", 0),
      N("Z1", "loop", "each tick: activate traders", "random order, until quiescence", 1),
      N("Z2", "proc", "active & unfilled?", "else: skip to next trader", 2, diamond=True),
      N("Z3", "rule", "draw random no-loss quote", "rng.randint in budget — LLM-replaceable seam", 3),
      N("Z4", "act", "post bid / ask to book", "submit_bid / submit_ask", 4),
      N("Z5", "act", "match & settle at standing price", "Market._execute → _settle", 5),
      N("Z6", "update", "record price; efficiency vs CE=105", "run_simulation", 6),
    ],
    "edges": [("Z0","Z1"),("Z1","Z2"),("Z2","Z3","yes"),("Z3","Z4"),("Z4","Z5"),("Z5","Z6")],
  },
  # ---- Axtell firms (models/axtell_firms.py) ---------------------------------------------------
  "axtell_firms": {
    "title": "Axtell firms — base workflow (no LLM)",
    "subtitle": "per event (agent drawn w/ replacement): enumerate firms → best-response effort → argmax welfare → commit → snapshot",
    "nodes": [
      N("A0", "loop", "draw agent (uniform, replacement)", "activations() events / period", 0),
      N("A1", "perceive", "enumerate candidate firms", "own + neighbours + startup", 1),
      N("A2", "perceive", "read each firm's conditions", "FirmView.conditions", 2),
      N("A3", "rule", "optimal_effort per candidate", "golden-section best response", 3),
      N("A4", "rule", "utility (Cobb-Douglas) per candidate", "utility()", 4),
      N("A5", "rule", "argmax welfare; collect ties → tie-break(rng)", "the LLM-replaceable firm-choice seam", 5),
      N("A6", "act", "commit (effort, firm)", "FirmRegistry.commit", 6),
      N("A7", "update", "snapshot sizes, effort, free-rider", "per-period", 7),
    ],
    "edges": [("A0","A1"),("A1","A2"),("A2","A3"),("A3","A4"),("A4","A5"),("A5","A6"),("A6","A7")],
  },
  # ---- DGA = two-good Sugarscape + Exchange + reproduction + distributed GA ---------------------
  "dga": {
    "title": "DGA (Sugarscape + Exchange) — base workflow (no LLM)",
    "subtitle": "regrow → move(welfare) → Rule-T trade → metabolize/die → reap → reproduce(distributed GA) → record",
    "nodes": [
      N("D0", "update", "Rule G: regrow sugar + spice", "SugarField.grow", 0),
      N("D1", "loop", "movement sweep (random order)", "TwoGoodSugarAgent", 1),
      N("D2", "perceive", "look: sugar, spice, distance", "ResourceView.look", 2),
      N("D3", "rule", "move: argmax Cobb-Douglas welfare", "breed-dependent — LLM-replaceable seam", 3),
      N("D4", "act", "move + harvest both goods", "harvest_both", 4),
      N("D5", "loop", "Rule T: market (≤1 neighbour)", "Market.run", 5),
      N("D6", "rule", "reservation MRS per agent", "mrs / reservation_mrs", 6),
      N("D7", "act", "price = geo-mean; settle if mutual gain", "Market._trade_pair", 7),
      N("D8", "update", "pay metabolism (both); Leontief death", "die if either good < 0", 8),
      N("D9", "update", "reap dead agents", "_reap", 9),
      N("D10", "loop", "reproduction (eligible parents)", "_reproduce", 10),
      N("D11", "proc", "can_reproduce & empty cell?", "both goods > θ·endow (else: skip)", 11, diamond=True),
      N("D12", "rule", "make_child: distributed GA", "inherit_theta, breed flip, γ/δ — GA/LLM seam", 12),
      N("D13", "act", "endow child; births++", "goods conserved", 13),
      N("D14", "update", "record pop, price, Gini, θ, basic_share", "collectors", 14),
    ],
    "edges": [("D0","D1"),("D1","D2"),("D2","D3"),("D3","D4"),("D4","D5"),("D5","D6"),("D6","D7"),
              ("D7","D8"),("D8","D9"),("D9","D10"),("D10","D11"),("D11","D12","yes"),
              ("D12","D13"),("D13","D14")],
  },
}


def layout(spec):
    """Pure geometry for a spec: canvas size, per-node rects, and the legend rect. Shared by the
    renderer and the auditor so what is drawn is exactly what is checked. Deterministic."""
    nodes = spec["nodes"]
    lanes = [n.get("lane", 0) for n in nodes]
    rows = [n["row"] for n in nodes]
    minlane, maxlane = min(lanes), max(lanes)
    ncols = (maxlane - minlane) + 1
    content_W = 2 * MARGIN + ncols * LANE_W
    # widen so the title, the subtitle, and the legend all fit without overlapping content
    need_title = 80 + len(spec["title"]) * 11.6
    need_sub = 80 + len(spec["subtitle"]) * 6.9
    W = int(max(content_W, need_title, need_sub, LEG_W + 2 * MARGIN))
    xoff = (W - content_W) / 2
    spine_x0 = MARGIN + xoff + (-minlane) * LANE_W
    content_bottom = TOP + (max(rows) + 1) * ROW_H
    leg_x = (W - LEG_W) / 2
    leg_y = content_bottom + 10
    H = int(leg_y + LEG_H + MARGIN)
    rects = {}
    for n in nodes:
        x = spine_x0 + n.get("lane", 0) * LANE_W + (LANE_W - NW) / 2
        y = TOP + n["row"] * ROW_H
        rects[n["id"]] = (x, y, NW, NH)
    return dict(W=W, H=H, rects=rects, leg=(leg_x, leg_y, LEG_W, LEG_H),
                header_box=(MARGIN, 12, max(need_title, need_sub) - 80, 52))


def render_model(spec):
    L = layout(spec)
    nodes = spec["nodes"]
    byid = {n["id"]: n for n in nodes}
    R = L["rects"]

    def cx(n): x, y, w, h = R[n["id"]]; return x + w / 2
    def top(n): return R[n["id"]][1]
    def bot(n): x, y, w, h = R[n["id"]]; return y + h

    P = [svg_open(L["W"], L["H"]), header(spec["title"], spec["subtitle"])]
    for e in spec["edges"]:
        a, b = byid[e[0]], byid[e[1]]
        label = e[2] if len(e) > 2 else None
        dash = e[3] if len(e) > 3 else False
        if a.get("lane", 0) == b.get("lane", 0):
            P.append(edge(cx(a), bot(a), cx(b), top(b), label, dash))
        else:
            P.append(elbow(cx(a), bot(a), cx(b), top(b), label, dash))
    for n in nodes:
        x, y, w, h = R[n["id"]]
        if n.get("diamond"):
            P.append(diamond(x + w / 2, y + h / 2, w, h + 6, n["title"], n.get("sub", "")))
        else:
            P.append(node_box(x, y, w, h, n["title"], n.get("sub", ""), n["kind"]))
    lx, ly, lw, lh = L["leg"]
    P.append(legend(lx, ly))
    P.append("</svg>")
    return "\n".join(P)


def _overlap(a, b):
    ax, ay, aw, ah = a; bx, by, bw, bh = b
    return ax < bx + bw and bx < ax + aw and ay < by + bh and by < ay + ah


def audit_spec(name, spec):
    """Deterministic readability audit: no node overlaps another, nothing overlaps the legend, and
    every element is inside the canvas. Returns a list of finding strings (empty = clean)."""
    L = layout(spec)
    W, H = L["W"], L["H"]
    findings = []
    rects = L["rects"]
    ids = list(rects)
    for i in range(len(ids)):
        for j in range(i + 1, len(ids)):
            if _overlap(rects[ids[i]], rects[ids[j]]):
                findings.append(f"{name}: nodes {ids[i]} & {ids[j]} overlap")
    for nid, r in rects.items():
        if _overlap(r, L["leg"]):
            findings.append(f"{name}: node {nid} overlaps the legend")
        x, y, w, h = r
        if x < 0 or y < 0 or x + w > W or y + h > H:
            findings.append(f"{name}: node {nid} is off-canvas")
    lx, ly, lw, lh = L["leg"]
    if lx < 0 or ly < 0 or lx + lw > W or ly + lh > H:
        findings.append(f"{name}: legend is off-canvas")
    return findings


def main():
    outdir = Path(__file__).resolve().parent / "docs" / "workflow-graphs"
    outdir.mkdir(parents=True, exist_ok=True)
    if not SPECS:
        print("no SPECS yet — populate SPECS after the workflow extraction")
        return
    all_findings = []
    for name, spec in SPECS.items():
        svg = render_model(spec)
        (outdir / f"{name}.svg").write_text(svg, encoding="utf-8")
        f = audit_spec(name, spec)
        all_findings += f
        print(f"wrote {name}.svg  ({len(svg)} bytes)  audit: {'CLEAN' if not f else f}")
    print("READABILITY AUDIT:", "ALL CLEAN" if not all_findings else f"{len(all_findings)} findings")


if __name__ == "__main__":
    main()
