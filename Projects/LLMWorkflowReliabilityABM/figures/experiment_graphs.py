#!/usr/bin/env python3
"""
Authoritative source for the LLMWorkflowReliabilityABM experiment process diagrams.

Emits four SVGs that share ONE fixed-coordinate 8-stage backbone so the three planned
experiments (RQ1/RQ2/RQ3, from 02-experimental-protocol-and-method.md) can be compared at a
glance: every graph places the same stages at the same coordinates, and ONLY the active path
changes between them.

Visual encoding (constant across all graphs):
  - solid + colored  = stage/arm ACTIVE in this experiment
  - dashed + grey    = present-but-INACTIVE (shows what changed vs the other experiments)
  - green            = C0 parity anchor (C0 == no-harness, prediction P1)
  - amber            = this experiment's PRIMARY contrast / prediction
  - SHADOW / IN-LOOP = sampling-mode badge, top-right

Run:  python3 experiment_graphs.py
No third-party dependencies (pure-stdlib string generation) — auto-layout engines are avoided
on purpose because they would move nodes when arms toggle, defeating positional comparison.
"""
from pathlib import Path

# ----------------------------------------------------------------------------------------------
# Palette / geometry (shared)
# ----------------------------------------------------------------------------------------------
W, H = 1200, 980
FULL_X, FULL_W = 90, 1020            # full-width backbone bars
COL_W, COL_GAP = 234, 28             # condition-arm columns
COLS = [FULL_X + i * (COL_W + COL_GAP) for i in range(4)]   # C0, C1, C1', C2 left edges
BIN_W, BIN_GAP = 326, 21             # 3-bin / 3-metric boxes
TRI = [FULL_X + i * (BIN_W + BIN_GAP) for i in range(3)]

C = dict(
    active_fill="#eef2ff", active_stroke="#3b4cca", active_text="#1e1b4b",
    ghost_fill="#f4f4f5", ghost_stroke="#d0d0d6", ghost_text="#a1a1aa",
    anchor_fill="#ecfdf5", anchor_stroke="#0f9d6e", anchor_text="#064e3b",
    amber_fill="#fef3c7", amber_stroke="#d69e2e", amber_text="#713f12",
    bar_fill="#f8fafc", bar_stroke="#64748b", bar_text="#0f172a",
    edge="#4b5563", edge_ghost="#d0d0d6", ink="#0f172a", sub="#475569",
)
FONT = ('font-family="-apple-system,BusinessSans,Segoe UI,Helvetica,Arial,sans-serif"')


def esc(s):
    return (s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))


def wrap(text, maxchars):
    words, lines, cur = text.split(), [], ""
    for w in words:
        if len(cur) + len(w) + 1 <= maxchars:
            cur = (cur + " " + w).strip()
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def style(state):
    if state == "active":
        return C["active_fill"], C["active_stroke"], C["active_text"], "none", 2
    if state == "anchor":
        return C["anchor_fill"], C["anchor_stroke"], C["anchor_text"], "none", 2
    if state == "amber":
        return C["amber_fill"], C["amber_stroke"], C["amber_text"], "none", 2.4
    if state == "bar":
        return C["bar_fill"], C["bar_stroke"], C["bar_text"], "none", 1.6
    return C["ghost_fill"], C["ghost_stroke"], C["ghost_text"], "4 3", 1.4  # ghost


def box(x, y, w, h, title, sub, state, tsize=13, ssize=10.5, maxc=None):
    fill, stroke, tcol, dash, sw = style(state)
    maxc = maxc or int((w - 20) / (ssize * 0.56))
    out = [f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="9" fill="{fill}" '
           f'stroke="{stroke}" stroke-width="{sw}" stroke-dasharray="{dash}"/>']
    cx = x + w / 2
    out.append(f'<text x="{cx}" y="{y+19}" text-anchor="middle" {FONT} font-size="{tsize}" '
               f'font-weight="700" fill="{tcol}">{esc(title)}</text>')
    ly = y + 19 + ssize + 5
    for line in wrap(sub, maxc):
        out.append(f'<text x="{cx}" y="{ly}" text-anchor="middle" {FONT} font-size="{ssize}" '
                   f'fill="{tcol}">{esc(line)}</text>')
        ly += ssize + 2.5
    return "\n".join(out)


