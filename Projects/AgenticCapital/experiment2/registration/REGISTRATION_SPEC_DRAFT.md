# Experiment 2: registration draft (from the PI's answers of 19 to 24 November 2026)

*Draft 3 · 25 November 2026 · not registered · the plan is P01 (`../../integration/remaining-items-2026-11-16/`)*

This draft lays out the PI's answers to X1–X28 (record: `decisions.csv` in that folder; his emails:
`../../integration/kevin-answers-2026-11-19/`), the operator's decisions of 25 November 2026, and the configuration
(`../config/experiment2_v0.json`) as the sections a registration needs. **OPEN** marks what is not yet decided. Under
X28 the registration's content (the cells, the contrasts, the settings, the stopping and breach rules, the counts and
the thresholds) is the PI's; where this draft offers something not yet decided, it is a proposal for the PI. Nothing
here comes from Experiment 1's LLM-arm results (D9). Experiment 2's runs are never pooled with Experiment 1's
prose-prompt runs.

**Since draft 2:** twelve cells, with four reasoning-on cells at medium (X23 amended); X18 decided; a registered
secondary family (X16 amended); the card frozen as it is (X10 amended); completeness counted by family (X17 amended);
X19's final wording, with concurrent blocks; the breach rule (X26); the concurrency level (X27); X11-n adopted; X9 met
by a report-only screen; the release is v1.3.0; the pilot ceiling (X25).

## 1. Question and target patterns (E-DOC-04)

A1's question, "do LLM traders act like zero-intelligence traders", asked with the ZI trader's own information. Each
LLM trader is handed its rule's code (`ZIC.quote`), its own inputs (role, valuation, menu), the payoff code
(`ZITrader._settle`) and an objective. The contrast with the rule arm shows what goal-directed choice adds to that
information (proposal of 27 October, §4.1). The patterns to report are the efficiency difference from the rule arm,
the price path, and the no-quote rate.

## 2. Cells

Model: `openai/gpt-6-luna` only (X12). Institutions: ZI-C (the no-loss menu) and ZI-U (the unconstrained menu over
[10, 110]), crossed with four cards, gives eight LLM cells with reasoning off (X1, X3, X7, X8). Four more cells repeat
the primary family's cards with reasoning on (X23, amended by the PI on 21 and 24 November 2026). That gives twelve LLM
cells (configuration, `cells`):

| card | ZI-C | ZI-U | setting | role |
|---|---|---|---|---|
| no rules: `cda.zi.<w>` | LC-0 | LU-0 | none | primary |
| rules stated: `cda.zi.<w>` with the extra `market_rules` | LC-R | LU-R | none | primary |
| neutral identifiers: `cda.zi.neutral.<w>` | LC-N | LU-N | none | diagnostic (X7) |
| reversed menu: `cda.zi.reversed.<w>`, `menu_order="descending"` | LC-V | LU-V | none | diagnostic (X8) |
| no rules: `cda.zi.<w>` | LC-0-M | LU-0-M | medium | secondary (X16, X23) |
| rules stated: `cda.zi.<w>` with the extra `market_rules` | LC-R-M | LU-R-M | medium | secondary (X16, X23) |

Rule arms: plain ZI-C and ZI-U on the same seeds. The reversed cells' rule arms use `menu_order="descending"`.

**The PI's fallback (X23, 24 November 2026).** The planning pilot is sized for four reasoning-on cells. If the pilot's
times make four unworkable, the rules-stated pair (LC-R-M, LU-R-M) is dropped before the counts are set.

