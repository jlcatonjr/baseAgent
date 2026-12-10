#!/usr/bin/env python3
"""make_dist_plot.py — auto-generate an interactive D3 distribution explorer for a battery run.

Reads a run's per-cell CSV (shadow: summary_by_cell.csv with accuracy/reliability; in-loop: summary.csv with
deviation) and emits a SELF-CONTAINED interactive HTML (data embedded) into the run dir. The page lets the
viewer FILTER by seam / tool / model (nothing selected in a dimension = all of it; more selected = narrower),
pick the METRIC (accuracy, reliability, ... / deviation for in-loop), and COLOR-BY a variable to split the
distribution into one coloured series per value. Chart: overlaid histograms + density curves. Theme-aware,
legend, hover, and a table view.

Usage:
  python3 experiments/battery/make_dist_plot.py <run-dir|csv> [--out plot.html] [--title "..."]
"""
import argparse, csv, json, os, sys

PALETTE_LIGHT = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300", "#4a3aa7", "#e34948"]
PALETTE_DARK  = ["#3987e5", "#d95926", "#199e70", "#c98500", "#d55181", "#008300", "#9085e9", "#e66767"]
PREF_DIMS = ["seam", "tool", "model", "breed"]
PREF_METRICS = ["accuracy", "reliability", "format_ok", "deviation", "pop_dev", "extinct", "llm_pop",
                "base_pop", "llm_decisions", "cost_usd", "baseline", "llm_run"]

def find_csv(p):
    if os.path.isdir(p):
        for name in ("summary_by_cell.csv", "summary.csv"):
            f = os.path.join(p, name)
            if os.path.exists(f):
                return f
        raise SystemExit(f"no summary CSV in {p}")
    return p

def is_float(x):
    try: float(x); return True
    except Exception: return False

def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("run"); ap.add_argument("--out"); ap.add_argument("--title")
    a = ap.parse_args(argv)
    csv_path = find_csv(a.run)
    rows = list(csv.DictReader(open(csv_path)))
    if not rows:
        raise SystemExit("empty CSV")
    cols = list(rows[0].keys())
    # columns that are noise as filters/metrics: redundant labels + row ids
    DIM_EXCLUDE = {"model_slug", "live_metric", "metric"}   # model_slug dups model; the others are 1:1 with seam
    MET_EXCLUDE = {"n", "errors", "truncations", "seed"}
    # dimensions = preferred categorical cols present, plus any other low-cardinality string col
    dims = [c for c in PREF_DIMS if c in cols]
    for c in cols:
        if c in dims or c in DIM_EXCLUDE: continue
        vals = {r[c] for r in rows}
        if c not in PREF_METRICS and not all(is_float(v) for v in vals) and 2 <= len(vals) <= 14:
            dims.append(c)
    # metrics = numeric columns (preferred order first)
    numeric = [c for c in cols if c not in dims and all(is_float(r[c]) for r in rows)]
    metrics = [c for c in PREF_METRICS if c in numeric and c not in MET_EXCLUDE] + \
              [c for c in numeric if c not in PREF_METRICS and c not in MET_EXCLUDE
               and not c.endswith(("_lo", "_hi")) and not c.startswith("null_")]
    metrics = list(dict.fromkeys(metrics))
    # typed rows (metrics -> float)
    data = []
    for r in rows:
        d = {c: r[c] for c in dims}
        for m in metrics:
            d[m] = float(r[m])
        data.append(d)
    dim_values = {c: sorted({r[c] for r in data}) for c in dims}
    meta = {"dims": dims, "metrics": metrics, "dimValues": dim_values,
            "absDefault": "deviation" if "deviation" in metrics else None,
            "title": a.title or f"Distribution explorer — {os.path.basename(os.path.dirname(csv_path) or csv_path)}",
            "source": csv_path}
    html = TEMPLATE.replace("__DATA__", json.dumps(data)).replace("__META__", json.dumps(meta)) \
        .replace("__PAL_L__", json.dumps(PALETTE_LIGHT)).replace("__PAL_D__", json.dumps(PALETTE_DARK)) \
        .replace("__TITLE__", meta["title"])
    out = a.out or os.path.join(os.path.dirname(csv_path), "distribution.html")
    open(out, "w").write(html)
    print(f"SAVED interactive plot -> {out}  ({len(data)} rows, dims={dims}, metrics={metrics})")
    return out

