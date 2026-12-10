# Bayesian preregistration: weighting ambiguity disclosure

**Date:** 28 October 2026

**Status:** Post-data disclosure and analysis decisions, recorded at John Schuler's direction in session. The decisions below are John's directions in this conversation; coauthor approval is not asserted. The frozen plan and script remain unchanged.

The frozen [Bayesian analysis plan](bayesian_analysis_plan_v1.md) contains an unresolved inconsistency in its reweighted sensitivity analysis. Section 4.3 specifies the likelihood weight

```
w_c = r_max / max(r_c, 0.001)
```

where `r_c` is a cell's mean unusable-reply rate. Amendment A7 supersedes the earlier interpretation and states that reweighting should widen intervals to reflect the worst cell's failure exposure, but supplies no replacement formula. The stated formula can give observations weights greater than one, increasing their likelihood contribution and generally narrowing intervals. When all cell failure rates are zero, it gives all LLM observations zero weight. Thus the equation and the amended interpretation do not specify a single coherent procedure.

**This ambiguity weakens the preregistration, but does not invalidate it in its entirety.** It reduces the advance specificity and evidential force of the affected weighted sensitivity analysis: selecting a resolution after data collection introduces analytical discretion that must be disclosed. It does not erase the prior specification of the unweighted Bayesian model, its two prior sets, the descriptive failure-rate report, or other clearly specified components. Those components retain their preregistered status to the extent that their execution follows their respective specifications; this note does not resolve other implementation or model issues. The separately registered primary Bonferroni analysis is not changed by this weighting ambiguity.

Any resolution must identify the exact weighting rule, its zero-rate treatment, its interpretation, and when and by whom it was chosen. Any resulting analysis must distinguish the original written formula from a post-data correction or additional sensitivity analysis. A literal implementation may document the consequences of the original equation, but cannot establish that the amended intention was fulfilled. Results from a corrected procedure must not be presented as though that correction had been unambiguously preregistered.

The frozen plan and R script are preserved unchanged. Their inclusion in the recorded freeze establishes the text and code retained at that time; it does not establish separate approval of every equation or resolve the internal inconsistency. This disclosure records the limitation transparently rather than treating the whole preregistration as either fully determinate or without value.

## Decisions recorded on 28 October 2026

### Scientific purpose and the hierarchy

The economic question is whether the LLM supplies usable decisions that depart from the relevant agent-based baseline, and what those decisions imply for market performance. A usable reply that agrees with the baseline and an unusable reply must be distinguished. An unusable reply establishes an operational failure to supply an actionable decision; it does not establish what economic decision the LLM would have made. The market consequence of silence is observable, but is not evidence of the missing decision's direction or agreement with the baseline.

The hierarchical model is intended to address the multiple-comparison problem through joint estimation and partial pooling of scientifically relevant cell means. Failure-rate weighting is not required for that purpose. Joint posterior dependence alone does not guarantee frequentist family-wise error control at the chosen per-contrast posterior threshold. The Bonferroni-adjusted primary analysis and the hierarchical secondary analysis retain their separately stated roles and guarantees.

### Model only the quantities relevant to the contrasts

No loss model is needed for constrained cells in which losses are ruled out by the experimental design. Their constant zero loss shares are structural, not evidence that the LLM learned to avoid losses. The relevant behavioral discipline comparison is the unconstrained LS-U condition against ZI-U. Loss analysis must also respect the two distinct measures in C6: exposure and realized losses; its precise Bayesian event remains to be specified.

Similarly, jev's Tier A price error need not enter the registered price contrasts, which concern LS-B, LT-B and LL-B. Tier A efficiency remains relevant to C7. This outcome-specific scope removes the identified irrelevant constant cells without inventing variation or automatically changing the registered scale priors. The retained cells still require a propriety check before fitting. C8 continues to require comparison against all five informed controls; this discussion does not resolve its previously identified threshold ambiguity.

### Separate absolute departure from directional departure

