# Experiment 1: zero-intelligence traders versus LLM traders

> **Current state (2 November 2026).** The description below runs to version 15 (6 October, extended 8 October). Since then the T5-1
> runs have used configurations v16 to v20 (`config/`), each model under its own hash-pinned baseAgent 0.2 release,
> environment and approval file (`plan/T5-1-APPROVED*.json`). The latest pin is v0.2.9, in `config/experiment1_v22.json`, for `gpt-6-luna` only.
> Which configuration and pin each model ran under is in its row of `results/t51/README.md` (that file's header
> table still shows v16 only). To add a model (Opus, Haiku, GPT
> Luna or another), start with `../integration/kevin-new-models-2026-11-02/README.md`.

Specification, simulation and analysis for the first Agentic Capital experiment, for review and approval by
James Caton (harness) and John Schuler (drafting). Written by Claude with Kevin Vallier. The only study calls so far
are the reliability screens of 2 October (`results/screens_20261002/`), the check screens of 5 October at
`harness-a12-v3` (`results/screens_20261005_v3/`) and the screens of 6 October at `harness-a12-v4`
(`results/screens_20261006_v4/`), all void at the later re-pins, and the screens of 6 October at `harness-a12-v5`
(`results/screens_20261006_v5/`), the record for the current pin, which every roster model passed; every other result
here comes from non-LLM control traders.

This is version 15 (6 October 2026): the re-pin to `harness-a12-v5` (`281a8de`), which moves the open-weights models
from DeepInfra (gemma-3-27b to Parasail's fp8 endpoint, llama-3.3-70b-instruct to AkashML's fp8 endpoint) and marks
qwen3-30b-a3b-instruct-2507 excluded after it left the roster; with configuration v15, the control runs rerun with every
cell mean unchanged, the analysis frozen again (the v14 freeze is archived in `plan/archive/` with its reason) and the
final comparator block regenerated. On 8 October the spec moved to Part A v3.5 and Parts B to D v0.14, with no change to
the configuration, the harness pin, the simulation or the frozen analysis: they record the screens at `harness-a12-v5`,
AkashML's report under the 5% rule with Cloudflare's fp8 endpoint agreed as llama-3.3-70b-instruct's fallback, Jim's
setting for runs in parallel, and Kevin's decision that the pilot goes ahead alongside John's review.
Version 14 (5 October) re-pinned to `harness-a12-v4` (`f3e034f`), which extends R28 to the audio,
image and audio-cache prices a text-only sealed request cannot trigger, so that gemini-2.5-flash-lite's pricing recipe
builds, and checks every roster and reserve model's recipe in the preflight, offline; with configuration v14, the
control runs rerun with every cell mean unchanged, the analysis frozen again (the v13 freeze is archived in
`plan/archive/` with its reason) and the final comparator block regenerated. Version 13 (5 October) re-pinned to
`harness-a12-v3` (`8778721`) for the roster of 2 October, with configuration v13 (the new roster's snapshots, one seed rule for every chat model, the absent-sampler rule and
gemini's two recorded deviations, the reasoning-breach halt with the fixture cohorts marked and checked, and the screen
failure labels), the control runs rerun with every cell mean unchanged, the analysis frozen again (the v12 freeze is
archived in `plan/archive/` with its reason) and the final comparator block regenerated. Version 12 (2 October)
re-pinned to `harness-a12-v2`; version 11 (30 September) re-pinned to `harness-a12-v1` and carried the repairs from
red-team rounds 6 and 7.

- `spec/EXPERIMENT_1_SPEC_PART_A_CONTENT.md`: Part A (content), draft v3.5, with the decisions of 30 September to
  8 October and, at its head, what changed from v3.4.
