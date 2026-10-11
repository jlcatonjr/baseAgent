// stats.js: the statistics the failure explorer reports, ported from the retired scipy build and checked
// against its frozen outputs (tests/fixtures/scipy_expected.json.gz) by tests/analysis_parity.mjs. No DOM; runs in the browser and in Node.

// Python's round(x) for integers: round half to even.
export function roundHalfEven(x) {
  const r = Math.round(x);
  return Math.abs(x % 1) === 0.5 ? 2 * Math.round(x / 2) : r;
}
// Python's round(x, nd) rounds the exact binary value, ties to even. A true tie needs x to be exactly k / (2·10^nd) with
// k odd, which a double can hold only when 5^nd divides k (e.g. 225/400 = 0.5625 = 1125/2000 → 0.562). Otherwise
// toFixed's correctly rounded result is Python's (e.g. 0.9925 is stored just above the tie → 0.993).
export function roundTo(x, nd) {
  const k = Math.round(x * 2 * 10 ** nd);
  if (k % 2 !== 0 && Math.abs(x * 2 * 10 ** nd - k) < 1e-6 && k % (5 ** nd) === 0 && k / (2 * 10 ** nd) === x) {
    const lo = (k - 1) / 2; return (lo % 2 === 0 ? lo : lo + 1) / 10 ** nd;
  }
  return +Number(x).toFixed(nd);
}

export function wilson(k, n, z = 1.96) {
  if (!n) return [0, 1];
  const p = k / n, d = 1 + z * z / n, c = p + z * z / (2 * n), h = z * Math.sqrt(p * (1 - p) / n + z * z / (4 * n * n));
  return [Math.max(0, (c - h) / d), Math.min(1, (c + h) / d)];
}

// ln Γ(x), Lanczos (g = 7, n = 9); accurate to about 1e-15 for x > 0.
const LANCZOS = [0.99999999999980993, 676.5203681218851, -1259.1392167224028, 771.32342877765313, -176.61502916214059,
  12.507343278686905, -0.13857109526572012, 9.9843695780195716e-6, 1.5056327351493116e-7];
export function lnGamma(x) {
  if (x < 0.5) return Math.log(Math.PI / Math.sin(Math.PI * x)) - lnGamma(1 - x);
  x -= 1; let a = LANCZOS[0]; const t = x + 7.5;
  for (let i = 1; i < 9; i++) a += LANCZOS[i] / (x + i);
  return 0.5 * Math.log(2 * Math.PI) + (x + 0.5) * Math.log(t) - t + Math.log(a);
}
// ln of the regularized upper incomplete gamma Q(a, x), kept in log space so tiny tails do not underflow early.
export function lnGammaQ(a, x) {
  if (x <= 0) return 0;
  const lnPre = -x + a * Math.log(x) - lnGamma(a);
  if (x < a + 1) {                      // series for P, then Q = 1 - P
    let sum = 1 / a, term = sum;
    for (let n = 1; n < 10000; n++) { term *= x / (a + n); sum += term; if (Math.abs(term) < Math.abs(sum) * 1e-16) break; }
    const P = Math.exp(lnPre + Math.log(sum));
    return P >= 1 ? -Infinity : Math.log1p(-P);
  }
  // continued fraction for Q (modified Lentz)
  const tiny = 1e-300; let b = x + 1 - a, c = 1 / tiny, d = 1 / b, h = d;
  for (let i = 1; i < 10000; i++) {
    const an = -i * (i - a); b += 2;
    d = an * d + b; if (Math.abs(d) < tiny) d = tiny;
    c = b + an / c; if (Math.abs(c) < tiny) c = tiny;
    d = 1 / d; const del = d * c; h *= del;
    if (Math.abs(del - 1) < 1e-16) break;
  }
  return lnPre + Math.log(h);
}
// Upper tail of the χ² distribution (scipy.stats.chi2.sf).
export function chi2sf(x, df) {
  if (!(df > 0)) return NaN;
  if (x <= 0) return 1;
  return Math.exp(lnGammaQ(df / 2, x / 2));
}
export const log10chi2sf = (x, df) => lnGammaQ(df / 2, x / 2) / Math.LN10;

// groups: array of [label, k, n] (insertion order kept). Pearson χ² of k / (n − k) homogeneity, no continuity
// correction (scipy chi2_contingency(correction=False)). Groups with n = 0 are dropped. Returns null below two groups.
export function chi2Table(groups) {
  const g = groups.filter(([, , n]) => n > 0);
  if (g.length < 2) return null;
  const K = g.reduce((s, [, k]) => s + k, 0), N = g.reduce((s, [, , n]) => s + n, 0);
  if (K === 0 || K === N) return { chi2: 0, df: g.length - 1, p: 1, V: 0, k: K, n: N, groups: g.length, note: "no variation" };
  let chi2 = 0, small = 0;
  for (const [, k, n] of g) {
    const e1 = n * K / N, e0 = n * (N - K) / N;
    chi2 += (k - e1) ** 2 / e1 + ((n - k) - e0) ** 2 / e0;
    small += (e1 < 5) + (e0 < 5);
  }
  return { chi2: roundTo(chi2, 3), df: g.length - 1, p: chi2sf(chi2, g.length - 1), log10p: log10chi2sf(chi2, g.length - 1),
           V: roundTo(Math.sqrt(chi2 / N), 5), k: K, n: N, groups: g.length, small_expected_share: roundTo(small / (2 * g.length), 3) };
}
// strata: array of groups-arrays. Sum of within-stratum χ² over informative strata (independent strata).
export function stratified(strata) {
  let tot = 0, df = 0, used = 0;
  for (const groups of strata) {
    const t = chi2Table(groups);
    if (t && t.df > 0 && t.note !== "no variation") { tot += t.chi2; df += t.df; used++; }
  }
  if (!df) return { chi2: 0, df: 0, p: 1, strata: used, note: "no informative stratum" };
  return { chi2: roundTo(tot, 3), df, p: chi2sf(tot, df), log10p: log10chi2sf(tot, df), strata: used };
}
// Holm adjustment within a family (stable order on ties, as Python's sorted()).
export function holm(tests) {
  const idx = tests.map((_, i) => i).sort((a, b) => tests[a].p - tests[b].p);
  const m = tests.length; let run = 0;
  idx.forEach((i, r) => { run = Math.max(run, Math.min(1, (m - r) * tests[i].p)); tests[i].p_holm = run; });
  return tests;
}

// Group rows by a key function, keeping first-seen order (Python defaultdict(list) iteration order).
export function group(rows, f) {
  const m = new Map();
  for (const r of rows) { const k = f(r); const key = typeof k === "object" && k !== null ? JSON.stringify(k) : k; if (!m.has(key)) m.set(key, []); m.get(key).push(r); }
  return m;
}
