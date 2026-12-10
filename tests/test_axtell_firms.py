"""Tests for the Axtell firm-formation model (models/axtell_firms.py) — the in-session oracle.

Covers: the pure economic primitives (checked against Schuler's Julia semantics), the
exact-pathwise-recovery invariant (any flag config ≡ baseline, since the extension operators are
inert), reproducibility, the emergent firm-size / free-riding signature, and trace-schema validity.
"""
import math
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from baseagent.trace import Trace  # noqa: F401  (schema constant lives on Trace docs)
from models.axtell_firms import (
    AxtellModel,
    ModelConfig,
    ModelParams,
    optimal_effort,
    production,
    run_simulation,
    utility,
)


# -- economic primitives (verbatim-equivalent to Schuler Production/Utility/BestResponse) ---------
def test_production_base_case():
    p = ModelParams()  # a=1, b=1, beta=2
    assert production(0.0, p) == 0.0
    assert production(1.0, p) == 2.0          # 1*1 + 1*1^2
    assert production(2.0, p) == 6.0          # 1*2 + 1*2^2


def test_utility_domain_guards():
    p = ModelParams()
    assert utility(-0.1, 0.5, 0.0, 1, p) == -math.inf   # theta out of [0,1]
    assert utility(0.5, 1.1, 0.0, 1, p) == -math.inf    # effort out of [0,1]
    assert utility(0.5, 0.5, 0.0, 0, p) == -math.inf    # empty firm


def test_utility_cobb_douglas_value():
    p = ModelParams()
    # solo firm, effort 0.5: income = production(0.5)/1 = 0.5 + 0.25 = 0.75
    # U = 0.75^0.5 * (1-0.5)^0.5 = sqrt(0.75*0.5) = sqrt(0.375)
    assert math.isclose(utility(0.5, 0.5, 0.0, 1, p), math.sqrt(0.375), rel_tol=1e-12)


def test_optimal_effort_corner_and_interior():
    p = ModelParams()
    # theta=1 => pure income-lover in a solo firm => supply all effort (corner e=1)
    assert optimal_effort(1.0, 0.0, 1, p) == 1.0
    # theta=0 => pure leisure-lover => supply no effort (corner e=0)
    assert optimal_effort(0.0, 0.0, 1, p) == 0.0
    # intermediate theta => interior optimum strictly inside (0,1)
    e = optimal_effort(0.5, 0.0, 1, p)
    assert 0.0 < e < 1.0


def test_free_riding_incentive():
    """A member's optimal effort falls as the firm it would join grows (equal-sharing free-riding)."""
    p = ModelParams()
    e_small = optimal_effort(0.6, 0.5, 2, p)
    e_large = optimal_effort(0.6, 20.0, 40, p)
    assert e_large < e_small


# -- exact pathwise recovery (Transition.jl: extension operators are inert identities) ------------
def test_exact_pathwise_recovery_all_flags_on():
    off = run_simulation(seed=7, periods=6, n_max=120)
    on = run_simulation(seed=7, periods=6, n_max=120, config=ModelConfig.all_extensions_enabled())
    assert off["snapshots"] == on["snapshots"]
    assert off["final_firm_size_distribution"] == on["final_firm_size_distribution"]


def test_reproducibility_same_seed():
    a = run_simulation(seed=3, periods=6, n_max=120)
    b = run_simulation(seed=3, periods=6, n_max=120)
    assert a["final_firm_size_distribution"] == b["final_firm_size_distribution"]
    assert a["snapshots"] == b["snapshots"]


def test_different_seeds_differ():
    a = run_simulation(seed=1, periods=6, n_max=120)
    b = run_simulation(seed=2, periods=6, n_max=120)
    assert a["final_firm_size_distribution"] != b["final_firm_size_distribution"]


# -- emergent signature (Axtell's central result) -------------------------------------------------
def test_firms_coalesce_from_singletons():
    r = run_simulation(seed=0, periods=20, n_max=400)
    # starts at 400 singleton firms; agents coalesce so the firm count strictly falls
    assert r["final_n_firms"] < 400
    assert r["final_largest_firm"] > 1


def test_right_skewed_size_distribution():
    r = run_simulation(seed=0, periods=25, n_max=500)
    sizes = r["final_firm_size_distribution"]
    mean_size = sum(sizes) / len(sizes)
    # heavy right tail: the largest firm is many times the mean size
    assert r["final_largest_firm"] >= 3 * mean_size
    # and singletons persist (perpetual churn / startups)
    assert sizes.count(1) > 0


def test_free_riding_emerges():
    r = run_simulation(seed=0, periods=25, n_max=500)
    # equal sharing in growing firms suppresses effort: mean effort well below full (1.0)
    assert r["final_mean_effort"] < 0.6
    assert r["final_free_rider_share"] > 0.1


# -- baseAgent contract: POLA + trace schema ------------------------------------------------------
def test_agent_has_only_endowed_capabilities():
    model = AxtellModel(seed=0, params=ModelParams(n_max=30))
    agent = model.agents[0]
    assert agent.cap("firm") is not None
    assert agent.cap("rng") is not None
    # no ambient authority: the registry / model is not reachable through the endowment
    import pytest

    with pytest.raises(Exception):
        agent.cap("registry")


def test_trace_conforms_to_schema(tmp_path):
    r = run_simulation(seed=0, periods=5, n_max=60)
    from models.axtell_firms import build_trace

    tr = build_trace(r["seed"], r["model"], r["periods"], r["snapshots"])
    doc = tr.to_dict()
    assert doc["schema"] == "baseagent-trace/v1"
    assert doc["model"] == "axtell_firms"
    # non-spatial: no grid/cells; series present and aligned to periods+1 snapshots
    assert "grid" not in doc
    assert "series" in doc
    assert len(doc["series"]["n_firms"]) == r["periods"] + 1
