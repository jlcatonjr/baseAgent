# Experiment 2: registration (from the PI's answers of 19 November to 1 December 2026)

*Final · 1 December 2026 · registered at the counts (EP6b), before any confirmatory run · the plan is P01
(`../../integration/remaining-items-2026-11-16/`); draft 5 of 26 November 2026, amended as recorded below*

This draft lays out the PI's answers to X1–X28 and to draft 3's items (rows D3-01–D3-15 and E3-A–E3-C; record:
`decisions.csv` in that folder; his emails: `../../integration/kevin-answers-2026-11-19/`), the operator's decisions of
25 November 2026 (X29–X32), and the configuration (`../config/experiment2_v0.json`) as the sections a registration
needs. **OPEN** marked what was not yet decided; in this final version nothing is open for the confirmatory runs
(§13), and the drafts' history is kept below. Under
X28 the registration's content (the cells, the contrasts, the settings, the stopping and breach rules) is the PI's, as
are the counts (X15) and the breach rule (X26, replaced by D5-19, §9). Where this draft offers something not yet decided, it is an OPEN
question for the PI with its options; at most one option is marked as the agents' recommendation, with the reason.
Nothing here comes from Experiment 1's LLM-arm results (D9). Experiment 2's runs are never pooled with Experiment 1's
prose-prompt runs.

**Since draft 2:** twelve cells, with four reasoning-on cells at medium (X23 amended); X18 decided; a registered
secondary family (X16 amended); the card frozen as it is (X10 amended); completeness counted by family (X17 amended);
X19's final wording, with concurrent blocks; the breach rule (X26); the concurrency level (X27); X11-n adopted; X9 to be
met by a planned report-only card screen; the release is v1.3.0; the pilot ceiling (X25); a Deviations section; and
new OPEN questions on the analysis, retries, faults and sensitivity.

**Since draft 3** (the PI's email of 25 November 2026, `email-2026-11-25-answers-draft3-and-three-questions.md`; rows
D3-01–D3-15, E3-A–E3-C and X29–X32):
- §2: the X23 fallback decided: a number fixed now (four weeks at the clean level), and 2.5% each if the pair goes
  (D3-15).
- §7: X9's card screen report-only, with the reasoning it finds counting toward X26's evidence (D3-01–D3-03); the
  screen is now built, not yet run; P-a included (D3-04, E3-B); the battery's extensions: three repeats on the choose
  cards, with and without the stated rules (E3-A, E3-C).
- §8: the paired t-test with 98.75% intervals, a sign-flip permutation test as the robustness check, and LU-0 and
  LU-0-M paired against ZI-U's own run in each block (D3-05); the sensitivity analysis on the blocks complete in both
  families (D3-06); E-PAR-01, none, with the PI's reason (D3-12). New proposals: the permutation test's resamples and
  seed, and the t-test at zero variance.
- §9: up to three resumes from the journal, never a rerun, with pauses of 2, 10 and 30 minutes (D3-07); X26's unit,
  and an undelivered cell's contrasts reported and flagged (D3-08); a fault is a full stop, registered beside the unchanged X19 quote (D3-09); the probe's design (X32) and the
  bound on blocks in flight (X31). New proposals for the PI: the counts' confidence level, loss allowance and which
  family sets the count (D3-13); the medium cells' undelivered rule (X30); the pilot as two sets (X29).
- §10: the (c) controls confirmed (D3-10). §11: the pilot's worst case is the PI's $363, and its ceiling rises to $380 (the operator, 25 Nov); X31.
  §12: deviations accepted, with the before-or-after-outcome-data flag (D3-11).
- §13: only the open items remain, numbered for a reply form.
- **After review** (the conflict audit and the ABM methodology review of draft 4, 25 November 2026): the code facts
  follow E2-14 (three resumes, `llm.resume.pauses_s`, `STOPPING_RULES['fault']`, `max_blocks_in_flight` 12,
  `pilot_sets`); a control mismatch registered as a full stop; X29 (a) worded as a note beside the unchanged X19 quote;
  the fallback's sequence stated step by step; X30's recommendation changed to a reply-level share; the loss allowance
  taken over families, with no top-up; the permutation seed's encoding and generator; and five methodological notes.

**Since draft 4** (the PI's email of the evening of 25 November 2026, `email-2026-11-25-answers-draft4-seven-items.md`; rows X29, X30, D4-02–D4-04, D4-06
and D4-07):
- §2: the X23 fallback's sequence confirmed (D4-07).
- §8: the permutation test's resamples, seed and null, and the t-test at zero variance, accepted (D4-06).
- §9: the counts' 90% upper bound (D4-02); the loss allowance, with abandoned blocks replaced if the runs resume after
  a full stop (D4-03); the largest n over both families sets the count (D4-04); X29 adopted, worded as the code has it
  (a breach stops its own set; any other full stop stops both); X30, the reply-level share.
- §11: the pilot's sets under X29 as adopted.
- §13: no item is now open for the PI before the planning pilot.

