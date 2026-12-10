---
name: failure-data-exploration
description: "Explore and test failures in baseAgent's LLM experiment records (the battery's runs.jsonl / calls.jsonl, Experiment 1 pilots' call accounting, screens, endpoint probes). Use when asked when, where or why calls or runs failed, whether failures depend on the model, prompt, cell or only the network, or how incomplete runs and unusable replies are handled."
---
# /failure-data-exploration

## Procedure
1. Read `references/data-sources.md`: where each record lives, its unit, and its exposure status.
2. Read `references/failure-taxonomy.md`: the failure kinds and exactly how each harness handles them (retry,
   substitution, halt and resume). Quote the code, not a summary.
3. For Experiment 1 pilot files: **list keys, check them against the call-accounting whitelist, then read
   values.** Never read replies, prices, trades, efficiency or per-cell results.
4. Compute with `references/statistical-tests.md`: independence tests per factor, stratified by time;
   temporal dispersion; per-call vs per-cell vs per-run units.
5. Write the limits beside each finding (estimated counts, missing timestamps, aggregate-only sources).

## Reusable script
The failure explorer is the reference implementation: `Projects/AgenticCapital/integration/failure-explorer-2026-10-11/scripts/extract_sources.py`
(extraction, whitelists, free-text guard; standard library only) and `js/analysis.js` (the tests, run in the
browser and held to a frozen scipy reference by `tests/analysis_parity.mjs`). Extend them rather than writing new ones.
