# Handoff to agenticStats: a methods research project on within-period convergence speed (2026-11-28)

**From:** baseAgent session `baseagent-b2`, for James Caton (operator).
**Why handed off:** baseAgent's standing rule on cross-repository writes (operator decision, 2026-10-07; baseAgent
`.claude/CLAUDE.md`). A baseAgent session never commits to, pushes to or opens a pull request in another
repository. It prepares the change, and the owning repository's session clears, places, checks, commits and pushes it
under its own governance. Coordination: infrastructureManagement session `infrastructuremanagement-e2`, at Jim's
request.
**Operator approval:** this file is not approval. The agenticStats session needs Jim's go-ahead in its own session.

## What to place

| Source in this package | Destination in agenticStats |
|---|---|
| `Projects/within-period-speed/README.md` | `Projects/within-period-speed/README.md` |
| `Projects/within-period-speed/01-research-plan.src.md` | same path; render with `tools/render_citations.py` |
| `Projects/within-period-speed/analysis-plan.md` | same path |
| `Projects/within-period-speed/terminology/terms.json` | same path; then `term-build` |
| `references-additions.bib` (11 entries) | merge into `references/bibliography.bib`, then derive the project's `references.bib` with `tools/project_bib.py` |

## Checks to run there

1. Verify each new bibliography entry against CrossRef or its publisher (agenticStats rule 5).
   - The ten DOIs were resolved on 2026-11-28 through `api.crossref.org`, and their BibTeX was taken from `doi.org`.
   - `cliff1997` has no DOI, and its URL needs checking.
   - `davison1997` and `cameron2008` are already in the bibliography.
2. `bash tools/check.sh`: rendering, the catalogue, the tests, the term gate and the citation audit. Then run the
   doubled semantic audit (`docs/citation-claim-audit-protocol.md`) and the history check before treating D1 as
   reviewed.
3. Confirm the package holds no project data. It cites no result from any project. The motivating study's data stay
   in baseAgent.

## Scope

- Milestone D1 only: the plan.
- D2 to D4 (method note, functions, catalogue entries) are later work in agenticStats.
- D5 (application to the data) is baseAgent work. It is tracked in baseAgent
  `tmp/by-week/2026-W48/exp1-period-structure-audit.steps.csv`, steps 9 and 10.

## Revision 2 (2026-11-28, after agenticStats PR 56)

- **Mirrored from the placement.**
  - `terms.json` sources are "project definition" where no bib key applies.
  - There is no `## References` heading in the `.src.md`.
  - `cliff1997` now has the Internet Archive URL, checked against HP Labs.
  - `harrell2015` is removed from the cited list.
  - `allison1982` is first page only.
- **Resolved the claim findings F1 to F11 of `Projects/within-period-speed/02-adversarial-conflict-audit.md` in the
  plan.**
  - F1: efficiency is credited to `gode1993`; Smith's α is named as the related price measure.
  - F2: ast:0009 applies only to run-level means, with the loss case rescaled or excluded.
  - F3: κ is no longer censored; "never" is its own outcome, and Kaplan–Meier is kept for truly censored data only.
  - F4: the claim is narrowed to the sources reviewed, with a recorded search as D1b.
  - F5: Cox's discrete logistic model is described correctly.
  - F6: the learning statement now applies only to the agents.
  - F7: the level path is a project definition.
  - F8: the rise applies only where losses are barred.
  - F9: F_p < 0 is added to the edge cases.
  - F10: the data rule is cited to agenticStats `CLAUDE.md` rule 1 and `GUIDE.md`.
  - F11: the term wording is aligned with the plan.
  - Advisory: the "turns to threshold" label is now used in the text.
- **Not included:** an interpretive map. agenticStats wrote one on placement, so its copy stands. Future packages will
  carry one.

## Revision 3 (2026-11-28, after the "Revision 2 re-check" in `02-adversarial-conflict-audit.md`)

- **F2:** analysis-plan item 4 now carries the plan's rules: run-level means only, and the loss case rescaled or
  excluded.
- **F4:** "no literature source" and "this project's definition" are scoped to the sources reviewed (D1b pending).
- **F11:** the `period` term drops "standing bids and asks expire" and the false "restarts" clause. It now states
  only the fixed induced values of the motivating design.
