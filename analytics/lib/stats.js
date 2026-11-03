// Pure statistics for the analytics pages. No DOM, no D3: Node imports this file in tests/check_data.mjs, which holds
// every function to values frozen from numpy and scipy. Each interval names its method, and the pages print that name.

export const MEAN_CI_METHOD = "mean ± t(0.975, n − 1) × standard error (Student t, 95%)";

// t(0.975, df) for df = 1..100, frozen from scipy.stats.t.ppf (scipy 1.18.1, 2026-10-30); above 100 the
// Cornish-Fisher expansion, within 3e-6 of scipy for df 101..5000.
const T975 = [
  12.706205, 4.302653, 3.182446, 2.776445, 2.570582, 2.446912, 2.364624, 2.306004, 2.262157, 2.228139, 2.200985,
  2.178813, 2.160369, 2.144787, 2.13145, 2.119905, 2.109816, 2.100922, 2.093024, 2.085963, 2.079614, 2.073873,
  2.068658, 2.063899, 2.059539, 2.055529, 2.051831, 2.048407, 2.04523, 2.042272, 2.039513, 2.036933, 2.034515,
  2.032245, 2.030108, 2.028094, 2.026192, 2.024394, 2.022691, 2.021075, 2.019541, 2.018082, 2.016692, 2.015368,
  2.014103, 2.012896, 2.011741, 2.010635, 2.009575, 2.008559, 2.007584, 2.006647, 2.005746, 2.004879, 2.004045,
  2.003241, 2.002465, 2.001717, 2.000995, 2.000298, 1.999624, 1.998972, 1.998341, 1.99773, 1.997138, 1.996564,
  1.996008, 1.995469, 1.994945, 1.994437, 1.993943, 1.993464, 1.992997, 1.992543, 1.992102, 1.991673, 1.991254,
  1.990847, 1.99045, 1.990063, 1.989686, 1.989319, 1.98896, 1.98861, 1.988268, 1.987934, 1.987608, 1.98729,
  1.986979, 1.986675, 1.986377, 1.986086, 1.985802, 1.985523, 1.985251, 1.984984, 1.984723, 1.984467, 1.984217,
  1.983972,
];
export function t975(df) {
  if (!Number.isInteger(df) || df < 1) return null;
  if (df <= 100) return T975[df - 1];
  const z = 1.959963984540054;
  return z + (z ** 3 + z) / (4 * df) + (5 * z ** 5 + 16 * z ** 3 + 3 * z) / (96 * df * df);
}
export const WILSON_METHOD = "Wilson score interval, 95%";

// A finite number (not null, NaN or ±Infinity); shared with lib/xaxis.js and the DGA viewer.
export const finite = (v) => typeof v === "number" && Number.isFinite(v);

export function values(xs) {
  return xs.filter(finite);
}

export function mean(xs) {
  const v = values(xs);
  return v.length ? v.reduce((a, b) => a + b, 0) / v.length : null;
}

// Sample standard deviation (n - 1 denominator); null below two values.
export function sd(xs) {
  const v = values(xs);
  if (v.length < 2) return null;
  const m = mean(v);
  return Math.sqrt(v.reduce((a, b) => a + (b - m) ** 2, 0) / (v.length - 1));
}

// Quantile by linear interpolation between order statistics (numpy's default "linear" method, R type 7).
export function quantile(xs, p) {
  const v = values(xs).sort((a, b) => a - b);
  if (!v.length) return null;
  const h = (v.length - 1) * p;
  const lo = Math.floor(h);
  const hi = Math.ceil(h);
  return v[lo] + (h - lo) * (v[hi] - v[lo]);
}

// Mean with a Student-t 95% interval (df = n − 1). With fewer than two values the interval is null, never
// zero-width.
export function meanCI(xs) {
  const v = values(xs);
  const m = mean(v);
  const s = sd(v);
  if (m === null) return { n: 0, mean: null, lo: null, hi: null, method: MEAN_CI_METHOD };
  if (s === null) return { n: v.length, mean: m, lo: null, hi: null, method: MEAN_CI_METHOD };
  const half = t975(v.length - 1) * s / Math.sqrt(v.length);
  return { n: v.length, mean: m, lo: m - half, hi: m + half, df: v.length - 1, method: MEAN_CI_METHOD };
}

