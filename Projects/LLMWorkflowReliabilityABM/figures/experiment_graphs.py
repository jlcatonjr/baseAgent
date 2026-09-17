#!/usr/bin/env python3
"""
Authoritative source for the LLMWorkflowReliabilityABM experiment process diagrams (v2).

Design goals (from user review of v1):
  1. HUMAN INTERPRETABILITY — no state-dependent boxes. Every graph is self-contained; a box means
     the same thing wherever it appears. The family builds from the simplest case:
        map → RQ1 (simplest shadow flow) → RQ2 (shadow + condition fan) → RQ3 (in-loop extension).
  2. FAITHFULNESS to what actually executes:
        - RQ1/RQ2 are SHADOW: harvest real contexts → query the LLM → classify against the rule.
          Nothing is executed downstream, so there is NO fallback and NO feedback loop. C0 is the
          rule's in-code optimal set shown as the COMPARISON REFERENCE (and parity anchor P1).
        - RQ3 is IN-LOOP: the decision is executed in a running sim, so it genuinely has the S4
          validity gate, the fail-closed / fail-open fallback arms, and the next-tick feedback loop.
        - The arithmetic/exchange Cobb-Douglas seam has NO wired in-loop agent (02 §2) — marked
          shadow-only wherever in-loop is depicted.

Family cohesion comes from a shared VISUAL GRAMMAR (identical node shapes/colours everywhere), not
from an identical skeleton:
  indigo = LLM step · green = deterministic rule step (C0) · teal = tool step · parallelogram = data
  artifact · diamond = decision · bin chips (i green / ii amber / iii red) · amber = primary
  contrast / prediction. One legend defines the grammar and holds across all four graphs.

Run:  python3 experiment_graphs.py     (pure stdlib; no auto-layout engine, so coordinates are stable)
"""
from pathlib import Path

FONT = 'font-family="-apple-system,BusinessSans,Segoe UI,Helvetica,Arial,sans-serif"'
COL = dict(
    ink="#0f172a", sub="#475569",
    proc_f="#ffffff", proc_s="#64748b",
    llm_f="#eef2ff", llm_s="#3b4cca", llm_t="#1e1b4b",
    rule_f="#ecfdf5", rule_s="#0f9d6e", rule_t="#064e3b",
    tool_f="#f0fdfa", tool_s="#0d9488", tool_t="#134e4a",
    data_f="#eef2f7", data_s="#64748b",
    amber_f="#fef3c7", amber_s="#d69e2e", amber_t="#713f12",
    end_f="#f1f5f9", end_s="#334155",
    bin_i_f="#ecfdf5", bin_i_s="#0f9d6e", bin_i_t="#064e3b",
    bin_ii_f="#fef3c7", bin_ii_s="#d69e2e", bin_ii_t="#713f12",
    bin_iii_f="#fef2f2", bin_iii_s="#dc2626", bin_iii_t="#7f1d1d",
    edge="#475569", amber_edge="#c07d10", frame="#94a3b8",
)
KIND = {  # kind -> (fill, stroke, text, tag)
    "proc": (COL["proc_f"], COL["proc_s"], COL["ink"], None),
    "llm": (COL["llm_f"], COL["llm_s"], COL["llm_t"], "LLM"),
    "rule": (COL["rule_f"], COL["rule_s"], COL["rule_t"], "rule · C0"),
    "tool": (COL["tool_f"], COL["tool_s"], COL["tool_t"], "tool"),
    "data": (COL["data_f"], COL["data_s"], COL["ink"], None),
    "amber": (COL["amber_f"], COL["amber_s"], COL["amber_t"], None),
    "endpoint": (COL["end_f"], COL["end_s"], COL["ink"], None),
}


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