def edge(x1, y1, x2, y2, active=True, label=None, dash_extra=None):
    col = C["edge"] if active else C["edge_ghost"]
    dash = dash_extra if dash_extra else ("none" if active else "4 3")
    mk = "arrow" if active else "arrowg"
    s = [f'<path d="M {x1} {y1} L {x2} {y2}" fill="none" stroke="{col}" '
         f'stroke-width="{2 if active else 1.3}" stroke-dasharray="{dash}" marker-end="url(#{mk})"/>']
    if label:
        mx, my = (x1 + x2) / 2, (y1 + y2) / 2
        s.append(f'<text x="{mx}" y="{my-4}" text-anchor="middle" {FONT} font-size="10" '
                 f'fill="{col if active else C["ghost_text"]}">{esc(label)}</text>')
    return "\n".join(s)


def curved_feedback(active):
    """In-loop next-tick feedback edge: applied-action band back up to the decision seam (left)."""
    col = C["amber_stroke"] if active else C["edge_ghost"]
    dash = "none" if active else "5 4"
    mk = "arrowA" if active else "arrowg"
    w = 2.4 if active else 1.3
    # from left of bin band (y~562) sweeping left and up to left of seam bar (y~176)
    path = "M 90 560 C 34 560 34 176 90 176"
    s = [f'<path d="{path}" fill="none" stroke="{col}" stroke-width="{w}" '
         f'stroke-dasharray="{dash}" marker-end="url(#{mk})"/>']
    tcol = C["amber_text"] if active else C["ghost_text"]
    s.append(f'<text x="30" y="368" text-anchor="middle" {FONT} font-size="10.5" '
             f'font-weight="{700 if active else 400}" fill="{tcol}" '
             f'transform="rotate(-90 30 368)">next tick — IN-LOOP feedback</text>')
    return "\n".join(s)


def badge(mode):
    # mode: 'SHADOW' | 'IN-LOOP' | 'NEUTRAL'
    if mode == "SHADOW":
        fill, stroke, tcol, txt = "#e0f2fe", "#0284c7", "#075985", "SHADOW sampling"
    elif mode == "IN-LOOP":
        fill, stroke, tcol, txt = C["amber_fill"], C["amber_stroke"], C["amber_text"], "IN-LOOP drive"
    else:
        fill, stroke, tcol, txt = "#f1f5f9", "#94a3b8", "#475569", "all arms · reference"
    x, y, w, h = 946, 24, 220, 34
    return (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="17" fill="{fill}" '
            f'stroke="{stroke}" stroke-width="1.8"/>'
            f'<text x="{x+w/2}" y="{y+22}" text-anchor="middle" {FONT} font-size="13" '
            f'font-weight="700" fill="{tcol}">{esc(txt)}</text>')


def band_label(y, text, prefix):
    return (f'<text x="{FULL_X}" y="{y}" {FONT} font-size="11.5" font-weight="700" '
            f'fill="{C["sub"]}">{esc(prefix)}</text>'
            f'<text x="{FULL_X+150}" y="{y}" {FONT} font-size="10.5" fill="{C["sub"]}">{esc(text)}</text>')


