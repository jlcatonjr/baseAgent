# 02 · Experimental Protocol and Method — Operationalizing RQ1–RQ3

**Project:** `Projects/LLMWorkflowReliabilityABM/`
**Date:** 2026-09-16 · **Author:** Claude (Opus 4.8, ResearchTeam primary-producer role)
**Status:** DRAFT (audit-ready — pre-registered DESIGN; no confirmatory runs executed) · **Plan of record:** `tmp/by-week/2026-W38/llm-workflow-reliability-protocol.plan.md` (+ `.steps.csv`)

> **What this document is.** A pre-registered method that turns the three research questions of `00` into
> a concrete, falsifiable protocol on the existing baseAgent harness. It executes **no** new confirmatory
> experiments. This session's internal LLM screen is cited only as a **pilot prior**, labelled internal
> and non-authoritative (§9). It was hardened against a prior adversarial design audit whose findings are
> written in as design decisions and stated limitations (§§3–8).

---

## 1. Research questions (from `00`)

- **RQ1 — reliability profile.** Rates of (a) legal and (b) rule-consistent actions when an ABM rule is
  handed to an LLM as a workflow, by model tier and rule content (comparison/argmax vs. arithmetic).
- **RQ2 — tool decomposition.** Does moving a rule's arithmetic into a deterministic tool (model only
  selects over pre-computed values) recover rule-consistency, and by how much?
- **RQ3 — aggregate consequence.** When agents execute their workflow unreliably, how does the ABM's
  emergent outcome deviate from the fixed-rule baseline, and can the deviation be *attributed* to
  execution failure vs. a legal-but-systematically-different policy?

## 2. Instrument

The baseAgent minimal harness across five ABMs and their once-per-tick decision seams
(`augment/harness.py`, `[INTERNAL]`): Sugarscape single-good (Rule-M movement), Sugarscape exchange
(Cobb-Douglas welfare movement), Schelling (relocation target), ZI-traders (quote price), Axtell firms
(firm-choice argmax + tie-break). Each seam has a byte-identical **placebo** and a fail-closed fallback
to the rule; the S4 RAN→MOVED→WHY validity gates (`augment/validity.py`, `[INTERNAL]`) tag every decision
as model-decided vs. fallback.

**Known instrument gap (load-bearing).** The arithmetic seam that motivates the project — the exchange
**Cobb-Douglas welfare `_choose`** (`models/sugarscape_agents.py`, `[INTERNAL]`) — has **no wired in-loop
LLM movement agent**; the only wired augmented exchange seam is `decide_markup` (a bounded markup index,
a different decision), and `LLMSugarAgent` is single-good. The pilot's arithmetic result was obtained by
**shadow sampling** (querying real contexts, which needs no live agent). Consequence: RQ1/RQ2 for the
arithmetic rule are **shadow-only** (fully supported now); RQ3 **in-loop** is scoped to the already-wired
seams (single-good Rule-M, Axtell, Schelling, ZI). Extending RQ3 to the arithmetic rule requires building
an `LLMTwoGoodAgent._choose` — named as an **optional, later, explicitly-build** extension, outside this
protocol's "reuse" scope unless separately authorized.

## 3. Conditions (the manipulation)

| Cond. | Description | Purpose |
|---|---|---|
| **C0** | Placebo: rule applied in code (`minimal_decide`), byte-identical to no-harness | zero-deviation reference; parity gate (P1) |
| **C1** | LLM handed the rule (formula + operands); must COMPUTE any arithmetic | the "no-tool" arm |
| **C1′** | Same *table* layout as C2 but leaving ONE arithmetic step to the model | format control for the tool contrast |
| **C2** | A tool pre-computes the decision-relevant quantities; LLM only SELECTS | the "with-tool" arm |

- **Why C1′.** C1→C2 changes two things at once — arithmetic removed *and* prompt reshaped from
  formula+operands to a pre-computed table. Because prompt engineering is out of scope (`00` §4), the
  format change is not otherwise separable. C1′ holds the *table* format constant while still requiring
  one arithmetic step, so the **C1′→C2** contrast is the clean tool test; the C1→C2 gap is reported
  separately as the joint (arithmetic + format) effect.
- **How to read C2.** C2 collapses the arithmetic rule into the *comparison-rule task* (it is, by
  construction, the Axtell "pick the max welfare" task). It therefore measures whether **selection is a
  reliable primitive once arithmetic is offloaded** — not a graded "amount of decomposition."
