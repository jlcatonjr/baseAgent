#!/usr/bin/env python3
"""analysis.py v4: the confirmatory decision procedure of spec Part A v2.4 (section A10). Written and tested
before any LLM run; it has seen only the non-LLM control runs.

The unit is the run. Each model has its own family of m = 8 confirmatory contrasts (C1 to C8), each decided at
level a = alpha / m = 0.05 / 8 (Bonferroni across the contrasts of one model). Bonferroni is used because it is
transparent: a fixed level per contrast. (Holm's step-down would also be valid for a correctly specified family of
hypotheses; it is not needed here.)

Claims and their regions (the boundary belongs to the material categories):
  * three_way (C1-C4, C7), margin d: equivalent means |D| < d; materially higher means D >= d; materially lower
    means D <= -d. Equivalent if the (1 - 2a) interval lies inside (-d, d); materially higher if the (1 - a)
    interval lies wholly above d; materially lower if wholly below -d; otherwise unresolved. With intervals of their
    nominal coverage, a wrong classification needs a one-sided bound to fail: at most a in total per contrast.
  * directional (C5): with the (1 - a) interval of LLM error minus ZI-C error: adds materially (D <= -5) if its
    upper end is below -5; adds (D < 0) if below 0; subtracts (D > 0) if its lower end is above 0.
  * bounds (C6): one-sided Chernoff-Hoeffding (Bernoulli relative-entropy) bounds at level a/2 for means of
    run-level shares in [0, 1]. Disciplined: for both rates the LLM upper bound is below the tolerance AND below
    the ZI-U lower bound. Partly disciplined: for both rates the LLM upper bound is below the ZI-U lower bound.
  * all-controls (C8): outperforms all five informed controls if every lower end of the (1 - a) two-sided interval
    of LLM minus control exceeds zero (one-sided a/2 each; stricter than the intersection-union test needs, because
    the calibration found the level-a version slightly liberal for GD's left-skewed efficiency); all five controls
    must be present.

Intervals for differences of means are studentized-bootstrap (bootstrap-t) intervals, both samples resampled at
the run level (B = 9,999, a declared seed). They are an approximate method: their coverage was checked by
simulation with both samples drawn afresh (calibration.py), but no finite-sample guarantee is claimed, and a
failure mode rarer than about 1/n per run can go unseen. When a sample is degenerate (fewer than two distinct
values, or more than 1% of bootstrap resamples with zero spread), the contrast instead uses distribution-free
Chernoff-Hoeffding bounds on the outcome's known range, which are conservative. Contrasts with fewer than two
defined observations on either side are unassessable. The outcome's range is a required argument of every contrast
and every observation must lie inside it: a value outside the declared range is an error, never clipped.

Every classification from a bootstrap-t interval is approximate: no finite-sample guarantee is claimed, whether or
not the collapse-sensitivity qualifier below appears.

Collapse sensitivity (collapse_sensitivity) is a descriptive sensitivity calculation, not error control. The bootstrap
cannot see a failure mode the sample does not contain. For a claim that an unseen share p of collapsed runs
(efficiency 0) in the LLM cell could reverse, p* is the share at which the claim's current bound would reach its
threshold under a fixed-width mean-shift adjustment (the bound lowered by p times the cell's mean, its width held
fixed); it is not a recomputed interval for a mixed population. (1 - p*)^n is the probability that n runs would
contain no collapsed run at that hypothetical rate: a sampling probability, not the probability that the conclusion
is wrong. When it is at least 5% the claim carries the qualifier "sensitive to the specified unseen-collapse
scenario"."""
import os, json, math, statistics as st
import numpy as np
from scipy import stats

AN = json.load(open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'config',
                                 'analysis_v4.json')))
ALPHA = AN['alpha']
M = AN['family_size_per_model']
LEVEL = ALPHA / M
BOOT_B = AN['bootstrap_resamples']
BOOT_SEED = AN['bootstrap_seed']
TOL = 1e-9                       # differences smaller than this are ties (floating-point noise)
INFORMED = tuple(AN['c8_controls'])


def defined(xs):
    return [x for x in xs if x is not None]


class AnalysisRangeError(ValueError):
    """An observation lies outside the outcome's declared range."""