- **N1:** κ is the first crossing by turn T. "Never" means the path does not reach q by T. The same is in
  `terms.json`.
- **N2:** the hazard's unit is the trader at risk. Buyers and sellers are separate sides, never one likelihood.
  Dependence is clustered by run. A turn-level count model is given as the alternative.
- **N3:** the logit specification is credited to Cox's discrete model (1972), with no claimed comparison.
- **N4:** "additive" is replaced by "a run's value is the mean of its periods' values".
- **N5:** independence across runs is a condition the project checks.
- **N6:** the validation-before-use rule is cited to `practice/estimation-reporting.md`, and rule 3 to catalogue
  status.
- **N7:** the GEE cross-check uses R `geepack`.
- **N8:** the worst-case range is derived from the value and cost schedule.
- **N9:** the analysis plan's thresholds, turn range and loss treatment are marked provisional. The share of periods
  with F_p ≤ 0 is always reported.

## Revision 4 (2026-11-28, after the "Revision 3 re-check")

- **N2:** the `trade-arrival-hazard` term is per trader, with buyers and sellers separate.
- **N8:** D's range is stated as [m − 1, 1 − m], A's as [m, 1], and the rescalings are given.
- **N10:** the risk set is restricted to t ≤ T_p.
- **N11:** the one-unit-per-trader assumption is stated.
- **N12:** "still active" is replaced. The turn-level count is bounded by min(buyers, sellers), and its distribution
  is deferred to D2.
- **N13:** analysis-plan.md adds the hazard, the simultaneous bands and the edge-case checks.
- **N14:** the opening is narrowed to results and data values; section 2's parameters describe the design.
- **N15:** "i.i.d. within a setting".
- **N16:** S can exceed 1 where paths fall; "takes values in [0, 1]"; "never falls"; Ē(t) in analysis-plan.md.

## Revision 5 (2026-11-28, after the "Revision 4 re-check"; for a follow-up PR after #57 merges)

- **N17:** the tight range is stated, |D| ≤ c = (T − 1)(1 − m)/T, using the zero t = T term. The derivation is now
  in §3.1, and with no losses D ∈ [0, (T − 1)/T].
- **N18:** m is the minimum total gains over feasible one-unit trade sets, divided by M. It bounds every E_p(t). A
  trade's gains are value minus cost. "Menu" is defined.
- **N19:** delay loss is qualified for D < 0, in the plan and in `terms.json`. trade-arrival-hazard says "up to T_p".
- **N20:** the decision-opportunity check is limited to τ and the hazard, with the reason.
- **N21:** the bound text names A and D, and the back-transforms are given.

## Revision 6 (2026-11-28, after the "Revision 5 re-check"; for a follow-up PR after #58 merges)

- **N20:** analysis-plan item 5 names τ and the hazard for the decision-opportunity recomputation.
- **N24:** analysis-plan item 4 derives the range from the menus and the value and cost schedule (m, with T for D).
- **N22:** the tight range D ∈ [(T − 1)m/T, (T − 1)/T] is derived in §3.1. Each term E_p(T) − E_p(t) is a feasible
  set's gains, so it lies in [m, 1]. Rescale by ((T/(T − 1))D − m)/(1 − m), and back-transform by
  ((T − 1)/T)(m + b(1 − m)). c is retired.
- **N23:** §3.1 calls m "a lower bound".
- **N25:** delay loss is "the time-averaged share of maximum gains not yet realized, on the scale of M", in the plan
  and in `terms.json`.

## Revision 7 (2026-11-28, after the "Revision 6 re-check"; for the batch branch feat/within-period-speed-d1-rev6)

- **N26:** delay loss is "the time-averaged share of M still to be realized later in the period", distinguished from
  1 − A, in §3.1 and in `terms.json`.
- **N27:** a trader is at risk only if it has not traded, has a decision opportunity in the turn (allowing for the
  stopping turn), and has a feasible counterpart left. Structural zeros are left out and reported separately, by
  turn. The same goes in `terms.json`.
- **N28:** `cross-implemented` is required where §5 checks two independent implementations, in analysis-plan item 3
  and in D4. `unit-tested` alone does not certify §5.
