# Why the v13 analysis freeze was archived (5 October 2026)

`ANALYSIS_FROZEN_v13.json` is the analysis freeze recorded on 5 October 2026 at the re-pin to `harness-a12-v3`
(configuration v13). It was moved here, unchanged, on 5 October 2026, by Kevin's Claude at Kevin's request ("Go ahead
and start the v14 switch-over"), before the analysis was frozen again.

**Reason:** the re-pin to `harness-a12-v4` (commit `f3e034f`) with configuration v14 (spec Part A v3.3, item 20). At
`harness-a12-v3` gemini-2.5-flash-lite's production screen stopped at its pricing step; Kevin chose to extend R28, and
Jim's `harness-a12-v4` extends it to the audio, image and audio-cache prices a text-only sealed request cannot trigger.
The analysis code hash covers the analysis code, the analysis configuration, the experiment configuration and the
production layer's service-identity rule (`analyze.analysis_files()`): the experiment configuration moved from v13 to
v14, and the analysis driver's configuration path with it. The service-identity rule is unchanged; the harness's change
is in the spending rule (`experiments/agenticcapital_production/llm_runner.py`), which the analysis does not read. No
analysis rule, margin, contrast or decision changed. The development control runs were rerun first on the new harness: 44,000 runs, 0 violations, and every one of
the 1,692 cell means equal to v13's (`results/regression_v13_v14.json`).

The new freeze is `plan/ANALYSIS_FROZEN.json`, written by `analysis/freeze_analysis.py`; the final comparator block is
regenerated under it (`results/final/`, `_v14` names).
