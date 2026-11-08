# Decision-level quote departures from the matched uniform-menu benchmark

**LLM-generated exploratory draft, 7 November 2026. Local computation checks pass; independent agent and author reviews remain pending. Private Experiment 1 analysis.**

All five supplied archives are available and their checksums match. The 2,983 current-cohort confirmatory journals contain **5,080,095 decision opportunities**, of which **4,177 have unusable replies**. Pilots, robustness runs, diagnostics and previous cohorts are excluded from these descriptive estimates.

In the symmetric no-loss market, all five models' run-average profitable-crossing take rates exceed their matched uniform-menu expectations under Tier B and fall below them under Tier A. Quote-direction averages differ across models and roles. These are descriptions of actions in the states the LLM runs reached, rather than estimates of outcomes under an entire replacement policy.

## Data and validation

| Model | Cohort | Configuration | Confirmatory runs | Opportunities | Unusable replies |
|---|---:|---:|---:|---:|---:|
| GPT-4o-mini | 1 | v16 | 510 | 721,794 | 2,806 |
| Gemma 4 31B, DeepInfra | 1 | v19 | 412 | 720,873 | 100 |
| Gemini 3.1 Flash Lite | 3 | v20 | 541 | 920,717 | 1,219 |
| Jev 1.13 | 1 | v16 | 860 | 1,659,902 | 0 |
| GPT-6-luna | 2 | v22 | 660 | 1,056,809 | 52 |
| Total | | | 2,983 | 5,080,095 | 4,177 |

The input is `../agtData`, relative to the repository root. All five archive digests agree with both `SHA256SUMS.txt` and `MANIFEST.json`. Every one of the manifest's 4,048 journal members was checked for size and SHA-256, including members excluded from the analysis. Archives were streamed in place; no raw journals were extracted into the repository.

For each selected run, the analysis checks the exact frozen-plan seed set and cohort, the plan's own digest, agreement with the saved analysis's plan hash, and every run's simulation identity and model profile. Selected journal hashes agree with the manifest and run results. Canonical event-stream hashes and recorded code-identity hashes agree with the saved results.

The repository's journal validator checks consecutive event numbering, request/receipt integrity, prompt-text hashes and committed replies. Additional checks re-render each distinct prompt from the recorded state, re-parse replies, regenerate activation orders from the run seed, check legal menus and quote indices, and reconstruct book transitions, resting execution prices, quote identifiers, trades, outstanding-fill bookings, and final wealth. All checks pass. Recomputed `claim_gap`, `take_rate`, and `take_null` agree with the saved measures to absolute tolerance 1e-10.

This is a local reconstruction and validation of the supplied execution path using the retained analysis script and current repository helpers. It is **not a replay under the original installed 0.2.x wheels**, a fresh provider rerun, or cross-port conformance. The saved run records separately report replay `ok`. Local transition checks do not independently establish every stopping-condition rule or prove that the original simulation code was correct.

The supplier reports redaction scans with zero hits. That scan was not independently repeated here. Raw prompts, replies, provider metadata and request records are not exported in the analysis tables.

## Metric definitions

At each usable opportunity, let `q` be the chosen quote, `M` the legal displayed price menu, `U` a uniform draw from `M`, and `mu = E[U]`. The benchmark is ZI-C for constrained cells. In LS-U, the menu is unconstrained and the matching uniform benchmark is ZI-U. No baseline draw or RNG coupling is required.

- **Signed claim gap:** `mu - q` for buyers and `q - mu` for sellers. Positive values mean a more demanding quote than the menu mean; negative values mean a more concessive quote. This concerns quoted surplus, not realized profit or a claim that the quote is optimal.
- **Absolute center deviation:** `abs(q - mu)`. Its uniform baseline is `E[abs(U - mu)]`, generally greater than zero. **Absolute center excess** subtracts that baseline, so positive values mean more extreme quotes and negative values mean more central quotes by this moment.
- **Expected pairwise distance:** `E[abs(q - U)]`. **Pair excess** subtracts `E[abs(U - U')]` for independent uniform draws. These are deterministic menu expectations. They do not define an omnibus distance between complete policies, and a zero excess does not establish equality with a uniform policy.
- **Normalized signed and absolute-excess metrics:** divide by the legal menu span. Singleton menus contribute zero to raw departures and are excluded from normalized metrics; their separate denominator is retained.
- **Profitable-crossing take gap:** on opportunities with a strictly profitable standing offer, the actual take indicator minus the fraction of uniform menu choices that would cross it. An unusable reply counts as not taking. This supplementary measure therefore retains unusable replies, whereas quote-direction and quote-distance measures condition on usable replies.

