---
id: part-a
title: Part A · jlcatonjr's runs: the battery and the endpoint probe
owner: jlcatonjr
datasets: [battery_cells, battery_v1_calls, probe_records, waves, models]
metrics: [battery_rows, battery_done, battery_interrupted, percell, repeat_completions, v1_calls, probe_calls, wave_concurrency]
---

::: intro
Run by Jim Caton (GitHub: jlcatonjr) on his OpenRouter key: the battery wave `lean-2026-10` (4–6 Oct) and its R1-min zi rerun (10–11 Oct), the September battery runs, and the gemma-3-27b endpoint probe of 9 October.
:::

::: lede
{{battery_rows|int}} battery cell rows: {{battery_done|int}} completed and {{battery_interrupted|int}} interrupted (rerun to completion). Each completed cell made {{percell|int}} successful LLM calls (fewer in a few Schelling cells). {{repeat_completions|int}} completed rows are repeat completions of jev-1.13 cells on the battery's zi block, with identical results; every completed row counts in the rates. Failed attempts are estimated from each cell's unsettled reservations. Brush the timeline or choose a time window to restrict every panel in this explorer.
:::

::: a1-sub
Battery wave, lean-2026-10 and its zi rerun.
:::

::: v1-sub
{{v1_calls|int}} call-level records from the first multi-model runs, each with its error text and prompt features (seam, tool or no tool, number of options), but no time.
:::

::: a3-sub
Each battery cell is placed at the midpoint of its receipts, not at the failure's own time, which is not recorded. Bars count events; the shaded band is that model's call volume in the bin. Each row has its own y-scale; its maximum is printed. Drag on the volume strip, or choose a time window in the filters.
:::

::: probe-sub
Jim's one-off test on 9 October: {{probe_calls|int}} calls built as Kevin's pilot calls are, to the endpoint Kevin's gemma-3-27b pilot used (Parasail) and two others. Every Parasail failure returned HTTP 429, "temporarily rate-limited upstream".
:::

::: a4-sub
Calls cut at the token limit, from every receipt: the same model and prompts, served by different providers (the battery does not pin a provider). A failed attempt names no provider, so infrastructure failures cannot be split by provider here; truncated replies can. Part B compares infrastructure failures across endpoints instead: [open question 4 in Part B](#b-q4).
:::

::: a5-sub
If a fault in Jim's network were the cause, every model in a pool would fail in the same minutes. Each cell: model B's failure rate in the 10-minute bins where model A failed, divided by B's rate in all other bins, in the main part, where the four models ran shuffled together. Above 1 means B fails more while A is failing.
:::

::: a6-sub
Load did not vary in the battery (cells in parallel: {{wave_concurrency}}), so there is no load comparison like Part B's. Clustering: fewer cells hit than expected, with more events each, means the events clump. Compare [question 6 in Part B](#b-q6).
:::

::: a7-sub
Battery wave, both waves, every completed row. Replies the strict parser could not use, of answered calls.
:::

::: v1heat-sub
Replies the parser could not read, of answered calls that carry the format measure.
:::

::: a8-sub
The battery does not record the latency of a failed attempt. Jim's endpoint probe does, call by call; medians shown, with the middle half of calls as a bar.
:::

::: a9-sub
Each failed attempt is one opportunity the rule decided instead of the model, so for infrastructure failures the share is the share of the cell's LLM opportunities the rule took over.
:::
