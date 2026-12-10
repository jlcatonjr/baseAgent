"""Acceptance gates for the MINIMAL AGENT HARNESS on Sugarscape (single-good + exchange).

The minimal harness lets an agent make the model's OWN decision *as an agent* (via
`augment.harness.minimal_decide`) — same rule, so it must be a PLACEBO: byte-identical to no harness.
Proves: (a) the placebo/parity property across single-good, exchange, and the canonical DGA config;
(b) the master-switch invariant — off ⇒ prob must be 0, every flag False, never inheritable True;
(c) the slider sets the initial share; (d) heritability — the flag drifts under reproduction and is
clamped when off; (e) telemetry (`harness_share`, `harness_decisions`); (f) POLA — the harness adds no
capability to an agent's endowment.
"""
from __future__ import annotations

import sys
import pathlib

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from models.sugarscape import SugarscapeModel

SEED = 42


def _fingerprint(m):
    """A trajectory fingerprint sensitive to any behavioural divergence."""
    return (m.data("population"),
            [round(float(getattr(a, "sugar", 0)), 9) for a in m.agents],
            [round(float(getattr(a, "good", {}).get("spice", 0)) if hasattr(a, "good") else 0.0, 9)
             for a in m.agents])


# -- (a) placebo: minimal harness ON (prob=1.0) is BYTE-IDENTICAL to OFF ---------------------------

@pytest.mark.parametrize("cfg", [
    dict(n=200),                                                            # single-good
    dict(n=200, exchange=True),                                             # exchange (no reproduction)
    dict(n=200, exchange=True, reproduction=True),                          # reproduction-Optimizer
    dict(n=200, exchange=True, reproduction=True, breeds="basic", herding=True),  # canonical DGA
])
def test_minimal_harness_on_is_byte_identical_to_off(cfg):
    off = SugarscapeModel(seed=SEED, **cfg).run(40)
    on = SugarscapeModel(seed=SEED, agentic_harness=True, harness_prob=1.0, **cfg).run(40)
    assert _fingerprint(off) == _fingerprint(on), "minimal harness must be a placebo (byte-identical)"


def test_partial_harness_share_is_also_a_placebo():
    """Even a MIX of harness and non-harness agents is byte-identical — the flag is behaviourally inert
    for the minimal harness, and its assignment draw is off the main rng."""
    off = SugarscapeModel(seed=7, n=200, exchange=True, reproduction=True).run(40)
    on = SugarscapeModel(seed=7, n=200, exchange=True, reproduction=True,
                         agentic_harness=True, harness_prob=0.5).run(40)
    assert _fingerprint(off) == _fingerprint(on)


# -- (b) master-switch invariant ------------------------------------------------------------------

def test_switch_off_rejects_a_nonzero_probability():
    with pytest.raises(ValueError):
        SugarscapeModel(n=5, harness_prob=0.5)                 # switch off but prob>0 is a contradiction
    with pytest.raises(ValueError):
        SugarscapeModel(n=5, exchange=True, harness_prob=0.01)
    # invalid probabilities are rejected even with the switch on
    with pytest.raises(ValueError):
        SugarscapeModel(n=5, agentic_harness=True, harness_prob=1.5)
    with pytest.raises(ValueError):
        SugarscapeModel(n=5, agentic_harness=True, harness_prob=-0.1)


def test_switch_off_means_every_flag_false_and_no_draw():
    m = SugarscapeModel(n=100, seed=1, exchange=True, reproduction=True).run(30)
    assert all(a.uses_harness is False for a in m.agents), "switch off ⇒ no agent uses a harness"
    assert m.harness_decisions == 0
    assert "harness_share" not in m._collectors, "no harness telemetry registered when the switch is off"


def test_switch_off_is_never_mutated_to_true_over_reproduction():
    """A long reproduction run with the switch off must NEVER produce a uses_harness=True child."""
    m = SugarscapeModel(n=150, seed=3, exchange=True, reproduction=True, breeds="basic",
                        herding=True).run(60)
    assert m.births > 0, "the run must actually reproduce for this to be meaningful"
    assert not any(a.uses_harness for a in m.agents)


# -- (c) slider: harness_prob sets the initial share ----------------------------------------------

def test_harness_prob_sets_the_initial_population_share():
    for prob in (0.0, 0.25, 0.75, 1.0):
        m = SugarscapeModel(n=1000, seed=SEED, exchange=True, agentic_harness=True, harness_prob=prob)
        share = sum(1 for a in m.agents if a.uses_harness) / len(m.agents)
        assert abs(share - prob) < 0.06, f"initial harness share {share:.3f} far from prob {prob}"


# -- (d) heritability: the flag drifts under reproduction -----------------------------------------

def test_harness_flag_is_heritable_children_can_carry_it():
    m = SugarscapeModel(n=200, seed=1, exchange=True, reproduction=True,
                        agentic_harness=True, harness_prob=0.5).run(40)
    assert m.births > 0
    # Some agents in the final population have aid >= initial n (i.e. are born children) and carry the flag.
    born_with_flag = [a for a in m.agents if a.aid >= 200 and a.uses_harness]
    born_without = [a for a in m.agents if a.aid >= 200 and not a.uses_harness]
    assert born_with_flag and born_without, "the heritable flag should appear in BOTH states among children"


def test_all_harness_never_fully_fixes_due_to_mutation():
    """Starting all-harness (prob=1.0) under reproduction, mutation flips some children off, so the share
    falls below 1.0 — evidence the flag genuinely mutates (heritable, not a constant)."""
    m = SugarscapeModel(n=200, seed=1, exchange=True, reproduction=True, breeds="basic",
                        agentic_harness=True, harness_prob=1.0).run(50)
    assert m.data("harness_share")[-1] < 1.0


# -- (e) telemetry --------------------------------------------------------------------------------

def test_harness_telemetry_tracks_share_and_decisions():
    m = SugarscapeModel(n=300, seed=SEED, exchange=True, agentic_harness=True, harness_prob=1.0).run(20)
    assert m.data("harness_share")[-1] == pytest.approx(1.0)
    assert m.harness_decisions > 0, "harness agents' activations are tallied"


# -- (f) POLA: the harness adds NO capability to an agent's endowment ------------------------------

def test_harness_agent_endowment_is_unchanged():
    """The minimal harness is a per-agent flag + a shared function — it grants no new capability, so a
    harness agent's endowment is exactly a plain agent's."""
    m = SugarscapeModel(n=20, seed=1, exchange=True, agentic_harness=True, harness_prob=1.0)
    a = m.agents[0]
    assert a.uses_harness is True
    assert a.endowment.names() == ("resource", "rng"), "harness adds no capability (not a ModelAccess)"


if __name__ == "__main__":
    import subprocess
    raise SystemExit(subprocess.call(["python3", "-m", "pytest", __file__, "-q"]))
