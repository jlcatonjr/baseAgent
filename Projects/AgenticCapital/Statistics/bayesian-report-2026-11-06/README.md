# Bayesian reporting package — 6 November 2026

**LLM-generated completion/status report; pending author review.** Numerical source artifacts retain
their recorded provenance. This report distinguishes recovered results, newly executed diagnostics
and unfinished work; the entire secondary Bayesian workflow is not complete.

## Recovered and incorporated

- [Recovery manifest](recovery_manifest.json): source branch
  `origin/docs/bayesian-meeting-2026-11-02`, commit
  `4d616aea3a57d3f77c1a6606e849fdffdaeccdb2`. The recovered file hashes were verified against this
  source and the original plotting manifest.
- [Comparison CSV](all_available_comparisons.csv): 136 marginal summaries for four LLMs, both Priors
  A/B and the fitted efficiency/absolute-price-error outcomes. The manuscript selects 48 C1–C5/C7
  summaries; the remaining rows include descriptive C8 components and post-data exploratory Tier A
  comparisons. `EXISTING_COMPARISON` does not mean every reporting choice was preregistered.
- Models: GPT-4o-mini, Gemma 4 31B at DeepInfra, Gemini 3.1 Flash Lite (cohort 3), and Jev 1.13.
  GPT-6-luna is absent from these Bayesian fits.
- [Combined figure](all-models-all-comparisons.pdf): four pages, one per model. Intervals are
  marginal equal-tailed 95% credible intervals from 8,000 posterior draws per fit. Efficiency figures
  use percentage points; the CSV stores efficiency fractions. Price-error differences use price units.
- [Manuscript](../../paper/manuscript.Rmd): visibly LLM-marked secondary Methods and Results read the
  CSV directly, retaining both priors and the limitations of marginal reporting. No probability is
  reconstructed from marginal intervals. Gemini's threshold/MCSE qualification and the C5/C8 follow-through
  are attributed to the recovered handoff rather than represented as newly recomputed posterior results.

The [source plotting manifest](source_manifest.json) records an earlier plotting-source commit
`f73c0b661c00eb335b852a9365e80deedf4846e5`, the hashes of 16 posterior input files, and eight outputs
(seven PDFs and one CSV). This recovery includes only its combined PDF and CSV, alongside copied
documentation/manifests; it does not include all eight original outputs, raw draws or the original
plotting script. The recovery commit and plotting-source commit identify different provenance stages.

The copied [handoff](SOURCE_HANDOFF.md), [figure documentation](SOURCE_FIGURES_README.md) and
[ambiguity disclosure](SOURCE_AMBIGUITY_DISCLOSURE.md) preserve their source text. Their original
relative links and scratch paths are historical provenance, not promises that those locations exist
inside this recovered directory. Use the direct links in this report to navigate the recovered package.

## Newly completed prior-predictive checks

[Prior-predictive package](prior-predictive/README.md): six scenarios, efficiency, absolute price error
and realized-loss share under Priors A/B, each with 100,000 independent draws. Execution was on
6 November, after data collection; seeds are 2026110601–2026110606, in the row order recorded in
[the summary CSV](prior-predictive/prior_predictive_summary.csv). Its [manifest](prior-predictive/manifest.json)
records the frozen-plan and output hashes. Six PDFs, the implementation and R session information are
included. Separate review and checks of the theoretical means/variances were completed for this diagnostic.

This is marginal prediction for a new cell/run under the frozen untruncated Normal specification,
without observed data or posterior fitting. Support-violation rates are reported transparently;
the absolute-price-error check assesses the lower bound only. These checks do not validate posterior
adequacy, supply a joint event probability, or resolve C6. Appendix A of the manuscript reads the six
summary rows and links the figures. Diagnostic execution and plotting choices are explicitly post-data.

## Fresh Normal reproduction completed separately

[Fresh-reproduction report](normal-reproduction/README.md) and Appendix B record 16 first attempts,
eight longer-warmup retries and six exact-target centered refinements. Sixteen complete chain sets
were selected by diagnostics only: eight first attempts, two retries and six centered fits. No attempts
were concatenated; priors and the unweighted Normal target were unchanged. Selected maximum R-hat
is 1.00714, minimum bulk ESS 866.55, and all selected divergences/depth hits are zero. All 144
fixed-parameter target checks and grouped/run-level likelihood checks for 64 cells passed.

