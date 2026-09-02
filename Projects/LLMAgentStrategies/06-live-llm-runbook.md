# Live-LLM Experiment Runbook — running the integration tiers with a REAL backend

**Project:** LLMAgentStrategies (baseAgent) · **Date:** 2026-09-02 · **Author:** Claude (Opus 4.8)
**Status:** REFERENCE — the procedure for the operator-OOB live runs (all integration experiments to
date used zero-spend stubs). **Do not run any step until the preconditions below are met.**

> ## ⚠️ Read first — this runbook SPENDS money and runs model-mediated agent decisions
> 1. **Egress is NOT confined by default.** `augment.augmented_goose_backend` defaults
>    `confine="auto", confine_egress="host"` — filesystem/read/NNP are confined, **egress is not**. A
>    fully egress-confined run needs `confine_egress="proxy"`, which requires a **root-applied netns**
>    that is **operator-OOB** (see `serve/deploy/confine-run.sh` and `augment/README.md` Layer C). Never
>    run a live tier believing egress is sandboxed unless you have stood up the proxy netns.
> 2. **S2 (policy) is `@security` CONDITIONAL PASS under I1–I9.** Those invariants are satisfied for the
>    stub-tested code; a LIVE S2 run additionally inherits the egress caveat above. Confirm the S2
>    decision row is in `references/security-decisions.log.csv` (`verdict` PASS-family,
>    `conditions_verified=yes`) before a live S2 run — append it with
>    `experiments/live/append-security-row.sh` (the log is sandbox-protected; needs your signing key).
> 3. **Budget caps are mandatory.** Every tier accepts a call budget — set it. Without it, a run scales
>    LLM calls with population (thousands of births) and with ticks.
> 4. **Live LLM is NOT deterministic.** The byte-identical parity/golden guarantees hold only on the
>    fail-closed rule path; a live backend makes runs non-reproducible. Report distributions, not single
>    numbers, and always apply the S4 validity gates.

## 1. Preconditions (all required)
- A provider configured for Goose: OpenRouter (`qwen/qwen3.8-flash`, per prior sessions) via
  `OPENROUTER_API_KEY`, or local Ollama on loopback (smallest egress surface, keyless).
- For any confined-egress claim: the root netns proxy stood up (OOB); otherwise state honestly that the
  run was fs/NNP-confined but egress-open.
- The full stub test suite green (`python3 -m pytest -q tests/test_sugarscape_llm_integration.py
  tests/test_sugarscape_policy_breed.py tests/test_validity_harness.py`).

## 2. Build the backend
```python
from augment import augmented_goose_backend
backend = augmented_goose_backend(
    confine="auto",
    confine_egress="proxy",          # REQUIRED for an egress-confined run (needs the OOB root netns);
                                     # "host" leaves egress OPEN — only for an explicitly-accepted run.
    provider_key_env="OPENROUTER_API_KEY",   # or a pinned base_env for local Ollama
)
```

## 3. Run each tier live (the kwargs are real; verify against models/sugarscape.py)
Each is fail-closed to the deterministic rule; each exposes an H4 "did it actually run?" check and a
population-level decision/fallback counter. **Set the budget.**

| Tier | Model kwargs (add to `SugarscapeModel(n=…, seed=…, exchange=True, reproduction=True, breeds="basic")`) | H4 check |
|------|------|------|
| S10 operator-rate controller | `operator_controller=backend, controller_period=10, llm_budget=<N>` | `controller_decisions > 0` |
| S3 born-child param one-shot | `param_controller=backend, param_controller_budget=<N>` | `assert model.param_controller_decisions > 0` |
| S1 directed mutation (llm arm) | `directed_mutation="llm", mutation_controller=backend, mutation_budget=<N>` | `directed_mut_decisions > 0` |
| S2 policy weight-proposal | `policy=True, policy_controller=backend, policy_budget=<N>` | `policy_proposal_decisions > 0` |

After each run, apply the **S4 validity harness** (`augment.validity`): (1) `assert_tier_ran(decided,
configured)` — did it run, not silently fall back; (2) `mechanism_report(...)` with `outcome_shift` vs a
same-seed rule control and a cross-seed noise floor — did it move the outcome beyond noise; (3) for S1,
the E8 **two-control** — the LLM arm must beat BOTH random (`directed_mutation="off"`) AND the elitist
control (`directed_mutation="elitist"`), else report INCONCLUSIVE.

## 4. E8 (S1) live completion
`experiments/dga_experiments.py`'s `e8_directed_mutation` establishes elitist ≠ random offline. To
complete the two-control claim live: run a third arm with `directed_mutation="llm",
mutation_controller=backend`, compute `distribution_distance` of the wealth distribution for each arm at
matched seeds, and feed (llm, random, elitist) fitness metrics to `augment.validity.two_control`. Report
SUPPORTED only if the llm arm beats both AND elitist ≠ random held.

## 5. Reporting discipline
- Record the provider/model, `confine_egress` posture, seeds, budgets, and total LLM calls (spend).
- Never present a live single-seed number as a result; use ≥6 seeds and report the distribution.
- Every LLM-tier claim carries its S4 `MechanismReport` verdict (necessary-not-sufficient) and the
  contamination caveat from `03` §5 (a scrambled-domain / two-control control is required for a
  discovery claim).

## 6. Not covered (still OOB / out of scope)
The root-netns proxy setup itself; the paper's 60k-period macro study; live reconciliation of the `[PORT]`
choices (mutation Eq. 4, γ direction) against the authors' reference repo.
