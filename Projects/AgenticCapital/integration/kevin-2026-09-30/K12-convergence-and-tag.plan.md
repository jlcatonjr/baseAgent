# K12: Production-layer convergence, T=0 screening, and the harness-a12-v2 tag

- **Parent:** `00-metaplan.md` · **Date:** 2026-10-01 · **Status:** IN PROGRESS. Steps 2 to 5 are implemented on the
  branch `ac-k12-converge` (not merged, not pushed); the layers and the decisions for Kevin are in
  `K12-revision-breadcrumbs.md`. Step 6 onwards are pending.
- **Source:** Kevin's letter (30 September, evening): T=0 additions agreed, gemma agreed, interim pin approved,
  spec v2.9/v0.8 to come. Jim (2026-10-01): screen at both temperatures (R25); proceed.

## Steps

| Step | Agent | Action | Outputs | Depends on |
|---|---|---|---|---|
| 1 | orchestrator | Record R25–R27; update the breadcrumbs (re-pin approved); this plan | K11 §6, breadcrumbs, K12 | — |
| 2 | primary-producer (isolated worktree, branch `ac-k12-converge`) | K9 step 4 convergence, one mechanism per commit, Kevin's 136 tests green after each (seam map §4 a–g): (a) sealed backends replace `MediatedClient`/`client_for`/`backend_for`; (b) `assert_session` in the coordinator and each worker's `one()`; (c) `params_digest` in `approve_plan` and `MODEL_STATE.execution`; (d) `check_receipt` for the drift reader; (e) the conformance gate in `_authorize`/`run_screen_for_model`; (f) `endpoint_tariff`/`usage_invalid` in settlement; (g) reconcile the redaction test (the backend now redacts) | commits | 1 |
| 3 | same | Threading fixes before parallel runs (seam map risk 5): `_BUILD_LOCK` monkeypatching, the per-thread `ValidatedTransport` verdict, the global `_SECRETS`, the per-process `fcntl` lock, one simulation per process; tests under real worker threads | commits | 2 |
| 4 | same | Finish the seam (within approved K-a): `Run` receives a `Decider` instead of building it; `screen`/`diagnostics` stop importing `calllog`. Science-side commits labelled, with breadcrumbs | commits | 2 |
| 5 | same | R25: screening at both temperatures. The screen entry point runs per (model, condition), with T=0 using the manifest's t0 entry (haiku via R20); the pilot/confirmatory preconditions require a passed screen for every condition the run uses. Kevin's spec rule (v2.9) is authoritative for the thresholds; until it arrives, use the existing threshold per condition, flagged for alignment | commits, tests | 2 |
| 6 | `@security`, `@adversarial`, `@code-hygiene` | Merge reviews; fix blockers | findings | 2–5 |
| 7 | orchestrator | Merge `--no-ff` with breadcrumbs, push (Jim's standing direction) | merge | 6 |
| 8 | orchestrator | Prepare K5: re-pin manifest draft (sha256 of every pinned file and snapshot, gemma included), final drift check; **tag only after** Kevin's v2.9/v0.8 arrives and is reviewed | `harness-a12-v2-repin.md` draft | 7, Kevin's spec |
| 9 | orchestrator | Short reply to Kevin for Jim to send: screening at both temperatures chosen; convergence underway; the tag follows his v2.9 | message draft | 1 |
| 10 | work-summarizer, `@conflict-auditor` | Daily summary; close-out consistency pass | summary | 7 |

**Optional (not started):** a gpt-4o-mini latency measurement for D1 (a few calls, own clearance); housekeeping
of the merged K9 worktree and branches once the harness lock clears.

## Merge-review round 1 (2026-10-01)

- **Gates on the branch** (`ac-k12-converge`, pin `b4ff86f`):
  - Kevin's suites 57/61/26, checked independently by the orchestrator;
  - root suite: 18 known failures only;
  - compatibility check: PASS;
  - controls: cell-mean difference 0.0.
- **Reviews:**
  - `@code-hygiene`: PASS-with-findings, none blocking.
  - `@security`: CONDITIONAL PASS. Conditions: no squash or rebase, so the pin stays reachable; scan the diff, which
    gave 3 medium findings, all false positives (the commit hash, a placeholder in an error message).
  - `@adversarial`: **BLOCKING #1.** The session assertion and the gate fail open for production factories passed to
    `run_cell`, `run_interleaved` or `Coordinator.run`; confirmatory results reached that way skip the digest check.
    Sent back for a fix, together with the non-blocking items.
- **R28 (Jim, 2026-10-01): claude-haiku-4.5's Bedrock tariff.** Kevin's spending recipe refuses it (cache-write
  1.25/M above the 1.00/M input price, an unknown cache-write-1h component, a web-search price). Jim chose
  **"unreachable by seal + guard"**. The cache-write and web-search components are unreachable because the sealed
  request carries no cache markers and no tools or plugins; this is checked against the actual sealed settings. The
  reservation stays at the input price. A settlement guard halts the model on any receipt reporting cache or
  web-search usage, or a cost above its reservation. This is a production-layer change to Kevin's spending rule, for
  Kevin's approval.
