# R3 — S4 validity report (ceiling-as-null; silent-cartel discriminator; informed control owed)

**Item:** R3 of `Projects/RECONCILIATION-AgenticCapital-LLMAgentStrategies.md`.
**Date:** 2026-09-03 · **Author:** Claude (Opus 4.8). **Status:** report → (audit) → plan.

## 1. Domain reviewed
- `augment/validity.py` (126 lines) — the S4 harness. Gates: `assert_tier_ran`/`mechanism_report` (RAN),
  `outcome_shift`/`exceeds_noise` (MOVED), `two_control(treatment, random_control, informed_control)` +
  `mechanism_report(..., informed_control=…)` (WHY). Model-agnostic; distance metric injected; imports
  nothing from `models/`. `two_control` treats an unavailable informed control (`NaN`) as `beats_informed
  = False` (never silently upgraded).
- `Projects/LLMAgentStrategies/04-mechanism-validity-protocol.md` — the doctrine; doc 05's elitist informed
  control for the DGA θ trait as the pattern to mirror.
- `models/zi_traders.py` — `ZITrader` (random within budget = the *random* control), `LLMTrader`
  (fail-closed). No adaptive/"smart" non-LLM trader exists.
- AgenticCapital `lean/README.md` / `HARNESS_ALIGNMENT.md` — the carrying-capacity ceiling and the
  silent-cartel signature.

## 2. Findings
- **F-R3.1 — The ceiling is a null, not an informed control (must not occupy the `informed` slot).** S4's
  gate-3b `informed_control` is a competitor the treatment must *out-score* (`two_control` returns
  `beats_informed` iff `treatment > informed`). The ceiling is an upper bound proved to hold for *any*
  agent — "beating" it is impossible by theorem. Wiring it as `informed_control` is a category error
  (always-fail / metric-mismatch). It belongs to the **RAN/MOVED** stage and the calibration battery.
- **F-R3.2 — The ceiling/conservation checks live OUTSIDE the S4 verdict, as R4 calibration drills
  (corrected, per adversarial).** An earlier draft said the ceiling "fits S4 as a MOVED reference." It does
  not: `mechanism_report`'s verdict is computed only from `ran/moved/beats_random/beats_informed`, and MOVED
  is a distribution *distance* (`exceeds_noise(outcome_shift(...))`) — there is no slot in the verdict for
  "population ≤ bound" or "wealth conserved." The free-form `detail` dict can *record* such numbers but the
  verdict cannot *act* on them. So the single home for the ceiling-null, conservation, and silent-cartel
  checks is **R4's pytest calibration drills + a reporting adapter that surfaces them alongside (not inside)
  the S4 `MechanismReport`** — which is exactly why F-R3.5 can hold (no change to the generic harness core).
  These checks require the **Axis-2 evolutionary layer** to be meaningful, so they are *gated on R2's Axis-2
  build*; on today's fixed-population CDA there is no population to bound.
- **F-R3.3 — The silent-cartel signature is a WHY-gate *qualitative* discriminator, not a scalar control.**
  "Population systematically below the ceiling with high per-capita profit" is a positive mechanism test
  the generic two-control does not encode. It should be a documented, reported check (population-vs-ceiling
  gap + per-capita profit), flagged for human review — not shoehorned into `two_control`'s numeric return.
- **F-R3.4 — S4's gate-3b informed control for the ZI market is genuinely MISSING and is owed.** ZI-C is
  the *random* control (gate 3a), already the fail-closed default. The honest informed control is a strong
  *non-LLM adaptive* trader — a **Gjerstad–Dickhaut (1998) belief-learning** or **ZIP (Cliff & Bruten
  1997)** strategy — that the LLM must beat to earn a "domain understanding" claim. (Gate-3b explicitly
  wants "a competent blind optimizer," `validity.py:16-19`, so a non-LLM optimizer is precisely the right
  kind of control — not a defect.) This is a real, bounded build (`models/zi_traders.py` sibling class),
  not a doc change. Until it exists, any ZI LLM claim is `INCONCLUSIVE` per S4 doctrine.
- **F-R3.6 — The discriminating metric must be price convergence, NOT allocative efficiency (per
  adversarial — this corrects both R3 and doc-02 §2.3).** ZI-C is *already* ~99% allocatively efficient
  (Gode–Sunder; `zi_traders.py:4-8`), so there is almost no efficiency headroom: a GD/ZIP trader will likely
  be statistically indistinguishable from ZI-C *on efficiency*, making the gate-3b hollow-control check
  unclearable and the doc-02 §2.3 LLM acceptance bar ("beat ZI-C efficiency") near-unsatisfiable by
  construction. The literature separates GD/ZIP from ZI-C on **price convergence / volatility** — Smith's
  convergence coefficient α and RMSD-from-competitive-equilibrium — not efficiency. So: the informed-control
  hollow-check (GD/ZIP must *converge better* than ZI-C, i.e. lower α) and the LLM acceptance bar must be
  stated in convergence/volatility terms. **doc-02 §2.3 and doc-04 need this correction too** (they inherit
  the efficiency metric).
- **F-R3.5 — No code change to `augment/validity.py`'s core is required.** The harness already accepts a
  `NaN` informed control and reports INCONCLUSIVE honestly. R3 is (i) a smart-trader control class, (ii) a
  ZI-model *adapter* that computes the ceiling-null/conservation inputs and the silent-cartel report and
  feeds `mechanism_report`, and (iii) doc updates — not a rewrite of the generic gates.