- `spec/EXPERIMENT_1_SPEC_PARTS_B_C_D.md`: Parts B to D (procedure, cost, time), draft v0.14, priced from the pinned
  endpoints' frozen snapshots at `harness-a12-v5` (`results/pricing/snapshots_20261006/`).
  Both are generated from their templates and the result files by `spec/build_v3_5.py` and
  `spec/build_parts_bcd.py`; earlier drafts are in `spec/archive/` (the drafts sent on 29 September are v2.4.1
  and v0.3.1).
- `sim/`: the simulation, which drives the harness's market (`models/zi_traders.py`) unmodified through its own
  period driver; the prompt renderer and golden prompt files; the reliability screen and the diagnostics; the
  control runner; tests. Since K9 step 3 the production layer (the journal, the model clients and the decider, the
  paid-run coordinator `llm_runner.py`, the call record `calllog.py`, the service-identity rule `service.py` and
  the composition of the code identity) is the harness's: `experiments/agenticcapital_production/` in the pinned
  checkout, imported from there.
- `analysis/`: the registered decision procedure, the model-level driver, calibration, planner, freeze, tests.
- `config/experiment1_v15.json`, `config/analysis_v6.json`: the experiment and analysis settings in force since the
  re-pin to `harness-a12-v5` on 6 October, read by the simulation, the analysis and the planner alike;
  `config/experiment1_v14.json`, `config/experiment1_v13.json`, `config/experiment1_v12.json` and
  `config/experiment1_v11.json` are kept for the record.
- `results/`: the 44,000 zero-cost control runs (summary `controls_v15.json`, every run's record in
  `controls_v15_runs.jsonl.gz`, and `regression_v14_v15.json`, which compares every cell mean with version 14),
  full event streams for three seeds per cell (`events_v15/`), the final comparator block (`final/`, the `_v15` files
  generated after the analysis freeze recorded in `plan/ANALYSIS_FROZEN.json`), the calibration, planning and
  production-check results the spec cites, and the screens of 2, 5 and 6 October (`screens_20261002/`,
  `screens_20261005_v3/` and `screens_20261006_v4/`), usable-reply counts only. No trading results of any LLM.
- `redteam/`: the dispositions of red-team rounds 1 to 7.

Kept from version 8: `config/experiment1_v8.json`, `config/analysis_v4.json` and the v8 results
(`controls_v8.json`, `controls_v8_runs.jsonl.gz`, `events_v8/` and the other `_v8` files), because
`experiments/harness/cda_parity_check.py` reads some of them. The v8 code itself is replaced; it remains in commit
`84042e9`.

Running: the code expects the harness checkout at `./baseAgent` (inside this folder) at the commit the
configuration pins (`harness.commit`: `281a8de`, the tag `harness-a12-v5`, with the sealed backends and the roster's
snapshots, gemma-3-27b at Parasail and llama-3.3-70b-instruct at AkashML, the uniformity manifest, the converged
production layer with R28's modality extension, the reasoning check and the robustness entry point), with the pinned
harness files and the production layer unmodified, for example
`git clone https://github.com/jlcatonjr/baseAgent.git baseAgent && git -C baseAgent checkout --detach harness-a12-v5`.
Python 3.9 or later with scipy. Tests: `python3 sim/test_ac_sim.py`, `python3 sim/test_pipeline.py`,
`python3 analysis/test_analysis.py` (169 in all: 57, 79 and 33; v14 adds Jim's pipeline test of the R28 modality
extension; v13 marked the fixture cohorts in the pipeline tests,
added 1 pipeline test for the reasoning check on a marked fixture cohort and updated the K13 count; v3.1 added 1 analysis test for the fail-closed argmax check and updated three pipeline tests for v12 as the active configuration; v3.0 added 5 analysis tests for the robustness labels and the argmax check; K12 added 16 production tests to `test_pipeline.py`,
K13 eight more and one to `test_analysis.py`). `analysis/dryrun.py`,
`analysis/bootstrap_calibration.py` and `analysis/stats_checks.py` are development scripts whose earlier-version
inputs are not all included.
