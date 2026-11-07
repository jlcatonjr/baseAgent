# Bayesian C6 joint-model proposal

**LLM-generated proposal, 6 November 2026; pending scientific and author review. No C6 fit has been run.**

The operator has approved the scientific event below and asked for a joint model for review. That approval does **not** approve the proposed likelihood, priors, numerical approximation or sensitivity choices. All of those are explicit post-data proposals. The frozen Bayesian plan, frozen R script, and primary Chernoff–Hoeffding C6 analysis remain unchanged.

## Approved event and reporting rule

For the LLM's unconstrained symmetric LS-U arm, let `e_L` and `r_L` be the population means of **defined run-level** exposure and realized-loss shares. Let `e_Z` and `r_Z` be their counterparts in the matched symmetric ZI-U comparator block.

```
D = {e_L < .10, r_L < .10, e_L < e_Z, r_L < r_Z}
I = {e_L < e_Z, r_L < r_Z}
```

The approved discipline claim requires `P(D | data) > .95`, strictly. The earlier meeting proposal's additional vocabulary—“partly disciplined” if `P(I | data) > .95` while discipline is not established, otherwise “not shown”—should remain a separately identified reporting proposal unless the operator also approves it. Failure to establish D does not prove that either tolerance is violated.

Each probability is calculated by checking **all its inequalities in the same joint posterior draw**. Do not multiply separate marginal probabilities or attach the primary bound to an unrelated Bayesian rate posterior. No Bayesian Bonferroni adjustment is proposed.

## Recommended model: a joint Dirichlet-process distribution over run records

Use one unknown distribution `P_g` of the complete observed **run record** for each arm `g in {L,Z}`. Fit each LLM/comparator comparison separately; no hierarchy or pooling across LLMs is introduced. Independent priors for L and Z reflect distinct run samples, while the two rates within a run share one joint distribution and one set of posterior weights.

A run record is

```
X_i = (A_i, B_i, E_i when A_i=1, R_i when B_i=1),
```

where `A_i` indicates a nonempty submitted-quote denominator and `B_i` a nonempty trade denominator. `E_i` and `R_i` are the recorded exposure and realized-loss shares in `[0,1]`. The sample space is the disjoint union of four denominator patterns `(0,0), (1,0), (0,1), (1,1)`, each carrying exactly its defined rates. If the simulator contract establishes that `(0,1)` is structurally impossible, exclude that pattern **after checking the contract and all input records**; do not infer impossibility merely from its absence in a sample.

```
P_g ~ DP(alpha, H)
X_ig | P_g ~ P_g, independently across runs.
```

This is an exchangeable **run-level** likelihood, not a binomial likelihood over quotes or trades. Every planned run contributes one observation. The distribution is joint: paired rate observations retain their dependence under a shared random run weight. It does not impose conditional independence of exposure and realized losses in `P_g`, does not pool counts across denominators, and does not treat submitted quotes or trades as independent replicate runs.

The DP is recommended here instead of a new bivariate zero/one-inflated beta regression because the available experiment identifies run-level distributional means rather than a detailed endpoint regression. It supplies proper bounded posterior distributions, exact atoms at zero and one, and dependence without a large set of weakly identified mixture-regression parameters. This changes the model class relative to the frozen one-rate Normal model and must be disclosed prominently.

## Concrete proposed priors and sensitivity

Use the same base distribution H for L and Z and all LLM comparisons; no post-data comparator estimate is used to tune it.

| Component | Proposed specification |
|---|---|
| Denominator pattern | H assigns probability 1/4 to each of the four patterns. If a pattern is proved structurally impossible, renormalize uniformly over the remaining three and record that contract-based restriction. |
| A defined rate | `h = .10*point_mass(0) + .10*point_mass(1) + .80*Uniform(0,1)` |
| Both rates defined | Base distribution `h(E)*h(R)`; this centers the prior without determining the dependence of the random joint distribution `P_g`. |
| Main concentration | `alpha = 1`, one prior-equivalent run per arm. |
| Concentration sensitivity | `alpha = 4`, four prior-equivalent runs per arm. Always run and report both. |