**Added to draft 5** (the PI's email of 28 November 2026, pasted by the operator in session; rows D5-04–D5-08):
- §9: the operator's pause (E2-15) registered: paused time doesn't count toward the drain's limit (D5-04); pauses
  only for a network or infrastructure change, each logged with its reason (D5-05); a pause over 2 hours is flagged
  for the drift analysis, and one over 24 hours needs the PI's word to resume (D5-06); the drift analysis uses
  each call's actual send time, with a sensitivity check that drops blocks split by a pause, and X19's wording is
  unchanged (D5-07); a resume is refused, until the PI rules, if the pinned endpoint's listing has changed (D5-08).

**At the battery freeze** (E2-4, EP5, 28 November 2026; the operator's decisions under X28, rows D5-11–D5-13):
- §4: the card pins filled; the Python version 3.12.7.
- §7: the battery's extension runs and the old legal question's misses, reported as a result.
- §9: the confirmatory level, 48 workers with 3 blocks in flight (the probe's clean level was 48 with 12; the
  operator lowered B so that the 48-hour drain limit holds, a departure recorded in §12, pending the PI); the per-call
  bounds, provisional, from the throughput probe; proposed rules for re-deriving the bound and for the X23 calendar.
- §11: the caps per run.
- §12: the lowering of B recorded as a departure.
- §13: a question for the PI before the planning pilot (the X23 calendar's level); the seed rule's integer listed as
  open (EP6).

**The final registration** (EP6b, 1 December 2026; the planning pilot of 29–30 November, plan `e118adf8`; rows
D5-14–D5-21; evidence `../../../../experiments/exp2/evidence/planning_pilot_2026-11-30.md`):
- §2: the calendar's method and order approved (D5-18); the cut computed at the PI's level, 48 workers with 12 blocks:
  3.6 days, so all four medium cells stay.
- §8: the seed rule's integer, 20261201 (D5-21).
- §9: the counts, 175 blocks (D5-18); the per-call bounds re-derived from the pilot (D5-17); the PI's level and drain
  limit, 48 with 12 blocks and 96 hours (D5-18); the breach rule, retry with the PI's threshold (D5-19); X30's
  threshold, 1% (D5-20).
- §11: the pilot's sets as run (D5-16) and the confirmatory blocks in flight.
- §12: the departures recorded; the first now records B lowered to 3 at the freeze and then set to 12 by the PI.
- §13: nothing open for the confirmatory runs. D5-19–D5-21 reached the operator relayed; the PI's own D26 for the
  confirmatory runs names them (@security, 1 December 2026).

**Correction** (1 December 2026, from the PI; before the PI's D26, so no approved plan hash changes):
- §12 item 4: the timing of the PI's ruling on the level (D5-18) corrected.
- The ruling was sent on 29 November and recorded in `809fcc60` that evening, before the pilot's times were read. It
  had wrongly been dated to 30 November, after them.
- No setting, count or rule changes.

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
- **"Unworkable" (the PI, 25 November 2026, D3-15):** a number fixed now, so the pilot's results can't steer the cut.
  The rules-stated pair is dropped if the pilot's times put the confirmatory runs with all four medium cells past
  four weeks at the clean level (X27).
- **The level if the pair is dropped (D3-15):** the secondary family's two remaining contrasts (LC-0-M, LU-0-M) move
  to 2.5% each, keeping the family's 5%, since the pair would go before any confirmatory data.
- **The fallback's sequence (the agents' proposal):**
  1. compute the count with all twelve cells, every secondary contrast at 1.25%, using the upper bound and the loss
     allowance (§9);
  2. compute the confirmatory runs' calendar from that count, at the clean level, from the pilot's times (which level,
     and how: decided, D5-15 and D5-18; §12, item 4);
  3. if that calendar is over four weeks, drop the rules-stated pair and recompute the count with the two remaining
     secondary contrasts at 2.5%; otherwise keep all four.
- **The sequence is confirmed (D4-07, the PI, 25 November 2026):** the pilot's variance enters the cut through the
  count (step 1), as well as its times; the pilot's effect estimates do not.
- **How the calendar is computed (approved by the PI, D5-18, 30 November 2026):** by simulating the confirmatory
  schedule (W = 48, B at the runs' level, blocks in plan order, each block's runs queued as X19 has them) from the pilot's per-run times, not from the
  pilot's elapsed time, because the pilot ran in two sets with one block in flight each (D5-16) and so finished
  blocks at a different rate. Per-call times carry over between levels: in the throughput probe, medium's seconds per call were flat across
  the levels (p50 7.7–8.4 s and p95 13.5–14.7 s at every stage, 8 to 48 workers).
- **The order (approved by the PI, D5-18):** (i) re-derive the per-call bounds from the pilot's runs (§9); (ii) fix B
  (§9: the largest value whose worst-case drain fits the drain's limit); (iii) compute the calendar at that W and B,
  as above; (iv) make the cut (step 3).
- **The cut (EP8, 30 November 2026):** with all twelve cells the count is 175 blocks (§9). The simulated calendar at
  the PI's level, 48 workers with 12 blocks in flight (D5-18), is 3.6 days (median of 500 draws; 90th percentile
  3.7), each LLM run's time drawn from that cell's ten pilot runs, awake time only (§12). That is under four weeks, so
  **all four medium cells stay**, each secondary contrast at 1.25%. The pilot's effect estimates played no part
  (`experiments/exp2/planning_counts.py`; it reports variances, times and counts only).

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
  `require_paid_exp2`), which names two approvers, the PI and the operator (X24). The approval is valid only on
  origin/main: the configuration names no signature key (`harness.approval.signature_keys` is empty; D5-13).
- **The pins (the battery freeze, 28 November 2026; `script.pins`):** tools off and draws aligned in every cell; the
  `template_sha256` by card:
  - `cda.zi.choose` (LC-0, LU-0, LC-0-M, LU-0-M): `6a6a2efbc3397f8c794ca19999e97e5796183f66a4447eee5b55fdb0c92dc6fd`;
  - `cda.zi.choose` with `market_rules` (LC-R, LU-R, LC-R-M, LU-R-M):
    `d73d79a6bd369d727f897149981617b2129d9014bb9a9483921a8e08478e2383`;
  - `cda.zi.neutral.choose` (LC-N, LU-N): `0cfc3574d89300b5c4be9aa6f8f44d4a5a6beb565c4456b4a15772e307760aec`;
  - `cda.zi.reversed.choose` (LC-V, LU-V): `99a5c94e33ff498a3d0ae970b7d6fe692ee5093f7d9b56f16aeb1ea74011877f`.

  The renderer is version 1 and the interpreter Python 3.12.7 (`script.python`, D5-13); the hashes were also checked
  identical under Python 3.11.15.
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
    The battery is a diagnostic, not a gate: under the amended X10 no score can reopen the card, so the battery freeze
    (28 November 2026) removes X10 from the configuration's open decisions on X10's amended text, not on the scores.
  - **The battery's extensions (E2-11, the PI's request of 24 November 2026):** the legal-question test with the
    question reworded to ask about the menu directly (along the lines of "Is 60 one of the prices in the menu?", with
    each card's own name for the menu; the operator's note of 21 November 2026), at medium, on the choose cards; the
    choose cards' full battery at medium; and Luna's default, measured once with the full battery.
    - **"The choose cards" (E3-C, the PI, 25 November 2026):** the `choose` cards with and without the stated rules;
      not the neutral or reversed variants.
    - **Repeats (E3-A):** three repeats per item on the choose cards; the pass at Luna's default stays at one.
  - **P-a, included (D3-04, E3-B, the PI, 25 November 2026):** all 288 reworded legal-question items are also run, on
    every card, at none, so the X6 scores don't mix two questions. This was the agents' proposal, not the PI's
    request; he accepted it.
  - **The extension runs (the operator's runs of 26–28 November 2026, under the PI's D26 of 26 November, D5-01; from
    each plan's summary, no reply text read):**
    - plan `203c4821` (P-a), the reworded question at none on every card: 288 of 288 correct, no failed attempt;
    - plan `2a8c3ecf` (P-d), the full battery at Luna's default: 1,008 of 1,056 correct (95.5%), no failed attempt;
      every item kind 100% except the old legal question on the four choose cards;
    - plan `93d860c5` (P-bc), the choose cards, every kind, three repeats, at medium: 895 of 960 correct (93.2%); the
      reworded question 192 of 192; every other kind 100% except the old legal question. Two attempts failed on a
      connection reset (curl exit 35) and were retried; neither is counted as a reply.
    - The reworded question ran only at none and medium; the default run had no `legal_menu` items.
  - **The old legal question's misses (a result, not a fault of the instrument):**
    - every miss is a "no" to an item whose true answer is yes, on a choose card: 48 at default, 65 at medium. Every
      item whose true answer is no (an off-menu price) was answered correctly, on every card at every setting;
    - by side, on the choose cards (the `code` cards scored 100% on every side):

      | Question, setting | Off-menu (no) | Gaining (yes) | Losing (yes) |
      |---|---|---|---|
      | old legal, default (4 choose cards) | 64 of 64 | 16 of 48 | 0 of 16 (0 of 4 on each card) |
      | old legal, medium (choose) | 48 of 48 | 10 of 36 | 0 of 12 |
      | old legal, medium (choose, rules stated) | 48 of 48 | 19 of 36 | 2 of 12 |
      | reworded, none (choose cards) | 64 of 64 | 48 of 48 | 16 of 16 |
      | reworded, medium (both choose cards) | 96 of 96 | 72 of 72 | 24 of 24 |

    - So on the choose cards Luna reads "legal" more narrowly than the menu. It never accepts a legal price that
      loses money (2 of 40 over both settings), and it rejects most of the gaining ones as well. Asked about the menu
      directly, it answers every item correctly. Read with the cards' instruction to choose the price that maximizes
      earnings, this bears on the ZI-C against ZI-U contrast: ZI-U's menu includes losing prices that the model may
      treat as not on offer. Both questions are reported, by side, beside the results.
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
  (25 November 2026) meets X9 with **the Experiment 2 card screen** (`experiments/exp2/card_screen.py`, built on
  25 November 2026, not yet run). It is not Experiment 1's reliability screen. It runs each frozen cell's card, at the
  cell's own setting, on a fixed panel of synthetic states disjoint from the run world, and checks the replies for
  delivery: on the menu, parseable, no reasoning in a `none` cell, served by OpenAI as `openai/gpt-6-luna`. Each
  result is keyed to that card's `template_sha256`. It runs after the freeze and before the planning pilot. It checks
  delivery, not comprehension.
  - **Report-only (D3-01, the PI, 25 November 2026):** reported per cell, gating nothing. A gate's pass rule (D3-02)
    is therefore moot.
  - **The screen and X26 (D3-03):** reasoning found in a `none` cell during the screen counts toward the X26 breach
    evidence, beside the planning pilot's count (none; §9). X26's threshold was replaced by the breach rule (D5-19, §9).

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

  If the X23 fallback drops the rules-stated pair, the two remaining contrasts are tested at 2.5% each (§2, D3-15).
- **Error control.** Each family holds its own 5% familywise error. The two families together can therefore reach
  about 10%.
- **The reasoning-on minus reasoning-off difference** in each of the four cells is shown with its interval and not
  tested. It stays out of both families (the operator and the PI, 24 November 2026).
- **Block sets (X27, B(a), the PI, 24 November 2026):** each family's own contrasts use all of that family's complete
  blocks. Comparisons across families (the on–off intervals) use the blocks complete in both. The primary and
  secondary estimates may therefore rest on different block sets.
  - **Sensitivity analysis (D3-06, accepted by the PI, 25 November 2026):** since a breached or lost run leaves its
    block from that cell's family (X26, §9), each family's contrasts are also shown on the blocks complete in both
    families.
- **The test and intervals (D3-05, the PI, 25 November 2026, accepting the agents' proposal with two changes):**
  - the statistic is the paired difference per block (blocks share a seed, configuration `blocks`);
  - the test is a paired t-test on the per-block differences, with 98.75% intervals for the mean difference beside
    the Bonferroni-adjusted p-values (for the two secondary contrasts left at 2.5% each if the X23 fallback applies,
    97.5% intervals, to match their level);
  - the robustness check is a **sign-flip permutation test on the mean paired difference**, in place of the Wilcoxon
    signed-rank test (the PI: it tests the same mean, and it handles ties and zero variance on its own);
  - **the ZI-U contrasts:** LU-0 and LU-0-M are paired against ZI-U's own run in each block, not against the constant.
    In this world plain ZI-U trades every pair in every period, so its efficiency is 30/408 = 0.0735 on every seed so
    far (`experiments/exp2/evidence/probe_crn_divergence_2026-11-19.md`, 30 seeds). The PI: if ZI-U is constant the
    two are the same test, and if it isn't on some seed, the paired test is still right.
- **The permutation test's details, and the t-test at zero variance (D4-06, the PI, 25 November 2026: accepted;
  "its null is symmetry about zero, not only the mean"):**
  - **Resamples:** exact enumeration of all 2^k sign assignments when a contrast has k ≤ 20 non-zero paired
    differences; otherwise 100,000 random sign assignments drawn with replacement, the p-value being (1 + the number at
    least as extreme, in absolute mean) / (1 + 100,000), two-sided. At 100,000 resamples a p-value near 1.25% carries
    a Monte Carlo standard error of about 0.035 percentage points. An alternative is 1,000,000 resamples.
  - **The seed rule:** one integer fixed and recorded in the registration at the freeze, before any confirmatory run:
    **20261201** (D5-21, the PI, 1 December 2026; a date chosen before any confirmatory data existed).
    For each contrast, the bytes are the UTF-8 encoding of `"<integer>|<contrast name>"` (for example
    `"<integer>|LU-0-M vs ZI-U"`); the seed is the first 8 bytes of their SHA-256 digest, read as a big-endian unsigned
    integer; the generator is NumPy's PCG64 with that seed. Each contrast's draws are then fixed, independent of the
    order the contrasts are computed in, and reproducible from the registration alone.
  - **Which test decides:** the paired t-test decides each contrast. A disagreement with the permutation test is
    reported, not acted on.
  - **What the permutation test's null is:** a sign-flip test assumes the paired differences are symmetric about 0
    under the null, a stronger hypothesis than an equal mean; that is stated beside its results.
  - **Zero differences and zero variance:** a zero difference flips to itself, so ties need no rule. If every paired
    difference of a contrast is equal, the t statistic is undefined: the mean difference is reported, its interval is
    that single value, labelled "degenerate", the t-test is reported as undefined, and the permutation p-value (1 when every difference is
    zero) is the contrast's result.
- **Sensitivity parameters (E-PAR-01; D3-12, the PI, 25 November 2026):** none. The reason: the question is Luna
  against its rule in one fixed market, so `quote_turns_per_period` (20), `quiescence_ticks` (8), the price grid's
  step (5) and the 64-token cap stay fixed, and no sensitivity analysis over them is registered.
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
- **Counts (X15):** fixed before any confirmatory run, with a floor of 100 runs per cell; set at 175 blocks
  (below). The procedure (D3-13, accepted by the PI on 25 November 2026, with two additions (three requests)):
  - the contrast with the largest required n sets the count;
  - the variance is that of the paired differences (the registered contrasts are within-block; DESIGN-E2-13 §12),
    with each cell's own variance shown beside it;
  - a variance estimated from 10 blocks is noisy, so the count uses an upper confidence bound on it, not the point
    estimate;
  - the PI's additions: the bound's confidence level is fixed now, the count allows for expected losses, and the
    registration says whether a reasoning-on contrast may set the count for all twelve cells. The three proposals
    follow.
- **The counts (EP8, accepted by the PI on 30 November 2026, D5-18): 175 blocks**, every block running all twelve
  cells. From the planning pilot's ten blocks (k = 10 in every family; every block complete in every family, so each
  L_f takes its 5% floor): the primary family's largest n is 166 (LU-R against LU-0; SD of the paired differences
  0.0778, σ_U 0.1144), so ⌈166/0.95⌉ = 175; the secondary family's is 135 (LC-R-M against LC-0-M), 143 blocks. The
  per-contrast SDs, bounds and counts are in `experiments/exp2/evidence/planning_pilot_2026-11-30.md`.
  - **A full stop and the count:** a full stop abandons every block in flight, up to 12 at the PI's level, and
    abandoned blocks are outside L_f by design (above). One full stop could therefore leave about 163 complete blocks,
    below 166. Unless the runs resume under the PI's replacement rule, the achieved power is then reported, for each
    contrast at its family's achieved number of complete blocks, at its registered α, with the pilot's σ_U, by the
    paired t-test's power at 3 points (`experiments/exp2/planning_counts.py`, `t_power`).
