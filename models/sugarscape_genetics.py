"""Distributed-GA operators and metrics for the Sugarscape market-as-genetic-algorithm tier (Stages C1–C3).

Pure, deterministic given an injected `rng` handle (an RNGStream substream) — unit-testable in
isolation and imported by `models/sugarscape.py`. Imports flow ONE WAY (sugarscape → genetics): this
module depends on nothing in the model, so there is no import cycle. Agent classes, the Market, and
the model stay in `sugarscape.py` (they must construct each other, which would close a cycle if moved
here); this module is only the operator library.

Following Johnson, Caton, Miljkovic & Rayamajhee, *The Market Algorithm as Distributed Genetic
Algorithm*, these implement the GA's MUTATION operator (selection is market exit; crossover is
herding, applied by the model). Mutation of a continuous trait is gated by a per-agent rate `r` and,
when it fires, is a symmetric-in-log multiplicative step so up and down moves are reciprocal
(E[Δ ln value] = 0).

NOTE (source fidelity): the extracted text of the paper's eq. (4) is OCR-corrupted; the clean
symmetric form here matches the paper's STATED intent ("changes must be symmetric", modest rate `r`)
and should be reconciled against the authors' reference implementation
(github.com/zacharyejohnson/Academics/tree/main/Sugarscape) before any quantitative claim.
"""
from __future__ import annotations

import math


def mutate_continuous(value: float, r: float, rng) -> float:
    """Mutate a positive continuous trait at rate `r`. With probability `r` the value is multiplied
    by `(1 + r)` or divided by it (each direction p = 0.5) — symmetric in log-space, bounded, and a
    no-op when it does not fire. `rng` is the agent's private RNGStream substream (POLA + determinism).
    """
    if r <= 0.0 or value <= 0.0:
        return value
    if rng.random() < r:
        phi = 1.0 if rng.random() < 0.5 else -1.0
        value = value * ((1.0 + r) ** phi)
    return value


def mutate_boolean(value: bool, r: float, rng) -> bool:
    """Mutate a Boolean trait: flip with probability `r` (paper p.9 — 'mutation also occurs with a
    probability of r' for Boolean variables). A no-op when it does not fire; used for the herder flag
    and the herding-fitness-metric bit in Stage C2."""
    if r <= 0.0:
        return value
    return (not value) if (rng.random() < r) else value


def draw_mut_rate(rng) -> float:
    """Draw a per-agent mutation rate `r = 1/u`, `u ~ U(2, 50)` (paper: reciprocal-uniform over
    [0.02, 0.5]). Drawn at construction for every agent; NOT inherited by Optimizer children (it IS
    inherited by Basic children — see the paper's Table 4)."""
    u = rng.randint(2, 50)
    return 1.0 / u


THETA_MIN = 1.25       # reproduction ratio bounds (paper Table 4: ln theta ~ U(ln 5/4, ln 5)); single
THETA_MAX = 5.0        # source for the initial draw AND every birth-time one-shot clamp.


def draw_theta(rng) -> float:
    """Draw an initial reproduction ratio `theta` with `ln(theta) ~ U(ln(5/4), ln 5)` (paper Table 4):
    the multiplier of initial endowment an agent must exceed (in both goods) to reproduce."""
    return math.exp(rng.random() * (math.log(THETA_MAX) - math.log(THETA_MIN)) + math.log(THETA_MIN))


GAMMA_MIN = 0.5        # Basic reservation-ratio bounds (paper Table 4: ln gamma ~ U(ln 1/2, ln 2)).
GAMMA_MAX = 2.0        # Single source for the initial draw AND the end-of-period stability clamp
#                        (`reservation_check`): the gamma dynamics diverge without a ceiling (a `delta`
#                        drawn > 1 over-corrects and pins gamma at the floor), collapsing the `1/gamma`
#                        price far below 1. Clamping the adaptive gamma to this symmetric log-range is a
#                        deliberate stability bound — it trades some preference-adaptation range for the
#                        price convergence the operator prioritises (a wider bound measurably worsens
#                        convergence). See `BasicTwoGoodAgent.reservation_check`.


def draw_gamma(rng) -> float:
    """Draw an initial Basic reservation ratio `gamma` with `ln(gamma) ~ U(ln 0.5, ln 2)` (paper
    Table 4): the agent's preferred spice:sugar (paper: water:sugar) holding ratio."""
    return math.exp(rng.random() * (math.log(GAMMA_MAX) - math.log(GAMMA_MIN)) + math.log(GAMMA_MIN))