export const WELCH_METHOD = "difference of means ± t(0.975, Welch df rounded down) × standard error (Welch, 95%)";

// The difference of means a − b with a Welch 95% interval. The Welch–Satterthwaite df is rounded down to a whole
// number (the t table holds whole df), which makes the interval slightly wider than scipy's, never narrower. Null
// interval when either side has fewer than two values or both have zero spread.
export function welch(a, b) {
  const x = values(a), y = values(b);
  const out = { na: x.length, nb: y.length, diff: null, lo: null, hi: null, df: null, method: WELCH_METHOD };
  if (!x.length || !y.length) return out;
  out.diff = mean(x) - mean(y);
  if (x.length < 2 || y.length < 2) return out;
  const va = sd(x) ** 2 / x.length, vb = sd(y) ** 2 / y.length;
  if (va + vb === 0) return out;
  const df = (va + vb) ** 2 / (va ** 2 / (x.length - 1) + vb ** 2 / (y.length - 1));
  const half = t975(Math.max(1, Math.floor(df))) * Math.sqrt(va + vb);
  return { ...out, lo: out.diff - half, hi: out.diff + half, df };
}

// The mean and its interval after the first 1, 2, ..., n values, in the order given (E-OUT-11: a statistic against
// the number of runs).
export function runningMean(xs) {
  // One pass (Welford's update), so 40,000 runs take milliseconds; the same values as meanCI on each prefix.
  const v = values(xs);
  const out = [];
  let m = 0, s2 = 0;
  v.forEach((x, i) => {
    const n = i + 1, d = x - m;
    m += d / n;
    s2 += d * (x - m);
    if (n < 2) { out.push({ k: n, n, mean: m, lo: null, hi: null, method: MEAN_CI_METHOD }); return; }
    const half = t975(n - 1) * Math.sqrt(s2 / (n - 1)) / Math.sqrt(n);
    out.push({ k: n, n, mean: m, lo: m - half, hi: m + half, df: n - 1, method: MEAN_CI_METHOD });
  });
  return out;
}

// Wilson score interval for k successes in n trials (z = 1.96). n = 0 gives nulls.
export function wilson(k, n, z = 1.96) {
  if (!n) return { k, n, p: null, lo: null, hi: null, method: WILSON_METHOD };
  const p = k / n;
  const z2 = z * z;
  const centre = (p + z2 / (2 * n)) / (1 + z2 / n);
  const half = (z / (1 + z2 / n)) * Math.sqrt((p * (1 - p)) / n + z2 / (4 * n * n));
  return { k, n, p, lo: Math.max(0, centre - half), hi: Math.min(1, centre + half), method: WILSON_METHOD };
}

// Per-tick summary over runs: for each t at which at least one run has a value, n, the quantiles asked for, and the
// mean (the pages' "Average line" draws the median or the mean).
// `series` is [{t: [...], y: [...]}]; a run contributes at t only if it sampled t (no carrying forward).
export function bandByTick(series, probs) {
  const byT = new Map();
  for (const s of series) {
    s.t.forEach((t, i) => {
      if (!finite(s.y[i])) return;
      if (!byT.has(t)) byT.set(t, []);
      byT.get(t).push(s.y[i]);
    });
  }
  return [...byT.keys()].sort((a, b) => a - b).map((t) => {
    const ys = byT.get(t);
    const row = { t, n: ys.length, mean: mean(ys) };
    for (const p of probs) row[`q${p}`] = quantile(ys, p);
    return row;
  });
}

// A run's statistic: its last value ("final") or the mean of the values at t >= warmup ("window").
export function runStatistic(t, y, kind, warmup = 0) {
  if (kind === "final") {
    for (let i = y.length - 1; i >= 0; i--) if (finite(y[i])) return { value: y[i], t: t[i] };
    return { value: null, t: null };
  }
  const ys = y.filter((v, i) => t[i] >= warmup && finite(v));
  return { value: ys.length ? mean(ys) : null, t: null, n: ys.length };
}
