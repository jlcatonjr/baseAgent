"""Validation for the SUGARSCAPE model (rules G + M) on baseAgent.

Asserts the classic Epstein & Axtell emergent results plus the POLA endowment discipline, and
proves determinism for a fixed seed. Run: python3 tests/test_sugarscape.py  (or via pytest -q).
"""
from __future__ import annotations

import sys
import pathlib

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from baseagent import CapabilityError
from models.sugarscape import SugarscapeModel, SugarAgent, SugarView, gini

SEED = 42
N = 400
STEPS = 150


def _run(seed: int = SEED, n: int = N, steps: int = STEPS) -> SugarscapeModel:
    return SugarscapeModel(n=n, seed=seed).run(steps)


def test_runs_in_session_and_is_deterministic():
    a = _run()
    b = _run()
    assert a.ticks == STEPS
    assert a.data("population") == b.data("population"), "same seed -> same trajectory"
    assert [ag.sugar for ag in a.agents] == [ag.sugar for ag in b.agents], "same seed -> same wealth"


def test_population_starts_above_and_stabilizes_at_carrying_capacity():
    """Seeded above carrying capacity, the population dies off then plateaus (rule M, no replacement)."""
    m = _run()
    pop = m.data("population")
    start, final = pop[0], pop[-1]

    # Seeded ABOVE carrying capacity: a real die-off occurred.
    assert start == N
    assert final < start, "population must fall from its seeded level"
    assert start - final > 100, f"expected a substantial die-off, got {start}->{final}"

    # No replacement -> population is monotonically NON-INCREASING to its fixed point.
    assert all(pop[i + 1] <= pop[i] for i in range(len(pop) - 1)), "population must be non-increasing"

    # STABILIZES on a plateau: the last quarter of the run is essentially flat (a carrying capacity).
    tail = pop[-STEPS // 4:]
    assert max(tail) - min(tail) <= 2, f"population must plateau; tail span={max(tail) - min(tail)}"
    carrying_capacity = final
    assert 100 < carrying_capacity < start, f"implausible carrying capacity {carrying_capacity}"


def test_surviving_wealth_distribution_is_skewed():
    """Agents differ only in vision/metabolism/endowment, yet wealth ends strongly unequal."""
    m = _run()
    wealth = [ag.sugar for ag in m.agents]
    g = gini(wealth)
    assert g > 0.25, f"surviving-wealth Gini must be well above 0 (skewed), got {g:.3f}"
    assert g < 1.0
    # Skew sanity: top decile holds far more than the bottom decile.
    xs = sorted(wealth)
    k = max(1, len(xs) // 10)
    assert sum(xs[-k:]) > 3 * sum(xs[:k]), "top decile should dwarf the bottom decile"


def test_gini_helper_bounds():
    assert gini([5, 5, 5, 5]) == 0.0            # perfect equality
    assert gini([]) == 0.0
    assert gini([0, 0, 0, 100]) > 0.6           # near-total concentration


def test_pola_agent_is_endowed_only_with_scoped_sugar_view():
    """Each agent holds ONLY a `SugarView` scoped to itself — not the field, grid, or model."""
    m = SugarscapeModel(n=3, seed=SEED)
    agent = m.agents[0]
    assert isinstance(agent, SugarAgent)
    assert agent.endowment.names() == ("rng", "sugar")
    view = agent.cap("sugar")
    assert isinstance(view, SugarView)

    # Un-endowed authorities are unreachable BY NAME (POLA), not merely denied. (`rng` and `sugar`
    # ARE endowed — the scoped view + the private stream for the rule-M random tie-break.)
    for missing in ("field", "grid", "model"):
        try:
            agent.cap(missing)
            assert False, f"agent must not be endowed with {missing!r}"
        except CapabilityError as e:
            assert "not endowed" in str(e)

    # No ambient back-reference to the world on the agent object.
    assert not hasattr(agent, "model")
    assert not hasattr(agent, "field")


def test_pola_sugar_view_is_scoped_to_own_vision():
    """The view reports only its own site + unoccupied sites within THIS agent's vision."""
    m = SugarscapeModel(n=3, seed=SEED)
    agent = m.agents[0]
    view = agent.cap("sugar")
    here = view.here()
    candidates = view.look()
    cells = [c for c, _s, _d in candidates]

    assert here == candidates[0][0], "own site is always the first candidate (stay-put option)"
    # Every candidate lies within `vision` cells along a cardinal axis of `here` (von Neumann sight).
    for (cx, cy), _sugar, dist in candidates:
        assert dist <= agent.vision
        on_axis = (cx == here[0]) or (cy == here[1])
        assert on_axis, f"candidate {(cx, cy)} is off the cardinal axes of {here}"
    assert len(cells) == len(set(cells)), "no duplicate candidate cells"


if __name__ == "__main__":
    test_runs_in_session_and_is_deterministic()
    test_population_starts_above_and_stabilizes_at_carrying_capacity()
    test_surviving_wealth_distribution_is_skewed()
    test_gini_helper_bounds()
    test_pola_agent_is_endowed_only_with_scoped_sugar_view()
    test_pola_sugar_view_is_scoped_to_own_vision()

    m = _run()
    pop = m.data("population")
    g = gini([a.sugar for a in m.agents])
    print("sugarscape: 6/6 tests PASS")
    print(f"  population trajectory: start={pop[0]} -> plateau(final)={pop[-1]} "
          f"(carrying capacity), min={min(pop)}")
    print(f"  die-off: {pop[0] - pop[-1]} agents lost; population monotone non-increasing to plateau")
    print(f"  surviving-wealth Gini = {g:.3f} (skewed; >0.25 required)")
