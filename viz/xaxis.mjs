// viz/xaxis.mjs — the DGA viewer's own part of its selectable x-axis and ensemble view. No DOM, no d3: the viewer
// (viz/index.html) imports it, and viz/check_xaxis.mjs tests it in node.
//
// The model-agnostic math (pairing by sample index, which way x moves, interpolation that leaves gaps blank, the
// average at a common x and why there is none) is the analytics app's, analytics/lib/xaxis.js, imported here so the
// two apps compute the same thing. What stays here is the viewer's: the tick name, the cumulative-exchanges clock, a
// geometric mean for prices, burn-in, the cubic fit and the final values. Design and the reference it follows:
// Projects/DistributedGeneticAlgorithms/08-viz-x-axis-and-reference-visualizations.md.
// A series is an array of numbers or nulls aligned to a tick array (index i <-> tick ticks[i]); the recorder keeps
// that alignment (viz/index.html `record`).
import { finite, mean as arithmeticMean } from "../analytics/lib/stats.js";
import { bandAtX, direction, pairPoints as pairShared, sameOnEveryScale, xReason } from "../analytics/lib/xaxis.js";

export const TICK = "tick";
// A derived clock: running total of `exchanges` (units settled per tick) — the paper's transactions time.
export const CUM_EXCHANGES = "cumulative exchanges";
// Series whose cross-run mean is geometric. The reference takes `gmean` of every series named *price; of the DGA's
// series only `average_price` is one (price_dispersion is a spread, not a price, so it stays arithmetic).
export const GEOMETRIC = new Set(["average_price"]);

/** Running total of a per-tick count; a null (no record yet, e.g. tick 0) counts as 0. */
export function cumulative(values) {
  let s = 0;
  return values.map((v) => (s += finite(v) ? v : 0));
}

/** The x options a set of series offers: tick, the derived clock when its input exists, then every series. */
export function xOptions(seriesNames) {
  const out = [TICK];
  if (seriesNames.includes("exchanges")) out.push(CUM_EXCHANGES);
  return out.concat(seriesNames);
}

/** The x values for `xName` over `ticks` + `series`, or null when this run doesn't record them. */
export function xValues(xName, ticks, series) {
  if (xName === TICK) return ticks.slice();
  if (xName === CUM_EXCHANGES) return series.exchanges ? cumulative(series.exchanges) : null;
  return series[xName] ? series[xName].slice() : null;
}

/**
 * The shared pairPoints (analytics/lib/xaxis.js) after burn-in: ticks below `burnIn` are left out first and counted.
 * `pts` are what the axes can draw, `all` every finite pair (what the mean uses, whatever the scale), and
 * `logDropped` how many a log axis hides, so a chart can say what it left out instead of clipping silently.
 */
export function pairPoints(ticks, xs, ys, { burnIn = 0, logX = false, logY = false } = {}) {
  const n = Math.min(ticks.length, xs.length, ys.length);
  let k = 0;
  while (k < n && ticks[k] < burnIn) k++;
  const p = pairShared(ticks.slice(k, n), xs.slice(k, n), ys.slice(k, n), { logX, logY });
  return { ...p, dropped: { burnIn: k, ...p.dropped }, logDropped: p.dropped.nonPositiveX + p.dropped.nonPositiveY };
}

/** True when x moves one way along the points (in tick order): draw a function line; otherwise a path with dots. */
export const isMonotone = (pts) => direction(pts.map((p) => p[0])) !== null;

// The caption on a log scale, shared with the analytics app; the viewer's ensemble draws a mean and no band.
export { sameOnEveryScale };

// The values a geometric mean can use: finite and above zero.
const aboveZero = (v) => finite(v) && v > 0;

/** Mean of finite values; geometric when `geometric` (values must be > 0, others are skipped). */
export function mean(values, geometric = false) {
  if (!geometric) return arithmeticMean(values);
  const logs = values.filter(aboveZero).map(Math.log);
  return logs.length ? Math.exp(logs.reduce((a, b) => a + b, 0) / logs.length) : null;
}

/**
 * The cross-run mean curve, a mean over runs AT the same x (defect 3 in doc 08), over every finite sample whatever
 * the axes' scale (a log axis only hides, when drawing, what it can't show; on a log x the grid points are spaced in
 * log x so the first decades aren't thin, and the mean at each of them is the same as on a linear axis):
 * - x = tick: the mean at each tick over the runs that have a value there;
 * - x moves one way in every run: the analytics app's bandAtX, on a grid (spaced in log x on a log x) over the x-range
 *   every run covers;
 *   a point where some run has a gap gets no mean (y null), so the line breaks there instead of bridging it;
 * - otherwise (x rises and falls, e.g. population): no mean line, and the reason (xReason) for the chart to show.
 * Geometric for the series in GEOMETRIC: a geometric mean leaves out values at or below zero, so nRuns counts only the
 * values above zero, a tick with none above zero gets no point (the line joins the ticks either side), and a grid
 * point with none gets a null y. `runs` = [{ all | pts }] from pairPoints.
 * Returns { mode, line: [[x, y, nRuns]], reason, why, blank, noMean, leftOut }: `why` is bandAtX's reason code ("rises
 * and falls", …; null when there is a line); `blank` the grid points left blank because some run has a gap there,
 * `noMean` the ticks or grid points with values but none a geometric mean can use, and `leftOut` the ticks or grid
 * points with a mean that leaves out some value at or below zero.
 */
