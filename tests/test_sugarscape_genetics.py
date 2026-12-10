"""Acceptance gates for the Sugarscape DISTRIBUTED-GA tier (models/sugarscape.py, Stage C1).

Following Johnson, Caton, Miljkovic & Rayamajhee, *The Market Algorithm as Distributed Genetic
Algorithm*, the exchange tier's `TwoGoodSugarAgent` (Cobb-Douglas / MRS) is the paper's OPTIMIZER
breed; this tier adds the genetic-algorithm loop — the reproduction ratio `theta` (the lone heritable
Optimizer trait), a per-agent non-inherited mutation rate `r`, asexual wealth-triggered reproduction,
mutation on inheritance, and selection via market exit. Crossover (= herding) is Stage C2.

Proves: (a) `reproduction=False` is byte-identical to the exchange-only path (parity firewall);
(b) determinism (seeded runs identical in population AND genome); (c) goods conservation at birth
(a child is parent-debited, never created from nothing); (d) the population can GROW; (e) reproduction
preconditions are enforced by the MODEL (both goods strictly > criteria, empty neighbour required);
(f) POLA — a born child holds only its scoped `ResourceView` + rng, never field/grid/model/trade-cap;
(g) mutation is symmetric-in-log, bounded, and gated by `r`; (h) misconfig guards fail closed;
(i) inheritance derives the child's `theta` from the parent's `theta` only.
"""
from __future__ import annotations

import sys
import pathlib
import random

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from baseagent import CapabilityError
from baseagent.model import RNGStream
from models.sugarscape import (
    SugarscapeModel, TwoGoodSugarAgent,
    mutate_continuous, draw_mut_rate, draw_theta, inherit_theta,
)
from models import sugarscape_genetics as _G

SEED = 42


def _rng(seed=0):
    return RNGStream(random.Random(seed))


# -- (a) parity firewall: reproduction=False is the untouched exchange path -----------------------

def test_reproduction_off_is_byte_identical_to_exchange_only():
    a = SugarscapeModel(n=200, seed=SEED, exchange=True).run(30)
    b = SugarscapeModel(n=200, seed=SEED, exchange=True, reproduction=False).run(30)
    assert a.data("population") == b.data("population")
    assert a.data("total_sugar") == b.data("total_sugar")
    assert a.data("total_spice") == b.data("total_spice")
    # off-path agents carry an inert genome and register no GA collectors
    assert b.agents[0].theta == 0.0 and b.agents[0].mut_rate == 0.0
    assert "births" not in b._collectors and "mean_theta" not in b._collectors


def test_reproduction_off_does_not_perturb_the_rng_order():
    # constructing WITH reproduction=False must draw no extra model-rng numbers vs plain exchange
    a = SugarscapeModel(n=150, seed=3, exchange=True)
    b = SugarscapeModel(n=150, seed=3, exchange=True, reproduction=False)
    assert [ag.good for ag in a.agents] == [ag.good for ag in b.agents]


# -- (b) determinism: seeded runs identical in population AND genome ------------------------------

def test_determinism_population_and_genome():
    r1 = SugarscapeModel(n=200, seed=SEED, exchange=True, reproduction=True).run(40)
    r2 = SugarscapeModel(n=200, seed=SEED, exchange=True, reproduction=True).run(40)
    assert r1.data("population") == r2.data("population")
    assert r1.births == r2.births
    assert [round(a.theta, 9) for a in r1.agents] == [round(a.theta, 9) for a in r2.agents]
    assert [a.good for a in r1.agents] == [a.good for a in r2.agents]


# -- (c) goods conservation at birth: parent-debited, nothing created -----------------------------

