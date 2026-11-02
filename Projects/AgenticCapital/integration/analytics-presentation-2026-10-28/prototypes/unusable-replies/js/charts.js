// Drawing for one facet (one model): the rate axis, one dot-and-interval row per cell, and the run timeline with its
// brush. Every scale is set from this facet's own values; no function here reads another model.
const d3 = window.d3;
export const pctFmt = v => (v === null || v === undefined || Number.isNaN(v)) ? "—" : d3.format(".2~%")(v);
export const pct3 = v => (v === null || v === undefined || Number.isNaN(v)) ? "—" : d3.format(".3~%")(v);
export const intFmt = v => d3.format(",")(v);
const utc = d3.utcFormat("%-d %b %H:%M");
// The interval's label wherever it appears (row, tooltip, column header, aria-label): calls cluster within runs.
export const IV_LABEL = "95% interval (calls treated as independent, so too narrow)";

// The x domain of ONE facet: [0, the largest upper interval end among its drawn cells], never below 1%.
export function facetMax(cells) {
  let m = 0.01;
  for (const c of cells) if (c.ci) m = Math.max(m, c.ci[1]);
  return m;
}

export function axisSvg(node, xmax, width) {
  const svg = d3.select(node).attr("viewBox", `0 0 ${width} 22`).attr("width", width).attr("height", 22);
  svg.selectAll("*").remove();
  const x = d3.scaleLinear().domain([0, xmax]).nice().range([8, width - 12]);
  svg.append("g").attr("class", "axis").attr("transform", "translate(0,18)").call(d3.axisTop(x).ticks(Math.max(2, Math.floor(width / 70)), "~%").tickSizeOuter(0));
  return x.domain()[1];
}

export function drawCell(node, c, xmax, width, hooks) {
  const H = 20, svg = d3.select(node).attr("viewBox", `0 0 ${width} ${H}`).attr("width", width).attr("height", H);
  svg.selectAll("*").remove();
  const x = d3.scaleLinear().domain([0, xmax]).range([8, width - 12]);
  for (const t of x.ticks(Math.max(2, Math.floor(width / 70)))) svg.append("line").attr("class", "grid").attr("x1", x(t)).attr("x2", x(t)).attr("y1", 0).attr("y2", H);
  const g = svg.append("g").attr("class", "mark").attr("role", "img").attr("data-model", c.model).attr("data-cell", c.key)
    .attr("data-k", c.k).attr("data-n", c.n).attr("data-lo", c.ci[0]).attr("data-hi", c.ci[1]).attr("data-rate", c.rate)
    .attr("aria-label", `${c.model}, ${c.key}: unusable replies ${pct3(c.rate)}, ${intFmt(c.k)} of n = ${intFmt(c.n)} answered calls; ${IV_LABEL}: ${pct3(c.ci[0])} to ${pct3(c.ci[1])}.`);
  g.append("rect").attr("class", "focus-ring").attr("x", 1).attr("y", 1).attr("width", width - 2).attr("height", H - 2).attr("rx", 3);
  g.append("rect").attr("class", "hit").attr("x", 0).attr("y", 0).attr("width", width).attr("height", H);
  g.append("line").attr("class", "ci").attr("x1", x(c.ci[0])).attr("x2", x(c.ci[1])).attr("y1", H / 2).attr("y2", H / 2);
  for (const v of c.ci) g.append("line").attr("class", "cap").attr("x1", x(v)).attr("x2", x(v)).attr("y1", H / 2 - 4).attr("y2", H / 2 + 4);
  g.append("circle").attr("class", c.k === 0 ? "pt pt-zero" : "pt").attr("cx", x(c.rate)).attr("cy", H / 2).attr("r", 4);
  if (hooks) g.on("mouseenter focus", () => hooks.show(g.node(), c)).on("mouseleave blur", () => hooks.hide());
}

// Timeline of this facet's runs: x = the run's midpoint (UTC), y = its unusable-reply share. The x domain is this
// model's whole time span, so a brushed window keeps its place while filters change. `onWindow([a, b] | null)`.
export function drawTimeline(node, pm, runs, win, width, onWindow) {
  const H = 120, m = { l: 44, r: 12, t: 8, b: 24 };
  const svg = d3.select(node).attr("viewBox", `0 0 ${width} ${H}`).attr("width", width).attr("height", H);
  svg.selectAll("*").remove();
  const span = d3.extent(pm.runs.filter(r => r.done), r => r.mid);
  const x = d3.scaleUtc().domain([new Date(span[0] * 1000), new Date(span[1] * 1000)]).range([m.l, width - m.r]);
  const pts = runs.filter(r => r.done && r.calls && !(r.block in pm.undefined_blocks));
  const ymax = Math.max(0.01, d3.max(pts, r => r.k / r.calls) || 0);
  const y = d3.scaleLinear().domain([0, ymax]).nice().range([H - m.b, m.t]);
  svg.append("g").attr("class", "axis").attr("transform", `translate(0,${H - m.b})`).call(d3.axisBottom(x).ticks(Math.max(2, Math.floor(width / 110))).tickSizeOuter(0));
  svg.append("g").attr("class", "axis").attr("transform", `translate(${m.l},0)`).call(d3.axisLeft(y).ticks(3, "~%").tickSizeOuter(0));
  svg.append("g").selectAll("circle").data(pts).join("circle").attr("class", "run").attr("r", 1.8)
    .attr("cx", r => x(new Date(r.mid * 1000))).attr("cy", r => y(r.k / r.calls));
  const brush = d3.brushX().extent([[m.l, m.t], [width - m.r, H - m.b]]);
  const bg = svg.append("g").attr("class", "brush").call(brush);
  bg.selectAll(".overlay").attr("aria-hidden", "true");
  if (win) bg.call(brush.move, [x(new Date(win[0] * 1000)), x(new Date(win[1] * 1000))].map(v => Math.max(m.l, Math.min(width - m.r, v))));
  brush.on("end", ev => {
    if (!ev.sourceEvent) return;                      // programmatic moves do not change the window
    if (!ev.selection) { onWindow(null); return; }
    const [a, b] = ev.selection.map(v => x.invert(v).getTime() / 1000);
    onWindow([a, b]);
  });
  return { describe: w => w ? `${utc(new Date(w[0] * 1000))} to ${utc(new Date(w[1] * 1000))} UTC` : "all times" };
}
