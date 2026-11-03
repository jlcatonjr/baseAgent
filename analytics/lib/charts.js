// Chart helpers on the vendored D3 (window.d3). One y-axis per chart, recessive grid, 2px lines, marks with
// pointer and keyboard tooltips. Colours come from the theme tokens, read at draw time.
import { bindTip, cssVar, hideTip, showTip } from "./ui.js";

const d3 = window.d3;
const M = { top: 24, right: 64, bottom: 36, left: 56 };
const MAX_RUN_POINTS = 20000;
let clipSeq = 0;

function svgFor(node, height) {
  // measured before it is emptied: an empty chart has no height, and reading layout then would shorten the page and
  // pull the scroll position up (a redraw near the bottom jumped)
  const width = Math.max(200, node.clientWidth || 600);
  node.replaceChildren();
  const svg = d3.select(node).append("svg").attr("viewBox", `0 0 ${width} ${height}`).attr("width", width)
    .attr("height", height);
  return { svg, width, height, iw: width - M.left - M.right, ih: height - M.top - M.bottom };
}

// A log axis labels only some of its ticks (1, 2, 5 in each decade), in plain numbers.
const isLog = (scale) => typeof scale.base === "function";
function axes(g, x, y, iw, ih, { xLabel, yLabel, xTicks = 6, yTicks = 5, yFormat, xInteger = false }) {
  g.append("g").attr("class", "grid").call(d3.axisLeft(y).ticks(yTicks).tickSize(-iw).tickFormat(""))
    .call((s) => s.select(".domain").remove());
  const xt = xInteger && !isLog(x) ? x.ticks(xTicks).filter(Number.isInteger) : null;
  g.append("g").attr("class", "axis").attr("transform", `translate(0,${ih})`)
    .call(xt ? d3.axisBottom(x).tickValues(xt).tickFormat(d3.format("d")) : d3.axisBottom(x).ticks(xTicks, isLog(x) ? "~g" : undefined));
  g.append("g").attr("class", "axis").call(isLog(y) ? d3.axisLeft(y).ticks(yTicks, yFormat ?? "~g") : d3.axisLeft(y).ticks(yTicks).tickFormat(yFormat ?? null));
  // a log axis says so beside it, not only in the caption
  if (xLabel) g.append("text").attr("x", iw).attr("y", ih + 30).attr("text-anchor", "end").text(isLog(x) ? `${xLabel} (log scale)` : xLabel);
  if (yLabel) g.append("text").attr("x", -M.left + 4).attr("y", -12).attr("text-anchor", "start").text(isLog(y) ? `${yLabel} (log scale)` : yLabel);
}