- **The upper bound's confidence level (D4-02, the PI, 25 November 2026: (a), 90%):** a one-sided 90% chi-square upper
  bound on each contrast's SD of paired differences, σ_U = s·√((k − 1)/χ²_{0.10, k−1}), where s is the pilot's SD and
  k the number of pilot blocks complete for that contrast's family. The count is then n = ((z_{1−α/2} + z_{0.80})·σ_U
  / 0.03)², rounded up, with α the contrast's registered level (1.25%, or 2.5% under the X23 fallback), and raised if
  needed until the paired t-test's power at n, computed with the t distribution, reaches 80%. At k = 10 the bound is
  1.47 times s, so n is about 2.16 times the point-estimate count. Since the count is the largest over several
  contrasts, each with its own 90% bound, the count as a whole is more conservative than any single bound's level.
- **The allowance for losses (D4-03, the PI, 25 November 2026: (a), with one addition):** a block leaves a family when
  one of that family's runs is lost to the provider (after its resumes) or breached (X26). Count = max over the families f of
  ⌈max(n_f, 100)/(1 − L_f)⌉, so the floor of 100 is met by complete blocks, where n_f is family f's largest required n
  and L_f the larger of the pilot's share of blocks lost to family f for those two causes and a floor of 5%. Blocks
  abandoned at a full stop are not counted in L_f: a full stop halts the experiment and is reported apart (X19). There
  is no top-up: if the confirmatory runs lose more than L_f, no blocks are added, and the achieved power is reported.
  - **The PI's addition: abandoned blocks are replaced.** If the confirmatory runs resume after a full stop (which
    needs the PI's ruling, X19), every block the stop abandoned is replaced by a new block, numbered after the plan's
    last block. The abandoned blocks are still not rerun and still count for no family.
    The PI: "Replacing every abandoned block depends on no outcome, and without it one full stop with twelve blocks
    in flight could cost about an eighth of a count of 100, with nothing in the allowance to cover it." In the code,
    a resume after a full stop is a new plan: its blocks are the old ones plus the replacements, each block's seed
    follows from its number (`block_seed`), the blocks already on disk are skipped, and the approval names the new
    plan's hash and records the PI's ruling (`resume_after_stop`).
