# Red-team round 7: adjudication

**Reviews:** two independent GPT-6 Pro reviews of the combined system (simulation v10 on the harness tag
`harness-a12-v1`), received 30 September 2026 and pasted into this session by Kevin: review A (its package
`ROUND7_REVIEW_PROBES.zip`) and review B (`ROUND7_REVIEW_EVIDENCE.zip`). Neither package was executed; the reviewers'
probes were not run. Every finding was reproduced with our own witness script, `redteam/round7_repro/repro.py`, on
the v10 code (`repro_v10_output.json`) and rerun after the repairs on the v11 code (`repro_v11_output.json`).

**Verdicts of the reviews:** both "not ready for the first paid study call". Review A: the biggest remaining risk
is provenance across resumption and cohort changes. Review B: misattribution of the experimental condition, above
all an injected continuation keeping a non-fixture label and a new cohort proceeding under a plan not bound to its
own pilot. Both found the design sound and asked for no change to the margins, the eight contrasts, the decision
rules or the fixed-roster scope.

**Disposition:** every finding accepted and repaired, except where the defect is in the harness author's code
(noted for Jim, and closed at our boundary). Simulation v11, configuration `config/experiment1_v11.json`, analysis
settings `config/analysis_v6.json` (decision procedure unchanged), spec Part A v2.7 and Parts B to D v0.6. Tests:
136 (57 simulation, 53 pipeline, 26 analysis), all passing. Control runs rerun for v11: 44,000 runs, 0 violations, 0 replay or hash mismatches in the 132 sampled streams, all 1,692 cell means identical to v10.

## Findings

The two reviews overlap; each row gives both labels (A: review A, B: review B). Fourteen distinct findings.

