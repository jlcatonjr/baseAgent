# Experiment 2: registration draft 3, and what's still yours

**For:** Kevin. **From:** Jim, prepared with Claude, 25 November 2026. **Follows:** your emails of 24 November (the
eight answers, the X19 approval, the final wording and the conformance review). **The draft:**
`Projects/AgenticCapital/experiment2/registration/REGISTRATION_SPEC_DRAFT.md`, draft 3.

Kevin,

Here is the revised registration draft you said you'd read (your answer 8). It now follows your answers of 21 and 24
November. Nothing in it is registered yet. Where something isn't decided, the draft marks it OPEN and gives the
options; where we lean one way, we say so and why, but the choice is yours.

## What changed since draft 2

- **Cells (§2):** twelve. The four reasoning-on cells (LC-0-M, LU-0-M, LC-R-M, LU-R-M) at effort medium, sent
  explicitly, with the 4,096-token cap. Your fallback is stated: if the pilot's times make four unworkable, the
  rules-stated pair goes before the counts are set.
- **Release (§4):** v1.3.0 carries the driver, the frozen wording, the pins and the counts, and the confirmatory runs
  pin its tag and wheel. This supersedes my notes of 24 November, which said "v1.3.0 is being cut now" and put the rest
  in later 1.3.x releases: everything through the counts and the registration now ships in v1.3.0.
- **Sampling (§6):** X18 is decided (reasoning off, effort none, the 64-token cap); the medium cells as above; Luna's
  default is measured once by the battery and used by no cell.
- **Validity (§7):** the card frozen as it is (X10 amended); the battery's extensions you asked for; buyers'
  index-misread counts labelled as an upper bound (your note, which I've adopted); and X9 to be met by a planned card
  screen, described below.
- **Analysis (§8):** the registered secondary family, four contrasts at medium, 1.25% each; each family holds its own
  5%, so the two together can reach about 10%; the on–off differences shown with intervals, untested; and the two
  families may rest on different block sets.
- **Stopping (§9):** completeness counted by family (X17 amended); your final X19 wording quoted as hashed in the code,
  in place of "blocks run in sequence"; the drain's limit; the breach rule (X26); and the clean level, which may go
  down but never up (X27).
- **Spend (§11):** a cap per setting, set at the freeze, and the planning pilot's ceiling of $350.
- **New (§12):** a Deviations section, how a departure is recorded, approved by you and reported.

## The X9 card screen

X9 asks for new screens keyed to `template_sha256`. I've decided to build one, the Experiment 2 card screen. It is
planned, not yet built, and it is not Experiment 1's reliability screen. As designed, it runs each frozen card on a
fixed panel of synthetic states and checks delivery: replies on the menu, parseable, no reasoning where reasoning is
off, served by OpenAI as Luna. Each result is keyed to that card's hash. It runs after the freeze and before the
planning pilot. It checks delivery, not comprehension. Whether it gates anything is yours (questions 1 to 3).

## Your open items

**Open now:**

1. **X9, gate or report-only.** (a) report-only; (b) a gate on the planning pilot. *We recommend (a):* the pilot
   counts usable replies and breaches per cell anyway, and a gate would need a number with no data behind it yet.
2. **X9, if a gate: its pass rule.** (a) delivery failures only (provider, reasoning, parse); (b) also a share of
   usable replies, at a threshold you set.
3. **X9 and X26.** Does reasoning found in the screen count toward the breach evidence? (a) yes; (b) no.
4. **P-a, the reworded legal question at none on all 288 items.** (a) include; (b) the choose cards only, as you
   asked. *We recommend (a),* so the X6 scores don't mix two questions. This is our proposal, not your request.
5. **The test and intervals (§8).** Our proposal: the paired difference per block, a paired t-test with a Wilcoxon
   signed-rank test (or a block bootstrap) as the robustness check, and 98.75% intervals beside the adjusted
   p-values; plus what happens at zero variance or with ties. LU-0 and LU-0-M are one-sample tests against ZI-U's
   constant 0.0735. Accept, or change.
6. **A sensitivity analysis** of each family on the blocks complete in both families (§8). Accept or reject.
7. **The retry limit (§9).** The code resumes a run stopped by the provider once, from its journal; if that fails the
   run is lost and its block leaves the families that need it. That is our default proposal. Register the limit, what
   happens when it runs out, and resume or rerun.
8. **X26, the threshold's unit and its effect.** Unit: (a) breached runs as a share of a cell's runs; (b) breaches per
   call. If a cell is undelivered: (a) its contrasts aren't reported; (b) they're reported and flagged.
9. **A fault's block** (from my note of last night; control mismatches are not part of it, since X20 already halts on
   them). The code treats a fault as a full stop and drops its block from every family. (a) keep that rule and
   register it; (b) amend X19's wording to list a fault among the full stops; (c) follow X19's letter. *We recommend
   (a):* it fails closed.
10. **The (c) controls (§10).** The code needs them finished for a block to count. Confirm, or register otherwise.
11. **Deviations (§12).** Accept our proposed procedure, or change it.
12. **E-PAR-01, sensitivity.** Candidates: `quote_turns_per_period` (20), `quiescence_ticks` (8), the price grid's
    step (5) and the 64-token cap; or none, with the reason stated. For each you keep: registered or exploratory,
    which cells, and the added runs and spend, which need their own D26.

**Waiting for the planning pilot:**

13. **The counts (X15).** Our proposed procedure: the contrast needing the largest n sets the count, from the paired
    differences' variance, using an upper confidence bound because ten blocks give a noisy estimate.
14. **The X26 threshold's number,** as you said, from the pilot's breach count.
15. **The X23 fallback.** Who judges "unworkable", and by what threshold: (a) you, on the pilot's times; (b) a number
    fixed now; (c) me, as a scheduling matter. And if the pair is dropped, the secondary family's two contrasts:
    (a) stay at 1.25% each; (b) move to 2.5% each.

X6's pass rule stays deferred until models are added.

A reply in this form is all I need:

```
1 __   2 __   3 __   4 __   5 __   6 __   7 __   8 unit __, effect __
9 __   10 __   11 __   12 __
13 __   15 judge __, level __
```

Anything else in the draft you'd change, tell me and I'll revise it before the freeze.

Best,
Jim
