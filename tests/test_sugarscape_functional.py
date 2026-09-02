"""Focused FUNCTIONAL / behavioral tests — does the Sugarscape model reproduce its intended emergent
outcomes, not just its unit mechanics?

Where the unit suites (`test_sugarscape*.py`) check individual mechanisms, this suite asserts the
system-level results the model exists to produce, as ROBUST DIRECTIONAL properties verified to hold
across several seeds (not exact values, which are seed-dependent). Each test is deterministic.

Covers: base carrying-capacity + selection; exchange gains-from-trade + price convergence; the
distributed-GA reproduction/selection signature (θ evolves downward as lower reproduction thresholds
are selected); and that the Basic breed and herding actually function. Short runs are used, so this
suite deliberately does NOT assert the paper's long-run (60k-period) results — see the module note.
"""
from __future__ import annotations

import math
import sys
import pathlib
import statistics as st

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from models.sugarscape import SugarscapeModel, mean_welfare, gini

SEEDS = (1, 7, 42)


# -- base model: carrying capacity + natural selection --------------------------------------------

def test_population_dies_off_to_a_flat_plateau():
    for seed in SEEDS:
        pop = SugarscapeModel(n=400, seed=seed).run(120).data("population")
        assert all(pop[i] >= pop[i + 1] for i in range(len(pop) - 1))   # monotone non-increasing
        assert pop[-1] < pop[0]                                          # a real die-off occurred
        n = len(pop)
        first_q_drop = pop[0] - pop[n // 4]
        last_q_drop = pop[n * 3 // 4] - pop[-1]
        # the decline has all but stopped: the last quarter loses far fewer agents than the first
        # (a stabilized plateau, not a still-crashing population).
        assert last_q_drop <= 0.15 * first_q_drop


def test_selection_favours_lower_metabolism():
    # Agents differ only in vision/metabolism draws; the die-off should select survivors that consume
    # less, so survivor mean metabolism < the initial population mean.
    for seed in SEEDS:
        m = SugarscapeModel(n=400, seed=seed)
        init_metab = st.mean(a.metabolism for a in m.agents)
        m.run(100)
        surv_metab = st.mean(a.metabolism for a in m.agents)
        assert surv_metab < init_metab


def test_surviving_wealth_is_skewed():
    for seed in SEEDS:
        m = SugarscapeModel(n=400, seed=seed).run(120)
        assert gini([a.sugar for a in m.agents]) > 0.25                  # inequality emerges


# -- exchange tier: gains from trade + price convergence ------------------------------------------

def test_exchange_raises_mean_welfare():
    for seed in SEEDS:
        m = SugarscapeModel(n=200, seed=seed, exchange=True)
        w0 = mean_welfare(m)
        m.run(40)
        assert mean_welfare(m) > w0                                      # trade creates welfare


def test_price_dispersion_narrows_toward_equilibrium():
    for seed in SEEDS:
        m = SugarscapeModel(n=300, seed=seed, exchange=True).run(50)
        prices = [p for p in m.data("average_price") if not math.isnan(p)]
        assert len(prices) >= 20
        early = st.pstdev(prices[:10])
        late = st.pstdev(prices[-10:])
        assert late <= early                                            # approaches (never exact) CE


# -- distributed-GA tier: reproduction + selection on the heritable genome ------------------------

def test_reproduction_sustains_a_population_and_produces_births():
    for seed in SEEDS:
        m = SugarscapeModel(n=200, seed=seed, exchange=True, reproduction=True).run(40)
        assert m.births > 0
        assert len(m.agents) > 0
        # capital telemetry tracks the live population exactly
        assert m.data("capital")[-1] == len(m.agents)


def test_reproduction_ratio_evolves_downward_under_selection():
    # theta is drawn with mean ~2.5 (ln theta ~ U(ln 1.25, ln 5)); selection favours agents that
    # reproduce at LOWER thresholds (they reproduce sooner / more), so mean theta should fall.
    for seed in SEEDS:
        m = SugarscapeModel(n=200, seed=seed, exchange=True, reproduction=True)
        init_theta = st.mean(a.theta for a in m.agents)
        m.run(40)
        assert m.agents, "population went extinct"
        fin_theta = st.mean(a.theta for a in m.agents)
        assert fin_theta < init_theta                                   # selection pulls theta down
        assert all(a.theta > 0 for a in m.agents)                       # stays a valid positive ratio


def test_ga_run_is_deterministic():
    a = SugarscapeModel(n=200, seed=7, exchange=True, reproduction=True).run(40)
    b = SugarscapeModel(n=200, seed=7, exchange=True, reproduction=True).run(40)
    assert a.data("population") == b.data("population")
    assert a.births == b.births


# -- C2 breeds + herding: the mechanisms function end-to-end -------------------------------------

def test_basic_breed_functions_end_to_end():
    # The heuristic breed must move, trade, reproduce, and sustain a population on its own.
    for seed in SEEDS:
        m = SugarscapeModel(n=200, seed=seed, exchange=True, reproduction=True, breeds="basic").run(30)
        assert m.births > 0 and len(m.agents) > 0
        assert all(a.breed == "basic" for a in m.agents)
        assert m.data("mean_gamma")[-1] > 0                             # gammas stay positive/finite


def test_herding_is_active_and_deterministic():
    for seed in SEEDS:
        h1 = SugarscapeModel(n=300, seed=seed, exchange=True, reproduction=True,
                             breeds=0.5, herding=True).run(25)
        h2 = SugarscapeModel(n=300, seed=seed, exchange=True, reproduction=True,
                             breeds=0.5, herding=True).run(25)
        assert h1.data("population") == h2.data("population")           # deterministic
        assert h1.data("herder_share")[-1] >= 0.0
        assert any(getattr(a, "best_partner", None) is not None for a in h1.agents)  # herding happened


def test_optimizers_outperform_basics_in_short_runs():
    # DOCUMENTED behavior (not the paper's long-run parity): over short horizons the welfare-maximizing
    # Optimizer breed outperforms the heuristic Basic breed. The paper's "modestly less productive"
    # convergence is a 60k-100k-period result this suite deliberately does not run; this test pins the
    # SHORT-run direction so a future regression toward accidental parity is noticed and investigated.
    seed = 7
    basic = SugarscapeModel(n=200, seed=seed, exchange=True, reproduction=True, breeds="basic").run(40)
    opt = SugarscapeModel(n=200, seed=seed, exchange=True, reproduction=True, breeds="optimizer").run(40)
    assert mean_welfare(opt) > mean_welfare(basic)
