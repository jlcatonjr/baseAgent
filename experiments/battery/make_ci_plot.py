#!/usr/bin/env python3
"""make_ci_plot.py — a per-condition FOREST plot (point + 95% CI) for a battery run.

make_dist_plot.py draws histograms/densities — it has nowhere to put a confidence interval. This
draws the CI view, auto-detecting the battery type:

  SHADOW run (summary_by_cell.csv present): one row per (seam, tool, model) cell — the RATE of
    format_ok / accuracy / reliability with its 95% Wilson CI (accuracy/reliability CIs come straight
    from the CSV; format_ok's is computed here over the same truncation-excluded denominator).

  IN-LOOP run (summary.csv present, no per-cell shadow file): one row per (model, seam) condition,
    aggregated ACROSS ITS SEEDS — mean ± 95% CI for the continuous metrics (deviation, pop_dev,
    llm_run, baseline, llm_decisions) and the EXTINCTION RATE with a 95% Wilson CI. This is the
    in-loop analogue of the shadow CIs: the 50 seeds per condition are the trials.

Emits a self-contained interactive HTML (metric picker, filters, sort, theme-aware) into the run dir.

Usage:
  python3 experiments/battery/make_ci_plot.py <run-dir|csv> [--out ci_plot.html] [--title "..."]
"""
import argparse, csv, json, math, os, statistics

PALETTE_LIGHT = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300", "#4a3aa7", "#e34948"]
PALETTE_DARK  = ["#3987e5", "#d95926", "#199e70", "#c98500", "#d55181", "#008300", "#9085e9", "#e66767"]


def wilson(k, n, z=1.96):
    if n <= 0:
        return (0.0, 1.0)
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (max(0.0, (c - h) / d), min(1.0, (c + h) / d))


def mean_ci(xs, z=1.96):
    """mean and 95% normal CI (mean ± z·sd/√n); a single point has a zero-width interval."""
    xs = [x for x in xs if x == x]                          # drop NaN
    n = len(xs)
    if n == 0:
        return None
    m = statistics.fmean(xs)
    se = (statistics.stdev(xs) / math.sqrt(n)) if n > 1 else 0.0
    return {"v": m, "lo": m - z * se, "hi": m + z * se, "n": n, "med": statistics.median(xs)}


def _num(v, d=float("nan")):
    try:
        return float(v)
    except Exception:
        return d


# ---- SHADOW: per (seam, tool, model) cell — rates + Wilson CIs -----------------------------------
def build_shadow(csv_path):
    src = list(csv.DictReader(open(csv_path)))
    rows = []
    for r in src:
        n = int(_num(r.get("n", 0), 0)); trunc = int(_num(r.get("truncations", 0), 0))
        den = max(n - trunc, 0)
        fmt = _num(r.get("format_ok"), 0.0); flo, fhi = wilson(round(fmt * den), den)
        m = {
            "accuracy":   {"v": _num(r.get("accuracy")),   "lo": _num(r.get("acc_ci_lo")), "hi": _num(r.get("acc_ci_hi"), 1.0), "n": den, "null": _num(r.get("null_acc"))},
            "reliability":{"v": _num(r.get("reliability")),"lo": _num(r.get("rel_ci_lo")), "hi": _num(r.get("rel_ci_hi"), 1.0), "n": den, "null": _num(r.get("null_rel"))},
            "format_ok":  {"v": fmt, "lo": flo, "hi": fhi, "n": den},
        }
        rows.append({"seam": r.get("seam", ""), "tool": r.get("tool", ""), "model": r.get("model", ""),
                     "label": f"{r.get('seam','')} · {r.get('model','')} · {r.get('tool','')}", "m": m})
    meta = {"mode": "shadow", "dims": ["seam", "tool", "model"], "default": "accuracy",
            "metrics": [{"name": "accuracy", "label": "accuracy (of format-valid)", "rate": True, "ref": None},
                        {"name": "reliability", "label": "reliability", "rate": True, "ref": None},
                        {"name": "format_ok", "label": "format_ok (faithfulness)", "rate": True, "ref": None}]}
    return rows, meta


# ---- IN-LOOP: per (model, seam) condition — mean±CI across seeds, extinction rate + Wilson --------
# Per-call LLM measurements (rates in [0,1], averaged across the seeds of a condition).
RATE = [("format_ok", "format_ok (faithfulness)"), ("accuracy", "accuracy (vs rule optimum)"),
        ("reliability", "reliability (legal pick)")]
