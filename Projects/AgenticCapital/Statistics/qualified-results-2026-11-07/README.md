# Existing labels and qualifications: current reporting practice

**LLM-generated reporting package, 7 November 2026; pending author review.** This package reproduces saved results. It performs no fitting, resampling or new classification.

The main story is heterogeneity across models, market environments and outcomes. The primary analysis already supplies cell labels and temperature-zero/collapse qualifications; this package brings them together for reporting. An unresolved companion outcome stays explicit in the label. Lopsided labels concern price discovery. The primary classification strings are copied verbatim, including the specified unseen-collapse qualifiers.

## Sources and outputs

Input: the five current-cohort `experiment1/results/t51/<model>/ANALYSIS.json` files: GPT-4o-mini cohort 1, Gemma/DeepInfra cohort 1, Gemini cohort 3, Jev cohort 1, and Luna cohort 2. Every input is non-exploratory and records no incomplete core cells. `run_manifest.json` records their hashes and the output hashes.

- `primary_qualified_labels.csv`: all 30 saved label strings, associated contrasts and existing primary temperature-zero evidence.
- `primary_contrast_qualifications.csv`: all 40 core contrast classifications, available temperature-zero classifications, frozen robustness labels and collapse-report availability.
- `primary_collapse_components.csv`: seven saved numerical components. A missing component is not a finding of robustness.
- `finer_grid_qualifications.csv`: five saved 30-run point diagnostics. These are not independent replications.
- `report_qualifications.R`: reproducible tidyverse reporting, with jsonlite for reading the saved analyses.
- `R-sessionInfo.txt`: execution environment.

GPT-4o-mini, Gemma and Gemini have temperature-zero robustness observations. Jev and Luna have no temperature-zero variant. Luna's saved analysis sometimes describes the absence as a screen with no recorded outcome; its approved amendment supplies the substantive explanation, no available variant. C6 and C7 have no temperature-zero cells. The saved primary labels remain unchanged.

The collapse-sensitive claims are Gemma's C1 efficiency equivalence, GPT-4o-mini's C7 equivalence, and Luna's C7 advantage. Component tipping shares and probabilities of seeing no collapse are copied from the analyses. They describe the specified hypothetical scenario, not an estimated collapse rate or posterior probability of error.

## Bayesian scope

At the operator's direction on 7 November, current practice is reported without adding Bayesian extensions. The recovered Normal analysis and its fresh reproduction have their own posterior probabilities and model-adequacy qualifications. They do not include temperature-zero posterior fits or a separate posterior collapse-bound calculation. Existing primary checks can be read alongside those Bayesian results, but are not relabeled as Bayesian checks. No new posterior rule or consolidated cross-outcome Bayesian cell verdict is introduced.

The post-data joint-DP C6 and logistic-Normal sensitivity remain separate analyses. Source handoffs are historical records, not silently rewritten as new results. Frozen primary analyses, the frozen Bayesian script/plan, and all registered classifications are preserved.

## Reproduce

From the repository root:

```bash
Rscript Projects/AgenticCapital/Statistics/qualified-results-2026-11-07/report_qualifications.R
```

The script also accepts the repository root as its first argument. It uses the installed tidyverse and jsonlite packages; no provider calls are made. Independent agent reviews remain pending because `agentteams` is unavailable in this environment. Local source/output checks are recorded separately and are not independent review verdicts.
