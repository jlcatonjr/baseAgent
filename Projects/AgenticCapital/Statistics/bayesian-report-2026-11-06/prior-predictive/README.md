# Prior-predictive checks — 6 November 2026

**LLM-generated implementation and documentation; pending author review.**

This implements the prior-predictive appendix check in the frozen Bayesian analysis plan, sections 3.3–3.4 and amendment A2. It retains the specified untruncated Normal likelihood and both prior sets. It does not read observed outcomes, fit a posterior, revise a prior, or implement Bayesian C6.

The durable script is `Projects/AgenticCapital/Statistics/bayesian-report-2026-11-06/prior-predictive/run.R`. Only base R is required; no third-party libraries are used. It writes beside itself and refuses to overwrite any generated output, so running it directly in this already populated report directory will stop. Input/script/output hashes are recorded separately in the report manifest.

**LLM-generated reproduction instructions; pending author review.** From the repository root, copy the durable script into a new, empty scratch directory and run that copy, preserving the saved report artifacts:

```bash
mkdir -p tmp/by-week/2026-W45
prior_predictive_run_dir=$(mktemp -d tmp/by-week/2026-W45/prior-predictive-reproduction.XXXXXX)
cp Projects/AgenticCapital/Statistics/bayesian-report-2026-11-06/prior-predictive/run.R "$prior_predictive_run_dir/run.R"
Rscript "$prior_predictive_run_dir/run.R"
```

The new PDFs, summary CSV and runtime information appear in that scratch directory. Each reproduction uses a fresh directory; do not delete or replace saved report outputs to make the script run.

For each of efficiency, absolute price error and realized-loss share, under each of Priors A and B, the script produces 100,000 independent prior draws. Each draw samples a new population mean and between-cell scale, a new cell mean, its within-cell scale, and one run outcome. This is marginal prediction for a new cell/run. It does not generate a jointly dependent collection of cells under one shared hierarchy and cannot supply a joint contrast probability. Seeds, prior constants, empirical summaries and Monte Carlo standard errors for support-violation proportions are recorded in `prior_predictive_summary.csv`; `sessionInfo.txt` records the R environment.

The six PDFs each show the cell-mean and run-outcome distributions. The x-axis displays the central 99% for readability; histograms use all simulated draws, and no draw is clipped, truncated, discarded or replaced in the calculations. Dashed lines identify [0,1] for efficiency and realized-loss share, and the lower bound zero for absolute price error. The experiment supplies an additional grid-dependent upper bound on price error; this check does not assess that bound. Thus its reported price-error violation fraction is a lower-bound support check only.

These checks are executed after data collection, with the simulation design and plotting choices specified on 6 November. They must not be described as checks executed before collection. They diagnose implications of the frozen priors and likelihood, not adequacy of the fitted posterior or validity of final classifications. The loss-share prior check does not resolve the pending exposure/realized-loss joint model, priors or scientific event for Bayesian C6. Prior mass outside natural support is reported transparently and is not automatically a failure criterion or authority to change the frozen model.

Lifecycle headers on the retained utility copies were added after execution.
`executed_source_hashes.json` preserves the hashes of actual executed sources;
only Purpose/Lifecycle/Created comments differ. Original recorded plans reference
those executed-source hashes, while `manifest.json` hashes the annotated durable copies.
