# Bayesian Analysis Plan — Experiment 1
## Pre-registered supplement to the confirmatory analysis

**Version:** 1  
**Date:** 2026-10-12  
**Authors:** John Schuler, Jim Caton, Kevin Vallier  
**Status:** PRE-REGISTRATION — filed before any confirmatory LLM run data are examined.
This document is the pre-registered analysis plan for the secondary (Bayesian) and
sensitivity analyses of Experiment 1.
It supplements the frozen confirmatory analysis (spec Part A v3.5, commit 6e6640e,
tag `harness-a12-v5`) without modifying it.
No LLM outcome data have been examined at the time of this filing.
The SHA-256 of this file is recorded in `plan_sha` (Section 6) once finalized;
any post-filing change to the analysis procedure requires a dated amendment appended
to this file and a new SHA recorded before data collection resumes.

---

## 1. Purpose and relationship to the frozen analysis

The registered confirmatory analysis (spec Part A v3.5, A10; frozen 2026-10-06 16:09:42 EDT,
commit 6e6640e, tag `harness-a12-v5`, config v15) specifies eight contrasts C1–C8 decided by
Bonferroni-adjusted studentized bootstrap intervals at α/8 = 0.625% per contrast.
That analysis is unchanged and is reported in full.

This document specifies a **Bayesian hierarchical model** as a pre-registered secondary
analysis. The Bonferroni analysis remains the paper's primary confirmatory analysis: it controls
the frequentist family-wise error rate transparently and guards against the rare-failure
scenarios calibrated in the spec. Its verdicts are binary, however, and its power depends on
sample size in ways the Bayesian model handles more naturally.

In the event of disagreement between the two analyses, both are reported and the disagreement
is discussed; neither overrides the other.

The document also specifies a **failure-rate report and reweighted sensitivity analysis**
(Section 3), which characterises unusable-reply rates across cells and always reports both
unweighted and failure-rate-standardised estimates.

All analyses here are registered before any LLM confirmatory run data are examined.
They apply per model; models are never pooled.

---

## 2. Treatment of unusable replies

An unusable reply (spec Part A, "Failure": a reply that cannot be read as a menu index,
is empty, out of range, or is a refusal) consumes the decision opportunity and submits
nothing to the book.
There is no retry and no random substitution.
The run continues; standing orders are unaffected.
An all-failure run is a valid market record with no trades.

**Unusable replies are not missing data.**
They are observed outcomes: the LLM contributed silence, and that silence is reflected
in the run's efficiency, price, and loss-share measures.
A run in which 80% of replies were unusable has low efficiency because the trader
rarely quoted, not because its outcome is unobserved.

**Infrastructure failures are distinct.**
A provider or network error is retried up to twice; if all three attempts fail the run
halts and resumes from its journal (spec Part A, "Infrastructure and resumption").
Infrastructure failures delay runs but do not drop them and do not count as unusable
replies.

**Consequence for the model.**
The run-level outcome y_{i,c,k} always reflects the full market outcome including the
effect of any unusable replies in that run.
No imputation is performed.
The failure-rate report and reweighted sensitivity analysis (Section 3) address the
question of whether unusable-reply rates vary across cells in a way that would
confound the cell-level comparisons.

---

## 3. Bayesian hierarchical model

### 3.1 Scope

One model is fit per LLM model (gpt-4o-mini, gemini-2.5-flash-lite,
llama-3.3-70b-instruct, gemma-3-27b, Jev-1.13) per outcome (efficiency, absolute
price error, realized-loss share).
The contrasts C1–C8 are derived quantities from the fitted cell means; they are not fit
separately.
The joint posterior over all contrasts for a given LLM model and outcome reflects their
shared data without any exchangeability assumption across contrasts.

Each model is fit **twice**, under Prior A (weakly informative) and Prior B
(control-informed).
Both fits are always run and always reported.
The comparison of their posteriors is a registered robustness check, not a model
selection exercise: neither prior is discarded.

### 3.2 Data

