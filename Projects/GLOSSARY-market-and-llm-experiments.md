# Shared glossary — market, evolutionary, and LLM-agent experiments on baseAgent

**Purpose.** Three baseAgent projects study overlapping objects with different vocabularies and, in one
case, the same word for two different things. This glossary fixes the terms so the projects can reference
each other without drift. It is the shared reference called for by **R1** of
`Projects/RECONCILIATION-AgenticCapital-LLMAgentStrategies.md`.

**The three projects (one-line each):**
- **`Projects/DistributedGeneticAlgorithms/` (DGA)** — the market process as a *distributed genetic
  algorithm*, studied by *simulation* on the two-good Sugarscape (`models/sugarscape*.py`, Stages C1–C3):
  selection = market exit, mutation = asexual reproduction, crossover = herding.
- **`Projects/AgenticCapital/`** — the same "evolutionary market" idea studied by *machine-checked proof*
  (Lean 4 / Mathlib): a ZIT call-auction with endogenous entry/exit, carrying capacity, Alchian selection.
  Artifact of record = the Lean sources.
- **`Projects/LLMAgentStrategies/`** — *how* an LLM plugs into any canonical model (Schelling / Sugarscape /
  ZI-traders), and *how to falsify* that it helped (the S4 mechanism-validity protocol, `augment/validity.py`).

---

## Terms

**ZI-trader (zero-intelligence trader).** An agent that posts a *random* price subject only to a no-loss
budget rule (Gode & Sunder 1993). ⚠️ **The word names two different market implementations in this repo —
always disambiguate along the two axes below.**

**Axis 1 — auction microstructure.** *How* orders clear. Two forms appear:
- **CDA (continuous double auction).** The built model `models/zi_traders.py`: a single outstanding
  bid/ask, sequential fills, integer prices, per-period reset. LLMAgentStrategies §2.3 targets this.
- **Uniform-price call auction.** AgenticCapital's *concrete* (wave-4) institution: multiset order books,
  breakeven-prefix clearing, one clearing price per round, capacity `Q`. Not built in the harness.
- *Microstructure-specific* results (allocative efficiency, price convergence, welfare-max vs volume-max
  clearing) belong to whichever form is used; they do **not** transfer between the two for free.

**Axis 2 — evolutionary layer.** *Whether* the population changes over time: **entry** (an agent with
`σ < bankroll` spawns a child; wealth-conserving), **exit** (bankruptcy), **rent** `c` per round, and a
finite per-round **capacity** `Q`. Present in AgenticCapital and (in Sugarscape form) in DGA; **absent** in
`models/zi_traders.py`. AgenticCapital's population theorems (carrying capacity, extinction, Alchian
selection) are proved at an *abstract* interface — "any profit vector with a realized-surplus cap `Smax`,
independently of the entry rule and of agent cognition" — so they depend on Axis 2, **not** on Axis 1.

**Carrying capacity.** The theorem that time-average population `≤ 2·Q·(vMax − cMin)/c` on a finite commons
(capacity `Q`, price band `[cMin, vMax]`, rent `c`), for arbitrary admissible bidding. Its companion is
**extinction** (if realized-surplus cap `Smax < c`, population reaches zero within `W₀/(c − Smax) + 1`
rounds). Both are Axis-2 results.

