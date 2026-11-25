# Experiment 2: registration draft (from the PI's answers of 19 to 24 November 2026)

*Draft 3 · 25 November 2026 · not registered · the plan is P01 (`../../integration/remaining-items-2026-11-16/`)*

This draft lays out the PI's answers to X1–X28 (record: `decisions.csv` in that folder; his emails:
`../../integration/kevin-answers-2026-11-19/`), the operator's decisions of 25 November 2026, and the configuration
(`../config/experiment2_v0.json`) as the sections a registration needs. **OPEN** marks what is not yet decided. Under
X28 the registration's content (the cells, the contrasts, the settings, the stopping and breach rules) is the PI's, as
are the counts (X15) and the breach threshold (X26). Where this draft offers something not yet decided, it is an OPEN
question for the PI with its options; at most one option is marked as the agents' recommendation, with the reason.
Nothing here comes from Experiment 1's LLM-arm results (D9). Experiment 2's runs are never pooled with Experiment 1's
prose-prompt runs.

**Since draft 2:** twelve cells, with four reasoning-on cells at medium (X23 amended); X18 decided; a registered
secondary family (X16 amended); the card frozen as it is (X10 amended); completeness counted by family (X17 amended);
X19's final wording, with concurrent blocks; the breach rule (X26); the concurrency level (X27); X11-n adopted; X9 to be
met by a planned report-only card screen; the release is v1.3.0; the pilot ceiling (X25); a Deviations section; and
new OPEN questions on the analysis, retries, faults and sensitivity.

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
- **OPEN (the PI): who judges "unworkable", and by what threshold.** Options: (a) the PI, on the pilot's measured
  times, with no number fixed now; (b) a number fixed now, such as a worst-case calendar for the confirmatory runs at
  the clean level (X27); (c) the operator, under X28, as a scheduling matter.
- **OPEN (the PI): the secondary family's level if the pair is dropped.** Options: (a) its two remaining contrasts
  stay at 1.25% each; (b) they move to 2.5% each, keeping the family's 5%.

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

  Runs made before that release (the reasoning pilot, the comprehension battery and its extensions, the card screen,
  the throughput probe, the planning pilot) are pilots and are never pooled with the confirmatory runs.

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
    each card's own name for the menu; the operator's note of 21 November 2026), at medium, on the choose cards; the
    choose cards' full battery at medium; and Luna's default, measured once with the full battery.
  - **OPEN (the PI): P-a.** Options: (a) also run all 288 reworded legal-question items, on every card, at none;
    (b) run the reworded question on the choose cards only, as requested. *The agents recommend (a):* the question is
    shared by every card, so rewording it on some cards only would make the X6 scores mix two questions. This is the
    agents' proposal, not the PI's request.
  - **Deferred (the PI):** with Luna the only model, "the models that pass" selects nothing. Luna's score is reported
    per item type beside the uniform-guess baseline, and a pass rule is set in the registration that adds models.
- **Contamination (X7):** LC-N and LU-N, reported per model outside the primary family. The neutral card replaces
  the identifiers and the prose words that cue double auctions (the PI: both cue that literature).
- **Position (X8):** LC-V and LU-V as full market runs, plus the per-state sign test: for each state, the sign of
  the reply's menu rank under the reversed order minus its rank under the original order.
- **Index misreads (X11, X11-n):** the share of usable replies that are also valid indices, per arm, model and role
  (the breakdown is recorded in X11-n's answer, PR #501). Buyers' counts are reported labelled as an upper bound,
  since 10, 15 and 20 are a buyer's lowest bids (the PI's note; adopted by the operator, 25 November 2026).
- **Screens (X9):** new screens keyed to `template_sha256`; Experiment 1's prose screens don't transfer. The operator
  (25 November 2026) will meet X9 with **the Experiment 2 card screen**, which is planned and not yet built. It is not
  Experiment 1's reliability screen. As designed, it runs each frozen cell's card on a fixed panel of synthetic states
  disjoint from the run world, and checks the replies for delivery: on the menu, parseable, no reasoning in a `none`
  cell, served by OpenAI as `openai/gpt-6-luna`. Each result is keyed to that card's `template_sha256`. It runs after
  the freeze and before the planning pilot. It checks delivery, not comprehension.
  - **OPEN (the PI): gate or report-only.** Options: (a) report-only, reported per cell, gating nothing; (b) a gate on
    the planning pilot. *The agents recommend (a):* the planning pilot itself counts usable replies and breaches per
    cell, and a gate's pass rule would need a number with no data yet behind it.
  - **OPEN (the PI), if a gate: its pass rule.** Options: (a) gate on delivery failures only (a provider mismatch, a
    reasoning breach in a `none` cell, an unparseable reply); (b) gate also on the share of usable replies, with a
    threshold the PI sets.
  - **OPEN (the PI): the screen and X26.** Whether reasoning found in a `none` cell during the screen counts toward
    the X26 breach evidence. Options: (a) yes, beside the planning pilot's count; (b) no, the screen is reported apart
    and X26's evidence is the planning pilot's alone.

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
- **Error control.** Each family holds its own 5% familywise error. The two families together can therefore reach
  about 10%.
