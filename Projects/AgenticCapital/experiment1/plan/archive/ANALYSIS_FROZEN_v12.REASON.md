# Why the v12 analysis freeze was archived (5 October 2026)

`ANALYSIS_FROZEN_v12.json` is the analysis freeze recorded on 2 October 2026 at the re-pin to `harness-a12-v2`
(configuration v12). It was moved here, unchanged, on 5 October 2026, by Kevin's Claude at Kevin's request ("Please
start it now": the switch-over to `harness-a12-v3`), before the analysis was frozen again.

**Reason:** the re-pin to `harness-a12-v3` (commit `8778721`) with configuration v13 and the roster change of
2 to 5 October (spec Part A v3.2). The analysis code hash covers the experiment configuration and the harness's
production layer (`analyze.analysis_files()`), and both changed: the configuration moved from v12 to v13, and the
production layer gained the reasoning check, the fixture marker and the screen failure labels. No analysis rule,
margin, contrast or decision changed. The development control runs were rerun first on the new harness: 44,000 runs,
0 violations, and every one of the 1,692 cell means equal to v12's (`results/regression_v12_v13.json`).

The new freeze is `plan/ANALYSIS_FROZEN.json`, written by `analysis/freeze_analysis.py`; the final comparator block is
regenerated under it (`results/final/`, `_v13` names).
