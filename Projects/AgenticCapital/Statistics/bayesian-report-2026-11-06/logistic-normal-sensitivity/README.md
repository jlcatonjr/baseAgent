# Logistic-Normal efficiency sensitivity

**LLM-generated analysis and reporting; pending author review.** This is a post-data sensitivity analysis. The user authorized comparison of several logit-scale priors on 6 November 2026. It is separate from the recovered November 1 Bayesian summaries, the fresh Normal reproduction, the primary frequentist/Bonferroni analysis, and Bayesian C6. It does not change those analyses or supply a new Bonferroni result.

## Model and prior grid

The analysis used the verified 29,580 selected efficiency observations from four original LLMs. Each model fit was separate and contained ten cells: the three selected LLM conditions (LS-A, LS-B, LT-B), steep ZI-C, and six symmetric control cells. Controls recur across model fits; model-level results should not be pooled as independent experiments.

Exact outcomes equal to zero or one were retained as point-mass categories. For each cell, the three probabilities (zero, interior, one) had one of two Dirichlet priors: `Dirichlet(0.5, 9, 0.5)` or `Dirichlet(1, 18, 1)`. Both assign prior expected mass 5% to each endpoint; the comparison varies concentration, not expected endpoint frequency or symmetry. Only strict-interior observations were transformed by `logit` and modeled as Normal, with cell location `eta_c = nu + tau*z_c`, `nu ~ Normal(0, 2)`, `z_c ~ Normal(0, 1)`, `tau ~ HalfNormal(s_tau)`, and `sigma_c ~ HalfNormal(s_sigma)`. All nine combinations `s_tau, s_sigma in {0.5, 1, 2}` were fit under each endpoint prior: 18 settings per LLM and 72 settings total.

The reported cell estimand is unconditional expected efficiency, `p1 + pInterior * E[logit^-1(X_c)]`, integrating the logistic-Normal interior distribution. Contrasts are C1 (LLM LS-B minus symmetric ZI-C), C3 (LLM LT-B minus steep ZI-C), and C7 (LLM LS-B minus LLM LS-A). Positive values favor the first term. The hierarchy partially pools the ten heterogeneous cells within each LLM fit; that exchangeability assumption is not validated by this sensitivity. The continuous interior model approximates efficiency measurements on a finite ratio grid.

## Prior-predictive check

[`prior_predictive_cells.csv`](prior_predictive_cells.csv) records 25,000 draws per model-cell-prior scenario (720 rows). Prior expected cell means are centered near 0.50 and become very broad under larger logit scales. At `n=1000`, the prior expected endpoint count is 50 at each boundary. Its 97.5th percentile is about 228–246 under `D05_weak` and 173–183 under `D05_tighter`, showing that both priors permit much higher boundary frequencies than their 5% means suggest. The simulated sample-mean bands use a Normal approximation to the sampling distribution, not generated datasets. This check documents prior implications; it does not establish model adequacy.

## Posterior results

[`contrast_summaries.csv`](contrast_summaries.csv) contains 216 contrasts: four models, three contrasts, and 18 prior settings. [`prior_sensitivity_ranges.csv`](prior_sensitivity_ranges.csv) reports the range across those 18 settings for each model/contrast. Across the grid:

- GPT-4o-mini C1 means range from about −6.41 to −6.23 percentage points; C3 ranges from −8.80 to −8.48 points. Their 95% credible intervals remain below zero and below the −2-point margin. C7 is near zero, with posterior probability of being within ±2 points from 0.976 to 0.992.
- Gemma C1 means remain near zero (about −0.13 to +0.20 points). C3 is positive by about 1.15–1.49 points, but its uncertainty crosses zero and the ±2-point boundary: `P(delta > +0.02)` ranges 0.150–0.242 and `P(|delta| < 0.02)` ranges 0.755–0.842. C7 is positive by about 18.0 points across the grid.
- Gemini C1 and C3 means remain negative (about −3.37 to −2.96 and −3.66 to −3.52 points). C3's 95% intervals remain below −2 points; C1's intervals remain below zero but lie near the −2-point margin. C7 is positive by about 26 points.
- Jev C1 and C3 remain negative (about −5.47 to −5.29 and −7.89 to −7.79 points), with 95% intervals below −2 points. C7 is positive by about 82 points.

These are exploratory posterior summaries conditional on this model and the selected prior grid, not frequentist significance tests or revised primary classifications. The grid does not vary the endpoint prior mean, global location prior, exchangeability structure, or continuous approximation. There are no fitted-model posterior-predictive checks here. Constant posterior indicators have unavailable MCSE; other event MCSEs use the chain-aware posterior estimator.

