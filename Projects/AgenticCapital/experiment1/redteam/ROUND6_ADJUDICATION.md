# Red-team round 6: adjudication

**Review:** one GPT-6 Pro review of the combined system (simulation v9 on the harness tag `harness-a12-v1`), received
29 September 2026 and read in Kevin's ChatGPT thread through the in-app browser. The reviewer's probe package
(`review_probes.py`, `probe_results.json`) was not downloaded or run. Every finding was reproduced with our own
witness script, `redteam/round6_repro/repro.py`, on the v9 code (`repro_v9_output.json`) and rerun after the repairs
on the v10 code (`repro_v10_output.json`).

**Verdict of the review:** not ready for the first paid study call; the biggest risk is provenance (the model
screened, the backend called and the cohort analysed must be the ones the frozen protocol authorizes). The review
found the design sound and asked for no change to the margins, the contrasts or the decision rules.

**Disposition:** every finding accepted and repaired, except where the defect is in the harness author's code
(noted for Jim). Simulation v10, configuration `config/experiment1_v10.json`, analysis settings
`config/analysis_v5.json` (decision procedure unchanged), spec Part A v2.6 and Parts B to D v0.5. Tests: 118
(57 simulation, 40 pipeline, 21 analysis), all passing. Control runs rerun for v10: 44,000 runs, 0 violations, all
1,692 cell means identical to v9.

## Findings