- **Unit:** one run (a single seed in a single cell).
- **Cells:** the LLM model's planned cells as specified in its approved plan, plus the
  comparator ZI-C cells at the same grid spacing and cap condition.
  Pilot runs are excluded (as in the confirmatory analysis).
  A cell with missing planned runs is excluded from the Bayesian analysis and
  labelled **not completed**, consistent with spec A6.
- **Outcome variables:**
  - `eff`: market efficiency (fraction of maximum gains from trade realized), in [0, 1].
    A run in which the LLM never traded has eff = 0 and is included without modification.
    A run in which all replies were unusable has eff = 0 for the same reason: the trader
    was silent throughout.
  - `abs_err`: absolute price error (absolute deviation of mean transaction price from
    competitive equilibrium price), in [0, ∞).
    Defined only when at least one trade occurred; a run with no trades contributes
    eff = 0 but is excluded from the abs_err model for that run.
    The per-cell fraction of zero-trade runs is reported alongside the abs_err estimates.
  - `loss_share`: realized-loss share (fraction of trades at a loss), in [0, 1].
    Used for C6 only. Defined only when at least one trade occurred; same exclusion rule
    as abs_err.

### 3.3 Model specification

For LLM model *m*, outcome *k*, cell *c*, run *i*:

```
y_{i,c,k}  ~  Normal(mu_{c,k}, sigma_{c,k})
```

**Cell means** use a non-centered parameterization to eliminate funnel geometry in τ:

```
z_{c,k}   ~  Normal(0, 1)
mu_{c,k}   =  nu_k + tau_k * z_{c,k}
```

The sampler navigates z on a fixed unit-normal scale regardless of τ, so the posterior
geometry does not depend on how small τ is.
The outcomes have compact support (efficiency and loss share in [0,1]; price error bounded
by the grid), so heavy tails in y are not a concern; the non-centered form guards only
against the hierarchical funnel in τ.

**Within-cell standard deviations** (separate per cell):

```
sigma_{c,k}  ~  half-Normal(0, s_k)
```

The Normal likelihood is an approximation for bounded outcomes (efficiency is in [0,1]).
The approximation is adequate for the contrast estimates, which are differences of means.
A sensitivity check with a logistic-Normal model for `eff` is run descriptively but does
not replace this specification.

**Hyperpriors on the population mean and between-cell SD** differ between Prior A and
Prior B; see Section 3.4.

### 3.4 Prior specifications

#### Prior A — weakly informative

The between-cell SD τ_k is given a weakly informative prior that imposes only
positivity and a soft upper bound well above the range of plausible outcomes.
This prior provides minimal regularization; it is included to confirm that the
conclusions are not sensitive to the stronger pooling of Prior B.

| Parameter | Prior A | Notes |
|-----------|---------|-------|
| nu_eff | Normal(0.90, 0.15) | Covers [0.60, 1.20] at 2 SD |
| tau_eff | half-Normal(0, 0.50) | Mean 0.40; 90th pct 0.82; effectively flat |
| sigma_eff | half-Normal(0, 0.10) | Soft upper bound on within-cell noise |
| nu_abs_err | Normal(5.0, 6.0) | Covers [−7, 17] at 2 SD |
| tau_abs_err | half-Normal(0, 5.0) | Mean 4.0; 90th pct 8.2; effectively flat |
| sigma_abs_err | half-Normal(0, 4.0) | Soft upper bound |
| nu_loss | Normal(0.02, 0.05) | Near zero; mild spread |
| tau_loss | half-Normal(0, 0.50) | Effectively flat |
| sigma_loss | half-Normal(0, 0.10) | Soft upper bound |

#### Prior B — control-informed

The between-cell SD τ_k is set from the spread of cell means observed in the ZI-C
control data (config v15, 1,000 runs per cell), which was collected and examined before
any LLM data are examined.
This is the comparator, not the treatment, so examining it does not break blinding.

**Basis for τ_eff (half-Normal(0, 0.05)).**
The between-arm SD within each world (excluding ZI-U, which is structurally
unconstrained) runs 0.034–0.063 across the three worlds in the controls.
The between-world SD for the ZI-C comparator alone is 0.042.
A scale of 0.05 gives a prior mean of 0.040 and a 95th percentile of 0.098, which
matches this observed spread: between-cell SDs above ~0.10 are surprising given the
controls, but the prior accommodates them.

