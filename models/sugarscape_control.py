"""models/sugarscape_control.py — the adaptive operator-rate controller (integration strategy S10).

A population-level meta-controller: once per window, an injected backend reads ABSTRACT population
signals (size, capital trend, genome diversity, recent activity) and adjusts the genetic algorithm's
mutation-*intensity* scale for the next window. It steers the search; it never sees or touches an
individual agent's action, and it never reads Sugarscape surface detail — the signal is deliberately
domain-abstract (diversity/convergence scalars), which is why S10 is the lowest-contamination LLM-in-GA
strategy (the signal scrambles cleanly).

The call goes through the SAME mediated, fail-closed seam as every other augmented decision
(`augment.llm_choice.request_value` over a model-owned `ModelAccess`); any failure degrades to leaving
the scale unchanged. `r_scale` multiplies the mutation DRAW MAGNITUDE only — never the stored heritable
`mut_rate` — so the controller modulates the current generation's exploration without corrupting the
genome, and `r_scale == 1.0` is an exact identity (parity when the controller is off).
"""
from __future__ import annotations

R_SCALE_MIN = 0.1
R_SCALE_MAX = 5.0
_STEPS = 5          # controller answers an integer index in [-_STEPS, _STEPS]
_STEP = 0.1        # each step adjusts the mutation-intensity scale by ~10% (multiplicative)


def encode_population_signal(population: int, capital_delta: float, genome_diversity: float,
                             recent_births: int) -> str:
    """Build the abstract signal prompt. Deliberately domain-free: no sugar/spice/price/landscape terms,
    only search-state scalars (population, capital trend, genome dispersion, activity). This is what lets
    the S10 experiment scramble cleanly — the LLM cannot recognize "Sugarscape" from these."""
    trend = "rising" if capital_delta > 0 else ("falling" if capital_delta < 0 else "flat")
    return (
        "You tune the exploration intensity of a population search. Reply with an integer in "
        f"[-{_STEPS}, {_STEPS}]: negative shrinks exploration, positive widens it "
        f"(each step ~{int(_STEP*100)}%). Signals: population={population}, "
        f"capital_trend={trend}({capital_delta:+.3g}), genome_diversity={genome_diversity:.4g}, "
        f"recent_activity={recent_births}."
    )


def decide_birth_adjustment(model_cap, context: str, lo: int, hi: int,
                            recorder=None) -> tuple[int, str, str]:
    """Shared MODEL-OWNED birth-time one-shot (reused by S3 param-controller, the S1 'llm' directed-
    mutation arm, and S2's weight proposal). Ask the backend for ONE bounded integer in [lo, hi] via the
    fail-closed `request_value` seam; returns `(value, decided_by, reason)`, value 0 (no adjustment) on
    any refusal/parse-failure/exception. `reason` distinguishes a strict `"ok"` accept from a `"clamped"`
    one and names the fallback class (rate-limited/backend-unavailable/parse) for the audit trail.
    `recorder` (optional) is an observability side-channel that cannot affect the decision. The MODEL
    holds the cap and applies the result — the child never holds a capability (POLA)."""
    from augment.llm_choice import request_value  # lazy: rule path never pulls augment
    ch = request_value(model_cap, lo, hi, default=lambda: 0, context=context, clamp=True, recorder=recorder)
    return ch.value, ch.decided_by, ch.reason


def decide_operator_scale(model_cap, signal_ctx: str, current_scale: float,
                          recorder=None) -> tuple[float, str, str]:
    """Ask the backend (via the mediated `request_value` seam) for a bounded adjustment to the mutation
    scale, apply it multiplicatively, and clamp to [R_SCALE_MIN, R_SCALE_MAX]. Fail-closed: any refusal /
    parse failure returns index 0 → the scale is UNCHANGED. Returns `(new_scale, decided_by, reason)`
    where `decided_by ∈ {"llm","default"}` (population-level H4 marker) and `reason` carries the accept/
    fallback class for the audit trail. `recorder` (optional) cannot affect the decision."""
    from augment.llm_choice import request_value  # lazy: rule path never pulls augment
    choice = request_value(model_cap, -_STEPS, _STEPS, default=lambda: 0, context=signal_ctx,
                           clamp=True, recorder=recorder)
    new_scale = current_scale * (1.0 + _STEP * choice.value)
    new_scale = max(R_SCALE_MIN, min(R_SCALE_MAX, new_scale))
    return new_scale, choice.decided_by, choice.reason
