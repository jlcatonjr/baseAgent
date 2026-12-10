# Red-team round 5: adjudication

*2026-09-29. Two independent GPT-6 Pro reviews of Part A v2.3, Parts B to D v0.2 and their code
(`redteam/ROUND5_CONTEXT.md`), called Reviewer A and Reviewer B in the order Kevin pasted them. Reviewer A's probe
package (`round5_review_probes.zip`) was read as data and not executed. Method as before: every witness reproduced
with our own probes on the v7 code (`redteam/round5_repro/repro_v7.py`, output beside it), repaired, and rerun on the
v8 code (`repro_v8.py`, `repro_v8_output.json`), each kept as a regression test. The v7 code as reviewed is archived
in `sim/archive/v7/` and `analysis/archive/v7/`. No em dashes.*

## Summary

Both reviewers: **not ready for paid calls**; both again found the design sound (the margins, the eight contrasts,
the decision rules, the five core cells, the controls) and recommended keeping all of it, and both recommended the
working choice for the fifth decision: an explicitly approximate study with a separate sensitivity statement. Every
round-4 interruption repair was confirmed. What they found is the next layer of the production path:

- a published "replayed" result was not reconciled with the raw requests and receipts it rests on;
- the analysis enforced whatever plan it was given, not the frozen, approved plan of the frozen configuration, and
  the analysis identity left out the experiment configuration it reads;
- the model call ceiling could be overspent by runs in parallel, and a call ceiling is not a dollar limit;
- a valid pilot with one collapsed run crashed the planner; pilots were validated more weakly than final runs;
- a provider change was caught only after the run, and a restart skipped past it;
- a saved screen or diagnostic answer was not bound to its prompt, and duplicate receipts were accepted;
- the sensitivity report's wording overstated it, and Parts B to D had stale text, unenforced gates, optimistic
  low-reasoning costs and a serial runner behind parallel timings.

**Every witness reproduced** on the v7 code (below). **Every finding accepted**; none rejected. After repair every
witness behaves correctly on v8: 103 (55 simulation, 28 pipeline, 20 analysis) tests, all passing. The market did not change: the v8 control rerun
matches v7 in all 1,692 cell means (largest difference 0), with 0 violations and 0 replay or
hash mismatches. The decision procedure did not change either, so the round-4 calibration, production check,
planning and collapse figures stand.

## Reproduction before repair (v7 code)

| Witness | Reviewers' report | Our reproduction |
|---|---|---|
| Receipt text changed, receipt deleted, request prompt and trader changed, success replaced by an error | all accepted, same event hash, 562 successes | 4 of 4 accepted with the same event hash; accounting 562 successes |
| Two receipts' request ids swapped (Reviewer B) | accepted | accepted, same event hash |
| Two concurrent runs, caps 100, ceiling 150 | 200 attempts | 200 attempts, statuses ['halted', 'halted'] |
| Provider version changes during a run | caught after 562 calls; restart skips the drifted run and runs on | stopped after 562 calls; restart complete with 562 more calls |
| Call log: same item, another prompt; a duplicate receipt | old reply returned; second receipt replaces the first | other prompt answered '2' with 1 call; after a duplicate receipt the reply is '7' |
| Arbitrary plan hash | accepted | accepted |
| Plan changed to a two-run comparator | accepted, n = 2 | accepted, n = 2 |
| Development block as the comparator | accepted | accepted |
| Steep cell shrunk from 400 to 60 | accepted as complete | accepted |
| Runs of two simulation identities | pooled | pooled |
| Experiment configuration in the analysis hash | absent | absent |
| A cell with no runs | missing from the incomplete-cell report | missing |
| Pilot of another world, arm, cap, grid and periods | accepted | accepted |
| Pilot with one collapsed run | ValueError in the root solver | ValueError |
| Feasible mean 0.952, SD 0.20 from a 0.90 to 0.999 base | bracket failure | ValueError |
| Temperature-zero cell with temperature 1 | accepted | accepted |
| Fixture flag | taken from the caller at publication | from the caller |

## Findings and dispositions