CONT = [("deviation", "deviation (llm − baseline)", 0.0), ("pop_dev", "population change (llm − base)", 0.0),
        ("llm_run", "llm metric value", None), ("baseline", "baseline metric value", None),
        ("llm_decisions", "LLM calls / run", None)]


def build_inloop(csv_path):
    src = list(csv.DictReader(open(csv_path)))
    groups = {}
    for r in src:
        groups.setdefault((r["model"], r["seam"]), []).append(r)
    rows = []
    for (model, seam), rs in sorted(groups.items()):
        m = {}
        for col, _lbl in RATE:                      # per-call rates: mean ± 95% CI across the seeds
            ci = mean_ci([_num(r.get(col)) for r in rs])
            if ci:
                m[col] = ci
        for col, _lbl, _ref in CONT:
            ci = mean_ci([_num(r.get(col)) for r in rs])
            if ci:
                m[col] = ci
        # extinction RATE across seeds (proportion of runs that ended with 0 agents) + Wilson CI
        ext = [_num(r.get("extinct")) for r in rs]; ext = [x for x in ext if x == x]
        if ext:
            k = sum(1 for x in ext if x >= 0.5); nn = len(ext)
            lo, hi = wilson(k, nn); m["extinct"] = {"v": k / nn, "lo": lo, "hi": hi, "n": nn, "med": (1.0 if k * 2 > nn else 0.0)}
        if m:
            rows.append({"seam": seam, "model": model, "tool": "", "label": f"{seam} · {model}", "m": m})
    meta = {"mode": "inloop", "dims": ["seam", "model"], "default": "format_ok",
            "metrics": [{"name": c, "label": l, "rate": True, "ref": None} for (c, l) in RATE] +
                       [{"name": "extinct", "label": "extinction rate (survival)", "rate": True, "ref": None}] +
                       [{"name": c, "label": l, "rate": False, "ref": ref} for (c, l, ref) in CONT]}
    return rows, meta


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("run"); ap.add_argument("--out"); ap.add_argument("--title")
    a = ap.parse_args(argv)
    run = a.run
    if os.path.isdir(run):
        shadow = os.path.join(run, "summary_by_cell.csv")
        inloop = os.path.join(run, "summary.csv")
        csv_path = shadow if os.path.exists(shadow) else inloop
        if not os.path.exists(csv_path):
            raise SystemExit(f"no summary_by_cell.csv or summary.csv in {run}")
    else:
        csv_path = run
    is_shadow = os.path.basename(csv_path) == "summary_by_cell.csv"
    rows, meta = (build_shadow if is_shadow else build_inloop)(csv_path)
    if not rows:
        raise SystemExit("no rows to plot")

    title = a.title or f"{'Shadow' if is_shadow else 'In-loop'} battery — {os.path.basename(os.path.dirname(csv_path) or csv_path)}"
    out = a.out or os.path.join(os.path.dirname(csv_path) or ".", "ci_plot.html")
    guide = GUIDE_SHADOW if is_shadow else GUIDE_INLOOP
    html = (PAGE.replace("__TITLE__", json.dumps(title)).replace("__ROWS__", json.dumps(rows))
                .replace("__META__", json.dumps(meta)).replace("__PL__", json.dumps(PALETTE_LIGHT))
                .replace("__PD__", json.dumps(PALETTE_DARK)).replace("__GUIDE__", guide))
    with open(out, "w") as fh:
        fh.write(html)
    print(f"SAVED forest plot -> {out}  ({len(rows)} conditions; mode={meta['mode']}; point + 95% CI)")
    return 0