def node(x, y, w, h, title, sub="", kind="proc", tsize=13, ssize=10.3, maxc=None):
    fill, stroke, tcol, tag = KIND[kind]
    maxc = maxc or int((w - 20) / (ssize * 0.55))
    out = []
    if kind == "data":  # parallelogram
        sk = 13
        out.append(f'<path d="M {x+sk} {y} L {x+w} {y} L {x+w-sk} {y+h} L {x} {y+h} Z" '
                   f'fill="{fill}" stroke="{stroke}" stroke-width="1.6"/>')
    else:
        sw = 2.4 if kind == "amber" else 1.7
        out.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="9" fill="{fill}" '
                   f'stroke="{stroke}" stroke-width="{sw}"/>')
    cx = x + w / 2
    if tag:
        tw = 10 + len(tag) * 6.2
        out.append(f'<rect x="{x+w-tw-8}" y="{y+7}" width="{tw}" height="16" rx="8" '
                   f'fill="{stroke}" opacity="0.14"/>'
                   f'<text x="{x+w-tw/2-8}" y="{y+19}" text-anchor="middle" {FONT} '
                   f'font-size="9.5" font-weight="700" fill="{stroke}">{esc(tag)}</text>')
    ty = y + (20 if sub else h/2 + 4)
    out.append(f'<text x="{cx}" y="{ty}" text-anchor="middle" {FONT} font-size="{tsize}" '
               f'font-weight="700" fill="{tcol}">{esc(title)}</text>')
    ly = ty + ssize + 5
    for line in wrap(sub, maxc):
        out.append(f'<text x="{cx}" y="{ly}" text-anchor="middle" {FONT} font-size="{ssize}" '
                   f'fill="{tcol}">{esc(line)}</text>')
        ly += ssize + 2.6
    return "\n".join(out)


def diamond(cx, cy, w, h, label):
    p = f"M {cx} {cy-h/2} L {cx+w/2} {cy} L {cx} {cy+h/2} L {cx-w/2} {cy} Z"
    return (f'<path d="{p}" fill="{COL["amber_f"]}" stroke="{COL["amber_s"]}" stroke-width="2"/>'
            f'<text x="{cx}" y="{cy+4}" text-anchor="middle" {FONT} font-size="12.5" '
            f'font-weight="700" fill="{COL["amber_t"]}">{esc(label)}</text>')


def bin_chips(cx, y, tags=("i", "ii", "iii"), scale=1.0):
    """3 outcome chips centered on cx. Returns svg."""
    specs = {
        "i": ("(i) FOLLOW", "in optimal set", "bin_i"),
        "ii": ("(ii) LEGAL-SUBOPT", "legal, not optimal", "bin_ii"),
        "iii": ("(iii) ILLEGAL/REFUSED", "off the legal set", "bin_iii"),
    }
    cw, ch, gap = 176 * scale, 40, 12
    total = len(tags) * cw + (len(tags) - 1) * gap
    x0 = cx - total / 2
    out = []
    for i, t in enumerate(tags):
        title, sub, k = specs[t]
        x = x0 + i * (cw + gap)
        out.append(f'<rect x="{x}" y="{y}" width="{cw}" height="{ch}" rx="7" '
                   f'fill="{COL[k+"_f"]}" stroke="{COL[k+"_s"]}" stroke-width="1.6"/>'
                   f'<text x="{x+cw/2}" y="{y+17}" text-anchor="middle" {FONT} font-size="10.5" '
                   f'font-weight="700" fill="{COL[k+"_t"]}">{esc(title)}</text>'
                   f'<text x="{x+cw/2}" y="{y+31}" text-anchor="middle" {FONT} font-size="9" '
                   f'fill="{COL[k+"_t"]}">{esc(sub)}</text>')
    return "\n".join(out), (x0, x0 + total)


def edge(x1, y1, x2, y2, label=None, kind="solid", lx=None, ly=None):
    if kind == "amber":
        col, mk, w, dash = COL["amber_edge"], "arrowA", 2.4, "none"
    elif kind == "dash":
        col, mk, w, dash = COL["edge"], "arrow", 1.5, "5 4"
    else:
        col, mk, w, dash = COL["edge"], "arrow", 1.8, "none"
    s = [f'<path d="M {x1} {y1} L {x2} {y2}" fill="none" stroke="{col}" stroke-width="{w}" '
         f'stroke-dasharray="{dash}" marker-end="url(#{mk})"/>']
    if label:
        mx = lx if lx is not None else (x1 + x2) / 2
        my = ly if ly is not None else (y1 + y2) / 2
        tw = 8 + len(label) * 6
        s.append(f'<rect x="{mx-tw/2}" y="{my-11}" width="{tw}" height="15" rx="4" '
                 f'fill="#ffffff" opacity="0.9"/>'
                 f'<text x="{mx}" y="{my}" text-anchor="middle" {FONT} font-size="10" '
                 f'fill="{col}">{esc(label)}</text>')
    return "\n".join(s)