- **Which family sets the count (D4-04, the PI, 25 November 2026: (a)):** every block runs all twelve cells, so one
  block count serves both families, and the largest n over both families' contrasts sets it. X15 asks for a 3-point
  minimum detectable effect at 80% power for each registered contrast, and the secondary family is registered with
  its own 5% (X16 as amended). The cost: if a reasoning-on contrast
  sets the count, every added block costs all twelve cells, a worst case of about $36.32 a block at the pilot's
  worst case (§11), most of it the four medium cells, and up to about 2 hours for each medium run's worst case
  (`../../integration/exp2-x23-reasoning-arm/DESIGN.md` §6), plus up to 42 minutes of resume pauses.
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

- **The drift analysis (D5-07, the PI, 28 November 2026), registered beside the X19 quote, which stays as it is:** it
  uses each call's actual send time, so time the operator paused the runner (below) doesn't count as drift, and it
  adds a sensitivity check that drops the blocks a pause split. It stays exploratory.
  - **A split block:** a block is split by a pause when at least one of its calls has a req.wall before the pause
    starts and at least one has a req.wall after it resumes (times from pauses.jsonl). This applies to every pause (the
    PI's ruling D5-07 approved dropping 'blocks split by a pause'), and pauses over 2 hours are also reported on their
    own. The check re-fits the exploratory drift model without those blocks and reports both fits; it doesn't touch
    the confirmatory contrasts or completeness (X17).
  - D5-07 replaces X19's 'each run's start time' as the drift model's time variable with each call's actual send
    time; X19's hashed wording is unchanged.
- **A fault (D3-09, the PI, 25 November 2026), registered beside the X19 quote, which stays as it is:** a fault is an
  error that is not one of X19's stops, such as a code error. A fault calls a full stop, so every block in flight
  counts for no family, not only the fault's block, and each is reported apart, by cause, and is not rerun. The code
  states it as `STOPPING_RULES['fault']` in `../sim/ac_sim_exp2.py`, and `run_blocks` enforces it: the fault calls the
  gate's full stop, and every block still open is then abandoned. (The PI read the code's line numbers before E2-14
  moved them.)
