# Bayesian comparison figures — 2 November 2026

These figures visualize the selected November 1 unweighted posterior fits. They add no new fits and do not complete the remaining robustness or model-adequacy work. Read the [analysis handoff](../../BAYESIAN_ANALYSIS_HANDOFF_2026-11-01.md) and [meeting briefing](../../MEETING_NOTES_2026-11-02.md) for scientific context and pending decisions.

## PDFs

- [All models and outcomes](all-models-all-comparisons.pdf) — four pages, one per model.
- [Efficiency comparisons](all-models-efficiency.pdf) — four pages, one per model.
- [Absolute price-error comparisons](all-models-price-error.pdf) — four pages, one per model.
- [GPT-4o-mini](gpt-4o-mini-all-comparisons.pdf).
- [Gemma 4 31B](gemma-4-31b-it-deepinfra-all-comparisons.pdf).
- [Gemini 3.1 Flash Lite](gemini-3.1-flash-lite-all-comparisons.pdf).
- [jev-1.13](jev-1.13-all-comparisons.pdf).

## Coverage and interpretation

Each figure shows posterior means and marginal equal-tailed 95% credible intervals under Prior A and Prior B. Every difference uses paired cell-mean draws from the same fitted posterior. There are 8,000 draws per fit. Numerical labels give the mean and interval endpoints. Efficiency differences use percentage points; price-error differences use price units. Higher efficiency and lower absolute price error are favorable. The dashed line marks zero. Efficiency panels have different axis ranges, held consistent across models within each panel.

For each model and prior, the package includes all same-world LLM-versus-control comparisons supported by the fitted cells, plus the symmetric Tier B-minus-A comparison:

- **14 efficiency comparisons:** symmetric Tier B and Tier A each versus ZI-C, TAKE, ZIP, ZIP-posted, ZIP-tuned and GD; steep Tier B versus ZI-C; and symmetric Tier B minus Tier A.
- **Three price-error comparisons:** symmetric Tier B, steep Tier B and lopsided Tier B, each versus its corresponding ZI-C baseline.

This yields 136 rows across four models and two priors in [the numerical summary](all_available_comparisons.csv). The `scope` column marks the newly derived symmetric Tier A/control contrasts as **exploratory post-data**. `EXISTING_COMPARISON` identifies a contrast already summarized in the selected analysis; it does not imply that every reporting choice was preregistered. Outcome-specific cell selection and joint reporting families were clarified after data collection, as disclosed in the handoff.

Lopsided efficiency and informed-control price errors were not included in these fitted models. They have no posterior intervals in this package. This package does not cover every possible comparison in the experiment or arbitrary cross-world/control-versus-control differences.

These intervals are marginal, not simultaneous, and do not establish joint superiority. An interval above zero does not by itself establish improvement beyond the registered materiality margin. C5 price discovery uses a directional rule and additional safeguards. The PDFs do not assign final qualified classifications. C6 discipline, remaining collapse/temperature-zero qualifications, logistic-Normal sensitivity, prior-predictive figures and adequacy checks remain outside this plotting task.

## Provenance and verification

[manifest.json](manifest.json) records the source Git commit, SHA-256 hashes of the 16 saved posterior draw files and local plotting script, and the byte sizes and SHA-256 hashes of the seven PDFs and summary CSV. The posterior draws and plotting script remain in local gitignored scratch; they are not included in this sharing package. The source paths in the manifest identify local provenance rather than downloadable artifacts.

The PDFs and CSV are byte-for-byte copies of the latest local plot package. The plotting checks reproduced saved C1–C5/C7 means and interval endpoints and informed-control comparison means to a tolerance of `1e-10`. All 16 input matrices were checked for the expected named cells, 8,000 finite numeric draws and valid interval ranges. An expanded Gemma PNG was visually inspected; this was a sample inspection, not an independent visual review of every page.
