Subject: Failures in the battery and Experiment 1 runs: short answers and references

John,

Here are short answers to your questions about failures, retries and incomplete runs. An interactive explorer and the sources are linked at the end. It covers two sets of runs:
- Part A, my LLM battery (8,240 planned cells, each a model × prompt type × seed combination, 400 successful LLM calls each), plus one endpoint probe.
- Part B, Kevin's Experiment 1 (ZI vs LLM traders): reliability screens and planning pilots. From Kevin's runs I read only call accounting, never market outcomes.

Terms used below:
- An "endpoint" is a model as served by one provider, reached through OpenRouter.
- An "opportunity" is one decision point at which the program asks the LLM for a choice.

1. Are failed calls retried? How are incomplete runs and unusable replies handled?

Battery: a failed call is not retried. A simple non-LLM default rule makes that one decision, and the cell keeps asking at later decisions until it has 400 successful calls. An interrupted cell is rerun whole with the same seed, so all 8,240 cells completed. In the worst qwen-2.5-7b cells, though, the default rule made up to 56% of the decisions, so those cells partly measure the rule, not the model.

Experiment 1: yes. Each opportunity gets up to three attempts. After three failures the run halts, and the driver resumes it from the run's journal at the same opportunity. Nothing is substituted. One caveat: a retry draws a fresh reply at temperature 1. That is harmless if the failure was a refusal. A timeout is less clear: replies are capped at 8 tokens, so a timeout can't select by reply length, but a call that hits the 60-second limit is a slow one, and slowness may follow the market state in the prompt. An unusable reply submits nothing and is scored as the model's choice, an outcome rather than missing data. A planned design cell with missing runs at the end is not analysed confirmatorily (specification A6, item 5). gemma-3-27b's pilot halted with only 3 of 50 runs done, so this does happen, and it depends on the model and its endpoint.

2. Under what conditions did failures occur?

On one endpoint at a time, in bursts.

Battery: about 98.8% of an estimated 22,418 failed calls were qwen-2.5-7b's. The count is estimated because a failed call is recorded only as an unsettled cost reservation. qwen's five worst 10-minute windows hold 39.4% of its failures but 2.2% of its calls. Every answered qwen call was served by Phala; a failed call names no provider.

Pilots: 99.8% of 2,518 failed attempts were on two endpoints: llama-3.3-70b at AkashML (3.27% of its attempts) and gemma-3-27b at Parasail (9.47%). Three endpoints had near-zero failures over overlapping hours: OpenAI's gpt-4o-mini (0 of 64,503), Google's gemini-2.5-flash-lite (5 of 60,221) and jev-1.13 at TypeSafe (0 of 89,326). Failures clumped. If attempts failed independently, llama would have had about 2.1 halts and gemma about 4.1; they had 262 and 42. Some of that excess is mechanical: a run resumes after 90 s, so one outage can halt it more than once.

3. Did failures depend on the model, or only on the network?

They are consistent with the endpoint (model plus provider) rather than my network. Model and provider are confounded in both parts.
- qwen's bursts show no sign of a fault shared by all models. In the 10-minute windows where qwen failed, the other battery models failed at 0.45× their rate in other windows (33 failures in 1.16 million calls). The other models' own rare failures may still be shared outages, at my network or at OpenRouter.
- gemma failed at the same rate with 4 runs in parallel and with 1 (9.3% and 9.5%). That is consistent with a provider-side limit not driven by our load. My probe, on one day with my key, got HTTP 429 at Parasail on 40 of 250 calls, against 0 of 120 elsewhere.
- Unusable replies do depend on the call: on the model, the prompt type, the seed and the provider. For example, llama-3.1-8b at Novita was truncated on 98.8% of calls in three prompt types, against 2.3% at other providers on the same prompt types.
- For infrastructure failures within the same 10-minute window, the simulation the prompt describes and the seed give χ²/df of 3.1 and 3.3. That is small beside the time effect, and it can't be separated from cell-level clustering. Battery failures are timed only by their cell's midpoint.

4. What this means for the statistics

The Experiment 1 analysis resamples runs: a studentized bootstrap (bootstrap-t), both samples resampled independently at the run level, 9,999 resamples, with a declared seed. Degenerate samples fall back to Chernoff–Hoeffding bounds. Dropping incomplete cells (A6, item 5) handles missing runs, but it changes the estimand to the models that finished. It does not establish independence.

Your condition is still open on two counts, and neither has been tested yet:
- that a retry is unrelated to the reply it replaced;
- that runs are exchangeable across time, given that runs hitting the same outage are not i.i.d.

The pilots' medians point to fast refusals rather than timeouts: failed attempts took 583 and 630 ms, against 1,086 and 867 ms for answered calls. Medians can't exclude a tail of timeouts. Kevin's run journals, call accounting only, would settle three things: the latency distribution of failed attempts, clustering by period or prompt length within a run, and whether retried replies differ from first replies. This bootstrap is Experiment 1's. The battery is descriptive.

All the tests are descriptive. Calls cluster within cells and time windows, so the p-values are anti-conservative.

References (the GitHub repository is private; I can give you access, and I'll share the explorer link with you):
- Interactive explorer (tabs for Part A and Part B; every number is computed in the page from the data): https://claude.ai/artifact/N7TKdrLr7o8BVdUK8JxvqE
- Explorer folder (data extracts, analysis code, reports, tests): https://github.com/jlcatonjr/baseAgent/tree/main/Projects/AgenticCapital/integration/failure-explorer-2026-10-11
- README (definitions, limits, how the data were extracted): https://github.com/jlcatonjr/baseAgent/blob/main/Projects/AgenticCapital/integration/failure-explorer-2026-10-11/README.md
- Index of every data source, with origin and checksum: https://github.com/jlcatonjr/baseAgent/blob/main/Projects/AgenticCapital/integration/failure-explorer-2026-10-11/INDEX.md
- The statistical tests (χ², stratified χ², Holm, Wilson intervals, Cramér's V, halt clustering): https://github.com/jlcatonjr/baseAgent/blob/main/Projects/AgenticCapital/integration/failure-explorer-2026-10-11/js/analysis.js
- Experiment 1 specification v3.6, Part A, A6 item 5 (incomplete cells): https://github.com/jlcatonjr/baseAgent/blob/2bdda31397b4fd1baee3f66ae3cace98aceab449/Projects/AgenticCapital/experiment1/spec/EXPERIMENT_1_SPEC_PART_A_CONTENT.md#L923
- The same specification, "Intervals" (the bootstrap): https://github.com/jlcatonjr/baseAgent/blob/2bdda31397b4fd1baee3f66ae3cace98aceab449/Projects/AgenticCapital/experiment1/spec/EXPERIMENT_1_SPEC_PART_A_CONTENT.md#L1264
- Experiment 1 retry loop: https://github.com/jlcatonjr/baseAgent/blob/ce3ded9b5ac1bfc2ca6e18a226b4cc652201b313/experiments/agenticcapital_production/decider.py#L112 (retry count: https://github.com/jlcatonjr/baseAgent/blob/ce3ded9b5ac1bfc2ca6e18a226b4cc652201b313/Projects/AgenticCapital/experiment1/config/experiment1_v15.json#L277)
- Battery failure handling, mediate(): https://github.com/jlcatonjr/baseAgent/blob/ce3ded9b5ac1bfc2ca6e18a226b4cc652201b313/experiments/battery/openrouter_backend.mjs#L77

Jim