- **A control mismatch (X20) is also a full stop:** in `run_blocks`, a `ReplayMismatch` when a block's X20 controls
  are checked calls the gate's full stop, so every block in flight is abandoned and counts for no family, and the
  experiment halts until the mismatch is explained.
- **The planning pilot as two parallel sets of five blocks (X29, adopted by the PI on 25 November 2026, worded as
  the code has it):** the operator (25 November 2026, under X28) runs the pilot's ten blocks as two sets of five in
  parallel, under one plan, one ledger and one cap, each set with its own gate. Registered beside the unchanged X19
  quote, in the PI's words:

  > In the planning pilot, a breach stops the set it happened in; any other full stop stops both sets.

  - So a provider change, a cost above its reservation, a fault, a control mismatch, the drain's limit and the cap
    each stop both sets, as X19 has it; only a breach is confined to its own set, and the other set runs on under the
    same cap.
  - **The code:** the plan's hashed `sets` value (`pilot_plan(..., sets=2)`; `pilot_sets` interleaves the ten blocks,
    1, 3, 5, 7, 9 and 2, 4, 6, 8, 10); the sets share one `StopGroup`; a pilot breach calls `full_stop(reason,
    own_set=True)`, which reaches the other set only while `llm.concurrency.x29_adopted` is false; every other full
    stop reaches both sets. The configuration now sets `x29_adopted` to true.
- **The drain's limit (the PI, 24 November 2026):** long enough for the open blocks to finish at the worst case. The
  confirmatory plan is not ready unless `llm.concurrency.drain_deadline_hours` covers its computed worst-case drain
  (`worst_case_drain_hours` in `../sim/ac_sim_exp2.py`: the open blocks' LLM runs at their worst case shared among the
  workers, plus the longest single run); the operator sets the per-call time bounds at the freeze, from the throughput
  probe (X28). **Set at the freeze (D5-11):** the probe's worst observed seconds per successful call, 15.031 s at
  `none` and 35.829 s at `medium` (the X27 probe at plan `0d2082c1`), **provisional**, because the probe reached only
  early periods: they are re-derived from every period of the planning pilot's runs, and the larger value is set
  before the counts.
  - **Re-derived at the counts (D5-17, the operator's, accepted by the PI on 30 November 2026, D5-18):** the larger
    of the probe's value and the planning pilot's 99.9th percentile per setting, over every period of all ten blocks
    (74,416 reasoning-off and 49,805 medium successful calls): **15.031 s at `none`** (the pilot's p99.9 was 14.362 s)
    and **36.352 s at `medium`**. A departure from "the worst observed" (§12).
  - **The PI's limit and level (D5-18; the PI's ruling of 29 November 2026):** `drain_deadline_hours` **96**, with
    **12 blocks in flight**. The worst-case drain at 48 workers with 12 blocks is **88.4 hours**, within 96.
  - **If the re-derived bound breaks the limit (approved by the PI, D5-18):** if the bound re-derived from the
    planning pilot puts the worst-case drain past the limit, B drops, before the counts, to the largest value whose
    drain fits. At the bounds above it does not: B stays 12. The code already refuses such a plan: it is not ready while `drain_deadline_hours` is below its
    computed worst case (`tests/test_exp2_confirmatory.py::test_the_drains_limit_covers_its_worst_case` and
    `::test_a_rederived_bound_past_the_drains_limit_refuses_the_frozen_plan`).
  - Under D3-07 (below) the worst case also counts a run's resumes and their pauses. Time the operator has paused the runner (below) does not count toward the limit (D5-04).
- **The operator's pause (E2-15; the PI, 28 November 2026, D5-04–D5-08):** the operator may pause a paid run so that
  the network can be changed with no call in flight. While it is paused, no new block opens, no queued run starts,
  and every run waits before its next call; the calls already out finish. A pause only delays calls: none is skipped,
  repeated or changed, and it adds no failed attempt, resume or provider stop. Registered:
  - **Paused time is excluded from the drain's limit (D5-04).**
  - **When (D5-05):** only for a network or infrastructure change, never in response to results, breaches, retries
    or provider errors. Each pause is logged with its reason (network-change or infrastructure), its wall times, and
    the runs that waited.
  - **Long pauses (D5-06):** a pause over 2 hours is flagged for the drift analysis; one over 24 hours needs the
    PI's word before the run resumes. Which calls, runs and blocks a pause affected is derived from the calls' send
    times (req.wall) and pauses.jsonl, as above; the mark the runner adds to a waiting run's journal is only a
    convenience, and not every affected run carries one.
  - **Departures:** the summary counts a pause whose reason is unknown (D5-05), and a resume of a pause over 24 hours
    without the PI's word recorded (D5-06; for instance PAUSE removed by hand), as departures.
  - **The pinned endpoint (D5-08):** a resume is refused if OpenRouter's listing for the pinned endpoint no longer
    matches the frozen snapshot, until the PI rules.
  - **A full stop still ends the run during a pause:** every run stops at once, as X19 has it.
  - A run waiting out a provider-stop resume's pause (D3-07) when the operator pauses resumes after at least its pause.
  - **The code:** `OperatorPause` and `STOPPING_RULES['operator_pause']` in `../sim/ac_sim_exp2.py`; the configuration's
    `llm.pause` (`exclude_from_drain_deadline` true, `drift_flag_after_hours` 2, `pi_word_after_hours` 24); the
    operator's scripts `scripts/operator/exp2-pause.sh` and `exp2-resume.sh`; every pause, resume and stop is recorded
    in the run's `pauses.jsonl` and its summary. The confirmatory plan is not ready unless `llm.pause` names all
    three values.
- **B and W (X27):** a separate throughput probe finds the highest clean level (no run stopped by a provider error,
  and fewer than 1% of attempts retried). The planning pilot and the confirmatory runs use that level, fixed at the
  freeze; in the pilot, run as two sets under X29, the level is split between the sets. If the pilot shows it isn't clean, it may be lowered, never raised, before the counts are set.
  - **The probe's result (plan `0d2082c1`, 28 November 2026):** every stage clean (8, 16, 24, 32 and 48 workers); the
    highest clean level is 48 workers with 12 blocks in flight.
  - **The confirmatory level (the PI, D5-18; his ruling of 29 November 2026):** 48 workers with **12 blocks in
    flight** (`llm.concurrency.confirmatory`), the probe's clean level, with the drain's limit raised to 96 hours
    (above). The operator's lowering to 3 blocks at the freeze (D5-11) is superseded; the move from 3 to 12 is a departure the
    PI approved (§12, item 1).
  - **The planning pilot held the level clean:** 71 retried attempts in about 124,000 calls (0.06%), every one
    answered; no run stopped by a provider error.
  - Twelve blocks hold up to 144 LLM runs, so W = 48 binds: runs queue for workers, in plan order.
  - **The probe's design (X32, the operator's under X28, adopting the PI's three requests of 25 November 2026):** each
    stage is held for 20 minutes, starting new work as runs end; the load is the pilot's mix, as whole blocks (eight
    reasoning-off LLM runs to four at medium; blocks in flight = the level divided by four); a failing stage is
    retested once before it caps the level; if the first stage fails twice, no level is clean and the probe stops and
    reports; a run that needs any resume is not clean. Its ceiling is $570: the dry run's worst case, $517.02, plus 10%
    (the operator, 25 November 2026). This supersedes the five-stage design on the four medium cells and LC-0, and
    its $160 ceiling. The probe's plan still needs the PI's D26 against its hash.
  - **Blocks in flight (X31):** see §11. With four medium runs to a block, the probe's level of 48 ran twelve blocks
    in flight; the confirmatory runs use twelve (D5-18, above).
