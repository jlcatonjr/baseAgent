# K13 step 2: breadcrumbs for Kevin's revisions (the robustness entry point, R34)

- **Date:** 2026-10-01 · **Branch:** `ac-k13-robustness` (from `main` at `add5a0a`; not merged, not pushed).
- **Plan:** `K13-spec-v2-9-and-tag.plan.md`, step 2 (decisions R29 to R34).
- **Why this file exists:** each layer is its own commit. Commits that touch Kevin's files are labelled "(science-side,
  within approved K-a)" or "(FOR KEVIN'S APPROVAL)", so each layer can be reverted or amended alone.
- **Interim pin (FOR KEVIN'S APPROVAL; interim, until `harness-a12-v2`):** the commit immediately before this branch's
  LAST commit. That last commit is the re-pin; it names the pin's SHA in its message and in `experiment1_v11.json`.
  The pin supersedes `4112786` (K12, re-pin `29f7003`). `experiment1_v12.json`'s `harness.commit` is untouched; it
  changes at the real tag (K13 step 5).

## The layers

| Commit | What | Touches Kevin's files? |
|---|---|---|
| `a227ea3` | **R34 in the production layer** (`llm_runner.py`): `run_robustness`, `T0_CELLS`, phase `robustness`, `robustness_complete`, `robustness_reserve_usd`/`plan_reserve_usd`, the reserve check in `approve_plan`; `EXTENSION_CELLS` loses LS-B-t0 | no |
| `40444d7` | claude-haiku-4.5's core manifest profile states `"temperature": null`. Both digests unchanged; `check_manifest` ok (12 entries) under the unchanged policy pin | no (harness manifest) |
| `9ff92f3` | The analysis reads phase `robustness` for the temperature-zero cells, takes their profile from the t0 screen's record, and lists them apart from the extensions | **yes:** `analysis/analyze.py`, `analysis/test_analysis.py` |
| `cefd0f4` | Test maintenance for R34 (three tests) and six new K13 tests | **yes:** `sim/test_pipeline.py` |
| this file | Breadcrumbs | no |
| last commit | **FOR KEVIN'S APPROVAL:** re-pin `experiment1_v11.json` (`harness.commit`/`tag`), the test literal and the README to the commit before it | **yes:** config v11, test literal, README |

## The design

1. **The robustness entry point.** `run_robustness(profile, out_dir, cells=T0_CELLS, offline_factory=None, workers=1,
   **coord)`.
   - `profile` is the model's core profile, which names the directory. The runs use its temperature-zero profile: the
     manifest's t0 entry (for haiku, the R20 carve-out).
   - It runs LS-B-t0, LT-B-t0 and LL-B-t0 under phase `robustness`, 60 runs each. The seeds are read from the
     configuration: `seed_blocks.extensions` gives 630001, 650001 and 660001; `seed_blocks.temperature_zero.runs`
     gives 60 (v11, which has no such block, falls back to `extensions.runs`).
   - It runs only after the passed temperature-zero screen of this cohort, and the passed core screen (A8: a model
     that fails at temperature 1 is excluded).
   - In production, each cell also needs the t0 manifest entry, the t0 session admitted by the conformance gate, and
     the t0 execution identity recorded at the t0 screen. This is the existing `_authorize`; no new gate was needed.
   - A cell the configuration does not declare is refused before anything runs. **v11 declares only LS-B-t0**, so
     under v11 only that cell can run; v12 declares all three.
   - Jev is refused with `NoTemperatureZeroVariant` ("no T=0 variant", R32), a subclass of `NonConforming`.
2. **Extensions.** `EXTENSION_CELLS` is now LS-B-cap, LL-B-cap and LL-A. `run_extensions` authorizes the core
   condition only, so a failed or absent t0 screen never blocks it.
3. **Labels and records.** The phase (`robustness` against `extension`) is in every run's manifest, result record and
   key (`<cell>_robustness_<seed>`), and in `MODEL_STATE.parallel_runs`. The cohort is recorded as before. The state
   key `extension_execution` keeps its historical name; it holds the t0 identity.
4. **Completeness.** `robustness_complete(out_dir, profile, fixture=False)` reports, per model directory:
   - `complete` or `incomplete`, with each cell's completed runs (published, phase `robustness`, declared seeds, this
     cohort, the t0 profile, no violation) against the 60 required;
   - `not checked at T=0` when the t0 screen failed, with that screen's unusable count, the prompts and the cutoff
     (R31). This wording is kept apart from C6/C7's "no temperature-zero cell";
   - `T=0 screen not run`;
   - `no T=0 variant` for Jev.
5. **The plan reserve, in the production layer.** The planner is unchanged.
   - `robustness_reserve_usd(cost_per_run)` prices the three cells at 60 runs each, at the pilot's cost per run of the
     core cell of the same world (LS-B, LT-B, LL-B).
   - `plan_reserve_usd(out_dir, profile, cost_per_run, diagnostics_usd)` gives the value to pass as
     `planner.plan_model(..., diagnostics_usd=...)`: the diagnostics' reserve plus, if the t0 screen passed, the T=0
     cost. A failed screen reserves nothing; that money stays unallocated (R31).
   - `approve_plan` refuses a plan whose `budget.diagnostics_usd` falls short of the T=0 cost once the t0 screen
     passed, and records the reserve in the approval.
   - In production, `approve_plan` also requires a chat model's t0 screen to have been made before approval, so the
     reserve is fixed first (R31).
   - `diagnostics_usd` remains the planner's single reserve field. The check only verifies that it covers the T=0
     part; the diagnostics' own part is the operator's.
6. **Analysis readability (science-side, minimal).** `analyze.py`:
   - maps the temperature-zero cells to phase `robustness`;
   - checks a robustness run against the t0 profile recorded at the t0 screen (`MODEL_STATE.extension_execution.profile`),
     because haiku's t0 profile is not its core profile at temperature 0;
   - adds `side_runs.robustness` (runs found per cell).

   **A10's temperature-zero classification and labels are not implemented**; they are yours. The analysis code hash
   changes, so the analysis is re-frozen at the re-pin.

## For Kevin's decision

1. **The interim re-pin** (the branch's last commit).
2. **The spec's wording.** B2 item 6 says the t0 cells run "through `llm_runner.run_extensions`, whose list of cells
   gains LT-B-t0 and LL-B-t0". R34 replaces that with `llm_runner.run_robustness`, phase `robustness`; the spec
   templates (`v2_9_template.md` line 1081, `parts_bcd_template.md` line 136) were not edited.
3. **The analysis change** (`9ff92f3`): the phase mapping, the t0 profile from the t0 screen's record, and the
   `robustness` listing.
4. **Test maintenance** (`cefd0f4`). Three existing tests now reach the t0 cell through `run_robustness`. One refusal
   changed type: a core-profile fixture client for a t0 cell raises `IdentityConflict`, where it raised `ValueError`.

## Gates (at the pin)

Recorded in the re-pin commit message and the K13 hand-off.