## Diagnostics and provenance

All 72 final selected fits passed the recorded sampler gate: maximum R-hat 1.00842, minimum bulk ESS 981.31, zero divergences, zero hits at the configured tree-depth cap, and minimum E-BFMI 0.74089. The selections comprise 40 first attempts, 13 longer-warmup attempts and 19 higher-`adapt_delta` targeted retries. The [`run_manifest.json`](run_manifest.json) records the input hash, prior grid, attempts, selected diagnostics and executed-source hashes. The [`retry3_manifest.csv`](retry3_manifest.csv) freezes the 19 settings retried at `adapt_delta=.999`, maximum tree depth 17, 6,000 warmup and 2,000 retained draws; it is SHA-256 checked before retry. Attempts 1–2 used a tree-depth cap of 15; targeted retries used a cap of 17.

The initial retry seed formula (`base_seed + 1`) collided with some neighboring settings' primary seeds. Exact per-attempt seeds remain in the output metadata and diagnostics, and shared streams may correlate Monte Carlo errors across settings. The 19 targeted retries used a unique, disjoint seed range. This is a provenance limitation; it does not change the fitted targets. Files ending in `_executed.R` preserve the sources used for this run. The unsuffixed scripts are portable reproduction utilities; they support either a local `inputs/selected_runs.csv` or the `BAYESIAN_SENSITIVITY_INPUT` environment variable, and `prepare_inputs.py` builds the verified input from the repository records.

## Reproduction setup

Run in a **new scratch directory inside this repository**, not in this durable package. The included preparation utility finds the repository root, verifies the approved plans/comparator hashes, and writes `inputs/selected_runs.csv` plus `input_manifest.json`. For example, substitute a fresh path for `<scratch>`:

```bash
mkdir -p <scratch>
cp Projects/AgenticCapital/Statistics/bayesian-report-2026-11-06/logistic-normal-sensitivity/prepare_inputs.py <scratch>/
cp Projects/AgenticCapital/Statistics/bayesian-report-2026-11-06/logistic-normal-sensitivity/prior_predictive.R <scratch>/
cp Projects/AgenticCapital/Statistics/bayesian-report-2026-11-06/logistic-normal-sensitivity/zero_one_logistic_normal.stan <scratch>/
cp Projects/AgenticCapital/Statistics/bayesian-report-2026-11-06/logistic-normal-sensitivity/run_sensitivity.R <scratch>/
cp Projects/AgenticCapital/Statistics/bayesian-report-2026-11-06/logistic-normal-sensitivity/retry_failed.R <scratch>/
cp Projects/AgenticCapital/Statistics/bayesian-report-2026-11-06/logistic-normal-sensitivity/postprocess_sensitivity.R <scratch>/
cp Projects/AgenticCapital/Statistics/bayesian-report-2026-11-06/logistic-normal-sensitivity/retry3_manifest.csv <scratch>/
cp Projects/AgenticCapital/Statistics/bayesian-report-2026-11-06/logistic-normal-sensitivity/retry3_manifest.sha256 <scratch>/
python3 <scratch>/prepare_inputs.py
Rscript <scratch>/prior_predictive.R
Rscript <scratch>/run_sensitivity.R
Rscript <scratch>/retry_failed.R
Rscript <scratch>/postprocess_sensitivity.R
```

Use a scratch directory with no prior outputs; the runner refuses to overwrite `fresh-results`. The frozen targeted-retry script checks the 19-setting manifest, seed mapping and input hash and stops if the rerun's failure set differs. Do not bypass those guards; a different diagnostic pattern requires a newly reviewed computational plan. Reproduction requires installed RStan, `posterior`, `jsonlite`, `digest`, and `statmod` plus a working compiler. No network service or paid model call is used.

The complete RStan attempt objects (about 1.1 GB) remain in gitignored local scratch at `tmp/by-week/2026-W45/logit-sensitivity/fresh-results/`; [`posterior_archive_manifest.json`](posterior_archive_manifest.json) records their paths, hashes and sizes. [`derived_posterior_draws.rds`](derived_posterior_draws.rds) is the compact 44 MB set used for the reported summaries. Reproduction uses the selected runs whose SHA-256 is recorded in `run_manifest.json`; their source files are the existing model-specific `analysis.json`, LLM run records and final control blocks identified by the Normal-reproduction input manifest.

Bayesian C6 remains separate and unfitted: its joint-model likelihood and priors are pending review. The original posterior archive also remains unavailable. No publication or final qualified-cell decision is asserted here.