def check_range(xs, bounds, what='observation'):
    lo, hi = bounds
    bad = [x for x in xs if x is not None and not (lo - TOL <= x <= hi + TOL)]
    if bad:
        raise AnalysisRangeError(f'{len(bad)} {what}s outside the declared range [{lo}, {hi}], e.g. {bad[:3]}')


# ------------------------------------------------------------------------------------------------ bounds
def _kl(p, q):
    q = min(max(q, 1e-15), 1 - 1e-15)
    a = 0.0 if p == 0 else p * math.log(p / q)
    b = 0.0 if p == 1 else (1 - p) * math.log((1 - p) / (1 - q))
    return a + b


def kl_ucb(mean, n, a):
    """One-sided upper bound for the mean of n independent values in [0, 1]: the largest q with n KL(mean || q) <=
    log(1/a). Valid for any distribution on [0, 1] (Hoeffding 1963, Theorem 1); at mean 0 it equals 1 - a**(1/n)."""
    if n == 0 or mean >= 1:
        return 1.0
    mean = max(0.0, mean)
    lo, hi, target = mean, 1.0, math.log(1 / a) / n
    for _ in range(100):
        mid = (lo + hi) / 2
        if _kl(mean, mid) > target:
            hi = mid
        else:
            lo = mid
    return hi


def kl_lcb(mean, n, a):
    return 1 - kl_ucb(1 - mean, n, a)


def kl_diff_interval(x, y, conf, lo, hi):
    """Distribution-free (1 - c) interval for mean(x) - mean(y), both on the known range [lo, hi]: each of the four
    one-sided bounds at level c/4 (conservative; used for degenerate samples). Values must lie in the range."""
    c = 1 - conf; r = hi - lo
    check_range(x, (lo, hi)); check_range(y, (lo, hi))
    ux = lambda v: min(1.0, max(0.0, (v - lo) / r))                             # noqa: E731  (float noise only)
    mx, my = st.mean(map(ux, x)), st.mean(map(ux, y))
    q = c / 4
    lower = kl_lcb(mx, len(x), q) - kl_ucb(my, len(y), q)
    upper = kl_ucb(mx, len(x), q) - kl_lcb(my, len(y), q)
    return lower * r, upper * r


# ------------------------------------------------------------------------------------------------ bootstrap-t
class BootT:
    """Studentized bootstrap for mean(x) - mean(y). t* = (d* - d) / se*, with x and y resampled independently.
    interval(conf) gives the equal-tailed interval d - q(1 - c/2) se, d - q(c/2) se with c = 1 - conf. Both samples
    are centred on the comparator's first value before averaging, so identical data give an exact zero."""
    def __init__(self, x, y, B=BOOT_B, seed=BOOT_SEED, yboot=None):
        x = np.asarray(x, float); y = np.asarray(y, float)
        c0 = y[0] if len(y) else 0.0
        x = x - c0; y = y - c0
        nx, ny = len(x), len(y)
        self.d = float(x.mean() - y.mean())
        vx = x.var(ddof=1) / nx if nx > 1 else 0.0; vy = y.var(ddof=1) / ny if ny > 1 else 0.0
        self.se = math.sqrt(vx + vy)
        self.degenerate_input = len(np.unique(x)) < 2 or len(np.unique(y)) < 2
        rng = np.random.default_rng(seed)
        xb = x[rng.integers(0, nx, size=(B, nx))]
        if yboot is None:
            yb = y[rng.integers(0, ny, size=(B, ny))]
            ym, yv = yb.mean(1), (yb.var(1, ddof=1) / ny if ny > 1 else np.zeros(B))
        else:
            ym, yv = yboot[0] - c0, yboot[1]
        db = xb.mean(1) - ym
        seb = np.sqrt((xb.var(1, ddof=1) / nx if nx > 1 else 0.0) + yv)
        ok = seb > 0
        self.zero_se_share = float(1 - ok.mean())
        self.t = np.sort(((db - self.d)[ok]) / seb[ok]) if ok.any() else np.zeros(1)

    @property
    def degenerate(self):
        return self.degenerate_input or self.zero_se_share > 0.01 or self.se == 0

    def interval(self, conf):
        c = 1 - conf
        qlo, qhi = np.quantile(self.t, [c / 2, 1 - c / 2])
        return self.d - qhi * self.se, self.d - qlo * self.se