export function ensembleMean(runs, { xName, yName, gridN = 200, logX = false } = {}) {
  const geometric = GEOMETRIC.has(yName);
  const count = (ys) => (geometric ? ys.filter(aboveZero).length : ys.length);
  const live = runs.filter((r) => (r.all ?? r.pts).length);
  if (!live.length) return { mode: "none", line: [], reason: xReason({ reason: "no values" }, xName, 0), why: "no values", blank: 0, noMean: 0, leftOut: 0 };
  if (xName === TICK) {
    const byTick = new Map();
    for (const r of live) for (const [, y, t] of r.all ?? r.pts) (byTick.get(t) || byTick.set(t, []).get(t)).push(y);
    const all = [...byTick.entries()].sort((a, b) => a[0] - b[0]).map(([t, ys]) => [t, mean(ys, geometric), count(ys), ys.length]);
    const line = all.filter((d) => d[1] !== null);
    return { mode: "tick", line: line.map((d) => d.slice(0, 3)), reason: null, why: null, blank: 0,
      noMean: all.length - line.length, leftOut: line.filter((d) => d[2] < d[3]).length };
  }
  const atX = bandAtX(live, [], { gridN, mean: (ys) => mean(ys, geometric), count, logGrid: logX });
  if (atX.mode === "none") return { mode: "none", line: [], reason: xReason(atX, xName, live.length), why: atX.reason, blank: 0, noMean: 0, leftOut: 0 };
  return { mode: "grid", line: atX.rows.map((r) => [r.t, r.mean, r.n]), reason: null, why: null, blank: atX.blank - atX.noMean,
    noMean: atX.noMean, leftOut: atX.rows.filter((r) => r.mean !== null && r.n < atX.N).length };
}

/**
 * Least-squares polynomial fit (default cubic, as the paper's Fig. 15) of y on x, in the axes' own space (log10 of
 * a log axis). x is centred and scaled before solving the normal equations. Returns a function x -> y in data units,
 * or null when there are too few distinct points.
 */
export function polyfit(pts, { degree = 3, logX = false, logY = false } = {}) {
  const fx = logX ? Math.log10 : (v) => v, fy = logY ? Math.log10 : (v) => v;
  const xs = pts.map((p) => fx(p[0])), ys = pts.map((p) => fy(p[1]));
  if (new Set(xs).size <= degree) return null;
  const mx = xs.reduce((a, b) => a + b, 0) / xs.length;
  const sx = Math.sqrt(xs.reduce((a, b) => a + (b - mx) ** 2, 0) / xs.length) || 1;
  const k = degree + 1;
  const A = Array.from({ length: k }, () => new Array(k + 1).fill(0));
  for (let i = 0; i < xs.length; i++) {
    const u = (xs[i] - mx) / sx, pow = [1];
    for (let d = 1; d <= 2 * degree; d++) pow.push(pow[d - 1] * u);
    for (let r = 0; r < k; r++) {
      for (let c = 0; c < k; c++) A[r][c] += pow[r + c];
      A[r][k] += pow[r] * ys[i];
    }
  }
  for (let c = 0; c < k; c++) {                     // Gauss-Jordan with partial pivoting
    let piv = c;
    for (let r = c + 1; r < k; r++) if (Math.abs(A[r][c]) > Math.abs(A[piv][c])) piv = r;
    if (Math.abs(A[piv][c]) < 1e-12) return null;
    [A[c], A[piv]] = [A[piv], A[c]];
    for (let r = 0; r < k; r++) {
      if (r === c) continue;
      const f = A[r][c] / A[c][c];
      for (let cc = c; cc <= k; cc++) A[r][cc] -= f * A[c][cc];
    }
  }
  const coef = A.map((row, i) => row[k] / A[i][i]);
  return (x) => {
    const u = (fx(x) - mx) / sx;
    let y = 0, p = 1;
    for (const c of coef) { y += c * p; p *= u; }
    return logY ? 10 ** y : y;
  };
}

/** The last finite value of y in each run (a run that died early ends at its last tick). */
export function finalValues(runs, yName) {
  const out = [];
  for (const r of runs) {
    const ys = r.series[yName] || [];
    for (let i = ys.length - 1; i >= 0; i--) if (finite(ys[i])) { out.push({ seed: r.seed, y: ys[i], t: r.ticks[i] }); break; }
  }
  return out;
}
