"""augment/validity.py — a model-agnostic MECHANISM-VALIDITY harness (integration strategy S4).

A reusable *falsification protocol* for any augmented (LLM / NN) decision tier layered on a
deterministic model. It packages the instruments that were previously scattered across the models
(the H4 "did it run?" detector, the fallback rate, the outcome-shift comparison, and the
contamination two-control bar) into one documented contract.

LAYERING (binding): this module imports NOTHING from `models/`. The whole `augment` package is the
substrate that models import (`models.*` → `augment.*`), never the reverse. The one comparison the
harness needs — a two-sample distribution distance — is INJECTED as a callable, so `augment` stays
free of any model dependency and no import cycle can form.

The three gates (a claim that "an LLM tier reproduced a result" must pass all three, in order):
  1. **RAN**   — the tier actually decided, not a silent fallback to the deterministic rule (H4).
  2. **MOVED** — it changed the outcome by more than same-config seed noise (necessary).
  3. **WHY**   — it moved the outcome *for the modeled reason*: it beats BOTH a random control AND a
                 strong non-LLM *informed* control (the contamination bar — surface-scrambling removes
                 recognition but not a generic optimizer's priors, so an "informed by understanding"
                 claim must out-perform a competent blind optimizer, not merely random variation).

Honest ceiling: passing all three is NECESSARY, NOT SUFFICIENT — it drives residual doubt to human
review, it does not prove a mechanism valid. Fail-closed doctrine: an unmet gate blocks the claim.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Optional, Sequence


# ---- Gate 1: RAN (generalized H4) ----------------------------------------------------------------
def assert_tier_ran(decided: int, configured: bool, *, tier: str = "augmented") -> None:
    """H4 detector, generalized over any tier. If the tier is CONFIGURED but produced ZERO decisions,
    the run silently fell back to the deterministic rule — raise, never hide (a green rule-model result
    must not be mistaken for a working augmented run)."""
    if configured and decided == 0:
        raise AssertionError(
            f"no {tier} decisions occurred though the tier is configured — it silently fell back to the "
            f"deterministic rule (check the injected backend / config). See adversarial H4."
        )


def fallback_share(decided: int, fell_back: int) -> float:
    """Share of tier decisions that fell back to the deterministic default (0.0 when none yet).

    NOTE: `fell_back` lumps together FREE budget-exhaustion rate-limits, BILLED backend errors, and
    genuine parse failures. When budget << decisions (populations far exceed the call budget) this is
    dominated by benign rate-limits and does NOT track genuine failure — use `genuine_failure_share`
    for a DEGRADED signal that ignores rate-limits."""
    total = decided + fell_back
    return (fell_back / total) if total else 0.0


def genuine_failure_share(*, strict_ok: int, clamped: int, parse_fail: int, backend_error: int) -> float:
    """Share of the calls that ACTUALLY REACHED the provider which then failed — i.e. billed-but-useless.

    Denominator is provider-reaching calls only (`strict_ok + clamped + parse_fail + backend_error`);
    FREE rate-limited fallbacks are excluded on purpose, because a budget cap declining to spend is not a
    failure of the tier. Returns 0.0 when no call reached the provider (that "did it run at all?" question
    is the H4 / RAN gate's job — see `assert_tier_ran` — not this metric's). This is the honest input to
    a DEGRADED flag: it flags calls that cost money and produced nothing usable, not benign under-spend."""
    reached = strict_ok + clamped + parse_fail + backend_error
    return ((parse_fail + backend_error) / reached) if reached else 0.0


# ---- Gate 2: MOVED (outcome shift beyond noise) -------------------------------------------------
def outcome_shift(a: Sequence[float], b: Sequence[float], distance: Callable) -> float:
    """Two-sample outcome distance between distributions `a` and `b`, via the INJECTED `distance`
    callable (e.g. `models.sugarscape_genetics.distribution_distance`). Kept as a one-line wrapper so
    callers name the concept, and so `augment` never imports the model that supplies the metric."""
    return distance(list(a), list(b))


def exceeds_noise(shift: Optional[float], noise_floor: Optional[float], *, margin: float = 0.0) -> bool:
    """Did the tier move the outcome by more than same-config seed-to-seed noise (+ optional margin)?
    Necessary, not sufficient — a tier can move an outcome for the wrong reason (see gate 3)."""
    return shift is not None and noise_floor is not None and shift > noise_floor + margin


# ---- Gate 3: WHY (the contamination two-control bar) --------------------------------------------
def two_control(treatment: float, random_control: float, informed_control: float,
                *, higher_is_better: bool = True) -> tuple[bool, bool]:
    """The contamination bar. Returns `(beats_random, beats_informed)`. An "informed by domain
    understanding" claim requires the LLM treatment to beat BOTH a random baseline AND a strong non-LLM
    *informed* optimizer — otherwise the LLM's advantage may be generic optimization (or retrieval),
    not modeled understanding. `informed_control` is `None`-guarded by the caller when it cannot be
    built (see the S1 discussion): pass `float('nan')` to mark it unavailable, which yields
    `beats_informed=False` (the claim is NOT met)."""
    def better(x: float, y: float) -> bool:
        if x != x or y != y:            # NaN (unavailable control) → not beaten
            return False
        return x > y if higher_is_better else x < y
    return better(treatment, random_control), better(treatment, informed_control)


# ---- The orchestrated report --------------------------------------------------------------------
@dataclass
class MechanismReport:
    """Structured verdict across the three gates. `verdict` is the first failing gate, or
    'SUPPORTED-necessary-not-sufficient' if all pass."""
    ran: bool
    moved: Optional[bool]
    beats_random: Optional[bool]
    beats_informed: Optional[bool]
    verdict: str
    detail: dict = field(default_factory=dict)


def mechanism_report(*, decided: int, configured: bool,
                     shift: Optional[float] = None, noise_floor: Optional[float] = None,
                     treatment: Optional[float] = None, random_control: Optional[float] = None,
                     informed_control: Optional[float] = None, higher_is_better: bool = True,
                     margin: float = 0.0, tier: str = "augmented") -> MechanismReport:
    """Run the three gates and return a `MechanismReport`. Gate 1 uses a boolean (does NOT raise here —
    the raising `assert_tier_ran` is for tests/CI); gates 2 and 3 are evaluated only when their inputs
    are supplied, so partial reports (e.g. "ran + moved, controls pending") are representable and
    honestly labelled — never silently upgraded to SUPPORTED."""
    ran = not (configured and decided == 0)
    detail = {"decided": decided, "configured": configured}
    if not ran:
        return MechanismReport(False, None, None, None, "FAIL-did-not-run (H4)", detail)

    moved = None
    if shift is not None and noise_floor is not None:
        moved = exceeds_noise(shift, noise_floor, margin=margin)
        detail.update(shift=shift, noise_floor=noise_floor)
        if not moved:
            return MechanismReport(True, False, None, None, "FAIL-no-change-beyond-noise", detail)

    beats_random = beats_informed = None
    if treatment is not None and random_control is not None and informed_control is not None:
        beats_random, beats_informed = two_control(
            treatment, random_control, informed_control, higher_is_better=higher_is_better)
        detail.update(treatment=treatment, random_control=random_control,
                      informed_control=informed_control)
        if not (beats_random and beats_informed):
            return MechanismReport(True, moved, beats_random, beats_informed,
                                   "FAIL-controls (contamination bar not cleared)", detail)

    if moved is None or beats_random is None:
        return MechanismReport(True, moved, beats_random, beats_informed,
                               "INCONCLUSIVE-necessary-gates-pending", detail)
    return MechanismReport(True, True, True, True,
                           "SUPPORTED-necessary-not-sufficient", detail)