**Admissibility / L0 / L3.** The per-agent inequalities `bid ≤ value` and `ask ≥ cost`. **L3** = the
constrained arm where these hold; **L0** = the unconstrained arm. AgenticCapital §4 proposes implementing
L3 as a **capability constraint on the market handle** ("the endowment cannot express an inadmissible
order"). ⚠️ **Not yet built:** in `models/zi_traders.py` admissibility is enforced by the *range* passed to
`request_value`, not by the `MarketHandle` capability — L0/L3-as-capability is a design, not a switch.

**Invariant I (POLA / final-action legality).** baseAgent's boundary: the concrete action an agent commits
is drawn from a model-enumerated legal set, and a bad answer fails closed. AgenticCapital's
"admissibility as endowments" is the theorem-backed, ZI-market instance of this same principle; the home
thesis (the LLM as adversarial principal) lives in `Projects/ABMFrameworks/`.

**S4 mechanism-validity protocol.** LLMAgentStrategies' three-gate falsifier (`augment/validity.py`):
**RAN** (H4 — the tier decided, did not silently fall back) → **MOVED** (outcome shifted beyond same-config
seed noise) → **WHY** (beats *both* a random and a strong non-LLM *informed* control).

**Theory-null vs informed control (keep distinct — they fill opposite S4 slots).**
- **Theory-null / calibration baseline** — a bound the treatment must *not exceed / must track*, e.g.
  AgenticCapital's carrying-capacity ceiling (proved to hold for any agent). Feeds the RAN/MOVED gates and
  the calibration drills; it is **not** something the LLM can "beat," so it is **not** an informed control.
- **Informed control (S4 gate-3b)** — a strong *non-LLM* strategy the LLM must *out-score* to earn a
  "domain understanding" claim (e.g. a Gjerstad–Dickhaut / ZIP adaptive trader for the ZI market; an
  *elitist* nudge for the DGA θ trait, per LLMAgentStrategies doc 05). ⚠️ **Still owed** for the ZI market —
  ZI-C is random-within-budget, i.e. the *random* control (gate 3a), not the informed one.

**Silent-cartel signature.** AgenticCapital's positive discriminator: an LLM population sitting
*systematically below* the carrying-capacity ceiling while per-capita profits stay high (copy-correlated
entry restraint preserving rents) — a phenomenon the ZI baseline cannot produce. Used as a qualitative
WHY-gate check, not a scalar control.

**Attribution fence.** AgenticCapital's concrete profit vector is *aggregate-faithful but not
individually-faithful* (cleared-trade profits are paid to the first `2m` list positions, not to the
clearing agents). Every delivered theorem is aggregate-grain and unaffected, but an identity-preserving
profit map is required before any **selection-grain** (who-gets-rich → who-spawns) result — and before an
LLM cell judged on selection is well-posed.

**Calibration drills.** AgenticCapital's four "free sanity checks" any ZI harness must pass before a real
run: **extinction** (`c > Q·(vMax−cMin)` ⇒ everyone dies on schedule), **conservation** (paid profits =
cleared `value − cost`; wealth changes by exactly realized surplus − `n·c`), **ceiling** (long-run average
population ≤ the bound), **fidelity tables** (kernel-checked wave-1 trade counts reproduced at fixed seeds).

**Experiment 1: answers (Follow / Add / Subtract) and cell labels.** Definitions only, quoted from
AgenticCapital's Experiment 1 specification, Part A, draft v3.7
(`Projects/AgenticCapital/experiment1/spec/EXPERIMENT_1_SPEC_PART_A_CONTENT.md`). The three possible answers
(v3.7, lines 354–357):
- **Follow.** "LLM traders reproduce the outcomes random traders produce under the same rules."
- **Add.** "LLM traders produce better outcomes than the rules supply, for example prices nearer the
  competitive benchmark where random traders' prices drift away from it."
- **Subtract.** "LLM traders produce worse outcomes, for example by holding out and trading too little."

The cell labels (v3.7, lines 1324–1332), quoted whole: "LS-B (from C1 and C2) and LT-B (from C3 and C4) are
labelled **follows** (efficiency and price both equivalent), **adds** (one materially better, and the other
equivalent or also better), **subtracts** (one materially worse, and the other equivalent or also worse), or
**mixed** (one better, one worse). When the companion outcome is unresolved or unassessable, the label names it:
'adds on efficiency; price unresolved', 'subtracts on efficiency; price unassessable', 'follows on efficiency;
price unresolved'. Otherwise **unresolved**. LL-B is labelled by C5, LS-U by C6, and C7 is reported as the Tier B
minus Tier A difference. A label resting on a claim with collapse sensitivity carries the sensitivity qualifier; a
cell with missing planned runs is labelled **not completed**. Every label rests on approximate inference. Labels
are functions of controlled claims and add no error." This entry gives no outcomes.

---

## Decisions (dated; the single registry both projects cite)

- **2026-09-03 — Market institution (reconciliation R2).** The LLM-trader experiment stays on the built
  **continuous double auction** (`models/zi_traders.py`) for now. The **evolutionary layer**
  (entry/exit/rent/capacity, Axis 2) is added **on the CDA next** — it is the cheaper route to
  AgenticCapital's carrying-capacity/Alchian population predictions and avoids the call auction's
  aggregate-profit attribution fence (the CDA fills named counterparties). The concrete **call-auction
  pole** (Axis 1) is built **only if** the wave-4 predictions (`round_cap`, welfare-vs-volume clearing,
  wave-1 fidelity tables) become the research target. The **LLM arm run** stays deferred behind its
  doc-02 §5 staging + confinement gates (macOS enforcement-unverified). *Directional decision; the Axis-2
  build carries pinned prerequisites — stable `aid`-keyed fills (done), deterministic spawned-aid rule,
  pinned exit wealth-accounting, parent-debited entry σ, deterministic capacity-`Q` tie-break, and
  selection-grain claims on CDA+`Q` marked theorem-uncovered.* Basis:
  `docs/reconciliation/{R2-institution-report,METAPLAN}.md`.

## Cross-references
- Full comparison + reconciliation recommendations: `Projects/RECONCILIATION-AgenticCapital-LLMAgentStrategies.md`.
- AgenticCapital ↔ harness contract: `Projects/AgenticCapital/HARNESS_ALIGNMENT.md`, `.../lean/README.md`.
- LLM integration paths + S4: `Projects/LLMAgentStrategies/02-…`, `…/04-mechanism-validity-protocol.md`.
- DGA simulation tier: `Projects/DistributedGeneticAlgorithms/`, `models/sugarscape*.py`.
