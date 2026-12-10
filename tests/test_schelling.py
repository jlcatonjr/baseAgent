"""Schelling segregation — validation on the frozen baseAgent core.

Run directly: ``python3 tests/test_schelling.py`` (also works under ``python3 -m pytest -q``).

Asserts the CLASSIC emergent result: from a random initial mix, the mean same-kind-neighbour
fraction (the segregation index) RISES to a high value, unhappiness falls to near zero, and the
whole trajectory is DETERMINISTIC for a fixed seed. Also checks the POLA posture: an agent is
endowed with only ``census`` + ``rng`` (never the model or grid), and the census never hands back
neighbour objects.
"""
from __future__ import annotations

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from baseagent import CapabilityError  # noqa: E402
from models.schelling import NeighbourCensus, SchellingAgent, SchellingModel  # noqa: E402


def test_segregation_rises_and_is_deterministic():
    model = SchellingModel(seed=42).run(40)
    seg = model.data("segregation")
    initial, final = seg[0], seg[-1]

    # Classic emergent result: a mild same-kind preference produces strong segregation.
    assert initial < 0.60, f"random mix should start near ~0.5, got {initial:.3f}"
    assert final > 0.85, f"segregation should rise to a high value, got {final:.3f}"
    assert final - initial > 0.30, f"segregation must RISE substantially: {initial:.3f} -> {final:.3f}"


def test_deterministic_for_fixed_seed():
    a = SchellingModel(seed=42).run(40).data("segregation")
    b = SchellingModel(seed=42).run(40).data("segregation")
    assert a == b, "same seed -> identical segregation trajectory"
    c = SchellingModel(seed=7).run(40).data("segregation")
    assert c != a, "different seed -> different trajectory (RNG is actually used)"


def test_unhappiness_falls():
    model = SchellingModel(seed=42).run(40)
    unhappy = model.data("unhappy")
    assert unhappy[-1] < unhappy[0], f"unhappiness should fall: {unhappy[0]} -> {unhappy[-1]}"


def test_pola_endowment_is_only_census_and_rng():
    model = SchellingModel(seed=1)
    agent = model.agents[0]
    assert agent.endowment.names() == ("census", "rng"), agent.endowment.names()
    # The model / whole grid were never granted — unreachable by name (POLA).
    for forbidden in ("model", "grid", "locale"):
        try:
            agent.cap(forbidden)
            assert False, f"agent must not be endowed with {forbidden!r}"
        except CapabilityError:
            pass


def test_census_hides_neighbour_objects():
    """The narrow capability returns integer counts + cells, never neighbour agent objects."""
    model = SchellingModel(seed=1)
    census = model.agents[0].cap("census")
    assert isinstance(census, NeighbourCensus)
    same, other = census.same_other_counts()
    assert isinstance(same, int) and isinstance(other, int)
    for cell in census.empty_cells():
        assert isinstance(cell, tuple) and len(cell) == 2  # cells, not agents
    # candidate_social_counts returns (cell, same, other) — counts + cells, never a neighbour object.
    for cell, s, o in census.candidate_social_counts():
        assert isinstance(cell, tuple) and len(cell) == 2
        assert isinstance(s, int) and isinstance(o, int)
    # No public method hands back a neighbour object.
    public = [n for n in dir(census) if not n.startswith("_")]
    assert set(public) == {"same_other_counts", "empty_cells", "move_to", "candidate_social_counts"}, public


def test_plain_agent_no_llm():
    """Guardrail: this is a plain-agent model — no LLM/augmentation capability anywhere."""
    model = SchellingModel(seed=1)
    for agent in model.agents:
        assert isinstance(agent, SchellingAgent)
        assert not agent.endowment.has("ask_the_model")
        assert not agent.endowment.has("llm")


if __name__ == "__main__":
    test_segregation_rises_and_is_deterministic()
    test_deterministic_for_fixed_seed()
    test_unhappiness_falls()
    test_pola_endowment_is_only_census_and_rng()
    test_census_hides_neighbour_objects()
    test_plain_agent_no_llm()

    m = SchellingModel(seed=42).run(40)
    seg = m.data("segregation")
    unhappy = m.data("unhappy")
    print("Schelling segregation (frozen baseAgent core, POLA-structured, plain agents / no LLM)")
    print(f"  grid 30x30, density 0.80, threshold 0.55, Moore radius 1, seed 42, 40 ticks")
    print(f"  segregation (mean same-kind neighbour fraction): "
          f"{seg[0]:.3f}  ->  {seg[-1]:.3f}   (+{seg[-1]-seg[0]:.3f})")
    print(f"  unhappy agents: {unhappy[0]}  ->  {unhappy[-1]}")
    print("schelling: 6/6 tests PASS (rises, deterministic, unhappiness falls, POLA endowment, "
          "census hides neighbours, plain/no-LLM)")