**Basis for τ_abs_err (half-Normal(0, 3.0)).**
The between-arm SD within each world runs 2.3–3.6 for abs_err (controls, excluding
ZI-U).
The between-world SD for the ZI-C comparator is 5.86, driven by the lopsided world's
high equilibrium deviation (ZI-C lopsided mean abs_err = 11.84 vs symmetric 1.51).
A scale of 3.0 gives a 95th percentile of 5.88, which matches the ZI-C between-world
spread almost exactly — a natural ceiling grounded in the data.

| Parameter | Prior B | Notes |
|-----------|---------|-------|
| nu_eff | Normal(0.90, 0.15) | Same as Prior A |
| tau_eff | half-Normal(0, **0.05**) | Mean 0.040; 90th pct 0.082; 95th pct 0.098 |
| sigma_eff | half-Normal(0, 0.10) | Same as Prior A |
| nu_abs_err | Normal(5.0, 6.0) | Same as Prior A |
| tau_abs_err | half-Normal(0, **3.0**) | Mean 2.39; 90th pct 4.94; 95th pct 5.88 |
| sigma_abs_err | half-Normal(0, 4.0) | Same as Prior A |
| nu_loss | Normal(0.02, 0.05) | Same as Prior A |
| tau_loss | half-Normal(0, **0.05**) | Loss share expected near zero across cells |
| sigma_loss | half-Normal(0, 0.10) | Same as Prior A |

**Expected behavior.** At the planned run counts (60–280 per cell) the shrinkage factor
tau² / (tau² + sigma²/n) exceeds 0.98 under both priors for all outcomes: the likelihood
dominates and the two prior sets will give nearly identical cell mean posteriors.
The priors differ in their τ posteriors, which affects the joint simultaneous equivalence
probability and the behavior of any sparse cell (n < 30 usable runs due to failures).
The registered robustness check (Section 3.1) tests this empirically.

### 3.5 Contrasts as derived quantities

The contrasts C1–C8 are defined as differences between cell posterior means, exactly as
in the confirmatory analysis.
The joint posterior over (C1, …, C8) is derived from posterior samples; it is correlated
because contrasts share cell means.
No exchangeability assumption is made across contrasts.

| Contrast | Outcome | LLM cell | Comparator cell | Margin |
|----------|---------|----------|-----------------|--------|
| C1 | eff | LS-B symmetric | ZI-C symmetric | 0.02 |
| C2 | abs_err | LS-B symmetric | ZI-C symmetric | 2.0 |
| C3 | eff | LT-B steep | ZI-C steep | 0.02 |
| C4 | abs_err | LT-B steep | ZI-C steep | 2.0 |
| C5 | abs_err | LL-B lopsided | ZI-C lopsided | 5.0 |
| C6 | loss_share | LS-U symmetric | ZI-U symmetric | 0.10 |
| C7 | eff | LS-B vs LS-A | (difference of two LLM cells) | 0.02 |
| C8 | eff | LS-B | All informed controls | 0.02 |

C7 does not apply to Jev-1.13, which has no tier designation.

### 3.6 Reporting

For each LLM model, each contrast, and each prior (A and B):

1. **Posterior mean and 95% credible interval** for the contrast Δ_c.
2. **Posterior probability P(Δ_c > margin_c)** — the probability the LLM cell's mean
   exceeds the comparator by more than the materiality margin.
3. **Posterior probability P(Δ_c < −margin_c)** — the probability it falls materially
   below.
4. **Posterior probability P(|Δ_c| ≤ margin_c)** — practical equivalence.
5. **Joint posterior probability P(all |Δ_c| ≤ margin_c)** — simultaneous equivalence
   across all contrasts for the model and outcome.