Unusable replies are reported separately and never imputed as a quote or a zero quote departure. Zero realized unusable replies for Jev is an observation in this subset, not an assumption that its API cannot produce one.

Within a run, each defined opportunity has equal weight. Within a model/cell/role, each run with a defined metric has equal weight. Buyer and seller summaries are retained separately; the combined within-run summary weights their opportunities as observed. A run with no qualifying profitable crossing has an undefined take gap and is excluded from that metric's run mean. `runs_defined` records the denominator for every metric.

R calculates descriptive 95% percentile bootstrap intervals using 4,999 resamples of **runs**, seed 20261107. They are marginal, approximate, unadjusted intervals; they do not provide simultaneous coverage across the displayed estimates or a new confirmatory classification. Individual decisions are not treated as independent replications. The reported means are not opportunity-pooled rates across runs.

## Symmetric-market comparison

Tier A supplies value and menu information. Tier B additionally supplies the order book and computed menu consequences. The following gaps are relative to the uniform-menu benchmark evaluated at each arm's own realized states. The two arms do not share an identical set of market states.

**Profitable-crossing take gap, percentage points; run mean [descriptive 95% interval]:**

| Model | Tier A, LS-A | Tier B, LS-B |
|---|---:|---:|
| GPT-4o-mini | −12.83 [−13.21, −12.47] | +45.73 [+44.81, +46.70] |
| Gemma 4 31B | −29.27 [−29.70, −28.83] | +20.37 [+19.68, +21.11] |
| Gemini 3.1 Flash Lite | −24.44 [−24.84, −24.03] | +38.56 [+36.44, +40.60] |
| Jev 1.13 | −68.42 [−68.69, −68.16] | +19.99 [+19.27, +20.71] |
| GPT-6-luna | −11.17 [−11.80, −10.53] | +35.84 [+34.83, +36.77] |

**Usable quote direction and absolute-center excess, price units; run means:**

| Model | Signed gap A | Signed gap B | Absolute-center excess A | Absolute-center excess B |
|---|---:|---:|---:|---:|
| GPT-4o-mini | −2.630 | −3.142 | −2.202 | +2.751 |
| Gemma 4 31B | +1.796 | −6.709 | −1.880 | +1.459 |
| Gemini 3.1 Flash Lite | +12.487 | −2.332 | +5.115 | +2.781 |
| Jev 1.13 | +17.708 | −5.115 | +11.017 | +2.626 |
| GPT-6-luna | +2.986 | −3.600 | +2.196 | +2.785 |

All models have a negative combined signed gap under Tier B, but the role split matters:

| Model, Tier B | Buyer signed gap | Seller signed gap |
|---|---:|---:|
| GPT-4o-mini | +2.899 | −9.137 |
| Gemma 4 31B | −6.180 | −7.241 |
| Gemini 3.1 Flash Lite | +2.554 | −7.225 |
| Jev 1.13 | −2.781 | −7.464 |
| GPT-6-luna | +0.856 | −8.074 |

For GPT-4o-mini, Gemini and Luna, the combined negative Tier B mean coexists with a positive buyer mean. Calling both sides uniformly concessive would obscure this difference. More frequent profitable taking also does not establish market-level efficiency or explain the registered efficiency contrasts: execution price is the standing quote's price, and many different submitted quotes can trigger the same immediate trade.

See [the symmetric-market figure](symmetric-policy-comparison.pdf). Full results cover all five core cells per model (LL-B, LS-A, LS-B, LS-U, LT-B), three role groups and 14 metrics, yielding 1,050 metric-summary rows. The figure and these tables emphasize the symmetric comparison for readability, not because other cells were omitted from the analysis.