def elbow(x1, y1, x2, y2, label=None, kind="solid"):
    """Right-angle connector: down/across. Uses a polyline via two edges (last carries arrow)."""
    col = COL["amber_edge"] if kind == "amber" else COL["edge"]
    mk = "arrowA" if kind == "amber" else "arrow"
    w = 2.4 if kind == "amber" else 1.8
    midy = (y1 + y2) / 2
    path = f"M {x1} {y1} L {x1} {midy} L {x2} {midy} L {x2} {y2}"
    s = [f'<path d="{path}" fill="none" stroke="{col}" stroke-width="{w}" marker-end="url(#{mk})"/>']
    if label:
        s.append(f'<text x="{(x1+x2)/2}" y="{midy-5}" text-anchor="middle" {FONT} font-size="10" '
                 f'fill="{col}">{esc(label)}</text>')
    return "\n".join(s)


def badge(mode, W):
    modes = {
        "SHADOW": ("#e0f2fe", "#0284c7", "#075985", "SHADOW — offline scoring"),
        "IN-LOOP": (COL["amber_f"], COL["amber_s"], COL["amber_t"], "IN-LOOP — runs the sim"),
        "MAP": ("#f1f5f9", "#94a3b8", "#475569", "family map"),
    }
    fill, stroke, tcol, txt = modes[mode]
    w = 22 + len(txt) * 7.2
    x, y, h = W - w - 40, 24, 34
    return (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="17" fill="{fill}" '
            f'stroke="{stroke}" stroke-width="1.8"/>'
            f'<text x="{x+w/2}" y="{y+22}" text-anchor="middle" {FONT} font-size="12.5" '
            f'font-weight="700" fill="{tcol}">{esc(txt)}</text>')


def header(title, subtitle):
    return (f'<text x="40" y="34" {FONT} font-size="20" font-weight="800" fill="{COL["ink"]}">'
            f'{esc(title)}</text>'
            f'<text x="40" y="55" {FONT} font-size="12" fill="{COL["sub"]}">{esc(subtitle)}</text>')


def preds_line(x, y, text):
    return (f'<text x="{x}" y="{y}" {FONT} font-size="11.5" font-weight="700" '
            f'fill="{COL["amber_t"]}">Pre-registered predictions:  '
            f'<tspan font-weight="400" fill="{COL["sub"]}">{esc(text)}</tspan></text>')


def c0_note(x, y, txt="C0 = the rule applied in code — the comparison reference, and the parity anchor (P1)."):
    return (f'<rect x="{x}" y="{y-11}" width="15" height="15" rx="4" fill="{COL["rule_f"]}" '
            f'stroke="{COL["rule_s"]}" stroke-width="1.5"/>'
            f'<text x="{x+23}" y="{y}" {FONT} font-size="10.3" fill="{COL["rule_t"]}">{esc(txt)}</text>')


def legend(x, y):
    items = [
        (COL["llm_s"], COL["llm_f"], "LLM step"),
        (COL["rule_s"], COL["rule_f"], "deterministic rule (C0)"),
        (COL["tool_s"], COL["tool_f"], "tool (pre-computes)"),
        (COL["data_s"], COL["data_f"], "data artifact"),
        (COL["amber_s"], COL["amber_f"], "primary contrast / prediction"),
        (COL["bin_i_s"], COL["bin_i_f"], "outcome bin (i/ii/iii)"),
    ]
    out = [f'<rect x="{x}" y="{y}" width="318" height="118" rx="8" fill="#ffffff" '
           f'stroke="{COL["frame"]}" stroke-width="1.1"/>',
           f'<text x="{x+14}" y="{y+20}" {FONT} font-size="11" font-weight="700" '
           f'fill="{COL["ink"]}">Visual grammar (same in every graph)</text>']
    iy = y + 40
    for i, (stk, fil, txt) in enumerate(items):
        col = x + 14 + (i % 2) * 156
        row = iy + (i // 2) * 24
        out.append(f'<rect x="{col}" y="{row-11}" width="15" height="14" rx="3" fill="{fil}" '
                   f'stroke="{stk}" stroke-width="1.6"/>'
                   f'<text x="{col+21}" y="{row}" {FONT} font-size="9.6" fill="{COL["sub"]}">'
                   f'{esc(txt)}</text>')
    return "\n".join(out)


def frame(x, y, w, h, label):
    return (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="12" fill="none" '
            f'stroke="{COL["frame"]}" stroke-width="1.6" stroke-dasharray="7 5"/>'
            f'<rect x="{x+14}" y="{y-11}" width="{22+len(label)*6.6}" height="22" rx="11" '
            f'fill="#ffffff" stroke="{COL["frame"]}" stroke-width="1.2"/>'
            f'<text x="{x+25+len(label)*3.3}" y="{y+4}" text-anchor="middle" {FONT} '
            f'font-size="11" font-weight="700" fill="{COL["sub"]}">{esc(label)}</text>')


def svg_open(W, H):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" '
            f'height="{H}" {FONT}>'
            '<defs>'
            f'<marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" '
            f'markerHeight="7" orient="auto-start-reverse"><polygon points="0,0 10,5 0,10" '
            f'fill="{COL["edge"]}"/></marker>'
            f'<marker id="arrowA" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" '
            f'markerHeight="7" orient="auto-start-reverse"><polygon points="0,0 10,5 0,10" '
            f'fill="{COL["amber_edge"]}"/></marker>'
            '</defs>'
            f'<rect x="0" y="0" width="{W}" height="{H}" fill="#ffffff"/>')


