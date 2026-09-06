# Lean Informalization — Schuler's Axtell Firm Model (`AgenticAxtell`)

**Source commit:** `9ec1b58fe3f8e634a2fc0700cb5a1a98d26aba18`
(`agent-docs/schuler-source/SOURCE_COMMIT.txt`)
**Source tree (read-only, C-4 data):**
`Projects/SpecificABMModelResearchProjects/AxtellFirmModel/agent-docs/schuler-source/lean/`
**Author of Lean code:** John Schuler. **Informalizer:** `@lean-informalization` (statement-level only).
**Target reader:** a working economist / applied mathematician who can read Nash/best-response and
fixed-point language, grounding the *formal-foundations* section of a literature review.

> **Register discipline.** Every prose claim below is bound to a named, kernel-checked Lean
> declaration via `[Lean: name]`. This note narrates **what** is proved and **on what foundations**.
> It does **not** narrate proof internals, and no Lean build was run. Where a statement cannot be
> faithfully read from its signature alone, it is **flagged** rather than paraphrased into a claim
> the kernel did not check.

> **Scope caveat carried throughout (read this before citing anything).** Every theorem here
> constrains the **continuous, deterministic best-response structure** of the model: single-agent
> effort optimization over the real interval `[0,1]`, and **fixed-membership** ("fixed-group") Nash
> equilibria in effort. The files also *define* the finite, draw-indexed simulation transition
> (`transition`, `ChoiceRule`, `Draw`) and prove it *preserves a validity invariant*, but **no
> theorem here characterizes the long-run behaviour of the finite/stochastic agent-based model** —
> nothing about the emergent firm-size distribution, convergence of the actual simulation, or
> stationarity of the firm-formation process. The one dynamical result (`homogeneousLinearResponse_
> unstable`) is a statement about the eigenvalues of a *linearized simultaneous best-response map*,
> not about the sequential stochastic dynamics.

---

## Foundational envelope (G4)

I did **not** run `#print axioms` (statement-level, no build). From direct source inspection the
foundation is:

- **Reals + real powers.** `production`/`utility` use `Real.rpow` (`^` at real exponent);
  `production`, `utility`, and most selectors are `noncomputable`.
- **Classical choice (nonconstructive).** Pervasive `Classical.choose` / `Classical.cho_spec` and
  `classical` blocks (`bestEffortForFirm`, `nonlinearSelectedBestResponse`, `quadraticPositiveRoot`,
  the `if …then…else` choice rules). Existence results are non-constructive.
- **Extreme-value / compactness** (`isCompact_Icc.exists_isMaxOn`) for best-response existence.
- **Banach fixed point** (`Mathlib.Topology.MetricSpace.Contracting`, `ContractingWith`) for the
  linear fixed-group existence/uniqueness/convergence results.
