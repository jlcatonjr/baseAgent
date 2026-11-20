# Experiment 2: registration draft (skeleton, from the PI's answers of 19 November 2026)

*Draft 2 · 19 November 2026 (the PI's second reply) · not registered · the plan is P01 (`../../integration/remaining-items-2026-11-16/`)*

This draft lays out the PI's answers to X1–X22 (record: `decisions.csv` in that folder; his email:
`../../integration/kevin-answers-2026-11-19/kevin-email-2026-11-19.md`) as the sections a registration needs. **OPEN**
marks what is not yet decided. Nothing here comes from Experiment 1's LLM-arm results (D9). Experiment 2's runs are
never pooled with Experiment 1's prose-prompt runs.

## 1. Question and target patterns (E-DOC-04)

A1's question, "do LLM traders act like zero-intelligence traders", asked with the ZI trader's own information. Each
LLM trader is handed its rule's code (`ZIC.quote`), its own inputs (role, valuation, menu), the payoff code
(`ZITrader._settle`) and an objective. The contrast with the rule arm shows what goal-directed choice adds to that
information (proposal of 27 October, §4.1). The patterns to report are the efficiency difference from the rule arm,
the price path, and the no-quote rate.

## 2. Cells

Model: `openai/gpt-6-luna` only (X12). Institutions: ZI-C (the no-loss menu) and ZI-U (the unconstrained menu over
[10, 110]), crossed with four cards. That gives eight LLM cells (X1, X3, X7, X8):

| card | ZI-C | ZI-U | role |
|---|---|---|---|
| no rules: `cda.zi.<w>` | LC-0 | LU-0 | primary |
| rules stated: `cda.zi.<w>` with the extra `market_rules` | LC-R | LU-R | primary |
| neutral identifiers: `cda.zi.neutral.<w>` | LC-N | LU-N | diagnostic (X7) |
| reversed menu: `cda.zi.reversed.<w>`, `menu_order="descending"` | LC-V | LU-V | diagnostic (X8) |

Rule arms: plain ZI-C and ZI-U on the same seeds. The reversed cells' rule arms use `menu_order="descending"`.