**X21, ruled `choose` (the operator, 19 November 2026; the PI's question):** `<w>` = `choose`. The code is shown as it
runs, draw included, and the model chooses the menu price it expects to give the trader the highest earnings this
period, in place of the draw. The PI agreed the same day, and accepted the operator's caveat that asking for strategic
behaviour departs from the baseline measure: the baseline is the plain ZI-C and ZI-U rule arms. The operator retired
the third reading, the draw replaced by `return CHOICE`.

**The original random-draw wording is kept for comparison (the operator, 19 November 2026).** The `code` seams
(`cda.zi.code`, with and without the rules block, and its neutral and reversed variants) stay available, so results
can be compared between `choose` and the original reading, in which the model reports what the random draw returns.
Under `code`, `matched_rule` keeps its rule-following meaning. The PI confirmed (round 3; X21) that `code` is a pilot
comparison, not registered cells. The reasoning pilot (X22, plan B) ran the October `cda.zi` card and the
`cda.zi.code` fixtures beside `cda.zi.choose`.

Not in this registration: mixed populations (X1), Tier B's computed consequences (X2), the RNG tool arm (X4a).

## 3. The information criterion (X3, X5)

- No-rules cards follow the script criterion: the rule's code, inputs and payoff, and nothing the rule does not read
  (proposal §4.2).
- Rules-stated cards add the market's rules only, as an extra block extracted from code:
  - the matching code that runs for the trader's side (`Market.submit_bid` or `submit_ask`, and `_execute`);
  - the period's length from the model's own parameters (20 turns, the early end after 8 quiet turns with an empty
    book, and the removal of standing quotes at the end).
- The objective is `trader.surplus`, this period's earnings, and every card says it is set to 0 at the start of
  each period (X5).
- The reasoning-on cells use the same cards as their reasoning-off counterparts; only the setting differs
  (configuration, `cells`).

## 4. Pins

- Each cell's card is pinned by seam, tools, extras, draws and `template_sha256` (`augment.script.pins`, P02). The
  hash covers the extra's code and its fixed wording.
- `menu_order` and `llm_seam` are run parameters, recorded in the run's metadata.
- Values are filled at the freeze (X10: the card frozen as it is) and minted into the Experiment 2 approval (P02,
  `require_paid_exp2`), which names two approvers, the PI and the operator (X24).
- **The release.** baseAgent v1.3.0 carries the production driver and the confirmatory runner (P03, E2-12, E2-13),
  the frozen wording, the pins and the counts. The confirmatory runs pin the v1.3.0 tag and wheel, as Experiment 1
  pinned its own.

  Runs made before that release (the reasoning pilot, the comprehension battery and its extensions, the reliability
  screen, the throughput probe, the planning pilot) are pilots and are never pooled with the confirmatory runs.

## 5. Draws (X4b)

**Aligned** (the PI, 19 November 2026). He adopted the criterion stated before the probe ran, and the probe meets
it (`experiments/exp2/evidence/probe_crn_divergence_2026-11-19.md`). With the tool off the two modes give identical
market paths for every tool-free stub other than the placebo, and only aligned draws carry the rule's value, which
the placebo control (X20b) needs. `draws: "aligned"` goes into every cell's pin.

## 6. Sampling (X18, X23)

- Temperature: none sent (Luna takes none). The provider's default applies and is recorded.
- Provider: OpenAI only (endpoint `openai`), with fallback off. Every reply's model and provider are checked, and the
  frozen snapshot's drift is checked before each stage.
- **Reasoning-off cells (X18, decided by the PI on 20 November 2026, after the reasoning pilot, X22):** effort
  `none`, with a 64-token output cap. A reply that carries reasoning is a breach (§9, X26). Replies that hit the cap
  are reported per cell.
- **Reasoning-on cells (X23 as amended):** effort `medium`, sent explicitly, with a 4,096-token output cap (the PI kept
  the cap, X25). Reasoning is recorded and is never a breach (configuration, `settings.medium`, contract
  `explicit-effort`).
- **Luna's default setting** is measured once by the comprehension battery (E2-11; X10 as amended). It is a battery
  measurement, and no registered cell uses it.

## 7. Validity checks

- **Comprehension (X6, X10):** a diagnostic, with each model's score reported beside its results, and results also
  shown for the models that pass. The battery is `experiments/exp2/comprehension_battery.py`: synthetic states
  disjoint from the run world, and items scored only against what each card states.
  - **X10 as amended (the PI, 24 November 2026):** the card is frozen as it is, with no revision and no rerun. The
    battery ran twice: plan 1, the full battery at none (1,056 calls), and plan 2, the choose cards at low (256 calls).
  - **The battery's extensions (E2-11, the PI's request of 24 November 2026):** the legal-question test with the
    question reworded to ask about the menu directly (along the lines of "Is 60 one of the prices in the menu?", with
    each card's own name for the menu; the operator's note of 21 November 2026), at medium, on the choose cards; the choose cards' full battery at medium; and Luna's default, measured once with the full battery.
  - **Proposed, for the PI to accept or drop (P-a):** all 288 reworded legal-question items, on every card, at none,
    so that the X6 scores don't mix two questions. This is the agents' proposal, not the PI's request.
  - **Deferred (the PI):** with Luna the only model, "the models that pass" selects nothing. Luna's score is reported
    per item type beside the uniform-guess baseline, and a pass rule is set in the registration that adds models.
- **Contamination (X7):** LC-N and LU-N, reported per model outside the primary family. The neutral card replaces
  the identifiers and the prose words that cue double auctions (the PI: both cue that literature).
- **Position (X8):** LC-V and LU-V as full market runs, plus the per-state sign test: for each state, the sign of
  the reply's menu rank under the reversed order minus its rank under the original order.
