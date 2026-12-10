"""experiments/harness/metrics.py — G2 phenomenon metrics.

One scalar-per-model extractor per registry `metric` key, plus the two-sample `distribution_distance`
the runner uses for the MOVED gate and the same-config noise floor. Extractors read only public model
observables (never agent-private θ). `distribution_distance` is a HARD import from
`models.sugarscape_genetics` (an experiment-tier dependency, not injection — the generic metric layer is
coupled to that one model module, which is acceptable at this tier).
"""
from __future__ import annotations

from typing import Callable


def _wealth_values(model) -> list:
    """Per-agent wealth of living agents: sugar (+ spice for the two-good/DGA model). POLA: a public
    holding, not private preference."""
    vals = []
    for a in getattr(model, "agents", []):
        if not getattr(a, "alive", True):
            continue
        sugar = getattr(a, "sugar", None)
        if sugar is None:
            continue
        vals.append(sugar + getattr(a, "spice", 0))
    return vals


def m_segregation(model) -> float:
    return float(model.mean_same_kind_fraction())


def m_gini(model) -> float:
    from models.sugarscape import gini
    return float(gini(_wealth_values(model)))


def m_ce_gap(model) -> float:
    """|mean realised trade price − competitive-equilibrium price| (lower = better convergence)."""
    tx = list(getattr(getattr(model, "market", None), "transactions", []) or [])
    if not tx:
        return float("nan")
    return abs(sum(tx) / len(tx) - float(model.ce_price))


def m_firm_top_share(model) -> float:
    n = getattr(model.params, "n_max", 0)
    return (model.largest_firm_size() / n) if n else float("nan")


def m_mean_effort(model) -> float:
    return float(model.mean_effort())


def m_free_rider(model) -> float:
    return float(model.free_rider_share())


METRICS: dict[str, Callable] = {
    "segregation": m_segregation,
    "gini": m_gini,
    "ce_gap": m_ce_gap,
    "firm_top_share": m_firm_top_share,
    "mean_effort": m_mean_effort,
    "free_rider": m_free_rider,
}


def distribution_distance(a, b) -> float:
    """Coarse two-sample shape distance (mean abs diff of order statistics, pooled-scale normalised).
    Hard-imported from the model operator library so the runner names one concept."""
    from models.sugarscape_genetics import distribution_distance as _dd
    return _dd(list(a), list(b))