## Computation checks and review status

`validate_analysis.py` accepts an unchanged real journal and rejects five deliberate corruptions of activation order, quote choice, wealth, receipt reply and opportunity book state. The tests recompute the top-level trace digest after corruption so a hash mismatch alone cannot explain rejection. Sixty-three uniform-expectation checks include the independent closed-form pairwise-distance identity for equally spaced menus; 30 transition cases check crossing and resting execution prices. Python independently cross-checks all 1,050 R means, defined-run counts and interval bounds against the exported run summaries.

These checks pass. They are local self-checks, not independent agent audit verdicts. `agentteams` is absent from this machine's PATH and current Python environment; the required dispatch command failed with `command not found`. No dispatch nonce, independent adversarial/conflict/technical review, security clearance, or proposal-ledger verification is claimed. Independent review and author acceptance remain outstanding before incorporating claims into an accepted manuscript. This report does not authorize publication of the journals.

The analysis is post-data and exploratory. It does not change the registered primary analyses, C6 findings, Bayesian models, or qualified Follow/Add/Subtract labels. Behavior conditional on usable replies is a selected subset; state distributions differ by policy; repeated provider behavior and cohort-specific settings remain relevant limits. The signed and absolute moments do not identify internal reasoning, learning or general cognition. The original market-level results and their recorded Jev departure remain separate.

## Files and reproduction

- `analyze_journal_decisions.py`: archive, provenance, journal and state validation; exports per-run summaries without raw texts.
- `<model>.validation.json`: per-model source identities and validation coverage.
- `<model>.runs.csv` and `run_summaries.csv`: 8,949 rows total across the combined, buyer and seller views of 2,983 runs. These views are not independent replications.
- `coverage.csv`: 75 model/cell/role groups and their counts.
- `cell_summaries.csv`: 1,050 metric rows with defined-run denominators and descriptive intervals.
- `summarize_journal_decisions.R`: R summaries and figure; `R-sessionInfo.txt` records its runtime.
- `tidyverse_parity_checks.json`: comparison with the preceding base-R outputs. The tidyverse conversion preserves all 8,949 run rows, 1,050 summary rows and 75 coverage rows; maximum absolute numeric differences are below 6e-14. CSV logical spelling and numeric serialization differ.
- `validate_analysis.py` and `computation_checks.json`: local validation tests and independent-language summary checks.
- `run_manifest.json`: input and output hashes, execution scope and review limitations.

Run from the repository root, with the private archives present in `../agtData`:

```bash
python3 Projects/AgenticCapital/Statistics/decision-level-2026-11-07/analyze_journal_decisions.py --model gpt-4o-mini
python3 Projects/AgenticCapital/Statistics/decision-level-2026-11-07/analyze_journal_decisions.py --model gemma-4-31b-it-deepinfra
python3 Projects/AgenticCapital/Statistics/decision-level-2026-11-07/analyze_journal_decisions.py --model gemini-3.1-flash-lite
python3 Projects/AgenticCapital/Statistics/decision-level-2026-11-07/analyze_journal_decisions.py --model jev-1.13
python3 Projects/AgenticCapital/Statistics/decision-level-2026-11-07/analyze_journal_decisions.py --model gpt-6-luna
Rscript Projects/AgenticCapital/Statistics/decision-level-2026-11-07/summarize_journal_decisions.R
python3 Projects/AgenticCapital/Statistics/decision-level-2026-11-07/validate_analysis.py
```

The extractor uses the Python standard library plus repository modules. The R script requires tidyverse: readr handles CSV input/output, dplyr and tidyr organize grouped data, purrr applies the bootstrap summaries, and ggplot2 renders the figure. The seed, bootstrap algorithm, group order and metric order are preserved from the preceding implementation. Installed package versions are recorded in `R-sessionInfo.txt`; this machine already had tidyverse installed, so no installation was performed. No provider query or model fitting is required. Output hashes are recorded for this execution; independently regenerated PDFs may differ in metadata. The report and manifest require reconciliation if the underlying data or analysis specification changes.
