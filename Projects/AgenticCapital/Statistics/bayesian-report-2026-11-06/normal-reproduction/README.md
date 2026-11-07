# Fresh Normal-model reproduction

**LLM-generated implementation and reporting; pending author review.** This is a fresh RStan
execution of the unchanged unweighted Normal model and Prior A/B constants, separate from the
recovered original CmdStanR summaries. It fits four original LLMs, efficiency and absolute price error,
under both priors; it does not fit Luna, loss shares, Bayesian C6 or logistic-Normal sensitivities.

## Inputs, target and selection

[Preparation](prepare_inputs.py) verifies approved plans, exact current-cohort confirmatory seeds,
cohort identity and model-specific final comparator hashes. Pilots and other cohorts are excluded.
[Input manifest](input_manifest.json) records 510 GPT-4o-mini, 412 Gemma, 541 Gemini and 860 Jev
confirmatory runs, the source identities, and prepared-input hashes. Relevant efficiency and price
cells are selected as disclosed in the recovered handoff; post-data scope decisions remain disclosed.

The grouped Normal likelihood was checked against the direct run-level expression for 64 actual
cells. The [144 fixed-parameter checks](fixed_parameter_target_checks.csv) verify the centered and
noncentered log-target relation, including the coordinate Jacobian. The [retry plan](retry_plan.json)
and [centered-refinement plan](refinement_plan.json) preserve the post-data computational changes.
No likelihood, prior constants or scientific event was changed by those refinements.

Sixteen first attempts, eight longer-warmup retries and six centered refinements were retained.
[Selection](selection.csv) uses complete four-chain sets: R-hat <1.01, bulk ESS >400, zero divergences,
zero depth hits, and every chain's E-BFMI >=0.2. Eight first attempts, two retries and six centered
fits passed and were selected. Selection used diagnostics only; no attempts were concatenated or
selected for substantive conclusions. Maximum selected R-hat is 1.00714; minimum bulk ESS is 866.55.
These computational rejection rules were specified after data collection, not newly attributed to
the original preregistration. Each retained chain supplies 2,000 post-warmup draws.

## Outputs and interpretation

- [48 marginal contrasts](marginal_contrasts.csv): C1–C5/C7 means, marginal equal-tailed 95% credible
  intervals and Monte Carlo errors. Efficiency is stored as a fraction; multiply by 100 for percentage points.
- [176 event summaries](event_probabilities.csv): marginal events and 32 same-outcome joint-family/C8
  events. Events use shared posterior draws, not products of marginal probabilities. Joint equivalence
  families C1/C3/C7 and C2/C4 were specified post-data; no all-outcome/all-model joint probability is claimed.
  Constant sampled indicators have unavailable MCSE; zero/one sample proportions are not exact certainty.
- [128 predictive rows](selected_predictive_checks.csv): 1,000 replicated datasets per selected
  cell/fit, descriptive mean/spread/skew checks, and analytic new-run support probabilities averaged
  over posterior draws. The rows include reused control blocks across model fits. They are neither
  128 independent tests nor 128 distinct experimental cells. Ninety-one skew-tail proportions fall
  outside [0.025,0.975], and the largest predicted support violation is about 11.593% in a control
  cell. This is distributional mismatch, not an LLM failure rate or a contrast-bias estimate. Price-error
  support checks assess negative predictions only; the upper grid-dependent bound is not checked.

Clean NUTS diagnostics do not establish model adequacy. A separate post-data logistic-Normal
efficiency sensitivity comparing endpoint-aware and logit-scale regularizers is reported in
[`../logistic-normal-sensitivity/`](../logistic-normal-sensitivity/README.md). That analysis does not
retroactively validate the Normal likelihood or establish improved model adequacy.
The [C6 proposal](../C6_MODEL_PROPOSAL.md) remains for model/prior review, with its scientific event
approved but no fitting authorized. No final qualified cell labels are produced by this package.

## Reproduction and retained arrays

Use a **new scratch directory inside this repository**, with the reviewed RStan, posterior, jsonlite
and digest packages and a working compiler. Copy this directory's scripts and both Stan files into
that scratch directory. Do not run against the durable package or existing output directories. From
the repository root, substitute that fresh path for `<scratch>` and execute in order:

```bash
python3 <scratch>/prepare_inputs.py
Rscript <scratch>/run.R
Rscript <scratch>/retry_geometry.R
Rscript <scratch>/centered_refinement.R
Rscript <scratch>/postprocess_final.R
```

These are the documented stages, not authorization for a new expensive or unreviewed run. Existing
outputs are refused. The retry and centered scripts guard the **current recorded batch** of eight
and six jobs; numerical variation on another platform may yield a different flagged set and stop
the guards. Do not bypass them or try arbitrary seeds: record and review any revised computational
plan. `run.R` itself may make its specified convergence-triggered second attempt, which can likewise
make this recorded retry schedule inapplicable. The stored seeds define this execution's provenance.

The [archive manifest](posterior_archive_manifest.json) gives repository-relative scratch root
`tmp/by-week/2026-W45/bayesian-normal-reproduction-2026-11-06` and hashes for all 30 retained attempt
arrays. Those arrays remain local and gitignored; they are not included in this durable report.
`selection.csv` paths are relative to that scratch root. Original November 1 draw arrays were not
recovered, and this fresh run does not retroactively supply their provenance. Scripts, plans,
diagnostics, summaries and [session information](sessionInfo.txt) are portable here; compiled model
objects and prepared raw input copies are not part of this report package.

Lifecycle headers on the retained utility copies were added after execution.
`executed_source_hashes.json` preserves the hashes of actual executed sources;
only Purpose/Lifecycle/Created comments differ. Original recorded plans reference
those executed-source hashes, while `manifest.json` hashes the annotated durable copies.