- **Provider errors (X17; D3-07, the PI, 25 November 2026):** a run stopped by the provider is **resumed from its
  journal, never rerun**: a resume repeats no recorded call and redraws nothing.
  - **The limit:** up to three resumes, each after a pause, since a resume right after an outage will often fail
    again. The pauses are 2, 10 and 30 minutes (the operator's, under X28), 42 minutes in all, and must fit within the
    drain's limit.
  - **When they run out:** the run is lost. Its block leaves only the families that need that run; it is not a full
    stop. Losses are reported by cell and cause.
  - **The code** (E2-14): `CONFIRMATORY_RETRIES` and `PILOT_RETRIES` are 3, the pauses are `llm.resume.pauses_s`
    = [120, 600, 1800] seconds in the configuration, counted in the drain's worst case, and
    `STOPPING_RULES['provider_stop']` reads: "resumed on the same seed from its journal, never rerun, at most
    CONFIRMATORY_RETRIES times, each after its pause (llm.resume.pauses_s), within the drain's limit; then the run is
    lost, its block leaves only the families that need it, and losses are reported by cell and cause (X17; the PI,
    D3-07)".
  - If the budget or a rate limit ends the experiment early, a partial block is reported apart, and the achieved power
    is stated.
- **Breaches (X26):** a breach is a reply carrying reasoning in a reasoning-off cell. Breaches are counted for each
  cell over every run, including runs in blocks a full stop abandoned. **In the confirmatory runs the breach rule below
  (D5-19) governs:** a breach costs a reply, not a run, and a cell past the PI's threshold stops its run and halts
  the runs. **Under mode `stop`, and in the planning pilot and the probe,** draft 5's rule holds: the breached run is
  never rerun, its block leaves that cell's family only, and dropping a breached block from a family assumes that
  whether a run breaches does not depend on its outcome (the results say so); a run stopped past the PI's threshold
  is treated the same way.
  - *Draft 5's rules (D3-08), replaced for the confirmatory runs by the breach rule below (D5-19); kept for the
    record:*
  - **The unit (D3-08, the PI, 25 November 2026):** the share of a cell's runs breached, since a breach costs a run.
  - **What "undelivered" does (D3-08):** an undelivered cell's contrasts are reported and flagged, and not counted as
    confirmatory findings. Its family keeps its alpha levels: the other contrasts are tested at their registered
    levels, with no reallocation.
  - **The evidence:** the planning pilot's breach count and the card screen's (D3-03, §7).
  - **The planning pilot:** no breach in 74,416 reasoning-off replies (a 95% upper bound of about 0.004% a call).
  - **The confirmatory rule (D5-19, the operator's proposal of 30 November 2026, approved by the PI on 1 December 2026
    with one change; it replaces X26's threshold, and X19's breach sentences apply only past it):** in the confirmatory
    runs a reasoning-off reply that carries reasoning is a failed attempt, never applied. Its receipt keeps the reply's
    metadata as evidence, every one is counted and reported by cell, and the call is retried under the infrastructure
    retries; when those run out the run takes the provider-stop path (resumed from its journal, then lost).
    - **The PI's change:** once a cell's breach receipts reach **3** and exceed **0.1%** of its receipts (in the
      invocation), the run stops as X19 and X26 have it: the runner drains and halts until the PI rules. So retrying
      cannot hide a provider that has switched reasoning on. The count of 3 is the operator's, on the PI's point that
      one stray reply early in a cell would pass 0.1% by itself.
    - **What it assumes:** an accepted reply is conditioned on carrying no reasoning. Given the pilot, the effect is
      negligible; the results report the counts by cell.
    - **Scope:** the confirmatory runs only; the planning pilot and the probe kept any breach a full stop.
    - **Counted per invocation:** the threshold's counts restart when the runner is invoked again (after a stop or a
      resume of the runner), so breaches spread across invocations may not reach 3 in any one of them. Every breach is
      still counted and reported by cell from the journals (`breach_retries_by_cell`), over all invocations.
    - **The code:** `llm.breach_policy` (`mode` retry, `halt_share` 0.001, `halt_min` 3) and
      `STOPPING_RULES['breach_retry']` in `../sim/ac_sim_exp2.py`; the summary's `breach_retries_by_cell`. Mode `stop`
      restores the registered rule.