# ==============================================================================================
#  GRAPH 0 — family map
# ==============================================================================================
def g_map():
    W, H = 1020, 672
    P = [svg_open(W, H),
         header("Experiment family — how the three studies relate",
                "Read left→right, simplest first: RQ1 and RQ2 share a shadow primitive; RQ3 adds execution."),
         badge("MAP", W)]
    # run
    P.append(node(360, 78, 300, 52, "Seed-controlled ABM run", "5 ABMs · pure rule · seed s", "proc"))
    # shadow primitive frame
    P.append(frame(60, 168, 560, 150, "SHADOW measurement primitive (offline)"))
    P.append(node(78, 196, 168, 60, "Harvest contexts {x}", "real seam snapshots", "data", ssize=9.6, maxc=24))
    P.append(node(266, 196, 158, 60, "Query the LLM", "under a condition", "llm", ssize=9.6, maxc=22))
    P.append(node(444, 196, 160, 60, "Classify vs rule", "→ 3 outcome bins", "proc", ssize=9.6, maxc=22))
    P.append(edge(246, 226, 266, 226))
    P.append(edge(424, 226, 444, 226))
    chips, _ = bin_chips(342, 272, scale=0.62)
    P.append(chips)
    # in-loop extension frame (right)
    P.append(frame(650, 168, 320, 270, "IN-LOOP extension (runs the sim)"))
    P.append(node(668, 200, 284, 96,
                  "RQ3 · Aggregate consequence",
                  "reuse the seam + classifier, but EXECUTE each action in a running sim — adds the S4 "
                  "gate, fail-closed / fail-open fallback, and a next-tick feedback loop.", "amber",
                  tsize=12.5, ssize=9.8, maxc=40))
    P.append(node(668, 312, 284, 54,
                  "→ aggregate deviation vs C0",
                  "attributed to the bin-(ii) share (not follow-rate)", "endpoint", tsize=11.5, ssize=9.5, maxc=44))
    P.append(f'<text x="810" y="392" text-anchor="middle" {FONT} font-size="9.6" '
             f'fill="{COL["amber_t"]}">wired seams only — exchange / arithmetic (Cobb-Douglas)</text>')
    P.append(f'<text x="810" y="405" text-anchor="middle" {FONT} font-size="9.6" '
             f'fill="{COL["amber_t"]}">has no wired in-loop agent → shadow-only (§2)</text>')
    # siblings below the shadow primitive
    P.append(node(80, 356, 250, 80, "RQ1 · Reliability profile",
                  "condition C1; vary rule content (comparison vs arithmetic) → bin-(i) rate vs the "
                  "per-context null, or KS/χ² for stochastic seams.", "proc", tsize=12.5, ssize=9.6, maxc=40))
    P.append(node(350, 356, 250, 80, "RQ2 · Tool decomposition",
                  "same contexts, vary the condition C1 / C1′ / C2 → does offloading arithmetic to a "
                  "tool recover bin-(i)? (contrast C1′→C2).", "proc", tsize=12.5, ssize=9.6, maxc=40))
    # arrows
    P.append(edge(450, 130, 480, 168, kind="solid"))          # run -> shadow frame top (clear of the pill)
    P.append(edge(600, 130, 920, 168, kind="solid"))          # run -> in-loop frame top (clear of the pill)
    P.append(edge(205, 318, 205, 356, "instantiate"))         # primitive -> RQ1 (vertical)
    P.append(edge(475, 318, 475, 356, "instantiate"))         # primitive -> RQ2 (vertical)
    # reading guide + legend
    P.append(f'<text x="40" y="486" {FONT} font-size="11.5" font-weight="700" fill="{COL["sub"]}">'
             f'Reading order:  <tspan font-weight="400">RQ1 (simplest)  →  RQ2 (adds the C1/C1′/C2 fan)  →  '
             f'RQ3 (adds execution + feedback).</tspan></text>')
    P.append(c0_note(40, 510, "C0 = the rule in code — the per-decision comparison reference (shadow), and the zero of aggregate deviation / parity anchor P1 (RQ3)."))
    P.append(legend(662, 542))
    P.append("</svg>")
    return "\n".join(p for p in P if p)


