// The pure math behind a chosen x-axis (Jim, 2026-11-02): any model-level reporter, not only time, can be a chart's x.
// No DOM, no D3: Node imports this file in tests/check_data.mjs, and the DGA viewer's viz/xaxis.mjs builds on it (run
// viz/check_xaxis.mjs after a change). No model names: the x options are the reporters a manifest declares. Design: Projects/DistributedGeneticAlgorithms/08-viz-x-axis-and-reference-visualizations.md,
// extended from a mean line to the pages' bands.
//
// A run's samples are aligned arrays: t[i] is the tick (or period) of sample i, and each reporter's column holds its
// value there. x and y are paired by that index, never by each column's own length.
//
// Every cross-run statistic (average line, percentile band) is taken at a common x, or not drawn:
// - x = time: per tick, as bandByTick in stats.js already does;
// - x moves one way within each run (never decreases, like a running total, or never increases, like a stock drawn
//   down): each run is interpolated onto a grid over the x-range every run covers, and the statistics are taken per
//   grid point;
// - x rises and falls within a run: the runs reach a given x at different times, and more than once, so no statistic
//   at a common x exists. The chart draws the runs alone and says why.
// The statistics never depend on the scale chosen for display: they use every finite sample and linear interpolation
// whatever the axes, on a linear grid (or, on request, one spaced in log x: where the points sit changes, not the value
// at a point); a log axis only leaves out, when drawing, what it can't draw.
import { finite, mean, quantile } from "./stats.js";

export const TIME = "";   // the default x: the samples' own t (tick or period)

// The axis scales a reader can choose, as one choice: [value, label, logX, logY].
export const SCALES = [["linear", "linear", false, false], ["logy", "log y-axis", false, true], ["logx", "log x-axis", true, false],
  ["loglog", "log on both axes", true, true]];
export function scaleOf(value) {
  const s = SCALES.find((x) => x[0] === value) ?? SCALES[0];
  return { value: s[0], label: s[1], logX: s[2], logY: s[3] };
}

// Which way x moves over its finite values in time order: "up" (never decreases), "down" (never increases), "flat"
// (one value throughout), or null (it rises and falls).
export function direction(xs) {
  const v = xs.filter(finite);
  let up = false, down = false;
  for (let i = 1; i < v.length; i++) { if (v[i] > v[i - 1]) up = true; else if (v[i] < v[i - 1]) down = true; }
  return up && down ? null : up ? "up" : down ? "down" : "flat";
}

// A table's column `name` ({columns, rows}), with non-finite values as null; null when the table has no such column.
export function columnOf(tab, name) {
  const ci = tab.columns.indexOf(name);
  return ci < 0 ? null : tab.rows.map((r) => (finite(r[ci]) ? r[ci] : null));
}

// A clock the model declares (FU4, Jim 2026-11-03): a model-level reporter marked `cumulative` is a count per tick
// (e.g. units exchanged), and its running total is an x choice named "cumulative <name>", as the DGA viewer's
// cumulative exchanges. A missing or non-finite sample adds nothing, and neither do rows a table lacks (clockCover and
// clockNote say so in the caption); a negative count makes the total fall. The total is the model's own only when every tick is sampled, so the
// clock is offered only then, and a table sampled less often has no such column.
const CUMULATIVE = "cumulative ";
// The count a clock name totals ("cumulative trades" -> "trades"), or null when the name isn't a clock's.
export const clockBase = (x) => (x?.startsWith(CUMULATIVE) ? x.slice(CUMULATIVE.length) : null);
export function runningTotal(col) {
  let s = 0;
  return col.map((v) => (s += finite(v) ? v : 0));
}

// The x choices a manifest offers after time: each declared clock, then each model-level reporter, as {value, text}
// for axisControls' setOptions (`units: false` leaves units out of the text). A clock also carries `clock`, the
// reporter it totals. `every` is the runs' sampling interval (the manifest's design.every): a clock needs 1, and
// otherwise is listed but disabled, `why` saying why and what to do (`timeWord` is the data's tick or period). A
// reporter already named like the clock keeps the name, and no clock is made for it.
export function xChoices(reporters, every, { units = true, timeWord = "tick" } = {}) {
  const model = reporters.filter((r) => r.level === "model");
  const text = (n, u) => (units && u ? `${n} (${u})` : n);
  const clocks = model.filter((r) => r.cumulative && !model.some((o) => o.name === CUMULATIVE + r.name)).map((r) => {
    const value = CUMULATIVE + r.name, clock = r.name;
    if (every === 1) return { value, text: text(value, r.unit), clock };
    const why = (finite(every) ? `these runs are sampled every ${every} ${timeWord}s, so a running total of the samples would undercount`
      : `these runs don't record how often they were sampled, and a running total is right only when every ${timeWord} is`) +
      `; rerun with every ${timeWord} sampled (every = 1) to use it`;
    return { value, text: `${value} (unavailable)`, disabled: true, clock, why };
  });
  return [...clocks, ...model.map((r) => ({ value: r.name, text: text(r.name, r.unit) }))];
}