- **N29:** D is added to the fixed-horizon measures and to synthetic recovery. The bounds are one-sided, and the α
  split is stated.
- **N30:** open question 2 says T_p replaces T in A, D and D's range and rescaling, if adopted.

## Revision 8 (2026-11-28, after the "Revision 7 re-check"; for the batch branch feat/within-period-speed-d1-rev6)

- **N31:** §3.4 says quotes stand. The event is a trade by either route (own opportunity, or own standing quote
  accepted), including in the stopping turn. The risk set is checked at the start of the turn (untraded, period
  running, a feasible counterpart left), so every trade falls inside it. A route-specific check, active at the
  trader's own opportunity and passive by standing quote, goes to D2. Structural zeros are restated.
- **N32:** under T_p, each period's D is rescaled with its own T_p before the run-level mean, and reported on [0, 1].
  analysis-plan item 4 says "T or T_p".
- **N33:** analysis-plan item 4 says each bound is one-sided at β, reported on its own and not read as a family, and
  that the split is stated if bounds are read together.
- **N34:** the two independent implementations are named (statsmodels and R glm for the logit; statsmodels and R
  geepack for GEE), with R gee if D3 wraps statsmodels.
- **N35:** the decision-opportunity check now includes κ, which is a first crossing. Only A and D are excluded, as
  averages over a fixed horizon.
- **N36:** the bound level is β and Smith's coefficient is unsymbolled. m is renamed L. `terms.json` adds menu,
  decision opportunity, structural zero and maximum gains (M).

## Revision 9 (2026-11-28, after the "Revision 8 re-check"; for the batch branch feat/within-period-speed-d1-rev6)

- **N37:** under T_p, periods with T_p = 1 give D_p = 0. They are left out of the rescaled mean, reported separately
  as a count, and added to the §5.4 edge cases. The rescaled mean has no back-transform to a share of M.
- **N38:** analysis-plan item 5 recomputes τ, κ and the hazard on the decision-opportunity clock.
- **N34:** the implementations are named for both cases. From first principles: statsmodels and R glm for the logit,
  statsmodels and R geepack for GEE. If D3 wraps statsmodels: R glm and Julia GLM.jl for the logit, R geepack and R
  gee for GEE.
- **N39:** the start-of-turn check biases the measured hazard downward, and the plan says so.
- **N40:** a new "stopping turn" item. Projects state when stopping rules are checked. Where a stop can come partway
  through a turn (a trade cap), the stopping turn is fitted separately or left out, and the choice is reported. It
  is also added to the edge cases.
- **N41:** the maximum-gains term now has a project-definition source. The definition notes that the concept is
  from gode1993 and the one-unit restriction is the project's.

## Revision 10 (2026-11-28, after the "Revision 9 re-check"; for the batch branch feat/within-period-speed-d1-rev6)

- **N42:** periods with T_p = 1 are no longer excluded. Each period's D range lies inside the common range in T
  (T_p ≤ T, L ≤ 0), so every period is rescaled on the common range, and the back-transform is restored. The change is
  in §7 Q2, §5.4 and analysis-plan item 4.
- **N43:** the simultaneous band is named as a sup-t band from the run-level bootstrap, with its construction given
  (a source to be recorded in D1b). It is added to D3, and its simultaneous coverage to §5.3 and analysis-plan
  item 5.
- **N44:** "exact with respect to stopping", noting that the start-of-turn bias still applies.
- **N45:** Kaplan–Meier is added to D3 and to the gate for truly censored data. "At least `cross-implemented`" in D4
  and analysis-plan item 3.
- **N46:** the hazard on the decision-opportunity clock is defined: the interval is one opportunity; the risk set is
  checked at that moment; both traders in a trade have their event at that opportunity, as actor or as owner of the
  accepted quote.
- **N47:** "a two-sided interval at level β uses β/2 per side".
- **N48:** time-weighted efficiency is over T or T_p, and the M term notes that M ignores the menus while L uses
  them.

## Revision 11 (2026-11-28, after the "Revision 10 re-check"; for the batch branch feat/within-period-speed-d1-rev6)

- **N49:** davison1997 and field2007 now attach only to the run-level resampling step. The sup-t construction is
  stated as unsourced until D1b.
