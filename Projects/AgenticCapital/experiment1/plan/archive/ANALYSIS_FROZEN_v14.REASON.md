# Why the v14 analysis freeze was archived (6 October 2026)

`ANALYSIS_FROZEN_v14.json` is the analysis freeze recorded on 5 October 2026 at the re-pin to `harness-a12-v4`
(configuration v14). It was moved here, unchanged, on 6 October 2026, by Kevin's Claude, as part of the re-pin to
`harness-a12-v5` that Kevin approved on 6 October (spec Part A v3.4, items 21 and 22), before the analysis was frozen
again.

**Reason:** the re-pin to `harness-a12-v5` (commit `281a8de`) with configuration v15: gemma-3-27b moves to Parasail's
fp8 endpoint and llama-3.3-70b-instruct to AkashML's fp8 endpoint, and qwen3-30b-a3b-instruct-2507, which left the
roster, is marked excluded. The analysis code hash covers the analysis code, the analysis configuration, the experiment
configuration and the production layer's service-identity rule (`analyze.analysis_files()`): the experiment
configuration moved from v14 to v15, and the analysis driver's configuration path with it. The service-identity rule
is unchanged. No analysis rule, margin, contrast or decision changed. The development control runs were rerun first on
the new harness: 44,000 runs, 0 violations, and every one of the 1,692 cell means equal to v14's
(`results/regression_v14_v15.json`).

The new freeze is `plan/ANALYSIS_FROZEN.json`, written by `analysis/freeze_analysis.py`; the final comparator block is
regenerated under it (`results/final/`, `_v15` names).
