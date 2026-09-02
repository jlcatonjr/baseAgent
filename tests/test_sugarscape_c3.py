"""Acceptance gates for Sugarscape Stage C3: breed-switching by mutation + a mechanism-sensitivity /
reproducibility check.

C3 makes `breed` a mutable Boolean over ONE genome (paper p.10: "breed and herder ... switches between
Basic and Optimizer"), faithful to the paper's single-genome design: every agent carries theta, gamma,
delta, r; breed only selects the active valuation, and a flip at reproduction INHERITS gamma/delta
(latent on an Optimizer) rather than re-drawing, so accumulated selection survives the flip.

Proves: (a) parity — `breed_mutation=False` is byte-identical to C2 across a multi-period run, for every
breed config; (b) determinism with breed mutation on; (c) flips occur in BOTH directions and a flipped
child is a valid agent of its new breed (a Basic child inherits the parent's latent gamma; an Optimizer
child never needs gamma); (d) latent inheritance (a Basic child of an Optimizer parent takes the
parent's gamma, not a fresh draw); (e) misconfig guards; (f) a MECHANISM-SENSITIVITY check (turning
reproduction off measurably changes the wealth distribution — a necessary-not-sufficient validity
signal) and a REPRODUCIBILITY check (same seed ⇒ identical distribution). This suite does NOT run the
paper's 60k-period study, so the paper's long-run breed-parity headline is deliberately NOT validated
here — only that the breed-mutation MECHANISM behaves correctly.
"""
from __future__ import annotations

import sys
import pathlib
import random

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from baseagent import CapabilityError
from baseagent.model import RNGStream
from models.sugarscape import SugarscapeModel, TwoGoodSugarAgent, BasicTwoGoodAgent
from models.sugarscape_genetics import distribution_distance

SEEDS = (1, 7, 42)


def _rng(seed=0):
    return RNGStream(random.Random(seed))


def _wealth(m):
    return [a.good["sugar"] + a.good["spice"] for a in m.agents]


# -- (a) parity: breed_mutation=False is byte-identical to C2 -------------------------------------

def test_breed_mutation_off_is_byte_identical_to_c2():
    for kw in (dict(breeds="optimizer"), dict(breeds="basic"), dict(breeds=0.5),
               dict(breeds=0.5, herding=True)):
        a = SugarscapeModel(n=200, seed=7, exchange=True, reproduction=True, **kw).run(30)
        b = SugarscapeModel(n=200, seed=7, exchange=True, reproduction=True,
                            breed_mutation=False, **kw).run(30)
        assert a.data("population") == b.data("population"), kw
        assert [round(x.theta, 9) for x in a.agents] == [round(x.theta, 9) for x in b.agents], kw
        assert [round(getattr(x, "gamma", 0.0), 9) for x in a.agents] == \
               [round(getattr(x, "gamma", 0.0), 9) for x in b.agents], kw


# -- (b) determinism with breed mutation on ------------------------------------------------------

def test_breed_mutation_is_deterministic():
    r1 = SugarscapeModel(n=300, seed=3, exchange=True, reproduction=True,
                         breeds="basic", breed_mutation=True).run(40)
    r2 = SugarscapeModel(n=300, seed=3, exchange=True, reproduction=True,
                         breeds="basic", breed_mutation=True).run(40)
    assert r1.data("population") == r2.data("population")
    assert [a.breed for a in r1.agents] == [a.breed for a in r2.agents]


# -- (c) flips occur both directions; flipped children are valid ---------------------------------

def test_breed_flips_from_all_basic_produce_optimizers():
    m = SugarscapeModel(n=300, seed=3, exchange=True, reproduction=True,
                        breeds="basic", breed_mutation=True).run(40)
    assert {a.breed for a in m.agents} == {"optimizer", "basic"}
    opts = [a for a in m.agents if a.breed == "optimizer"]
    assert opts and all(isinstance(a, TwoGoodSugarAgent) and not isinstance(a, BasicTwoGoodAgent)
                        for a in opts)