- **N50:** the deviation is "from the full-sample Ē(t)". Turns with a bootstrap SE of zero are left out of the
  maximum, with zero band width there.
- **N51:** §7 Q2: "and so does D's range; the rescaling stays on the common range".
- **N52:** on the decision-opportunity clock, the risk set at an opportunity is exactly the acting trader (untraded,
  with a feasible counterpart) and the owner of the opposite-side standing quote (the ask when a buyer acts, the bid
  when a seller acts). No one else is at risk, so the bias is
  removed rather than disclosed.
- **N53:** the Kaplan–Meier cross-check has the if-D3-wraps branch: R survival with lifelines, or with Julia
  Survival.jl if D3 wraps lifelines.
- **N54:** maximum gains: "efficiency as used in gode1993", with no credit for the concept.
- **N55:** "Smith's coefficient of convergence", in words, with no symbol.

## Revision 12 (2026-11-28, after the "Revision 11 re-check"; for the batch branch feat/within-period-speed-d1-rev6)

- **N56:** on the decision-opportunity clock, the plan states that at most one bid and one ask stand. The risk set is
  {actor, owner} when an opposite standing quote exists at a price in the actor's menu, and empty otherwise (a
  structural zero). The outcome is acceptance by the actor, modelled by the actor's role. Separate buyer and seller
  hazards are not defined on this clock.
- **N57:** `terms.json` trade-arrival-hazard and structural-zero now carry the decision-opportunity versions.
- **N58:** the band's level is 1 − γ and the bounds' one-sided level is β. The "kept distinct" remark is dropped.
- **N59:** M > 0 is stated. kaplan1958 now attaches to the estimator, and the bias reason is stated in the text.

## Revision 13 (2026-11-28, after the "Revision 12 re-check"; for the batch branch feat/within-period-speed-d1-rev6)

§3.4 is restructured in three blocks: how trades happen (both clocks), on the turn clock, and on the
decision-opportunity clock.
- **N64:** the trading rule is stated once. At most one bid and one ask stand. A crossing quote trades at once, at
  the standing quote's price, and counts as the actor accepting. That is the only route. The opportunity risk set
  uses "a price in the actor's menu crosses" the standing quote.
- **N65:** the structural-zero, sellers and separate-sides bullets now sit under the turn-clock block.
- **N63:** the cross-clock check covers τ and κ only. The acceptance probability by role is a separate, descriptive
  quantity. Changed in §3, the clock section, and analysis-plan items 1 and 5.
- **N66:** "error level" throughout: the band at error level γ (coverage 1 − γ), the bounds at one-sided error level β.
- **N67:** G_p(k) is defined at the end of each opportunity on the second clock.
- **N68:** the start-of-turn bias is measured against the hazard with the counterpart condition checked at each
  trader's own opportunity.
- **terms.json:** the decision-opportunity versions of trade-arrival-hazard and structural-zero now use "crosses"
  (N64), and the hazard entry says the acceptance probability is reported on its own (N63).

## Revision 14 (2026-11-28, after the "Revision 13 re-check"; for the batch branch feat/within-period-speed-d1-rev6)

- **N69:** a *feasible pair* is defined by crossing (some buyer-menu price ≥ some seller-menu price; no shared price
  needed) in all three places: the §3.4 turn-clock risk set, the §4 definition of L (L is now the minimum over trade
  sets between feasible pairs), and terms.json `menu` and `structural-zero`. The no-loss case is re-derived: L = 0,
  because a feasible pair then has value at least cost.
- **N70:** the reference is the route-specific hazard in D2. The bias is downward whichever reference is used,
  because counterparts can only leave within a turn, so the start-of-turn risk set can only be too large.
- **N71:** the Kaplan–Meier pair covers D3 built on statsmodels. A cluster-bootstrap check (R boot, resampling runs,
  with GEE as a second comparison) is added. analysis-plan item 3 names "GEE or the cluster bootstrap".
- **N72:** §2 says "until the period stops", and notes that a stop partway through a turn ends it early.

## Revision 15 (2026-11-28, after the "Revision 14 re-check"; for the batch branch feat/within-period-speed-d1-rev6)

