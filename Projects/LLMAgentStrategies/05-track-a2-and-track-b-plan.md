# Track A.2 (S3, S1) and Track B (S2) — Gated Follow-Up Plan

**Project:** LLMAgentStrategies (baseAgent) · **Date:** 2026-09-02 · **Author:** Claude (Opus 4.8)
**Status:** IMPLEMENTED (2026-09-02). Track A.1 (S4 + S10) shipped earlier; **S3, S1, and S2 are now
built and merged** (commits 60f08a4, 27b8521, 88f5b1e). This document is retained as the design of
record; the sections below describe what was built (with the corrected designs the audits required).
**Why these are separate from A.1:** the plan audits (adversarial + conflict-auditor + code-hygiene)
established that S3 and S1 relax a POLA invariant and/or have an unresolved falsification design, so they
must not be batched with the clean methods contribution. Each below is a distinct, gated increment.

---

## Track A.2 — S3: amortized meta-controller (corrected design)

**Goal.** An injected backend sets a *born child's* heritable parameters (θ band, γ, δ) once at birth,
fail-closed to normal inheritance+mutation — amortizing LLM cost across a whole life and yielding a
cost/fidelity frontier.

**Corrected design (from the audits — binding):**
- **No persisted child capability.** A born child must NOT hold a `ModelAccess` — `decide_markup` gates
  on `"model" in endowment.names()`, so a persisted cap silently re-enters the per-tick trade backend
  path (capability leakage). Instead the param call is a **MODEL-MEDIATED ONE-SHOT in `_reproduce`**
  through a MODEL-OWNED manager (the model already legitimately calls backends), reusing the S10 pattern
  (`self._param_mgr` / `self._param_cap`). The child gets no cap.
- **No POLA-guard relaxation.** Use a separate `param_controller=` param; keep `decisions="rule"`, so
  the reproduction-requires-rule guard is untouched and no privileged change is needed. (If a design
  ever *does* require relaxing that guard, it is a C-3/C-5 privileged change → route through `@security`
  before execution.)
- **Absolute run-level call budget.** Births reach thousands; cap total param-controller calls with a
  model-level budget (not "≤ births") and bound manager state growth (a single reused cap, not one per
  child id).
- **Determinism/parity.** `param_controller=None` ⇒ no call, no grant, byte-identical. Any
  param-controller-ON run breaks the byte-identical parity firewall (documented); the *fallback* path
  must consume ZERO parent-rng draws so it stays identical to today's `make_child`.
- **Telemetry/validity.** `param_controller_decisions`/`_fallbacks` (population-level H4 marker);
  validated with the S4 harness.

**Tests.** Stub backend sets a known child param; determinism of the fallback; parity when off; budget
enforced; child holds no `model` cap (POLA); one integration file (extend
`tests/test_sugarscape_llm_integration.py`).

## Track A.2 — S1: LLM directed mutation (blocked on a falsification-design decision)

**Goal.** At reproduction the backend proposes a bounded offspring perturbation via the mutation seam,
fail-closed to `mutate_continuous` — testing whether *informed* variation beats *blind* variation under
market selection (the flagship DGA-economics question).

**Blocker (from the audit — must resolve BEFORE implementation):** the S4 contamination bar needs a
**second, non-LLM *informed* control**, but fitness here is emergent (survival/reproduction over many
ticks) — there is no queryable objective at the mutation seam for a gradient-free hill-climb to optimize.
**RESOLVED (2026-09-02):** the informed control is an **elitist** operator — nudge the child's inherited
`theta` toward the `theta` of the living agent with the most **living children** (`n_children`, realized
reproductive success — a *causal* fitness signal for a reproduction-ratio trait, unlike wealth, which is
an age/luck-confounded stock; per the adversarial audit). Deterministic tie-break (lowest `aid`);
degenerate cases (no reproducers yet, self-is-fittest) are a no-op. The claim is honestly reframed:
"LLM adds value **beyond imitating the most reproductively successful agent**", not "by full economic
understanding". BINDING: the S1 experiment must first show **elitist ≠ random** (a mechanism-sensitivity
check) — if the elitist baseline collapses to random (early die-off / ties), a "beats both" result is
hollow and must be reported INCONCLUSIVE, never SUPPORTED. The mechanism reuses the S3 one-shot seam
(model-mediated, no child cap) + `mutate_continuous` fallback.

