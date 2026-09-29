# Red-team round 2: adjudication

*2026-09-28. Two independent GPT-6 Pro reviews of spec Part A v2.0 and the v4 simulation (below, review 1 is the
first Kevin pasted and review 2 the second), plus review 1's probe bundle (`round2_review_probes.zip`, read as data;
its checks were reproduced with our own code rather than run). Both reached the same verdict: the round-1 ZIP, GD
and take-profit repairs are real, but the design is not ready for paid LLM runs, because the failure handling,
the saved record and the statistical decision rules do not yet enforce what the specification says. Every finding
below was checked against the code or recomputed before it was accepted. No em dashes.*

## Verified directly

Code claims were reproduced on the archived v4 code (`sim/archive/ac_sim_v4.py`) with Jim's real scheduler, not the
reviewers' fixtures. Statistics were recomputed independently (`analysis/stats_checks.py`,
`results/stats_checks_v5.json`).

| Claim | Check | Result |
|---|---|---|
| The trace hash ignores failed opportunities (review 1 B3; review 2 Blocking 1) | Two no-quote runs, 8 and 7 turns | Confirmed: 240 and 210 failed opportunities, identical hash. The hashed record was final quote records, trades and wealth only |
| Reaching the cap does not end the period (review 1 C2; review 2) | TAKE, symmetric, cap 5, seed 7 | Confirmed: the fifth trade came in turn 1; the period ran 9 turns, labelled "capacity"; the extra turns consumed scheduler draws, so later periods' orders changed |
| Residual gains ignore grid and capacity (review 1 C5; review 2) | The same capped period; a buyer valued 33 and a seller costing 32 | Confirmed: 148 reported after the cap left no capacity; 1 reported for a pair with no common grid price |
| The checks miss a dropped crossing and an equal-price owner swap (review 1 C3; review 2) | Both faults injected into the v4 checks | Confirmed: zero violations for both |
| A run with no quotes reports a 0% inadmissible share; the aggregate interval collapses to zero width (review 1 C7, M3; review 2 Major 6) | `max(1, quotes)` and `pstdev` | Confirmed: 0.0 with half-width 0.0 over 20 runs |
| Direct dispatch of "ZIP-posted" fails and "ZIP-tuned" silently uses the published parameters (review 2) | Constructed both | Confirmed: AttributeError; beta_lo 0.1 (published) |
| Runs share state through a process global (review 1 C10) | Built a second run before running the first | Confirmed: the first run recorded no trades and its quotes landed in the second run's record |
| Loss exposure and several registered measures are not produced (review 1 C6; review 2) | Read `summarize` | Confirmed |
| The configuration carries stale fields and the runner hard-codes the published ZIP parameters; the published and tuned training scores are not matched (review 1 C9; review 2) | Read config v4 and the runner | Confirmed: "evaluation_seeds 1-1000" and pilot file names; stage-1 score against stage-2 score |
| The only supplied LLM path still substitutes a random quote (review 1 B1; review 2 Blocking 2) | Read `LLMTrader._choose_price` in the harness | Confirmed: `request_value(..., default=rng.randint)` |
| 8.56 is the right coefficient for its setting; 13.02 at the first five-claim Holm step; n = 35 / 53 / 105 at s = 0.04, δ = 0.02; 214 or 215 at s = 0.10 (by rounding of the coefficient); power 81% and 47% at n = 35 | Recomputed | Confirmed, all of them |
| Reusing the ten pilot runs in an ordinary final t-TOST inflates false equivalence (both reviews) | 400,000 simulated trials per spread, true difference at the margin | Confirmed: 5.42% at s = 0.04 (Monte Carlo error 0.04 points); with fresh confirmatory runs 4.96% |
| Zero observed losses in 20 clustered runs bound the mean only below 13.9%; 0.9^20 = 0.122 (both reviews) | Recomputed | Confirmed |
| The institution-interaction examples (review 1: -0.428; review 2: -0.878) | Recomputed | Confirmed |
| δ = 0.02 is 8.16 units per symmetric period and 4.4 per steep period, about 42% of ZI-C's symmetric shortfall | Recomputed | Confirmed |
| The v2.0 templates omit the empty-side rule, non-cancellation, the meaning of a turn and early ending, and leave "the same text, then" ambiguous (both reviews) | Read the appendix | Confirmed |

