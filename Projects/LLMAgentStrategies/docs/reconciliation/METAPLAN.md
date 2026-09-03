# Metaplan + per-item plans — reconciliation R2–R5

**Coordinates:** `R2-institution-report.md`, `R3-validity-report.md`, `R4-calibration-ci-report.md`,
`R5-governance-report.md` (all revised after adversarial + technical-validator audits).
**Date:** 2026-09-03 · **Author:** Claude (Opus 4.8). **Status:** plans+metaplan → (audit together) → implement.

---

## Metaplan — waves, dependencies, gates

The four plans share one dependency spine: **R2's Axis-2 evolutionary-layer build unlocks the gated halves
of R3 and R4.** So work is scheduled in waves by what is *implementable now* vs *gated* vs *OOB*.

```
Wave 0 (docs/decision, now)        Wave 1 (native code, now)         Wave 1.5 (scoped+reviewed gate)    Wave 2 (gated on R2 Axis-2)
--------------------------------   ------------------------------    ------------------------------     ------------------------------
R5.A AgenticCapital STATUS banner  R2.B(i) id(agent)->aid _fills     R3.A0 MarketHandle read-only      R2.B Axis-2 layer on CDA
R2.A + R5.B decision -> glossary        refactor + parity test            observation extension          R4.B extinction/conservation/
R3.B doc metric fix (02/04)        R4.A within-period conservation        (@security + @repo-liaison)        ceiling drills
R5.E placement check                    test (+settle guard)          R3.A ZIP trader + Smith's alpha   R3.C validity adapter (feeds
R5.F repo-liaison note (shared     (R3.A0/R3.A NOT here — see F1)         + multi-seed hollow-check          alpha metric; surfaces R4.B
   core: MarketHandle/_fills)                                                                                results + cartel report)
                                                                     Wave 3 (deferred: wave-4 only): R2.C call-auction pole +
                                                                       attribution-fence discharge; R4.C wave-1 fidelity drill
```
**OOB throughout (provided, not executed here):** the LLM ZI arm *run* (doc-02 §5 staging + macOS-unverified
confinement); the proof-integrity `lake build`+`#print axioms` (multi-GB fetch, no egress); the
`@reference-manager` citation/novelty pass for GD/ZIP/Smith (network-gated).

**Dependency edges (must respect):**
- **R3.A0 (MarketHandle observation extension) BEFORE R3.A (per adversarial F1).** ZIP's update rule must
  observe the *last trade price* / last shout of trades it was **not** party to; the current `MarketHandle`
  exposes only `best_bid/best_ask/ceiling/my_fill` and the book clears on execute, so ZIP is **not**
  POLA-self-contained. R3.A0 adds a **read-only** `last_trade_price()`-style accessor (public market data)
  to the shared `MarketHandle`, justified + reviewed by **@security + @repo-liaison** (it is shared core;
  `ZITrader`/`LLMTrader` also hold the handle). Until R3.A0 clears review, R3.A does not start.
- **R2.B(i) id(agent)→aid `_fills` refactor is pulled INTO Wave 1 (per adversarial F3)** — agents already
  carry a unique integer `aid`, so keying `Market._fills` by `agent.aid` (not `id(agent)`) is a safe,
  parity-testable, standalone refactor that de-risks the later exit build. Its durability is linked to
  R2.B's spawned-aid uniqueness (below), so specify both together.
- R2.B **before** R4.B and R3.C's ceiling/conservation surfacing (no population ⇒ no
  ceiling/extinction/conservation-with-exit).
- **R4.B before R3.C (per conflict-auditor C4):** the adapter *reads* R4.B's drill outputs.
- **R2.B build-spec musts** (blocking sub-tasks of R2.B): (ii) deterministic tie-break for trades cleared
  under capacity `Q`; (iii) selection-grain claims on CDA+`Q` marked theorem-uncovered; **(iv) spawned-agent
  determinism** — a deterministic, unique aid-assignment rule so spawned agents get fresh non-colliding
  `rng_substream`s (F2a); **(v) exit wealth-accounting** — a pinned rule for a bankrupt agent's
  residual/deficit (F2b), so R4.B's conservation drill can assert a determinate bound (retire the "up to one
  rent tick" fudge); **(vi) entry σ-source** — σ comes from the parent's bankroll (wealth-conserving), not
  created from void (F2c).