// lines: [{name, t:[], y:[], color?, width?, label?, dots?, r?, ring?, run?}]; band: [{t, lo, hi}] (drawn under the lines);
// a line with `run: true` is one run's, drawn in the chart's `g.run-marks` (the Show each run control shows, hides and
// fades it), under the lines that follow it: as a line, or with `runStyle: "points"` as a dot at each sample (in
// `pointColor`, else its colour; radius `r`, else 2.25); above MAX_RUN_POINTS dots a chart draws every k-th sample of each run, and returns k
// as `runEvery`. Hovering a run shows its tooltip (`runTip(i)` -> [strings] for sample i, else its name, t and value)
// for the sample nearest the pointer, and lights up the whole run (its dots or line); the runs are many, so this is
// pointer-only, as the market chart's quotes are;
// cursor: a t value; warmup: [t0, t1] shaded; tip(line, i) -> [strings]. `dots` draws a line's marks as visible
// dots. With `yDomain`, bands and lines are clipped to the plot area (what falls outside is in the table).
// A line's `t` is its x, whatever the x is (time, or a reporter chosen as the x-axis, lib/xaxis.js): its samples are
// joined in the order given, which is time order, so a line whose x rises and falls doubles back. `logX`/`logY` draw
// that axis on a log scale; a value <= 0 there can't be drawn and is left out, and counted in the returned `offLog`; a
// band breaks where an edge can't be drawn (never joined across), and its rows left out are counted in `bandOff`.
// Returns {x, y, runEvery, offLog, bandOff}.
export function lineChart(node, { lines, band = null, band2 = null, bands = [], cursor = null, marker = null, warmup = null, xLabel = "tick",
  yLabel = "", height = 260, tip = null, empty = "No values to draw.", xInteger = true, yDomain = null, xDomain = null, runStyle = "lines",
  logX = false, logY = false }) {
  // drawable: finite, and positive on a log axis
  const ok = (vx, vy) => Number.isFinite(vx) && Number.isFinite(vy) && (!logX || vx > 0) && (!logY || vy > 0);
  const all = lines.flatMap((l) => l.t.map((t, i) => [t, l.y[i]])).filter(([t, v]) => Number.isFinite(t) && Number.isFinite(v));
  const pts = all.filter(([t, v]) => ok(t, v));
  const offLog = all.length - pts.length;
  if (!pts.length) {
    node.replaceChildren();
    const p = document.createElement("p");
    p.className = "empty-state";
    p.textContent = all.length ? `${empty.replace(/\.$/, "")}: every value is zero or below, and a log axis can't draw those.` : empty;
    node.append(p);
    return null;
  }
  const { svg, iw, ih } = svgFor(node, height);
  const g = svg.append("g").attr("transform", `translate(${M.left},${M.top})`);
  const extra = (band ?? []).concat(...bands.map((b) => b.rows));
  const allT = pts.map((p) => p[0]).concat(extra.map((b) => b.t)).filter((v) => Number.isFinite(v) && (!logX || v > 0));
  const allY = pts.map((p) => p[1]).concat(extra.flatMap((b) => [b.lo, b.hi])).filter((v) => Number.isFinite(v) && (!logY || v > 0));
  // a domain given by the page is kept to what the axis can draw (positive on a log axis)
  const fit = (dom, log, data) => (dom && (!log || dom[0] > 0) ? dom : d3.extent(data));
  const x = (logX ? d3.scaleLog() : d3.scaleLinear()).domain(fit(xDomain, logX, allT)).range([0, iw]);
  if (x.domain()[0] === x.domain()[1]) x.domain(logX ? [x.domain()[0] / 2, x.domain()[0] * 2] : [x.domain()[0] - 1, x.domain()[0] + 1]);
  const y = (logY ? d3.scaleLog() : d3.scaleLinear()).domain(fit(yDomain, logY, allY)).nice().range([ih, 0]);
  if (y.domain()[0] === y.domain()[1]) y.domain(logY ? [y.domain()[0] / 2, y.domain()[0] * 2] : [y.domain()[0] - 1, y.domain()[0] + 1]);
  const inX = (v) => Number.isFinite(v) && (!logX || v > 0);
  svg.attr("data-y-domain", JSON.stringify(y.domain()));   // the y-axis as drawn, for checks that read it back
  svg.attr("data-scale", `${isLog(x) ? "log" : "linear"} ${isLog(y) ? "log" : "linear"}`);   // x and y scales as drawn
  if (warmup && warmup[1] > warmup[0] && inX(warmup[1])) {
    const x0 = x(Math.max(warmup[0], x.domain()[0])), x1 = x(Math.min(warmup[1], x.domain()[1]));
    if (x1 > x0) {
      g.append("rect").attr("x", x0).attr("y", 0).attr("width", x1 - x0).attr("height", ih).attr("fill", cssVar("--warmup"));
      g.append("text").attr("x", x0 + 4).attr("y", 12).text("warm-up");
    }
  }
  axes(g, x, y, iw, ih, { xLabel, yLabel, xInteger });
  let plot = g;
  if (yDomain) {
    const id = `clip-${++clipSeq}`;
    g.append("clipPath").attr("id", id).append("rect").attr("x", -6).attr("y", 0).attr("width", iw + 12).attr("height", ih);
    plot = g.append("g").attr("clip-path", `url(#${id})`);
  }
  let bandOff = 0;
  for (const [b, fill] of [[band, cssVar("--band")], [band2, cssVar("--band-strong")], ...bands.map((x) => [x.rows, x.fill])]) {
    if (!b) continue;
    const drawable = (r) => ok(r.t, r.lo) && ok(r.t, r.hi);
    // rows with values a log axis can't draw (not rows with no values, which are blank on any scale)
    bandOff += b.filter((r) => Number.isFinite(r.t) && Number.isFinite(r.lo) && Number.isFinite(r.hi) && !drawable(r)).length;
    plot.append("path").datum(b).attr("fill", fill).attr("stroke", "none")
      .attr("d", d3.area().defined(drawable).x((r) => x(r.t)).y0((r) => y(r.lo)).y1((r) => y(r.hi)));
  }
  const line = d3.line().defined((d) => ok(d[0], d[1])).x((d) => x(d[0])).y((d) => y(d[1]));
  let runs = null;   // made at the first run's line, so the runs sit under the summary lines drawn after them
  const asPoints = runStyle === "points";
  const runEvery = asPoints ? Math.max(1, Math.ceil(lines.filter((l) => l.run).reduce((a, l) => a + l.t.filter((t, i) => ok(t, l.y[i])).length, 0) / MAX_RUN_POINTS)) : 1;
  lines.forEach((l) => {
    const data = l.t.map((t, i) => [t, l.y[i], i]);
    if (l.run && !runs) runs = plot.append("g").attr("class", "run-marks").attr("data-style", runStyle).attr("aria-hidden", "true");
    if (l.run) {
      const runTip = (d) => (l.runTip ? l.runTip(d[2]) : [l.name, `t = ${d[0]}`, String(d[1])]);
      const shown = data.filter((d, i) => ok(d[0], d[1]) && (!asPoints || i % runEvery === 0));
      const one = runs.append("g").attr("data-run", l.name).attr("class", "run");
      const light = (on) => () => { one.classed("hot", on); if (on) one.raise(); else hideTip(); };
      if (asPoints) {
        one.selectAll("circle").data(shown).join("circle").attr("cx", (d) => x(d[0])).attr("cy", (d) => y(d[1])).attr("r", l.r ?? 2.25)
          .attr("fill", l.pointColor ?? l.color ?? cssVar("--series-1"))
          .on("pointerenter.hot", light(true)).on("pointerleave.hot", light(false))
          .on("pointerenter.tip pointermove.tip", (e, d) => showTip(runTip(d), e.clientX, e.clientY));
        return;
      }
      one.append("path").datum(data).attr("fill", "none").attr("stroke", l.color ?? cssVar("--series-1"))
        .attr("stroke-width", l.width ?? 2).attr("stroke-linejoin", "round").attr("d", line).attr("data-line", l.name);
      // a wider, invisible copy takes the pointer, so a 1 px line is easy to hover; the tooltip names the nearest sample
      one.append("path").datum(data).attr("class", "hit").attr("fill", "none").attr("stroke", "transparent").attr("stroke-width", 9)
        .attr("d", line).on("pointerenter.hot", light(true)).on("pointerleave.hot", light(false))
        .on("pointerenter.tip pointermove.tip", (e) => {
          // the sample nearest the pointer on screen, in both directions: a line whose x doubles back passes the same
          // x more than once
          const [px, py] = d3.pointer(e, plot.node());
          const dist = (d) => (x(d[0]) - px) ** 2 + (y(d[1]) - py) ** 2;
          const d = shown.reduce((a, b) => (dist(b) < dist(a) ? b : a), shown[0]);
          if (d) showTip(runTip(d), e.clientX, e.clientY);
        });
      return;
    }
    (l.run ? runs : plot).append("path").datum(data).attr("fill", "none").attr("stroke", l.color ?? cssVar("--series-1"))
      .attr("stroke-width", l.width ?? 2).attr("stroke-linejoin", "round").attr("d", line)
      .attr("data-line", l.name);
    if (l.label) {
      const last = [...data].reverse().find((d) => ok(d[0], d[1]));
      if (last) g.append("text").attr("x", x(last[0]) + 4).attr("y", y(last[1])).attr("dy", "0.32em").text(l.label);
    }
    if (tip && l.marks !== false) {
      const marks = plot.append("g").selectAll("circle").data(data.filter((d) => ok(d[0], d[1]))).join("circle")
        .attr("cx", (d) => x(d[0])).attr("cy", (d) => y(d[1])).attr("r", l.r ?? (l.dots ? 3.5 : 4))
        .attr("fill", l.dots ? (l.color ?? cssVar("--series-1")) : "transparent")
        // `ring`: a surface ring that sets a dot off from the line under it
        .attr("stroke", l.ring ?? "none").attr("stroke-width", l.ring ? 2 : null).attr("class", "mark").attr("aria-label", (d) => tip(l, d[2]).join(", "));
      bindTip(marks, (d) => tip(l, d[2]));
      marks.on("focus.ring", function () { d3.select(this).attr("stroke", cssVar("--focus")).attr("stroke-width", 2); })
        .on("blur.ring", function () { d3.select(this).attr("stroke", l.ring ?? "none").attr("stroke-width", l.ring ? 2 : null); });
    }
  });
  if (marker && inX(marker.t)) {   // a labelled break, e.g. where runs start to stop
    g.append("line").attr("x1", x(marker.t)).attr("x2", x(marker.t)).attr("y1", 0).attr("y2", ih)
      .attr("stroke", cssVar("--status-warning")).attr("stroke-width", 1.5).attr("pointer-events", "none");
    const label = g.append("text").attr("x", x(marker.t) + 4).attr("y", ih - 6).text(marker.label);
    if (x(marker.t) + 4 + label.node().getComputedTextLength() > iw) label.attr("x", x(marker.t) - 4).attr("text-anchor", "end");
  }
  if (cursor !== null && inX(cursor)) {
    g.append("line").attr("class", "cursor").attr("x1", x(cursor)).attr("x2", x(cursor)).attr("y1", 0).attr("y2", ih)
      .attr("stroke", cssVar("--text-secondary")).attr("stroke-dasharray", "3 3").attr("pointer-events", "none");
  }
  return { x, y, runEvery, offLog, bandOff };
}