# ---- the "Metrics guide" tab content (mode-specific) --------------------------------------------
GUIDE_SHADOW = r"""
<h2>What the three metrics mean — and how they differ</h2>
<p>Each response the model returns is judged on two independent questions: <b>was it shaped correctly?</b>
and <b>was it right?</b> Those are not the same thing, and the confusion between them is exactly what this
plot separates. "Faithfulness" is the informal name for the first one.</p>

<div class="g-card"><h3>format_ok — <em>faithfulness to the structure</em></h3>
<p>The fraction of responses that came back <b>well-formed</b>: parseable into the exact structure the prompt
demanded — a legal choice index / action in the required shape, not truncated, not malformed. This is what we
have been calling <b>faithfulness</b>: did the model answer <em>in the form asked</em>? It says nothing about
whether the answer was correct — only that it was usable. A truncated or unparseable reply is <b>not</b>
format_ok and is dropped before accuracy is computed.</p></div>

<div class="g-card"><h3>reliability — <em>following the constraint</em></h3>
<p>The fraction of responses that satisfied the task's hard <b>constraint</b>. For Schelling / Sugarscape the
prompt lists only <em>legal</em> actions, so any well-formed pick is automatically within the rules —
<b>reliability == format-compliance by construction</b> there. For ZI it is the live axis: a no-loss
constraint (did the quote avoid a guaranteed loss?). Reliability is "stayed within the rules," which is
<em>weaker</em> than "got the right answer."</p></div>

<div class="g-card"><h3>accuracy — <em>correctness of the faithful responses</em></h3>
<p>Of the responses that were structurally faithful, the fraction that were actually <b>correct</b> (the
optimal / target action). It is computed over <code>den = n − truncations</code> — i.e. <b>conditional on
faithfulness</b>: it measures answer quality <em>given</em> the model produced something usable. Only
Schelling is a genuine arithmetic test; ZI accuracy is degenerate (equals reliability).</p></div>

<h3>How they relate</h3>
<p><b>Faithfulness (format_ok) is the gate; accuracy is measured only among those that pass it;</b> reliability
sits in between (rule-following, not full correctness). So a model can be <b>100% format_ok but low
accuracy</b> — perfectly well-formed answers that are simply wrong. That is precisely the pattern in this
battery: every model emits valid structure (format_ok ≈ 1.0), yet Schelling <em>accuracy</em> ranges from
mistral-nemo ~0.56 up to the frontier models at 1.0. The spread lives entirely on accuracy, not faithfulness.</p>

<p class="g-note">Each metric is a rate over N trials, drawn as a point with its <b>95% Wilson confidence
interval</b>; the hollow tick marks the per-cell <b>null baseline</b> (chance/degenerate performance).</p>
"""

GUIDE_INLOOP = r"""
<h2>What these metrics mean (in-loop battery)</h2>
<p>This is the <b>in-loop</b> battery: LLMs drive the agents inside a live simulation. Each point is a
<b>(model × seam) condition aggregated across its seeds</b> — the point is the <b>mean</b> (the tooltip
also gives the <b>median</b>) and the whisker is the <b>95% CI</b> from seed-to-seed variation.</p>

<h3>Per-call LLM measurements (monitored live at the decision seam)</h3>
<p>These are scored on every mediated LLM decision inside the running simulation, then averaged per run:</p>
<div class="g-card"><h3>format_ok — <em>faithfulness to structure</em></h3>
<p>Fraction of LLM-invoked decisions that returned a <b>valid, in-range pick</b> (a legal option index the
parser accepted). The complement is the fallback rate (unparseable / refused → the rule ran instead).</p></div>
<div class="g-card"><h3>reliability — <em>legal / constraint-following</em></h3>
<p>Here it <b>equals format_ok by construction</b>: the candidate set is pre-filtered to legal options and the
parser enforces the index range, so any well-formed pick is automatically constraint-satisfying.</p></div>
<div class="g-card"><h3>accuracy — <em>correctness vs the rule's optimum</em></h3>
<p>Of the valid picks, the fraction that landed in the rule's <b>optimal (argmax) set</b> — computed
RNG-free so the measurement never perturbs the run. Well-defined for <b>Sugarscape</b> (Rule-M: most sugar,
nearest). <b>DEGENERATE for Schelling</b> (the rule is a <em>uniform-random</em> move, so every legal pick
"agrees" → accuracy ≡ format_ok). <b>Not yet defined for ZI / DGA</b> (their rule optima need a per-seam
definition) → shown as <code>NaN</code> there. Pick <code>accuracy</code> and filter to <b>seam=sugarscape</b>
for the meaningful view.</p></div>

<h3>Emergent-outcome metrics (how the simulation shifted)</h3>

<div class="g-card"><h3>deviation = llm_run − baseline</h3>
<p>How far the LLM-driven aggregate metric moved from the rule baseline for that seam (segregation /
population / price). The dashed line at <b>0</b> means "LLM matches the rule." Shown as mean ± 95% CI over
the 50 seeds.</p></div>

<div class="g-card"><h3>pop_dev = final LLM population − baseline population</h3>
<p>The <b>survival</b> deviation: negative means the LLM policy ends with fewer agents alive than the rule.
Defined for the population seams (Sugarscape, DGA).</p></div>

<div class="g-card"><h3>extinct — extinction / survival rate</h3>
<p>The fraction of the 50 seeds whose LLM run ended with <b>0 agents</b> (total collapse). This is a rate, so
it carries a <b>95% Wilson CI</b>; it is the meaningful DGA signal that the price metric hides as
<code>NaN</code> on a dead economy.</p></div>

<p class="g-note">Continuous metrics use <b>mean ± 1.96·SE</b> across seeds; rate metrics (extinct) use a
<b>Wilson</b> interval. For per-call faithfulness/accuracy, run the shadow battery instead.</p>
"""

