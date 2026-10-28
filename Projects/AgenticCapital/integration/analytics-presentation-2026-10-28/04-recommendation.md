# B2 · 04 · Recommendation (PROVISIONAL, 2026-10-28)

> **Pending scores from Jim, Kevin and John.** This recommendation is drawn from the needs matrix (02) and the UX
> audit's reader fit. It is revised, or replaced, once the prototypes are scored (03). Kevin's and John's scores count
> when Jim states them in session, with date and channel.

No part of this file rests on an Experiment 1 outcome. The prototypes ran on synthetic fixtures and on Jim's battery.

## Proposed recommendation

Build three linked presentations, each for the reader whose questions it answers, and derive the paper's figures from
the first.

| Presentation | Primary readers (UX audit) | Needs rows (02) | Why |
|---|---|---|---|
| **Per-model contrast panel** (prototype 1) | Kevin; reviewers; external readers for detail | 1, 4, 5, 7 | The confirmatory reading of the paper: each C1–C8 verdict per model, with both interval levels drawn against the margin band and the file's own verdict string. No existing presentation draws the two-level rule (02, section 2). |
| **Tiered results view** (prototype 2), linked to the contrast panel | external readers; Jim; Kevin for claim scope | 6, 7, 14, 15 | Shows what a claim covers: the temperature-zero qualification, runs set aside, cells not completed, kept below a fixed confirmatory band so that robustness and diagnostics do not read as equal alternatives (Nosek et al. 2018). Selecting a confirmatory cell opens the same model and contrast in the panel. |
| **Unusable replies per cell** (prototype 3) | John; Jim | 8, 12, 13, 16 | John's failure questions: per-cell rates with n and intervals, failure kinds, the default-rule share, and a per-model timeline whose brush stays inside its facet. It also serves the next battery directly, on data that are not under D9. |
| **Static paper figures**, derived from the contrast panel | Kevin; journal readers | 1, 4, 5 | The registered verdicts suit a static figure (02, "What the needs imply"). Generating them from the panel's own data file keeps the paper and the page from diverging. |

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

## Build plan (after G-REL)

1. **Fill with real values under Plan B1's checks.** The extractors move from the synthetic fixtures to the released
   `ANALYSIS.json` only after John and Kevin release the results (G-REL). Every on-screen string must still map one-to-one
   to a key; an unmapped key halts the build.
2. **Re-run the checks** on the real data: Playwright over HTTP to PASS with 0 failures, harness mutation-checked; axe in
   both themes; the no-cross-model-aggregate tests.
3. **UX audit** (`@ux-designer`) on the filled pages, and **`@security`** clearance, before any publication.
4. **Collaborators-only until Kevin's paper** (D-B5): no public page, link or export before then.
5. **Static figures** generated from the contrast panel's data file into `paper/`; the manuscript cites their hashes.
6. **Next prototypes** (table above) built on synthetic data first, under the same tests and audit.

## Decision record

To be filled with the scores from 03. Kevin's and John's entries are recorded as Jim states them.

| Prototype | Jim (date) | Kevin (date, channel) | John (date, channel) | Weighted score | Decision (adopt / revise / drop) | Notes |
|---|---|---|---|---|---|---|
| 1. Contrast panel | | | | | | |
| 2. Tiered view | | | | | | |
| 3. Unusable replies | | | | | | |
| Static figures from 1 | | | | | | |