**X21, ruled `choose` (the operator, 19 November 2026; the PI's question):** `<w>` = `choose`. The code is shown as it
runs, draw included, and the model chooses the menu price it expects to give the trader the highest earnings this
period, in place of the draw. The PI agreed the same day, and accepted the operator's caveat that asking for strategic
behaviour departs from the baseline measure: the baseline is the plain ZI-C and ZI-U rule arms. The operator retired
the third reading, the draw replaced by `return CHOICE`.

**The original random-draw wording is kept for comparison (the operator, 19 November 2026).** The `code` seams
(`cda.zi.code`, with and without the rules block, and its neutral and reversed variants) stay available, so results
can be compared between `choose` and the original reading, in which the model reports what the random draw returns.
Under `code`, `matched_rule` keeps its rule-following meaning. The PI wrote that the two card types in the pilot give
"a small look at what the code reading would have shown"; our reading, which the letter of 19 November asks him to
confirm, is that `code` is a pilot comparison and not registered cells. The reasoning pilot (X22) runs the October
`cda.zi` card (the code reading, without the X5 reset sentence and with the October instruction) beside
`cda.zi.choose`, so its comparison mixes the wording change with the instruction's. A clean look would add
`cda.zi.code`, which needs its own D26 approval.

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

## 4. Pins

- Each cell's card is pinned by seam, tools, extras, draws and `template_sha256` (`augment.script.pins`, P02). The
  hash covers the extra's code and its fixed wording.
- `menu_order` and `llm_seam` are run parameters, recorded in the run's metadata.
- Values are filled at freeze (X10) and minted into the Experiment 2 approval (P02, `require_paid_exp2`).
- **The release (the operator, 19 November 2026; revised the same day).** Two milestones:
  - baseAgent v1.2.0 is the framework release. It goes out as soon as its toolchain pins are ready, and the pilots
    don't wait for it.
  - The confirmatory runs pin whichever release first carries the production driver (P03), the frozen wording and
    pins, and the counts. The driver ships in v1.2.0; the wording, pins and counts are additions, which a 1.2.x patch
    may not carry (`STABILITY.md`; `release/1.2` takes fixes only), so that release is v1.3.0 (20 November 2026).
    They pin its tag and wheel, as Experiment 1 pinned its own.

  Runs made before that release (the reasoning pilot, the comprehension battery, the planning pilot) are pilots and
  are never pooled with the confirmatory runs.

## 5. Draws (X4b)

**Aligned** (the PI, 19 November 2026). He adopted the criterion stated before the probe ran, and the probe meets
it (`experiments/exp2/evidence/probe_crn_divergence_2026-11-19.md`). With the tool off the two modes give identical
market paths for every tool-free stub other than the placebo, and only aligned draws carry the rule's value, which
the placebo control (X20b) needs. `draws: "aligned"` goes into every cell's pin.

## 6. Sampling (X18)

- Temperature: none sent (Luna takes none). The provider's default applies and is recorded.
- Provider: OpenAI only (endpoint `openai`), with fallback off. Every reply's model and provider are checked, and the
  frozen snapshot's drift is checked before each stage.
- Output cap: 64 tokens if reasoning stays off. Replies that hit the cap are reported per cell.
- **OPEN, reasoning:** the reasoning pilot (X22; `experiments/exp2/reasoning_pilot.py`) has run
  (plan B, 1,650 calls; the PI's report: `../../integration/kevin-answers-2026-11-19/email-2026-11-20-plan-b-results.md`).
  The PI decides after the calls-file checks proposed in the round-3 letter (§3). If reasoning goes
  on, the output cap must be much larger, and P03's rule that a reasoning reply sets a run aside must change (a
  P03 change).

## 7. Validity checks

- **Comprehension (X6, X10):** a diagnostic, with each model's score reported beside its results, and results also
  shown for the models that pass. The battery is `experiments/exp2/comprehension_battery.py`: synthetic states
  disjoint from the run world, and items scored only against what each card states. The sequence: revise the
  wording, run the battery, allow one revision in response, rerun it, then freeze before any paid screen.
  **Deferred (the PI):** with Luna the only model, "the models that pass" selects nothing. Luna's score is reported
  per item type beside the uniform-guess baseline, and a pass rule is set in the registration that adds models.
- **Contamination (X7):** LC-N and LU-N, reported per model outside the primary family. The neutral card replaces
  the identifiers and the prose words that cue double auctions (the PI: both cue that literature).
- **Position (X8):** LC-V and LU-V as full market runs, plus the per-state sign test: for each state, the sign of
  the reply's menu rank under the reversed order minus its rank under the original order.
- **Index misreads (X11):** the share of usable replies that are also valid indices, per arm, model and role.
  Buyers' shares are an upper bound (the PI's note; X11-n, pending the operator's adoption).
- **Screens (X9):** new screens keyed to `template_sha256`. Experiment 1's prose screens don't transfer.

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
- **Secondary and diagnostic, unadjusted and labelled exploratory:** the price path, the no-quote rate,
  `matched_rule`, and cells N and V.
- **Notes for the analysis plan:**
  - In this world plain ZI-U trades every pair in every period, so its efficiency is a constant 30/408 = 0.0735
    (probe, 30 seeds). The LU-0 contrast is therefore against a constant, and its power rests on the LLM arm's
    variance alone.
  - Under the `choose` wording, `matched_rule` measures agreement with a draw the model cannot see. It is reported
    against its chance level (1/|menu| for a uniform reply) as a diagnostic, not as evidence of rule-following.

## 9. Replications, power and stopping (X15, X17, X19)

- **Power:** a minimum detectable effect of 3 percentage points of mean efficiency between any two registered cells,
  at 80% power, at the registered level.
- **Planning pilot:** on fresh seeds, never Experiment 1's. It estimates run-to-run variance only, and its runs are
  excluded from the confirmatory analysis.
- **Counts:** fixed before any confirmatory run, with a floor of 100 runs per cell. **OPEN:** the counts.
- **Blocks:** a block is one seed run in every cell. Each block runs as a unit with its cells in random order, and
  blocks run in sequence.
- **Stopping:**
  - only complete blocks enter the confirmatory analysis;
  - a run stopped by a provider error is retried on the same seed;
  - if the budget or a rate limit ends the experiment early, a partial block is reported apart, and the achieved
    power is stated.

## 10. Controls (X20)

- **(a) Obedient exact replay** and **(b) the minimal-harness placebo**, on every seed of every block. Each must match
  the plain rule runs exactly, and any mismatch halts the experiment until it is explained. The reversed cells are
  matched against their own plain twin (`menu_order="descending"`), which reproduces them exactly (tested).
- Under `choose`, (a) executes the card's code. (b) needs aligned draws: under live draws it has no rule value to
  return.
- **(c) Random and informed controls,** as in Experiment 1: ZI-C, ZI-U, TAKE, ZIP, ZIP-posted, ZIP-tuned and GD.

## 11. Spend

- A paid run needs the D26 approval with a spend cap per run, and the operator's go for that run.
- **Upper bound, before reasoning tokens** (probe, frozen tariff): at most 3,000 calls per run. That is about $0.45
  per run on a no-rules card and $0.76 on a rules-stated card, or about $420 for 8 cells × 100 runs.

## 12. Open items

- X18: reasoning, the PI's decision; the reasoning pilot (X22) is done, and its calls file is to be checked first.
- X15: the counts, after the planning pilot.
- X6: the pass rule, deferred until models are added.
- X11-n: the operator's adoption of the upper-bound note.
- E-PAR-01, the sensitivity parameters: none named yet.