- **N73:** the cluster bootstrap leaves the `cross-implemented` gate. It is held to `unit-tested`, against R boot.
  The GEE comparison is called a sanity check. Changed in §5.2, D4 and analysis-plan item 3.
- **N74:** §3.4 has one sentence and one name, the *route-specific hazard* (D2), with the bias stated against it.
- **N75:** §2 states that M ignores the menus, so E_p(T) can be below 1 where menus bind. terms.json is aligned.
- **N76:** the T_p = 1 edge case says D_p = 0 "under either T or T_p". §7 Q2 drops the parenthetical.
- **N77:** §5.3 coverage includes designs with zero-SE turns.
- **N78:** "at most its value" and "at least its cost"; "section 3.4" in the edge cases.

## Revision 16 (2026-11-28, after the "Revision 15 re-check"; for the batch branch feat/within-period-speed-d1-rev6)

- **N79:** §2's broken sentence is repaired. F_p has its own bullet.
- **N80:** the wild cluster bootstrap [@cameron2008] is limited to linear estimators, kept out of D3 and deferred to
  D2. A logit variant would need its own source and validation.
- **N81:** the cross-clock check runs only where losses are impossible, with the reason stated.
- **N82:** the cross-implementation checks cover coefficients and standard errors (model-based for the logit,
  sandwich for GEE), with tolerances per function. analysis-plan item 3 is aligned.
- **N83:** the R boot comparison uses shared resample indices, so the results must agree to numerical tolerance.
- **N84:** "a maximal set of feasible pairs trades", in the plan and in terms.json.
- **N85:** the duplicate in §7 Q2 is removed. terms.json adds run, risk set, acceptance probability and feasible
  pair. The gode1993 multi-unit caveat is in §2.
- **N86:** Montiel Olea and Plagborg-Møller (2019) is listed in the D1b row as an unverified candidate. It is not
  cited and not in the bib.

## Revision 17 (2026-11-28, after the "Revision 16 re-check"; for the batch branch feat/within-period-speed-d1-rev6)

- **N87:** the cross-clock check is dropped, with the reason in §3 "The clock": the clocks agree by construction with
  no losses, and opportunity counts are in other units. The decision-opportunity clock is descriptive only: turns
  to threshold counted in opportunities, and the acceptance probability.
- **N88:** analysis-plan item 5 no longer recomputes τ and κ. Item 1 lists the descriptive opportunity-clock
  quantities.
- **N89:** analysis-plan item 3's scope covers the logit (coefficients and model-based SEs) as well as GEE.
- **N90:** terms.json risk-set: "form a feasible pair with at least one untraded trader on the other side".
- **N91:** the D rescaling needs T ≥ 2. With T = 1, D_p = 0 always and is not rescaled.
- **N92:** the opportunity clock uses H_p(k).
- **Caution noted:** if R's boot() won't take an outside index matrix, the R side loops over the shared indices.

## Revision 18 (2026-11-28, after the "Revision 17 re-check"; for the batch branch feat/within-period-speed-d1-rev6)

- **N93:** "matches by construction where losses are impossible", in analysis-plan item 5 and in §3. Where losses
  are possible, the share of periods whose two clocks' crossing turns differ is reported as description.
- **N94:** D2 decides whether the opportunity-clock quantities are built (D3, D4, §5). Until then the analysis plan
  does not use them.
- **N95:** the terms.json decision-opportunity risk set adds "period running" and "actor untraded", and uses
  "crosses".
- **N96:** the analysis plan's turn-1 edge case reads "under either T or T_p".
- **N97:** the bias is downward "against any hazard whose risk set is checked later in the turn, including both
  routes". terms.json adds route-specific hazard.
- **N98:** §2 puts the T_p sentence before the H_p bullet, and S_p "can exceed 1, or be negative".
- **N94 follow-through:** analysis-plan item 1 lists the opportunity-clock quantities "once the method note (D2) decides
  to build them".

## Revision 19 (2026-11-28, after the "Revision 18 re-check"; for the batch branch feat/within-period-speed-d1-rev6)

- **N99, N100:** the share of periods where the clocks differ is dropped. Where losses are possible, the opportunity
  clock is not used for τ or κ, in §3 and analysis-plan item 5. "Every statistic above is defined on turns" now
  excepts the acceptance probability.