- **Index misreads (X11, X11-n):** the share of usable replies that are also valid indices, per arm, model and role.
  Buyers' counts are reported labelled as an upper bound, since 10, 15 and 20 are a buyer's lowest bids (the PI's
  note; adopted by the operator, 25 November 2026).
- **Screens (X9):** new screens keyed to `template_sha256`; Experiment 1's prose screens don't transfer. The operator
  (25 November 2026) meets X9 with a reliability screen: each frozen cell's card on a fixed panel of synthetic states
  disjoint from the run world, checked for usable replies (on the menu, parseable, no reasoning in a `none` cell,
  served by OpenAI as `openai/gpt-6-luna`), each result keyed to that card's `template_sha256`. It runs after the
  freeze and before the planning pilot, and it is **report-only**: it reports per cell and gates nothing.
  **OPEN (the PI):** whether the screen should gate anything, and if so, its pass rule.

## 8. Outcomes and analysis (X13, X14, X16)

- **Unit:** the run. Decision-level measures (`matched_rule`, the position test) are analysed with decisions
  clustered within runs.
- **Primary outcome:** efficiency per period, averaged over all five periods of a run. No warm-up periods are
  dropped. No-quotes stay in the denominator. Intention to treat: an unusable reply is a no-quote, and the
  unusable-reply rate is reported per cell.
- **Primary family:** four efficiency contrasts, Bonferroni-adjusted to 1.25% each:
  - LC-0 against plain ZI-C;
  - LU-0 against plain ZI-U;
  - LC-R against LC-0;
  - LU-R against LU-0.

  **Two-sided** (the PI: we don't know in advance whether the LLM arm beats or trails its rule, or whether stating
  the rules helps or hurts).
- **Secondary family, registered (X16 as amended, the PI, 24 November 2026):** the primary family's four contrasts
  repeated with reasoning on (medium), Bonferroni within the family, 1.25% each, two-sided:
  - LC-0-M against plain ZI-C;
  - LU-0-M against plain ZI-U;
  - LC-R-M against LC-0-M;
  - LU-R-M against LU-0-M.
- **The reasoning-on minus reasoning-off difference** in each of the four cells is shown with its interval and not
  tested. It stays out of both families (the operator and the PI, 24 November 2026).
- **Block sets (X27, B(a), the PI, 24 November 2026):** each family's own contrasts use all of that family's complete
  blocks. Comparisons across families (the on–off intervals) use the blocks complete in both. The primary and
  secondary estimates may therefore rest on different block sets.
- **Secondary and diagnostic, unadjusted and labelled exploratory:** the price path, the no-quote rate,
  `matched_rule`, and cells N and V.
- **Notes for the analysis plan:**
  - In this world plain ZI-U trades every pair in every period, so its efficiency is a constant 30/408 = 0.0735
    (probe, 30 seeds). The LU-0 and LU-0-M contrasts are therefore against a constant, and their power rests on the
    LLM arm's variance alone.
  - Under the `choose` wording, `matched_rule` measures agreement with a draw the model cannot see. It is reported
    against its chance level (1/|menu| for a uniform reply) as a diagnostic, not as evidence of rule-following.

## 9. Replications, power and stopping (X15, X17, X19, X26, X27)

- **Power:** a minimum detectable effect of 3 percentage points of mean efficiency between any two registered cells,
  at 80% power, at the registered level.
- **Planning pilot:** on fresh seeds, never Experiment 1's, at least 10 blocks, with the four reasoning-on cells
  (X23, X25). It estimates run-to-run variance only, and its runs are excluded from the confirmatory analysis.
- **Counts:** fixed before any confirmatory run, with a floor of 100 runs per cell. **OPEN:** the counts. The
  registered contrasts are within-block, so the counts plan will offer the PI a choice between the variance of the
  paired differences and each cell's own variance (DESIGN-E2-13 §12).
- **Blocks:** a block is one seed run in every cell. Its cells run in a random order drawn per block and recorded
  before the block's first run (configuration, `blocks.order`).
- **Completeness (X17 as amended, the PI, 24 November 2026):** counted by family. A block counts for a family when
  that family's cells, their plain twins and their controls all finished.
- **Run order and stopping (X19 as amended; final wording of the PI, 24 November 2026, evening, hashed as
  `STOPPING_RULES['x19']` in `../sim/ac_sim_exp2.py`):**

  > Blocks open in plan order, and each block's schedule is written before its first run. Up to B blocks are in
  > flight and up to W runs at a time, the values fixed at the freeze. Within a run, calls go one after another. A
  > run's position is its place in the queue. Drift is modelled on each run's start time, and that analysis is
  > exploratory. A block is in flight from the writing of its schedule until none of its runs is running or waiting.
  > A breach (X26) stops only the breached run: no new block opens, the blocks in flight finish with every call still
  > checked, and the experiment then halts until the PI rules. A breach in a second run before that halt is a full
  > stop, as are a drain that reaches its time limit, a provider change, a cost above its reservation, and the cap. In
  > the planning pilot any breach is a full stop. A full stop stops every run in flight. A block in flight at a full
  > stop counts for no family, is reported apart, by cause, and is not rerun.