# ==============================================================================================
#  GRAPH 1 — RQ1 reliability profile (simplest shadow flow)
# ==============================================================================================
def g_rq1():
    W, H = 920, 738
    cx = 300
    P = [svg_open(W, H),
         header("RQ1 — Reliability profile  (the simplest experiment)",
                "How reliably does an LLM follow a fixed ABM rule? Score its answer against the rule."),
         badge("SHADOW", W)]
    P.append(node(120, 78, 360, 50, "① Seed-controlled ABM run — pure rule", "5 ABMs · seed s · temp=0", "proc", maxc=52))
    P.append(node(120, 150, 360, 54, "② Harvest decision contexts {x}", "real seam snapshots; deterministic, no LLM", "data", maxc=48))
    P.append(node(120, 226, 360, 60, "③ Ask the LLM to apply the rule",
                  "condition C1 — the model COMPUTES any arithmetic itself · one context at a time · k-fold, temp=0",
                  "llm", ssize=9.8, maxc=50))
    # rule reference (right)
    P.append(node(520, 226, 300, 60, "The rule's optimal set",
                  "computed deterministically in code — the reference the answer is scored against", "rule",
                  ssize=9.6, maxc=40))
    # classifier
    P.append(node(120, 320, 360, 48, "④ Classify the answer against the optimal set", "", "proc", maxc=52))
    P.append(edge(300, 128, 300, 150))
    P.append(edge(300, 204, 300, 226))
    P.append(edge(300, 286, 300, 320))
    P.append(elbow(670, 286, 430, 320))  # rule -> classifier
    # bins
    chips, _ = bin_chips(cx, 386)
    P.append(chips)
    P.append(edge(300, 368, 300, 386))
    # endpoint
    P.append(node(120, 452, 700, 66, "⑤ Reliability profile",
                  "deterministic seams: bin-(i) rate vs the per-context null (optimal-set ÷ legal-set size) · "
                  "stochastic seams (Schelling, ZI): KS / χ² of the choice distribution vs the rule's uniform · "
                  "reported by model tier × rule content", "endpoint", ssize=9.8, maxc=104))
    P.append(edge(300, 426, 300, 452))
    P.append(preds_line(40, 556, "P2 (comparison rules ≫ null; arithmetic-C1 sits at the null)   ·   P5 (stochastic seams depart from uniform)"))
    P.append(c0_note(40, 582))
    P.append(legend(586, 602))
    P.append("</svg>")
    return "\n".join(p for p in P if p)