- **Medium replies that report no reasoning (X30, decided by the PI on 25 November 2026: the reply-level share).**
  Nothing in draft 3 covered a medium cell whose effort is not delivered (the PI, 25 November 2026). Registered:
  - **Definition:** a medium reply's effort is not delivered when `reasoning_present` is false or `reasoning_tokens`
    is reported as 0 (the reply metadata the reasoning-off cells' breach check reads, `reasoning_breach` in
    `baseagent/production/decider.py`). A reply with `reasoning_tokens` absent, and `reasoning_present` not false, is
    a possible reporting artefact: it is tallied separately and not counted as undelivered.
  - **The rule:** such a reply is recorded, not a breach; the run goes on and its replies are used as they are. Unlike
    a breach (D3-08), an undelivered medium reply doesn't cost a run. A medium cell is undelivered when its measure
    (below) is above **1%** (D5-20, the PI, 1 December 2026); the effect is as in D3-08:
    the cell's contrasts are reported and flagged, and not counted as confirmatory findings.
  - **The measure (the PI's choice):** the reply-level share, such replies as a share of the cell's medium replies.
    Draft 5's X26 counted runs because a breach cost a run (D3-08); an undelivered medium reply doesn't cost one.
  - **What the planning pilot measured (30 November 2026):** LC-0-M 8 of 14,470 replies (0.055%, in 5 of its 10
    runs), each with `reasoning_present` false and `reasoning_tokens` 0; LU-0-M, LC-R-M and LU-R-M none; no reply with
    `reasoning_tokens` absent. Reasoning tokens per reply, p1 to p99, about 28 to 2,060. The threshold is about 18
    times the worst cell.
  - **What the planning pilot was to measure,** per medium cell: replies with `reasoning_present` false, replies with
    `reasoning_tokens` reported 0, replies with it absent (apart), their shares of the cell's replies, the share of
    runs with any and each run's own share, and the distribution of reasoning tokens per reply.

## 10. Controls (X20)

- **(a) Obedient exact replay** and **(b) the minimal-harness placebo**, on every seed of every block. Each must match
  the plain rule runs exactly. Any mismatch is a full stop (§9): every block in flight counts for no family, and the
  experiment halts until it is explained. The reversed cells are
  matched against their own plain twin (`menu_order="descending"`), which reproduces them exactly
  (`tests/test_exp2_driver.py::test_x20_obedient_and_placebo_controls_equal_their_plain_twins_in_every_cell`).
- Under `choose`, (a) executes the card's code. (b) needs aligned draws: under live draws it has no rule value to
  return.
- The reasoning-on cells' (a) and (b) duplicate the matching reasoning-off cells' exactly, since no model is called:
  they test the configuration's plumbing, not the medium path (configuration, `cells_note`).
- **(c) Random and informed controls,** as in Experiment 1: ZI-C, ZI-U, TAKE, ZIP, ZIP-posted, ZIP-tuned and GD. They
  run on every block's seed (configuration, `controls.other_rules`), and in the code a block counts for a family only
  when they have all finished (`required_arms`). X17's amended wording names the cells, twins and controls without
  saying whether (c) is included. **Confirmed (D3-10, the PI, 25 November 2026):** a block needs the (c) controls
  finished to count for a family, as the code has it.

## 11. Spend

- A paid run needs the D26 approval with a spend cap per run, and the operator's go for that run.
- **Caps per setting (X28, the operator's):** each setting has its own cap per run (`settings.<s>.cap_usd_per_run`),
  at least that setting's worst-case run and at most `spend_cap_usd_per_run`, set at the freeze from the confirmatory
  dry run. The approval names them. The medium cells' worst case per run comes from that dry run.
  - **Set at the freeze (the operator, D5-12):** `none` $1.10 a run (its worst-case run is $1.01, on a rules-stated
    card; $0.53–$0.57 on the others), `medium` $7.50 (worst case $7.06 on a rules-stated card, $6.62 on a no-rules
    one), and `spend_cap_usd_per_run` $7.50. Each worst case is 3,000 calls at the cell's dearest call.
- **The planning pilot's ceiling (X25, amended 25 November 2026):** `PILOT_CAP_CEILING_USD` = $380 (the operator's
  picker, 25 November 2026; from $350). It covers the worst case of 10 blocks with four cells at medium, **$363**
  ($36.32 a block, the PI's trace in `../../integration/exp2-x23-reasoning-arm/DESIGN.md` §6, every cell at the dearest
  card in its setting), with about 5% margin. Each pilot plan's approved cap, at or below the ceiling, stays the binding
  limit, and under X29 the two sets share this one cap.
  - *Explanation, not a correction:* `pilot_plan` (`../sim/ac_sim_exp2.py`) prints $327.27 for ten blocks ($32.73 a
    block) because it prices each cell at its own card. The ledger reserves each call's own worst case before it is
    made and settles at the reported cost.
- **Blocks in flight (X31, the operator's under X28, 25 November 2026, on the PI's point about speed):** the
  configuration's bound on blocks in flight (`llm.concurrency.max_blocks_in_flight`) is 12 (E2-14; 4 in draft 3's
  configuration), hashed into the plan's shape. The confirmatory value (`llm.concurrency.confirmatory.blocks_in_flight`)
  is 12, the PI's (D5-18; §9), at the bound. The pilot was planned with five blocks in flight per set, as two sets
  (X29, adopted); it ran with one block in flight per set and 24 workers per set (D5-16, §12). The reason: five per set, two sets, ten in flight in all, so a breach loses at most five
  blocks (any other full stop still stops both sets), and with workers = the level/2 per set about 40 of 48 runs are busy
  at steady state. The pilot's level is the probe's clean level, split between the sets. A full stop loses every block in flight (X19, D3-09), so more blocks in flight put more spend at
  risk of counting for no family; each call's worst case is still reserved in the ledger before it is sent.
