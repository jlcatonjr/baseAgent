---
id: part-b
title: Part B · Kevin's ZI simulations: Experiment 1 screens and pilots
owner: Kevin
datasets: [pilot_summary, screens_v3, screens_v4, screens_v5, experiment1_endpoints]
metrics: [pilot_as_of, halts_detail, screen_prompts, screen_rows]
---

::: intro
Run by Kevin Vallier (GitHub: selfreferencing) on his OpenRouter key: the reliability screens at harness-a12-v3, v4 and v5 (5–6 Oct) and the planning pilots (9–10 Oct) of the zero-intelligence versus LLM trader experiment. Call accounting only: the pilots' journals stay on Kevin's machine, and no reply, price, trade or market outcome was read to build this page. Every panel is fixed: the records are per-model and per-segment totals, too coarse for Part A's filters.
:::

::: asof
**Pilot call accounting as of {{pilot_as_of}}** (Kevin's `summary.json` on the v3.6 branch). gemma's retry of 11 October ran after this snapshot and is not yet in this data; the page will take it in when Kevin's record is pushed.
:::

::: b1-sub
Each model's whole pilot. The vertical rule marks the 5% rule.
:::

::: b1s-sub
The screens at the current pin, both conditions pooled.
:::

::: b3-sub
Each segment from its start to its stop (UTC; the summary records EDT), labelled with its failure share. Per-call times are not committed, so failures cannot be placed inside a segment. Jim's endpoint probe (Part A) is marked for reference.
:::

::: b4-sub
gemma-3-27b and llama-3.3-70b at DeepInfra (screens v3, v4), then at Parasail and AkashML (screen v5, pilot). Kevin's harness pins one endpoint per model, so a change of endpoint is a re-pin, and his call accounting records no truncation by provider; infrastructure failures are compared across endpoints instead. The v3 and v4 endpoint comes from the experiment README, not from the screen records. Compare [question 4 in Part A](#a-q4).
:::

::: b5-sub
Not answerable from these records: whether failures coincided across models needs per-call times, which are in the pilots' journals on Kevin's machine. What the totals do show is a limit, not an answer: three endpoints stayed near zero on the same key over overlapping hours, which argues against one fault at the key or at Kevin's network causing most failures. Compare [question 5 in Part A](#a-q5).
:::

::: b6-sub
If attempts had failed independently at a constant rate, three failures in a row would be rare. {{halts_detail}}. So failures came in runs, at the timescale of retries (seconds to minutes). These totals cannot tell outages from failures tied to particular opportunities, and a resume every 90 s can turn one outage into many halts, so no p-value is given. Part A's twin tests the same null over whole battery cells: compare [question 6 in Part A](#a-q6).
:::

::: b6b-sub
Segments of the two failing pilots, by runs in parallel, in time order. The vertical rule marks the 5% rule.
:::

::: b7-sub
Replies the strict parser could not use, of answered prompts in the screens. The pilots' unusable replies are not in the call accounting that may be read.
:::

::: b8-sub
The pilots record medians only, so no interquartile bar.
:::

::: screens-sub
{{screen_prompts}} prompts per model and condition. Infrastructure failures are retried and not counted as unusable. "≈" marks attempts taken as answered + failures, where the screen's summary records no settled count. Each model's note is shown once, under its rows. {{screen_rows}}, grouped by model and not sortable, so each note stays with its rows.
:::