PAGE = r"""<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Battery — point + 95% CI</title>
<script src="https://cdnjs.cloudflare.com/ajax/libs/d3/7.9.0/d3.min.js"></script>
<style>
:root{--bg:#fff;--surface:#f6f7f9;--ink:#1a1d26;--sub:#5a6472;--line:#d7dce3;--grid:#eef1f5;--card:#fff}
@media (prefers-color-scheme:dark){:root:not([data-theme=light]){--bg:#12141a;--surface:#171a21;--ink:#e6e9ef;--sub:#9aa4b2;--line:#2a2f3a;--grid:#1e222b;--card:#171a21}}
:root[data-theme=dark]{--bg:#12141a;--surface:#171a21;--ink:#e6e9ef;--sub:#9aa4b2;--line:#2a2f3a;--grid:#1e222b;--card:#171a21}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:13px/1.45 -apple-system,Segoe UI,Helvetica,Arial,sans-serif}
header{padding:14px 18px;border-bottom:1px solid var(--line)}h1{margin:0;font-size:16px}.sub{color:var(--sub);font-size:12px;margin-top:3px}
.wrap{display:flex;gap:16px;padding:16px;flex-wrap:wrap}
.panel{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:12px 14px}
.controls{min-width:210px;max-width:260px}.controls h3{margin:0 0 6px;font-size:11px;text-transform:uppercase;letter-spacing:.04em;color:var(--sub)}
.controls label{display:block;margin:2px 0;cursor:pointer}.controls .grp{margin-bottom:12px}
select{font:inherit;color:var(--ink);background:var(--surface);border:1px solid var(--line);border-radius:7px;padding:5px 8px;width:100%}
.chart{flex:1;min-width:520px;overflow-x:auto}
.leg{display:flex;gap:14px;flex-wrap:wrap;margin:2px 0 8px;color:var(--sub)}.leg span{display:inline-flex;align-items:center;gap:5px}.sw{width:11px;height:11px;border-radius:3px;display:inline-block}
.hint{color:var(--sub);font-size:11.5px;margin-top:6px}
.tt{position:fixed;pointer-events:none;background:var(--card);border:1px solid var(--line);border-radius:8px;padding:6px 9px;font-size:12px;box-shadow:0 6px 22px rgba(0,0,0,.16);opacity:0;transition:opacity .08s}
.tabs{display:flex;gap:4px;margin-top:10px}
.tab{font:inherit;color:var(--sub);background:transparent;border:none;border-bottom:2px solid transparent;padding:5px 10px;cursor:pointer}
.tab.active{color:var(--ink);border-bottom-color:var(--ink);font-weight:600}
.guide{max-width:820px;padding:18px;line-height:1.55}
.guide h2{font-size:16px;margin:0 0 10px}.guide h3{font-size:13.5px;margin:2px 0 4px}
.guide p{margin:6px 0;color:var(--ink)}.guide em{color:var(--sub);font-style:italic}
.guide code{background:var(--surface);border:1px solid var(--line);border-radius:4px;padding:0 4px;font-size:12px}
.g-card{background:var(--card);border:1px solid var(--line);border-left:3px solid var(--sub);border-radius:8px;padding:8px 12px;margin:10px 0}
.g-note{color:var(--sub);font-size:12px;border-top:1px solid var(--line);padding-top:10px;margin-top:14px}
</style></head><body>
<header><h1 id="ttl"></h1><div class="sub" id="sub"></div>
  <div class="tabs"><button class="tab active" data-t="plot">Forest plot</button><button class="tab" data-t="guide">Metrics guide</button></div>
</header>
<div id="tab-guide" class="guide" hidden>__GUIDE__</div>
<div id="tab-plot"><div class="wrap">
  <div class="panel controls">
    <div class="grp"><h3>Metric</h3><select id="metric"></select></div>
    <div class="grp"><h3>Color by</h3><select id="colorby"></select></div>
    <div class="grp"><h3>Sort</h3><select id="sort"><option value="value">by value</option><option value="group">by label</option></select></div>
    <div id="filters"></div>
  </div>
  <div class="panel chart"><div class="leg" id="leg"></div><svg id="svg"></svg>
    <div class="hint" id="hint"></div></div>
</div></div>
<div class="tt" id="tt"></div>
<script>
const ROWS=__ROWS__, META=__META__, TITLE=__TITLE__, PL=__PL__, PD=__PD__;
const dark=matchMedia("(prefers-color-scheme:dark)").matches, PAL=dark?PD:PL;
document.getElementById("ttl").textContent=TITLE;
const uniq=k=>[...new Set(ROWS.map(r=>r[k]).filter(v=>v!==""&&v!=null))];
// metric picker
const msel=document.getElementById("metric");
META.metrics.forEach(m=>{const o=document.createElement("option");o.value=m.name;o.textContent=m.label;msel.appendChild(o);});
msel.value=META.default;
// color-by = the dims
const cbsel=document.getElementById("colorby");
META.dims.forEach(d=>{const o=document.createElement("option");o.value=d;o.textContent=d;cbsel.appendChild(o);});
cbsel.value=META.dims.includes("model")?"model":META.dims[0];
// filters per dim
const fhost=document.getElementById("filters");
META.dims.forEach(d=>{const g=document.createElement("div");g.className="grp";g.innerHTML=`<h3>${d}</h3>`;
  uniq(d).forEach(v=>{const l=document.createElement("label");l.innerHTML=`<input type=checkbox data-k="${d}" value="${v}"> ${v}`;g.appendChild(l);});fhost.appendChild(g);});
const css=v=>getComputedStyle(document.body).getPropertyValue(v).trim();
const tt=document.getElementById("tt");
const checked=k=>[...document.querySelectorAll(`input[data-k="${k}"]:checked`)].map(i=>i.value);
const colorFn=cb=>{const dom=uniq(cb);return v=>PAL[Math.max(0,dom.indexOf(v))%PAL.length];};
const fmtv=(x,rate)=>rate?(x*100).toFixed(1)+"%":(Math.abs(x)>=100?x.toFixed(0):x.toFixed(3));
function draw(){
  const metric=msel.value, meta=META.metrics.find(m=>m.name===metric), cb=cbsel.value, sort=document.getElementById("sort").value;
  let rows=ROWS.filter(r=>META.dims.every(d=>{const f=checked(d);return !f.length||f.includes(r[d]);}));
  rows=rows.filter(r=>r.m[metric]).map(r=>({...r, ...r.m[metric]}));   // only rows that HAVE this metric
  if(!rows.length){d3.select("#svg").selectAll("*").remove();document.getElementById("sub").textContent="no rows have this metric under the current filters";return;}
  if(sort==="value") rows.sort((a,b)=>d3.ascending(a.v,b.v)); else rows.sort((a,b)=>d3.ascending(a.label,b.label));
  const color=colorFn(cb);
  let dom;
  if(meta.rate) dom=[0,1];
  else{let lo=d3.min(rows,r=>r.lo), hi=d3.max(rows,r=>r.hi); if(meta.ref!=null){lo=Math.min(lo,meta.ref);hi=Math.max(hi,meta.ref);} const pad=(hi-lo||1)*0.06; dom=[lo-pad,hi+pad];}
  const M={t:10,r:24,b:34,l:250}, rowH=17, W=Math.max(600,760), H=M.t+M.b+rows.length*rowH;
  const svg=d3.select("#svg").attr("width",W).attr("height",H); svg.selectAll("*").remove();
  const x=d3.scaleLinear().domain(dom).range([M.l,W-M.r]);
  const y=d3.scaleBand().domain(rows.map((_,i)=>i)).range([M.t,H-M.b]).padding(0.28);
  const tickFmt=meta.rate?d3.format(".0%"):d3.format("~g");
  svg.append("g").attr("transform",`translate(0,${H-M.b})`).call(d3.axisBottom(x).ticks(6).tickFormat(tickFmt))
     .call(g=>{g.selectAll(".domain,line").attr("stroke",css("--line"));g.selectAll("text").attr("fill",css("--sub"));});
  svg.append("g").selectAll("line.grid").data(x.ticks(6)).join("line").attr("x1",d=>x(d)).attr("x2",d=>x(d)).attr("y1",M.t).attr("y2",H-M.b).attr("stroke",css("--grid"));
  if(meta.ref!=null) svg.append("line").attr("x1",x(meta.ref)).attr("x2",x(meta.ref)).attr("y1",M.t).attr("y2",H-M.b).attr("stroke",css("--sub")).attr("stroke-dasharray","3,3").attr("opacity",.7);
  const g=svg.append("g").selectAll("g.row").data(rows).join("g").attr("transform",(d,i)=>`translate(0,${y(i)+y.bandwidth()/2})`);
  g.append("text").attr("x",M.l-8).attr("dy","0.32em").attr("text-anchor","end").attr("fill",css("--ink")).attr("font-size",11).text(d=>d.label);
  g.append("line").attr("x1",d=>x(d.lo)).attr("x2",d=>x(d.hi)).attr("stroke",d=>color(d[cb])).attr("stroke-width",2).attr("opacity",.55);
  ["lo","hi"].forEach(k=>g.append("line").attr("x1",d=>x(d[k])).attr("x2",d=>x(d[k])).attr("y1",-4).attr("y2",4).attr("stroke",d=>color(d[cb])).attr("stroke-width",1.5).attr("opacity",.7));
  g.filter(d=>d.null!=null&&d.null===d.null).append("path").attr("transform",d=>`translate(${x(d.null)},0)`).attr("d","M0,-5 L0,5").attr("stroke",css("--sub")).attr("stroke-dasharray","2,2");
  g.append("circle").attr("cx",d=>x(d.v)).attr("r",4).attr("fill",d=>color(d[cb])).attr("stroke",css("--card")).attr("stroke-width",1)
     .on("mousemove",(e,d)=>{tt.style.opacity=1;tt.style.left=(e.clientX+12)+"px";tt.style.top=(e.clientY+12)+"px";
        tt.innerHTML=`<b>${d.label}</b><br>${metric} (mean): ${fmtv(d.v,meta.rate)}${d.med!=null?`<br>median: ${fmtv(d.med,meta.rate)}`:""}<br>95% CI: [${fmtv(d.lo,meta.rate)}, ${fmtv(d.hi,meta.rate)}]<br>n=${d.n}${d.null!=null&&d.null===d.null?`<br>null: ${fmtv(d.null,meta.rate)}`:""}`;})
     .on("mouseleave",()=>tt.style.opacity=0);
  const leg=document.getElementById("leg");leg.innerHTML="";
  uniq(cb).forEach(v=>{const s=document.createElement("span");s.innerHTML=`<span class="sw" style="background:${color(v)}"></span>${v}`;leg.appendChild(s);});
  document.getElementById("sub").textContent=`${rows.length} conditions · metric=${metric} · point + 95% CI${meta.ref!=null?" · dashed line = "+meta.ref:""}`;
  document.getElementById("hint").textContent=meta.rate?"Point = rate; whisker = 95% Wilson CI; hollow tick = null baseline. Nothing checked in a filter = all of it."
     :"Point = mean across seeds; whisker = 95% CI (mean ± 1.96·SE). Nothing checked in a filter = all of it.";
}
document.querySelectorAll("select").forEach(el=>el.addEventListener("change",draw));
document.getElementById("filters").addEventListener("change",draw);
// tab switching (Forest plot / Metrics guide)
document.querySelectorAll(".tab").forEach(b=>b.addEventListener("click",()=>{
  document.querySelectorAll(".tab").forEach(t=>t.classList.remove("active"));
  b.classList.add("active");
  const t=b.dataset.t;
  document.getElementById("tab-plot").hidden = t!=="plot";
  document.getElementById("tab-guide").hidden = t!=="guide";
  if(t==="plot") draw();   // re-render in case the SVG was measured while hidden
}));
draw();
</script></body></html>"""


if __name__ == "__main__":
    raise SystemExit(main())