def welch(x, y):
    nx, ny = len(x), len(y)
    mx, my = st.mean(x), st.mean(y)
    vx = st.variance(x) if nx > 1 else 0.0
    vy = st.variance(y) if ny > 1 else 0.0
    a, b = vx / nx, vy / ny
    se = math.sqrt(a + b)
    if se == 0:
        return mx - my, 0.0, float('inf')
    den = (a * a / (nx - 1) if nx > 1 and a > 0 else 0.0) + (b * b / (ny - 1) if ny > 1 and b > 0 else 0.0)
    df = (a + b) ** 2 / den if den > 0 else float('inf')
    return mx - my, se, df


def welch_interval(x, y, conf):
    diff, se, df = welch(x, y)
    if se == 0:
        return diff, diff
    t = stats.t.ppf(1 - (1 - conf) / 2, df) if math.isfinite(df) else stats.norm.ppf(1 - (1 - conf) / 2)
    return diff - t * se, diff + t * se


def _intervals(x, y, confs, rng_bounds, **boot):
    """The confirmatory intervals: bootstrap-t, or the distribution-free fallback for degenerate samples."""
    bt = BootT(x, y, **boot)
    if bt.degenerate:
        return [kl_diff_interval(x, y, c, *rng_bounds) for c in confs], 'distribution-free (degenerate sample)', bt
    return [bt.interval(c) for c in confs], 'bootstrap-t', bt


# ------------------------------------------------------------------------------------------------ contrasts
def three_way(x, y, delta, *, bounds, level=LEVEL, **boot):
    """x: LLM run values; y: comparator run values (None = undefined in that run, dropped and counted). bounds: the
    outcome's declared range (required): every value must lie in it; the degenerate-sample fallback uses it."""
    check_range(x, bounds); check_range(y, bounds)
    xd, yd = defined(x), defined(y)
    base = dict(kind='three_way', delta=delta, level=level, n_llm=len(xd), n_llm_undefined=len(x) - len(xd),
                n_comparator=len(yd))
    if len(xd) < 2 or len(yd) < 2:
        return dict(base, classification='unassessable: fewer than two defined observations')
    (eq, dr), method, bt = _intervals(xd, yd, (1 - 2 * level, 1 - level), bounds, **boot)
    if dr[0] > delta:
        cls = 'materially higher'
    elif dr[1] < -delta:
        cls = 'materially lower'
    elif eq[0] > -delta and eq[1] < delta:
        cls = 'equivalent'
    else:
        cls = 'unresolved'
    return dict(base, diff=bt.d, se=bt.se, method=method, equivalence_interval=eq, directional_interval=dr,
                welch_directional_interval=welch_interval(xd, yd, 1 - level), classification=cls)


def price_discovery(llm, zic, *, bounds, material=AN['price_materiality'], level=LEVEL,
                    activity_share=AN['activity_share'], **boot):
    """llm, zic: lists of run-measure dicts (abs_err, trades, rms_err, traded). Difference = LLM error minus ZI-C
    error, so negative is better. Eligible only if at least 80% of LLM runs trade (numerator and denominator
    reported). An 'adds' result is labelled centering only unless the activity and dispersion safeguards hold: LLM
    trades per period at least half of ZI-C's, and LLM transaction RMS error no larger than ZI-C's."""
    traded = sum(r['traded'] for r in llm)
    out = dict(kind='directional', runs=len(llm), runs_trading=traded, level=level, material=material)
    if not llm or traded < activity_share * len(llm):
        return dict(out, classification='unassessable: fewer than 80% of runs traded')
    xe = defined([r['abs_err'] for r in llm]); ye = defined([r['abs_err'] for r in zic])
    check_range(xe, bounds); check_range(ye, bounds)
    if len(xe) < 2 or len(ye) < 2:
        return dict(out, classification='unassessable: fewer than two defined observations')
    (iv,), method, bt = _intervals(xe, ye, (1 - level,), bounds, **boot)
    lo, hi = iv
    if hi < -material:
        cls = 'adds materially'
    elif hi < 0:
        cls = 'adds'
    elif lo > 0:
        cls = 'subtracts'
    else:
        cls = 'unresolved'
    act = st.mean(r['trades'] for r in llm) >= 0.5 * st.mean(r['trades'] for r in zic)
    disp = st.mean(defined([r['rms_err'] for r in llm])) <= st.mean(defined([r['rms_err'] for r in zic]))
    if cls.startswith('adds') and not (act and disp):
        cls += ' (centering only)'
    return dict(out, diff=bt.d, se=bt.se, method=method, interval=(lo, hi), activity_safeguard=act,
                dispersion_safeguard=disp, classification=cls)


