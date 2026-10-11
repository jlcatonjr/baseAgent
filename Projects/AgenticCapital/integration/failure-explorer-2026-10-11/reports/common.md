---
id: common
title: Shared text: header, how each harness handles a failure, every source, the parity table, tests
owner: jlcatonjr
datasets: [battery_cells, waves, pilot_summary, screens_v5, probe_records, battery_v1_calls]
metrics: [percell, cells_done, cells_planned]
---

::: lede
Every failure recorded in two sets of executions, kept apart throughout. **Part A** holds jlcatonjr's runs: Jim's battery (the `lean-2026-10` wave and its zi rerun, and the September runs) and his one-off endpoint probe. **Part B** holds Kevin's ZI simulations: the Experiment 1 screens and planning pilots. Part A's battery explorer filters by failure kind, wave, prompt block, substrate kind, model and time, and groups by provider, substrate, seed and more; the other panels are fixed. Every number is computed in this page from the extracted sources listed in `index.json`.
:::

::: zi-note
The battery's *zi block* is a prompt type in Jim's battery, not Kevin's ZI simulations.
:::

::: handle-intro
From the code, not from summaries. The two harnesses differ, and the difference decides which statistical assumption each one needs.
:::

::: battery-network
No retry of that attempt. `mediate()` in `openrouter_backend.mjs` books the attempt's reservation as unsettled and returns an empty answer, so **the rule makes that decision**. The cell keeps asking at later decisions until {{percell|int}} calls succeed, so the cell completes.
:::

::: battery-unusable
Also falls back to the rule for that decision; counted per cell by failure label.
:::

::: battery-interrupted
An operator signal, the 3,600 s cell watchdog, or exit 1 leaves an error row that never counts as done. The resume **reruns the whole cell, same seed**. {{cells_done|int}} of {{cells_planned|int}} planned battery cells ended with a completed row.
:::

::: battery-provider
Not pinned. OpenRouter routes each call; the receipt records who served it.
:::

::: exp1-network
Retried up to `infra_retries` = 2 (three attempts), each attempt recorded and settled. After three failures the run **halts**; the driver resumes it 90 s later by replaying its journal and **asking the same opportunity again**. No substitution.
:::

::: exp1-retry
The seed binds the run-unique request id, so a retry at temperature 1 is a fresh draw from the same distribution.
:::

::: exp1-unusable
"Uses up the opportunity and submits nothing; no substitution." It is model behaviour and part of the outcome, not missing data.
:::

::: exp1-incomplete
A planned design cell (Experiment 1) with missing runs is not analysed confirmatorily; its runs are reported descriptively (Experiment 1 specification v3.6, A6 item 5).
:::

::: exp1-provider
Pinned, fallbacks off. The 5% rule reports an endpoint above 5% infrastructure failures before more runs.
:::

::: every-source-intro
Failed attempts per attempt, with Wilson 95% intervals, on a log scale, grouped by who ran them. Units differ by source and are named on each row; compare within a source. Fixed: the filters in Part A do not change it.
:::

::: parity-intro
Parts A and B answer the same nine questions, in the same order, with the same chart forms: rates as dot and Wilson 95% interval on a log scale (zero-failure rows as a count, no interval), heat maps coloured per row with values printed, clustering as observed against expected if independent. Where one side's records cannot answer a question, its slot says why. Kevin's pilots are committed as per-model, per-segment totals, so their answers are coarser.
:::

::: tests-intro
Computed in this page by `js/analysis.js` from the extracted sources, and checked against the frozen scipy reference by `tests/analysis_parity.mjs`. Pearson χ² on k of n per group; a "|" means the sum of independent within-stratum χ² tests. Holm adjustment within each family. With millions of calls almost everything is "significant", so read χ²/df and Cramér's V as the size of the effect. Calls cluster within cells and bins, so these p-values are anti-conservative, sparse strata strain the χ² approximation, and the families were chosen while exploring. Treat the table as descriptive.
:::

::: tab-hint
Switching keeps the question number; units differ between parts, and each panel names its own.
:::
