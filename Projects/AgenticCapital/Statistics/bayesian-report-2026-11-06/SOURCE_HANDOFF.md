# Bayesian analysis handoff — 1 November 2026

**Operator:** John Schuler. **Status:** stopping for now at John's request; resume later. This is a record of completed work and remaining tasks, not a claim that the entire secondary analysis is complete. No external message, commit, merge or publication was performed by this session.

## Decisions retained

- Fit one hierarchy per LLM and outcome, with joint estimation and partial pooling of the relevant cells within each fit. No pooling across LLMs or outcomes. Derive contrasts and joint events from shared posterior draws; do not impose a Bayesian Bonferroni adjustment.
- Remove the erroneous failure-rate likelihood weighting and disclose the preregistration ambiguity. The frozen plan and R script remain unchanged. See [the dated disclosure and decision record](../experiment1/plan/BAYESIAN_PREREGISTRATION_AMBIGUITY_2026-10-28.md). Kevin's reply accepted disclosure and removal.
- Retain the distinction between registered market-outcome analysis and the additional post-data decision-level analysis. For the latter, absolute departure assigns zero departure to unusable replies and averages over all eligible opportunities, giving a lower bound on mean absolute departure from matched baseline decisions. Directional analysis is conditional on usable replies. This does not establish a bound on whole-market causal effects.
- Exclude irrelevant structural-loss cells from loss modeling and irrelevant Tier A price error from the price contrasts. Outcome-specific cell selection was clarified after data collection and affects which cells share hyperparameters; that scope is disclosed in the analysis report.

## Inputs recovered and checked