def test_birth_conserves_goods_parent_is_debited():
    # A one-parent, guaranteed-fertile setup: check the invariant across a full run by conservation of
    # (total goods held) == (total harvested - total metabolized). Simpler direct check: intercept a
    # single reproduction and assert the child's holdings equal exactly what the parent lost.
    m = SugarscapeModel(n=200, seed=SEED, exchange=True, reproduction=True)
    # Force a deterministic single birth by hand-driving _reproduce on a crafted fertile parent.
    parent = m.agents[0]
    parent.theta = 1.0
    parent.init_endow = {"sugar": 4, "spice": 4.0}
    parent.good = {"sugar": 100, "spice": 100.0}      # far above criteria (4,4) → fertile
    parent.sugar = parent.good["sugar"]
    before = dict(parent.good)
    n_before = len(m.agents)
    m._reproduce()
    assert len(m.agents) == n_before + 1              # exactly one child (only one fertile agent)
    child = m.agents[-1]
    for g in ("sugar", "spice"):
        lost = before[g] - parent.good[g]
        assert child.good[g] == pytest.approx(lost)   # child got EXACTLY what parent lost (conserved)
    # child gets half of each criterion (crit = theta*init_endow = 4); sugar integer
    assert child.good["sugar"] == 2 and child.good["spice"] == pytest.approx(2.0)
    assert child.init_endow == {"sugar": 2, "spice": 2.0}   # ε_child == amount received
    assert parent.n_children == 1                            # parent's reproductive-fitness counter


# -- (d) the population can grow ------------------------------------------------------------------

def test_population_can_grow():
    r = SugarscapeModel(n=200, seed=SEED, exchange=True, reproduction=True).run(40)
    assert max(r.data("population")) > r.data("population")[0]
    assert r.births > 0
    assert r.data("capital")[-1] == len(r.agents)
    assert r.data("capital") == r.data("population")     # capital is the GA-framing alias of population
    assert r.data("mean_children")[-1] >= 0.0            # reproductive-fitness telemetry is populated


# -- (e) reproduction preconditions enforced by the MODEL -----------------------------------------

def test_infertile_agent_never_reproduces():
    m = SugarscapeModel(n=200, seed=SEED, exchange=True, reproduction=True)
    for a in m.agents:
        a.good = {"sugar": 0, "spice": 0.0}           # below any positive criterion
        a.sugar = 0
    n = len(m.agents)
    m._reproduce()
    assert len(m.agents) == n                         # nobody fertile → no births


def test_no_empty_neighbour_blocks_birth():
    m = SugarscapeModel(n=200, seed=SEED, exchange=True, reproduction=True)
    parent = m.agents[0]
    parent.theta, parent.init_endow = 1.0, {"sugar": 1, "spice": 1.0}
    parent.good = {"sugar": 100, "spice": 100.0}
    parent.sugar = 100
    here = m.grid.position_of(parent)
    # occupy every von-Neumann neighbour cell so there is no room for a child
    fillers = [a for a in m.agents if a is not parent]
    for cell, filler in zip(m.grid.neighbourhood(here, radius=1, moore=False), fillers):
        if m.grid.occupant(cell) is None:
            m.grid.move(filler, cell)
    n = len(m.agents)
    m._reproduce()
    # parent had room only if some neighbour cell stayed empty; assert births consistent with room
    empties = [c for c in m.grid.neighbourhood(here, radius=1, moore=False)
               if m.grid.occupant(c) is None]
    if not empties:
        assert len(m.agents) == n


def test_threshold_is_strict_greater_than():
    # exactly-at-criteria must NOT reproduce (paper p.13 uses strict >)
    m = SugarscapeModel(n=200, seed=SEED, exchange=True, reproduction=True)
    a = m.agents[0]
    a.theta, a.init_endow = 2.0, {"sugar": 3, "spice": 3.0}
    a.good = {"sugar": 6, "spice": 6.0}               # == criteria (2*3), not strictly greater
    a.sugar = 6
    assert a.can_reproduce() is False
    a.good = {"sugar": 7, "spice": 6.5}
    assert a.can_reproduce() is True


# -- (f) POLA: a born child holds only its scoped ResourceView + rng ------------------------------

