# B2 · 04 · Recommendation (PROVISIONAL, 2026-10-28)

> **Pending scores from Jim, Kevin and John.** No recommendation is made until the prototypes and the static-figure
> baseline are scored (03). What follows is a working hypothesis drawn from the needs matrix (02) and the UX audit's
> reader fit, set out with its alternatives so that the scores can confirm, change or reject it. Kevin's and John's
> scores count when Jim states them in session, with date and channel.

No part of this file rests on an Experiment 1 outcome. Prototypes 1 and 2 ran on synthetic fixtures; prototype 3 ran
on Jim's reliability battery and his in-loop runs (`wave-lean-2026-10`, including `zi-informed`;
`prototypes/unusable-replies/data/_provenance.json`:11-54).

## Options to be decided by the scores

| Option | What gets published for rows 1–7 | Role of P1 and P2 |
|---|---|---|
| A. Static figures only | static per-model figures | none |
| B. Static figures, sourced from P1/P2 | static per-model figures, generated from P1/P2's data files | the figures' source; the interactive pages optional (collaborators' checking) |
| C. Static figures plus interactive pages | static figures in the paper | P1 and P2 also published as companions (collaborators-only until Kevin's paper, D-B5) |

For rows 8, 12 (in part), 13 and 16 the question is separate: whether P3 is adopted for John's failure questions.

## Working hypothesis (to be tested by the scores)

The hypothesis is option B: for rows 1–7, the interactive pages are the source and the static figures are what gets
published, unless the scores say otherwise. This follows 02, which finds that rows 1–7 suit static display, while no
existing presentation draws the two-level rule (02, section 2). If SF scores as well as P1/P2 on rows 1–7 at lower
maintenance cost, option A follows; if P1/P2 score clearly higher for readers, option C.

| Presentation | Primary readers (UX audit) | Needs rows (02) | Why it is in the hypothesis |
|---|---|---|---|
| **Per-model contrast panel** (prototype 1) | Kevin; reviewers; external readers for detail | 1, 4, 5, 7 | Each C1–C8 verdict per model, with both interval levels drawn against the margin band and the file's own verdict string. Proposed as the source of the static figures. |
| **Tiered results view** (prototype 2) | external readers; Jim; Kevin for claim scope | 6, 7, 14, 15 | Shows what a claim covers: the temperature-zero qualification, runs set aside, cells not completed, kept below a fixed confirmatory band so that robustness and diagnostics do not read as equal alternatives (Nosek et al. 2018). Linking it to the contrast panel (selecting a confirmatory cell opens the same model and contrast in the panel) is proposed, not built: the two are separate pages today. |
| **Unusable replies per cell** (prototype 3) | John; Jim | 8, 12 (in part), 13, 16 | Per-cell rates with n and intervals, failure kinds, the default-rule share, and a per-model timeline whose brush stays inside its facet. It serves the next battery directly, on data that are not under D9. For Experiment 1 it is a design for the same questions, not evidence about them: whether the battery shares models or prompts with Experiment 1 was checked in the B2 screen, which found that the battery's zi seam ran jev-1.13 on an integer-in-range prompt ("Reply with ONLY a single integer between {lo} and {hi}", `experiments/battery/native_augmented_host.mjs:204`), not Experiment 1's numbered menu (jev-1.13 is in both rosters). The per-model unusable-reply rates on this page are therefore not Experiment 1's. |
| **Static paper figures** (SF), generated from the contrast panel's data file | Kevin; journal readers | 1, 4, 5 | The registered verdicts suit a static figure (02, "What the needs imply"). Generating them from the panel's own data file keeps the paper and the page from diverging. |

Row 4 (C5, C6, C8) is only partly served: the panel shows their classification and rule but no chart yet (03, open
points).

## Not yet served: next prototypes

| Need | Rows | Proposed prototype | Design constraint |
|---|---|---|---|
| Bayesian priors A and B, and the two analyses side by side | 2, 3 | Per model × contrast: posterior summaries under both priors, with the frequentist verdict beside them; "unresolved" labelled; prior disagreement reported as a data-sparsity finding | Both priors always shown; neither analysis overrides the other; posteriors in the secondary tier, never confirmatory. Hypothetical outcome plots are a candidate encoding (Kale et al. 2019). |
| Unweighted vs reweighted results | 9 | Paired intervals per model, unweighted and reweighted | Side by side; the page says reweighting widens intervals and does not move means. |
| Distance to a verdict flip | 10 | Per cell × contrast: the cell's unusable-reply rate against the rate that would flip its verdict | Labelled a descriptive bound, not a posterior. Needs real verdicts, so after G-REL only; a synthetic build may precede it. |

Rows 11, 12 (latency deciles) and 17–25 remain with their current owners (static appendix figures, the conformance
report, the battery reports); none needs a new interactive page now.

## Build plan (after scoring and G-REL)

0. **Decide the option** (A, B or C above, and P3 adopt or not) from the scores in the decision record below.
1. **Placement.** All three prototypes are standalone pages in this folder today. If adopted: the contrast panel and
   the tiered view would live in the docs site's explorer (`docs_src/explorer/`), beside the `cda-market` model page,
   which has no view now (02, section 2); the unusable-replies view would live beside the failure explorer, outside
   Experiment 1's pages, since it runs on the battery and in-loop runs (an extension of scope, 00). `viz/` remains the
   home of a future several-seed CDA trace strip, not of these pages. Under option B the interactive pages may stay
   unpublished source tools.
2. **Fill with real values under Plan B1's checks.** The extractors move from the synthetic fixtures to the released
   `ANALYSIS.json` only after John and Kevin release the results (G-REL). Every on-screen string must still map one-to-one
   to a key; an unmapped key halts the build.
3. **Re-run the checks** on the real data: Playwright over HTTP to PASS with 0 failures, harness mutation-checked; axe in
   both themes; the no-cross-model-aggregate tests.
4. **UX audit** (`@ux-designer`) on the filled pages, and **`@security`** clearance, before any publication.
5. **Collaborators-only until Kevin's paper** (D-B5): no public page, link or export before then.
6. **Static figures** generated from the contrast panel's data file into `paper/`; the manuscript cites their hashes.
7. **Next prototypes** (table above) built on synthetic data first, under the same tests and audit.

## Decision record

To be filled with the scores from 03. Kevin's and John's entries are recorded as Jim states them. Weights are Jim's.

| Option | Jim (date) | Kevin (date, channel) | John (date, channel) | Weighted score | Decision (adopt / revise / drop) | Notes |
|---|---|---|---|---|---|---|
| 1. Contrast panel | | | | | | |
| 2. Tiered view | | | | | | |
| 3. Unusable replies | | | | | | |
| SF. Static figures (rows 1–7) | | | | | | |