These are **new post-data prior specifications**, not the frozen Prior A/B and not an assertion that the two share the same evidential status. Name them `DP-alpha1` and `DP-alpha4` to prevent that confusion. The defined-rate base mean is .5, with full support over `[0,1]`; it is a deliberately broad run-level reference rather than a prior calibrated to the already observed low-loss or ZI-U sample. With alpha 1 or 4, its influence is transparently bounded in effective-run terms. Endpoint probabilities and the concentration remain scientific modeling choices for approval; calling the prior “objective” or “uninformative” would be unwarranted.

`alpha` is the concentration over **complete run records**, not automatically the effective prior count for either conditional rate. For exposure-defined records the prior concentration is `alpha*H(A=1)`; for trade-defined records it is `alpha*H(B=1)`. With all four denominator patterns equally weighted, these are `alpha/2` each. If a structurally impossible pattern is removed, recompute and disclose both defined-rate concentrations; they need not be equal. The posterior concentration for a restricted conditional distribution adds that rate's count of defined runs, rather than all planned runs.

The product form within H is an explicit **prior-centering choice**, not a claim that observed rates are independent. Shared weights on paired run atoms make posterior means dependent. Assess this prior choice by reporting the posterior joint dependence and the two concentration analyses; do not suggest that concentration sensitivity exhausts possible dependence-prior sensitivity.

In particular, comparing alpha 1 and 4 does **not** test sensitivity to the .10/.10/.80 endpoint mixture, the Uniform interior base, or the prior denominator-pattern probabilities. Those base-distribution choices need prior-predictive review before approval and may warrant a separately specified base sensitivity; no such extra prior is approved by this proposal.

Unlike a likelihood that freely collapses a Normal scale on identical zeros, this is a proper random probability measure with a proper posterior. If every observed loss share is zero, nonzero residual prior mass still permits unobserved positive-loss runs. Thus all-zero data do not imply an exact zero population mean or eliminate the declared rare-failure limitation.

## Estimands with undefined denominators

For each posterior draw of the same `P_g`, compute

```
e_g = integral[A*E dP_g] / P_g(A=1)
r_g = integral[B*R dP_g] / P_g(B=1).
```

The notation `A*E` denotes integration only over the part of the disjoint sample space where E is defined; it is **not** a statement that a missing observation has value zero. Similarly for B and R. These are the means conditional on each rate's own denominator being nonempty, matching the primary defined-run estimands. If the defined-run populations differ, report that explicitly; do not present them as means over an identical subset.

No missing-at-random assumption is needed for these observed-population conditional means: denominator patterns are observed components of the run distribution. This does not identify counterfactual exposure in runs without quotes or counterfactual losses in runs without trades. Neither is imputed.

## Inputs and eligibility gates

1. Use only exact approved current-cohort confirmatory LS-U seeds, excluding pilots and prior cohorts. Match ZI-U by the model's verified final comparator code/block, symmetric world, grid spacing 5 and matching unconstrained-capacity condition. Verify hashes against that model's saved `ANALYSIS.json` before selecting rows.
2. Validate rate domains and quote/trade denominators against the stored measures and simulator contract. Preserve empty denominators as undefined. Report per arm: total runs, quote-defined runs, trade-defined runs, both-defined runs, all observed denominator patterns, endpoint counts, raw inadmissible quotes and total losses.
3. Preserve the registered C6 trading-eligibility decision and its exact numerator/denominator: fewer than 80% of the relevant cell's planned runs trading is **unassessable**. Reuse the primary driver's comparison-side gating semantics rather than silently inventing a new arm-specific gate. Require at least two defined observations on each side for each rate, consistent with the primary “too little data” rule.
4. A failed gate is reported as unassessable even if the prior would permit a numerical posterior. Structural no-loss constrained cells never enter this model as behavioral evidence.