// The choices every list offers (the families compared), by value and kind (a clock never matches a reporter that is
// only named like one): a choice disabled in any list is disabled.
export function commonChoices(lists) {
  if (!lists.length) return [];
  const same = (c) => (o) => o.value === c.value && o.clock === c.clock;
  return lists[0].filter((c) => lists.every((l) => l.some(same(c))))
    .map((c) => lists.map((l) => l.find(same(c))).find((o) => o.disabled) ?? c);
}

// The sentence for an address whose x is a clock these runs can't offer, or null (the page then says the reporter
// isn't recorded).
export function clockRefused(choices, x) {
  const c = choices.find((o) => o.value === x && o.disabled);
  return c ? `"${x}" isn't offered as the x-axis: ${c.why}` : null;
}

// The samples a running total passes over, from the times `ts` and the counts `col` (non-finite as null): a count missing
// after t = 0 (t = 0 is before the first step, when nothing was counted) and a time skipped between rows. Times that repeat or
// fall add nothing. Times outside the rows aren't samples passed over: a run may never have run them (clockCover).
export function missingCounts(ts, col) {
  let n = 0, last = ts[0];
  col.forEach((v, i) => {
    if (v === null && ts[i] !== 0) n++;
    n += Math.max(0, ts[i] - last - 1);
    last = Math.max(last, ts[i]);
  });
  return n;
}

// What one table's clock covers (UX-401, UX-501): `late`, the first row's time when the total can only count from there (a first
// row at t = 0 or 1 misses nothing; period data are numbered from 1), else null; and `missing` (missingCounts). Null when `x` isn't
// a clock computed here, including a table not sampled every tick (xColumn gives it no clock, so nothing of it is drawn).
export function clockCover(tab, x) {
  if (!x?.startsWith(CUMULATIVE) || tab.columns.includes(x) || tab.every !== 1) return null;
  const col = columnOf(tab, x.slice(CUMULATIVE.length));
  if (!col) return null;
  const ts = tab.rows.map((r) => r[0]);
  return { late: ts[0] > 1 ? ts[0] : null, missing: missingCounts(ts, col) };
}

// The caption's sentences for the covers of the runs drawn, or "". `band` names the average drawn with a band at a common total,
// when there is one: runs that start late then sit at later times than the others at a given total (UX-503).
export function clockNote(covers, x, { timeWord = "tick", band = null } = {}) {
  const runs = covers.filter(Boolean), one = runs.length === 1, out = [];
  const late = runs.filter((c) => c.late !== null), holes = runs.filter((c) => c.missing > 0);
  if (late.length) {
    const t = Math.max(...late.map((c) => c.late)).toLocaleString("en-US"), at = timeWord === "period" ? `period ${t}` : `t = ${t}`;
    out.push(one ? `This run's samples start at ${at}, so ${x} counts only from there.`
      : `${late.length} of ${runs.length} runs start${late.length === 1 ? "s" : ""} late, the latest at ${at}, so ${x} counts only from there.`);
    if (band && !one) out.push(`So at a given total ${late.length === 1 ? "that run" : "these runs"} may be at later ${timeWord}s than the others, in the ${band} and band too.`);
  }
  if (holes.length) {
    const m = holes.reduce((n, c) => n + c.missing, 0), few = m === 1, where = one ? "" : `, in ${holes.length} of the ${runs.length} runs,`;
    out.push(`${m} missing sample${few ? "" : "s"}${where} add${few ? "s" : ""} nothing to ${x}: the total leaves out whatever happened at ${few ? `that ${timeWord}` : `those ${timeWord}s`}.`);
  }
  return out.join(" ");
}

// The x column for a choice: a declared clock's running total, else the column. xChoices offers a clock from the
// manifest's design.every; the table's own `every` is checked again here, so a table that says otherwise gives no
// column (and the page says the run records no such x) rather than a total that undercounts.
export function xColumn(tab, x) {
  if (x.startsWith(CUMULATIVE) && !tab.columns.includes(x)) {
    const col = columnOf(tab, x.slice(CUMULATIVE.length));
    return col && tab.every === 1 ? runningTotal(col) : null;
  }
  return columnOf(tab, x);
}

