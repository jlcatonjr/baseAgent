// beta.js: the Beta distribution's quantile (scipy.stats.beta.ppf), for equal-tailed intervals of a binomial rate under a
// uniform Beta(1,1) prior. No DOM; runs in the browser and in Node. Held to scipy by tests/beta_parity.mjs (1e-6).

// ln Γ(x), Lanczos (g = 7, n = 9); about 1e-15 relative for x > 0.
const LANCZOS = [0.99999999999980993, 676.5203681218851, -1259.1392167224028, 771.32342877765313, -176.61502916214059,
  12.507343278686905, -0.13857109526572012, 9.9843695780195716e-6, 1.5056327351493116e-7];
export function lnGamma(x) {
  if (x < 0.5) return Math.log(Math.PI / Math.sin(Math.PI * x)) - lnGamma(1 - x);
  x -= 1; let a = LANCZOS[0]; const t = x + 7.5;
  for (let i = 1; i < 9; i++) a += LANCZOS[i] / (x + i);
  return 0.5 * Math.log(2 * Math.PI) + (x + 0.5) * Math.log(t) - t + Math.log(a);
}

// Continued fraction for the incomplete beta (modified Lentz).
function betacf(a, b, x) {
  const tiny = 1e-300, qab = a + b, qap = a + 1, qam = a - 1;
  let c = 1, d = 1 - qab * x / qap;
  if (Math.abs(d) < tiny) d = tiny;
  d = 1 / d; let h = d;
  for (let m = 1; m <= 100000; m++) {
    const m2 = 2 * m;
    let aa = m * (b - m) * x / ((qam + m2) * (a + m2));
    d = 1 + aa * d; if (Math.abs(d) < tiny) d = tiny;
    c = 1 + aa / c; if (Math.abs(c) < tiny) c = tiny;
    d = 1 / d; h *= d * c;
    aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2));
    d = 1 + aa * d; if (Math.abs(d) < tiny) d = tiny;
    c = 1 + aa / c; if (Math.abs(c) < tiny) c = tiny;
    d = 1 / d; const del = d * c; h *= del;
    if (Math.abs(del - 1) < 1e-15) break;
  }
  return h;
}

// Regularized incomplete beta I_x(a, b) = scipy.stats.beta.cdf(x, a, b).
export function betaCdf(x, a, b) {
  if (x <= 0) return 0;
  if (x >= 1) return 1;
  const lnFront = lnGamma(a + b) - lnGamma(a) - lnGamma(b) + a * Math.log(x) + b * Math.log1p(-x);
  if (x < (a + 1) / (a + b + 2)) return Math.exp(lnFront) * betacf(a, b, x) / a;
  return 1 - Math.exp(lnFront) * betacf(b, a, 1 - x) / b;
}

// Quantile: the x with I_x(a, b) = p, by bisection to relative width 1e-14 (the cdf is monotone, so this cannot
// diverge). For p below 1/2 the lower tail is searched directly; above, the upper tail by symmetry, I_x(a,b) = 1 - I_{1-x}(b,a).
export function betaPpf(p, a, b) {
  if (!(p >= 0 && p <= 1) || !(a > 0) || !(b > 0)) return NaN;
  if (p === 0) return 0;
  if (p === 1) return 1;
  if (p > 0.5) return 1 - betaPpf(1 - p, b, a);
  let lo = 0, hi = 1;
  for (let i = 0; i < 400; i++) {
    const mid = 0.5 * (lo + hi);
    if (betaCdf(mid, a, b) < p) lo = mid; else hi = mid;
    if (hi - lo <= 1e-14 * hi) break;
  }
  return 0.5 * (lo + hi);
}

// Equal-tailed interval at `level` for k events in n trials under a Beta(1,1) prior: the Beta(1 + k, 1 + n − k)
// posterior's (1 − level)/2 and (1 + level)/2 quantiles.
export function betaInterval(k, n, level = 0.95) {
  const a = 1 + k, b = 1 + n - k, t = (1 - level) / 2;
  return [betaPpf(t, a, b), betaPpf(1 - t, a, b)];
}
