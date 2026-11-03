// viz/xaxis.mjs — the pure math behind the viewer's selectable x-axis and its ensemble view. No DOM, no d3: the
// viewer (viz/index.html) imports it, and viz/check_xaxis.mjs tests it in node.
//
// Design and the reference it follows: Projects/DistributedGeneticAlgorithms/08-viz-x-axis-and-reference-visualizations.md.
// A series is an array of numbers or nulls aligned to a tick array (index i <-> tick ticks[i]); the recorder keeps
// that alignment (viz/index.html `record`). Pairing is by index of that shared alignment, never by each series' own
// length.

export const TICK = "tick";
// A derived clock: running total of `exchanges` (units settled per tick) — the paper's transactions time.
export const CUM_EXCHANGES = "cumulative exchanges";
// Series whose cross-run mean is geometric. The reference takes `gmean` of every series named *price; of the DGA's
// series only `average_price` is one (price_dispersion is a spread, not a price, so it stays arithmetic).
export const GEOMETRIC = new Set(["average_price"]);

const finite = (v) => typeof v === "number" && Number.isFinite(v);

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
 * Pair x and y by shared index into [x, y, tick] points.
 * Drops: ticks below `burnIn`; non-finite x or y; and, on a log axis, x <= 0 or y <= 0. Returns the points and
 * the counts dropped for each reason, so a chart can say what it left out instead of clipping silently.
 */
export function pairPoints(ticks, xs, ys, { burnIn = 0, logX = false, logY = false } = {}) {
  const pts = [];
  const dropped = { burnIn: 0, missing: 0, nonPositiveX: 0, nonPositiveY: 0 };
  const n = Math.min(ticks.length, xs.length, ys.length);
  for (let i = 0; i < n; i++) {
    const t = ticks[i], x = xs[i], y = ys[i];
    if (t < burnIn) { dropped.burnIn++; continue; }
    if (!finite(x) || !finite(y)) { dropped.missing++; continue; }
    if (logX && x <= 0) { dropped.nonPositiveX++; continue; }
    if (logY && y <= 0) { dropped.nonPositiveY++; continue; }
    pts.push([x, y, t]);
  }
  return { pts, dropped, logDropped: dropped.nonPositiveX + dropped.nonPositiveY };
}

/** True when x never decreases along the points (in tick order): draw a function line; otherwise a path. */
export function isNonDecreasing(pts) {
  for (let i = 1; i < pts.length; i++) if (pts[i][0] < pts[i - 1][0]) return false;
  return true;
}

/** Mean of finite values; geometric when `geometric` (values must be > 0, others are skipped). */
export function mean(values, geometric = false) {
  let s = 0, n = 0;
  for (const v of values) {
    if (!finite(v) || (geometric && v <= 0)) continue;
    s += geometric ? Math.log(v) : v; n++;
  }
  if (!n) return null;
  return geometric ? Math.exp(s / n) : s / n;
}

/** Linear interpolation of y at x along non-decreasing points (in the log of x when `logX`); null outside. */
export function interpolate(pts, x, logX = false) {
  const f = logX ? Math.log : (v) => v;
  if (!pts.length || x < pts[0][0] || x > pts[pts.length - 1][0]) return null;
  let lo = 0, hi = pts.length - 1;
  while (hi - lo > 1) { const mid = (lo + hi) >> 1; if (pts[mid][0] <= x) lo = mid; else hi = mid; }
  const [x0, y0] = pts[lo], [x1, y1] = pts[hi];
  if (x1 === x0) return y0;
  const w = (f(x) - f(x0)) / (f(x1) - f(x0));
  return y0 + w * (y1 - y0);
}

/**
 * The cross-run mean curve, computed so that it is a mean over runs AT the same x (defect 3 in doc 08):
 * - x = tick: the mean at each tick over the runs that have a value there;
 * - x non-decreasing in every run: each run is interpolated onto a common grid over the x-range all runs cover
 *   (log-spaced when logX), and the mean is taken per grid point;
 * - otherwise (x goes up and down, e.g. population): no mean line; the reason is returned for the chart to show.
 * `runs` = [{ pts }] from pairPoints. Returns { mode, line: [[x, y, nRuns]], reason }.
 */
export function ensembleMean(runs, { xName, yName, logX = false, gridN = 200 } = {}) {
  const geometric = GEOMETRIC.has(yName);
  const live = runs.filter((r) => r.pts.length);
  if (!live.length) return { mode: "none", line: [], reason: "no points" };
  if (xName === TICK) {
    const byTick = new Map();
    for (const r of live) for (const [, y, t] of r.pts) (byTick.get(t) || byTick.set(t, []).get(t)).push(y);
    const line = [...byTick.entries()].sort((a, b) => a[0] - b[0])
      .map(([t, ys]) => [t, mean(ys, geometric), ys.length]).filter((d) => d[1] !== null);
    return { mode: "tick", line, reason: null };
  }
  if (!live.every((r) => isNonDecreasing(r.pts))) {
    return { mode: "none", line: [], reason: `${xName} rises and falls within a run, so runs can't be averaged at a common x` };
  }
  const lo = Math.max(...live.map((r) => r.pts[0][0]));
  const hi = Math.min(...live.map((r) => r.pts[r.pts.length - 1][0]));
  if (!(hi > lo)) return { mode: "none", line: [], reason: "the runs share no x-range" };
  const grid = [];
  for (let i = 0; i < gridN; i++) {
    const u = i / (gridN - 1);
    grid.push(logX ? Math.exp(Math.log(lo) + u * (Math.log(hi) - Math.log(lo))) : lo + u * (hi - lo));
  }
  grid[0] = lo; grid[gridN - 1] = hi;   // exact ends: exp(log(lo)) can land a hair outside a run's range
  const line = [];
  for (const x of grid) {
    const ys = live.map((r) => interpolate(r.pts, x, logX)).filter((v) => v !== null);
    const m = mean(ys, geometric);
    if (m !== null) line.push([x, m, ys.length]);
  }
  return { mode: "grid", line, reason: null };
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
