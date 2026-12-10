# The Mechanism-Validity Protocol (Strategy S4)

**Project:** LLMAgentStrategies (baseAgent) · **Date:** 2026-09-02 · **Author:** Claude (Opus 4.8)
**Implements:** integration strategy **S4** from `03-harness-integration-strategies.md`.
**Code:** `augment/validity.py` (model-agnostic); tests `tests/test_validity_harness.py`.

## Why this exists

The ABM-LLM literature has no standard test that an "LLM tier reproduced the stylized fact" result is
not an artifact — a silent fallback to the rule, a change that is within seed noise, or a change made
*for the wrong reason* (a non-explanatory shortcut or retrieved prior). S4 packages this project's
scattered instruments (H4, fallback rate, `distribution_distance`, `compare_trade_backend_to_rule`)
into ONE documented, reusable falsification protocol so every downstream LLM-integration strategy
(S10, and later S3/S1) is judged by the same bar.

## The three gates (a claim must pass all three, in order)

1. **RAN (H4).** The tier actually decided — it did not silently fall back to the deterministic rule.
   `assert_tier_ran(decided, configured)` raises if `configured and decided == 0`. A green rule-model
   result must never be mistaken for a working augmented run.
2. **MOVED (necessary).** The tier changed the outcome by MORE than same-config seed-to-seed noise:
   `exceeds_noise(outcome_shift(a, b, distance), noise_floor)`. The `noise_floor` is the
   `distribution_distance` between two seeds of the *same* config. Moving the outcome is necessary but
   not sufficient — a tier can move an outcome for the wrong reason.
3. **WHY — the contamination two-control bar (necessary, not sufficient).** The tier moved the outcome
   *for the modeled reason*: it beats BOTH (a) a **random** control AND (b) a **strong non-LLM
   informed** control. Rationale: scrambling the domain removes *surface recognition* but not a
   generic optimizer's *priors*, so an "informed by domain understanding" claim must out-perform a
   competent blind optimizer, not merely random variation. `two_control(treatment, random, informed)`
   returns `(beats_random, beats_informed)`; an unavailable informed control (passed as `NaN`) yields
   `beats_informed=False` — the claim is **not** met, never silently upgraded.

`mechanism_report(...)` runs the gates in order and returns a `MechanismReport` whose `verdict` is the
first failing gate, `INCONCLUSIVE-…` when later gates' inputs are absent, or
`SUPPORTED-necessary-not-sufficient` only when all pass.

## Binding doctrine

- **Necessary, not sufficient.** Passing all three does NOT prove a mechanism valid; it drives residual
  doubt to human/domain review. Fail-closed: an unmet gate blocks the claim.
- **The second control is the hard one.** Most LLM-in-ABM work reports only "beats random / beats the
  rule." The informed control (gate 3b) is what separates *understanding* from *generic optimization*;
  where it cannot be built the honest report is INCONCLUSIVE until a proxy is designed. (S1 resolved this
  with an **elitist** informed control — nudging toward the `n_children`-fittest agent's θ; see doc 05.
  Its E8 experiment first checks elitist ≠ random, so a "beats both" result is never hollow.)
- **Layering.** `augment/validity.py` imports nothing from `models/`; the distance metric is injected as
  a callable, so the generic harness never couples to a specific model and no import cycle can form. The
  models' own H4 detectors (`assert_llm_ran`, `assert_trade_backend_ran`) delegate to this single source.

## Per-model note — the ZI-trader market (reconciliation R3)

For the ZI-trader market these bindings are fixed (see `docs/reconciliation/R3-validity-report.md`):
- **Discriminating metric = price convergence, not efficiency.** ZI-C is already ~99% allocatively
  efficient (Gode–Sunder), so efficiency has no headroom. The WHY gate compares **Smith's convergence
  coefficient α (lower-is-better) / RMSD-from-CE** — so a ZI-model adapter must call `two_control` /
  `mechanism_report` with **`higher_is_better=False`**.
- **Informed control (gate 3b) = a non-LLM adaptive trader (Gjerstad–Dickhaut / ZIP), still OWED.** ZI-C is
  the *random* control (gate 3a), which the code already fails closed to; it is NOT the informed control.
  The informed control must first pass a hollow-check (converges better than ZI-C on α, multi-seed).
- **AgenticCapital's carrying-capacity ceiling is a calibration NULL reported BESIDE the S4 verdict, not a
  gate input.** `mechanism_report`'s verdict has no slot for "population ≤ bound"; the ceiling and
  conservation checks live as pytest calibration drills (`tests/test_zi_traders_calibration.py`), whose
  results a ZI-model validity adapter surfaces alongside the `MechanismReport`. The generic harness core is
  unchanged. The **silent-cartel signature** is a qualitative WHY-gate flag (population systematically below
  the ceiling with high per-capita profit), reported for human review — never a `two_control` scalar.

## Usage sketch

```python
from augment import validity as V
from models.sugarscape_genetics import distribution_distance
V.assert_tier_ran(model.trade_backend_decisions, model._trade_manager is not None, tier="trade")
report = V.mechanism_report(
    decided=model.trade_backend_decisions, configured=True,
    shift=V.outcome_shift(treatment_wealth, rule_wealth, distribution_distance),
    noise_floor=V.outcome_shift(rule_seed_a, rule_seed_b, distribution_distance),
    treatment=treatment_metric, random_control=random_metric, informed_control=informed_metric,
)
```