The claim vocabulary (follows / adds / subtracts / mixed / unresolved) from spec A10
is applied using P > 0.95 for a directional claim and P(|Δ_c| ≤ margin_c) > 0.95 for
equivalence.
Outcomes between these thresholds are labelled **unresolved**.
This threshold is registered here; it is not adjusted for multiplicity because the
joint posterior already reflects the full correlation structure.

The collapse-sensitivity qualifier from spec A10 is applied to Bayesian equivalence
claims on the same terms as to Bonferroni equivalence claims.

Where Prior A and Prior B give the same verdict, the result is stated once with a note
that it is robust to prior specification.
Where they differ, both verdicts are reported and the difference is discussed as a
data-sparsity finding.

### 3.7 Estimation

Software: Stan via CmdStanR, run from the `Statistics/` directory.
Sampler: NUTS with 4 chains, 2,000 warmup and 2,000 sampling iterations per chain.
Convergence criterion: R-hat < 1.01 and bulk-ESS > 400 for all parameters; reported
in full.
A model that fails convergence is re-run with 4,000 warmup iterations.
Persistent failure after the second attempt is reported as a diagnostic finding and
the analysis falls back to the Bonferroni result for that model; it is not suppressed.

**Geometry checks** (run after every successful fit, always reported):

1. **Divergent transitions.** Any divergence flags a region of high posterior curvature
   that NUTS could not explore. Implemented via `diagnostic_summary()$num_divergent`.
2. **E-BFMI.** Energy Bayesian fraction of missing information below 0.2 in any chain
   indicates residual funnel geometry in τ. The non-centered parameterization eliminates
   the main source of funnel, but E-BFMI is retained as a residual check. Heavy tails
   in y are not a concern: all outcomes have compact support.
   Implemented via `diagnostic_summary()$ebfmi`.
3. **Max tree depth saturation.** Iterations that hit the configured tree depth ceiling
   indicate the sampler needs more leapfrog steps than allowed.
   Implemented via `diagnostic_summary()$num_max_treedepth`.
4. **Near-singular cell-mean correlation.** The full C × C posterior correlation matrix
   of the μ_c draws is computed. If any off-diagonal entry has |r| > 0.95, the pair of
   cells is flagged as near-singular, which can inflate posterior uncertainty for contrasts
   involving those cells and destabilise τ. A near-singular matrix is unlikely at the
   planned run counts but is checked.
5. **Effective rank** of the cell-mean correlation matrix, computed as the participation
   ratio (Σλ)² / Σλ² of the eigenvalues λ. Values below C/2 signal near-collinearity
   across the full set of cell means.

None of these checks suppress the fit's results; each flag is reported as a qualifier.
The geometry check results are written to `Statistics/output/geometry_checks.csv`.

The analysis script is `Statistics/bayesian_analysis.R`.
Its SHA-256 hash is recorded in this document when the script is finalized (before
data collection begins).

---

## 4. Failure-rate report and reweighted sensitivity analysis

### 4.1 Motivation

Even though unusable replies are observed outcomes (Section 2), if their rate varies
systematically across cells, the effective treatment differs: a cell where the LLM
quotes rarely because of unusable replies is a different experiment from one where it
quotes rarely because it chose not to.
The failure-rate report characterises this variation; the reweighted analysis
standardises for it.
Both are always run; no test result or decision rule determines whether they are shown.

### 4.2 Per-cell failure-rate report

For each LLM model, this report is produced **before examining any outcome data**.

Define *f_{i,c}* as the fraction of decision opportunities in run *i* of cell *c* that
produced an unusable reply (range [0, 1]; from the call-accounting fields of the run
journal, field `usable` vs `attempts`).

For each LLM cell *c* report:

- Mean unusable-reply rate: r_c = mean_i(f_{i,c}).
- 95% posterior credible interval for the cell's true unusable-reply probability under
  a Beta(1, 1) prior: Beta(1 + Σf_opp, 1 + N_opp − Σf_opp), where Σf_opp is the total
  number of unusable opportunities and N_opp is the total opportunities in cell *c*.
- r_max = max_c r_c and r_min = min_c r_c across LLM cells.
- Range r_max − r_min as a summary of heterogeneity.