| Finding | Disposition | Repair | Verified by |
|---|---|---|---|
| **A-B1, B-B1. Finalization does not reconcile committed decisions with the raw calls** (and the related call-log binding). | Accepted | `journal_state` now reconciles every committed decision with its raw records before resume or finalization: its requests, in journal order, must be exactly its attempts followed by its successful call; each request carries the opportunity's context and prompt hash and lies between the previous commitment and this one; each failed attempt equals its error receipt; an unknown attempt has no receipt; the successful receipt's reply and metadata equal the event's and precede the commitment; every receipt follows its request; every prompt hash has its text once, matching. The call accounting is derived from the raw records and must equal the events' projection. Since equality is checked, the reply replayed is the reply received. | `test_finalization_reconciles_every_committed_decision_with_its_raw_calls` (eight mutations, including both reviewers' five), `repro_v8_output.json`. |
| **A-B2, B-B3. The call ceiling can be overspent in parallel; the index uses a fixed temporary name; the runner is serial.** | Accepted | A coordinator (`llm_runner.Coordinator`): one process per model directory, holding an exclusive lock on it; worker threads run the runs; admission reserves each run's remaining cap against the ceiling atomically, released at the run's end; publication and the index rebuild happen under the lock with unique temporary files; one owner per run. Serial is `workers = 1`; parallel runs record the same markets as serial ones. | `test_parallel_runs_cannot_overspend_the_call_ceiling_and_one_process_owns_the_directory`, `test_parallel_and_serial_runs_record_the_same_markets`. |
| **A (costs), B (C4). A call ceiling is not a dollar limit; screen, diagnostics and set-aside runs were not counted; phases were not reconciled.** | Accepted | A spending ledger in the coordinator: before every request it reserves a conservative cost (UTF-8 bytes times the copies the backend sends, plus an overhead, as input tokens; the profile's maximum output tokens) and refuses the request if spending would exceed the allocation; each receipt settles at the reported cost or tokens, or keeps the reservation; every request and receipt records the amounts, and the ledger is rebuilt from every call record in the directory (market journals, the screen, the diagnostic, set-aside runs). The planner's confirmatory budget is the whole-campaign allocation less spending so far and less the reserve for the mandatory diagnostics. | `test_the_dollar_allocation_is_enforced_per_request_and_rebuilt_from_the_records`, `test_plan_model_freezes_a_plan_the_analysis_accepts` (the reviewer's $300 example is refused). |
| **A-M1, B-B2. The analysis enforces a supplied plan, not the frozen approved one; the analysis identity omits the configuration; the plan accepts a caller's analysis hash; the writer takes seeds separately; runs of different identities are pooled.** | Accepted | `verify_plan`: the plan's own hash; the approved hash recorded for the model; the analysis code equal to the current code and to the freeze marker; the constants equal to the frozen configuration (comparator block and 1,000 runs, periods, reserved blocks, pilot seeds, each cell's seeds as the first n of its block, n between 60 and 400). The analysis identity now includes `experiment1_v8.json`. `plan_model` requires the freeze marker and records the simulation identity; runs and comparators must carry it. `run_confirmatory` takes its seeds and per-run cap only from the approved, verified plan. | `test_the_plan_must_be_the_frozen_approved_plan_of_the_frozen_configuration`, `test_production_entry_points_require_a_passed_screen_and_an_approved_plan`. |
| **A-M1, B-M1. Pilot validation is weaker than final-run validation.** | Accepted | One validator (`analyze.check_run`) for pilot and confirmatory runs: manifest, execution, simulation identity, provider drift, finite, in-domain and consistent measures, seeds. | `test_the_planner_refuses_invalid_pilots_and_survives_impossible_ones`. |
| **A-M2, B-M1. A valid pilot with a collapsed run crashes the planner; the intercept bracket fails for feasible moments; the 80% limit is normal-theory.** | Accepted | The population builder checks moment compatibility first (on [0, 1] no spread above the square root of m(1 - m) exists at mean m) and raises a declared `PlanningInfeasible`; solver brackets expand; a solver failure raises `PlanningNumerical`. `plan_model` records either as the contrast's disposition, claims no power, and gives its cells 400; the observed spread is never shrunk. The limit is named a normal-theory planning inflation rule. | `test_the_planner_refuses_invalid_pilots_and_survives_impossible_ones`, `repro_v8_output.json` (the reviewer's 0.90 to 0.999 case solves: mean 0.952, SD 0.200). |
| **A-M3, B-M2. Provider drift is caught after the run, and a restart skips past it.** | Accepted | The coordinator checks every receipt's provider and version; a change halts the directory at that receipt (kept) and persists the halt; every start, skip or resume refuses until a resolution with its reason is recorded. The later cohort is descriptive unless a new prospective plan governs it; the plan is never shrunk to fit. | `test_provider_drift_halts_at_the_changed_receipt_and_the_halt_persists`. |
| **B-M3 (and A-B1's related defect). The call log is not bound to its inputs; duplicate receipts are accepted; the diagnostic header names only state ids; its client is not tied to the pilot's model.** | Accepted | Each call-log item is bound to its prompt hash (a different prompt, or text not matching its hash, is refused); duplicate, orphan or cross-item receipts are refused; the header includes the code identity of the call log and its caller; the diagnostic header binds each state's content and its three rendered asks, and the client must be the pilot's model. | `test_a_saved_answer_is_bound_to_its_prompt_and_receipts_must_be_unique`, `test_the_diagnostic_requires_the_pilot_model_and_binds_the_state_contents`. |
| **A-M4, B §6. The sensitivity wording overstates it.** | Accepted | Every bootstrap conclusion is approximate, stated for all; p* is described as the point where the current bound's margin is exhausted under a fixed-width mean-shift adjustment; (1 - p*)^n as a sampling probability, not the probability the conclusion is wrong; the qualifier reads "sensitive to the specified unseen-collapse scenario"; the claim that robustness "would need several thousand runs per cell" is removed; pooling is said not to cancel the rare-mixture failure. | Part A v2.4, A10; `analysis_v4.json`. |
| **B code review: fixture status assigned at publication from the caller.** | Accepted | Recorded in the journal's limits record when the run starts (with whether the harness was verified); publication reads it and never upgrades it. | `test_fixture_status_is_recorded_when_the_run_starts`, `test_a_fixture_run_stays_a_fixture_when_published`. |
| **A, B code review: the temperature-zero cell does not enforce its temperature; the directory allows one profile.** | Accepted | The cell's configuration requires temperature 0; the directory's identity is the model without its temperature, so the extension shares the model's directory and budget. | `test_the_temperature_zero_extension_requires_its_temperature`. |
| **A, B code review: a cell with no runs is missing from the incomplete-cell report; measures are not checked for finiteness and consistency; C6's unattainable size; plan and freeze publication.** | Accepted | Zero-run cells are reported with their missing seeds; measures must be finite and consistent; C6's floor when the tolerance is unattainable is stated; plans and the freeze marker are published by linking a synced temporary file, so they appear whole or not at all and are never replaced. | `test_a_cell_with_no_runs_is_reported_as_not_completed`, `test_measures_must_be_finite_and_consistent`. |
| **B code review: the call log's identity hashes only the simulation.** | Accepted | It also hashes `calllog.py` and the calling module (screen or diagnostics). | `test_the_diagnostic_requires_the_pilot_model_and_binds_the_state_contents`. |
| **B: the production entry point does not require a passed screen or a frozen plan.** | Accepted | `run_screen_for_model`, `run_pilot` (needs a passed screen), `approve_plan`, `run_confirmatory` (needs a passed screen and the approved plan); `run_cell` remains the low-level interface. | `test_production_entry_points_require_a_passed_screen_and_an_approved_plan`. |
| **Parts B to D (A, B): stale text (round 4, four decisions, analysis_v2); integration before the preflight and the identity freeze; one frozen execution configuration; diagnostic and extension seeds; a recovery policy for a defect found after collection begins; reasoning settings; the Jev request; chars/4; the ceiling with retries; serial and idealized timing; per-model rows; model identifiers; high-reasoning ceilings.** | Accepted | Parts B to D v0.3 (below). | `spec/EXPERIMENT_1_SPEC_PARTS_B_C_D.md`. |
| **A12 (A, B): real backends, effective settings, metadata, provider pinning, Jev.** | Accepted; open outside this code | Still Jim's items; Part B now puts them first, tested in a bounded preflight before any identity is frozen. | Part A A12, Part B B1. |

## Parts B to D v0.3

- **Procedure.** B1 now needs Kevin's five decisions; Jim's integration comes first, tested in a bounded preflight
  with real calls, and only then are the harness and simulation identities and the analysis frozen (with
  `analysis_v4.json` and the experiment configuration); one frozen execution configuration per model (profile with
  pinned provider and reasoning setting, call ceiling, allocation and pricing rule, parallel runs, identities). B2
  uses the production entry points; the diagnostics are mandatory and reserved before sizing; seeds are declared for
  the finer grid and every extension; a defect found after collection means corrected code, a new comparator block,
  the affected runs made again, and a new approved plan, never pooling across identities. B3's drift rule is the
  coordinator's.
- **Cost.** Each candidate's reasoning setting comes from the catalog (verified in our saved snapshot):
  gpt-5-nano requires reasoning (lowest: minimal); gpt-5-mini requires reasoning (lowest: minimal); gpt-6-luna can switch it off; gemini-3.8-flash requires reasoning (lowest: low); claude-haiku-4.5 can switch it off; deepseek-v4.1-flash can switch it off. The low-end scenario is priced only where reasoning can be switched off; gpt-5-mini and gpt-5-nano
  at their canary usage; Gemini at the 1,005-token scenario only. The Jev request is priced at two and three copies.
  The protocol ceiling is shown with the retry allowance (2,435,360 attempts). C4 is now a spending control over
  the whole campaign, with the confirmatory budget net of spending and the diagnostics reserve. The roster table
  adds totals at the protocol ceiling, where the high-reasoning Gemini and Haiku rows exceed the grant.
- **Time.** The coordinator runs runs in parallel; the table shows one at a time as well as 10 and 50; the figures
  are idealized per-model throughput; Jim's measured latencies are named for his models, and the candidates'
  latencies are measured at the preflight and pilot.

## Is a round 6 needed?

By the stopping rule (stop when a round has no blocking finding), yes: round 5 had blocking findings from both
reviewers, now repaired but not reviewed. But the design has been stable for two rounds, and all four reviewers of
rounds 4 and 5 endorse it. Everything found since round 3 has been in the production code around the design, and
the remaining production item, Jim's real backend and metadata integration, is not written yet. Our recommendation:
send Parts A to D to Jim and John now for approval of the design, the procedure, the cost and the time; and hold a
code-focused round 6 on the production path once Jim's integration exists, so that round reviews the real provider
path too. No money is spent before both. The round-6 packet on the current code is ready if Kevin prefers to run it
now (`redteam/ROUND6_PROMPT.md`, `redteam/ROUND6_CONTEXT.md`).