- **The reasoning-on minus reasoning-off difference** in each of the four cells is shown with its interval and not
  tested. It stays out of both families (the operator and the PI, 24 November 2026).
- **Block sets (X27, B(a), the PI, 24 November 2026):** each family's own contrasts use all of that family's complete
  blocks. Comparisons across families (the on–off intervals) use the blocks complete in both. The primary and
  secondary estimates may therefore rest on different block sets.
  - **Proposed sensitivity analysis (for the PI to accept or reject):** since a breached run leaves its block from
    that cell's family (X26), each family's contrasts are also shown on the blocks complete in both families.
- **OPEN (the PI): the test statistic and the interval method.** The agents' proposal: the paired difference per
  block (blocks share a seed, configuration `blocks`); a paired t-test, with a Wilcoxon signed-rank test (or a block
  bootstrap) as the robustness check; 98.75% intervals beside the Bonferroni-adjusted p-values. Also OPEN: what is
  reported when a contrast's paired differences have zero variance, and how ties are handled in the signed-rank test.
- **OPEN (the PI): the ZI-U contrasts.** In this world plain ZI-U trades every pair in every period, so its efficiency
  is a constant 30/408 = 0.0735 on every seed (`experiments/exp2/evidence/probe_crn_divergence_2026-11-19.md`, 30
  seeds). The LU-0 and LU-0-M contrasts are therefore one-sample tests of the LLM arm against that constant, and their
  power rests on the LLM arm's variance alone. The test for them follows the choice above.
- **Secondary and diagnostic, unadjusted and labelled exploratory:** the price path, the no-quote rate,
  `matched_rule`, and cells N and V.
- **`matched_rule` under `choose`** measures agreement with a draw the model cannot see. It is reported against its
  chance level for a uniform reply, the mean of 1/|menu| over the states, as a diagnostic, not as evidence of
  rule-following.

## 9. Replications, power and stopping (X15, X17, X19, X26, X27)

- **Power (X15):** a minimum detectable effect of 3 percentage points of mean efficiency for each registered
  contrast, at 80% power, at the registered level.
- **Planning pilot:** on fresh seeds, never Experiment 1's, at least 10 blocks, with the four reasoning-on cells
  (X23, X25). It estimates run-to-run variance only, and its runs are excluded from the confirmatory analysis.
- **Counts (X15):** fixed before any confirmatory run, with a floor of 100 runs per cell. **OPEN:** the counts. The
  agents' proposal for the procedure, for the PI to accept or change:
  - the contrast with the largest required n sets the count;
  - the variance is that of the paired differences (the registered contrasts are within-block; DESIGN-E2-13 §12),
    with each cell's own variance shown beside it;
  - a variance estimated from 10 blocks is noisy, so the count uses an upper confidence bound on it, not the point
    estimate.
- **Blocks:** a block is one seed run in every cell. Its cells run in a random order drawn per block and recorded
  before the block's first run (configuration, `blocks.order`).
- **Completeness (X17 as amended, the PI, 24 November 2026):** counted by family. A block counts for a family when
  that family's cells, their plain twins and their controls all finished. In the code (`required_arms` in
  `../sim/ac_sim_exp2.py`) a family's complete block also needs every X20(c) rule arm (§10).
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
- **Provider errors (X17):** a run stopped by a provider error is retried on the same seed. If the budget or a rate
  limit ends the experiment early, a partial block is reported apart, and the achieved power is stated.
  - **OPEN (the PI): the retry limit.** X17 says only "retried on the same seed". The code sets
    `CONFIRMATORY_RETRIES = 1`: the run is resumed from its journal, with no recorded call repeated, at most once
    (`STOPPING_RULES['provider_stop']`). When that resume also fails, the run is recorded as lost to the provider, with
    its cause, and its block does not count for any family that needs that run; it is not a full stop. The PI
    registers: (a) the limit; (b) what happens when it runs out; (c) resume from the journal or rerun from the start.
    The default proposal is the code's: one resume from the journal, then the run is lost and its block leaves the
    families that need it.
- **Breaches (X26):** a breach is a reply carrying reasoning in a reasoning-off cell. The breached run is never
  rerun; its block leaves that cell's family only. Breaches are counted for each cell over every run, including runs
  in blocks a full stop abandoned. Above a threshold the treatment counts as undelivered.
  - **OPEN (the PI, X26): the threshold's number,** set at the final registration once the planning pilot has counted
    breaches (the PI: so far none in 1,606 reasoning-off calls, a 95% upper bound of about 0.19% a call).
  - **OPEN (the PI, X26): its unit.** Options: (a) breached runs as a share of a cell's runs; (b) breaches per call
    in a cell.
  - **OPEN (the PI, X26): what "undelivered" does.** Options: (a) the cell's contrasts are not reported; (b) they are
    reported and flagged as undelivered.
