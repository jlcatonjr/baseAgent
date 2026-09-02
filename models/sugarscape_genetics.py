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


def draw_theta(rng) -> float:
    """Draw an initial reproduction ratio `theta` with `ln(theta) ~ U(ln(5/4), ln 5)` (paper Table 4):
    the multiplier of initial endowment an agent must exceed (in both goods) to reproduce."""
    return math.exp(rng.random() * (math.log(5.0) - math.log(1.25)) + math.log(1.25))


def draw_gamma(rng) -> float:
    """Draw an initial Basic reservation ratio `gamma` with `ln(gamma) ~ U(ln 0.5, ln 2)` (paper
    Table 4): the agent's preferred spice:sugar (paper: water:sugar) holding ratio."""
    return math.exp(rng.random() * (math.log(2.0) - math.log(0.5)) + math.log(0.5))


def draw_delta(rng) -> float:
    """Draw an initial Basic preference-change rate `delta` with `ln(delta) ~ U(ln 0.5, ln 2)` (paper
    Table 4): the fraction of the full adjustment toward the reproduction ratio taken each period."""
    return math.exp(rng.random() * (math.log(2.0) - math.log(0.5)) + math.log(0.5))


def inherit_theta(parent_theta: float, child_r: float, rng) -> float:
    """A child inherits the parent's `theta` and mutates it at the CHILD's own rate `child_r`. For the
    Optimizer breed `theta` is the lone heritable trait; for the Basic breed it is one of several. All
    draws come from the parent's substream at reproduction time."""
    return mutate_continuous(parent_theta, child_r, rng)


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