## Dispositions

| # | Finding (source) | Disposition | What changed |
|---|---|---|---|
| 1 | An all-failure LLM cell falls between "model outcome" and "invalid execution": L1 required model-decided quotes (review 1 B1; review 2 Blocking 2) | Accepted | L1 is now execution-based: every opportunity has a recorded disposition and the model was invoked for each. A model that was invoked and never gave a usable reply is a valid outcome (tested: efficiency 0, prices undefined, no violations). Opportunities, invocations, usable replies and quotes are reported separately |
| 2 | The failure policy is paper-only: no adapter, no resume, and the harness's LLM trader substitutes a random quote (review 1 B1, closure 1; review 2 Blocking 2) | Accepted | The LLM adapter is built into the simulation and does not use the harness's `LLMTrader`: it renders the prompt from the current book, calls the model through Jim's `CapabilityManager` (one capability per trader), parses with Jim's strict parser, and on an unusable reply submits nothing. Infrastructure errors are retried at most twice, every attempt recorded, then the run halts. Resumption re-drives the recorded prefix from the start, checks every re-driven event against the record, re-applies each recorded reply only to a byte-identical prompt for the same trader and opportunity, and calls the live model only from the interrupted opportunity. Tested with scripted replies: valid, unparseable, empty, out of range, refusal, a timeout within the retry limit, a halt and resume (the resumed stream equals an uninterrupted one apart from the recorded failed attempts), and a changed prompt at the interrupted opportunity (refused) |
| 3 | The four-way classifications, Holm, composite claims, directions and "beats the best" are not one decision procedure; the family protects per-model claims only (review 1 B2; review 2 Blocking 3, closure 3 and 7) | Accepted, with a different fix | An analysis contract of eight contrasts per model, each decided at α/8 = 0.625% (Bonferroni). Within a contrast the claims partition the parameter space (the partitioning principle), so equivalence uses the 98.75% interval and material differences the 99.375% interval. Holm's step-down is not used: a three-way contrast always keeps one true partition hypothesis, so deciding it never removes a true null from the family, which is what the step-down relies on. Conjunctions (conformity in efficiency and price; beating every informed control) are intersections of controlled claims. "Outperforms the benchmarks" is contrast C8, requiring every informed control to be beaten. The per-model scope is stated. Intervals are studentized-bootstrap intervals (see the next section). Implemented in `analysis/analysis.py` and dry-run on the controls |
| 4 | The saved record cannot support audit or recovery: the hash omits failures, the trace is discarded, only aggregates are saved (review 1 B3; review 2 Blocking 1, closure 17) | Accepted | Every run is an append-only event stream (scheduler order, every opportunity with its book, learning state, decision or reason, every quote outcome, trade, booking, expiry, stopping cause, final wealth). The trace hash is the SHA-256 of the stream's canonical JSON. Every run's measures and hash are saved; full streams for every LLM run and for three seeds per control cell. Deterministic rerun and recorded-decision replay are separate, both implemented and tested. The reviewers' collision now gives different hashes (test) |
| 5 | The sample-size rule plans a narrower test than the one run, and reusing the pilot distorts the final test (review 1 M1; review 2 Major 4) | Accepted | A planning-only pilot of 10 runs per cell, never in a confirmatory test; fresh confirmatory seeds; n per cell is the largest over its contrasts at α/8 with 80% power, including the control's variance, two LLM cells for C7, a 5-unit improvement for C5, and the bound method for C6; at least 60 runs (see the next section); the Part C cap may leave a contrast unresolved, never a widened margin |
| 6 | A negative institution interaction does not identify self-imposed discipline (review 1 M2; review 2 Major 5) | Accepted | Descriptive, outside the family; interpreted only as a difference in how much the no-loss menu changes efficiency; called a policy-package interaction; the discipline evidence is C6's |
| 7 | Discipline rates need estimands, denominators and boundary-safe bounds; loss exposure is not computed; zero denominators become zero (review 1 M3, C6, C7; review 2 Major 6, closure 15) | Accepted | Rates are run-level shares with stated denominators (exposure and inadmissible quotes per submitted quote; realized losses per trade); a run with an empty denominator is undefined and counted, never zero. C6 uses one-sided Chernoff-Hoeffding bounds, valid for any distribution on [0, 1] and at zero events; the ZI-U benchmark gets its own lower bounds. Loss exposure is computed in every arm |
| 8 | The 80% trading gate does not establish a functioning market, and the price estimand measures centering (review 1 M3; review 2 Major 6) | Accepted | The estimand is named conditional mean-price accuracy; the gate's numerator and denominator are reported; an "adds" result is labelled "centering only" unless the activity and dispersion safeguards hold |
| 9 | The templates omit the empty-side rule, non-cancellation, the meaning of a turn and early ending; Tier B could duplicate the option list; no rendered templates or golden tests; "pre-strategic" overclaims (review 1 M4; review 2 Minor 7, closure 12) | Accepted | One renderer (`sim/prompts.py`) for every variant; all three rules added, mirrored for sellers; Tier B's list replaces Tier A's; fourteen golden files enforced by tests and printed in the appendix; "stateless" replaces "pre-strategic" |
| 10 | The finer-grid and reversed-menu checks have no decision rules (review 1 M5; review 2) | Accepted | Finer grid: LL-B, ZI-C and GD at spacing 1, agreement defined on the sides of 0 and -5. Reversed menu: 50 prespecified pilot states, asked ascending twice and descending once, indices read against the displayed list; a position effect defined against the ascending-ascending sampling baseline |
| 11 | The cap does not end the period; the stopping record and later random order are affected; capped controls must be rerun (review 1 C2; review 2, closure 14) | Accepted | The period driver reproduces the harness's `run_period` draw for draw (tested against it) and ends the period at the trade that reaches the cap. Every capped cell rerun; uncapped cells are identical to v4 |
| 12 | Expiry leaves the harness's book standing until the next period resets it (review 1 C2) | Accepted | The harness book is expired with the record at period end |
| 13 | The checks do not verify the complete book transition (review 1 C3; review 2) | Accepted | Every submission is checked as a complete transition against the declared rule (trade or not, price, counterparty, both sides and owners afterwards, fills, transactions), plus the quote-id record against the harness book. Both injected faults are caught (tests) |
| 14 | Universal numerical checks are conflated with typed Lean theorems; the L0 mapping is asserted (review 1 C4; review 2, closure 16) | Accepted | The applicability table separates "numerical check" from "typed theorem applies" (constrained arms only); unconstrained arms are the experimental analogue of L0 |
| 15 | Residual gains are continuous and uncapped (review 1 C5; review 2) | Accepted | Two measures: the continuous, uncapped counterfactual, and the gains still feasible on the grid, inside the no-loss ranges and within the capacity left (tested on the 33/32 pair and a spent cap) |
| 16 | Registered measures are missing from the output (review 1 C6; review 2) | Accepted | Loss exposure, cap-adjusted efficiency, Smith's alpha in the first and last period, convergence, extramarginal share, zero-trade-period share, wealth minimum and share below the start, the take rate against its menu null, the surplus claim against its menu null, stopping reasons and turns, and learning state in the stream; every run's measures saved |
| 17 | The aggregate is a descriptive approximation; loss amount's sign is unclear (review 1 C7) | Accepted | Summaries use the sample standard deviation and are labelled descriptive; inference is A10's; losses are reported as a positive magnitude |
| 18 | The runner aggregates invalid executions (review 1 C8; review 2) | Accepted | The runner refuses to export summaries if any run has a violation, writes the invalid runs out, and stops |
| 19 | Stale configuration, hard-coded published parameters, unmatched training scores, undisclosed no-trade penalty (review 1 C9; review 2) | Accepted | Config v5 is the single source for arms and ZIP parameters; the runner stops if the tuning winner differs from the config; published and tuned parameters are now scored on the same 200 training seeds (0.818 against 0.861); the penalty is stated |
| 20 | Process-global state makes runs non-reentrant (review 1 C10) | Accepted | Each run binds its traders through its own subclass; no module global (tested) |
| 21 | Arms are selected by name; LS-U could inherit a constrained menu (review 1 C10; review 2) | Accepted | Arms are declared in the configuration, each with an explicit unconstrained flag; unknown labels are refused (tested) |
| 22 | "Posted-price learning" should be "current rounded-price learning" (review 2) | Accepted | Renamed |
| 23 | The take-profit explanation needs allocation evidence (review 2) | Accepted | The extramarginal shares now in A9 support it |
| 24 | Name the authoritative wealth record (review 2) | Accepted | The cumulative ledger of reconciled earnings |
| 25 | A zero-profit crossing can still occur through TAKE's random fallback (review 2) | Noted | Allowed by the stated rule; now said in A5 |
| 26 | The reliability screen needs a sampling unit and bound method (review 2) | Accepted | 240 fixed prompts over tiers, menus and caps; unit the prompt; one-sided 95% Clopper-Pearson bound at most 5%, that is, at most 6 unusable replies |
| 27 | The margin decision (both reviews: δ = 0.02; review 1: a separate 2-unit price-equivalence margin; both: 5 units is a materiality threshold, not a tick) | Written in as working values; Kevin decides | A10 |
| 28 | A design powered for equivalence may not detect a GD-sized gain (review 2) | Noted | The dry run reports detection rates for GD; C8 is not planned for |