- **Fallback sub-factor — fail-CLOSED vs fail-OPEN (required for RQ3 identifiability).** Under the shipped
  **fail-closed** harness, an illegal/refused answer falls back to the rule, so it applies the *correct*
  action and contributes **zero** aggregate deviation — making execution failure invisible to the
  aggregate. The RQ3 in-loop arm therefore ALSO runs **fail-open**: an illegal/refused intent is executed
  as a marked no-op or nearest-legal projection, letting execution failure propagate to the emergent
  outcome. The fail-open − fail-closed gap is itself a reported quantity (how much the guard masks).

## 4. Metrics

### 4.1 Three action bins (the attribution backbone)
Every LLM-touched decision is classified, by the **applied** action, into exactly one bin:
- **(i) model-decided ∧ in the rule's optimal set** — "follow";
- **(ii) model-decided ∧ legal-but-non-optimal** — under fail-closed, the *only* bin that produces
  aggregate deviation;
- **(iii) illegal/refused** — under fail-closed → fallback (action == rule, *zero* deviation); under
  fail-open → projected/no-op.

Bins (ii) and (iii) both read as "non-follow" yet have **opposite** aggregate effects; a single
follow-rate cannot attribute deviation, so the three bins are always reported separately per seam. This
per-decision rule-consistency metric is the in-simulation analog of the instruction/rule-following
benchmarks that score response-level compliance with stated instructions or domain rules (Zhou et al.
2023; Yao et al. 2024); the novelty here is measuring it *inside a running ABM decision workflow* against
a deterministic optimal action, with a byte-identical placebo control.

### 4.2 Rule-consistency
- **Deterministic seams** (single-good Rule-M, exchange Cobb-Douglas, Axtell argmax): the bin-(i) rate,
  tested against a **per-context null** `|optimal set| / |legal set|`, aggregated context-weighted (never
  a flat scalar — a 2-candidate context has a 50% null; a 12-candidate one ≈ 8%).
- **Stochastic seams** (Schelling `rng.choice`, ZI `rng.randint`): the rule's optimal set *is* the legal
  set, so membership-follow is degenerate (≈100%). Rule-consistency there is **distributional** — a
  Kolmogorov–Smirnov / chi-square test of the LLM's choice *distribution* against the rule's uniform over
  the legal set. This catches what membership-follow cannot: an always-legal but systematically
  non-uniform LLM (ZI bidding near its private value; Schelling always taking the max-same-kind cell)
  would break the efficiency result of Gode and Sunder (1993) or the mild-preference finding of
  Schelling (1971) while scoring 100% "follow."

### 4.3 Aggregate deviation and attribution
- **Aggregate deviation** = distance between a condition's emergent series and C0's, per ABM's native
  signal (Schelling segregation index; ZI allocative efficiency / price convergence; Axtell firm-size
  distribution; Sugarscape carrying capacity / price / welfare). C0 ≡ no-harness (P1) anchors zero.
- **Attribution regressor** = the **bin-(ii) legal-but-non-optimal share among model-decided actions**
  (NOT follow-rate). **Fallback-rate** is a per-run covariate (a high-fallback run is a rule/LLM blend
  that understates the pure-LLM effect); "model-only-until-first-fallback" trajectory prefixes give a
  clean local read. The fail-open arm is what lets bin-(iii) execution failure reach the aggregate at all.

## 5. Factors and levels
- **Rule content:** comparison/argmax (single-good Rule-M, Axtell) vs. arithmetic-bearing (exchange
  Cobb-Douglas); stochastic seams (Schelling, ZI) handled distributionally per §4.2.
