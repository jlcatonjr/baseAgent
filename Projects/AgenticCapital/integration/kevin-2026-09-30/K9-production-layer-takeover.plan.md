# K9: Take over Experiment 1's production layer, then converge it with the harness

- **Parent:** `00-metaplan.md` · **Branch:** `ac-k9-production` · **Status:** DRAFT v1 (2026-09-30), current
  through K6-decisions R20. Steps 1–2 done (v11 `251b39c` merged as-is into local `main` at `7a22221`, not
  pushed; the seam in `K9-production-science-seam.md`, `fec381c`). Step 3 waits on Kevin's approval of the seam
  items K-a to K-e (asked in the K8a memo)
- **Source:** Kevin's second letter (2026-09-30), option 1, selected by Jim (K6-decisions §4, R7): "Take over our
  production layer and maintain it as part of the harness." Kevin keeps the science side: the market worlds,
  the prompts, the per-period checks that mirror the Lean theorems, and the pre-registered analysis. Kevin's
  136 tests (v11) serve as acceptance tests. Red-team round 8 is on hold (Kevin's letter).
- **This decision is provisional**, subject to Kevin's approval or edit (K8a and K8 memos).

## 1. What "the production layer" is (to be confirmed on v11)

On `main` (v8), the production code sits in `Projects/AgenticCapital/experiment1/sim/`:
- `llm_runner.py`: the coordinator, the directory lock, admission against the call ceiling, dollar reservation
  and settlement, the provider-drift halt, `MODEL_STATE.json`, and the pilot, screen and confirmatory entry
  points.
- `calllog.py`: the durable call log and the code identity.
- Parts of `ac_sim.py`: `MediatedClient`, the journal, `finalize_journal`, `replay_run`, `Coordinator.settle`
  and `after_receipt` hooks.
- Possibly parts of `screen.py` and `run_controls.py`.

The science side (market worlds, prompts, per-period checks, analysis) stays Kevin's. The exact split, including
the seam inside `ac_sim.py`, is step 2's output, and Kevin approves it.

## 2. Principles

- **Move first, then converge.** v11 comes in as-is, with its 136 tests passing, before any change. Every later
  convergence step must keep all 136 green. Nothing the reviewers caught is lost.
- **One owner for uniformity.** Once the layer is ours, the K1 mechanisms are enforced inside it, not offered:
  - `assert_session` in the coordinator and every worker;
  - `params_digest` bound into the run manifest, the plan approval and `MODEL_STATE.json`;
  - `check_receipt` in the drift check;
  - the conformance table (K2) as a precondition of every screen.
- **Kevin's science stays Kevin's.** No edits to the market, the prompts, the checks or the analysis, except
  mechanical import-path edits that Kevin approves (step 3). The production layer's interface to them is agreed
  with Kevin.
- **Science choices inside the production layer.** Screen admission, call ceilings, the pilot/confirmatory entry
  points, the model roster, `temperature` and `max_tokens` are pre-registered science choices. Any value this
  plan sets or carries for them is labelled a **provisional science decision that Kevin reviews**.
- **Re-pin and `CODE_ID` discipline.** Moving files changes Kevin's `CODE_ID`, the pinned hashes and the import
  paths. `CODE_ID` must cover the new harness package. Each convergence commit (step 4) also changes `CODE_ID`.
  So "Kevin re-freezes once, before any screen" holds only if step 4 lands before the K5 tag. Otherwise a second
  re-freeze is declared, to Kevin, in advance.

## 3. Steps

| Step | Agent | Action | Outputs | Depends on |
|---|---|---|---|---|
| 1 | orchestrator | Kevin pushes v11 as a branch (round 8 is on hold); done: `251b39c`, merged into local `main` at `7a22221`, not pushed (it goes up with the K8a memo, R10). Intake on the security terms carried over from the superseded K7 plan: security scan, then an as-is merge, then the 136 tests in a clean, keyless, offline worktree. If Kevin confirms the echoed key was real, scan v11 and Kevin's records for it here (K3) | v11 on `main`; intake record | Kevin's push |
| 2 | primary-producer (read-only analysis) | Map production vs science in v11, file by file and function by function, including the seam inside `ac_sim.py`. Propose the interface (e.g. production calls `world.step(client)`, science never touches the journal or the coordinator) | `K9-production-science-seam.md` → Kevin approves or edits | 1 |
| 3 | primary-producer | Move the production layer into the harness tree, e.g. `experiments/production/` (package name to be agreed), with **no behaviour change**. Kevin's science imports it. The 136 tests pass unchanged, or with mechanical import-path edits only, each approved by Kevin | package, test run record | 2 (Kevin's OK on the seam, K-a to K-e), K5 sequencing |
| 4 | primary-producer | Converge, one mechanism per commit, keeping all 136 tests green: (a) the backends → `harness-a12-v2` sealed backends; (b) `assert_session` in the coordinator and workers; (c) `params_digest` into the manifest, plan approval and `MODEL_STATE.json`; (d) the drift reader → `check_receipt`; (e) conformance table (K2) as a screen precondition (only the gate; screen admission, call ceilings, the pilot/confirmatory entry points, the model roster, `temperature` and `max_tokens` stay pre-registered science choices, and any value we set is a provisional science decision that Kevin reviews); (f) cost settlement → `endpoint_tariff()` and `usage_invalid` (replacing Kevin's raw-response read); (g) where the harness already has an equivalent (CapabilityManager budgets, battery receipts), unify only if the tests stay green, else keep Kevin's | commits + tests for each | 3, K1, K3 |
| 5 | `@security` | Review the coordinator's key handling, spend enforcement and `MODEL_STATE.json` sanitization (the latent absolute path flagged at P1) | log row | 4 |
| 6 | `@code-hygiene`, `@adversarial`, `@conflict-auditor` | Merge-ready review; check that every red-team finding from rounds 1–7 still has a test | findings | 5 |
| 7 | orchestrator | Hand back to Kevin: the new import path, the re-freeze procedure, and what changed (a list of convergence commits) | handback note in the K8 memo or a follow-up | 6 |

## 4. Acceptance

- All 136 of Kevin's tests pass after the move, and after every convergence commit.
- The control runs reproduce identically: Kevin's 44,000-run cell means are unchanged, where the control path
  is touched at all.
- Paid entry points refuse to start unless the conformance table passes for the model and `assert_session`
  passes in every worker.
- Kevin approves the seam (step 2) and the final interface.

## 5. Risks

- **The seam inside `ac_sim.py`.** If production and science are tightly interleaved, step 3 may need Kevin to
  refactor their side first. Step 2 finds out before anything moves.
- **Maintenance load on Jim.** This is accepted by R7. Convergence (step 4) reduces it over time, because two
  stacks become one.
- **Timing against K5.** If the move (step 3) or any convergence commit (step 4) lands after Kevin re-pins to
  `harness-a12-v2`, Kevin re-freezes twice. The preferred order is steps 3–4 before the K5 tag, in the same
  release. Otherwise the second re-freeze is declared (§2).
