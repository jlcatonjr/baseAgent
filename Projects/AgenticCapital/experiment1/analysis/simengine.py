#!/usr/bin/env python3
"""simengine.py v3: the shared simulation engine for calibration.py and planner.py (round-4 repairs).

Populations are control cells of 1,000 runs (the development block, results/controls_v11_runs.jsonl.gz), sorted by
seed. A pseudo-LLM population is built from a control cell by a support-respecting transformation of its run-level
values (round 4: the v2 shift and rescale could put efficiencies above 1 and price errors below 0): the values are
mapped to the logit scale of the outcome's declared range, then located and scaled there so that the population has
exactly the target mean (the comparator's mean plus the gap) and the target spread (the base spread times `scale`),
and mapped back. Every value stays inside the range, so the population is a feasible outcome distribution; its shape
is the base cell's, up to the logit-scale location and scale. A requested mean or spread the range cannot carry is
an error. A population may also mix in failure runs (efficiency 0) with probability `fail_p`, or runs without
trades (price error undefined) with probability `undefined_p`. In every replication BOTH samples are drawn afresh
with replacement from their populations (the LLM cell with n runs, the comparator with 1,000 runs, or a second LLM
cell with n runs), and the production functions of analysis.py classify them."""
import os, sys, json, gzip
import numpy as np
from scipy.optimize import brentq
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import analysis as A

RUNS_FILE = os.path.join(ROOT, 'results', 'controls_v11_runs.jsonl.gz')
_POP = None


def populations():
    global _POP
    if _POP is None:
        pop = {}
        with gzip.open(RUNS_FILE, 'rt') as f:
            for line in f:
                r = json.loads(line)
                pop.setdefault((r['arm'], r['world'], r['Q'], r.get('grid_step', 5)), []).append((r['seed'], r['measures']))
        _POP = {k: [m for _, m in sorted(v, key=lambda t: t[0])] for k, v in pop.items()}
    return _POP


def values(arm, world, measure, Q=None, g=5):
    return np.array([m[measure] for m in populations()[(arm, world, Q, g)] if m[measure] is not None], float)


def rows(arm, world, Q=None, g=5):
    return populations()[(arm, world, Q, g)]


def _logit(u):
    return np.log(u) - np.log1p(-u)


def _expit(z):
    return 1.0 / (1.0 + np.exp(-z))


class PlanningInfeasible(ValueError):
    """No distribution on the declared range has the requested mean and spread."""


class PlanningNumerical(ValueError):
    """The requested moments are possible but the solver did not find them in this family."""


def _root(f, lo, hi, limit=1e5):
    """A root of an increasing function, the bracket doubled outwards until it holds a sign change."""
    while f(lo) > 0 or f(hi) < 0:
        if max(-lo, hi) > limit:
            raise PlanningNumerical('no sign change inside the widest bracket')
        lo, hi = lo * 2, hi * 2
    return brentq(f, lo, hi, xtol=1e-15, rtol=1e-15, maxiter=1000)


def feasible_population(base, target_mean, target_sd, bounds=(0.0, 1.0), eps=1e-6):
    """base mapped to (lo, hi) on the logit scale, located and scaled there so that the population mean is
    target_mean and its standard deviation target_sd (population SD); every value stays inside the range. A spread the
    range cannot carry at that mean (for a mean m on [0, 1] the largest standard deviation is sqrt(m (1 - m)), the
    two-point distribution at the ends) raises PlanningInfeasible; a solver failure raises PlanningNumerical."""
    lo, hi = bounds; r = hi - lo
    u = np.clip((np.asarray(base, float) - lo) / r, eps, 1 - eps)
    z = _logit(u); zc = z - z.mean()
    tm, ts = (target_mean - lo) / r, target_sd / r
    if not 0 < tm < 1:
        raise PlanningInfeasible(f'mean {target_mean} is outside the open range {bounds}')
    smax = float(np.sqrt(tm * (1 - tm)))
    if ts >= smax:
        raise PlanningInfeasible(f'spread {target_sd:.4g} is impossible at mean {target_mean:.4g} on {bounds}: the '
                                 f'largest possible is {smax * r:.4g}')
    if ts <= 0 or not np.any(zc):
        raise PlanningInfeasible('a positive target spread needs a base with spread')

    def at(b):
        a = _root(lambda a: _expit(a + b * zc).mean() - tm, -80.0, 80.0)
        return _expit(a + b * zc)
    b = _root(lambda b: at(b).std() - ts, 1e-9, 1.0, limit=1e7) if at(1.0).std() > ts else \
        _root(lambda b: at(b).std() - ts, 1.0, 2.0, limit=1e7)
    v = lo + r * at(b)
    if abs(v.mean() - target_mean) > 1e-9 * max(1.0, r) or abs(v.std() - target_sd) > 1e-6 * max(1.0, r):
        raise PlanningNumerical('the solved population misses the requested moments')
    return v


def llm_population(base, comparator, gap=None, scale=1.0, bounds=(0.0, 1.0)):
    """base, comparator: arrays of run values. With no gap and scale 1 the base cell itself is the population (real
    control runs). Otherwise a feasible population with mean comparator mean + gap (base mean if gap is None) and
    spread scale x the base spread. Returns the population and its exact gap to the comparator population."""
    base = np.asarray(base, float)
    if gap is None and scale == 1.0:
        return base, float(base.mean() - comparator.mean())
    mean = comparator.mean() + gap if gap is not None else base.mean()
    v = feasible_population(base, mean, scale * base.std(), bounds)
    return v, float(v.mean() - comparator.mean())


def draw(rng, pop, n, fail_p=0.0, fail_value=0.0, undefined_p=0.0):
    x = pop[rng.integers(0, len(pop), size=n)].astype(float)
    if fail_p:
        x = np.where(rng.random(n) < fail_p, fail_value, x)
    out = list(x)
    if undefined_p:
        out = [None if u < undefined_p else v for u, v in zip(rng.random(n), out)]
    return out


EPS = 1e-9          # a population gap set exactly at a boundary is on the boundary despite floating-point noise


def truth_three_way(gap, delta):
    if gap >= delta - EPS:
        return {'materially higher'}
    if gap <= -delta + EPS:
        return {'materially lower'}
    return {'equivalent'}


def truth_directional(gap, material):
    t = set()
    if gap <= -material + EPS:
        t.add('adds materially')
    if gap < -EPS:
        t.add('adds')
    if gap > EPS:
        t.add('subtracts')
    return t


CLAIMS = {'equivalent', 'materially higher', 'materially lower', 'adds materially', 'adds', 'subtracts',
          'disciplined', 'partly disciplined', 'outperforms all informed controls'}


def is_claim(cls):
    return cls.replace(' (centering only)', '') in CLAIMS


def false_claim(cls, true_set):
    c = cls.replace(' (centering only)', '')
    return c in CLAIMS and c not in true_set