**Tests.** Stub proposes a known step; determinism; fail-closed; parity off; the two-control scaffold
runs under S4 and reports honestly (SUPPORTED only if both controls are beaten).

## Sequencing for A.2
S3 first (it builds the model-owned one-shot birth-call seam S1 reuses); then S1 once its
falsification-design decision is recorded. Each: Rule-9 plan → adversarial/conflict/hygiene audit →
implement → tests under S4 → close-out → commit.

---

## Track B — S2: GA-evolved LLM movement *policies* (bounded-DSL, `@security`-CLEARED)

**Goal & lane.** An *agentic-harness* contribution (a different lane from the DGA economics of A.1/A.2):
an evolving population of agents whose heritable genome is a small **weight vector** defining a linear
movement policy the LLM may propose/edit at birth; the market GA reproduces/mutates the weights and
selects by survival.

**REFRAMED (2026-09-02, per @security I9 + adversarial): NOT self-modifying code.** The earlier
"arbitrary LLM-authored code / sandboxed evaluator" framing is **retired and must not be implemented** —
it would build exactly the execution surface the safe design avoids. The binding representation is a
**bounded decision DSL**: the genome is a fixed-arity weight vector over a SAFE feature set of each legal
candidate (`sugar`, `spice`, `distance` — strictly richer than the scalar `γ`, which is what makes S2
non-redundant with the Basic breed); the decision is `argmax` of the weighted sum over the SAME
candidates `ResourceView.look()` exposes. This is a *linear action-policy with evolved weights*, honest
about being the same *kind* as γ/MRS evolution but multi-dimensional and per-move — not a "program".

**Design skeleton (bounded-DSL, cleared under invariants I1–I9):**
- **Weight genome.** New `PolicyTwoGoodAgent` (sibling class, in-file); a fixed-arity weight vector; a
  pure `models/sugarscape_genetics.py` scorer (arithmetic argmax over the scoped candidates) and
  per-weight `mutate_continuous`. NO `exec`/`eval`/`getattr`-by-genome (I1); argmax over legal
  candidates only (I2); bounded weights, safe features, never model params/other agents (I3).
- **LLM role = birth-time weight proposal only**, via the shared model-owned one-shot seam (S3),
  fail-closed to inherited+mutated weights (I4); the child holds NO capability (I5); per tick the move is
  pure arithmetic over the child's own weights (no backend, no cap). Selection stays objective market
  survival (I6). Any new multi-weight parser keeps the `augment/llm_choice` discipline + a ReDoS test
  (I7). S2-off ⇒ byte-identical (I8).
- **Validation.** Held-out landscape generalization; the S4 harness for the LLM-tier claims.

**Gating (binding).** S2 is a privileged capability surface: `@security` reviewed the bounded-DSL design
and gave **CONDITIONAL PASS** (2026-09-02) under invariants I1–I9. The decisions-log row for
`references/security-decisions.log.csv` is PENDING an operator append (the file is sandbox-protected —
the row text is in `tmp/by-week/2026-W36/dga-track-a2-and-b.plan.md`). No confinement harness is needed
for the stub-tested, no-exec path (nothing executes); live LLM runs remain operator-OOB. The merged
implementation satisfies I1–I9, evidenced by `tests/test_sugarscape_policy_breed.py` (incl. a malicious-
input/ReDoS-shape fail-closed test for I7); `conditions_verified` moves to `yes` on the operator's log
append (via `experiments/live/append-security-row.sh`, which gates that attestation on the I1–I9 test
being green), with `verdict` recorded as `CONDITIONAL PASS`.

**Built (not "picked up later"):** `PolicyTwoGoodAgent` in `models/sugarscape_agents.py` (re-exported
from `models.sugarscape`) (bounded weight-vector
movement policy — NO program-genome/sandbox evaluator; that framing is retired per I9), operators in
`models/sugarscape_genetics.py`, held-out-generalization test in `tests/test_sugarscape_policy_breed.py`.

---

## Cross-cutting (carried from `03` §5)
Contamination two-control bar (S4) applies to S1/S3; keep LLM judgment out of selection; cost bounded
by amortization + run-level budgets; all live LLM runs are operator-OOB (network/spend/confinement);
novelty/positioning claims verified by `@reference-manager` before any compiled deliverable.