def test_breed_flips_from_all_optimizer_produce_valid_basics():
    m = SugarscapeModel(n=300, seed=5, exchange=True, reproduction=True,
                        breeds="optimizer", breed_mutation=True).run(40)
    assert "basic" in {a.breed for a in m.agents}
    basics = [a for a in m.agents if a.breed == "basic"]
    assert all(isinstance(a, BasicTwoGoodAgent) and a.gamma > 0 for a in basics)  # valid, usable gamma


def test_flipped_basic_child_inherits_parent_latent_gamma():
    # An Optimizer parent carrying a LATENT gamma of 5.0 — a value the initial prior draw_gamma (∈[0.5,2])
    # can NEVER produce — must, on a breed flip to Basic, pass that gamma on (mutated, but derived from
    # 5.0), NOT re-draw from the prior. A child gamma > 2.0 can only have come from the parent.
    parent = TwoGoodSugarAgent(aid=0, vision=1, metabolism_sugar=1, metabolism_spice=1,
                               sugar=10, spice=10, endowment=None, theta=2.0, mut_rate=0.5,
                               gamma=5.0, delta=1.9, init_endow={"sugar": 5, "spice": 5})
    for s in range(200):
        child = parent.make_child(1, {"sugar": 3, "spice": 3.0}, _rng(s), herding=False,
                                  breed_mutation=True)
        if isinstance(child, BasicTwoGoodAgent):
            assert child.gamma > 2.0                     # derived from latent 5.0, not a [0.5,2] draw
            break
    else:
        pytest.fail("no breed flip fired across 200 seeds (mutate_boolean at r>0 should flip)")


# -- (d) guards ----------------------------------------------------------------------------------

def test_breed_mutation_requires_reproduction():
    with pytest.raises(ValueError):
        SugarscapeModel(n=10, seed=1, exchange=True, breed_mutation=True)   # no reproduction


def test_breeds_and_crossover_rate_are_validated():
    with pytest.raises(ValueError):
        SugarscapeModel(n=10, seed=1, exchange=True, reproduction=True, breeds=2)          # >1
    with pytest.raises(ValueError):
        SugarscapeModel(n=10, seed=1, exchange=True, crossover_rate=1.5)                   # >1


# -- (e) mechanism-sensitivity + reproducibility -------------------------------------------------

def test_reproduction_measurably_changes_the_wealth_distribution():
    # Necessary-not-sufficient validity: turning the reproduction operator OFF must move the outcome
    # distribution by MORE than same-config seed-to-seed noise. (Not a validation of the paper's long-run
    # results, which need the excluded 60k study.)
    for seed in SEEDS:
        on = SugarscapeModel(n=200, seed=seed, exchange=True, reproduction=True).run(40)
        off = SugarscapeModel(n=200, seed=seed, exchange=True, reproduction=False).run(40)
        mech = distribution_distance(_wealth(on), _wealth(off))
        seed_noise = distribution_distance(
            _wealth(on),
            _wealth(SugarscapeModel(n=200, seed=seed + 100, exchange=True, reproduction=True).run(40)),
        )
        assert mech > seed_noise            # the operator's effect exceeds seed noise
        assert mech > 0.5                   # and is substantial


def test_same_seed_same_config_is_perfectly_reproducible():
    a = SugarscapeModel(n=200, seed=7, exchange=True, reproduction=True, breeds=0.5,
                        herding=True, breed_mutation=True).run(30)
    b = SugarscapeModel(n=200, seed=7, exchange=True, reproduction=True, breeds=0.5,
                        herding=True, breed_mutation=True).run(30)
    assert distribution_distance(_wealth(a), _wealth(b)) == 0.0


# -- distribution_distance unit behavior ---------------------------------------------------------

def test_distribution_distance_basics():
    assert distribution_distance([1, 2, 3], [1, 2, 3]) == 0.0        # identical → 0
    assert distribution_distance([], []) == 0.0                      # both empty → 0
    assert distribution_distance([1, 1, 1], [10, 10, 10]) > 0.5      # far apart → large