// rows: [{key, label, estimate, lo, hi, n, mark?: "solid"|"hollow", note?: string, tip: [strings], points?: [{value, hollow?, tip?}]}]; margin: [lo, hi]
// shaded in neutral grey; reference: a value drawn as a line; note: text at the row's right end (e.g. "3 of 4");
// xFormat: a tick format. Horizontal dot-and-interval, one row per item, one shared x-axis.
// Narrow (under NARROW px, UX-105): each row's label goes on its own line(s) above its row, in full; three ticks; the
// axis caption wraps. Each mark's aria-label starts with the row's full label, at every width.
const NARROW = 480;
const CHAR_W = 6.6;   // the average width of a 12px label character, for wrapping SVG text (which doesn't wrap)
function wrapText(text, maxChars) {
  const lines = [];
  let cur = "";
  for (const w of String(text).split(/\s+/).filter(Boolean)) {
    if (cur && (cur + " " + w).length > maxChars) { lines.push(cur); cur = w; } else cur = cur ? `${cur} ${w}` : w;
  }
  if (cur) lines.push(cur);
  // a word longer than a line is cut into pieces rather than left to run off the chart
  return lines.flatMap((l) => (l.length <= maxChars ? [l] : l.match(new RegExp(`.{1,${maxChars}}`, "g"))));
}
function wrapInto(textSel, lines, x, lineH = 14) {
  lines.forEach((l, i) => textSel.append("tspan").attr("x", x).attr("dy", i ? lineH : 0).text(l));
}
export function dotInterval(node, { rows, margin = null, reference = null, xLabel = "", rowHeight = 34, xFormat = null }) {
  // measured before it is emptied: an empty chart has no height, and reading layout then would shorten the page and
  // pull the scroll position up (a redraw near the bottom jumped)
  const width = Math.max(200, node.clientWidth || 600);
  node.replaceChildren();
  const narrow = width < NARROW;
  const LINE = 14;
  const noteW = rows.some((r) => r.note) ? Math.min(150, Math.max(64, 14 + 6.5 * Math.max(...rows.map((r) => (r.note ?? "").length)))) : 0;
  const labelW = narrow ? 8 : Math.min(240, Math.max(90, width * 0.38));
  const iw = width - labelW - 24 - noteW;
  // Narrow: each row is its wrapped label's lines, then the dot-and-interval line.
  const labelLines = rows.map((r) => (narrow ? wrapText(r.label, Math.max(12, Math.floor((width - 16) / CHAR_W))) : []));
  const heights = rows.map((r, i) => (narrow ? labelLines[i].length * LINE + 22 : rowHeight));
  const ih = heights.reduce((a, b) => a + b, 0);
  const capLines = narrow && xLabel ? wrapText(xLabel, Math.max(12, Math.floor((width - 16) / CHAR_W))) : [xLabel];
  const bottom = narrow ? 24 + capLines.length * LINE : M.bottom;
  const height = M.top + bottom + ih;
  const svg = d3.select(node).append("svg").attr("class", "dot-interval").attr("viewBox", `0 0 ${width} ${height}`)
    .attr("width", width).attr("height", height);
  const g = svg.append("g").attr("transform", `translate(${labelW},${M.top})`);
  const vals = rows.flatMap((r) => [r.estimate, r.lo, r.hi, ...(r.points ?? []).map((q) => q.value)]).concat(margin ?? []).concat(reference ?? [])
    .filter(Number.isFinite);
  const x = d3.scaleLinear().domain(vals.length ? d3.extent(vals) : [0, 1]).nice().range([0, iw]);
  if (x.domain()[0] === x.domain()[1]) x.domain([x.domain()[0] - 1, x.domain()[0] + 1]);
  const ticks = narrow ? 3 : 5;
  // Each row's centre line (where its dot sits): under its label lines when narrow, mid-row otherwise.
  const tops = heights.map((_, i) => heights.slice(0, i).reduce((a, b) => a + b, 0));
  const mid = rows.map((r, i) => (narrow ? tops[i] + labelLines[i].length * LINE + 9 : tops[i] + heights[i] / 2));
  g.append("g").attr("class", "grid").attr("transform", `translate(0,${ih})`)
    .call(d3.axisBottom(x).ticks(ticks).tickSize(-ih).tickFormat("")).call((s) => s.select(".domain").remove());
  if (margin) {
    g.append("rect").attr("x", x(margin[0])).attr("width", Math.max(1, x(margin[1]) - x(margin[0]))).attr("y", 0)
      .attr("height", ih).attr("fill", cssVar("--margin-band")).attr("stroke", cssVar("--border")).attr("stroke-dasharray", "4 3");
  }
  if (reference !== null && Number.isFinite(reference)) {
    g.append("line").attr("x1", x(reference)).attr("x2", x(reference)).attr("y1", 0).attr("y2", ih)
      .attr("stroke", cssVar("--text-muted")).attr("stroke-width", 1);
  }
  g.append("g").attr("class", "axis").attr("transform", `translate(0,${ih})`).call(d3.axisBottom(x).ticks(ticks).tickFormat(xFormat));
  if (xLabel) {
    const cap = g.append("text").attr("class", "x-caption").attr("y", ih + 30);
    if (narrow) { cap.attr("text-anchor", "start"); wrapInto(cap, capLines, 0, LINE); } else cap.attr("x", iw).attr("text-anchor", "end").text(xLabel);
  }
  const row = g.selectAll("g.row").data(rows).join("g").attr("class", "row")
    .attr("transform", (r, i) => `translate(0,${mid[i]})`);
  if (narrow) {
    row.append("text").attr("class", "row-label").attr("text-anchor", "start").attr("y", (r, i) => -(labelLines[i].length * LINE) + 2)
      .each(function (r, i) { wrapInto(d3.select(this), labelLines[i], 0, LINE); });
  } else {
    // Fit each label to the label column without losing what tells rows apart (UX-225, UX-245, UX-258): a label
    // "experiment: settings" gives up its experiment name first (a leading timestamp, then whole words from the
    // middle, keeping words at both ends), then its end; never its start. Labels that would still read the same keep
    // more of the name until they differ, else fall back to the full label cut at its end.
    // The full label stays in the tooltip and the table.
    const room = labelW - 12;
    const labels = row.append("text").attr("class", "row-label").attr("x", -8).attr("text-anchor", "end").attr("dy", "0.32em")
      .text((r) => r.label);
    const fit = (node, label, keep = 3) => {
      const fits = (s) => { node.textContent = s; return node.getComputedTextLength() <= room; };
      if (keep === 3 && fits(label)) return label;
      const cut = label.indexOf(": ");
      const head = cut > 0 ? label.slice(0, cut) : "", tail = cut > 0 ? label.slice(cut) : label;
      // whole words only (UX-258): a leading timestamp goes first, then tokens from the middle; half a word only when
      // no whole token fits at either end
      const bare = head.replace(/^\d{8}-\d{6}-/, "");
      const toks = bare.split(/(?<=[-_ ])/);
      const mid = (k) => {
        if (bare.length <= 2 * k + 1) return bare;
        let a = 0, b = 0, sa = "", sb = "";
        while (a < toks.length && (sa + toks[a]).length <= k) sa += toks[a++];
        while (b < toks.length - a && (toks[toks.length - 1 - b] + sb).length <= k) sb = toks[toks.length - 1 - b++] + sb;
        if (a + b >= toks.length) return bare;
        return sa || sb ? `${sa}…${sb}` : `${bare.slice(0, k)}…${bare.slice(-k)}`;
      };
      // 1. the experiment name loses its middle, down to `keep` characters at each end
      if (head) for (let k = Math.floor((head.length - 2) / 2); k >= keep; k--) if (fits(`${mid(k)}${tail}`)) return `${mid(k)}${tail}`;
      // 2. then the end goes
      let s = head ? `${mid(keep)}${tail}` : label;
      if (fits(s)) return s;
      while (s.length > 4) { s = s.slice(0, -1); if (fits(`${s.trimEnd()}…`)) return `${s.trimEnd()}…`; }
      return `${s.trimEnd()}…`;
    };
    const nodes = labels.nodes(), whole = rows.map((r) => r.label);
    const shown = nodes.map((n, i) => fit(n, whole[i]));
    // Distinct after fitting: rows whose full labels differ but whose shortened ones collide keep more of the name.
    const clashes = () => shown.map((s, i) => i).filter((i) => shown.some((s, j) => j !== i && s === shown[i] && whole[j] !== whole[i]));
    const longest = Math.max(...whole.map((l) => l.length));
    for (let keep = 4, c = clashes(); c.length && keep <= longest; keep++, c = clashes()) for (const i of c) shown[i] = fit(nodes[i], whole[i], keep);
    for (const i of clashes()) shown[i] = fit(nodes[i], whole[i], longest);   // the full label, cut at its end
    nodes.forEach((n, i) => { n.textContent = shown[i]; });
  }
  // Each run's value (`row.points`: [{value, hollow, tip}]), behind the interval and the mean so both stay on top:
  // hovering one shows its tooltip, but none is focused (the runs are many; the run's page lists it), and they are
  // shown, hidden and faded by the Show each run control.
  row.filter((r) => r.points?.length).append("g").attr("class", "run-marks").attr("aria-hidden", "true")
    .selectAll("circle").data((r) => r.points.filter((q) => Number.isFinite(q.value))).join("circle")
    .attr("cx", (q) => x(q.value)).attr("cy", (q, i) => ((i * 5) % 11) - 5).attr("r", 3.5)
    .attr("fill", (q) => (q.hollow ? cssVar("--surface-1") : cssVar("--series-1"))).attr("stroke", cssVar("--series-1")).attr("stroke-width", 1)
    .attr("class", "run").on("pointerenter.tip pointermove.tip", (e, q) => q.tip && showTip(q.tip, e.clientX, e.clientY)).on("pointerleave.tip", hideTip);
  row.filter((r) => Number.isFinite(r.lo) && Number.isFinite(r.hi)).append("line")
    .attr("x1", (r) => x(r.lo)).attr("x2", (r) => x(r.hi)).attr("stroke", cssVar("--series-1")).attr("stroke-width", 2)
    .attr("stroke-linecap", "round");
  const full = (r) => (r.tip[0] === r.label ? r.tip : [r.label, ...r.tip]);   // the full label first, never cut
  // With runs drawn behind it, the estimate gets a surface halo and a dark ring, so it never reads as one more run (UX-282).
  row.filter((r) => Number.isFinite(r.estimate) && r.points?.length).append("g").attr("class", "halo").attr("aria-hidden", "true")
    .append("circle").attr("cx", (r) => x(r.estimate)).attr("r", 7).attr("fill", cssVar("--surface-1"));
  const dots = row.filter((r) => Number.isFinite(r.estimate)).append("circle").attr("cx", (r) => x(r.estimate))
    .attr("r", 5).attr("stroke", (r) => cssVar(r.points?.length ? "--text-primary" : "--series-1")).attr("stroke-width", 2)
    .attr("fill", (r) => (r.mark === "hollow" ? cssVar("--surface-1") : cssVar("--series-1")))
    .attr("aria-label", (r) => full(r).join(", "));
  bindTip(dots, (r) => r.tip);
  row.filter((r) => r.note).append("text").attr("x", iw + 14).attr("dy", "0.32em").text((r) => r.note);
  return { x };
}