# ==============================================================================================
#  GRAPH 2 — RQ2 tool decomposition (shadow flow + condition fan)
# ==============================================================================================
def g_rq2():
    W, H = 980, 745
    cx = W / 2
    P = [svg_open(W, H),
         header("RQ2 — Tool decomposition  (RQ1 + a condition fan)",
                "Same shadow flow as RQ1, but vary how the arithmetic is handled: compute vs offload to a tool."),
         badge("SHADOW", W)]
    P.append(node(cx-180, 78, 360, 50, "① Seed-controlled ABM run — pure rule", "5 ABMs · seed s · temp=0", "proc", maxc=52))
    P.append(node(cx-180, 150, 360, 52, "② Harvest decision contexts {x}", "real seam snapshots (shared across all conditions)", "data", maxc=50))
    P.append(edge(cx, 128, cx, 150))
    # step-3 bar (a real node, so the fan connects to an object instead of crossing a floating label)
    P.append(node(40, 216, 900, 32, "③ Ask the LLM under each condition — same harvested contexts, same rule", "", "proc", tsize=11.5))
    P.append(edge(cx, 202, cx, 216))
    # three conditions — orthogonal vertical drops from the bar (no diagonal fan across the label)
    cw = 280
    xs = [40, 350, 660]
    centers = [x + cw/2 for x in xs]
    conds = [
        ("C1 · model COMPUTES", "handed the rule; computes the arithmetic itself", "llm"),
        ("C1′ · TABLE + 1 step", "pre-computed table layout, but leaves ONE arithmetic step (format control)", "llm"),
        ("C2 · tool → SELECT", "a tool pre-computes the quantities; the model only selects (argmax)", "tool"),
    ]
    for x, c, (t, s, k) in zip(xs, centers, conds):
        P.append(node(x, 270, cw, 62, t, s, k, tsize=12, ssize=9.5, maxc=42))
        P.append(edge(c, 248, c, 270))                          # bar -> condition (vertical)
        P.append(node(x, 358, cw, 44, "④ classify → bin-(i) rate", "scored vs the rule's optimal set (C0)", "proc", tsize=11, ssize=9.2, maxc=44))
        P.append(edge(c, 332, c, 358))                          # condition -> classify (vertical)
    # contrast endpoint — condition columns already sit above it, so drop straight verticals in
    P.append(node(cx-330, 456, 660, 74, "⑤ Primary contrast   C1′ → C2   (clean, format-controlled tool test)",
                  "measures whether SELECTION is a reliable primitive once arithmetic is offloaded · "
                  "the C1 → C2 gap is reported separately as the JOINT arithmetic + format effect", "amber",
                  tsize=12.5, ssize=9.8, maxc=92))
    for i, c in enumerate(centers):
        P.append(edge(c, 402, c, 456, kind="amber" if i == 1 else "solid"))  # classify -> contrast (vertical)
    P.append(preds_line(40, 572, "P3 (large bin-(i) recovery on the arithmetic rule; ≈ 0 change on comparison rules)"))
    P.append(c0_note(40, 598))
    P.append(legend(646, 620))
    P.append("</svg>")
    return "\n".join(p for p in P if p)