## 3. Recommended remediation (feeds the R3 plan)
1. Build a **non-LLM adaptive smart trader** (GD or ZIP) as the S4 gate-3b informed control for the ZI
   market, judged on **price convergence (Smith's α) / volatility**, not efficiency (F-R3.6). Include a
   hollow-control prerequisite test: GD/ZIP must converge better than ZI-C (lower α), mirroring doc 05's
   "elitist ≠ random" check — else the control is hollow and the result is INCONCLUSIVE.
2. Add a **ZI-model validity adapter** (in the model/experiment layer, NOT in `augment/validity.py`) that
   feeds `mechanism_report`: MOVED shift + noise floor and the informed metric from (1); and **separately**
   surfaces — alongside the S4 report, not inside its verdict (F-R3.2) — the ceiling-null, conservation, and
   silent-cartel checks once R2's Axis-2 layer exists. The ceiling/conservation checks are implemented as
   R4 calibration drills (single home; see R4), not as new S4 gates.
3. Update `04-mechanism-validity-protocol.md` **and** `02-…-integration-paths.md` §2.3/§5: the discriminating
   metric is price convergence/volatility (not efficiency); the ceiling is a calibration null reported
   beside S4; the silent-cartel signature is a qualitative WHY-gate discriminator; GD/ZIP is the owed
   informed control. Keep the generic `validity.py` harness unchanged (F-R3.5).
4. **Sequencing:** (1) and (3) are doable now on the CDA; the ceiling/conservation parts of (2) are gated on
   R2 Axis-2 and live as R4 drills. The LLM comparison run stays OOB (confinement/staging).

## 4. R3.A0 — MarketHandle observation extension (scope for @security + @repo-liaison review)

**Why (adversarial F1).** A ZIP/GD adaptive trader updates its margin from the **last trade price** (and,
for GD, shout history) of trades it was **not** party to. The current `MarketHandle` exposes only
`best_bid/best_ask/ceiling/my_fill`, and `Market._execute` clears the book to `None` on every trade
(`zi_traders.py:116-117`), so an adaptive trader **cannot** see a completed trade through its granted
capability. So R3.A (ZIP) is **not POLA-self-contained** and must not be built until this surface change is
reviewed.

**Proposed change (minimal, read-only).**
- Add `Market.last_trade_price() -> int | None` returning the most recent execution price
  (`transactions[-1] if transactions else None`) — data the market already records.
- Expose it on `MarketHandle` as `last_trade_price()` (read-only). No write path, no book access, no
  identities, no valuations — strictly public market data every real trader observes.

**POLA / cross-project impact.**
- `MarketHandle` is shared core; `ZITrader` and `LLMTrader` also hold it and would gain the read-only
  method (harmless — they ignore it). Consumers verified (5, per @repo-liaison — named explicitly, not
  globbed): `models/zi_traders.py`, `tests/test_zi_traders.py`, `tests/test_zi_traders_llm.py`,
  `tests/test_zi_traders_calibration.py` (the only external reader of `Market._fills`), and
  `viz/make_samples.py` (reads `transactions`/`best_bid`/`best_ask` only — unaffected by the aid refactor and
  the handle addition).
- **Breaks `tests/test_zi_traders.py::test_market_handle_hides_private_valuations`**, which asserts the
  handle surface is *exactly* six methods — this is the intended tripwire; the test must be updated to add
  `last_trade_price` to the allowed surface **as part of this reviewed change**, not silently.
- Last trade price reveals no private value/cost (it is a public clearing price), so it does not widen
  information beyond what a CDA participant legitimately observes.

**Review asks.** @security: is a read-only public-market-data accessor an acceptable capability widening
under Invariant I / POLA (no new write authority, no private-state leak)? @repo-liaison: any consumer beyond
the three verified, and is amending the surface-tripwire test the right propagation? **Gate:** R3.A (ZIP)
does not start until both clear.

**@security verdict (2026-09-03): CONDITIONAL PASS.** Binding mitigations to verify at implementation:
- The accessor returns the **scalar price only** (`transactions[-1] if transactions else None`); it must NOT
  expose the `transactions` list, buyer/seller identity, or the `Market` object.
- **Read-only** — no write path, no book mutation.
- The tripwire-test amendment must add **exactly** `last_trade_price` to the allowlist and **retain the exact-
  set `==` assertion** plus the `not hasattr(m.market, "values"/"costs")` check — do NOT relax `==` to a
  subset check (that would disarm the tripwire).
- `last_trade_price` is the **only** new surface member this change introduces.
- @repo-liaison must confirm the named consumers are exhaustive before merge.

**@repo-liaison verdict (2026-09-03): CLEAN.** Consumer inventory is 5 files (above); `viz/make_samples.py`
unaffected; no adjacent-repo / AgenticCapital (Lean-only) coupling. Propagation step at ZIP-build time: add
`"last_trade_price"` to the `tests/test_zi_traders.py:40` surface set in the same reviewed change (retain the
`==` tripwire). **R3.A0 gate is CLEARED by both @security (CONDITIONAL PASS) and @repo-liaison (CLEAN); the
ZIP build (R3.A) may proceed as the next increment under the recorded mitigations.**
- Decisions-log row (operator-OOB append; sandbox-protected log):
  `2026-09-03,R3-markethandle-lasttradeprice,R3.A0,CONDITIONAL PASS,conditional-pass,"scalar-only read accessor; retain exact-set tripwire assertion; sole new surface member; repo-liaison consumer confirmation",pending,Projects/LLMAgentStrategies/docs/reconciliation/R3-validity-report.md §4,@security`
