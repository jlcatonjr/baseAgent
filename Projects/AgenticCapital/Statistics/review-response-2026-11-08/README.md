# Review-response reporting package — 8 November 2026

LLM-generated post-data reporting, pending author and independent review. No primary classifications,
frozen plans or source result records are changed. No provider requests are made.

The package reproduces 2,983 current-cohort confirmatory LLM runs plus 150 finer-grid diagnostic runs,
using the exact frozen-plan seeds and recorded cohort identities. Each LLM uses its hash-matched
control block (v16, v19, v20 or v22). Historical v15 controls are included only for stability checks.
The derived input cache has 67,133 records and is ignored by git; it is regenerated from the private
repository's result records. `input_manifest.json` records input hashes.

Run from any directory:

```bash
python3 /path/to/baseAgent/Projects/AgenticCapital/Statistics/review-response-2026-11-08/prepare_inputs.py
Rscript /path/to/baseAgent/Projects/AgenticCapital/Statistics/review-response-2026-11-08/summarize_results.R
python3 /path/to/baseAgent/Projects/AgenticCapital/Statistics/review-response-2026-11-08/collection_inventory.py
python3 /path/to/baseAgent/Projects/AgenticCapital/Statistics/review-response-2026-11-08/role_diagnostics.py
Rscript /path/to/baseAgent/Projects/AgenticCapital/Statistics/review-response-2026-11-08/summarize_roles.R
```

The role diagnostic additionally needs the private `../agtData` archives. It streams them in place and
exports no raw prompts or replies. All five archive hashes and 3,133 selected journal hashes are checked
(2,983 confirmatory plus 150 finer-grid runs).
Python prepares source-validated inputs; R uses tidyverse for summaries and presentation. R session
information, seed 20261108 and 4,999 replicates are recorded. The scientific choices are post-data.

## Estimands and uncertainty

Means give equal weight to runs with a defined metric. Price statistics condition on trading;
buyer shares condition on positive total gains. Within-run price SD is reconstructed from the native
RMS-about-midpoint and signed mean-price error by `sqrt(max(0, rms_err^2 - signed_err^2))`, then averaged
across defined runs. It measures within-run transaction dispersion rather than between-run variability.
Price differences compare mean run prices, rather than pooling every transaction across runs.

New 95% intervals are marginal percentile run-bootstrap intervals with no multiplicity adjustment.
Parameterizations are resampled independently; shared control blocks reused for several LLMs/versions
are not independent replications. All 30 corresponding primary effect means match the saved artifacts
to below 1e-10 (`saved_effect_parity.csv`); the maximum discrepancy is recorded in `report_manifest.json`.
New intervals do not replace registered intervals or classifications. Original descriptive institution
interaction estimates/intervals and C6/C8 bounds are copied separately.

`gains_shortfall` is maximum gains times (1 − efficiency); `allocation_residual` subtracts the recorded
remaining continuous gains. This is an accounting remainder, not a causal decomposition. Extramarginal
trade shares and remaining gains describe allocation patterns, not identified decision mechanisms.

## C6 and C8

`c6_rates_and_bounds.csv` keeps the primary mean, upper bound, comparator mean/lower bound and label.
Additional post-data LLM lower bounds invert the same bounded-mean Bernoulli-KL form at alpha 0.003125;
`bounded_mean_checks.json` checks the tail equation against all ten saved upper bounds. These extra
bounds are outside the registered family. GPT-4o-mini's realized-loss lower bound is about 34.31%;
Luna's is 9.46%. The joint discipline labels remain unchanged.

`primary_c8.csv` gives every saved per-control difference and lower bound. The all-five event remains
not shown; a negative lower bound does not itself establish inferiority.

## Diagnostics and ambiguity

`reversed_menu.csv` copies both price and consequence diagnostics, including usable-state denominators,
exact sign-test p-values, descriptive intervals and the source flags. `screen_inventory.csv` covers
62 available exploratory, production and cohort-condition records under 20 distinct model/profile
names. Stages and repeated screens must not be counted as distinct independent models.

`role_diagnostics.py` flags usable integer chat replies which can denote a legal price but decode as
an index to a different price. Such candidates include legitimate index choices; their counts are not
estimated error counts. For the three chat profiles present in the earlier diagnostic, candidate counts reproduce its
upper-candidate census; Luna is now covered. Jev's structured index endpoint is outside this free-text rule.