TEMPLATE = r"""<title>__TITLE__</title>
<script src="https://cdnjs.cloudflare.com/ajax/libs/d3/7.9.0/d3.min.js"></script>
<style>
:root{color-scheme:light;--surface:#fcfcfb;--panel:#f4f4f2;--ink:#0b0b0b;--sub:#52514e;--line:#d9d8d4;--grid:#ececea;}
:root[data-theme=dark]{color-scheme:dark;--surface:#1a1a19;--panel:#232322;--ink:#fff;--sub:#c3c2b7;--line:#3a3a38;--grid:#2a2a29;}
@media(prefers-color-scheme:dark){:root:not([data-theme=light]){color-scheme:dark;--surface:#1a1a19;--panel:#232322;--ink:#fff;--sub:#c3c2b7;--line:#3a3a38;--grid:#2a2a29;}}
*{box-sizing:border-box}body{margin:0;background:var(--surface);color:var(--ink);font:13px/1.4 -apple-system,Segoe UI,Helvetica,Arial,sans-serif}
h1{font-size:16px;margin:0}.sub{color:var(--sub);font-size:11.5px}
.wrap{display:flex;gap:16px;padding:14px;min-height:100vh}
.side{width:210px;flex:0 0 210px}.main{flex:1;min-width:0}
.card{background:var(--panel);border:1px solid var(--line);border-radius:10px;padding:10px 12px;margin-bottom:10px}
.card h3{margin:0 0 6px;font-size:11px;text-transform:uppercase;letter-spacing:.04em;color:var(--sub)}
label.chk{display:flex;align-items:center;gap:6px;padding:1px 0;cursor:pointer;font-size:12px}
.controls{display:flex;flex-wrap:wrap;gap:10px 16px;align-items:center;margin-bottom:8px}
.controls label{color:var(--sub);font-size:11.5px}select,input[type=range]{accent-color:#2a78d6}
select{background:var(--surface);color:var(--ink);border:1px solid var(--line);border-radius:6px;padding:3px 6px;font-size:12px}
.legend{display:flex;flex-wrap:wrap;gap:4px 12px;margin:6px 0}
.legend span{display:inline-flex;align-items:center;gap:5px;font-size:11.5px}
.sw{width:11px;height:11px;border-radius:3px;display:inline-block}
button{background:var(--surface);color:var(--ink);border:1px solid var(--line);border-radius:6px;padding:3px 8px;cursor:pointer;font-size:11.5px}
.tip{position:fixed;pointer-events:none;background:var(--surface);border:1px solid var(--line);border-radius:6px;padding:5px 8px;font-size:11.5px;opacity:0;box-shadow:0 2px 8px rgba(0,0,0,.15);z-index:9}
table{border-collapse:collapse;font-size:11.5px;width:100%}th,td{border-bottom:1px solid var(--line);padding:3px 6px;text-align:left}
svg{max-width:100%}.muted{color:var(--sub)}
</style>
<div class="wrap">
  <div class="side">
    <div class="card"><h1>Distribution explorer</h1><div class="sub" id="src"></div></div>
    <div id="filters"></div>
    <div class="card"><button id="reset">Reset filters</button> <button id="theme">Dark/Light</button></div>
  </div>
  <div class="main">
    <div class="controls">
      <label>Metric <select id="metric"></select></label>
      <label>Color by <select id="colorby"></select></label>
      <label>Bins <input id="bins" type="range" min="6" max="40" value="16"><span id="binsN" class="muted">16</span></label>
      <label><input type="checkbox" id="density" checked> density</label>
      <label><input type="checkbox" id="absv"> |value|</label>
      <label><input type="checkbox" id="tableView"> table</label>
      <span id="count" class="muted"></span>
    </div>
    <div class="legend" id="legend"></div>
    <div id="chart"></div>
    <div id="table" style="display:none;margin-top:8px"></div>
  </div>
</div>
<div class="tip" id="tip"></div>
<script>
const DATA=__DATA__, META=__META__, PAL_L=__PAL_L__, PAL_D=__PAL_D__, OTHER="#8a8a86";
const dark=()=>document.documentElement.getAttribute("data-theme")==="dark"||(!document.documentElement.getAttribute("data-theme")&&matchMedia("(prefers-color-scheme:dark)").matches);
const pal=()=>dark()?PAL_D:PAL_L, css=v=>getComputedStyle(document.documentElement).getPropertyValue(v);
document.getElementById("src").textContent=META.source;
const state={filters:{}, metric:META.metrics[0], colorby:"(none)", bins:16, density:true, abs:META.absDefault===META.metrics[0]};
META.dims.forEach(d=>state.filters[d]=new Set());
// build filter checkboxes
const fWrap=document.getElementById("filters");
META.dims.forEach(d=>{const card=document.createElement("div");card.className="card";
  card.innerHTML=`<h3>${d}</h3>`;
  META.dimValues[d].forEach(v=>{const l=document.createElement("label");l.className="chk";
    l.innerHTML=`<input type=checkbox data-dim="${d}" value="${v}">${v}`;card.appendChild(l);});
  fWrap.appendChild(card);});
// metric + colorby selects
const mSel=document.getElementById("metric");META.metrics.forEach(m=>mSel.add(new Option(m,m)));
const cSel=document.getElementById("colorby");["(none)",...META.dims].forEach(d=>cSel.add(new Option(d,d)));
// wiring
fWrap.addEventListener("change",e=>{const cb=e.target;const s=state.filters[cb.dataset.dim];cb.checked?s.add(cb.value):s.delete(cb.value);render();});
mSel.onchange=e=>{state.metric=e.target.value;document.getElementById("absv").checked=state.abs=(META.absDefault===state.metric);render();};
cSel.onchange=e=>{state.colorby=e.target.value;render();};
document.getElementById("bins").oninput=e=>{state.bins=+e.target.value;document.getElementById("binsN").textContent=e.target.value;render();};
document.getElementById("density").onchange=e=>{state.density=e.target.checked;render();};
document.getElementById("absv").onchange=e=>{state.abs=e.target.checked;render();};
document.getElementById("tableView").onchange=e=>{document.getElementById("table").style.display=e.target.checked?"block":"none";document.getElementById("chart").style.display=e.target.checked?"none":"block";render();};
document.getElementById("reset").onclick=()=>{META.dims.forEach(d=>state.filters[d].clear());document.querySelectorAll('#filters input').forEach(i=>i.checked=false);render();};
document.getElementById("theme").onclick=()=>{const cur=document.documentElement.getAttribute("data-theme");document.documentElement.setAttribute("data-theme",cur==="dark"?"light":"dark");render();};
// core
function val(r){let v=r[state.metric];return state.abs?Math.abs(v):v;}
function filtered(){return DATA.filter(r=>META.dims.every(d=>state.filters[d].size===0||state.filters[d].has(r[d])));}
function groups(rows){
  if(state.colorby==="(none)")return [["all",rows]];
  const m=d3.group(rows,r=>r[state.colorby]);
  let arr=[...m.entries()].sort((a,b)=>b[1].length-a[1].length);
  if(arr.length>8){const keep=arr.slice(0,7),rest=arr.slice(7).flatMap(e=>e[1]);keep.push(["Other",rest]);arr=keep;}
  else arr.sort((a,b)=>d3.ascending(a[0],b[0]));
  return arr;
}
function color(name,i){return name==="Other"?OTHER:pal()[i%8];}
const tip=document.getElementById("tip");
function render(){
  const rows=filtered(); document.getElementById("count").textContent=`${rows.length} of ${DATA.length} rows`;
  if(document.getElementById("tableView").checked){renderTable(rows);return;}
  const gs=groups(rows), vals=rows.map(val);
  const ext=d3.extent(vals); let lo=ext[0]??0, hi=ext[1]??1; if(lo===hi){lo-=0.5;hi+=0.5;}
  const pad=(hi-lo)*0.02; lo-=pad; hi+=pad;
  const W=Math.max(560,document.querySelector(".main").clientWidth-4), H=430, M={t:14,r:14,b:38,l:44};
  const x=d3.scaleLinear().domain([lo,hi]).range([M.l,W-M.r]);
  const thresholds=x.ticks(state.bins);
  const bin=d3.bin().domain([lo,hi]).thresholds(thresholds);
  const perGroup=gs.map(([name,rs],i)=>({name,i,bins:bin(rs.map(val)),n:rs.length,rs}));
  const ymax=d3.max(perGroup,g=>d3.max(g.bins,b=>b.length))||1;
  const y=d3.scaleLinear().domain([0,ymax]).nice().range([H-M.b,M.t]);
  // legend
  const leg=document.getElementById("legend");leg.innerHTML="";
  if(state.colorby!=="(none)")perGroup.forEach(g=>{const s=document.createElement("span");s.innerHTML=`<span class="sw" style="background:${color(g.name,g.i)}"></span>${g.name} (${g.n})`;leg.appendChild(s);});
  const svg=d3.create("svg").attr("viewBox",`0 0 ${W} ${H}`).attr("width",W).attr("height",H);
  // grid + axes
  svg.append("g").attr("transform",`translate(0,${H-M.b})`).call(d3.axisBottom(x).ticks(8)).call(g=>g.selectAll(".domain,line").attr("stroke",css("--line")));
  svg.append("g").attr("transform",`translate(${M.l},0)`).call(d3.axisLeft(y).ticks(6)).call(g=>{g.selectAll(".domain").attr("stroke",css("--line"));g.selectAll("line").attr("stroke",css("--grid")).attr("x2",W-M.l-M.r);});
  svg.selectAll("text").attr("fill",css("--sub")).attr("font-size",11);
  svg.append("text").attr("x",(M.l+W-M.r)/2).attr("y",H-6).attr("text-anchor","middle").attr("fill",css("--sub")).attr("font-size",11.5).text(state.metric+(state.abs?" (abs)":""));
  svg.append("text").attr("transform","rotate(-90)").attr("x",-(M.t+H-M.b)/2).attr("y",13).attr("text-anchor","middle").attr("fill",css("--sub")).attr("font-size",11.5).text("count");
  // overlaid histogram bars (2px surface gap, ring on overlap)
  perGroup.forEach(g=>{const c=color(g.name,g.i);
    svg.append("g").selectAll("rect").data(g.bins).join("rect")
      .attr("x",b=>x(b.x0)+1).attr("width",b=>Math.max(0,x(b.x1)-x(b.x0)-2))
      .attr("y",b=>y(b.length)).attr("height",b=>y(0)-y(b.length))
      .attr("fill",c).attr("fill-opacity",state.colorby==="(none)"?0.85:0.42)
      .attr("stroke",c).attr("stroke-opacity",0.9).attr("stroke-width",1).attr("rx",2)
      .on("pointermove",(e,b)=>{tip.style.opacity=1;tip.style.left=(e.clientX+12)+"px";tip.style.top=(e.clientY+12)+"px";
        tip.innerHTML=`<b>${g.name}</b><br>${state.metric}: ${b.x0.toFixed(3)}–${b.x1.toFixed(3)}<br>count: ${b.length}`;})
      .on("pointerleave",()=>tip.style.opacity=0);
  });
  // density (KDE) curves
  if(state.density){const bw=(hi-lo)/Math.max(8,state.bins)*1.1;const xs=d3.range(lo,hi,(hi-lo)/120);
    const K=(u)=>Math.abs(u)<=1?0.75*(1-u*u):0;
    perGroup.forEach(g=>{const vv=g.rs.map(val);if(vv.length<2)return;
      const dens=xs.map(xi=>[xi,d3.mean(vv,v=>K((xi-v)/bw))/bw]);
      const scale=(y(0)-y(ymax))/(d3.max(dens,d=>d[1])||1)*0.9;
      const line=d3.line().x(d=>x(d[0])).y(d=>y(0)-scale*d[1]).curve(d3.curveBasis);
      svg.append("path").datum(dens).attr("fill","none").attr("stroke",color(g.name,g.i)).attr("stroke-width",2).attr("opacity",0.95).attr("d",line);});
  }
  const ch=document.getElementById("chart");ch.innerHTML="";ch.appendChild(svg.node());
}
function renderTable(rows){const t=document.getElementById("table");
  const cols=[...META.dims,...META.metrics];
  t.innerHTML=`<table><thead><tr>${cols.map(c=>`<th>${c}</th>`).join("")}</tr></thead><tbody>${
    rows.slice(0,500).map(r=>`<tr>${cols.map(c=>`<td>${typeof r[c]==="number"?r[c].toFixed(3):r[c]}</td>`).join("")}</tr>`).join("")}</tbody></table>
    ${rows.length>500?`<div class="muted">showing first 500 of ${rows.length}</div>`:""}`;
}
render();
</script>"""

if __name__ == "__main__":
    raise SystemExit(main())