- R3.A **before** any LLM-vs-informed comparison; its **multi-seed** hollow-check (ZIP converges better
  than ZI-C on Smith's α — *lower* α; F6b) **before** it is trusted as gate-3b.
- R2.C **before** R4.C (fidelity counts need the concrete matching).
- R5.B (decision registry) **after this metaplan's audit** — which is now complete and holds the R2
  *direction* (CDA now / Axis-2 next / call-auction only-if); the feasibility findings concern *how* to
  build Axis-2, not *whether* the direction is right, so recording the directional decision now is in order
  (F5).

**Implementation scope for P7 (this session):** execute **Wave 0 + Wave 1** fully and tested (docs/decision;
the id→aid refactor + parity test; the conservation test with the settle guard). **Wave 1.5** (R3.A0 handle
extension) is *scoped* now and routed to @security + @repo-liaison; **R3.A (ZIP) does NOT start until that
review clears** — so ZIP is staged, not built this session. **Wave 2** (R2.B/R4.B/R3.C) is a discrete native
increment with its full spec above; staged next. **Wave 3** deferred. All OOB items are provided as
specs/scripts, never run here.

**Governance:** **Rule-9 — each Wave-0/1 sub-item (R5.A, R2.A/R5.B, R3.B, R5.E, R5.F, R2.B(i), R4.A) is a
tracked step in `reconciliation-rollout.steps.csv`, and remaining steps are re-passed through @adversarial +
@conflict-auditor as they complete** (this metaplan audit is that pass for the planning layer). Rule-8
conflict-auditor close-out after each multi-file change; Rule-10 daily summary at session close;
citation-audit before any project is compile-ready. **Cross-project (F9/R5.F):** `MarketHandle`/`_fills` are
shared core — the only consumers are `models/zi_traders.py`, its tests, and `viz/make_samples.py` (verified),
so blast radius is small, but R3.A0 (a public capability change) still routes through @repo-liaison.

---

## R2-plan — institution (derived from R2 findings)
- **R2.A [Wave 0, now]** Record the decision: *CDA now; Axis-2 evolutionary layer on the CDA next;
  call-auction pole only if wave-4 predictions are the target; LLM arm deferred (gated).* Write to the
  glossary "Decisions" section (with R5.B). **Done when:** dated decision entry committed.
- **R2.B(i) [pulled to Wave 1, now]** Refactor `Market._fills` to key by `agent.aid` (unique integer) not
  `id(agent)` (`zi_traders.py:87,113`); add a parity test that the CDA behaves byte-identically today.
  De-risks the exit build (F3). **Done when:** refactor + parity test green.
- **R2.B [Wave 2, gated—native]** Build the Axis-2 layer on `models/zi_traders.py`, default-off behind a
  parity firewall: entry (spawn on `σ < bankroll`, wealth-conserving), exit (bankruptcy), rent `c`,
  capacity `Q`; population/wealth telemetry. **Blocking sub-tasks (spec pinned per F2/F3):** (ii)
  deterministic tie-break for trades cleared under `Q`; (iii) mark selection-grain claims theorem-uncovered;
  **(iv) spawned-agent determinism** — a deterministic unique-aid rule so spawned agents get fresh,
  non-colliding `rng_substream`s (and the (i) `aid`-keyed fills stay unique); **(v) exit wealth-accounting** —
  a pinned rule for a bankrupt agent's residual/deficit so conservation is a determinate bound (no "one rent
  tick" fudge); **(vi) entry σ-source** — σ debited from the parent's bankroll (wealth-conserving), never
  minted. **Done when:** default-off parity byte-identical; entry/exit/rent/capacity + (iv)–(vi) tested;
  telemetry exposed; determinism preserved.
- **R2.C [Wave 3, deferred]** Concrete call-auction pole + discharge the attribution fence (identity-
  preserving profit map). Only if wave-4 predictions are pursued.

## R3-plan — S4 validity (derived from R3 findings)
- **R3.A0 [Wave 1.5, scoped now → @security + @repo-liaison review]** Extend the shared `MarketHandle` with a
  **read-only** public-market-data accessor (`last_trade_price()`, and if needed last-shout/accept) so an
  adaptive trader can observe trades it was not party to (F1). Justify as public information (not a privilege
  escalation); note `ZITrader`/`LLMTrader` also gain the read-only method (harmless). **Done when:** the
  accessor is reviewed/cleared; only then does R3.A start.
- **R3.A [Wave 1.5, AFTER R3.A0 clears — NOT this session]** Add a ZIP adaptive trader (Widrow–Hoff margin
  update over the observed last trade price) as a `zi_traders.py` sibling class, deterministic via its `rng`
  substream, no-loss admissibility respected; compute **Smith's α** (lower = better convergence) from the
  Market's `transactions` + `ce_price`. **Hollow-check (multi-seed, not single):** ZIP must show lower α than
  ZI-C across seeds, else gate-3b is hollow → INCONCLUSIVE. **Done when:** class + α metric + multi-seed
  tests green.
- **R3.B [Wave 0, now]** Doc fixes: `04-mechanism-validity-protocol.md` and
  `02-canonical-model-integration-paths.md` §2.3/§5 — discriminating metric = price convergence (Smith's α,
  *lower-is-better*), not efficiency; ceiling = calibration null reported *beside* S4 (not a verdict input);
  silent-cartel = qualitative WHY discriminator; ZIP/GD = the owed informed control. **Done when:** docs
  updated, no efficiency-bar residue.
- **R3.C [Wave 2, gated]** ZI-model validity adapter (experiment layer, NOT `augment/validity.py`) that feeds
  `mechanism_report` the MOVED shift/noise + the informed α metric **with `higher_is_better=False`** (α is
  lower-is-better — F6a), and **separately** surfaces (i) the ceiling/conservation checks by *reading R4.B's
  drill outputs* and (ii) the **silent-cartel signature as a qualitative reported flag** (NOT an R4 drill,
  NOT a `two_control` scalar — F-R3.3 / conflict-auditor C2). **Keep the generic harness unchanged.**
  **Done when:** adapter emits a combined report (S4 verdict + calibration results + cartel flag).

## R4-plan — calibration drills as tests (derived from R4 findings)
- **R4.A [Wave 1, now]** `tests/test_zi_traders_calibration.py`: within-period **conservation** — assert
  `Σ settled-buyer surplus + Σ settled-seller surplus = Σ (value − cost)` over cleared trades, computed from
  agent state — **with a settle guard**: first assert every filled agent has settled (passive fills settle on
  a later `my_fill` step, so force/verify settlement at period end to avoid a flaky asymmetric period — F8).
  Add `skip`/`xfail` scaffolds naming each Axis-2 theorem drill to come. **Done when:** conservation test
  green (settle-guarded); scaffolds present and named.
- **R4.B [Wave 2, gated]** Implement extinction, conservation-with-exit, and aggregate ceiling drills vs the
  *computed* closed-form bounds (margin + multi-seed). These are the **single home** for the ceiling/
  conservation checks R3.C surfaces. **Done when:** drills green against R2.B's layer.
- **R4.C [Wave 3, deferred]** Wave-1 single-pair fidelity drill (`10/16, 0/16, 10/16, 3/16` at fixed seeds),
  after R2.C.

## R5-plan — governance (derived from R5 findings)
- **R5.A [Wave 0, now]** Add `Projects/AgenticCapital/STATUS.md`: artifact-of-record statement, pinned
  toolchain, axiom envelope `{propext, Classical.choice, Quot.sound}`, open items (`count_optimality`,
  attribution fence), and the no-paraphrase-drift doctrine. **Done when:** STATUS.md committed + linked.
- **R5.B [Wave 0, now]** Add a dated "Decisions" section to the neutral top-level glossary recording R2.A.
- **R5.E [Wave 0, now]** Placement check: confirm neutral artifacts (parent report, glossary, decision
  registry) are top-level; the reports/plans are provenance under `docs/reconciliation/`. (@navigator-style
  self-check; no move needed.)
- **R5.F [Wave 0/1, now]** Cross-project-impact note (F9): `MarketHandle` and `Market._fills` are shared
  core; verified consumers are only `models/zi_traders.py`, `tests/test_zi_traders*.py`, and
  `viz/make_samples.py`. The R2.B(i) `aid` refactor is internal (no interface change) → low risk; R3.A0 (a
  public `MarketHandle` method) routes through **@repo-liaison + @security** before merge. **Done when:** the
  note is recorded and R3.A0 carries a review tag.
- **R5.C [OOB]** Proof-integrity check (`lake build` + `ZITAudit` `#print axioms`) before any compiled
  AgenticCapital deliverable — provided as a documented step; not run here (multi-GB fetch, no egress).
- **R5.D [OOB]** `@reference-manager` verification of GD/ZIP (Cliff & Bruten 1997; Gjerstad & Dickhaut 1998)
  and Smith 1962 (α) before they appear in any compiled deliverable — logged pending; network-gated.
