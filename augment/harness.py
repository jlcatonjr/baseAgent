"""augment/harness.py — the MINIMAL AGENT HARNESS: a placebo/control decision scaffold, shared by every
baseAgent ABM (Sugarscape single-good + exchange, Schelling, ZI-traders, Axtell firms).

The idea
--------
A model normally APPLIES its decision rule directly (the model moves the agent by Rule M, draws the
ZI price, picks the argmax-welfare firm, …). The minimal harness instead lets an agent that "uses a
harness" make that SAME decision *as an agent* — the rule is provided as scaffolding rather than applied
from outside. Because it is the model's own rule, a minimal-harness agent is **byte-identical** to a
no-harness agent: the harness changes only the *route* of the decision, never the decision. That placebo
property is the whole point — it is the informed CONTROL for the augmented (LLM) tier: swap the minimal
harness for an LLM/other harness later and the difference isolates the *reasoning*, with the agency
STRUCTURE (who decides, the heritable membership, the population share) held constant.

Contracts every model must honour
---------------------------------
* **Seam cardinality.** A harness seam is invoked EXACTLY ONCE per agent per tick and is the SOLE
  consumer of that decision's rng. A value the model READS a data-dependent number of times (e.g. a
  trade reservation re-quoted inside a market loop) is NOT a seam and must never be wrapped.
* **Off-sequence membership draws.** The per-agent `uses_harness` flag is drawn from a DEDICATED rng
  substream (e.g. `rng_substream(("harness", agent_id))`), never the model's main stream nor a genome
  stream. This is what makes minimal-harness-ON byte-identical to harness-OFF (the placebo): enabling
  the harness perturbs no other draw.
* **Master switch (three invariants).** When the agentic harness is not selected (`agentic_harness=
  False`): the probability is 0 (`validate_harness` refuses a non-zero slider), every `uses_harness` is
  False (`assign_uses_harness`/`inherit_uses_harness` return False with NO draw), and the flag can never
  be mutated to True (`inherit_uses_harness` never calls the mutator when off).
* **Math via tools — an agent NEVER performs arithmetic in the model itself (binding rule for EVERY
  harness, minimal or not).** Any mathematical calculation a decision requires — a welfare/utility
  function, a price, a marginal rate, a comparison over computed quantities — MUST be produced by a
  deterministic TOOL (an in-code function / script), and the harness hands the model only the tool's
  OUTPUTS to SELECT or DECIDE among; the model never computes them. The minimal harness satisfies this by
  construction: the rule IS code (e.g. `rule_m_choice`, `cobb_douglas_welfare`), so no arithmetic is ever
  delegated. A non-minimal (LLM) harness MUST expose the arithmetic as a tool and confine the model to
  choosing over pre-computed values — presenting raw operands and a formula and asking the model to
  compute is a contract violation. Empirical basis (2026-09-14 capability screen): low/mid-tier LLMs
  follow simple comparison / argmax rules reliably (~70-100% — single-good Rule-M; Axtell argmax over
  pre-computed welfare hit 100%) but collapse to ~chance (≈15-40% vs a 15% random baseline) on the
  Cobb-Douglas welfare rule, which needs fractional-exponent arithmetic. So the arithmetic lives in a
  tool; the model's job is selection, not calculation.

This module is dependency-light: only `models.sugarscape_genetics.mutate_boolean` for the heritable-flag
mutation (imported lazily so a plain model need not pull it). No harness *class* is defined — the minimal
harness is the single `minimal_decide` function; a parallel class hierarchy would duplicate the existing
`LLMSugarAgent`/`request_choice` agency axis (sprawl).
"""
from __future__ import annotations

from typing import Callable, TypeVar

T = TypeVar("T")


def minimal_decide(rule: Callable[[], T]) -> T:
    """The minimal (placebo) harness. `rule` is a zero-arg callable closed over the agent's scoped inputs
    and its own rng; the harness's decision IS `rule()`. Invoke it exactly once per agent per tick (seam
    cardinality) so it is the sole consumer of that decision's rng — then it is byte-identical to applying
    the rule directly. This is the seam a future non-minimal harness dispatch replaces on the
    harness-user branch.

    `rule` embodies the "math via tools" contract (see the module docstring): all arithmetic the decision
    needs is already computed inside this deterministic callable, so nothing is ever delegated to a model.
    A non-minimal harness replacing this branch must keep that property — hand the model pre-computed
    values to select among, never raw operands to calculate."""
    return rule()


def validate_harness(agentic_harness: bool, harness_prob: float) -> None:
    """Fail-closed master-switch validation. `harness_prob` must be a real in [0, 1]; and when the master
    switch is OFF the probability MUST be 0 (a non-zero slider with the switch off is a contradiction —
    raise rather than silently force, so the caller's intent is explicit)."""
    if isinstance(harness_prob, bool) or not isinstance(harness_prob, (int, float)):
        raise ValueError(f"harness_prob must be a float in [0, 1] (got {harness_prob!r}).")
    if not (0.0 <= float(harness_prob) <= 1.0):
        raise ValueError(f"harness_prob must be a float in [0, 1] (got {harness_prob!r}).")
    if not agentic_harness and float(harness_prob) != 0.0:
        raise ValueError(
            "agentic_harness=False requires harness_prob=0.0 — the master switch is off, so no agent may "
            "use a harness. Enable agentic_harness=True to set a non-zero probability."
        )


def assign_uses_harness(agentic_harness: bool, harness_prob: float, rng: object) -> bool:
    """Per-agent INITIAL harness membership. Off ⇒ False with NO draw (parity). On ⇒ a Bernoulli
    `rng.random() < harness_prob` from the caller's DEDICATED substream (off-sequence, so a minimal
    harness stays byte-identical to off)."""
    if not agentic_harness:
        return False
    return rng.random() < float(harness_prob)


def inherit_uses_harness(agentic_harness: bool, parent_uses: bool, rate: float, rng: object) -> bool:
    """HERITABLE-flag inheritance for reproduction models. Off ⇒ False with NO draw (the flag can never
    be mutated to True while the master switch is off). On ⇒ `mutate_boolean(parent_uses, rate, rng)` —
    the child inherits the parent's flag, flipped at its own mutation rate.

    The caller MUST pass a DEDICATED `("harness", child_aid)` substream, never the parent's main rng:
    drawing the mutation on the parent stream would shift the parent's birth-cell / future movement draws
    and break the placebo (minimal-harness-on must equal off)."""
    if not agentic_harness:
        return False
    from models.sugarscape_genetics import mutate_boolean  # lazy: plain model need not import
    return mutate_boolean(bool(parent_uses), rate, rng)


__all__ = ["minimal_decide", "validate_harness", "assign_uses_harness", "inherit_uses_harness"]