// Market view (metaplan P6). Quotes and trades in the order they happened, on one price axis, over the competitive
// interval (a shaded band) and the CE price (a dashed line). quotes: [{x, price, side: "bid"|"ask", t}];
// trades: [{x, price, t, tip: [strings]}]; periods: [{t, x0, x1}] (a rule and a label at each period's start);
// reference: {ce_price, lo, hi} (any may be null); upTo: a period after which marks are drawn faded.
// Quotes are many, so they are drawn without focus or tooltips (their table twin lists them); trades are marks.
export function marketScatter(node, { quotes, trades, periods = [], reference = null, upTo = null, height = 300,
  xLabel = "quote order (periods marked)", yLabel = "price" }) {
  if (!quotes.length && !trades.length) {
    node.replaceChildren();
    const p = document.createElement("p");
    p.className = "empty-state";
    p.textContent = "No quotes or trades to draw.";
    node.append(p);
    return null;
  }
  const { svg, iw, ih } = svgFor(node, height);
  const g = svg.append("g").attr("transform", `translate(${M.left},${M.top})`);
  const ref = reference ?? {};
  const fin = (v) => typeof v === "number" && Number.isFinite(v);
  const xs = quotes.map((q) => q.x).concat(trades.map((t) => t.x));
  const ys = quotes.map((q) => q.price).concat(trades.map((t) => t.price), [ref.ce_price, ref.lo, ref.hi]).filter(fin);
  const x = d3.scaleLinear().domain([Math.min(0, ...xs), Math.max(1, ...xs)]).range([0, iw]);
  // Padded, so quotes at the lowest and highest prices (a market's price menu ends there) sit inside the frame, not on it.
  const [ylo, yhi] = d3.extent(ys);
  const pad = (yhi - ylo) * 0.04 || 1;
  const y = d3.scaleLinear().domain([ylo - pad, yhi + pad]).nice().range([ih, 0]);
  if (fin(ref.lo) && fin(ref.hi)) {
    g.append("rect").attr("class", "ce-band").attr("x", 0).attr("width", iw).attr("y", y(Math.max(ref.lo, ref.hi)))
      .attr("height", Math.max(1, Math.abs(y(ref.lo) - y(ref.hi)))).attr("fill", cssVar("--band-strong"));
  }
  axes(g, x, y, iw, ih, { xLabel, yLabel, xInteger: true });
  for (const p of periods) {
    if (!fin(p.x0)) continue;
    g.append("line").attr("class", "period-rule").attr("x1", x(p.x0)).attr("x2", x(p.x0)).attr("y1", 0).attr("y2", ih)
      .attr("stroke", cssVar("--border")).attr("stroke-width", 1);
    g.append("text").attr("x", x(p.x0) + 3).attr("y", 10).text(`P${p.t}`);
  }
  const faded = (t) => upTo !== null && t > upTo;
  const qg = g.append("g").attr("aria-hidden", "true");
  // Bids are hollow circles and asks hollow squares, so the side never rests on colour alone (WCAG 1.4.1; dark-theme
  // check); trades are filled circles. The legend draws the same shapes (UX-247).
  qg.selectAll("circle").data(quotes.filter((q) => q.side === "bid")).join("circle").attr("class", "quote bid")
    .attr("cx", (q) => x(q.x)).attr("cy", (q) => y(q.price)).attr("r", 3.5).attr("fill", "none")
    .attr("stroke", cssVar("--series-1")).attr("stroke-width", 1)
    .attr("opacity", (q) => (faded(q.t) ? 0.2 : 0.7));
  qg.selectAll("rect.quote").data(quotes.filter((q) => q.side === "ask")).join("rect").attr("class", "quote ask")
    .attr("x", (q) => x(q.x) - 3.5).attr("y", (q) => y(q.price) - 3.5).attr("width", 7).attr("height", 7).attr("fill", "none")
    .attr("stroke", cssVar("--series-2")).attr("stroke-width", 1)
    .attr("opacity", (q) => (faded(q.t) ? 0.2 : 0.7));
  if (fin(ref.ce_price)) {
    g.append("line").attr("class", "ce-line").attr("data-ref", "ce_price").attr("x1", 0).attr("x2", iw)
      .attr("y1", y(ref.ce_price)).attr("y2", y(ref.ce_price)).attr("stroke", cssVar("--text-primary"))
      .attr("stroke-width", 1.5).attr("stroke-dasharray", "6 4").attr("pointer-events", "none");
    g.append("text").attr("x", iw + 4).attr("y", y(ref.ce_price)).attr("dy", "0.32em").text("CE");
  }
  const marks = g.append("g").selectAll("circle").data(trades).join("circle").attr("class", "trade mark")
    .attr("cx", (t) => x(t.x)).attr("cy", (t) => y(t.price)).attr("r", 4.5).attr("fill", cssVar("--series-3"))
    .attr("stroke", cssVar("--surface-1")).attr("stroke-width", 1).attr("opacity", (t) => (faded(t.t) ? 0.25 : 1))
    .attr("aria-label", (t) => t.tip.join(", "));
  bindTip(marks, (t) => t.tip);
  marks.on("focus.ring", function () { d3.select(this).attr("stroke", cssVar("--focus")).attr("stroke-width", 2); })
    .on("blur.ring", function () { d3.select(this).attr("stroke", cssVar("--surface-1")).attr("stroke-width", 1); });
  return { x, y };
}