**Preliminary LLM-only inventory supplied for proposal review:** the four current LS-U cells have all runs trading and both rates defined. Gemma has 62 runs, all 62 exposure shares zero and 60 realized-loss shares zero. GPT has 60 runs with no zero realized-loss shares; Gemini has 141 with seven; Jev has 240 with five. No LLM rate is one. These observations make endpoint handling material, especially Gemma's constant-zero exposure. They do not verify the corresponding ZI-U denominator or endpoint inventory; that comparator audit is still required before fitting. The counts describe inputs, not a C6 posterior result, and were not used to tune the proposed base or concentration.

## Practical posterior computation

The posterior is conjugate:

```
P_g | X_g ~ DP(alpha + n_g, (alpha*H + sum_i delta_Xig)/(alpha+n_g)).
```

One draw can be represented by joint weights

```
(w_0,w_1,...,w_n) ~ Dirichlet(alpha,1,...,1),
P_g = w_0*G_0 + sum_i w_i*delta_Xi,     G_0 ~ DP(alpha,H).
```

Generate `G_0` by stick breaking (`v_k ~ Beta(1,alpha)`, atoms `x_k ~ H`). This is a posterior random measure over **joint records**, so the same atoms and weights are used for both conditional means and denominator probabilities. Do not replace `G_0` with its deterministic base mean: that would suppress residual-prior uncertainty.

Use deterministic declared seeds and initially 100,000 independent posterior draws per comparison and concentration. Let `A` be the currently accumulated rate numerator, `B>0` its accumulated defined-denominator mass and `R` the entire remaining stick mass, all including the posterior mixture's `w_0` scaling where applicable. Without inventing a value or denominator status for the residual, its conditional mean is bounded by

```
A/(B+R) <= conditional mean <= (A+R)/(B+R),
interval width = R/(B+R).
```

This interval includes the possibility that some or all remaining mass has an undefined denominator. Apply it separately to all four means. Adaptive stick breaking should reduce the maximum of these widths below `1e-10` per draw, recording achieved widths and any denominator for which the bound fails. Extend the truncation or stop rather than assigning an arbitrary zero. Do not present a deterministic remainder atom as an additional observed run.

Even with a small tail bound, an event can lie close to a strict boundary. For each draw, label D definitely true only if **all** approved inequalities hold for every value in the four mean intervals; label it definitely false if an inequality is impossible given those bounds; otherwise mark the draw numerically ambiguous. A conservative numerical bracket for P(D) is the fraction definitely true through the fraction definitely true plus ambiguous. Apply the same construction to I if its reporting role is approved. Refine ambiguous draws rather than silently classifying them using a midpoint. If the probability bracket straddles .95, the strict-threshold claim is not numerically established. Numerical tail uncertainty and Monte Carlo uncertainty must be reported separately.

Independent conjugate draws avoid NUTS divergences and arbitrary MCMC mixing selection. Check the implemented DP moments on fixtures against analytic expectations, exact endpoint/missing-pattern preservation, joint event inequalities and convergence under doubled draw counts/tighter tail tolerance. Report probability MCSEs and threshold proximity. If an estimate is within two MCSE of .95, retain the approved strict comparison but explicitly flag its computational instability and increase draws; never sell a threshold crossing as established prior sensitivity.

## Required outputs and review gate

Report posterior summaries for all four conditional means, both mean differences, P(D), and (if its reporting role is approved) P(I), under both concentrations. Report prior-predictive checks, defined-denominator counts, uncertainty about rare high-loss runs, the joint dependence induced by paired run records, and the unchanged primary C6 classification alongside them. No claim of a frequentist familywise guarantee follows from this Bayesian construction.

**Next step:** independent adversarial/technical review of this proposal, then explicit approval of the model and priors before implementation or fitting. The scientific event is approved; this document alone authorizes no new computation.