The earlier `index_sensitivity.py` and `c7_ambiguity_bounds.csv` are retained historical optional
diagnostics, superseded for manuscript reporting by the condition-specific census. The old bound allows every no-loss run containing a candidate to take any efficiency in
[0,1], holding other runs fixed. All GPT-4o-mini Tier A/B runs are flagged; its descriptive C7 range
is [−1,+1]. Bounds for the other chat profiles are likewise uninformative. This shows that robustness
cannot be certified under the broad ambiguity assumption; it does not show a large actual error
impact. No intended choice is guessed, no reply is silently recoded, and no fixed reply stream is
represented as valid new provider behavior after a changed market history.

## Outputs

### Second-review extension

`role_run_inputs.csv` contains two rows per selected run, one per role, with counts and sufficient
statistics only. Every reconstructed any-loss rate matches the saved run measure, including its
defined/undefined pattern. An initiating loss occurs when the acting trader crosses the standing
opposite quote and itself loses. A standing loss occurs when the counterparty takes that trader's
standing quote. Both participants can lose, so their loss counts need not sum to the any-loss count.
All selected journals record ascending menus. Every decoded usable index is checked against the
recorded submitted price, and the complete committed event sequence matches the saved trace hash.

`role_summaries.csv` gives equal-run means and marginal percentile 95% intervals, with total and
defined-run counts; zero empirical bootstrap bounds do not establish zero underlying probability.
`role_pooled_counts.csv` gives separate pooled counts and ratios. Roles share bootstrap run weights;
parameterizations are resampled independently. The second-review summaries use seed 20261109 and
4,999 replicates, separately from the original descriptive summaries. `role_summary_checks.json`
records parity and accounting checks; `R-role-sessionInfo.txt` records the R environment.

The ZI-U role benchmark reconstructs 1,000 symmetric v16 control runs with current retained code.
After restoring historical code metadata in the start event, every complete event-stream hash
equals its saved control trace hash. Wealth, event counts and native measures also match. This is
not execution under the historical wheel. `role_diagnostic_manifest.json` pins source records,
archives, configuration and control evidence. No provider capability is used.

`ambiguity_by_condition.csv` includes all five confirmatory parameterizations and the finer grid,
split by buyer, seller and both roles. It reports exposure, not identified errors. The earlier
Gemma/Gemini/GPT estimates extrapolate between menu conditions; no validated Luna/finer-grid error
estimate is supplied. The nearly unrestricted historical run-contamination bound is omitted from
the revised paper and is not selectively treated as a C7 robustness test.

`allocation_accounting.csv` gives Tier B minus ZI-C differences in shortfall, remaining continuous
gains and their remainder, with jointly bootstrapped intervals satisfying the identity. Maximum
continuous gains among the untraded participants use the driver's `max_gains` definition; completed
trades and the optimal remaining allocation are disjoint. The remainder is the shortfall after adding
those remaining gains; this does not explain causally why the completed trades occurred.
`allocation_correlations.csv` gives within-policy run-level efficiency/extramarginal-share
correlations with descriptive bootstrap intervals, without a new hypothesis test.

`buyer_share_cautions.csv` flags unconstrained signed-gain ratios. When sellers lose and total gains
are small, buyer gains divided by total gains can be very large or outside [0,1]. These ratios
remain in the native input and full summaries for provenance but are excluded from the convenience
allocation export and from distributional interpretation. `plan_provenance.csv` records full plan
and analysis-code hashes, freeze/approval/publication timestamps, and the recorded approver. These
are private repository records, not public registry preregistrations.

- `descriptive_summaries.csv`, `price_and_distribution.csv`, `allocation_and_losses.csv`: means,
  defined-run counts and descriptive intervals.
- `descriptive_differences.csv`: price, efficiency and selected allocation differences.
- `control_version_stability.csv`: mean ranges across v15 and the matched versions.
- `primary_effects.csv`, `primary_c6.csv`, `primary_c8.csv`, `saved_interactions.csv`: retained values.
- `signed_price_shifts.pdf`, `symmetric_efficiency_levels.pdf`: reproducible main figures.
- `coverage.csv`, diagnostic CSVs, manifests and checks: reproduction evidence.

The glossary in manuscript Appendix A.1 governs the paper. Literal field names such as `cell` in
source records are preserved by the reader. Public data access has not been established; source
records and journal archives remain private. These local checks are not independent peer review.
