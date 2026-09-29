# Red-team round 4: adjudication

*2026-09-29. Two independent GPT-6 Pro reviews of Part A v2.2 and its code (`redteam/ROUND4_CONTEXT.md`), called
Reviewer A and Reviewer B below in the order Kevin pasted them. Reviewer B's probe package
(`round4_review_probes.zip`) was read as data and not executed. Method, as in round 3: every witness was first
reproduced with our own probes against the v6 code (`redteam/round4_repro/repro_v6.py`, `repro_v6_analysis.py`,
outputs beside them); then repaired; then the same witnesses were run against the repaired v7 code
(`repro_v7.py`, `repro_v7_output.json`) and kept as regression tests. The v6 code as reviewed is archived in
`sim/archive/v6/` and `analysis/archive/v6/`, extracted from the round-4 context (byte-identical to the reviewer's
extraction). No em dashes.*

## Summary

Both reviewers: **not ready for paid runs.** Both found the decision rules now coherent (the boundary convention,
the per-contrast argument, the C6 conjunction, C8's control set, the qualified labels), recommended keeping all four
of Kevin's working values and the family of eight, and asked for no new cell or control. What they found is in the
plumbing around the rules: crash recovery, run identity from journal to analysis, the analysis's validation of its
inputs, budgets across restarts, the planner's path from pilot to plan, and the evidence kept by the screen and the
diagnostics. Two statistical characterizations were also wrong: C6's "worst-case" power, and the lower-tail report
presented as a safeguard against unseen failures.

- **Every witness reproduced** on our code, exactly as described, before any change (numbers below).
- **Every finding accepted.** None rejected. One citation replaced (the screen's heterogeneity argument cites
  Hoeffding 1956, Theorem 4, checked numerically, instead of Mattner and Tasto, which we could not check).
- **After repair**, every witness behaves correctly on v7, and each is a regression test: 88 (52 simulation, 20 pipeline, 16 analysis) tests, all
  passing. The market did not change: the v7 control rerun matches v6 in all 1,692 cell means (largest
  difference 0), with 0 violations and 0 replay or hash mismatches.
- **One substantive consequence for Kevin.** With the collapse-sensitivity report the reviewers asked for, most
  efficiency-equivalence claims at the planned sizes will be labelled approximate (symmetric 60 runs: 100% labelled approximate; symmetric 120 runs: 100% labelled approximate; symmetric 240 runs: 0% labelled approximate; symmetric 400 runs: 0% labelled approximate; steep 70 runs: 100% labelled approximate; steep 140 runs: 99% labelled approximate; steep 280 runs: 6% labelled approximate; steep 400 runs: 0% labelled approximate). That is the
  honest reading of their M2 and rare-failure findings, not a new defect. Whether to seek protection against unseen
  failure mixtures (thousands of runs per cell) is added to Kevin's decisions.
- **Still open, outside this code:** Jim's metadata channel, backend factory, provider pinning and the Jev prompt
  passing (A12); Kevin's decisions (four margins, the protection question, the roster, allocations and reserve);
  the analysis freeze and the final comparator block, which by design come last.

## Reproduction before repair (v6 code)

| Witness | Reviewer's report | Our reproduction |
|---|---|---|
| Torn final record, then resumption | returned complete; re-read journal incomplete at an old opportunity | returned 587 events; re-read 23 events, incomplete, pending opportunity 21 |
| Unknown attempt, received retry, second stop | 601 requests, 600 calls reported | 563 attempts recorded, 562 reported; the unknown attempt gone from the record |
| Two unknown attempts at one opportunity | 602 attempts, 601 reported, ids [1, 2, 2] | 564 requests, 563 reported, ids [1, 2, 2] |
| Complete journal, result never written | writer raises ReplayMismatch | ReplayMismatch |
| Another model under a done key | skipped, 0 calls, old model kept | complete, 0 calls, old model kept |
| Grid changed on resume | summary grid 1, journal grid 5 | summary grid 1, journal grid 5 |
| Restart without the cap | halted at 10, then 562 calls | halted at 10, then complete with 562 calls |
| Per-trader budget 2, first call fails | live 2 successes, restored 1 | live 2 successes, restored 1 |
| Harness not a git checkout | accepted as None | returned None, accepted |
| Two usable reversed-menu states | interval [1, 1], position effect | 2 usable states: interval [1.0, 1.0], position effect True |
| Transport error in the diagnostic | aborts, rows lost | TimeoutError raised, nothing kept |
| Control runner seed field | development block, no final mode | reads evaluation_seeds (2 references), comparator_seeds_final 0 |
| Analyzer: wrong metadata and violations | accepted | accepted, C1 labels unchanged |
| Analyzer: duplicated comparator records | accepted, n = 2,000 | accepted, n = 2,000 |
| Analyzer: two comparator rows | accepted | accepted, n = 2 |
| Analyzer: two seeds repeated 1,000 times | accepted | accepted |
| Analyzer: confirmatory block = comparator block | accepted | accepted |
| Analyzer: pilot seed reused in another cell | accepted | accepted |
| Fixture: LS-A and LS-B share seeds | yes | yes |
| Planner price units | default range: equivalent; declared range: unresolved | equivalent and unresolved |
| C6 power, n = 113, mean 0.02 | 60.60% scenario; 52.63%; 42.40% | 60.60%; 52.63%; 42.40% |
| Rare failure at 3% | 16.1% of 60-run samples see none; tipping share 2.10%; 7,211 | 16.1% see none; tipping share 2.10%; 7210.4, rounded up to 7,211 |
| Screen cutoff | 6; upper bounds 4.874% and 5.408% | pass chance at an average of 5% is 4.20% for equal probabilities and at most 4.20% in 2,000 heterogeneous patterns tried |

## Findings and dispositions

Reviewer A's findings are A-B1 to A-B3 (blocking) and A-M1 to A-M5 (major); Reviewer B's are B-1 and B-2
(blocking) and B-M1 to B-M4 (major); code-review and closure items follow. Where the two found the same defect it is
one row.

| Finding | Disposition | Repair | Verified by |
|---|---|---|---|
| **A-B2, B-1. Recovery is not correct after every stop**: a torn final record stays in the file and new records follow it; a complete journal whose result was never written cannot be finalized; unknown attempts are matched by opportunity, not by attempt, so a later reply or a second stop loses them. | Accepted | `ac_sim`: every request carries a run-unique request id and every receipt names it; the reader matches them and keeps every request without a receipt as an attempt of unknown outcome, however many stops; before appending, a torn final record is cut at the last complete record and the cut bytes kept beside the journal (`.torn-k`); a malformed record anywhere else stops the run as corrupt; the reader checks that the records agree (consecutive events, unique ids, receipts that name requests, committed attempts equal to requests); `finalize_journal` re-reads a complete journal from disk and replays it without the model, and the recorded calls must equal the journal's requests; the writer publishes every result that way, atomically, one file per run. | `test_torn_record_is_cut_and_the_resumed_journal_rereads_complete`, `test_a_malformed_interior_record_is_refused`, `test_an_unknown_attempt_survives_a_second_stop_after_its_retry_was_received`, `test_two_unknown_attempts_at_one_opportunity_are_both_kept`, `test_a_complete_journal_is_finalized_by_replay_without_the_model`, `test_a_complete_journal_without_a_result_is_published_by_replay`; the reviewer's critical check (resume, close, reopen, replay) is in each. |
| **A-B1, B-2. Run identity is not enforced from journal to export to analysis**: the writer labels a result from the caller's arguments, skips a done key under another model, and the analyzer trusts cell labels. | Accepted | A run manifest (model profile, cell, phase, seed, world, arm, tier, menu, cap, grid, periods, code) in the journal's start event; the writer compares the request with it before starting, skipping or resuming, and stops on any difference; the published result takes its identity from the journal; one run directory per model. The analyzer checks every run against the registered cell manifest, execution status, replay and measure domains (efficiency may be negative only in LS-U). | `test_run_cell_refuses_another_model_or_run_under_a_recorded_key`, `test_analyze_model_refuses_mislabelled_or_invalid_runs`. |
| **A-B3, B-2. The analyzer does not enforce the registered sample**: two comparator rows or two repeated seeds pass; seed overlaps between cells, phases and blocks pass; C7 resamples independently while the fixture shares seeds; a shortfall analyzes whichever runs finished. | Accepted | The plan lists every cell's exact seeds; the analyzer refuses a plan whose seeds repeat across cells or phases or fall in the comparator, development or tuning blocks; each comparator cell must be exactly the declared block, each seed once, with no violation; no seed is shared between LS-A and LS-B, so C7's independent resampling matches the design; rows are sorted by seed. A planned cell with missing runs is not analysed confirmatorily: its contrasts are "not completed" and its runs descriptive. | `test_analyze_model_refuses_partial_duplicated_or_invalid_comparators`, `test_analyze_model_refuses_overlapping_seed_blocks`, `test_an_incomplete_cell_is_not_analysed_confirmatorily`, `test_row_order_does_not_change_the_analysis`. |
| **A-M1, B-M2. Budgets depend on how the process was restarted**: the run cap is not persisted; the harness charges successes, restoration charged every attempt. | Accepted | The cap is recorded when the run starts; a restart that omits it keeps it; a different cap needs a reason, recorded as an amendment before any call. A per-trader budget is the harness's own unit (successful mediated calls), and a restored client is charged in that unit; paid runs set none. The accounting separates attempts, successes, denials before the provider, provider or transport errors, and unknown outcomes. A model-level call ceiling, recorded and amendable only with a reason, is checked before every run starts or resumes. | `test_the_call_cap_is_recorded_and_kept_unless_amended_with_a_reason`, `test_run_cell_keeps_the_recorded_cap_unless_amended_with_a_reason`, `test_per_trader_budget_is_the_same_live_and_restored`, `test_the_model_call_ceiling_stops_before_asking`. |
| **A-M2, B rare failure. The lower-tail report does not protect the conformity claim**; replace "no procedure can see" with (1 - p)^n; qualify the 7,211 figure. | Accepted | Every claim that unseen collapsed runs could reverse (efficiency equivalent or materially higher, C7 either way, C8) is reported with its tipping share p* and (1 - p*)^n, and labelled approximate when that probability is at least 5%. The text now states the sampling fact, the 2.1% tipping share, and that 7,211 is one Hoeffding half-width calculation, not a necessary size or a power calculation. The protection question is added to Kevin's decisions. | `test_collapse_sensitivity`, `test_analyze_model_end_to_end`; `results/collapse_illustration_v7.json`. |
| **A-M3, B-M1. The planner is not the stated pilot-based design**: the price contrasts get the efficiency range; the rescaling makes impossible outcomes; scan settings differ from the analysis; participation is ignored; no pilot-to-plan path. | Accepted | Every contrast now requires its declared range (a missing range is an error) and an observation outside it is an error, never clipped. Planning populations are feasible: the comparator's runs located and scaled on the logit scale of the range to the planning mean and spread. Price contrasts include the trading share. The scan's first adequate size is rechecked at the analysis settings (9,999 resamples, the analysis seed) with its Monte Carlo error. `plan_model` validates the pilot, takes separate LS-A and LS-B spreads, uses the 80% upper confidence limit of the pilot spread (never below the comparator's), handles unassessable price contrasts and unattainable targets, applies the cap rule, lists exact seeds and records the identities of every input; it never overwrites. | `test_the_range_is_required_and_never_clipped`, `test_plan_model_freezes_a_plan_the_analysis_accepts`; `results/planning_v7.json`. |
| **A-M4, B-M3. C6's all-or-nothing power is not a worst case.** | Accepted | Renamed everywhere: power under one specified stress scenario, with both counterexamples stated; attainment sizing and the exemption from the 80% target kept. | `test_c6_attainment_and_the_all_or_nothing_scenario_is_not_a_worst_case`. |
| **A-M5, B-M4. The screen and the diagnostics lose evidence**; two usable diagnostic states give certainty; transport errors abort; pilot order not enforced. | Accepted | A durable call record (`calllog.py`) for both, bound to the model and the item set: every call's request and receipt; a stop keeps the record and a restart asks only what is unanswered. The diagnostic keeps each call's reply, parsed choice and disposition; requires LS-B pilot streams and sorts them by seed; needs 10 usable states per half; decides with the exact sign test on discordant states (valid because the descending draw is exchangeable with the second ascending one when there is no position effect) and reports an interval valid for any distribution on [-1, 1]. | `test_screen_halt_keeps_the_record_and_resumes_only_unfinished_prompts`, `test_reversed_menu_two_usable_states_are_not_enough`, `test_reversed_menu_transport_failure_keeps_the_record_and_resumes`, `test_reversed_menu_refuses_streams_that_are_not_ls_b_pilot_runs`. |
| **Code review (A, B): `_harness_head` accepts a missing checkout.** | Accepted | Paid runs and the final comparator block call `require_verified_harness`; a fixture run must say so, is labelled, and the analysis refuses it. | `test_paid_runs_require_a_verified_harness_checkout`, `test_paid_runs_need_a_verified_harness_and_fixture_runs_are_labelled`. |
| **Code review (A, B): no final-comparator mode.** | Accepted | `run_controls.py --final`: the final block's seeds, separate outputs, a verified harness, and the analysis freeze marker (`freeze_analysis.py`) whose hash must equal the current analysis code; never overwrites. | `test_final_comparator_mode_needs_the_freeze_and_never_overwrites`. |
| **Code review (A): the frozen plan does not identify its inputs.** | Accepted | The plan records the analysis code hash and the hashes of the planner, the planning engine, the development controls and the pilot runs, and its own hash. | `test_plan_model_freezes_a_plan_the_analysis_accepts`. |
| **Code review (A, B): runtime and budget provenance not in the journal.** | Accepted | A limits record and a session record (runtime) at the start, a session record at every resumption, amendment records. | `test_torn_record_is_cut_and_the_resumed_journal_rereads_complete` (sessions). |
| **Code review (A): analysis row order.** | Accepted | Rows sorted by seed before resampling. | `test_row_order_does_not_change_the_analysis`. |
| **Code review (A, B): stale configuration references.** | Accepted | A5 names `experiment1_v7.json`; the simulation configuration names `analysis_v3.json`. | Part A v2.3. |
| **B calibration settings: 9,999, 1,999 and 999 resamples; C5 and C8 at the defaults; changing seeds; "1,000" against 500 planning replications.** | Accepted | Settings stated per component; the boundary scenarios rerun at the analysis's own settings (`production_check.py`): 12 boundary scenarios, 2,000 replications each at 9,999 resamples and the fixed seed; the largest false-claim rate is 0.80% (C4 price error, gap +2, upper bound 1.21%); above 0.625%: C1 efficiency, gap +0.02 0.65%; C2 price error, gap +2 0.65%; C4 price error, gap +2 0.80%; C5 price error, gap 0 0.80%; the stale "1,000 times" removed. | `results/production_check_v7.json`. |
| **B population transformations can leave the outcome range.** | Accepted | Feasible populations in the calibration and the planner; the calibration rerun on them: 34 boundary and beyond-boundary error cases (rare-failure cases aside); the largest false-claim rate is 0.80% (C7 two LLM cells, gap +0.02, 120 runs); above the 0.625% target: C1 symmetric efficiency, gap +0.02 at 120 runs, 0.65%; C1 symmetric efficiency, gap +0.02 at 240 runs, 0.75%; C1 symmetric efficiency, gap -0.02 at 60 runs, 0.75%; C1 symmetric efficiency, gap -0.02 at 120 runs, 0.65%; C3 steep efficiency, gap -0.02 at 60 runs, 0.75%; C2 symmetric price error, gap +2, 15% of runs without trades at 60 runs, 0.68%; C4 steep price error, gap +2 at 60 runs, 0.70%; C5 lopsided price error, gap 0 at 60 runs, 0.65%; C5 lopsided price error, gap 0 at 120 runs, 0.68%; C7 two LLM cells, gap +0.02 at 60 runs, 0.65%; C7 two LLM cells, gap +0.02 at 120 runs, 0.80%; the 3% rare-failure case still gives 16.4% at 60 runs, 2.2% at 120 runs, 0.1% at 240 runs. | `results/calibration_v7.json`. |
| **B screen: describe the target as the average probability over the fixed panel; scope.** | Accepted | A8 now says so, with Hoeffding 1956 Theorem 4 as the argument (checked numerically, marked [verify]) and the scope limit in A8 and A11. | Reproduction row above. |
| **A readiness, B affordability: Part C must price retries and the protocol ceiling.** | Accepted | Parts B to D v0.2: a declared retry allowance, and the protocol ceiling counted over every pilot, diagnostic and confirmatory run at 3,000 calls (2,319,390 calls at the larger sizes; the reviewer's 2.16 to 2.32 million plus the screen and reversed-menu calls). | `spec/EXPERIMENT_1_SPEC_PARTS_B_C_D.md`. |
| **A12 metadata (#13), actual model access (A preflight).** | Accepted; open outside this code | A12 now lists the backend's effective settings, the metadata channel (provider and version included), provider pinning, sampling settings, and the Jev prompt passing. Jim's items. | Part A v2.3, A12. |

## The round-3 closure items both reviewers left open

| Round-3 item | Round-4 status | Now |
|---|---|---|
| 9 Call totals after replay and resumption | Open (repeated stops lose attempts) | Closed in code: matching by request id; totals equal the journal's requests after any sequence of stops (A-B2). |
| 11 Recovery is not durable | Open | Closed in code (A-B2). |
| 12 Identity not bound to the run | Open | Closed in code (A-B1). |
| 13 Jev metadata cannot reach the record | Closed only on paper | Still open outside this code: Jim's metadata channel (A12). |
| 14 Budgets reset on resumption | Open | Closed in code (A-M1). |
| 16 C6 power | "Worst case" false | Closed: relabelled (A-M4). |
| 18 Planner and model-level driver | Open | Closed in code: `plan_model` and the enforcing driver (A-M3, A-B3). |
| 20 Code identity | Open in part | Closed: verified checkout required for paid runs. |
| 23 Screen and diagnostic drivers | Open in part | Closed in code (A-M5). |
| 24 Clean holdout | Closed only on paper | Closed in code: the final-comparator mode; the block itself is generated after the freeze, by design. |
| 32 Study-wide budget | Closed only on paper | Parts B to D v0.2 price it; the model call ceiling enforces each model's allocation. The allocations are Kevin's. |

## Found by us

From drafting Parts B to D (`redteam/ROUND4_SELF_FOUND.md`) and from the repairs:

1. The planner text said both samples are drawn "1,000 times"; the planner used 500. Fixed (A6 now takes the
   figure from the planning file).
2. The planner's bootstrap used 999 resamples, undisclosed. Now stated, and rechecked at 9,999.
3. Three OpenAI candidates accept no temperature, and Jev takes no sampling settings: A5 and A12 now say so.
4. Jim's node Jev backend cuts the prompt at 4,000 characters; his Python backend repeats it. A12 item 5; both
   parsers read our option lists exactly on 22,898 recorded prompts.
5. OpenRouter can serve an open-weights model from different upstream providers; none is pinned today. A12 item 3
   and a drift rule in Part B, now enforced: the writer stops when the reply metadata show a different provider or
   model version within a run or from the model's first runs, and the analysis refuses to pool runs served
   differently (`test_provider_drift_stops_the_writer`).
6. With the collapse-sensitivity report, efficiency-equivalence claims at the planned sizes are mostly labelled
   approximate (symmetric 60 runs: 100% labelled approximate; symmetric 120 runs: 100% labelled approximate; symmetric 240 runs: 0% labelled approximate; symmetric 400 runs: 0% labelled approximate; steep 70 runs: 100% labelled approximate; steep 140 runs: 99% labelled approximate; steep 280 runs: 6% labelled approximate; steep 400 runs: 0% labelled approximate): stated in A10 and put to Kevin.
7. Parts B to D v0.1 counted its "ceiling" over confirmatory runs only; v0.2 counts every run, as Reviewer B did.
8. Two more interruption boundaries of the same kind the reviewers probed: a stop while a run's first records were
   being written (before any model call) left a journal that could never resume, and a stop while the screen's
   header was being written left a record that could never reopen. The writer now sets such a journal aside (nothing
   was asked) and starts afresh; the call log cuts a torn header and starts afresh
   (`test_a_journal_stopped_before_its_first_call_is_set_aside_and_restarted`,
   `test_a_screen_record_torn_in_its_header_starts_afresh`).

## Numbers after repair

- **Control rerun (v7)**: 44,000 runs, 0 violations; 132 sampled streams with 0 replay, record-hash or
  fresh-process rerun mismatches; every cell mean equal to v6's.
- **Calibration on feasible populations (v7)**: 34 boundary and beyond-boundary error cases (rare-failure cases aside); the largest false-claim rate is 0.80% (C7 two LLM cells, gap +0.02, 120 runs); above the 0.625% target: C1 symmetric efficiency, gap +0.02 at 120 runs, 0.65%; C1 symmetric efficiency, gap +0.02 at 240 runs, 0.75%; C1 symmetric efficiency, gap -0.02 at 60 runs, 0.75%; C1 symmetric efficiency, gap -0.02 at 120 runs, 0.65%; C3 steep efficiency, gap -0.02 at 60 runs, 0.75%; C2 symmetric price error, gap +2, 15% of runs without trades at 60 runs, 0.68%; C4 steep price error, gap +2 at 60 runs, 0.70%; C5 lopsided price error, gap 0 at 60 runs, 0.65%; C5 lopsided price error, gap 0 at 120 runs, 0.68%; C7 two LLM cells, gap +0.02 at 60 runs, 0.65%; C7 two LLM cells, gap +0.02 at 120 runs, 0.80%; the 3% rare-failure case still gives 16.4% at 60 runs, 2.2% at 120 runs, 0.1% at 240 runs.
- **At the analysis's own settings**: 12 boundary scenarios, 2,000 replications each at 9,999 resamples and the fixed seed; the largest false-claim rate is 0.80% (C4 price error, gap +2, upper bound 1.21%); above 0.625%: C1 efficiency, gap +0.02 0.65%; C2 price error, gap +2 0.65%; C4 price error, gap +2 0.80%; C5 price error, gap 0 0.80%.
- **Illustrative plan (v7)**: contrast sizes at ZI-C's spread C1 60, C2 60, C3 70, C4 60, C5 60, C7 60; at twice it C1 80, C2 60, C3 280, C4 70, C5 60, C7 120 (each rechecked at the analysis settings); C6 attainment 55 at no losses and 113 at 2%.
- **Collapse sensitivity for an LLM cell equal to ZI-C**: symmetric 60 runs: 100% labelled approximate; symmetric 120 runs: 100% labelled approximate; symmetric 240 runs: 0% labelled approximate; symmetric 400 runs: 0% labelled approximate; steep 70 runs: 100% labelled approximate; steep 140 runs: 99% labelled approximate; steep 280 runs: 6% labelled approximate; steep 400 runs: 0% labelled approximate.

## Is a round 5 needed?

By the stopping rule proposed after round 3 (stop when a round has no blocking finding), yes: round 4 had blocking
findings from both reviewers (three from A and two from B, overlapping), all now repaired in code but not yet
reviewed. The repairs are concentrated (recovery, identity,
validation, planning, records), the decision rules did not change, and both reviewers found the statistical
design sound, so a round 5 can be narrow: the repaired code paths and Parts B to D. The packet is ready
(`redteam/ROUND5_PROMPT.md`, `redteam/ROUND5_CONTEXT.md`).