This report is descriptive.
No hypothesis test is performed and no decision rule gates the reweighted analysis.

### 4.3 Reweighted sensitivity analysis

For each cell *c* define inverse-probability weights:

```
w_{i,c}  =  r_max / max(r_c, epsilon)
```

where epsilon = 0.001 is a floor that prevents infinite weights when r_c ≈ 0.
Weights are constant within a cell.
The Bayesian model of Section 3 is refit with these weights applied to each run's
log-likelihood contribution, under both Prior A and Prior B.

The reweighted estimates answer: what would the contrast estimates be if every cell had
experienced the failure rate of the worst-affected cell?
This is a conservative standardisation that equalises the failure-rate exposure across
cells.

**Reporting.**
The unweighted and reweighted posterior means and 95% credible intervals for C1–C8 are
always shown side by side.
If they agree within the materiality margins, failure-rate heterogeneity does not
materially affect the conclusions and this is stated.
If they disagree, both are reported and the disagreement is discussed as a finding.

### 4.4 Opportunity-level tipping-point (reply-flip sensitivity)

The reweighted analysis (Section 4.3) addresses whether failure-rate heterogeneity
*across cells* affects the contrasts.
This section addresses a separate question: could the unusable replies *within a cell*
— by suppressing quotes and trades — be masking an LLM that would otherwise perform
differently enough to flip the conclusion?

This is distinct from the run-level collapse sensitivity in spec A10 (p*), which asks
about entire runs collapsing to zero efficiency.
Here the unit is the individual decision opportunity within a run.

**Setup.**
Let r_c be the cell's mean unusable-reply rate (from Section 4.2).
The observed cell mean ȳ_c is a mixture: on (1 − r_c) of opportunities the LLM
produced a usable reply and the market advanced normally; on r_c of opportunities it
was silent and nothing was submitted.
The observed outcome reflects both.

Define ȳ_c^* as the counterfactual cell mean if every unusable opportunity had instead
produced the most favourable possible usable reply — that is, a perfectly optimal quote
accepted immediately.
The gap between ȳ_c^* and ȳ_c is an upper bound on how much the unusable replies
could have helped the LLM.
Since optimal counterfactual outcomes are unobserved, ȳ_c^* is bounded above by the
maximum efficiency achievable in that world (eff = 1 for efficiency contrasts).

**The reply-flip threshold r†_c.**
For each efficiency contrast (C1, C3, C7, C8), define r†_c as the smallest unusable-
reply rate at which the posterior mean Δ_c, recomputed under the assumption that all
unusable replies were maximally favourable, would cross the materiality margin in the
direction that would change the verdict.

Concretely, for contrast C with observed posterior mean Δ̂ and margin δ:

```
Δ̂_upper(r)  =  Δ̂  +  r_c × (eff_max − ȳ_{LLM,c})
```

where eff_max = 1 for efficiency and ȳ_{LLM,c} is the observed LLM cell mean.
r†_c is the value of r_c at which Δ̂_upper(r†_c) crosses the relevant threshold
(−δ for an equivalence claim that could be flipped to "materially lower", or +δ for
a "materially lower" claim that could be flipped to equivalence or higher).

This is a fixed-width mean-shift calculation, not a recomputed posterior.
It is a descriptive upper bound: it assumes every unusable opportunity would have
produced a perfectly optimal outcome, which is unrealistic but conservative.

**Reporting.**
For each efficiency contrast and each LLM cell, report:

- r_c: the observed unusable-reply rate.
- r†_c: the reply-flip threshold.
- (1 − r†_c / r†_max): the margin of safety — how far the observed rate is from the
  threshold, expressed as a fraction of the threshold.

If r_c < r†_c, the conclusion is robust to the unusable replies even under the
most favourable counterfactual assumption, and this is stated.
If r_c ≥ r†_c, the conclusion is flagged as sensitive to the unusable-reply assumption
and carries a qualifier analogous to the collapse-sensitivity qualifier of spec A10:
"[sensitive to the unusable-reply assumption at the observed rate]".