John proposed assigning baseline behavior to unusable decisions and separating absolute from directional analysis. The adopted decision-level estimand is the mean absolute departure from a matched baseline, with unusable decisions contributing zero and **all eligible decision opportunities retained in the denominator**.

Let `U` denote opportunities with usable replies, `N` the number of all eligible opportunities, `b_i` the baseline decision at the same evaluated state, and `d_i` the LLM decision minus `b_i` in a declared common decision metric. Define

```
A_lower = (1 / N) * sum_{i in U} |d_i|.
```

For any completion of the unobserved decisions on the same fixed evaluated opportunities,

```
A_complete = A_lower + (1 / N) * sum_{i not in U} |d_i|
           >= A_lower.
```

This is a lower bound on mean absolute decision departure: an unusable reply receives no credit for departing from the baseline. It does not assume that an unusable reply was observed to agree with the baseline. No assumption about the direction of the unobserved departures is needed for this inequality. Report the usable fraction alongside the bound.

Directional analysis reports signed departures among usable replies, explicitly conditional on usability. Unobserved decisions could reinforce or reverse that direction, so this discussion establishes no unconditional directional bound. Mean absolute departure, `mean(|d_i|)`, must not be confused with absolute mean departure, `|mean(d_i)|`, for which cancellation defeats the same bound argument.

The bound is algebraic for the evaluated opportunities, not by itself a population confidence or credible bound. It does not establish a lower bound on whole-market efficiency, prices, causal treatment effects, or outcomes on an alternative evolving market path. Those are separate estimands requiring their own analysis.

### Matched baseline data

Use the baseline policy supplied by the agent-based simulations, evaluated at the same state and decision opportunity as the LLM. An average from an independently evolving baseline market is not automatically such a match. For a stochastic baseline, the recorded draw or a declared coupling/RNG rule must identify the comparator; no new draw may be chosen to favor a result.

John states that the necessary baseline comparison data was captured. This is recorded as his statement, not an independently verified finding. Before execution, locate the records, verify the state/opportunity pairing and provenance, identify the baseline policy and RNG treatment, and specify the decision metric. Whether comparisons use prices, menu choices, or another quantity must be explicit; decision-level baseline availability is not established merely by the presence of aggregate control-run files. The missing final comparator artifacts for the registered market-outcome analysis remain a separate data requirement.

### Disposition of the proposed weighting analysis

Failure-rate standardization changes the counterfactual by attempting to equalize usability across conditions. It does not answer the decision-departure question above and does not recover unobserved economic choices. Do not treat either the original ratio or its reciprocal as a necessary correction to the hierarchical analysis.

The current methodological direction is to report usability, the absolute-departure lower bound, and conditional directional departures separately, rather than use the erroneous weighting scheme to resolve unusable replies. John's earlier request to show the literal calculation and an alternative separately remains part of the discussion history; the literal formula may be documented as a diagnostic of the specification error, not as a valid usability adjustment. No alternative likelihood-weight formula was approved in this discussion.

These decisions are recorded after data collection and are not represented as unambiguous components of the original preregistration. Preserve the distinction between the registered market-outcome contrasts and this decision-level analysis, disclose the specification error and subsequent resolution, and report any disagreement between analyses transparently. No posterior fitting or verification of the matched baseline records is claimed by this note.

### Joint posterior inference for multiple comparisons

John explicitly accepts joint posterior inference as the Bayesian treatment of multiple comparisons. Do not impose a Bonferroni adjustment on the Bayesian posterior probabilities. This direction does not change the separately registered primary analysis.

The frozen hierarchy estimates all relevant cell means for one LLM model and one outcome together, with shared population mean and between-cell scale. It therefore implements partial pooling of **cell means**, not an additional exchangeable hierarchy on the contrast estimates. The pooling assumption is that the included cell means are plausibly related on that outcome's scale. World and treatment differences must be assessed in model checking and Prior A/B sensitivity; merely putting unlike cells in a common hierarchy does not establish adequacy. No new hierarchy across LLM models is authorized here.