- **N97 residual:** the downward claim is limited to a hazard with the same event (a trade by either route) checked
  later in the turn. It is not made for the routes separately; D2 compares them.
- **N101:** the sup-t band's D3 part waits on D1b recording a source. Analysis-plan item 1 says the same.
- **N102:** terms.json trade-arrival-hazard is turn-clock only, and the opportunity-clock text moves to
  acceptance-probability. turns-to-threshold adds the opportunity-count variant, used only where losses are
  impossible.
- **N103:** the band's error level γ (coverage 1 − γ) is in analysis-plan item 1.
- **N104:** the unclear sentence "The second can happen in the stopping turn too" is removed from block (1).

## Revision 20 (2026-11-28, after the "Revision 19 re-check"; for the batch branch feat/within-period-speed-d1-rev6)

- **N105:** the opportunity-clock quantities are conditional: "once D2 builds them and they pass section 5, the plan
  would report ... / it would be modelled", in §3 "The clock" and §3.4 block (3).
- **N106:** the start-of-turn claim is restated as an inequality between two definitions. The start-of-turn risk set
  is a superset of any later check's, so for the same event its rate is no larger. It is not called a bias against
  a target. §2 states the assumption that menus are fixed within a period.
- **N107:** "UNVERIFIED" in capitals in the D1b row.
- **N108:** §2 says a trader whose standing quote is crossed earlier in a turn makes no decision later in that turn.
  In the motivating design its next opportunity only books the fill and isn't counted. Projects with another rule
  state it.
- **N109:** "feasible set" is defined in §3.1. terms.json adds feasible set, L and sup-t band.
- **N110:** analysis-plan item 5: "where losses are impossible the two clocks agree, and opportunity counts are in
  different units".
- **N111:** §5.2 adds the fit-by-fit independence rule for mixed cases, with an example.
- **Optional items done:** the band coverage check waits on D1b. analysis-plan item 1's opportunity-count entry says
  "only where losses are impossible".

## Revision 21 (2026-11-28, after the "Revision 20 re-check"; for the batch branch feat/within-period-speed-d1-rev6)

- **N112:** only the containment is kept: the start-of-turn risk set contains any later check's. The rate inequality
  is dropped, with the reason: leavers include passive traders (events) and stranded traders (non-events), so the
  rates can differ either way. D2 compares the definitions.
- **N105 remainder:** "would be reported on its own, once D2 builds it", in §3.4 and in terms.json
  acceptance-probability.
- **N113:** "passes the checks D2 adds to section 5", in §3 and §3.4.
- **N114:** one convention for both settings. A and D are always rescaled by the general formulas; with L = 0, A is
  unchanged and D becomes TD/(T − 1). It is listed among the conventions to report.
- **N115:** terms.json `turn` carries the crossed-quote exclusion, `route-specific-hazard` drops "reference", and
  `sup-t-band` adds "absolute" and the zero-SE rule.
- **N116:** the analysis plan's band coverage check waits on D1b, and the stray line break in §3.4 is fixed.

## Revision 22 (2026-11-28, after the "Revision 21 re-check"; for the batch branch feat/within-period-speed-d1-rev6)

- **N117:** provisional error levels are stated: β = 0.05 for each one-sided bound and γ = 0.05 for the band. They
  are listed as provisional with the thresholds, in §7 Q1 and analysis-plan item 1, and settled in D2.
- **N118:** the claim is dropped. §3.5 says the band describes one setting's path, that overlapping bands don't test
  a difference, and that a difference band (resampling runs within each setting) is left to D2.
- **N105 remainder:** terms.json turns-to-threshold reads "once D2 builds it, it would be used only where losses are
  impossible".
- **N119:** §5.3 adds coverage of the hazard's logit coefficient intervals (GEE and cluster bootstrap) at the same
  run counts. Undercoverage with few runs is reported as a limitation.
- **N120:** a unit test checks that D3's index generator draws whole runs. The fallback is labelled "a plain R loop",
  not boot.
- **N121:** "its next slot in the turn order", which is not counted as a decision opportunity.
- **N122:** "by trading", not "by trading passively".
- **N123:** the register label is "lower gains bound", with no one-letter variant; the definition says it is written L.