- **OPEN (the PI): a fault's block (offered on 24 November 2026).** A fault is an error that is not one of X19's
  stops, such as a code error. (A control mismatch is not part of this question: X20 already halts on any mismatch.)
  The code currently treats a fault as a full stop and abandons the block it happened in, even when the faulty run
  was that block's last (`run_blocks` in `../sim/ac_sim_exp2.py`, lines 738–742). X19's wording does not list a fault
  among the full stops. Options:
  - (a) keep the code's rule and register it: a fault's block counts for no family. *The agents recommend (a):* it
    fails closed, so a block that held a fault is never counted;
  - (b) amend X19's hashed wording so it lists a fault among the full stops (the same rule as (a), stated in X19);
  - (c) follow X19's letter: the fault's block closes and counts for every family the faulty run doesn't touch.

## 10. Controls (X20)

- **(a) Obedient exact replay** and **(b) the minimal-harness placebo**, on every seed of every block. Each must match
  the plain rule runs exactly, and any mismatch halts the experiment until it is explained. The reversed cells are
  matched against their own plain twin (`menu_order="descending"`), which reproduces them exactly
  (`tests/test_exp2_driver.py::test_x20_obedient_and_placebo_controls_equal_their_plain_twins_in_every_cell`).
- Under `choose`, (a) executes the card's code. (b) needs aligned draws: under live draws it has no rule value to
  return.
- The reasoning-on cells' (a) and (b) duplicate the matching reasoning-off cells' exactly, since no model is called:
  they test the configuration's plumbing, not the medium path (configuration, `cells_note`).
- **(c) Random and informed controls,** as in Experiment 1: ZI-C, ZI-U, TAKE, ZIP, ZIP-posted, ZIP-tuned and GD. They
  run on every block's seed (configuration, `controls.other_rules`), and in the code a block counts for a family only
  when they have all finished (`required_arms`). X17's amended wording names the cells, twins and controls without
  saying whether (c) is included. **OPEN (the PI):** confirm that a block needs the (c) controls to count, as the code
  has it, or register that it does not.

## 11. Spend

- A paid run needs the D26 approval with a spend cap per run, and the operator's go for that run.
- **Caps per setting (X28, the operator's):** each setting has its own cap per run (`settings.<s>.cap_usd_per_run`),
  at least that setting's worst-case run and at most `spend_cap_usd_per_run`, set at the freeze from the confirmatory
  dry run. The approval names them. The medium cells' worst case per run comes from that dry run.
- **The planning pilot's ceiling (X25):** `PILOT_CAP_CEILING_USD` = $350, sized for 10 blocks at the worst case with
  four cells at medium (about $327). Each pilot plan's approved cap stays the binding limit.
- **Upper bound for the reasoning-off cells only** (`experiments/exp2/evidence/probe_crn_divergence_2026-11-19.md`,
  at Luna's frozen `openai` tariff, $0.10 per million prompt tokens and $0.50 per million completion tokens, with
  bytes as an upper bound on tokens): at most 3,000 calls per run. That is about $0.45 per run on a no-rules card and
  $0.76 on a rules-stated card, or about $420 for 8 cells × 100 runs. It excludes the medium cells.

## 12. Deviations

**OPEN (the PI): how a departure from this registration is handled.** The agents' proposal:
- **Recorded:** each departure is written to a deviations log beside this file, with the date, what departs from
  which section, why, and who found it, before any affected run continues where that is possible.
- **Approved:** the PI approves each departure in writing, dated, before results that depend on it are analysed; a
  departure that changes a registered contrast, setting, stopping rule or count also needs a new registration
  version.
- **Reported:** every departure is listed in the results, with its date and approval, and its effect on the analysis
  stated.

## 13. Open items

Waiting for the planning pilot:
- X15: the counts, by the procedure in §9 (also OPEN).
- X26: the breach threshold's number.
- X23's fallback: whether the rules-stated medium pair is dropped, who judges "unworkable", and the secondary
  family's level if it is (§2).

Open now:
- X9: the card screen, gate or report-only; a gate's pass rule; whether its reasoning counts as X26 evidence (§7).
- E2-11, P-a: the reworded legal question at none on every card (§7).
- The test statistic and interval method, and the ZI-U one-sample contrasts (§8).
- The sensitivity analysis on the blocks complete in both families (§8).
- The retry limit (§9).
- X26: the threshold's unit, and what "undelivered" does (§9).
- A fault's block (§9).
- Whether a block needs the X20(c) controls to count (§10).
- Deviations (§12).
- E-PAR-01, the sensitivity parameters: none named yet. For each candidate the PI would decide whether it is
  registered or exploratory, which cells it covers, and the added runs and spend, which need their own D26. Options,
  to accept, reject or leave empty:
  - `quote_turns_per_period` (20);
  - `quiescence_ticks` (8);
  - the price grid's step (5);
  - the 64-token output cap of the reasoning-off cells;
  - none, with the reason stated in the registration.
- X6: the pass rule, deferred until models are added.