- **Model tier:** low / mid / (optionally) high, provider-agnostic; reasoning models receive a documented
  token budget (a control motivated by the pilot's budget-starvation observation).
- **Decomposition:** C1 / C1′ / C2.
- **Fallback:** fail-closed / fail-open (RQ3 in-loop only).

## 6. Sampling and statistics
- **RQ1/RQ2 — shadow.** Sample real decision contexts from seed-controlled runs; query each
  (context × tier × condition) and classify into the three bins. Supports all five ABMs incl. arithmetic.
- **RQ3 — in-loop.** LLM drives agents through complete periods/ticks, budget-capped, exiting at a period
  boundary; compare the aggregate series to C0. Restricted to the wired seams; run both fallback arms; log
  fallback-rate.
- **LLM nondeterminism.** `rng_substream` parity governs C0 and fallback draws, **not** the model output.
  Controls: temperature = 0, a pinned provider/model snapshot per run, and **k-fold replication of every
  LLM call**; confidence intervals **nest two variance sources** (simulation seed × LLM sampling). Residual
  nondeterminism at temperature 0 is logged, not assumed away.
- **Multiplicity.** One pre-committed **primary contrast** — arithmetic-C1 bin-(i) rate vs. comparison-C1
  bin-(i) rate, and **C1′→C2** on the arithmetic rule — is powered directly; the remaining cells (5 ABMs ×
  tiers × conditions) are **exploratory**, reported under false-discovery-rate control (Benjamini and
  Hochberg 1995), not as confirmatory tests.
- **Parity gate.** C0 must reproduce the no-harness trajectory byte-identically — the validity check for
  the whole apparatus.

## 7. Pre-registered predictions (with a HARKing fence)

**Fence.** The pilot and the confirmatory study share an apparatus, so predictions that merely restate
pilot numbers are not confirmatory. Accordingly: the confirmatory run uses a **held-out set** (model
tiers/providers and seeds not in the pilot); each prediction carries a **pre-committed effect-size
threshold and a falsification rule the pilot did not already satisfy**; questions the pilot already
answered are labelled **replication**, not discovery; registration is timestamped before any confirmatory
execution. (Hypothesizing-after-results-are-known is avoided by this separation, not merely disclaimed.)

- **P1 (validity check).** C0 ≡ no-harness, byte-identical. *Falsified* by any divergence.
- **P2 (replication).** Comparison-rule bin-(i) rate ≫ per-context null across held-out tiers; arithmetic
  bin-(i) rate under C1 is at/near the null. *Falsified* if arithmetic-C1 sits well above null or
  comparison sits at null.
- **P3 (replication, re-identified).** The format-controlled **C1′→C2** contrast shows a large bin-(i)
  recovery on the arithmetic rule and ≈ 0 on comparison rules. *Falsified* if C2 does not exceed C1′ on the
  arithmetic rule beyond the pre-committed threshold.
- **P4 (discovery).** In-loop aggregate deviation is driven by the **bin-(ii) share**, and the **fail-open**
  arm shows materially more deviation than fail-closed. *Falsified* if deviation is uncorrelated with the
  bin-(ii) share, or if fail-open ≈ fail-closed.
- **P5 (discovery, stochastic seams).** For Schelling/ZI, the LLM choice *distribution* departs from the
  rule's uniform even at ≈100% legality, and that departure — not legality — predicts aggregate deviation.
  *Falsified* if the distribution is indistinguishable from uniform or is unrelated to deviation.

## 8. Threats to validity (stated, not claimed away)
- **Trajectory composition ≠ reliability (in-loop).** Once C1 diverges, later contexts are off-distribution
  vs. C0, so in-loop bin-(i) rate mixes reliability change with context change. Mitigation: read the
  reliability profile (RQ1/RQ2) primarily from the *shadow* estimate; read in-loop primarily for the
  *aggregate* consequence (RQ3), with fallback-rate covariate and until-first-fallback prefixes.
- **C2 collapses task type, not only arithmetic** (§3); C1′ controls prompt format but not the
  compute-then-select → pure-select shift, so C2 is framed as a *selection-primitive* test.
- **Decomposition ⊗ prompt-format entanglement.** The tool manipulation necessarily changes prompt
  content; C1′ narrows but does not fully break this. Stated plainly.
- **Arithmetic in-loop gap** (§2) bounds RQ3's arithmetic claim to shadow-only unless the optional
  `LLMTwoGoodAgent` build is authorized.

## 9. Internal pilot (prior only — internal, non-authoritative)
This session's screen (~250 real contexts/rule, six low/mid-tier models) is the design's **prior**, not a
result of record: comparison/argmax rules ~67–100% bin-(i) for capable mid-tier models; the arithmetic
rule under the no-tool condition ≈ 15–40% (near the ~15% baseline of that screen), recovering to ≈ 64–96%
once a tool pre-computed the welfare. Reported here strictly as internal, preliminary, provider-specific,
and non-authoritative; the confirmatory protocol above supersedes it and must run on held-out settings.

## 10. Process diagrams (per-experiment directed graphs)

The three planned experiments do **not** share one identical pipeline, and drawing them as if they
did is misleading: **RQ1 and RQ2 are *shadow*** studies (harvest real contexts → query the LLM →
score the answer against the rule; nothing is executed, so there is **no fallback and no feedback
loop**), whereas **RQ3 is *in-loop*** (each decision is executed in a running simulation, which is
what gives it the S4 validity gate, the fail-closed/fail-open fallback, and the next-tick feedback
loop). The diagrams below are therefore drawn as a **family that builds from the simplest case** —
each graph self-contained, every box a concrete step — rather than one skeleton with toggled parts.
Cohesion comes from a **shared visual grammar** used in all four: indigo = an LLM step, green = a
deterministic rule step (**C0**, the comparison reference and parity anchor), teal = a tool step,
parallelogram = a data artifact, diamond = a decision, and the three outcome **bins** (i green / ii
amber / iii red). Amber marks each experiment's **primary contrast / prediction**. Source:
`figures/experiment_graphs.py` (authoritative generator; run it to regenerate the SVGs).

**Figure 0 — Experiment family map.** How the studies relate: RQ1 and RQ2 are siblings off a shared
**shadow measurement primitive** (harvest → query → classify); RQ3 is the **in-loop extension** that
adds execution, fallback, and feedback. Suggested reading order is RQ1 → RQ2 → RQ3.

![Experiment family — how the three studies relate](figures/experiment-00-map.svg)

**Figure 1 — RQ1 reliability profile (SHADOW), the simplest case.** Run under the pure rule → harvest
contexts → ask the LLM to apply the rule (condition C1, model computes) → classify the answer against
the rule's optimal set (C0) into the three bins → reliability profile: bin-(i) rate vs the per-context
null (deterministic seams) or KS/χ² vs uniform (stochastic seams). Predictions P2, P5. No fallback,
no loop — nothing is executed.

![RQ1 — reliability profile](figures/experiment-rq1-reliability-profile.svg)

**Figure 2 — RQ2 tool decomposition (SHADOW) = RQ1 + a condition fan.** The same shadow flow, but the
LLM query fans into the three conditions C1 / C1′ / C2 over the same harvested contexts. The amber
endpoint is the format-controlled **C1′→C2** contrast (the clean tool test); the **C1→C2** gap is
reported separately as the joint arithmetic+format effect. Prediction P3.

![RQ2 — tool decomposition](figures/experiment-rq2-tool-decomposition.svg)

**Figure 3 — RQ3 aggregate consequence (IN-LOOP), the distinct case.** The LLM now *drives* the
agents: observe → decide → **S4 gate `legal?`** → (illegal/refused ⇒ **fail-closed** apply-the-rule
*or* **fail-open** no-op/nearest-legal) → apply → **next-tick feedback loop**. The emergent series is
compared to the C0 (no-harness) series, and the deviation is **regressed on the bin-(ii) share** (not
follow-rate), with a fallback-rate covariate and nested CIs. In-loop runs the **wired seams only**
(single-good Rule-M, Schelling, ZI, Axtell); the exchange/arithmetic Cobb-Douglas seam has no wired
in-loop agent and stays shadow-only (§2). Predictions P1, P4.

![RQ3 — aggregate consequence](figures/experiment-rq3-aggregate-consequence.svg)

> These are high-level *process* views, not results: every endpoint marked with a Pₓ tag is a
> **pre-registered prediction** (§7), and the tool-decomposition recovery is the **hypothesis under
> test**, not an established finding — the internal pilot (§9) is a non-authoritative prior only.

## References
Full records with source links are in `references/bibliography.bib`. Works cited:

- Benjamini, Yoav, and Yosef Hochberg. 1995. "Controlling the False Discovery Rate: A Practical and Powerful Approach to Multiple Testing." *Journal of the Royal Statistical Society: Series B* 57 (1): 289–300. https://doi.org/10.1111/j.2517-6161.1995.tb02031.x
- Gode, Dhananjay K., and Shyam Sunder. 1993. "Allocative Efficiency of Markets with Zero-Intelligence Traders." *Journal of Political Economy* 101 (1): 119–137. https://doi.org/10.1086/261868
- Schelling, Thomas C. 1971. "Dynamic Models of Segregation." *Journal of Mathematical Sociology* 1 (2): 143–186. https://doi.org/10.1080/0022250X.1971.9989794
- Yao, Shunyu, Noah Shinn, Pedram Razavi, and Karthik Narasimhan. 2024. "τ-bench: A Benchmark for Tool-Agent-User Interaction in Real-World Domains." arXiv:2406.12045. https://arxiv.org/abs/2406.12045
- Zhou, Jeffrey, et al. 2023. "Instruction-Following Evaluation for Large Language Models." arXiv:2311.07911. https://arxiv.org/abs/2311.07911