| # | Finding (severity) | Reproduced on v10 | Repair (v11) | On v11 |
|---|---|---|---|---|
| 1 | A R7.1, B R1. An injected client can continue a production journal; the run publishes as `fixture: false` and passes the analysis validator (blocking) | Yes: a production run halted by its transport was finished by an injected factory and published as a production run | `Coordinator.run_task`: a journal can be continued or published only by a client of its own recorded status; the same rule already held for saved results, and now holds for a complete journal's publication | Refused (IdentityConflict), nothing asked or recorded; test `test_a_production_journal_is_continued_only_by_a_production_client` |
| 2 | A R7.2, B R2 (handles). A call-record handle survives a resolution: it returned a saved reply and made a new call, written into the archived file, whose service became the new cohort's baseline (blocking) | Yes: reply `0` after the resolution, cohort 2 baseline `v2`, two receipts in `cohort1/` | Every handle is bound to the cohort it was opened in: a call record raises `StaleHandle` before any saved reply or request; the gate refuses a request from any earlier-cohort handle; a receipt from one never sets the baseline; a new cohort is refused while a run is admitted or a standalone call is outstanding | `StaleHandle`; test `test_handles_are_bound_to_their_cohort_and_a_new_cohort_waits_for_work_in_flight` |
| 3 | A R7.2, B R2 (collection). Authorization checked before the directory lock: a resolution between the check and the lock let a pilot run start in a cohort with no screen (blocking) | Yes: pilot requests in cohort 2 with no passed screen there | Every production entry point (screen, pilot, confirmatory runs, plan approval, diagnostics, extensions) opens the coordinator first and makes all its checks under the directory lock, which it holds for the work | A resolution attempted during the pilot is refused (`DirectoryBusy`); test `test_entry_points_check_under_the_directory_lock` |
| 4 | B R2 (saved results). The completed-result fast path compared the manifest, not the cohort: a cohort-1 result restored into the directory counted as a completed cohort-2 run (major) | Covered by the cohort rule of row 2 | `run_task` refuses a published result of another cohort | Refused; test `test_saved_results_are_bound_to_their_cohort_and_accounting_runs_without_an_allocation` |
| 5 | A R7.3, B R3. A production screen needs no allocation (240 calls, $0 recorded); snapshot prices unvalidated: a missing price read as 0, a NaN or negative price accepted (blocking) | Yes: NaN and missing prices accepted; a NaN recipe ran 562 calls under a $0.0001 allocation | Production work refuses to start without a finite, positive allocation and the derived recipe in force; `validate_pricing` (finite, nonnegative rates; whole-number limits); `pricing_for` reads the snapshot's prices itself: both must be stated and finite and nonnegative, every other tariff component must be bounded by the recipe (cache and reasoning prices no higher than the charged one; per-request, image, search and audio prices 0; a discount in [0, 1)) or the snapshot is refused; the decisions-only model's output price must be 0; with a recipe and no allocation (a test) accounting stays on | Refused before any call; tests `test_production_needs_a_finite_allocation_and_validated_prices`, `test_every_tariff_component_is_bounded_by_the_recipe` |
| 6 | A R7.4, B R2 (plan). The plan has no cohort: an old plan could be re-approved for a new cohort and authorize confirmatory runs with no new pilot; the pilot validator accepted a pilot mixing two cohorts and two model versions (major) | Yes: the mixed pilot accepted | The plan names its cohort and, in production, its screen record and execution identity; `validate_pilot` requires one cohort and one service identity across the pilot, and the expected service; `approve_plan` (under the lock) requires the plan's cohort, simulation identity, screen record and execution identity to be the current ones and every pilot run it cites (cell, seed, trace hash) to be this cohort's published pilot run, and validates a production pilot again; the approval records the screen record and execution identity, and the confirmatory runs recheck both | Refused; tests `test_a_plan_is_approved_only_for_its_cohort_s_pilot`, `test_the_planner_refuses_a_pilot_across_cohorts_or_versions` |
| 7 | A R7.5, B R3. The reconstruction: a receipt with its cost deleted counted as $0; an old receipt rewritten at a later, lower price was accepted (any recipe could match); the recipe in force could differ from the recorded execution identity (major) | Yes, all three | Every recipe change is a numbered revision; every priced request records the revision in force; each receipt is settled and recomputed under its request's revision only; a priced receipt without its cost, source or reservation stops the reconciliation (`LedgerMismatch`); pricing cannot be added to a directory with unpriced calls; under the lock the recipe in force must equal the execution identity's | All three refused; test `test_every_request_carries_its_pricing_revision_and_the_ledger_is_recomputed_under_it` |
| 8 | A R7.6, B R4. The screen's pass decision was trusted: a failed screen with only its result file edited authorized the model (major) | Yes | `verify_screen`: the result is a checked summary of its record: the record's hash, header kind, code identity, cohort and frozen panel are checked, every reply is re-classified and the count, cutoff and decision recomputed, whenever the result is used | Refused; test `test_the_screen_result_is_recomputed_from_its_record` |
| 9 | A R7.7, B R5. Service consistency is not service validity: empty strings counted as reports; an unexpected first service became the baseline; a run with no identity evidence passed the analysis (major) | Yes: blank strings and an unexpected first pair accepted | A value counts only as a non-empty string; the execution identity records the expected service (the provider named for the pinned endpoint in the snapshot, and the model slug, exactly or with a dated version suffix, `-YYYYMMDD` or `-YYYY-MM-DD`, or an alias declared in the configuration), checked from the first receipt; each run counts its successful receipts and those without both fields; the analysis requires identity evidence per run and both fields on every successful call of the decisions-only model, and the expected service | Refused (live and in the analysis); tests `test_identity_values_must_be_valid_and_the_expected_service`, `test_identity_evidence_and_the_expected_service_are_required` |
| 10 | A R7.8, B R8. Secret redaction missed metadata dictionary keys (minor) | Yes: the key reached the journal as a probability-map key | Keys are redacted too, with collision suffixes and the redaction marker; decisions-model probabilities keyed outside the offered options are refused at the transport (row 13) | Key absent; test `test_invalid_raw_usage_and_secrets_in_keys_are_caught` |
| 11 | A N7.1, B O1. The mandatory finer-grid diagnostic (and any extension) in the model directory stops the production analysis (major) | Yes: `unknown cell or phase` | `analyze_directory` partitions the directory: core runs are analysed; diagnostic and extension runs are validated against their own cells, phases and seed blocks (the temperature-zero cell as the plan's model at temperature 0) and reported beside the family (the finer-grid agreement, descriptive extension summaries); any other run stops the analysis | Analysed, family unchanged; test `test_diagnostic_and_extension_runs_are_validated_and_reported_beside_the_family` |
| 12 | A N7.2, B O2. A code correction cannot get a new execution identity through the documented path (major) | Yes: refused after the resolution | A new cohort (after a halt, or `new_cohort` for a code correction, with its reason) withdraws the execution identities, kept in the resolution record; the new cohort records its own | Recorded; test `test_handles_are_bound_to_their_cohort_and_a_new_cohort_waits_for_work_in_flight` |
| 13 | A N7.3, B R6. Invalid raw usage disappears before our validator: a fractional or Boolean token count is dropped by the harness's parser, a NaN cost becomes an ordinary retry (minor in A, major in B) | Yes: `prompt_tokens: 1.5` dropped, settled at the reservation without a halt | A validating transport reads each successful raw response before the harness parses it: a usage that is not an object, a token count that is not a whole number, a cost that is not a finite, nonnegative number, or decisions-model probabilities outside the offered options become an error receipt of kind `invalid-usage` (settled at the reservation) and halt the directory, priced or not; the prose now says the whole-number rule is for token counts | Halted; test `test_invalid_raw_usage_and_secrets_in_keys_are_caught` |
| 14 | B R7. The mandatory diagnostics and the extensions had no protected production entry point (major) | Yes (by inspection: `diagnostics.run_reversed_menu` takes any client and an optional gate; `run_cell` checks no screen) | `run_finer_grid`, `run_reversed_menu_for_model` and `run_extensions`: authorized like the pilot under the lock, clients built from the frozen profile, declared cells, phases and seeds; the reversed menu takes its states from this cohort's published LS-B pilot journals and keeps a cohort-specific record whose header states its fixture status and cohort; the temperature-zero cell runs under its own recorded extension identity | Test `test_diagnostics_and_extensions_run_only_through_protected_entry_points` |

Also repaired: review B's O3, the planning engine read `controls_v9_runs.jsonl.gz` (now the v11 controls), and both
reviews' textual point, Part B's "Before any paid call" heading, now "Before any study call" with the integration
preflight named. On our own review of the v11 code we found and fixed one further defect: an accounting halt recorded
in an earlier cohort would have halted the directory again each time it was opened, so a resolution could not clear
it; only the current cohort's records can now halt a directory, while the ledger checks still cover every cohort
(test `test_an_accounting_halt_is_resolved_by_a_new_cohort_and_not_raised_again`).

## Round-6 closure (the reviewers' tables)

Both reviews closed F3 (the field-wise service rule), F7 (the frozen profile, at our boundary), N1 (the approved
plan at the analysis entry point) and N3 (the four textual fixes). Review B closed F8; review A left it open for
rows 7 and 12. F5 (screen and diagnostic calls under the ceiling) was closed on the tested paths in review A and open
in review B for the missing protected diagnostic path (row 14). Open in both, and now repaired: F1 (rows 1 and 8),
F2 (rows 2 to 4), F4 (rows 5 and 7), F6 (row 9), N2 (row 10).

## What the reviews found sound

The original round-6 crash witness is closed; the field-wise service comparison; the wrong-model refusal; fresh
scripted runs recorded as fixtures and a fixture finished by a production client staying a fixture; partial usage
keeping its reservation and negative costs refused; the standalone ceiling counting each attempt once with admitted
market runs; an interrupted archive move losing no accounting; the decisions-only model's two-copy reservation
(17,280 and 14 rendered request cases, all inside the allowance); the market checks and the inference limitations.

## For Jim (the harness)

1. `augment/backends/openrouter.py`, `endpoint_prices` reads an absent price as 0 and accepts a negative or
   non-finite one. We no longer call it: `pricing_for` reads the snapshot's prices and validates every tariff
   component. A fail-closed version at the source would protect other callers.
2. The parsers (`ChatBackend._parse`, `JevBackend._parse`) drop a present but invalid usage field silently (`_put`
   omits it), so a caller cannot tell an invalid report from a missing one. We read the raw response in a wrapping
   transport before the parser; a typed invalid-usage marker in `meta` would close it at the source.
3. `JevBackend._parse` copies the returned probability map without checking its keys against the criteria sent.
4. Still open from round 6: `_Base` stores `dict(profile)`, a shallow copy.
5. The expected service is the snapshot's `provider_name` for the pinned endpoint and the model slug. Each model's
   bounded preflight should confirm the exact provider and model strings the API reports; a different form is
   declared as an alias in the configuration before the freeze.

## Readiness (both reviews' lists, merged)

Done in v11: the repairs above, with a regression test for each. Still before the first study call: a further
red-team round on v11 (round 8); Kevin's and Jim's decisions (the roster, reasoning settings, allocations and
reserve, parallelism, the instruction sentence, item 7 adopted or deferred); every endpoint snapshot the campaign
needs, then a bounded, separately budgeted integration preflight per model (prices, reported identity strings,
usage fields, long prompts, limits); the final harness pin, with the controls and tests rerun; approval of Parts A
to D; the analysis freeze and the final comparator block; then, per model, a directory with its allocation and
recipe, and screen, pilot, plan, approval and collection through the protected entry points.