// A run's trace frames as a table, so a trace's x-axis is read as a table's is (xColumn, clockCover): its scalars as columns, non-finite
// as null by columnOf, a scalar no frame has as no column. `every` is the manifest's (undefined for a lone trace, which declares no clock).
export function traceTable(frames, every) {
  const names = [...new Set(frames.flatMap((f) => Object.keys(f.scalars)))];
  return { columns: ["t", ...names], every, rows: frames.map((f) => [f.t, ...names.map((n) => f.scalars[n] ?? null)]) };
}

// The x choices a batch's traces offer after time: each clock the manifest declares on one of the traces' scalars, then the scalars.
export function traceChoices(names, reporters, every, opts) {
  return [...xChoices(reporters, every, opts).filter((c) => c.clock && names.includes(c.clock)), ...names];
}

// Pair x and y by sample index into [x, y, t, i] points (i: the sample's index). `pts`: the points a chart can draw
// (finite, and positive on a log axis); `all`: every finite pair, which the statistics use whatever the scale. The
// counts say what was left out and why. `xDir` is judged on every finite x, before anything is left out.
export function pairPoints(t, xs, ys, { logX = false, logY = false } = {}) {
  const pts = [], all = [];
  const dropped = { missing: 0, nonPositiveX: 0, nonPositiveY: 0 };
  const n = Math.min(t.length, xs.length, ys.length);
  for (let i = 0; i < n; i++) {
    const x = xs[i], y = ys[i];
    if (!finite(x) || !finite(y)) { dropped.missing++; continue; }
    all.push([x, y, t[i], i]);
    if (logX && x <= 0) { dropped.nonPositiveX++; continue; }
    if (logY && y <= 0) { dropped.nonPositiveY++; continue; }
    pts.push([x, y, t[i], i]);
  }
  // y's values over all its samples, even where x has none (a missing x column must not hide the run)
  const yCount = ys.slice(0, t.length).filter(finite).length;
  return { pts, all, dropped, yCount, xDir: direction(xs.slice(0, n)) };
}

// What a log axis leaves out over runs from pairPoints, each sample counted on one axis (UX-006): {x, y}.
export function sumDropped(runs) {
  const off = { x: 0, y: 0 };
  for (const r of runs) { off.x += r.dropped.nonPositiveX; off.y += r.dropped.nonPositiveY; }
  return off;
}

// y at x by linear interpolation along points sorted by x ([x, y, t, i]); null outside their range, and null inside a
// gap: between two points that aren't neighbouring samples (a sample between them has no value), nothing is invented.
// Where x stays level over several samples (a running total that didn't move), the last of them in x order is used.
export function interpolate(pts, x) {
  if (!pts.length || x < pts[0][0] || x > pts[pts.length - 1][0]) return null;
  let lo = 0, hi = pts.length - 1;
  while (hi - lo > 1) { const mid = (lo + hi) >> 1; if (pts[mid][0] <= x) lo = mid; else hi = mid; }
  const [x0, y0, , i0] = pts[lo], [x1, y1, , i1] = pts[hi];
  if (x === x1) return y1;
  if (x === x0 || x1 === x0) return y0;
  if (i0 !== undefined && i1 !== undefined && Math.abs(i1 - i0) !== 1) return null;   // a gap
  return y0 + ((x - x0) / (x1 - x0)) * (y1 - y0);
}

// The grid a band over x is taken on: `gridN` points from lo to hi, with exact ends, evenly spaced, or evenly spaced in
// log x when `log` and lo > 0 (where the points sit, for a log axis; the values at them don't change).
export function grid(lo, hi, gridN = 200, log = false) {
  const out = [], lg = log && lo > 0;
  for (let i = 0; i < gridN; i++) {
    const u = i / (gridN - 1);
    out.push(lg ? Math.exp(Math.log(lo) + u * (Math.log(hi) - Math.log(lo))) : lo + u * (hi - lo));
  }
  out[0] = lo; out[gridN - 1] = hi;
  return out;
}