Kevin supplied original final comparator blocks on branch `exp1/final-comparators-v16-v19-v20-2026-10-30` (PR #273). The run and summary files for v16, v19 and v20 were extracted into local scratch without switching branches. All six hashes match the model-specific saved `ANALYSIS.json` records. Each summary records zero violations and zero determinism-check mismatches.

- v16: GPT-4o-mini and jev-1.13.
- v19: Gemma 4 31B at DeepInfra.
- v20: Gemini 3.1 Flash Lite, cohort 3.

LLM inputs are the exact approved current-cohort confirmatory seeds: 510 GPT runs, 412 Gemma runs, 541 Gemini runs and 860 jev runs. Pilots and other cohorts are excluded.

## Completed fitting and diagnostics

Sixteen unweighted fits completed: four LLMs × efficiency/absolute-price-error outcomes × Prior A/B. Each fit used four chains, 2,000 warmup iterations and 2,000 retained draws per chain. The frozen per-cell Normal likelihood, hierarchy and prior constants were retained. An algebraically equivalent grouped Normal likelihood using count, mean and sum of squared deviations accelerated computation; fixture and actual-data equivalence checks passed. Omitting generated predictive draws did not change the posterior target, but no posterior-predictive check is thereby claimed.

Selected fits pass the registered monitored-parameter criteria: maximum R-hat **1.00456**, minimum bulk ESS **1178.54**. There are **zero divergences** and **three tree-depth hits** across two selected fits. Severe jev efficiency tree-depth saturation was resolved with dense-metric refinement. Selection between completed sampler attempts used diagnostics only, never substantive results; complete chain sets were retained separately, not concatenated. Per-fit provenance distinguishes diagonal metric/depth 12 from dense metric/depth 15; target acceptance was .99.

The selected package contains **48 marginal contrast summaries** and **32 joint-event probabilities**. The efficiency equivalence family is C1/C3/C7; the price equivalence family is C2/C4. Those joint reporting families were specified after data collection and are labelled accordingly. They are not a joint distribution across outcomes or LLMs. Marginal classifications are not simultaneous classifications or final qualified cell labels.

### Results discussed with John

| Model | Symmetric efficiency vs ZI-C | Steep efficiency vs ZI-C | Tier B minus A efficiency |
|---|---|---|---|
| GPT-4o-mini | About 6.1 percentage points lower | About 8.1 points lower | About +0.04 points; equivalent |
| Gemma | Equivalent, within the 2-point margin | Unresolved near the equivalence/material-improvement boundary | About +18.4 points |
| Gemini | Borderline at the .95 posterior threshold | About 3.4 points lower | About +26.6 points |
| jev | About 5.1 points lower | About 7.8 points lower | About +83.2 points |

Gemini C1 needs an explicit Monte Carlo qualification: P(materially lower) is .947625 under A (MCSE .002703) and .952875 under B (MCSE .002663). Both are within two MCSE of .95. Do not present the nominal threshold difference as a stable classification or established prior sensitivity.

Gemma and Gemini meet the symmetric/steep price-error equivalence margins jointly in all retained draws under both priors. GPT has materially higher symmetric price error and unresolved steep price error; jev has materially higher price error in both worlds. Sample probabilities of zero or one are Monte Carlo estimates, not proofs of exact posterior probabilities.

## C5 price-discovery follow-through completed

Recomputed safeguards and finer-grid diagnostics from the original comparator records and current-cohort published runs. Results match the saved primary-analysis checks. All models have 60/60 LL-B runs trading and pass both safeguards: mean trades at least half ZI-C and mean defined run-level RMS error no greater than ZI-C. No centering-only flag is triggered.

Bayesian classifications use the amended directional regions and strict probability >.95: adds materially for difference below −5, otherwise adds below zero, otherwise subtracts above zero, otherwise unresolved. Both priors agree on the classifications below. Primary bootstrap results remain unchanged.

| Model | Bayesian spacing-5 result | Observed error difference, spacing 5 | Spacing 1 | Finer-grid qualification |
|---|---|---:|---:|---|
| GPT-4o-mini | Adds materially | −10.731 | −8.804 | Full agreement |
| Gemma | Adds | −3.783 | −3.710 | Full agreement |
| jev | Adds materially | −5.975 | −3.653 | Direction agrees, but materiality does not |
| Gemini | Subtracts | +0.361 | −3.118 | Direction reverses |

Negative differences favor the LLM. Finer-grid agreement is a registered point-estimate diagnostic using 30 runs, not an independent Bayesian replication. Gemini's primary bootstrap C5 classification is **unresolved**, whereas its spacing-5 Bayesian classification is **subtracts**; report the disagreement and the grid sensitivity rather than overriding either result.

## C8 all-controls follow-through completed

Recomputed simultaneous superiority over TAKE, ZIP, ZIP-posted, ZIP-tuned and GD from the same efficiency posterior draws. For every LLM and both priors, zero of 8,000 draws meet the all-five criterion at either margin zero or .02. Thus **outperformance of all five informed controls is not shown under either threshold interpretation**. The discrepancy between the old Bayesian table and amended specification remains disclosed but does not change this finding.

GD has no positive-difference draws in any LLM/prior sample and prevents the all-five result. Other individual comparisons can favor LLMs. Failure to satisfy C8 does not establish equivalence or inferiority to every control. Individual-control decompositions are descriptive, not newly registered replacement success criteria. The controls' different information and memory must remain explicit.

## Next work, in order

1. **Clarify C6's Bayesian event before implementing it.** The primary analysis is specified: both exposure and realized-loss rates must satisfy the registered Chernoff–Hoeffding bounds against tolerance .10 and ZI-U, with its trading gate and undefined-denominator handling. The Bayesian amendment says to compute posterior probability against these bounds but does not uniquely specify the two-rate model/event. Do not silently invent an exposure prior, assume rate independence, or substitute a one-rate loss model. Unchanged primary C6 results remain available.
2. Integrate remaining qualifications, including applicable temperature-zero robustness and collapse qualifiers, before final Follow/Add/Subtract cell labels. C5 safeguards and C8 negative finding are now completed supplements; earlier notes marking them wholly deferred are superseded by those supplements.
3. Complete outstanding prior-predictive figures, logistic-Normal sensitivity and model-adequacy checks, with any necessary specification recorded explicitly. Do not label the entire preregistered secondary workflow complete yet.
4. Obtain the redaction-cleared decision-level journals or a verified extract from Kevin for the additional absolute/directional analysis. Kevin reports about 13 GB of journals and asked which models/cells are needed. Locate captured baseline/state pairing and identify the baseline RNG rule. The present market-outcome fits did not require these journals.
5. Package the reviewed outputs deliberately for sharing or a PR when requested. Current numerical outputs are local and gitignored; this tracked-path handoff preserves the status, not the complete numerical archive.

## Local artifact locations

All paths below are relative to the repository root.

- **Selected output package:** `tmp/by-week/2026-W44/john-bayesian-analysis/results-2026-11-01-selected/`.
- `ANALYSIS_REPORT.md`, `posterior_contrasts.pdf`, `contrasts.csv`, `joint_events.csv`, `probability_mcse.csv`.
- **C5:** `C5_QUALIFIED_REPORT.md`, `C5_qualified_results.csv`, `C5_safeguards.json`.
- **C8:** `C8_FOLLOWTHROUGH.md`, `C8_control_comparisons.csv`.
- **Provenance:** `selected_fits.json`, `metadata.json`, per-fit `fit_metadata.json`, raw chain CSVs and `mu_draws.rds`. `postprocessing_supplements` in selected metadata identifies C5/C8 completion after sampling.
- **Execution:** immutable `run_unweighted-final-2026-11-01.R` and `run_unweighted-dense-2026-11-01.R` beside the output package; scripts for summarization, plotting, MCSE, C5 and C8 are also there.
- **Inputs/software:** `comparator-inputs/`, `dependency-review/`, `r-library/`, `toolchain/cmdstan-2.37.0/`, and consolidated LLM JSONL files under the same scratch root. CmdStanR 0.9.0 and CmdStan 2.37.0 were installed locally after separate security review. No paid model calls were made.
- **Earlier attempts:** run2 was superseded after sampler flags and an in-flight source-edit parse failure. Run3 and dense runs supply the diagnostic-selected fits. Do not aggregate arbitrary prior attempts or concatenate their draws.

The multi-file work received separate adversarial and conflict reviews. Selected-output, C5 and C8 consistency reviews passed with the qualifications recorded above. Frozen files are preserved. At handoff, the ambiguity note, daily summary and this handoff are uncommitted additions; inspect `git status` before any later work.