| # | Finding (severity) | Reproduced on v9 | Repair | On v10 |
|---|---|---|---|---|
| F1 | The production screen can certify a model it never screened; the screen ran on an unverified harness; a scripted transport's runs were recorded as production (blocking) | Yes: a client of `different-model` produced a passed screen for `review-model` (`screen_passed` true); the screen ran with `harness_head = None`; scripted-transport runs published with `fixture: false` | Production entry points (`run_screen_for_model`, `run_pilot`, `run_confirmatory`) build their own clients from the frozen profile (`client_for`); an injected client runs only as a fixture, irreversibly (a factory not marked production makes every run a fixture). The production screen requires a verified harness, records the execution identity, and binds SCREEN_RESULT to the model, cohort, simulation identity, prompt panel and the record's hash; `screen_passed` checks all of them and the record's header; a fixture screen authorizes only fixture runs | Wrong-model screen refused (IdentityConflict); unverified production screen refused; scripted-transport runs published as fixtures |
| F2 | A crash between a receipt's durable write and its provider check bypasses the drift check; resolving a halt keeps the old plan and screen (blocking) | Yes: receipts v1, v2 (crash after the write), v1; after reopening, no halt; the resolution kept the approved plan, no cohort | Whenever a directory is opened, the coordinator recomputes the service identity from every record of the current cohort and halts before any work on a conflict; a halted directory returns nothing, not even a saved reply (call log); a resolution starts the next cohort, moves the cohort's records to `cohort<k>/` (kept in the ledger), withdraws the screen and the approved plan; every run records its cohort; a journal from another cohort cannot be resumed | Halt on reopen; the saved v2 reply and the next call both refused; after a resolution the plan is withdrawn and the cohort is 2 |
| F3 | The analysis compared serialized lists of provider/model pairs: it refused a harmless reporting gap and accepted runs that each span two versions (blocking) | Yes (both patterns) | One service-identity rule (`sim/service.py`), shared by the coordinator, the pilot validation (planner, through `check_run`) and the analysis: each field on its own, a missing value is evidence of neither, conflicting reported values refused, per run and across runs; one cohort per analysis | Harmless gap: no conflict; two versions: conflict (`{'model': ['v1', 'v2']}`) |
| F4 | Partial usage released the whole reservation; negative costs were credits; the recipe was not bound to the backend; a tampered settled cost was accepted (blocking) | Yes: completion-only usage settled at $0; a cost of -1 settled as a credit; a 240-call screen passed under a $0.003 allocation with a $0 ledger; a receipt's cost changed to $0 was accepted | A token settlement needs every priced component; an invalid value (negative, not finite, not a whole number) keeps the reservation and halts; a settled cost above its reservation halts; the recipe for a production model is derived from the pinned endpoint's snapshot and the profile (`pricing_for`; two copies of the prompt for the decisions-only model, zero billed output); the ledger is recomputed from the receipts' metadata whenever the directory is opened (LedgerMismatch) | Completion-only: reservation; negative: invalid and halt; the tiny-allocation screen stops at 68 calls; the tampered cost refused |
| F5 | The call ceiling did not apply to the screen or standalone diagnostics (major) | Yes: 240 screen calls under a ceiling of 1 | Standalone calls (screen, diagnostics) are counted against the ceiling one attempt at a time, before the call, with the admitted runs' reserved caps | The screen stops at the ceiling (1 call) |
| F6 | The decisions-only model cannot be provider-pinned (no routing), and returns an argmax, not a sampled draw, contrary to Part A (major) | Yes: no routing field in its request; its choice is the API's | Text: Part A describes the condition as the API's argmax policy (nothing sampled locally) and the profile's provider as the expected service, not a pin. Code: for the unpinned backend every successful reply must report both provider and model, or the directory halts. The model version is the returned model string; the system fingerprint is recorded per run (`fingerprints`) and described, not treated as a version | Unchanged request (the harness author's API); the identity rule enforced (test) |
| F7 | The frozen profile was shallow-copied; reasoning values were not validated (major) | Yes: the backend's exposed profile changed to `high` while the request sent `low`; `effort: NOT_AN_EFFORT, max_tokens: -1` accepted | At our boundary the profile is a deep, JSON-plain copy (`canonical`) in `backend_for`, `client_for` (frozen when the factory is made) and `llm_arm`; reasoning values validated against `llm.reasoning_values` | Caller's change has no effect; invalid values refused. For Jim: `_Base` stores `dict(profile)` (shallow) |
| F8 | The harness check was cached at import; git return codes unchecked; the coordinator was outside the simulation identity; the plan's simulation identity not compared before confirmatory calls (major) | Yes: an edited backend passed `require_verified_harness`; `llm_runner` absent from CODE_ID | `require_verified_harness` re-runs git and recomputes the hashes of the pinned files, the snapshots, the simulation's own modules, the prompts and the configuration; `_harness_head` checks return codes; CODE_ID covers `llm_runner`, `calllog`, `screen`, `diagnostics`, `service` and `run_controls`; the execution identity recorded at the screen is checked before the pilot and the confirmatory runs; the plan's simulation identity must equal the current one before any confirmatory call | Edited backend refused; the coordinator in CODE_ID |
| N1 | Approved-plan verification optional at the analysis entry point (major) | Yes (the test suite's own example) | `analyze_directory` loads the directory's approved plan and cohort; `analyze_model` without the approved hash runs only when labelled exploratory | Tested |
| N2 | A key echoed in a successful response reached the metadata (minor) | Yes: the key in `generation_id` was journaled | Before a receipt is written, every registered key (and `OPENROUTER_API_KEY`) is replaced in its metadata, in place, and the receipt marked `redacted`; a reply text containing a key is refused before it is written | Key absent from the records |
| N3 | Four textual fixes (minor) | Yes | The collapse table's heading; `kevin_decisions_pending` replaced by the decisions made (analysis v5); the frontier model gets a provisional allocation before its screen and pilot, amended after; "no study call has been made" distinguished from the integration preflight's paid calls (about $0.0002) | Done |

## Round-5 closure (the reviewer's table)

Closed per the reviewer: reply reconciliation; market-run ceiling; shared pilot validation; planner dispositions;
call-log binding; the sensitivity wording (heading fixed now); fixture status at publication; the temperature-zero
extension; empty cells and measures; call-log identity. Open per the reviewer and now repaired: campaign dollars
(F4), approved plan at the production boundary (N1, F8), provider change and restart (F2), production entry points
(F1), Parts B to D's execution record (F1, F8), and the A12 exceptions (F6, F7).

## For Jim (the harness)

1. `augment/backends/openrouter.py`, `_Base.__init__` stores `dict(profile)`, and `profile` returns another shallow
   copy, so a nested `reasoning` dict stays shared with the caller; a deep copy there would close it at the source.
   Our boundary now deep-copies before the backend sees the profile.
2. The decisions API has no provider routing; our code requires each reply to report its provider and model.
3. Endpoint snapshots are still needed for every model the campaign will run.

## Readiness (the reviewer's list, updated)

Done in v10: the production boundaries, the drift recovery and cohorts, the analysis identity, the spending
repairs, the execution-identity record. Still before the first paid call: the snapshots; the instruction sentence;
item 7 (a decision to defer is enough); the roster, reasoning settings and initial allocations; a bounded live
preflight per model; the final harness re-pin; the analysis freeze and the final comparator block; then screen,
pilot, plan and collection.