// Rows like stats.js bandByTick's ({t, n, mean, q<p>...}, with t the x), taken at a common x over `runs`, each from
// pairPoints ({all, xDir, yCount}; a bare {pts} also works). `mean`: the average taken (stats.js mean unless a caller
// gives its own, e.g. a geometric mean for prices); `count`: a row's n from the values at its x (all of them unless a
// caller's mean leaves some out, e.g. a geometric mean counts only values above zero); `logGrid`: grid points spaced in
// log x (see grid). Returns
//   { mode: "grid", rows, range: [lo, hi], N, blank, noMean, start, end }: N runs; `blank` rows with no statistics,
//     either where some run has a gap (fewer than N values) or where every run has a value but `mean` gives none (`noMean` of them,
//     e.g. a geometric mean where no value is above zero); `start`/`end` the runs whose x-range sets lo and hi; or
//   { mode: "none", rows: [], reason, k }: "no x" (k runs have values but none at an x), "rises and falls" (in k runs),
//     "does not change" (x is one value in every run), "no shared range", or "no values".
export function bandAtX(runs, probs, { gridN = 200, mean: avg = mean, count = (ys) => ys.length, logGrid = false } = {}) {
  const need = runs.filter((r) => (r.yCount ?? (r.all ?? r.pts).length) > 0);
  if (!need.length) return { mode: "none", rows: [], reason: "no values" };
  const ptsOf = (r) => r.all ?? r.pts;
  const noX = need.filter((r) => !ptsOf(r).length).length;
  if (noX) return { mode: "none", rows: [], reason: "no x", k: noX };
  const dirOf = (r) => (r.xDir !== undefined ? r.xDir : direction(ptsOf(r).map((p) => p[0])));
  const both = need.filter((r) => dirOf(r) === null).length;
  if (both) return { mode: "none", rows: [], reason: "rises and falls", k: both };
  if (need.every((r) => dirOf(r) === "flat")) return { mode: "none", rows: [], reason: "does not change" };
  // each run's points in x order (a run whose x falls is read backwards)
  const live = need.map((r) => ({ r, pts: dirOf(r) === "down" ? [...ptsOf(r)].reverse() : ptsOf(r) }));
  const start = live.reduce((a, b) => (b.pts[0][0] > a.pts[0][0] ? b : a));
  const end = live.reduce((a, b) => (b.pts.at(-1)[0] < a.pts.at(-1)[0] ? b : a));
  const lo = start.pts[0][0], hi = end.pts.at(-1)[0];
  if (!(hi > lo)) return { mode: "none", rows: [], reason: "no shared range" };
  let blank = 0, noMean = 0;
  const rows = grid(lo, hi, gridN, logGrid).map((x) => {
    const ys = live.map((l) => interpolate(l.pts, x)).filter(finite);
    // some run has a gap here (no statistic over only some of the runs), or the mean leaves out every value
    const m = ys.length < live.length ? null : avg(ys);
    if (m === null) {
      blank++;
      if (ys.length === live.length) noMean++;
      const row = { t: x, n: count(ys), mean: null };
      for (const p of probs) row[`q${p}`] = null;
      return row;
    }
    const row = { t: x, n: count(ys), mean: m };
    for (const p of probs) row[`q${p}`] = quantile(ys, p);
    return row;
  });
  return { mode: "grid", rows, range: [lo, hi], N: live.length, blank, noMean, start: start.r, end: end.r };
}

// The sentence a caption gives for what log axes leave out: samples with x <= 0, samples with y <= 0 (each counted on
// one axis), and band rows whose lower edge is <= 0. Empty when nothing was left out.
export function logNote({ x = 0, y = 0, band = 0 }, xName, yName) {
  const n = (k, one, many) => `${k} ${k === 1 ? one : many}`;
  const parts = [x ? `${n(x, "sample", "samples")} with ${xName} at zero or below` : null, y ? `${n(y, "sample", "samples")} with ${yName} at zero or below` : null]
    .filter(Boolean);
  const s = parts.length ? `${parts.join(" and ")} ${x + y === 1 ? "isn't" : "aren't"} drawn: a log axis can't show ${x + y === 1 ? "it" : "them"}.` : "";
  return (s + (band ? `${s ? " " : ""}The band is left blank at ${n(band, "point", "points")} where its lower edge is zero or below.` : "")).trim();
}

// The caption's sentence on a log scale's effect on the statistics (UX-001). `band: false` for a chart with an average
// and no band (the DGA viewer's ensemble).
export const sameOnEveryScale = (avg, { band = true } = {}) => (band
  ? `The ${avg} and band are computed the same way on every scale; the scale changes only how they are drawn.`
  : `The ${avg} is computed the same way on every scale; the scale changes only how it is drawn.`);

// Why bandAtX gave no band, as a clause for a caption ("<x> rises and falls within 9 of the 16 runs, so …"), with the
// count of runs that caused it (UX-003). `total`: the runs considered.
export function xReason(atX, xName, total) {
  const of = (k) => (k === total ? (total === 1 ? "the run" : `every one of the ${total} runs`) : `${k} of the ${total} runs`);
  switch (atX.reason) {
    case "no x": return `${of(atX.k)} ${atX.k === 1 && total !== 1 ? "has" : "have"} values but no ${xName} to place them at`;
    case "rises and falls": return `${xName} rises and falls within ${of(atX.k)}, so ${total === 1 ? "it passes" : "the runs pass"} the same ${xName} at different times and more than once, and no average at a common ${xName} exists`;
    case "does not change": return `${xName} stays at one value within each run, so there is no range of ${xName} to follow`;
    case "no shared range": return `the runs' ${xName} ranges don't overlap, so no ${xName} is reached by every run`;
    default: return "no run has a value to draw";
  }
}