For abs_err and loss_share contrasts (C2, C4, C5, C6), an analogous calculation is
performed with eff_max replaced by abs_err_min = 0 (best possible price error is zero)
and loss_min = 0 respectively.

### 4.5 Jev-1.13

Jev-1.13 is a deterministic rule with no temperature and no natural-language reply.
Its unusable-reply rate is structurally zero: r_c = 0 for all cells.
Sections 4.2, 4.3, and 4.4 do not apply to it; the reweighted model and reply-flip
calculation are not run for Jev-1.13.

---

## 5. Role of the Bonferroni analysis

The Bonferroni analysis (spec A10: studentized bootstrap, α/8 = 0.625% per contrast)
is the primary confirmatory analysis; the Bayesian results are reported in full
alongside it.
Its role is:

1. **Frequentist family-wise error rate control.** It guarantees (approximately, as
   calibrated in the spec) that the probability of any false claim across C1–C8 is at
   most 5%, under whatever correlation structure the contrasts have.
2. **Rare-failure robustness check.** The collapse-sensitivity calibration (spec A10,
   power table) quantifies how the Bonferroni procedure behaves under zero-efficiency
   collapse modes that may be absent from the sample.
   The Bayesian model shares this limitation; the spec's calibration is tied to the
   Bonferroni procedure and is reported on those terms.
3. **Transparency.** A fixed per-contrast level is immediately interpretable to readers
   unfamiliar with Bayesian posterior probabilities.

Where the two analyses agree the conclusion is stated once.
Where they disagree the disagreement is reported as a finding and discussed in terms of
what each analysis is and is not sensitive to.

---

## 6. Analysis order and blinding

The following order is fixed.
No step examines outcome data before step 1 is complete and this plan's SHA-256 has
been recorded against the data directory.

1. **Failure-rate report** (Section 4.2): compute r_c for every LLM cell.
   No outcome variables are examined.
2. **Reply-flip thresholds** (Section 4.4): compute r†_c for each contrast from the
   observed failure rates and the cell means.
   This uses outcome data (cell means) but only to compute a descriptive bound;
   no verdict is issued at this step.
3. **Bayesian model — unweighted** (Section 3): fit under Prior A and Prior B.
4. **Bayesian model — reweighted** (Section 4.3): fit under Prior A and Prior B.
5. **Bonferroni analysis** (Section 5): run `experiment1/analysis/analyze.py` with the
   approved plan, as registered.

All steps are always completed and reported; no intermediate result determines whether
a later step is run.

The plan SHA-256 is recorded here when finalized:
`plan_sha: [TO BE COMPUTED BEFORE DATA COLLECTION]`

---

## 7. Open items (FLAG FOR COAUTHORS)

The following items require decisions before this plan is finalized and its SHA recorded.

**(a) Convergence fallback — RESOLVED (John Schuler, 12 Oct 2026).**
If a Stan model fails convergence after 4,000 warmup iterations, the Bayesian result
for that model is not reported.
The convergence failure is reported as a diagnostic finding in its own right.
The Bonferroni result for that model is reported as the sole analysis.
No variational approximation (ADVI) is substituted: ADVI introduces a different
approximation whose properties are less well understood, and the Bonferroni analysis
is complete and independent.
This decision is registered here.

**(b) Prior predictive check.**
A prior predictive check (simulating outcomes from the prior alone) should be run for
both Prior A and Prior B for each outcome before data collection.
Should this appear in the paper, an appendix, or the replication archive only?
Recommendation: appendix, one figure per outcome per prior.

**(c) Claim threshold.**
The threshold P > 0.95 for a directional claim is a conventional choice.
Do the coauthors wish to change it?

**(d) Zero-trade runs in abs_err and loss_share.**
The plan excludes runs with no trades from the abs_err and loss_share models and reports
the zero-trade fraction separately.
An alternative is to include them with abs_err set to a large sentinel value.
The exclusion approach is registered here; confirm or amend.

**(e) Jev-1.13 and C7.**
C7 compares Tier B to Tier A performance within an LLM.
Jev-1.13 has no tier.
Confirm that C7 is not computed for Jev-1.13 and that the analysis output states this
explicitly.