## Found in our own checks

- **Welch t intervals are too liberal at these levels for skewed outcomes.** Dry-running the new procedure on the
  controls (pseudo-LLM cells drawn from ZI-C runs shifted to sit exactly at a margin) gave a false-equivalence rate
  for absolute price error of 1.6% to 1.7% at 30 runs and 0.8% to 0.9% at 60, against the per-contrast level of
  0.625%; price errors are right-skewed (skewness about 1), and an ordinary t interval at a 0.625% tail
  under-covers. Efficiency, which is mildly left-skewed, was conservative. Confirmatory intervals are now
  studentized-bootstrap (bootstrap-t) intervals with 9,999 resamples: 0.73% to 0.87% at 30 runs and 0.40% to 0.47%
  at 60 in the same test (`analysis/bootstrap_calibration.py`), which is why the minimum confirmatory size is 60
  runs per cell. Welch intervals are still reported, as description.

Nothing was rejected. One fix departs from the reviewers' suggestion: multiplicity is handled by Bonferroni across
eight partitioned contrasts rather than Holm with composite p-values (finding 3), for the reason given there; the
round-3 prompt asks the reviewers to check it.

## Where the round-2 closure table now stands

Round-1 findings the reviewers marked open or paper-only, and what closes them now: 1 (failure policy) by finding 2;
2 (gates) by finding 1; 3 (decision rules) by finding 3; 4 (margin) by finding 27, pending Kevin; 7 (best control)
by C8; 12 (prompts) by finding 9; 13 (grid checks) by finding 10; 14 (horizon, stopping) by findings 11 and 15; 15
(discipline) by findings 7 and 16; 16 (formal mapping) by findings 13 and 14; 17 (record and replay) by finding 4;
18 (minor) by findings 10 and 16.
