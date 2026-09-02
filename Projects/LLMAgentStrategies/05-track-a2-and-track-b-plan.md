# Track A.2 (S3, S1) and Track B (S2) — Gated Follow-Up Plan

**Project:** LLMAgentStrategies (baseAgent) · **Date:** 2026-09-02 · **Author:** Claude (Opus 4.8)
**Status:** PLAN ONLY (not implemented). Track A.1 (S4 validity harness + S10 operator-rate controller)
is implemented and merged; this document is the required "plan to follow up."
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
Options, to be decided first:
1. **Define an explicit proxy objective** (e.g. prospective Cobb-Douglas welfare of the child's genome
   at birth, or realized parent fitness) that BOTH the informed baseline and the LLM optimize — and
   accept the reframed, narrower claim ("informed by *this proxy*", not "by economic understanding").
2. **Descope to one control** (beat random only) — but then S1 CANNOT claim to distinguish understanding
   from generic optimization; the S4 report stays INCONCLUSIVE on gate 3. Not recommended as the headline.
Implementation proceeds only after (1) or (2) is chosen and recorded; the mechanism itself reuses the
S3 one-shot seam (model-mediated, no child cap) + `mutate_continuous` fallback.

**Tests.** Stub proposes a known step; determinism; fail-closed; parity off; the two-control scaffold
runs under S4 and reports honestly (SUPPORTED only if both controls are beaten).

## Sequencing for A.2
S3 first (it builds the model-owned one-shot birth-call seam S1 reuses); then S1 once its
falsification-design decision is recorded. Each: Rule-9 plan → adversarial/conflict/hygiene audit →
implement → tests under S4 → close-out → commit.

---

## Track B — S2: GA-evolved LLM decision programs in confinement (`@security`-gated project)

**Goal & lane.** The flagship *agentic-harness / AI-safety* contribution (a different lane from the DGA
economics of A.1/A.2): a sandboxed, evolving population of self-modifying LLM agents whose heritable
genome is a small decision *program* the LLM writes; the market GA reproduces/mutates (LLM edits) and
selects; the confinement harness (`confine-run.sh`) makes the mediation unforgeable.

**Design skeleton:**
- **Program genome + execution seam.** A restricted decision-program type + a sandboxed evaluator that
  runs it to pick among the SAME legal candidate set (POLA — the program cannot reach past the scoped
  view). Fail-safes the operator specified: an edit that errors/loops falls back to the rule; model
  constraints (vision/metabolism/growback/one-move) stay OUT of the agent's control.
- **Selection stays objective.** Market survival/reproduction selects programs — NOT an LLM judge
  (keep evolutionary-economics selection-without-a-designer and AI-safety sandboxing analytically
  separate; an LLM in the fitness criterion is rejected, per S8).
- **Validation.** Held-out landscapes (a discovered program must generalize, not overfit one seed);
  the S4 harness for the LLM-tier claims.

**Gating (binding).** S2 is a privileged capability surface (arbitrary LLM-authored code): it requires
`@security` clearance BEFORE execution (C-2/C-3/C-5), runs only under the confinement harness, and is a
SEPARATE project from Track A. Gated additionally on S4 (its validity layer).

**Deliverable when picked up:** its own Rule-9 plan + `@security` review, then the program-genome +
sandbox seam, then held-out-generalization experiments.

---

## Cross-cutting (carried from `03` §5)
Contamination two-control bar (S4) applies to S1/S3; keep LLM judgment out of selection; cost bounded
by amortization + run-level budgets; all live LLM runs are operator-OOB (network/spend/confinement);
novelty/positioning claims verified by `@reference-manager` before any compiled deliverable.