---

## 8. Amendment — 2026-10-12 (Kevin Vallier, via email)

All items below supersede the corresponding sections of this plan.
The amendment is dated and appended before any confirmatory LLM run data are examined,
as required by Section 1.

**A1. Primary and secondary roles (amends Section 1 and Section 5).**
The Bonferroni analysis (spec Part A v3.5, A10; studentized bootstrap, α/8 = 0.625% per
contrast) is the **primary confirmatory analysis**.
Run counts are sized for this procedure and switching primary analyses would amend Part A.
The Bayesian hierarchical model specified in this document is a **pre-registered secondary
analysis**, reported in full alongside the Bonferroni results.
Section 5's description of the Bonferroni as "secondary" is superseded by this amendment.
In the event of disagreement between the two analyses, neither overrides the other and the
disagreement is reported and discussed.
Sections 1 and 5 were edited on 2026-10-19, before the re-freeze, to state these roles
directly (John Schuler); no procedure changed.

**A2. Open item (b) — prior predictive check (resolves Section 7b).**
The prior predictive check appears in an appendix, one figure per outcome per prior.

**A3. Open item (c) — claim threshold (resolves Section 7c).**
P > 0.95 is confirmed for the secondary Bayesian analysis, stated as per contrast and
unadjusted for multiplicity (the joint posterior already reflects the correlation structure).

**A4. Open item (d) — zero-trade runs (resolves Section 7d).**
Zero-trade runs are excluded from the abs_err and loss_share models, consistent with the
frozen analysis.
Additionally, a price contrast (C2, C4, C5) is assessed only when at least 80% of a cell's
runs traded, consistent with the frozen analysis's rule.
Cells that do not meet this threshold are reported as not assessed for that contrast.

**A5. Open item (e) — Jev-1.13 and C7 (resolves Section 7e; amends Section 4.5).**
C7 does apply to Jev-1.13: it receives both Tier A and Tier B prompts and runs LS-A.
Section 4.5's statement that Jev-1.13's unusable-reply rate is structurally zero is
superseded: Jev-1.13's replies can be unusable (a choice outside the menu options,
decider.py rule R8), so its unusable-reply rate r_c is computed from the run journals,
not set to zero.
Sections 4.2, 4.3, and 4.4 apply to Jev-1.13 on the same terms as the other models.

**A6. Section 3.5 correction — C5, C6, C8 verdict rules.**
In Section 3.5 (contrasts as derived quantities), C5, C6, and C8 follow the spec's own
verdict rules rather than the generic margin rule:
- C5 is a one-sided directional test (lopsided-world price error closer to competitive
  midpoint than ZI-C); the verdict is directional, not three-way.
- C6 uses distribution-free Chernoff-Hoeffding bounds against a 10% tolerance and against
  ZI-U's own rates; the posterior probability is computed against these bounds.
- C8 requires the LLM to beat each informed control (TAKE, ZIP, ZIP-posted, tuned ZIP, GD)
  simultaneously; the posterior probability is P(Δ_c > δ_c for all five comparators).

**A7. Section 4.3 correction — reweighted contrast interpretation.**
The reweighted sensitivity analysis (Section 4.3) uses weights that are constant within a
cell.
Constant within-cell weights change the credible intervals but leave the posterior means
essentially unchanged.
The reweighted fit therefore cannot show the contrasts at the worst cell's failure rate;
it shows what the intervals would be if every cell's sampling variability reflected the
worst-affected cell's failure-rate exposure.
The reporting language in Section 4.3 ("what would the contrast estimates be if every cell
had experienced the failure rate of the worst-affected cell") is superseded: the correct
statement is that the reweighted intervals are widened to reflect the worst-cell exposure,
and the means are not materially affected.

**A8. Plan SHA.**
The SHA-256 of this plan file is named at Jim's T5-1 re-freeze (the analysis re-freeze
before the final confirmatory runs), not at the time of this filing.
The `plan_sha` field in Section 6 is updated at that point.