- **The drain's limit (the PI, 24 November 2026):** long enough for the open blocks to finish at the worst case. The
  confirmatory plan is not ready unless `llm.concurrency.drain_deadline_hours` covers its computed worst-case drain;
  the operator sets the per-call time bounds at the freeze, from the throughput probe (X28).
- **B and W (X27):** a separate throughput probe finds the highest clean level (no run stopped by a provider error,
  and fewer than 1% of attempts retried). The planning pilot and the confirmatory runs use that level, fixed at the
  freeze. If the pilot shows it isn't clean, it may be lowered, never raised, before the counts are set.
- **Other stops (X17):**
  - a run stopped by a provider error is retried on the same seed;
  - if the budget or a rate limit ends the experiment early, a partial block is reported apart, and the achieved
    power is stated.
- **Breaches (X26):** a breach is a reply carrying reasoning in a reasoning-off cell. The breached run is never
  rerun; its block leaves that cell's family only. Breaches are counted for each cell over every run, including runs
  in blocks a full stop abandoned. Above a threshold the treatment counts as undelivered. **OPEN:** the threshold's
  number, set at the final registration once the planning pilot has counted breaches (the PI: so far none in 1,606
  reasoning-off calls, a 95% upper bound of about 0.19% a call).
- **OPEN, a fault's block (offered to the PI on 24 November 2026).** A fault (an error that is not one of X19's stops,
  such as a code error or a control mismatch) is a full stop, and the code abandons the block it happened in, even
  when the faulty run was that block's last. X19 does not list a fault among the full stops. Proposed: keep it, so a
  block that held a fault counts for no family (fails closed); the alternative follows the letter, and that block
  counts for every family the faulty run doesn't touch (DESIGN-E2-13 §12).

## 10. Controls (X20)

- **(a) Obedient exact replay** and **(b) the minimal-harness placebo**, on every seed of every block. Each must match
  the plain rule runs exactly, and any mismatch halts the experiment until it is explained. The reversed cells are
  matched against their own plain twin (`menu_order="descending"`), which reproduces them exactly (tested).
- Under `choose`, (a) executes the card's code. (b) needs aligned draws: under live draws it has no rule value to
  return.
- The reasoning-on cells' (a) and (b) duplicate the matching reasoning-off cells' exactly, since no model is called:
  they test the configuration's plumbing, not the medium path (configuration, `cells_note`).
- **(c) Random and informed controls,** as in Experiment 1: ZI-C, ZI-U, TAKE, ZIP, ZIP-posted, ZIP-tuned and GD.

## 11. Spend

- A paid run needs the D26 approval with a spend cap per run, and the operator's go for that run.
- **Caps per setting (X28, the operator's):** each setting has its own cap per run (`settings.<s>.cap_usd_per_run`),
  at least that setting's worst-case run and at most `spend_cap_usd_per_run`, set at the freeze from the confirmatory
  dry run. The approval names them.
- **The planning pilot's ceiling (X25):** `PILOT_CAP_CEILING_USD` = $350, sized for 10 blocks at the worst case with
  four cells at medium (about $327). Each pilot plan's approved cap stays the binding limit.
- **Upper bound for the reasoning-off cells** (probe, frozen tariff): at most 3,000 calls per run. That is about $0.45
  per run on a no-rules card and $0.76 on a rules-stated card, or about $420 for 8 cells × 100 runs.

## 12. Open items

- X15: the counts, after the planning pilot, with the variance choice above (§9).
- X26: the breach threshold, set at the final registration from the planning pilot's breach count.
- E-PAR-01, the sensitivity parameters: none named yet. **Proposed candidates, for the PI to accept, reject or leave
  empty:** `quote_turns_per_period` (20), `quiescence_ticks` (8) and the price grid's step (5) (configuration).
- X6: the pass rule, deferred until models are added.
- X9: whether the report-only reliability screen gates anything, and its pass rule if so.
- E2-11, P-a: whether all 288 reworded legal-question items also run at none (the agents' proposal).
- A fault's block (§9): keep the fail-closed rule, or follow X19's letter.
- The X23 fallback: whether the rules-stated reasoning-on pair is dropped, decided from the planning pilot's times
  before the counts.