def test_born_child_endowment_is_scoped():
    m = SugarscapeModel(n=200, seed=SEED, exchange=True, reproduction=True).run(15)
    assert m.births > 0
    # any agent with an id >= initial n is a born child
    children = [a for a in m.agents if a.aid >= 200]
    assert children, "expected at least one born child in the population"
    child = children[0]
    assert set(child.endowment.names()) == {"resource", "rng"}
    for missing in ("model", "field", "grid"):
        with pytest.raises(CapabilityError):
            child.cap(missing)
    assert isinstance(child, TwoGoodSugarAgent)


# -- (g) mutation operator: symmetric-in-log, bounded, gated by r ---------------------------------

def test_mutate_continuous_is_a_noop_when_rate_zero():
    assert mutate_continuous(3.14, 0.0, _rng(1)) == 3.14


def test_mutate_continuous_is_bounded_and_reciprocal():
    # with r=1.0 mutation always fires and multiplies/divides by (1+r)=2
    ups = downs = 0
    for s in range(400):
        out = mutate_continuous(10.0, 1.0, _rng(s))
        assert out in (20.0, 5.0)                     # exactly *2 or /2 — symmetric in log
        ups += out == 20.0
        downs += out == 5.0
    assert ups > 0 and downs > 0                      # both directions occur


def test_mutation_fires_at_approximately_rate_r():
    r, fires, N = 0.3, 0, 5000
    for s in range(N):
        if mutate_continuous(10.0, r, _rng(s)) != 10.0:
            fires += 1
    assert 0.25 < fires / N < 0.35                    # ~r


def test_draws_are_in_documented_ranges():
    for s in range(200):
        assert 0.02 <= draw_mut_rate(_rng(s)) <= 0.5
        assert 1.25 <= draw_theta(_rng(s)) <= 5.0


# -- (h) misconfig guards fail closed ------------------------------------------------------------

def test_reproduction_requires_exchange():
    with pytest.raises(ValueError):
        SugarscapeModel(n=10, seed=1, reproduction=True)


def test_reproduction_requires_rule_decisions():
    with pytest.raises(ValueError):
        SugarscapeModel(n=10, seed=1, exchange=True, reproduction=True, decisions="nn")


# -- (i) inheritance derives the child's theta from the parent's theta only -----------------------

def test_inherit_theta_derives_from_parent_only():
    # zero child mutation rate → child inherits parent theta EXACTLY
    assert inherit_theta(2.5, 0.0, _rng(1)) == 2.5
    # with mutation, the child theta is a bounded multiplicative step off the parent (never unrelated)
    for s in range(200):
        child = inherit_theta(2.5, 0.4, _rng(s))
        assert child in (pytest.approx(2.5), pytest.approx(2.5 * 1.4), pytest.approx(2.5 / 1.4))


def test_policy_operators_are_pure_and_bounded():
    # S2 bounded-DSL operators (score_candidate / mutate_weight / draw_weights).
    assert _G.score_candidate([1.0, 2.0, -1.0], 3, 4, 5) == pytest.approx(1*3 + 2*4 - 1*5)
    for s in range(200):
        w = _G.draw_weights(_rng(s))
        assert len(w) == len(_G.POLICY_FEATURES) and all(-1.0 <= x <= 1.0 for x in w)
    # signed mutation: rate 0 is a no-op; rate 1 always steps by +/- step; clamped to the bound
    assert _G.mutate_weight(0.5, 0.0, _rng(1)) == 0.5
    for s in range(200):
        out = _G.mutate_weight(0.0, 1.0, _rng(s), step=0.3)
        assert out in (pytest.approx(0.3), pytest.approx(-0.3))
        assert -_G.WEIGHT_BOUND <= out <= _G.WEIGHT_BOUND
    assert _G.mutate_weight(_G.WEIGHT_BOUND, 1.0, _rng(0)) <= _G.WEIGHT_BOUND   # clamp holds


def test_optimizer_child_mut_rate_is_not_inherited():
    # a born child's mut_rate is a fresh draw in [0.02, 0.5], independent of the parent's value
    m = SugarscapeModel(n=200, seed=SEED, exchange=True, reproduction=True).run(15)
    children = [a for a in m.agents if a.aid >= 200]
    assert children
    for c in children:
        assert 0.02 <= c.mut_rate <= 0.5