def draw_delta(rng) -> float:
    """Draw an initial Basic preference-change rate `delta` with `ln(delta) ~ U(ln 0.5, ln 2)` (paper
    Table 4): the fraction of the full adjustment toward the reproduction ratio taken each period.

    NOTE: `delta` is documented as a *fraction* of the full adjustment, so a value > 1 is an
    over-correction. `reservation_check` therefore caps the *effective* step at `min(1.0, delta)`; the
    stored/heritable `delta` keeps its drawn value (parity of the genome), only its per-period effect is
    bounded to a contraction toward the target ratio."""
    return math.exp(rng.random() * (math.log(GAMMA_MAX) - math.log(GAMMA_MIN)) + math.log(GAMMA_MIN))


def inherit_theta(parent_theta: float, child_r: float, rng) -> float:
    """A child inherits the parent's `theta` and mutates it at the CHILD's own rate `child_r`. For the
    Optimizer breed `theta` is the lone heritable trait; for the Basic breed it is one of several. All
    draws come from the parent's substream at reproduction time."""
    return mutate_continuous(parent_theta, child_r, rng)


# ---- Stage S2: bounded-DSL linear movement policy (weight genome) -------------------------------
# Per @security clearance (invariants I1-I9): a "policy" is a fixed-arity WEIGHT VECTOR over a safe
# feature set of each legal candidate; the decision is a pure-arithmetic argmax. NO exec/eval, no
# getattr-by-genome, no dynamic dispatch — weights are only ever multiplicative coefficients in a dot
# product (I1). Feature order is FIXED: (sugar, spice, distance) — strictly richer than the scalar gamma
# (adds distance), which is what makes the policy breed non-redundant with the Basic breed.
POLICY_FEATURES = ("sugar", "spice", "distance")
WEIGHT_BOUND = 3.0          # each weight is clamped to [-WEIGHT_BOUND, WEIGHT_BOUND] (I3)


def draw_weights(rng) -> list:
    """Initial policy genome: one weight per POLICY_FEATURE, each ~ U(-1, 1)."""
    return [rng.random() * 2.0 - 1.0 for _ in POLICY_FEATURES]


def mutate_weight(w: float, r: float, rng, step: float = 0.3) -> float:
    """Signed additive mutation of ONE weight at rate r (weights may be negative/zero, so the
    multiplicative `mutate_continuous` does not apply). Fires with probability r; a symmetric +/- step;
    clamped to [-WEIGHT_BOUND, WEIGHT_BOUND] (I3). Deterministic on the injected rng."""
    if r <= 0.0:
        return w
    if rng.random() < r:
        w = w + (step if rng.random() < 0.5 else -step)
    return max(-WEIGHT_BOUND, min(WEIGHT_BOUND, w))


def score_candidate(weights, sugar: float, spice: float, distance: float) -> float:
    """The bounded-DSL decision score: a pure dot product of the weight genome with the FIXED feature
    vector of one legal candidate (I1). No indexing/attribute access driven by weight VALUES."""
    return weights[0] * sugar + weights[1] * spice + weights[2] * distance


def distribution_distance(a: list, b: list) -> float:
    """A simple, pure two-sample summary distance between two lists of non-negative values: the mean of
    the absolute differences of a few order statistics (min, quartiles, max) after sorting, normalized by
    the pooled scale. 0.0 means the summary shapes coincide; larger means they diverge. Used by the
    Stage-C3 mechanism-sensitivity check (turning an operator off should move this well above 0) and the
    reproducibility check (two seeds of the same config keep it small). Not a statistical test — a coarse,
    dependency-free shape distance."""
    if not a or not b:
        return float("inf") if (a or b) else 0.0
    sa, sb = sorted(a), sorted(b)

    def q(xs, frac):
        return xs[min(len(xs) - 1, max(0, int(round(frac * (len(xs) - 1)))))]

    fracs = (0.0, 0.25, 0.5, 0.75, 1.0)
    diffs = [abs(q(sa, f) - q(sb, f)) for f in fracs]
    scale = (sum(sa) / len(sa) + sum(sb) / len(sb)) / 2.0
    return (sum(diffs) / len(diffs)) / scale if scale > 0 else 0.0