The 128 posterior-predictive rows include reused control blocks across fits: 91 skew-tail proportions
fall outside [0.025,0.975]. These are descriptive flags, not independent tests or calibrated p-values.
The maximum predicted support violation, about 11.593%, concerns a new Normal run outcome in a
control cell, not an LLM failure probability or contrast-bias estimate. Distributional mismatch remains
despite clean sampling. This new execution supplies 48 marginal and 176 event summaries, including
32 joint-event rows, separate from the original recovered results. Original posterior archives remain
missing; complete arrays for the 30 fresh attempts remain local, as recorded in the archive manifest.

## Post-data logistic-Normal efficiency sensitivity completed

The user authorized a comparison of several logit-scale regularizers on 6 November. The separate
[sensitivity package](logistic-normal-sensitivity/README.md) used verified efficiency data only,
preserved exact zero/one outcomes as point masses, and compared 18 prior settings for each of four
LLMs (72 fits). All selected chain sets pass the recorded sampler gates: max R-hat 1.00842, minimum
bulk ESS 981.31, no divergences or tree-depth hits, and minimum E-BFMI 0.74089. The package includes
720 cell summaries, 216 C1/C3/C7 contrasts, prior-predictive results, and a hash manifest for the full
local fit archive. The sensitivity is post-data and exploratory; endpoint-prior means, the exchangeable
cell hierarchy, and the continuous interior approximation remain fixed. No fitted-model
posterior-predictive check is reported. This is not a significance or Bonferroni result.

Across the grid, GPT-4o-mini and Jev C1/C3 means remain negative with credible intervals below the
−2 percentage-point margin. Gemini's C1/C3 means also remain negative; C3 stays below the margin,
while C1 lies close to it. Gemma C1 remains near zero; Gemma C3 is positive on average but uncertain
relative to zero and the ±2-point margin. C7 is near-equivalent for GPT-4o-mini and strongly positive
for Gemma, Gemini and Jev. These comparisons do not alter the primary classification.

## Pending work and limits

- Bayesian C6's event was approved after data collection on 6 November:
  `D = {e_L < .10, r_L < .10, e_L < e_ZIU, r_L < r_ZIU}`, with strict `P(D | data) > .95`.
  Here `e` and `r` denote exposure and realized-loss rates. The operator approved the joint-DP model
  and six prior candidates on 7 November; the completed five-model post-data sensitivity is reported in
  [the separate C6 package](../bayesian-c6-dp-2026-11-07/run_manifest.json) and the manuscript. It supports
  the joint event for Gemma, Gemini and Jev under all six candidates and does not establish it for
  GPT-4o-mini or Luna. This does not replace the primary bounds-based classifications or the recovered
  Normal model. The [joint-model proposal](C6_MODEL_PROPOSAL.md) preserves the model-development context.
- The original posterior archive, joint-event tables and full fit metadata are not recovered here.
  The handoff's original-fit diagnostics and joint probabilities are source reports, not independently
  recalculated results from this summary package.
- The logistic-Normal sensitivity is complete within the specified post-data grid; endpoint-prior
  means, exchangeability, the grid approximation and posterior-predictive adequacy remain unresolved.
  Posterior-predictive checks are completed for the fresh Normal fits and reveal concerns rather than
  establish adequacy. The existing primary temperature-zero/collapse qualifications and saved cell
  labels are now reported in [the current-practice package](../qualified-results-2026-11-07/README.md).
  At the operator's direction, no Bayesian temperature-zero fits or separate posterior collapse-bound
  calculation were added; primary checks remain labeled as primary evidence.
- The additional post-data decision-level analysis is computed and integrated into the manuscript;
  see [its report](../decision-level-2026-11-07/REPORT.md). It uses exact uniform-menu expectations at
  observed states, with ZI-C or ZI-U determined by menu constraints, and separates usable-quote
  metrics from unusable replies. Local reconstruction checks passed; this is not original-wheel
  replay, and independent and author review remain pending.
- The weighting error and post-data outcome-cell/family decisions remain disclosed; primary Bonferroni
  results are unchanged. C8's zero sampled all-controls events do not prove exact posterior probability
  zero, parity or inferiority to every control. The saved primary cell labels are reported separately;
  no consolidated cross-outcome Bayesian verdict or publication acceptance is asserted.