Compute all contrasts belonging to a fitted model from the **same posterior draw of the cell-mean vector**. Shared comparator means must use the same sampled value wherever they occur. For a declared family `F`, simultaneous equivalence is

```
P(for every j in F: |Delta_j| <= margin_j | data).
```

For a declared bundle of directional claims, compute the posterior probability that **all** its stated inequalities hold in that draw. For example, C8's joint superiority event includes all five informed controls, using each control's own sampled mean and the explicitly resolved superiority margin. Estimate these probabilities by the fraction of joint draws satisfying the complete event; do not multiply marginal probabilities or treat eight separate 95% intervals as a 95% joint statement. Equivalence and superiority are distinct events; do not apply a universal equivalence event to contrasts whose scientific claim is directional or based on discipline bounds.

Report marginal estimates alongside joint event probabilities, clearly labelled. Define each family, margins and event before producing posterior verdicts. Retain the registered strict `> 0.95` threshold for applicable Bayesian claims. An individual claim's marginal threshold is not evidence that a bundle of such claims exceeds that joint threshold. Any family or event added by this clarification is identified as post-data specification rather than silently attributed to the original plan.

The existing plan fits outcomes separately. It supplies a joint posterior **within each LLM-model/outcome fit**, not an estimated cross-outcome dependence model for C1 through C8 together. Do not claim an all-outcomes joint probability without specifying that additional model or an explicit cross-outcome independence assumption. No such addition is selected here.

Assessment: the specified hierarchy supports coherent within-outcome joint inference in principle. It is not yet empirically validated: retained-cell propriety, likelihood and pooling checks, convergence, geometry and prior sensitivity remain required. The frozen R script computes marginal contrast summaries but does not implement the registered joint-event reporting; the partial execution runner likewise needs that reporting before it can fulfill this decision. No claim of completed multiplicity analysis or fitted-model adequacy is made.

## Agreed scope and relationship to the preregistration

John confirmed the following interpretation on 28 October 2026:

- **Retain one hierarchy per LLM and outcome.** The selected LLMs do not form a meaningful exchangeable population for this study, so there is no cross-LLM pooling. Within an LLM/outcome fit, pool the relevant experimental cells and derive their contrasts jointly. Retain separate outcome fits; no cross-outcome pooling or estimated cross-outcome joint dependence is introduced.
- **This market-outcome analysis structure is consistent with the preregistration.** Separate LLM/outcome fits, within-fit partial pooling and joint posterior contrasts are retained. The erroneous failure-rate weighting is the methodological departure from that structure, disclosed above. Its removal does not require redesigning the hierarchy or adding a Bayesian Bonferroni adjustment.
- **Distinguish the additional decision-level analysis.** The absolute-departure lower bound and directional analysis conditional on usable replies were specified in this conversation after data collection. Report them as additional post-data analyses, not as components unambiguously specified in the original preregistration. Their matched decision-level baseline is distinct from the comparator records used for the registered market-outcome contrasts.
- **Distinguish implementation from design.** Recovering the final comparator files, completing input mappings and joint-event reporting, and checking fits are execution tasks. They do not themselves change the retained hierarchical structure. This agreement does not resolve any remaining ambiguity in a particular contrast's event or margin, establish empirical model adequacy, or claim that posterior fits have been completed.

### Data request and next execution step

John will request the missing data from Kevin. The final comparator records identified by the saved analyses are the original `controls_final_v16_runs.jsonl.gz`, `controls_final_v19_runs.jsonl.gz` and `controls_final_v20_runs.jsonl.gz`, each with its corresponding `controls_final_v16.json`, `controls_final_v19.json` or `controls_final_v20.json` summary. Verify the recovered artifacts against the hashes recorded in each model's saved `ANALYSIS.json` before use.

The additional decision-level analysis also requires locating the captured matched baseline decisions and their state/opportunity identifiers, with provenance and any stochastic baseline draws. John's statement that these were captured is retained above; their availability has not yet been independently verified. No request to Kevin has been sent by the assistant. Resume the applicable analysis when its required inputs are available and verified.