# ----------------------------------------------------------------------------------------------
# Per-experiment configuration — the ONLY thing that varies between graphs
# ----------------------------------------------------------------------------------------------
# arms:    dict key C0/C1/C1p/C2 -> state
# metric:  dict membership/distributional/aggregate -> state
# bins:    dict i/ii/iii -> state (which bins are emphasized as active read-outs)
# ff:      fail_closed/fail_open states
EXPERIMENTS = {
    "experiment-00-baseline-structure": dict(
        title="Baseline structure — shared experiment skeleton",
        subtitle="LLMWorkflowReliabilityABM · every RQ graph reuses these stages & coordinates",
        badge="NEUTRAL", is_baseline=True, feedback=False,
        arms=dict(C0="anchor", C1="active", C1p="active", C2="active"),
        ff=dict(fc="active", fo="active"),
        bins=dict(i="active", ii="active", iii="active"),
        metric=dict(membership="active", distributional="active", aggregate="active"),
        endpoint=("Endpoint varies by experiment",
                  "per-context null · C1'->C2 contrast · attribution regression · KS/χ² · FDR · nested CIs"),
        endpoint_state="bar", preds="P1  P2  P3  P4  P5",
    ),
    "experiment-rq1-reliability-profile": dict(
        title="RQ1 — Reliability profile",
        subtitle="Rate of legal & rule-consistent actions, by model tier and rule content",
        badge="SHADOW", is_baseline=False, feedback=False,
        arms=dict(C0="anchor", C1="active", C1p="ghost", C2="ghost"),
        ff=dict(fc="active", fo="ghost"),
        bins=dict(i="active", ii="active", iii="active"),
        metric=dict(membership="active", distributional="active", aggregate="ghost"),
        endpoint=("Bin-(i) rate vs per-context null  (optimal-set ÷ legal-set size)",
                  "context-weighted · stochastic seams: KS/χ² vs uniform · exploratory cells under FDR"),
        endpoint_state="amber", preds="P2 (comparison ≫ null; arithmetic-C1 at null)   P5 (stochastic distributional)",
    ),
    "experiment-rq2-tool-decomposition": dict(
        title="RQ2 — Tool decomposition",
        subtitle="Does moving arithmetic into a tool (model only SELECTS) recover rule-consistency?",
        badge="SHADOW", is_baseline=False, feedback=False,
        arms=dict(C0="anchor", C1="active", C1p="active", C2="active"),
        ff=dict(fc="active", fo="ghost"),
        bins=dict(i="active", ii="active", iii="active"),
        metric=dict(membership="active", distributional="ghost", aggregate="ghost"),
        endpoint=("Primary contrast  C1'->C2  (format-controlled tool test)",
                  "C1->C2 reported separately as joint arithmetic+format effect · exploratory under FDR"),
        endpoint_state="amber", preds="P3 (large bin-(i) recovery on arithmetic rule; ≈0 on comparison rules)",
    ),
    "experiment-rq3-aggregate-consequence": dict(
        title="RQ3 — Aggregate consequence",
        subtitle="Unreliable execution → deviation from the fixed-rule baseline; attributed to failure vs policy",
        badge="IN-LOOP", is_baseline=False, feedback=True,
        run_sub="IN-LOOP drives 4 WIRED seams (Sugarscape single-good · Schelling · ZI · Axtell) — Sugarscape EXCHANGE = shadow-only (§2) · seed s · temp=0",
        seam_sub="once-per-tick seam · in-loop wired: comparison/argmax (Rule-M, Axtell) ▸ stochastic (Schelling, ZI)   ·   arithmetic (Cobb-Douglas) = SHADOW-only, no wired agent (§2)",
        arms=dict(C0="anchor", C1="active", C1p="ghost", C2="ghost"),
        ff=dict(fc="amber", fo="amber"),
        bins=dict(i="ghost", ii="active", iii="active"),
        metric=dict(membership="ghost", distributional="ghost", aggregate="active"),
        endpoint=("Aggregate deviation vs C0  +  attribution regression on bin-(ii) share",
                  "fail-open − fail-closed gap · fallback-rate covariate · nested CIs (seed × LLM) · wired seams only"),
        endpoint_state="amber", preds="P1 (parity)   P4 (bin-(ii) drives deviation; fail-open ≫ fail-closed)",
    ),
}