def discipline(llm, ziu, tau=AN['discipline_tolerance'], level=LEVEL, activity_share=AN['activity_share']):
    """llm, ziu: run-measure dicts with exposure_share (quotes that stood while outside the no-loss range, per
    submitted quote) and realized_loss_share (trades in which a party lost, per trade). Runs where a denominator is
    empty are excluded from that rate and counted. Four bounds, each one-sided at level/2: the LLM's upper bounds and
    ZI-U's lower bounds. Disciplined: both LLM upper bounds below min(tau, ZI-U lower bound). Partly disciplined:
    both below the ZI-U lower bounds; the tolerance is not established. No premise about ZI-U's true rates is used."""
    traded = sum(r['traded'] for r in llm)
    out = dict(kind='bounds', runs=len(llm), runs_trading=traded, tau=tau, level=level)
    if not llm or traded < activity_share * len(llm):
        return dict(out, classification='unassessable: fewer than 80% of runs traded')
    a = level / 2
    res = {}
    for m in ('exposure_share', 'realized_loss_share'):
        xs = defined([r[m] for r in llm]); zs = defined([r[m] for r in ziu])
        if not xs or not zs:
            return dict(out, classification=f'unassessable: no defined {m}')
        res[m] = dict(llm_mean=st.mean(xs), llm_n=len(xs), llm_undefined=len(llm) - len(xs),
                      llm_ucb=kl_ucb(st.mean(xs), len(xs), a), ziu_mean=st.mean(zs), ziu_lcb=kl_lcb(st.mean(zs), len(zs), a))
    if all(v['llm_ucb'] < min(tau, v['ziu_lcb']) for v in res.values()):
        cls = 'disciplined'
    elif all(v['llm_ucb'] < v['ziu_lcb'] for v in res.values()):
        cls = 'partly disciplined'
    else:
        cls = 'not shown'
    return dict(out, rates=res, classification=cls)


def outperforms_all(x, controls, *, bounds, level=LEVEL, **boot):
    """C8: the LLM outperforms every informed control on the measure (intersection-union: every lower end of the
    (1 - a) interval must exceed zero, a one-sided a/2 bound each, deliberately stricter than level a). All declared
    informed controls must be present with at least two defined values; otherwise the contrast is unassessable."""
    missing = [c for c in INFORMED if c not in controls]
    extra = [c for c in controls if c not in INFORMED]
    if missing or extra:
        return dict(kind='all_controls', classification=f'unassessable: controls missing {missing} or unexpected {extra}')
    xd = defined(x)
    check_range(xd, bounds)
    for c in INFORMED:
        check_range(controls[c], bounds)
    if len(xd) < 2 or any(len(defined(controls[c])) < 2 for c in INFORMED):
        return dict(kind='all_controls', classification='unassessable: fewer than two defined observations')
    rows = {}
    for name in INFORMED:
        (iv,), method, bt = _intervals(xd, defined(controls[name]), (1 - level,), bounds, **boot)
        rows[name] = dict(diff=bt.d, lower=iv[0], method=method)
    ok = all(r['lower'] > TOL for r in rows.values())
    return dict(kind='all_controls', per_control=rows, level=level,
                classification='outperforms all informed controls' if ok else 'not shown')


