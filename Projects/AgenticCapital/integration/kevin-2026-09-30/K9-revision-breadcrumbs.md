# K9 production move: breadcrumbs for Kevin's revisions

> **Update 2026-10-01:** Kevin **approved** the interim re-pin (`561dbae` → `35af68a`, tag `ac-k9-test-pin`) in their letter of 30 September (evening); see `K11-review-for-jim.md` §6, R27. Nothing needs reverting. This file stays as the record of the layers.

- **Date:** 2026-09-30 · **Why this file exists:** Jim merged the production-layer move (K9 step 3) into `main`
  **before** Kevin approved its interim re-pin: "Merge to main now. Leave behind layered commit, breadcrumbs, etc. to
  facilitate any revisions from Kevin." Every change that touches Kevin's files is in its own commit, and the branch
  was merged with `--no-ff`, so each layer can be reverted or amended on its own.
- **Tags (pushed):**
  - `ac-k9-pre-move` is `main` just before the merge (`ae38ecd`). `git diff ac-k9-pre-move main` shows the whole
    move.
  - `ac-k9-test-pin` is the interim harness pin (`35af68a`) that Kevin's config now names.

## The layers, from harness-only to Kevin-touching

| Commit | What | Touches Kevin's files? | Kevin may… |
|---|---|---|---|
| `b65712e` | First interim pin: harness-a12-v1 (`06fdbc7`) plus the production package | no (a harness side commit) | ignore it; superseded by `35af68a` |
| `35af68a` | **Current interim pin:** harness-a12-v1 plus the production package with the merge-review fixes | no | pin to it, or wait for `harness-a12-v2` (K5) |
| `2bd85c5` | The move: `sim/llm_runner.py`, `calllog.py` and `service.py` moved (`git mv`) into `experiments/agenticcapital_production/`; the journal, decider and identity code taken out of `sim/ac_sim.py`; **K-a**, **K-b**, **K-c** | yes: `sim/ac_sim.py`, `screen.py` and `diagnostics.py` (imports), within the approved K-a..K-c | ask for changes to the decider interface or to the identity composition |
| `70f6e60` | **K-d**, **K-e**: the analysis follows the moved `service.py` and resolves the plan relative to the model directory | yes: `analysis/analyze.py` (small), within the approved K-d/K-e | edit how the analysis locates the plan |
| `4362004` | Import-path edits in Kevin's tests and in the A12 compatibility check (e.g. `S.Journal` → `J.Journal`); **no assertion changed** | yes: `sim/test_ac_sim.py`, `sim/test_pipeline.py`, `analysis/test_analysis.py` (imports only) | revert only together with `2bd85c5` |
| `f14f878`, `3e6961e`, `b6fa824` | Merge-review fixes in the production package: plan paths (refuse absolute, `..` or symlink-out on new approvals; legacy absolute only by flag or sha match), recursive identity listing, robust binding, fail-closed handle kinds; root tests | no (harness-owned) | — |
| `a536366` | Mechanical science-side edits: `ac_sim` renames `P` to `PRODUCTION`, removes the unused `self.client`, uses `PENDING_KEYS`, and binds after composing; `analyze.py` routes through `plans.resolve_plan_path`; a stale comment in `test_analysis.py` | yes (mechanical; import, comment and dead code) | revert with `git revert a536366` if unwanted; `f14f878`'s readers then need the old join |
| `f3754f5` | **FOR KEVIN'S APPROVAL:** first re-pin (config `harness.commit`/`tag`, the pin literal in `test_ac_sim.py`, README) to `b65712e` | **yes:** config, test literal, README | superseded by `561dbae` |
| `561dbae` | **FOR KEVIN'S APPROVAL, current:** re-pin to `35af68a` (config `experiment1_v11.json` `harness.commit`/`tag`, `test_ac_sim.py`'s pin literal, README clone line) | **yes:** config, test literal, README | approve; or change the pin; or `git revert 561dbae f3754f5` to return the config to `06fdbc7`, in which case the tests no longer find the production package in the nested clone, so the move needs the pin |

## What is deliberately provisional

- **The config version is still v11** (`experiment1_v11.json`, `RESULT_VERSION='v11'`), although the shape of
  `CODE_ID` changed: `service.py` moved from the sim modules into the production files. The planned v12 (new profile
  keys) and the single re-pin to `harness-a12-v2` come at K5. This interim pin only lets the tests run.
- **Kevin's spec text still names `harness-a12-v1`/`06fdbc7` and the `sim/` paths.** It is Kevin's to update at
  v12. Known stale mentions: Part A lines 56, 73, 294, 354, 379; Parts B–D line 134; `v2_8_template.md` (the same
  lines); `analysis_v6.json`'s description text; `redteam/*/repro.py` (do not run); `cda_parity_check`.
- **The seam is only partly done** (code-hygiene finding). `Run` still builds its own `Decider` from `client`,
  `journal`, `gate` and so on, rather than receiving one. `screen.py` and `diagnostics.py` still import `calllog`,
  and `run_screen`/`run_reversed_menu` stay science-side. Finishing this belongs to K9 step 4, with Kevin's agreement.
- **One test waits for K9 step 4:** against `main`'s newer backend,
  `test_the_key_is_redacted_from_reply_metadata` expects the coordinator to mark `"redacted": true`. The backend now
  redacts the key itself, so the coordinator never has to. This is why the interim pin is harness-a12-v1 plus the
  package, not `main`.

## Verification at the merge

- Kevin's suites at the interim pin `35af68a`: 57/57, 53/53 and 26/26. Run keyless, under `unshare -rn`, with a real
  nested clone; checked twice, independently.
- Root `pytest`: only the 18 known failures (`test_serve` 9, `test_gateway` 3, `test_llm_choice` 3,
  `test_composition_e2e`, `test_no_closed_residual`, `test_schelling_llm`).
- `experiments/harness/a12_compat_check.py`: PASS.
- The 44,000 control runs, rerun against the published records: cell-mean difference 0.0. Four runs differ in the
  last digit of `rms_err`/`rmsd_band`, and the old code (`ae38ecd`) differs identically on this machine, so the
  difference is floating-point rounding between machines, not the move.
- `@security` PASS for the move and for the delta; `@code-hygiene` PASS-with-findings; the `@adversarial` blockers
  (plan paths; the re-pin being Kevin's) are addressed by `f14f878` and by this file.