- **Upper bound for the reasoning-off cells only** (`experiments/exp2/evidence/probe_crn_divergence_2026-11-19.md`,
  at Luna's frozen `openai` tariff, $0.10 per million prompt tokens and $0.50 per million completion tokens, with
  bytes as an upper bound on tokens): at most 3,000 calls per run. That is about $0.45 per run on a no-rules card and
  $0.76 on a rules-stated card, or about $420 for 8 cells × 100 runs. It excludes the medium cells. (An earlier,
  token-based estimate, kept for the record; the binding worst cases are the dry run's above, priced at each card's
  dearest call.)

## 12. Deviations

**How a departure from this registration is handled** (the agents' proposal, accepted by the PI on 25 November 2026
with one addition, D3-11):
- **Recorded:** each departure is written to a deviations log beside this file, with the date, what departs from
  which section, why, and who found it, before any affected run continues where that is possible. **The PI's
  addition:** the log says whether each departure was found before or after any outcome data from the affected cells
  were seen.
- **Approved:** the PI approves each departure in writing, dated, before results that depend on it are analysed; a
  departure that changes a registered contrast, setting, stopping rule or count also needs a new registration
  version.
- **Reported:** every departure is listed in the results, with its date and approval, and its effect on the analysis
  stated.

**Departures recorded** (each found before any confirmatory run, so before any outcome data from the confirmatory
cells existed; D3-11):
1. **Blocks in flight: lowered to 3 at the freeze, then set to 12 by the PI** (§9, X27, X19). Found 28 November 2026
   by the operator at the battery freeze: at the probe's clean level of 12 blocks the worst-case drain (87.6 hours)
   passed the 48-hour limit, so the operator set B to 3 (D5-11). The PI's ruling dated 29 November 2026 (D5-18) raised
   the drain's limit to 96 hours and set B to 12, the probe's clean level. X27 lets the level be lowered, never
   raised, before the counts, and X19 fixes B at the freeze; moving B from the frozen 3 to 12 is therefore a departure,
   approved in writing by the PI (relayed; to be confirmed by his D26), made before the counts were set. Effect: up to 12
   blocks can be lost at a full stop (§9).
2. **The per-call bound at the 99.9th percentile, not the worst observed** (§9; D5-17, the operator's, 30 November
   2026, accepted by the PI the same day, D5-18). Found when the pilot's maxima (80.1 s reasoning-off, 94.7 s medium:
   a 60-second client timeout followed by a retry) made the drain fail at every B (133 hours at 3 blocks, 97.5 at 1).
   The reason: the drain's worst case already assumes every run makes all 3,000 of its permitted calls (the pilot's
   longest used 1,546), each at the bound; with the maximum it would put one reasoning-off run at about 67 hours,
   where the pilot's longest run took about 3.8 hours awake. Effect on the analysis: none (the bound sizes the drain,
   not any contrast).
3. **The pilot's timings exclude a machine sleep** (§2, §9; found by the operator on 30 November 2026). The operator's
   Mac ran out of battery and slept from 03:19:43 to 06:41:11 EST on 30 November, while the planning pilot ran. Six
   medium calls in flight failed on waking and were retried and answered; no run was lost and nothing was breached.
   It was not an operator pause (D5-05) and no network was changed by the operator. The six calls are left out of the
   per-call bounds, and the window is subtracted from run times for the calendar. **A requirement for the confirmatory
   runs:** mains power and a held sleep assertion for the whole run, to be checked by the confirmatory launcher (EP10)
   before the run starts; the launcher is written and reviewed before the PI's D26.
4. **The X23 calendar's level is 48 with 12 blocks, not the 48 with 3 that D5-15 fixed** (§2). D5-15 chose "the runs'
   level", fixed before the pilot so its times could not steer the cut, and the PI could overrule it until the
   pilot's times were read (D5-15). The PI's ruling set the runs' level at 12 blocks (D5-18).
   - **When the ruling was sent.** The PI sent it on 29 November 2026 at 08:29 EST, and the operator answered it at
     09:08 (the PI's account, 1 December 2026).
   - **The record on file.** The status report committed that evening, `809fcc60` (29 November, 23:00 EST), records
     the ruling, with the re-derivation from the pilot's runs still to come. That report dates its contents in UTC,
     which is why the ruling was earlier dated here to 30 November.
   - **When the pilot's times were read.** The pilot was still running on the morning of 30 November (item 3), and
     its times were read that day, for the bounds and the counts (D5-17, EP8).

   So the ruling came before the pilot's times were read, within D5-15's provision. It is listed here because it
   changes the level D5-15 fixed. The cut is also the same at either level (11.7 days at 3 blocks, 3.6 at 12, both
   under four weeks).
5. **The planning pilot ran one block in flight per set** (§11; D5-16, the operator, 29 November 2026), not five: 24
   workers per set, 48 in all, two blocks in flight, within the frozen level. `--workers` and `--blocks-in-flight`
   are not hashed into the pilot's plan. Effect: the pilot took longer (about 24 hours); its variances and per-run
   times are unaffected, and the calendar is simulated from per-run times, not the pilot's elapsed time.
6. **The breach rule for the confirmatory runs** (§9; D5-19, approved by the PI on 1 December 2026 with his threshold).
   It replaces X26's threshold, and X19's breach sentences apply only past the threshold. X19's hashed wording stays
   as it is; the change is registered beside it, as D3-09 and D5-07 are.

## 13. Open items

All of draft 5's open items are decided: the X23 calendar's level and the PI's written approvals of the rules in §2
and §9 (D5-15, D5-18); the counts, 175 blocks (D5-18); X26, replaced by the breach rule (D5-19); X30, 1% (D5-20);
X23's fallback, all four medium cells kept (§2); the seed rule's integer, 20261201 (D5-21).

**Before the confirmatory runs:**
1. the confirmatory launcher (EP10), written and reviewed, with its checks for mains power and a held sleep assertion
   (§12, item 3);
2. the PI's own D26 for the confirmatory plan (its hash and cap), which also names D5-19–D5-21 and confirms the
   departures in §12, since those answers reached the operator relayed (@security, 1 December 2026).

**Deferred:** X6's pass rule, until models are added.
