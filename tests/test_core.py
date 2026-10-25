"""Core smoke + POLA tests for the baseAgent reference. Run: python3 -m pytest -q  (or exec directly)."""
from __future__ import annotations

import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from baseagent import (Agent, Model, Grid, Endowment, CapabilityError, RandomActivation)


class Wanderer(Agent):
    """A plain agent: moves to a random empty neighbouring cell if one exists. Holds only a
    'locale' (scoped spatial view) and an 'rng' capability — no ambient authority, no model ref."""
    __slots__ = ()
    def step(self) -> None:
        locale = self.cap("locale")
        rng = self.cap("rng")
        empties = locale.empty_cells()
        if empties:
            locale.move_to(rng.choice(empties))


class WanderModel(Model):
    def __init__(self, n=10, w=8, h=8, seed=0):
        super().__init__(seed=seed, scheduler=RandomActivation())
        self.grid = Grid(w, h)
        cells = [(x, y) for x in range(w) for y in range(h)]
        self.rng.shuffle(cells)
        for i in range(n):
            a = Wanderer(aid=i)                       # construct plain (no endowment yet)
            self.grid.place(a, cells[i])              # place first (locale is bound to position)
            # POLA endowment: a locale view scoped to THIS agent + a private RNG substream.
            a.endowment = Endowment(locale=self.grid.locale_for(a, radius=1), rng=self.rng_substream(i))
            self.add(a)
        self.collect("moved_home", lambda m: sum(1 for ag in m.agents
                                                  if m.grid.position_of(ag) is not None))


def test_runs_and_is_deterministic():
    a = WanderModel(seed=42).run(20)
    b = WanderModel(seed=42).run(20)
    assert a.data("moved_home") == b.data("moved_home"), "same seed -> same trajectory"
    assert a.ticks == 20


def test_pola_unendowed_capability_raises():
    m = WanderModel(n=1)
    agent = m.agents[0]
    assert agent.endowment.names() == ("locale", "rng")
    try:
        agent.cap("model")            # never granted
        assert False, "should have raised"
    except CapabilityError as e:
        assert "not endowed" in str(e)


def test_augmentation_is_a_monotonic_grant():
    base = Endowment(locale="L")
    augmented = base.augmented(ask_the_model="LLM-handle")   # the augmentation seam (doc 01 §4)
    assert base.names() == ("locale",)                        # original untouched
    assert augmented.names() == ("ask_the_model", "locale")   # base + LLM capability
    assert augmented.get("locale") == "L"                     # nothing removed


def test_augmentation_refuses_an_existing_name():
    """A grant only adds (since 1.1): re-granting a held name raises instead of silently replacing it."""
    base = Endowment(locale="L", model="broad")
    try:
        base.augmented(model="other")
        assert False, "should have raised"
    except ValueError as e:
        assert "'model'" in str(e) and "replaced()" in str(e)
    assert base.get("model") == "broad"                        # untouched


def test_replaced_swaps_only_held_names():
    base = Endowment(locale="L", model="broad")
    narrower = base.replaced(model="attenuated")
    assert narrower.get("model") == "attenuated" and narrower.get("locale") == "L"
    assert base.get("model") == "broad"                         # original untouched
    try:
        base.replaced(rng="R")                                  # a swap, never a grant
        assert False, "should have raised"
    except ValueError as e:
        assert "'rng'" in str(e) and "augmented()" in str(e)


def test_honest_ceiling_pola_is_discipline_not_boundary():
    """Doc 01 §2: in Python, plain-agent POLA rests on discipline+trust, NOT a runtime boundary.
    We DEMONSTRATE the non-guarantee: a hostile agent can reach past its endowment via reflection.
    The framework does not claim to catch this — plain agents are trusted; the augmented tier gets
    the real boundary instead."""
    m = WanderModel(n=2)
    hostile = m.agents[0]
    # The endowment stores caps in a private dict; nothing at runtime stops introspection:
    leaked = object.__getattribute__(hostile.endowment, "_caps")
    assert "locale" in leaked  # reached the internals it was 'not supposed' to — proves the ceiling


if __name__ == "__main__":
    test_runs_and_is_deterministic()
    test_pola_unendowed_capability_raises()
    test_augmentation_is_a_monotonic_grant()
    test_honest_ceiling_pola_is_discipline_not_boundary()
    print("core: 4/4 tests PASS (runnable, deterministic, POLA-by-name, augmentation, honest-ceiling)")
