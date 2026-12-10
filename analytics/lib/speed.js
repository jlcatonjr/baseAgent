// Within-period speed (pure; no DOM). A run's `turn_paths` (lib/load.js) holds, for each period, the gains realized by
// the end of each turn, G(1)..G(T), and the turn the period stopped at. From them:
//   level path  E(t) = G(t) / M            (its end point is the period's efficiency)
//   shape path  S(t) = G(t) / G(T)         (periods with G(T) > 0 only; timing without the level)
//   A = mean over the T turns of E(t)      (time-weighted efficiency)
//   D = E(T) - A                           (delay loss: the time-averaged share of M still to be realized later)
//   tau_q  = the first turn with S(t) >= q (turns to a share q of the period's final gains)
//   kappa_q = the first turn with E(t) >= q, or "never" when the path does not reach q by turn T
// Definitions: agenticStats Projects/within-period-speed/ (D1, c0917f18). Descriptive only: intervals use the run as the
// unit, while tau and kappa are distributions over periods pooled within a family; nothing is pooled across families, and no function here tests anything. A period that "never" reaches q is an observed
// outcome, not a censored one (the gains after the period's end are known).

export const PERIOD_SETS = [["all", "all periods"], ["first", "period 1 only"], ["later", "periods 2 onward"]];
// The thresholds proposed in agenticStats' within-period-speed method note (D2, section 2; Jim, 2026-11-29), provisional
// until its authors' review.
export const THRESHOLDS = [0.5, 0.8, 0.9, 0.95];
const isNum = (v) => typeof v === "number" && Number.isFinite(v);

// The indices of the periods a choice selects, for a run with n periods.
export function periodIndices(n, which) {
  if (which === "first") return n >= 1 ? [0] : [];
  if (which === "later") return Array.from({ length: Math.max(0, n - 1) }, (_, i) => i + 1);
  return Array.from({ length: n }, (_, i) => i);
}

// One period's level path: E(t) for t = 1..T.
export const levelPath = (gains, m) => gains.map((g) => g / m);
// One period's shape path, or null when its final gains are not positive.
export function shapePath(gains) {
  const f = gains[gains.length - 1];
  return isNum(f) && f > 0 ? gains.map((g) => g / f) : null;
}
// The first turn (1-based) at which a path reaches q, or null when it never does.
export function firstReach(path, q) {
  for (let i = 0; i < path.length; i++) if (path[i] >= q) return i + 1;
  return null;
}
// Time-weighted efficiency A and delay loss D of one period.
export function periodAD(gains, m) {
  const e = levelPath(gains, m);
  const a = e.reduce((s, x) => s + x, 0) / e.length;
  return { A: a, D: e[e.length - 1] - a };
}

// One run's summary over the chosen periods: its mean path (level or shape) by turn, its mean A and D, and the
// per-period tau and kappa values. Returns null when the run has no turn paths or no selected period.
export function runSpeed(run, which = "all", kind = "level") {
  const tp = run.turn_paths;
  if (!tp) return null;
  const idx = periodIndices(tp.gains.length, which);
  if (!idx.length) return null;
  const paths = idx.map((j) => (kind === "shape" ? shapePath(tp.gains[j]) : levelPath(tp.gains[j], tp.max_gains)));
  const kept = paths.filter(Boolean);
  const meanPath = kept.length ? Array.from({ length: tp.turns }, (_, t) => kept.reduce((s, p) => s + p[t], 0) / kept.length) : null;
  const ad = idx.map((j) => periodAD(tp.gains[j], tp.max_gains));
  const tau = {}, kappa = {};
  for (const q of THRESHOLDS) {
    tau[q] = idx.map((j) => { const s = shapePath(tp.gains[j]); return s ? firstReach(s, q) : null; });
    kappa[q] = idx.map((j) => firstReach(levelPath(tp.gains[j], tp.max_gains), q));
  }
  return { turns: tp.turns, periods: idx.map((j) => j + 1), meanPath, pathPeriods: kept.length, nonPositive: idx.length - kept.length,
    A: ad.reduce((s, x) => s + x.A, 0) / ad.length, D: ad.reduce((s, x) => s + x.D, 0) / ad.length, tau, kappa };
}

// The share of periods that reach q by each turn (kappa's distribution), and the share that never do, over a family's
// runs. `speeds` are runSpeed results; returns {turns, n, reached: [share at t = 1..T], never}.
export function reachCurve(speeds, q) {
  const vals = speeds.flatMap((s) => s.kappa[q]);
  const turns = speeds[0]?.turns ?? 0;
  const n = vals.length;
  const reached = Array.from({ length: turns }, (_, t) => (n ? vals.filter((v) => v !== null && v <= t + 1).length / n : null));
  return { turns, n, reached, never: n ? vals.filter((v) => v === null).length / n : null };
}

// tau's distribution over a family's periods: n, median, quartiles, and how many periods had no positive gains (tau
// undefined there). Quartiles by linear interpolation between order statistics (type 7, as lib/stats.js quantile).
export function tauSummary(speeds, q, quantile) {
  const vals = speeds.flatMap((s) => s.tau[q]);
  const def = vals.filter((v) => v !== null);
  return { n: def.length, undefined: vals.length - def.length, median: def.length ? quantile(def, 0.5) : null,
    q25: def.length ? quantile(def, 0.25) : null, q75: def.length ? quantile(def, 0.75) : null };
}
