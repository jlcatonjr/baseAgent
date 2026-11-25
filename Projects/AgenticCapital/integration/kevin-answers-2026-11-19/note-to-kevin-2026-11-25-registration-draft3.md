# Experiment 2: registration draft 3, and what's still yours

**For:** Kevin. **From:** Jim, prepared with Claude, 25 November 2026. **Follows:** your emails of 24 November (the
eight answers, the X19 approval, the final wording and the conformance review). **The draft:**
`Projects/AgenticCapital/experiment2/registration/REGISTRATION_SPEC_DRAFT.md`, draft 3.

Kevin,

Here is the revised registration draft you said you'd read (your answer 8). It now follows your answers of 21 and 24
November. Nothing in it is registered yet: the counts and the breach threshold wait for the planning pilot, as you
said.

## What changed since draft 2

- **Cells (§2):** twelve. The four reasoning-on cells (LC-0-M, LU-0-M, LC-R-M, LU-R-M) at effort medium, sent
  explicitly, with the 4,096-token cap. Your fallback is stated: if the pilot's times make four unworkable, the
  rules-stated pair goes before the counts are set.
- **Release (§4):** v1.3.0 carries the driver, the frozen wording, the pins and the counts, and the confirmatory runs
  pin its tag and wheel. The old two-milestone text about v1.2.0 is gone.
- **Sampling (§6):** X18 is decided (reasoning off, effort none, the 64-token cap); the medium cells as above; Luna's
  default is measured once by the battery and used by no cell.
- **Validity (§7):** the card frozen as it is (X10 amended); the battery's extensions you asked for; buyers'
  index-misread counts labelled as an upper bound (your note, which I've adopted); and X9 met by a new reliability
  screen, described below.
- **Analysis (§8):** the registered secondary family, four contrasts at medium, 1.25% each; the on–off differences
  shown with intervals, untested; and the statement that the two families may rest on different block sets.
- **Stopping (§9):** completeness counted by family (X17 amended); your final X19 wording quoted as hashed in the code,
  in place of "blocks run in sequence"; the drain's limit; the breach rule (X26); and the clean level, which may go
  down but never up (X27).
- **Spend (§11):** a cap per setting, set at the freeze, and the planning pilot's ceiling of $350.

## The X9 screen

X9 asks for new screens keyed to `template_sha256`. I've decided to build one: each frozen card on a fixed panel of
synthetic states, checked for usable replies (on the menu, parseable, no reasoning where reasoning is off, served by
OpenAI as Luna), with each result keyed to that card's hash. It runs after the freeze and before the planning pilot.
As built it is report-only. Whether it should gate anything is yours (question 1).

## Your open items

1. **X9's screen.** Should it gate the planning pilot, and if so, on what pass rule? *Recommended: no gate,
   report-only,* as you did for comprehension under X6.
2. **P-a, the reworded legal question at none.** You asked for it at medium on the choose cards. We'd also run all 288
   reworded items at none, so the X6 scores don't mix two questions. That's our proposal, not your request. *Recommended:
   include it.*
3. **E-PAR-01, sensitivity.** No parameters are named yet. We propose three candidates: `quote_turns_per_period` (20),
   `quiescence_ticks` (8) and the price grid's step (5). Accept, reject or leave it empty.
4. **A fault's block** (from my note of last night, still open). Keep the fail-closed rule, where a fault's block counts
   for no family, or follow X19's letter? *Recommended: keep it.*
5. **The X26 threshold.** Deferred to the final registration, from the pilot's breach count, as you said. Nothing to
   decide now.
6. **The counts (X15)** follow the pilot, and so does the choice between paired-difference and per-cell variance. X6's
   pass rule stays deferred until models are added.

A short reply such as "1 none; 2 include; 3 as proposed; 4 keep" is all I need. Anything else in the draft you'd change, tell
me and I'll revise it before the freeze.

Best,
Jim