- **Brouwer is *assumed as a hypothesis*, not derived.** The nonlinear fixed-group existence theorem
  takes `FeasibleCubeFixedPointPrinciple groupSize` (a `Prop` stating "every continuous self-map of
  the effort cube has a fixed point") as an explicit argument. See the flag in the nonlinear
  fixed-group section — this is load-bearing for how much the nonlinear existence result actually
  proves.
- **No `sorry`, `axiom`, or `native_decide`** appears in the source. (Unverified by build; asserted
  from text inspection — route to `@technical-validator` to confirm via `#print axioms`.)

---

# PART 1 — Declaration inventory (`[Lean: name]`)

Grouped by module, in source order. Signatures are given as written on disk; for the large
quantitative-stability theorems the routine hypothesis lists are summarized (marked "hyps: …") while
the conclusion is kept exact. `noncomputable` and `@[simp]` markers preserved.

## `Baseline/Types.lean` — namespace `AgenticAxtell.Baseline`
- `abbrev AgentId := Nat`, `abbrev FirmId := Nat`
- `structure Params` — fields `population : Nat`, `a b beta : ℝ`, `neighborsPerAgent : Nat`,
  `activationsPerPeriod : Nat`
- `def ValidParams (params : Params) : Prop` — `0 < population ∧ 0 ≤ a ∧ 0 ≤ b ∧ 1 ≤ beta ∧
  neighborsPerAgent < population ∧ 0 < activationsPerPeriod`
- `structure Agent` — `id : AgentId`, `theta effort : ℝ`, `firm : FirmId`, `neighbors : List AgentId`
- `structure State` — `agents : List Agent`, `nextFirmId : FirmId`
- `def activeFirms (state : State) : List FirmId`
- `def Valid (params : Params) (state : State) : Prop` — conjunction of `ValidParams`, population
  count, firm-id bounds, unique nonzero ids, `theta,effort ∈ [0,1]`, neighbor count/uniqueness/
  membership constraints
- `structure Draw` — `selectedAgent : AgentId`, `tieBreak : UInt64` (`deriving DecidableEq, Repr`)

## `Baseline/Production.lean`
- `noncomputable def production (params) (totalEffort : ℝ) : ℝ := a*E + b*E^beta`
- `noncomputable def firmEffort (state) (firm) : ℝ`
- `noncomputable def firmOutput (params) (state) (firm) : ℝ := production params (firmEffort …)`

## `Baseline/Utility.lean`
- `noncomputable def utility (params) (theta effort othersEffort : ℝ) (firmSize : Nat) : ℝ :=
  (production params (effort+othersEffort) / firmSize)^theta * (1-effort)^(1-theta)`
- `def FeasibleEffort : Set ℝ := Set.Icc 0 1`

## `Baseline/BestResponse.lean`
- `def IsBestResponse (params) (theta othersEffort : ℝ) (firmSize : Nat) (effort : ℝ) : Prop` —
  `effort ∈ FeasibleEffort ∧ ∀ alt ∈ FeasibleEffort, utility(alt) ≤ utility(effort)`
- `theorem utility_continuous_in_effort` — hyps: `ValidParams`, `0 ≤ theta`, `theta ≤ 1`;
  concl: `Continuous (fun effort => utility …)`
- `theorem exists_best_response` — hyps: same; concl: `∃ effort, IsBestResponse …`

## `Baseline/Candidates.lean`
- `def findAgent? (state) (id) : Option Agent`
- `def candidateFirms (state) (agent) : Finset FirmId` — `{agent.firm} ∪ neighborFirms ∪ {nextFirmId}`
- `noncomputable def otherEffort (state) (agent) (firm) : ℝ`
- `def candidateSize (state) (agent) (firm) : Nat`
- `noncomputable def candidateUtility (params) (state) (agent) (firm) (effort) : ℝ`
- `theorem currentFirm_mem_candidateFirms`
- `theorem startup_mem_candidateFirms`
- `theorem candidateFirm_le_nextFirmId` — hyps: `Valid`, `agent ∈ agents`, `firm ∈ candidateFirms`;
  concl: `firm ≤ nextFirmId`

## `Baseline/FixedGroup.lean` (structures/transition)
- `structure Choice` — `firm : FirmId`, `effort : ℝ`
- `structure ChoiceRule` — field `choose : Params → State → Agent → Draw → Choice` plus proof
  fields `effortFeasible`, `firmLocal`, `firmBound`, `optimal` (each a `∀ … Valid → mem → …`)
- `def updateAgent (selected) (choice) (agent) : Agent`
- `@[simp] theorem updateAgent_id / _theta / _neighbors`
- `def updateSelected (state) (selected) (choice) : State`
- `def transition (rule) (params) (state) (draw) : State`
- `theorem updateSelected_preserves_validity` — hyps: `Valid`, `choice.effort ∈ FeasibleEffort`,
  `choice.firm ≤ nextFirmId`; concl: `Valid params (updateSelected …)`
- `theorem transition_preserves_validity` — hyps: `Valid`; concl: `Valid params (transition …)`

## `Baseline/SemanticChoice.lean` (canonical/draw-indexed choice rules)
- `noncomputable def bestEffortForFirm …` + `theorem bestEffortForFirm_spec` (its `IsBestResponse`)
- `theorem exists_optimal_local_choice` — hyps: `Valid`, `agent ∈ agents`; concl: `∃ choice : Choice`
  feasible, firm ∈ candidates, `≤ nextFirmId`, and jointly maximal over `candidateFirms × FeasibleEffort`
- `noncomputable def maximizingFirms …` + `theorem maximizingFirms_nonempty`
- `def selectByDraw {α} (options) (nonempty) (tieBreak : UInt64) : α` (index `tieBreak.toNat % length`)
- `theorem selectByDraw_mem`
- `noncomputable def drawSelectedFirm …` + `theorem drawSelectedFirm_mem_maximizingFirms`
- `noncomputable def drawIndexedOptimalChoice …` + `theorem drawIndexedOptimalChoice_spec`
- `noncomputable def drawIndexedSemanticChoice …` + `theorem drawIndexedSemanticChoice_spec`
- `noncomputable def drawIndexedSemanticChoiceRule : ChoiceRule`
- `noncomputable def canonicalSemanticChoice …` + `theorem canonicalSemanticChoice_spec`
- `noncomputable def canonicalSemanticChoiceRule : ChoiceRule`

## `Baseline/FixedGroup.lean` (fixed-group Nash + abstract fixed-point results)
- `abbrev FixedGroupProfile (groupSize : Nat) := Fin groupSize → ℝ`
- `def fixedGroupOtherEffort (profile) (agent) : ℝ`
- `def IsFixedGroupNash (params) (theta : Fin groupSize → ℝ) (profile) : Prop`
- `def IsFixedGroupBestResponseMap (params) (theta) (response) : Prop`
- `def HasUniqueFixedGroupBestResponses (params) (theta) (response) : Prop`
- `theorem isFixedGroupNash_iff`
- `theorem fixedGroupNash_effort_feasible`
- `theorem fixedPoint_of_bestResponseMap_is_nash`
- `theorem exists_fixedGroupNash_of_bestResponseMap_fixedPoint`
- `theorem exists_fixedGroupNash_of_contracting_bestResponseMap` — hyp `ContractingWith K response`
- `theorem tendsto_fixedGroupNash_of_contracting_bestResponseMap`
- `theorem nash_is_fixedPoint_of_unique_bestResponses`
- `theorem existsUnique_fixedGroupNash_of_contracting_uniqueBestResponseMap` — `∃! profile, IsFixedGroupNash`
- `theorem exists_singleton_fixedGroupNash (params) (theta : Fin 1 → ℝ) …` — unconditional, `groupSize = 1`
- `theorem utility_theta_zero` — `utility params 0 e o n = 1 - e`
- `theorem theta_zero_bestResponse_zero`, `theorem theta_zero_bestResponse_unique`
- `def zeroEffortResponse`, `theorem zeroEffortResponse_isBest / _unique / _contracting`
- `theorem fixedGroupNash_theta_zero_iff`
- `theorem existsUnique_fixedGroupNash_theta_zero` — `∃! profile, IsFixedGroupNash` when all `theta = 0`

## `Baseline/LinearBestResponse.lean` (`b = 0`)
- `theorem weighted_two_geom_eq_arith_iff` (weighted AM–GM equality condition, 2 terms)
- `def linearBestResponseCandidate (theta othersEffort : ℝ) : ℝ := max 0 (theta − (1−theta)·othersEffort)`
- `theorem normalized_linear_cobbDouglas_le_one`, `…_lt_one_of_ne_candidate`
- `theorem linearBestResponseCandidate_eq_interior`, `interior_candidate_totalEffort`,
  `interior_candidate_leisure`
- `theorem linear_cobbDouglas_product_maximized_at_interior_candidate` (+ `…_strictly_…`)
- `theorem linear_utility_strictly_maximized_at_interior_candidate`
- `theorem linearBestResponseCandidate_unique_interior`
- `theorem linearBestResponseCandidate_isBestResponse_interior`
- `theorem linear_cobbDouglas_product_maximized_at_zero` (+ `…_strictly_…`)
- `theorem linear_utility_strictly_maximized_at_zero`
- `theorem linearBestResponseCandidate_unique_boundary`
- `theorem linearBestResponseCandidate_isBestResponse_boundary`
- `theorem linearBestResponseCandidate_isBestResponse` — **full identification**, `0 ≤ theta < 1`
- `theorem linearBestResponseCandidate_unique` — `a > 0`
- `theorem linearBestResponseCandidate_nonnegative / _atMostOne / _feasible / _continuous /
  _antitone / _dist_le / _lipschitz / _eq_zero_iff / _strictAnti_of_positive`
- `def IsFeasibleFixedGroupProfile`, `def IsFeasibleFixedGroupBestResponseMap`
- `def linearFixedGroupResponse (theta) (profile) : FixedGroupProfile`
- `theorem fixedGroupOtherEffort_nonnegative / _dist_le`
- `theorem linearFixedGroupResponse_feasible / _continuous`
- `def interactionCount (groupSize : Nat) : NNReal := (groupSize − 1 : Nat)`
- `theorem linearFixedGroupResponse_lipschitz` — `LipschitzWith (K * interactionCount groupSize)`
- `theorem linearFixedGroupResponse_contracting` — under `K * interactionCount < 1`
- `theorem linearFixedGroupResponse_fixedPoint_feasible`
- `theorem exists_linearFixedGroupNash_of_contraction` — `∃ profile, IsFixedGroupNash`
- `theorem tendsto_linearFixedGroupNash_of_contraction` — existence + iterate convergence
- `theorem existsUnique_linearFixedGroupNash_of_contraction` — `∃! profile, IsFixedGroupNash`, `a > 0`
- `theorem linearFixedGroupResponse_isBestResponseMap`, `feasible_fixedPoint_of_linearResponse_is_nash`
- `noncomputable def symmetricLinearEquilibriumEffort (theta) (groupSize) := theta/(1+(1−theta)(n−1))`
- `theorem fixedGroupOtherEffort_const`
- `theorem symmetricLinearEquilibriumEffort_positive / _atMostOne`
- `theorem symmetricLinearProfile_fixedPoint`
- `theorem symmetricLinearProfile_is_nash` — the symmetric closed-form profile is a fixed-group Nash

## `Baseline/LinearStability.lean`
- `def linearResponseJacobian (theta) : Matrix (Fin n)(Fin n) ℝ` — diag `0`, off-diag `−(1−theta row)`
- `def interiorLinearResponse (theta) (profile)` — affine response before the zero floor
- `theorem linearResponse_eq_interior_of_positive`
- `@[simp] theorem linearResponseJacobian_diagonal`, `theorem linearResponseJacobian_offDiagonal`,
  `…_offDiagonal_nonpositive`, `…_mulVec_apply`
- `def IsLinearlyUnstable (jacobian) : Prop` — `∃ v ≠ 0, ∃ λ : ℝ, J·v = λ•v ∧ 1 < |λ|`
- `def IsRealEigenpair (jacobian) (λ) (v) : Prop`
- `theorem heterogeneousEigenpair_coordinate / _zeroSum_mode / _zeroSum_nonzero_coordinate /
  _secularEquation`, `theorem heterogeneousEigenpair_of_secularEquation`
- `noncomputable def heterogeneousSecularFunction (theta) (λ) : ℝ := ∑ −(1−theta)/(λ−(1−theta))`
- `theorem heterogeneousSecularFunction_continuousOn_negative`
- `theorem exists_negative_secularRoot_of_crossing / _of_threshold`
- `theorem heterogeneousSecularFunction_at_neg_coefficientSum_le_one`
- `theorem aggregateEigenvalue_le_coefficientBound`
- `theorem negativeAggregateEigenvalue_lt_negOne_of_threshold`
- `theorem heterogeneousLinearResponse_unstable_of_negativeAggregateMode / _of_negativeSecularRoot /
  _of_threshold` — `IsLinearlyUnstable (linearResponseJacobian theta)`
- `theorem homogeneousJacobian_mulVec_one`, `theorem interiorLinearResponse_add_sub`,
  `theorem clampedResponse_increment_eq_jacobian_mulVec`
- `def interiorResponseRegion`, `theorem isOpen_interiorResponseRegion / _mem_nhds`,
  `theorem linearResponse_eq_affine_on_interiorRegion`
- `theorem homogeneousLinearResponse_unstable (theta) (groupSize) …` — instability when
  `1 < (1−theta)·(n−1)`

## `Baseline/NonlinearProduction.lean`
- `noncomputable def marginalProduction (params) (totalEffort) := a + b·beta·E^(beta−1)`
- `theorem production_nonnegative / _positive_of_a_pos`
- `theorem production_monotoneOn_nonnegative / _strictMonoOn_nonnegative_of_a_pos`
- `theorem validParams_production_monotoneOn_nonnegative`
- `theorem hasDerivAt_production` (on `0 < totalEffort`)

## `Baseline/NonlinearBestResponse.lean`
Definitions: `marginalUtility`, `logUtility`, `nonlinearFirstOrderScore := theta(1−e)·MP −
(1−theta)·P`, `marginalLogUtility`, `quadraticParticipationThreshold`,
`quadraticThetaSensitivityBound`, `quadraticOthersSensitivity`, `quadraticOthersSensitivityBound`.

Key theorems (see Part 2 for readings): `quadraticOthersSensitivityBound_pos`,
`quadraticThetaSensitivityBound_pos`, `log_utility_eq_logUtility`, `hasDerivAt_utility_interior`,
`hasDerivAt_logUtility_interior`, `marginalLogUtility_eq_zero_iff_score_eq_zero`,
`marginalLogUtility_eq_score_div`, `marginalLogUtility_pos_iff_score_pos`,
`marginalLogUtility_neg_iff_score_neg`, `nonlinearFirstOrderScore_beta_two`,
`nonlinearFirstOrderScore_beta_two_sub`, `…_beta_two_others_sub`, `…_theta_sub`,
`beta_two_theta_scoreSensitivity_le_feasible_bound`, `quadraticOthersSensitivity_le_bounded`,
`beta_two_crossEffect_negative_of_uniform_bound`, `positive_beta_two_scoreRoot_unique`,
`beta_two_score_positive_before_positiveRoot`, `beta_two_score_negative_after_positiveRoot`,
`beta_two_positive_scoreRoot_strictMono_theta`, and the quantitative-stability cluster
`beta_two_positive_scoreRoot_theta_increase_bound / _le_div_margin /
_abs_sub_mul_margin_le / _abs_sub_le_div_margin / _abs_sub_le_uniform_div_margin`,
`beta_two_positive_scoreRoot_decreases_of_crossEffect_negative / _of_uniform_bound`,
`beta_two_positive_scoreRoot_others_increase_bound / _abs_sub_mul_margin_le /
_abs_sub_le_div_margin / _abs_sub_le_uniform_div_margin`,
`beta_two_positive_scoreRoot_mul_slopeMargin_le_scoreAtZero / _le_scoreAtZero_div_slopeMargin /
_lt_epsilon`, the monotonicity-of-log-utility lemmas
(`logUtility_strictMonoOn_*`, `logUtility_strictAntiOn_*`,
`nonlinearFirstOrderScore_beta_two_strictAntiOn_nonnegative`),
`zero_is_bestResponse_of_nonpositive_scoreAtZero`,
`zero_not_bestResponse_of_positive_beta_two_scoreRoot`,
`nonlinearFirstOrderScore_beta_two_at_one / _at_zero / _at_one_negative /
_at_zero_positive_iff`, `beta_two_incentiveAtZero_iff_theta_threshold`,
`quadraticParticipationThreshold_strictMonoOn_positive / _mem_Ioo`,
`nonlinearFirstOrderScore_at_quadraticParticipationThreshold_eq_zero`,
`nonlinearFirstOrderScore_at_zero_eq_zero_iff_theta_eq_threshold`,
`continuous_nonlinearFirstOrderScore_beta_two`,
`exists_interior_beta_two_scoreRoot_of_endpointSigns / _zero_coworkers`,
`interior_bestResponse_marginalUtility_eq_zero / _nonlinearFirstOrderScore_eq_zero /
_beta_two_quadratic_eq_zero / _beta_two_unique`,
`one_not_bestResponse`, `bestResponse_lt_one`,
`bestResponse_beta_two_unique_of_positive_interior`, `beta_two_scoreRoot_is_bestResponse`,
`existsUnique_bestResponse_beta_two_of_endpointSigns / _of_positive_scoreAtZero /
_of_incentive_inequality`, `beta_two_scoreRoot_is_bestResponse_zero_coworkers`,
`existsUnique_bestResponse_beta_two_zero_coworkers`,
`zero_is_unique_bestResponse_of_nonpositive_scoreAtZero`.

## `Baseline/NonlinearFixedGroup.lean`
- `noncomputable def nonlinearSelectedBestResponse …` + `_spec`
- `noncomputable def nonlinearFeasibleThetaResponse / nonlinearOthersResponse /
  nonlinearNonnegativeOthersResponse`
- `theorem nonlinearSelectedBestResponse_eq_of_unique / _eq_zero_of_nonpositive_score`
- `noncomputable def quadraticPositiveRoot …` + `_spec`;
  `noncomputable def quadraticZeroCoworkerRoot …` + `_spec`
- `theorem nonlinearSelectedBestResponse_eq_quadraticZeroCoworkerRoot / _eq_quadraticPositiveRoot`
- `theorem nonlinearSelectedBestResponse_abs_sub_le_div_margin / _abs_sub_le_uniform_div_margin /
  _others_abs_sub_le_uniform_div_margin / _zero_to_positive_others_bound`
- continuity cluster: `continuousAt_nonlinearNonnegativeOthersResponse_zero`,
  `continuousAt_nonlinearOthersResponse_positiveBranch / _negativeBranch / _participationBoundary`,
  `continuousAt_nonlinearNonnegativeOthersResponse`, `continuous_nonlinearNonnegativeOthersResponse`,
  `nonlinearSelectedBestResponse_lt_epsilon_of_positive_score`,
  `nonlinearSelectedBestResponse_mem_Ico_zero_epsilon`,
  `nonlinearFeasibleThetaResponse_at_participationThreshold_eq_zero`,
  `continuousAt_nonlinearFeasibleThetaResponse_participationThreshold / _positiveBranch /
  _negativeBranch / _of_positive_slopeMargin`
- `abbrev FeasibleFixedGroupProfile (groupSize) := Fin groupSize → Set.Icc (0:ℝ) 1`
- `def feasibleFixedGroupOtherEffort`, `theorem continuous_feasibleFixedGroupOtherEffort`
- `noncomputable def nonlinearFeasibleFixedGroupResponse …`,
  `theorem continuous_nonlinearFeasibleFixedGroupResponse`
- `def FeasibleCubeFixedPointPrinciple (groupSize : Nat) : Prop`
- `theorem exists_nonlinearFixedGroupNash_of_cubeFixedPointPrinciple` — **conditional** on the above
- `noncomputable def nonlinearFixedGroupResponse …`,
  `theorem nonlinearFixedGroupResponse_isBestResponseMap`,
  `theorem fixedPoint_nonlinearFixedGroupResponse_is_nash`

## `Agentic/Transition.lean` — namespace `AgenticAxtell.Agentic`
- `structure Config` — ten `Bool` flags, all defaulting to `faithfulAxtell := true` and the nine
  extension flags `false` (`deriving DecidableEq, Repr`)
- `def baselineConfig : Config := {}`
- `def transition (_config : Config) (rule) (params) (state) (draw) : State :=
  Baseline.transition rule params state draw` — **ignores the config argument**

## `SemanticRecovery.lean` — namespace `AgenticAxtell`
- `theorem semantic_baseline_recovery` — `Agentic.transition baselineConfig … = Baseline.transition …`
  (by `rfl`)
- `def runBaseline`, `def runExtended`
- `theorem semantic_pathwise_recovery` — `runExtended baselineConfig … = runBaseline …`
- `theorem runBaseline_preserves_validity`, `theorem recovered_run_preserves_validity`

## `AgenticAxtell.lean` — root, imports only (no declarations)

---

# PART 2 — Informalization companion note

## A. The primitive model objects

The economy has `population` agents `[Lean: Params]`. Each `Agent` `[Lean: Agent]` carries a
preference weight `theta`, a current `effort`, a `firm` membership, and a neighbor list. A firm's
output is the technology `production params E = a·E + b·E^beta` `[Lean: production]` evaluated at the
firm's **total** effort `[Lean: firmEffort, firmOutput]`, with `E^beta` a genuine real power
(`Real.rpow`). An agent's payoff is Cobb–Douglas in per-capita firm income and own leisure:
`utility = (production(effort+othersEffort)/firmSize)^theta · (1−effort)^(1−theta)`
`[Lean: utility]`, over the feasible effort interval `FeasibleEffort = [0,1]` `[Lean: FeasibleEffort]`.
Model admissibility is `ValidParams` (parameters) `[Lean: ValidParams]` and `Valid` (a whole state:
population count, firm-id bounds, distinct nonzero ids, `theta, effort ∈ [0,1]`, and neighbor
count/uniqueness/membership) `[Lean: Valid]`.

> **Faithfulness note (G3/G7):** in `utility`, `IsBestResponse`, and every best-response theorem,
> `firmSize : Nat` and `othersEffort : ℝ` are **fixed exogenous constants** during the effort
> optimization — the maximization is over own `effort` only. The division `production/firmSize` is
> ordinary Lean real division (so `firmSize = 0` yields `0`, not an error).

## B. Single-agent best response — existence on the reals

`IsBestResponse params theta othersEffort firmSize effort` says `effort ∈ [0,1]` and no feasible
alternative gives strictly higher `utility` `[Lean: IsBestResponse]`.

- **Continuity.** For `0 ≤ theta ≤ 1` under `ValidParams`, utility is continuous in own effort
  `[Lean: utility_continuous_in_effort]`.
- **Existence.** For `0 ≤ theta ≤ 1` under `ValidParams`, a best response exists
  `[Lean: exists_best_response]`. Foundation: continuity + compactness of `[0,1]` (extreme-value
  theorem). This is the general (possibly nonlinear) case; it asserts existence, not uniqueness or a
  formula.

## C. Fixed-membership (fixed-group) Nash — the abstract layer

For a fixed group of `groupSize` agents, an effort profile is `Fin groupSize → ℝ`
`[Lean: FixedGroupProfile]`; `fixedGroupOtherEffort` sums the other members' efforts
`[Lean: fixedGroupOtherEffort]`. `IsFixedGroupNash` holds when **every** member's effort is a best
response to the others' `[Lean: IsFixedGroupNash]`.

> **Author's own scope caveat (G5), quoted from the docstring of `IsFixedGroupNash`:** "A
> fixed-membership Nash equilibrium in effort. This says nothing about firm switching or
> stationarity of the full formation process."

Abstract fixed-point bridge (`response` = a simultaneous best-response map):

- A fixed point of a best-response map is a Nash profile `[Lean: fixedPoint_of_bestResponseMap_is_nash]`;
  hence existence of a fixed point gives existence of Nash
  `[Lean: exists_fixedGroupNash_of_bestResponseMap_fixedPoint]`.
- **Banach.** A *contracting* best-response map has a Nash equilibrium
  `[Lean: exists_fixedGroupNash_of_contracting_bestResponseMap]`; synchronous iteration from **any**
  start converges to it `[Lean: tendsto_fixedGroupNash_of_contracting_bestResponseMap]`; and if best
  responses are unique, the Nash equilibrium is unique
  `[Lean: existsUnique_fixedGroupNash_of_contracting_uniqueBestResponseMap]` (via
  `nash_is_fixedPoint_of_unique_bestResponses`).
- **Unconditional singleton.** A one-agent group always has a Nash effort equilibrium
  `[Lean: exists_singleton_fixedGroupNash]` (docstring: "The first unconditional fixed-group
  existence result: a singleton firm has a Nash effort equilibrium by compactness and continuity").
- **Degenerate `theta = 0`.** With zero preference weight utility is `1 − effort`
  `[Lean: utility_theta_zero]`; zero effort is the unique best response
  `[Lean: theta_zero_bestResponse_zero, theta_zero_bestResponse_unique]`; and the all-zero profile is
  the **unique** Nash for any finite group of `theta = 0` members
  `[Lean: existsUnique_fixedGroupNash_theta_zero]` (docstring confirms).

## D. Linear production (`b = 0`) — closed-form best response and small-group equilibrium

The candidate response is `max 0 (theta − (1−theta)·othersEffort)`
`[Lean: linearBestResponseCandidate]` (docstring notes it is "deliberately named `Candidate` until
its global optimality … has been proved").

- **It is the global best response.** For `b = 0`, `a ≥ 0`, `0 ≤ theta < 1`, `othersEffort ≥ 0`, the
  candidate is a best response `[Lean: linearBestResponseCandidate_isBestResponse]`, splitting into
  an interior branch `[Lean: linearBestResponseCandidate_isBestResponse_interior]` and a binding-floor
  (zero-effort) branch `[Lean: linearBestResponseCandidate_isBestResponse_boundary]`. Proof
  foundation: weighted two-point AM–GM `[Lean: weighted_two_geom_eq_arith_iff,
  normalized_linear_cobbDouglas_le_one]`.
- **Uniqueness.** With `a > 0` the best response is unique and equals the candidate
  `[Lean: linearBestResponseCandidate_unique]`.
- **Regularity.** The candidate is feasible `[Lean: linearBestResponseCandidate_feasible]`,
  continuous `[Lean: linearBestResponseCandidate_continuous]`, antitone in coworker effort
  `[Lean: linearBestResponseCandidate_antitone]`, `(1−theta)`-Lipschitz
  `[Lean: linearBestResponseCandidate_lipschitz]`, and vanishes exactly when
  `theta ≤ (1−theta)·othersEffort` `[Lean: linearBestResponseCandidate_eq_zero_iff]`.

Fixed-group play (`linearFixedGroupResponse` = candidate applied coordinatewise
`[Lean: linearFixedGroupResponse]`):

- The map is `K·(groupSize−1)`-Lipschitz `[Lean: linearFixedGroupResponse_lipschitz]` (with
  `interactionCount groupSize = groupSize − 1` `[Lean: interactionCount]`) and **contracting** when
  `K·(groupSize−1) < 1` `[Lean: linearFixedGroupResponse_contracting]`.
- Under that contraction condition: a linear fixed-group Nash **exists**
  `[Lean: exists_linearFixedGroupNash_of_contraction]`, best-response iteration **converges** to it
  `[Lean: tendsto_linearFixedGroupNash_of_contraction]`, and (with `a > 0`) it is **unique**
  `[Lean: existsUnique_linearFixedGroupNash_of_contraction]`.

> **Scope (G4):** the linear existence/uniqueness/convergence theorems are **conditional on the
> contraction bound `K·(groupSize−1) < 1`** — i.e. small groups and/or high preference weights.
> They do not assert equilibrium for arbitrary group size.

- **Closed-form symmetric equilibrium.** `symmetricLinearEquilibriumEffort theta n =
  theta/(1+(1−theta)(n−1))` `[Lean: symmetricLinearEquilibriumEffort]` is positive and `≤ 1`
  `[Lean: symmetricLinearEquilibriumEffort_positive, _atMostOne]`, is a fixed point
  `[Lean: symmetricLinearProfile_fixedPoint]`, and **is a fixed-group Nash** for `0 < theta < 1`,
  `b = 0`, `a ≥ 0` `[Lean: symmetricLinearProfile_is_nash]` — note this holds with **no** contraction
  hypothesis (it is a direct fixed-point verification).

## E. Linear stability / instability (discrete simultaneous best-response linearization)

`linearResponseJacobian theta` is the Jacobian of the interior (unclamped) simultaneous linear
response: zero diagonal, off-diagonal `−(1−theta row)` `[Lean: linearResponseJacobian,
linearResponseJacobian_diagonal, linearResponseJacobian_offDiagonal]`. On the region where all
responses are strictly positive the clamped response equals the affine `interiorLinearResponse` and
its increment is exactly `J·(perturbation)` `[Lean: linearResponse_eq_interior_of_positive,
interiorLinearResponse_add_sub, clampedResponse_increment_eq_jacobian_mulVec]`; that region is open
`[Lean: isOpen_interiorResponseRegion]`.

Instability is: a nonzero **real** eigenvector with eigenvalue modulus `> 1`
`[Lean: IsLinearlyUnstable, IsRealEigenpair]`.

- **Homogeneous (symmetric) case.** If `1 < (1−theta)·(groupSize−1)`, the symmetric linearization is
  linearly unstable, with the all-ones eigenvector and eigenvalue `−(1−theta)(n−1)`
  `[Lean: homogeneousLinearResponse_unstable, homogeneousJacobian_mulVec_one]`.
- **Heterogeneous case.** Via a secular-equation analysis `[Lean: heterogeneousSecularFunction,
  heterogeneousEigenpair_secularEquation, heterogeneousEigenpair_of_secularEquation]` and an
  intermediate-value argument `[Lean: exists_negative_secularRoot_of_threshold]`, the linearization
  is unstable whenever the threshold `1 < ∑_i (1−theta_i)/(1+(1−theta_i))` holds
  `[Lean: heterogeneousLinearResponse_unstable_of_threshold]` (assembled from
  `_of_negativeAggregateMode`, `_of_negativeSecularRoot`,
  `negativeAggregateEigenvalue_lt_negOne_of_threshold`).

> **Scope / honesty (critical for the lit review):** these are statements about the **eigenvalues of
> a discrete-time simultaneous (synchronous) best-response map's Jacobian**. They establish
> instability of the *symmetric fixed-group equilibrium under synchronous best-response updating* when
> groups are large / preference weights low. They are **not** claims about the sequential, single-
> agent-activation stochastic dynamics of the actual ABM, and they do not by themselves prove
> anything about firm-size distributions.

## F. Nonlinear production — first-order structure and the quadratic (`beta = 2`) case

For general `beta`, `marginalProduction = a + b·beta·E^(beta−1)` `[Lean: marginalProduction]`, with
production nonnegative/positive and (strictly) monotone under sign conditions
`[Lean: production_nonnegative, production_positive_of_a_pos,
production_monotoneOn_nonnegative, production_strictMonoOn_nonnegative_of_a_pos,
validParams_production_monotoneOn_nonnegative]` and differentiable on positive effort
`[Lean: hasDerivAt_production]`.

The interior optimum is governed by the scale-free **first-order score**
`nonlinearFirstOrderScore = theta·(1−effort)·MP − (1−theta)·P` `[Lean: nonlinearFirstOrderScore]`.
Log-utility equals `log(utility)` on the positive interior `[Lean: log_utility_eq_logUtility]`, and
its derivative (`marginalLogUtility`) is zero / positive / negative exactly when the score is
`[Lean: marginalLogUtility_eq_zero_iff_score_eq_zero, marginalLogUtility_pos_iff_score_pos,
marginalLogUtility_neg_iff_score_neg]`, both utilities being differentiable on the interior
`[Lean: hasDerivAt_utility_interior, hasDerivAt_logUtility_interior]`.

For Axtell's **quadratic** exponent `beta = 2` the score is an explicit quadratic
`[Lean: nonlinearFirstOrderScore_beta_two]` with exact finite-difference identities in own effort,
coworker effort, and preference weight `[Lean: nonlinearFirstOrderScore_beta_two_sub,
_beta_two_others_sub, _theta_sub]`, and it is strictly decreasing in own effort once the initial
slope is nonpositive `[Lean: nonlinearFirstOrderScore_beta_two_strictAntiOn_nonnegative]`. From this
Schuler derives that a downward-opening score positive at zero has **at most one** positive root
`[Lean: positive_beta_two_scoreRoot_unique]`, with the score positive before and negative after that
root `[Lean: beta_two_score_positive_before_positiveRoot,
beta_two_score_negative_after_positiveRoot]`, which drives log-utility strictly up to the root and
strictly down after it `[Lean: logUtility_strictMonoOn_to_beta_two_scoreRoot,
logUtility_strictAntiOn_from_beta_two_scoreRoot]` (and companions).

**Best-response characterization (`beta = 2`) — the headline results:**

- Full effort is never optimal when leisure has positive weight `[Lean: one_not_bestResponse]`;
  hence every best response is `< 1` `[Lean: bestResponse_lt_one]`.
- Any positive interior best response satisfies the first-order condition
  `[Lean: interior_bestResponse_nonlinearFirstOrderScore_eq_zero,
  interior_bestResponse_marginalUtility_eq_zero, interior_bestResponse_beta_two_quadratic_eq_zero]`,
  and such an interior root is unique under a negative-initial-slope condition
  `[Lean: interior_bestResponse_beta_two_unique]`.
- A positive score root **is** a global best response on `[0,1]`
  `[Lean: beta_two_scoreRoot_is_bestResponse]`; and when the incentive to participate is nonpositive,
  zero is a best response `[Lean: zero_is_bestResponse_of_nonpositive_scoreAtZero]`, while a positive
  score root rules zero out `[Lean: zero_not_bestResponse_of_positive_beta_two_scoreRoot]`.
- **Existence + uniqueness (positive coworker effort):** a **unique** global best response exists,
  proved three ways with increasingly primitive hypotheses —
  `[Lean: existsUnique_bestResponse_beta_two_of_endpointSigns]`,
  `[Lean: existsUnique_bestResponse_beta_two_of_positive_scoreAtZero]`, and from a raw parameter
  inequality `[Lean: existsUnique_bestResponse_beta_two_of_incentive_inequality]`.
- **Existence + uniqueness (zero coworkers):** for `0 < theta < 1` a unique best response exists
  `[Lean: existsUnique_bestResponse_beta_two_zero_coworkers]` (with
  `beta_two_scoreRoot_is_bestResponse_zero_coworkers`).
- **Non-participation regime:** when the score at zero is nonpositive, **zero is the unique best
  response** `[Lean: zero_is_unique_bestResponse_of_nonpositive_scoreAtZero]`.

**Participation threshold.** `quadraticParticipationThreshold` is the preference weight at which the
zero-effort score vanishes `[Lean: quadraticParticipationThreshold]`; it lies in `(0,1)`
`[Lean: quadraticParticipationThreshold_mem_Ioo]`, is strictly increasing in coworker effort
`[Lean: quadraticParticipationThreshold_strictMonoOn_positive]` (docstring: "greater effort supplied
by others strengthens the zero-effort option"), and the score at zero vanishes iff `theta` equals it
`[Lean: nonlinearFirstOrderScore_at_zero_eq_zero_iff_theta_eq_threshold,
nonlinearFirstOrderScore_at_quadraticParticipationThreshold_eq_zero]`.

> **Flag (G6 — quantitative-stability cluster).** The lemmas
> `beta_two_positive_scoreRoot_*_abs_sub_*_div_margin`, `…_others_*`, `…_theta_increase_*`,
> `…_mul_slopeMargin_le_scoreAtZero`, `…_lt_epsilon`, and the sensitivity bounds
> `quadraticThetaSensitivityBound`, `quadraticOthersSensitivityBound`, `quadraticOthersSensitivity`
> encode **exact algebraic Lipschitz/monotonicity estimates** for how the interior root moves with
> `theta` and coworker effort (comparative statics). Faithful economic reading: *the participating
> best-effort root increases in own preference weight and decreases in coworkers' effort, with
> displacement bounded by an explicit ratio of a score-sensitivity numerator to a strictly positive
> own-effort slope margin.* The **precise inequality forms are load-bearing and should be diffed
> against the code** by `@technical-validator` before being quoted numerically — I have not
> transcribed each bound expression here.

## G. Nonlinear fixed-group equilibrium — and the conditional Brouwer step

`nonlinearSelectedBestResponse` is a canonical (Classical-choice) scalar best response for full
nonlinear utility, existing by compactness `[Lean: nonlinearSelectedBestResponse,
nonlinearSelectedBestResponse_spec]`. For `beta = 2` it is pinned down: it **equals the quadratic
positive root** on the participation branch `[Lean:
nonlinearSelectedBestResponse_eq_quadraticPositiveRoot,
nonlinearSelectedBestResponse_eq_quadraticZeroCoworkerRoot]` and **equals zero** on the
non-participation branch `[Lean: nonlinearSelectedBestResponse_eq_zero_of_nonpositive_score]`
(`quadraticPositiveRoot`, `quadraticZeroCoworkerRoot` are the Classical-choice roots with specs).

The selector is **continuous** — in coworker effort on each branch and unified on the nonnegative
domain `[Lean: continuousAt_nonlinearOthersResponse_positiveBranch, _negativeBranch,
_participationBoundary, continuousAt_nonlinearNonnegativeOthersResponse,
continuous_nonlinearNonnegativeOthersResponse]`, and in preference weight
`[Lean: continuousAt_nonlinearFeasibleThetaResponse_of_positive_slopeMargin]` (assembled from
participation-threshold / positive / negative branch lemmas). Consequently the simultaneous nonlinear
response on the compact effort cube `Fin n → [0,1]` is continuous
`[Lean: nonlinearFeasibleFixedGroupResponse, continuous_nonlinearFeasibleFixedGroupResponse]`.

> **Flag (G4 — the central honesty point for nonlinear existence).** The nonlinear fixed-group
> **existence** theorem `[Lean: exists_nonlinearFixedGroupNash_of_cubeFixedPointPrinciple]` takes
> `FeasibleCubeFixedPointPrinciple groupSize` — "every continuous self-map of the cube has a fixed
> point", i.e. **Brouwer's theorem for this cube — as an explicit hypothesis**
> `[Lean: FeasibleCubeFixedPointPrinciple]`. The docstring is candid: "Once the finite-cube
> fixed-point principle **is available**, continuity of the nonlinear response produces a fixed-group
> Nash equilibrium." So the kernel-checked content is *continuity ⟹ (Brouwer ⟹ Nash)*, **not** an
> unconditional nonlinear existence theorem: Brouwer is assumed, not discharged from Mathlib. (By
> contrast the linear existence results are unconditional up to the contraction bound, since they use
> Banach, which the files do invoke from Mathlib.)

Independently, the simultaneous nonlinear response is a best-response map
`[Lean: nonlinearFixedGroupResponse_isBestResponseMap]`, so any of its fixed points is a nonlinear
fixed-group Nash `[Lean: fixedPoint_nonlinearFixedGroupResponse_is_nash]`.

## H. The finite simulation transition and its validity invariant

`ChoiceRule` bundles a choice function with proofs that it always returns a feasible effort, a
local (candidate) firm, a firm-id `≤ nextFirmId`, and a jointly optimal `(firm, effort)` over the
candidate set `[Lean: ChoiceRule]`. Two concrete rules are built and shown to satisfy this bundle:
the draw-indexed `[Lean: drawIndexedSemanticChoiceRule]` (deterministic tie-break via
`selectByDraw`, indexing by `tieBreak.toNat % length` `[Lean: selectByDraw, selectByDraw_mem]`) and
the canonical `[Lean: canonicalSemanticChoiceRule]`. The single-agent optimum over candidate firms
and efforts exists `[Lean: exists_optimal_local_choice]`, and both rules meet the full spec
`[Lean: drawIndexedSemanticChoice_spec, canonicalSemanticChoice_spec]`.

A `transition` applies the selected agent's choice `[Lean: transition, updateSelected, updateAgent]`.
The load-bearing dynamical guarantee is **invariant preservation**: one step preserves `Valid`
`[Lean: updateSelected_preserves_validity, transition_preserves_validity]`.

> **Scope (G4):** this is the *only* thing proved about the finite ABM dynamics — that admissibility
> is preserved step by step. There is **no** theorem about the trajectory's limit, the emergent
> firm-size distribution, ergodicity, or convergence to any of the Nash equilibria above. The
> `Draw`/`tieBreak` mechanism is a **deterministic** tie-break, not a probability model, so nothing
> stochastic is formalized. `[needs human check]` on the `UInt64` modulo indexing in `selectByDraw`
> (heavy `Nat`/`UInt64` casting) — the tag routes it to an external diff.

## I. Semantic recovery — the "agentic" layer collapses to the baseline

`Agentic.Config` is ten `Bool` capability flags; `baselineConfig` sets `faithfulAxtell := true` and
all nine extension flags `false` `[Lean: Config, baselineConfig]`. The agentic `transition`
**ignores its config argument** and calls the baseline transition `[Lean: Agentic.transition]`.
Accordingly:

- One step under `baselineConfig` is *definitionally* the baseline step
  `[Lean: semantic_baseline_recovery]` (proved by `rfl`).
- Whole runs coincide: `runExtended baselineConfig … = runBaseline …`
  `[Lean: semantic_pathwise_recovery]` (`runBaseline`/`runExtended` fold the step over a draw list).
- Both runs preserve validity `[Lean: runBaseline_preserves_validity,
  recovered_run_preserves_validity]`.

> **Faithful reading:** "semantic recovery" here means the extended/agentic simulator, *when all
> capability extensions are off*, reproduces the baseline Axtell dynamics exactly. It is a
> consistency/embedding result about the code's own configuration layer. Because the extension flags
> are never consumed by `transition` in this snapshot, the theorems say nothing about behaviour when
> any flag is `true` — those branches are not yet implemented, so there is nothing to inform-alize
> and nothing is claimed. `[needs human check]` recommended for `@technical-validator` to confirm
> no other consumer of `Config` exists in the tree.

---

## Un-narratable / flagged declarations (summary)

- **`exists_nonlinearFixedGroupNash_of_cubeFixedPointPrinciple`** — narratable but **must** be read
  as conditional on an assumed Brouwer principle (`FeasibleCubeFixedPointPrinciple`), not as
  unconditional nonlinear existence. Flagged above.
- **Quantitative comparative-statics cluster** (`beta_two_positive_scoreRoot_*`,
  `nonlinearSelectedBestResponse_*_div_margin`, `quadratic*SensitivityBound`) — narrated by economic
  meaning; exact inequality/bound expressions **not** transcribed, flagged for external diff.
- **`selectByDraw` / `Draw.tieBreak`** — `UInt64` modulo indexing; deterministic tie-break, flagged
  as a non-stochastic mechanism (do not read as randomization).
- **`Agentic.transition`** — binder `_config` is ignored by the body (G7): its type suggests
  configurability the body does not use; narrated accordingly.
- No declaration was *un-narratable*; nothing required inventing a claim beyond its signature.
