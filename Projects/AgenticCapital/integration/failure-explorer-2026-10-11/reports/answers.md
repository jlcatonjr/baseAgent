---
id: answers
title: John's questions
owner: jlcatonjr
datasets: [battery_cells, pilot_summary, screens_v5, probe_records]
metrics: [percell, max_rule_share, latency_pairs, gemma_runs, gemma_runs_planned, qwen_burst_days, qwen_top5_fail_share, qwen_top5_att_share, time_test_name, gemma_endpoint, llama_model, llama_endpoint, makers_list, qwen_provider, small_pairs, small_above, small_below, ts_substrate_ratio, ts_seed_ratio]
---

::: q1
### How are incomplete runs and unusable output handled? Are failed runs retried?
[a] jlcatonjr's battery: a failed attempt is not retried. The rule decides that one opportunity, and the battery cell asks again at its next decision until it has {{percell|int}} successful calls. An interrupted battery cell is rerun whole, with the same seed. So no battery cell is missing, but some opportunities were decided by the rule, during qwen's bursts; in the worst qwen cell the rule took {{max_rule_share|pct}} of the LLM's opportunities, so those battery cells partly measure the rule.

[b] Kevin's Experiment 1: yes, at two levels. Each opportunity gets up to three attempts; after three failures the run halts, and the driver resumes it by replaying the journal and asking the same opportunity again. Nothing is substituted, so an infrastructure failure delays a run but leaves its path unchanged, except through the fresh draw at temperature 1. That draw is harmless only if the failure is unrelated to the reply it replaced. A rate-limit refusal is. A timeout might not be: replies are capped at 8 tokens, so a timeout cannot select by reply length, but a call that hits the 60 s limit is a slow one, and slowness may follow the market state the prompt describes. The pilots' medians point to fast refusals ({{latency_pairs}}); medians cannot exclude a tail of timeouts, which the latencies of failed attempts in the pilots' journals would settle. A planned main-run design cell (Experiment 1) with missing runs is not analysed confirmatorily (specification A6, item 5). gemma's halted pilot ({{gemma_runs}} of {{gemma_runs_planned}} runs; pilots are planning-only) shows that such missingness depends on the model and its endpoint: it is design-level selection, handled by dropping or re-pinning the model, not by imputing. Unusable replies are scored as the model's choice to submit nothing, so they are outcomes, not missing data.
:::

::: q2
### Under what conditions did failures occur?
[a] jlcatonjr's battery: on one model's route at a time, in bursts. Nearly all estimated failed attempts were qwen-2.5-7b's, in bursts on {{qwen_burst_days}}; its five worst 10-minute bins hold {{qwen_top5_fail_share|pct}} of its failures but {{qwen_top5_att_share|pct}} of its attempts. Every model's failures are over-dispersed in time (Every test: "{{time_test_name}}").

[b] Kevin's Experiment 1: on the two open-weights endpoints reached through OpenRouter's pooled account, gemma-3-27b at {{gemma_endpoint}} (HTTP 429 in Jim's probe) and {{llama_model}} at {{llama_endpoint}} (bursts of fast refusals). {{makers_list}} over overlapping hours.
:::

::: q3
### Did failures depend on the model, or only on the network?
[a] On the endpoint, which is neither. The "model" effect in the battery is an endpoint effect: each model is served by its own providers, and qwen-2.5-7b by {{qwen_provider}} alone, so it says nothing about the weights. qwen's bursts do not fit a fault in Jim's network: the other models in the same pools failed less while qwen failed, not more. The other models' rare failures may still be shared outages, at Jim's network or at OpenRouter: of their {{small_pairs}} pairs, {{small_above}} fail more and {{small_below}} less while the other is failing, on small counts. Within the same 10-minute bin, substrate and seed still show χ²/df of {{ts_substrate_ratio|fix1}} and {{ts_seed_ratio|fix1}}, modest beside the time effect and what bursts shorter than ten minutes would produce.

[b] In Kevin's pilots the failing endpoints were the open-weights ones, and gemma's rate did not change with load, consistent with an upstream limit. Endpoint and model are not separable there, because each model has one pinned endpoint.
:::

::: q4
### Were calls of a certain kind more likely to fail?
[a] For infrastructure failures, nothing in the data ties them to prompt content once time is held fixed; the battery records no time for a failed attempt, so the test is coarse. For unusable replies, yes: they depend on the model, the prompt block and the seed, and in the battery on the provider that served the call (llama-3.1-8b at Novita; see [question 4 in Part A](#a-q4)). The battery's routing is unpinned.

[b] Kevin's Experiment 1 pins the provider with fallbacks off, which removes the provider source. Whether failed attempts cluster by period or prompt length within a run needs the pilots' journals (call accounting only).
:::

::: q5
### What follows for the statistics
[b] John's condition for ignoring incomplete runs is that failure be independent of prompt and design cell (Experiment 1). In Experiment 1 the retry-and-resume design completes runs while the endpoint stays up; the remaining risk is at the level of design cells (Experiment 1): a halted endpoint or a withdrawn model, correlated with the model and with time. The specification's rule not to analyse those design cells (Experiment 1) confirmatorily handles missing runs, but by changing the estimand to the models that finished, not by establishing independence. Two parts of your condition remain untested: that a retry is unrelated to the reply it replaced, and that runs are exchangeable across time (runs that hit the same outage are not independent).

[b] Three checks need the pilots' journals, on call accounting only: (1) the latency distribution of failed attempts, to separate refusals from timeouts; (2) whether failed attempts cluster by period or prompt length within a run, holding the hour fixed; (3) whether a reply obtained on a retry differs in length or usability from a first-attempt reply.

[b] Bootstrapping (Experiment 1 specification v3.6, "Intervals"): studentized bootstrap-t for differences of means, both samples resampled independently at the run level, 9,999 resamples, a declared seed; degenerate samples fall back to Chernoff–Hoeffding bounds. The run is the resampling unit, so call-level failures enter only through the runs they delay.
:::