# ==============================================================================================
#  GRAPH 3 — RQ3 aggregate consequence (in-loop extension)
# ==============================================================================================
def g_rq3():
    W, H = 1020, 920
    P = [svg_open(W, H),
         header("RQ3 — Aggregate consequence  (the in-loop extension)",
                "Now the LLM DRIVES the agents. Execute each decision, let errors propagate, measure the emergent deviation."),
         badge("IN-LOOP", W)]
    P.append(node(250, 78, 520, 56, "① Instantiate the ABM with LLM-driven agents at the WIRED seams",
                  "single-good Rule-M · Schelling · ZI · Axtell  —  exchange / arithmetic (Cobb-Douglas) is NOT wired → shadow-only (§2)",
                  "proc", ssize=9.8, maxc=104))
    # loop frame
    P.append(frame(60, 168, 940, 352, "per tick · per agent  (repeats until the period boundary)"))
    # nodes: Observe & Decide on the left spine; diamond centered; fallback stack on the right;
    #        Apply directly BELOW the diamond so `yes` is a clean vertical.
    P.append(node(110, 196, 230, 50, "② Observe context x", "the agent's scoped view", "data", tsize=12, ssize=9.4, maxc=34))
    P.append(node(110, 278, 230, 54, "③ LLM decides", "condition C1 — applies the seam's rule", "llm", tsize=12, ssize=9.4, maxc=34))
    P.append(diamond(470, 305, 124, 88, "legal?"))
    P.append(node(630, 252, 310, 46, "fail-CLOSED → apply the rule", "correct action · 0 deviation (masks the error)", "rule", tsize=11, ssize=9.2, maxc=46))
    P.append(node(630, 316, 310, 46, "fail-OPEN → no-op / nearest-legal", "the execution error is allowed to propagate", "amber", tsize=11, ssize=9.2, maxc=46))
    P.append(node(350, 444, 240, 52, "④ Apply action → world updates", "", "proc", tsize=11.5, maxc=34))
    # ① -> Observe: orthogonal elbow that clears the frame pill (drops in, then left into Observe)
    P.append(f'<path d="M 510 134 L 510 188 L 225 188 L 225 196" fill="none" stroke="{COL["edge"]}" '
             f'stroke-width="1.8" marker-end="url(#arrow)"/>')
    # in-loop edges (all orthogonal; nothing crosses the diamond or the yes-line)
    P.append(edge(225, 246, 225, 278))                       # observe -> decide
    P.append(edge(340, 305, 408, 305))                       # decide -> diamond (left vertex)
    P.append(edge(470, 349, 470, 444, "yes · legal", lx=512, ly=402))   # diamond bottom -> apply top (clean vertical)
    P.append(edge(532, 305, 630, 275))                       # no -> fail-closed
    P.append(edge(532, 305, 630, 339))                       # no -> fail-open
    P.append(f'<text x="560" y="296" {FONT} font-size="10" fill="{COL["edge"]}">illegal / refused</text>')
    # fallback arms return via a shared right-hand channel into Apply's RIGHT edge (never crosses diamond/yes)
    P.append(f'<path d="M 940 275 L 975 275 L 975 470 L 590 470" fill="none" stroke="{COL["edge"]}" '
             f'stroke-width="1.8" marker-end="url(#arrow)"/>')
    P.append(f'<path d="M 940 339 L 975 339 L 975 470" fill="none" stroke="{COL["edge"]}" stroke-width="1.8"/>')
    # feedback loop: Apply left -> far-left gutter -> up -> Observe left
    P.append(f'<path d="M 350 470 L 40 470 L 40 221 L 110 221" fill="none" stroke="{COL["amber_edge"]}" '
             f'stroke-width="2.4" marker-end="url(#arrowA)"/>')
    P.append(f'<text x="52" y="345" text-anchor="middle" {FONT} font-size="10.5" font-weight="700" '
             f'fill="{COL["amber_t"]}" transform="rotate(-90 52 345)">next tick — feedback</text>')
    # bin annotation (below the fallback stack, inside the frame, clear of the return channel)
    P.append(f'<text x="630" y="392" {FONT} font-size="9.8" fill="{COL["sub"]}">each executed action → bin (i / ii / iii);</text>')
    P.append(f'<text x="630" y="406" {FONT} font-size="9.8" fill="{COL["sub"]}">(ii) always deviates; (iii) only under fail-open.</text>')
    # after loop
    P.append(node(250, 550, 520, 48, "⑤ Emergent series (each ABM's native signal)", "segregation · efficiency / price · firm-size · carrying capacity", "data", ssize=9.6, maxc=98))
    P.append(node(250, 622, 520, 48, "⑥ Aggregate deviation vs the C0 series", "C0 = no-harness trajectory (parity anchor, P1) — anchors zero", "proc", ssize=9.6, maxc=98))
    P.append(node(180, 694, 660, 66, "⑦ Attribution — regress the deviation on the bin-(ii) share",
                  "fallback-rate covariate · fail-open − fail-closed gap (how much the guard masks) · nested CIs (sim seed × LLM sampling)",
                  "amber", ssize=9.8, maxc=96))
    P.append(edge(510, 520, 510, 550))                       # loop exit -> emergent series
    P.append(edge(510, 598, 510, 622))
    P.append(edge(510, 670, 510, 694))
    P.append(preds_line(40, 786, "P1 (C0 ≡ no-harness, byte-identical)   ·   P4 (the bin-(ii) share drives deviation; fail-open ≫ fail-closed)"))
    P.append(c0_note(40, 812, "C0 = no-harness trajectory — the parity anchor (P1) and the zero of deviation."))
    P.append(legend(688, 784))
    P.append("</svg>")
    return "\n".join(p for p in P if p)


GRAPHS = {
    "experiment-00-map": g_map,
    "experiment-rq1-reliability-profile": g_rq1,
    "experiment-rq2-tool-decomposition": g_rq2,
    "experiment-rq3-aggregate-consequence": g_rq3,
}
OBSOLETE = ["experiment-00-baseline-structure.svg"]  # v1 file removed by this generator


def main():
    outdir = Path(__file__).parent
    for name, fn in GRAPHS.items():
        svg = fn()
        (outdir / f"{name}.svg").write_text(svg, encoding="utf-8")
        print(f"wrote {name}.svg  ({len(svg)} bytes)")
    for stale in OBSOLETE:
        p = outdir / stale
        if p.exists():
            p.unlink()
            print(f"removed obsolete {stale}")


if __name__ == "__main__":
    main()