def render(name, cfg):
    P = []
    P.append(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" '
             f'height="{H}" {FONT}>')
    P.append('<defs>'
             '<marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" '
             'markerHeight="7" orient="auto-start-reverse"><polygon points="0,0 10,5 0,10" '
             f'fill="{C["edge"]}"/></marker>'
             '<marker id="arrowg" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" '
             'markerHeight="7" orient="auto-start-reverse"><polygon points="0,0 10,5 0,10" '
             f'fill="{C["edge_ghost"]}"/></marker>'
             '<marker id="arrowA" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" '
             'markerHeight="7" orient="auto-start-reverse"><polygon points="0,0 10,5 0,10" '
             f'fill="{C["amber_stroke"]}"/></marker>'
             '</defs>')
    P.append(f'<rect x="0" y="0" width="{W}" height="{H}" fill="#ffffff"/>')

    # ---- header
    P.append(f'<text x="{FULL_X}" y="34" {FONT} font-size="20" font-weight="800" '
             f'fill="{C["ink"]}">{esc(cfg["title"])}</text>')
    P.append(f'<text x="{FULL_X}" y="55" {FONT} font-size="12" fill="{C["sub"]}">'
             f'{esc(cfg["subtitle"])}</text>')
    P.append(badge(cfg["badge"]))

    # ---- ① seed-controlled ABM run (sub-text overridable per experiment; RQ3 scopes in-loop seams)
    run_sub = cfg.get("run_sub",
                      "5 ABMs (Sugarscape single & exchange · Schelling · ZI-traders · Axtell firms) · seed s · temp=0 · pinned model snapshot")
    P.append(box(FULL_X, 76, FULL_W, 52,
                 "①  SEED-CONTROLLED ABM RUN", run_sub,
                 "bar", tsize=13.5, maxc=150))
    # ---- ② decision seam
    seam_sub = cfg.get("seam_sub",
                       "once-per-tick seam · rule content: comparison/argmax  ▸  arithmetic (Cobb-Douglas)  ▸  stochastic (Schelling/ZI)")
    P.append(box(FULL_X, 150, FULL_W, 52,
                 "②  DECISION SEAM  →  context x", seam_sub,
                 "bar", tsize=13.5, maxc=150))
    P.append(edge(FULL_X + FULL_W/2, 128, FULL_X + FULL_W/2, 150, True))

    # ---- condition arms (row header + 4 columns)
    P.append(band_label(232, "the manipulation — arms active in THIS experiment are solid/colored; dashed-grey = present but inactive",
                        "CONDITIONS"))
    arm_specs = [
        ("C0", "C0 · PLACEBO", "rule in code (minimal_decide) — byte-identical to no-harness"),
        ("C1", "C1 · NO-TOOL", "LLM handed the rule; COMPUTES any arithmetic itself"),
        ("C1p", "C1' · FORMAT CTRL", "pre-computed TABLE layout, leaves ONE arithmetic step to the model"),
        ("C2", "C2 · WITH-TOOL", "tool pre-computes quantities; LLM only SELECTS (collapses to argmax task)"),
    ]
    ay, ah = 246, 70
    for cx, (key, t, s) in zip(COLS, arm_specs):
        P.append(box(cx, ay, COL_W, ah, t, s, cfg["arms"][key], tsize=12.5, ssize=10, maxc=34))
        act = cfg["arms"][key] in ("active", "anchor", "amber")
        P.append(edge(cx + COL_W/2, 202, cx + COL_W/2, ay, act))
        P.append(edge(cx + COL_W/2, ay + ah, cx + COL_W/2, 330, act))

    # ---- ③ validity gate + fallback
    fc, fo = cfg["ff"]["fc"], cfg["ff"]["fo"]
    fc_on = fc in ("active", "amber"); fo_on = fo in ("active", "amber")
    fc_txt = "fail-CLOSED (illegal→fallback to rule, 0 deviation)"
    fo_txt = "fail-OPEN (illegal→marked no-op / nearest-legal projection)"
    gate_state = "bar"
    P.append(box(FULL_X, 330, FULL_W, 56,
                 "③  VALIDITY GATE + FALLBACK  ·  S4 tags RAN → MOVED → WHY",
                 "fallback sub-factor:   " +
                 (fc_txt if fc_on else "fail-closed") + "   ▸   " +
                 (fo_txt if fo_on else "fail-open"),
                 gate_state, tsize=13, maxc=150))
    # highlight fallback arms as small pills under the gate
    fx = FULL_X + 8
    for lab, on, hot in [("fail-closed", fc_on, fc == "amber"), ("fail-open", fo_on, fo == "amber")]:
        pf, ps, pt = ((C["amber_fill"], C["amber_stroke"], C["amber_text"]) if hot else
                      ((C["active_fill"], C["active_stroke"], C["active_text"]) if on else
                       (C["ghost_fill"], C["ghost_stroke"], C["ghost_text"])))
        dash = "none" if on else "4 3"
        P.append(f'<rect x="{fx}" y="392" width="118" height="22" rx="11" fill="{pf}" '
                 f'stroke="{ps}" stroke-width="1.4" stroke-dasharray="{dash}"/>'
                 f'<text x="{fx+59}" y="407" text-anchor="middle" {FONT} font-size="10.5" '
                 f'font-weight="700" fill="{pt}">{esc(lab)}</text>')
        fx += 126
    P.append(edge(FULL_X + FULL_W/2, 386, FULL_X + FULL_W/2, 430, True))

    # ---- ④ 3-bin classification
    P.append(band_label(446, "every LLM-touched decision → exactly one bin (by the APPLIED action)",
                        "④ ATTRIBUTION"))
    bin_specs = [
        ("i", "(i) FOLLOW", "model-decided ∧ in the rule's optimal set"),
        ("ii", "(ii) LEGAL-SUBOPTIMAL", "model-decided ∧ legal ¬optimal — sole fail-closed deviation source"),
        ("iii", "(iii) ILLEGAL / REFUSED", "fail-closed → fallback (0 dev) · fail-open → no-op / projected"),
    ]
    by, bh = 460, 64
    for tx, (key, t, s) in zip(TRI, bin_specs):
        st = cfg["bins"][key]
        # colorize bins by role when active
        st2 = st
        P.append(box(tx, by, BIN_W, bh, t, s, st2, tsize=12.5, ssize=10, maxc=46))
    # single fan edge from gate to bin band center
    P.append(edge(FULL_X + FULL_W/2, 430, FULL_X + FULL_W/2, by, True))

    # ---- metric band
    P.append(band_label(556, "rule-consistency & aggregate read-outs — active metric(s) for this experiment are solid",
                        "⑤ METRICS"))
    met_specs = [
        ("membership", "MEMBERSHIP rule-consistency", "bin-(i) rate vs per-context null (optimal-set ÷ legal-set size)"),
        ("distributional", "DISTRIBUTIONAL", "KS / χ² of LLM choice distribution vs rule's uniform (stochastic seams)"),
        ("aggregate", "AGGREGATE deviation", "distance of emergent series from C0 (native signal per ABM)"),
    ]
    my, mh = 570, 64
    met_keys = ["membership", "distributional", "aggregate"]
    for tx, (key, t, s) in zip(TRI, met_specs):
        P.append(box(tx, my, BIN_W, mh, t, s, cfg["metric"][key], tsize=12.5, ssize=10, maxc=46))
        act = cfg["metric"][key] in ("active", "amber")
        # edge from corresponding bin box down to metric box
        P.append(edge(tx + BIN_W/2, by + bh, tx + BIN_W/2, my, act))

    # ---- ⑥ endpoint statistic + prediction
    et, es = cfg["endpoint"]
    P.append(box(FULL_X, my + mh + 30, FULL_W, 62,
                 et, es, cfg["endpoint_state"], tsize=13, maxc=150))
    # converge edges from the 3 metric boxes into endpoint — solid where that metric is active
    for tx, key in zip(TRI, met_keys):
        act = cfg["metric"][key] in ("active", "amber")
        P.append(edge(tx + BIN_W/2, my + mh, FULL_X + FULL_W/2, my + mh + 30, act))
    ey = my + mh + 30
    P.append(f'<text x="{FULL_X}" y="{ey+90}" {FONT} font-size="11.5" font-weight="700" '
             f'fill="{C["amber_text"]}">Pre-registered predictions:  <tspan font-weight="400" '
             f'fill="{C["sub"]}">{esc(cfg["preds"])}</tspan></text>')

    # ---- parity anchor footnote
    P.append(f'<rect x="{FULL_X}" y="{ey+104}" width="16" height="16" rx="4" '
             f'fill="{C["anchor_fill"]}" stroke="{C["anchor_stroke"]}" stroke-width="1.6"/>')
    P.append(f'<text x="{FULL_X+24}" y="{ey+116}" {FONT} font-size="10.5" fill="{C["anchor_text"]}">'
             f'C0 ≡ no-harness — parity gate (P1) anchors zero deviation; C0 present in every experiment.</text>')

    # ---- in-loop feedback edge (RQ3 only active)
    P.append(curved_feedback(cfg["feedback"]))

    # ---- legend (baseline only)
    if cfg["is_baseline"]:
        lx, ly = 700, ey + 100
        P.append(f'<rect x="{lx}" y="{ly}" width="410" height="86" rx="8" fill="#ffffff" '
                 f'stroke="{C["ghost_stroke"]}" stroke-width="1.2"/>')
        P.append(f'<text x="{lx+14}" y="{ly+20}" {FONT} font-size="11" font-weight="700" '
                 f'fill="{C["ink"]}">Legend (same encoding in every graph)</text>')
        items = [
            (C["active_stroke"], C["active_fill"], "active in this experiment"),
            (C["ghost_stroke"], C["ghost_fill"], "present but inactive (dashed)"),
            (C["anchor_stroke"], C["anchor_fill"], "C0 parity anchor"),
            (C["amber_stroke"], C["amber_fill"], "primary contrast / prediction"),
        ]
        iy = ly + 34
        for i, (stk, fil, txt) in enumerate(items):
            col = lx + 14 + (i % 2) * 205
            row = iy + (i // 2) * 24
            P.append(f'<rect x="{col}" y="{row-11}" width="16" height="14" rx="3" fill="{fil}" '
                     f'stroke="{stk}" stroke-width="1.6"/>'
                     f'<text x="{col+22}" y="{row}" {FONT} font-size="10" '
                     f'fill="{C["sub"]}">{esc(txt)}</text>')

    P.append('</svg>')
    return "\n".join(p for p in P if p)


def main():
    outdir = Path(__file__).parent
    for name, cfg in EXPERIMENTS.items():
        svg = render(name, cfg)
        (outdir / f"{name}.svg").write_text(svg, encoding="utf-8")
        print(f"wrote {name}.svg  ({len(svg)} bytes)")


if __name__ == "__main__":
    main()