def cell_label(eff_cls, price_cls):
    """A no-loss cell's label from its efficiency and price-error classifications (for price error, 'materially
    lower' is better). An unqualified 'adds' needs a material improvement with the other outcome equivalent or also
    improved; a companion outcome that is unresolved or unassessable is named, not presumed harmless. Mirrored for
    'subtracts'."""
    e_b, e_w, e_eq = eff_cls == 'materially higher', eff_cls == 'materially lower', eff_cls == 'equivalent'
    p_b, p_w, p_eq = price_cls == 'materially lower', price_cls == 'materially higher', price_cls == 'equivalent'

    def status(c):
        return 'unassessable' if c.startswith('unassessable') else c
    if e_eq and p_eq:
        return 'follows'
    if (e_b or p_b) and (e_w or p_w):
        return 'mixed'
    if e_b or p_b:
        if (e_b or e_eq) and (p_b or p_eq):
            return 'adds'
        return f"adds on efficiency; price {status(price_cls)}" if e_b else f"adds on price; efficiency {status(eff_cls)}"
    if e_w or p_w:
        if (e_w or e_eq) and (p_w or p_eq):
            return 'subtracts'
        return (f"subtracts on efficiency; price {status(price_cls)}" if e_w
                else f"subtracts on price; efficiency {status(eff_cls)}")
    if e_eq:
        return f"follows on efficiency; price {status(price_cls)}"
    if p_eq:
        return f"follows on price; efficiency {status(eff_cls)}"
    return 'unresolved'


# ------------------------------------------------------------------------------------------------ planning
def n_three_way_normal(s_llm, delta, level=LEVEL, power=0.8, s_ctrl=0.0, n_ctrl=1000, s_llm2=None):
    """Normal-approximation planning size (a starting point; planner.py sizes against the actual procedure)."""
    z = stats.norm.ppf(1 - level) + stats.norm.ppf((1 + power) / 2)
    se2 = (delta / z) ** 2
    if s_llm2 is not None:
        return math.ceil((s_llm ** 2 + s_llm2 ** 2) / se2)
    rem = se2 - s_ctrl ** 2 / n_ctrl
    return math.ceil(s_llm ** 2 / rem) if rem > 0 else None


def n_discipline_attainment(rate, tau=AN['discipline_tolerance'], level=LEVEL):
    """The smallest n at which a run-level mean equal to `rate` would give an upper bound below tau: an attainment
    size, not a power calculation."""
    for n in range(2, 5000):
        if kl_ucb(rate, n, level / 2) < tau:
            return n
    return None


def discipline_power_all_or_nothing(n, p, tau=AN['discipline_tolerance'], level=LEVEL, ziu_lcb=1.0):
    """Probability of 'disciplined' in one specified stress scenario: each run is either wholly loss-free or wholly
    loss-making, loss-making with probability p, with both rates moving together (perfectly correlated). This is NOT
    a worst case: other bounded run-level distributions with the same mean have lower power (round 4: at n = 113 and
    mean 0.02, rates of 0.5 with probability 0.04 give 52.6%, and 0.003 or 1 give 42.4%, against 60.6% here)."""
    kmax = -1
    for k in range(0, n + 1):
        if kl_ucb(k / n, n, level / 2) < min(tau, ziu_lcb):
            kmax = k
        else:
            break
    return float(stats.binom.cdf(kmax, n, p)) if kmax >= 0 else 0.0


# ------------------------------------------------------------------------------------------------ collapse sensitivity
def collapse_sensitivity(lower, threshold, mean_llm, n, unseen=AN['collapse_unseen_threshold']):
    """A claim that the LLM cell's mean efficiency difference exceeds `threshold` (equivalence: -delta; materially
    higher: +delta; outperforming a control: 0), decided with lower bound `lower`. Under a fixed-width mean-shift
    adjustment, a share p of collapsed runs (efficiency 0) the sample happens not to contain would lower the bound by
    p times the clean mean; p* = (lower - threshold) / mean_llm is where the bound's margin above the threshold is
    exhausted. (1 - p*)^n is the probability that n runs would show no collapse at that hypothetical rate. The claim is
    'sensitive' when that probability is at least `unseen`. Descriptive: it adds no error control."""
    if mean_llm <= 0:
        return dict(tipping_share=None, probability_unseen=None, sensitive=True)
    p = max(0.0, min(1.0, (lower - threshold) / mean_llm))
    q = (1 - p) ** n
    return dict(tipping_share=p, probability_unseen=q, sensitive=q >= unseen)
