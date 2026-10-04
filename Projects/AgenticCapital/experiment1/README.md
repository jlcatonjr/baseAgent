# Experiment 1: zero-intelligence traders versus LLM traders

Specification, simulation and analysis for the first Agentic Capital experiment, for review and approval by
James Caton (harness) and John Schuler (drafting). Written by Claude with Kevin Vallier. No paid model call has
been made; every result here comes from non-LLM control traders.

This is version 12 (2 October 2026): the re-pin to the harness's final tag, `harness-a12-v2` (`c748d41`), with
configuration v12, the control runs rerun, the analysis frozen and the final comparator block generated. Version 11
(30 September) re-pinned to `harness-a12-v1` and carried the repairs from red-team rounds 6 and 7.

- `spec/EXPERIMENT_1_SPEC_PART_A_CONTENT.md`: Part A (content), draft v3.1, with the decisions of 30 September to
  2 October.
- `spec/EXPERIMENT_1_SPEC_PARTS_B_C_D.md`: Parts B to D (procedure, cost, time), draft v0.10, priced from the pinned
  endpoints' frozen snapshots (`results/pricing/snapshots_20260930/`).
  Both are generated from their templates and the result files by `spec/build_v3_1.py` and
  `spec/build_parts_bcd.py`; earlier drafts are in `spec/archive/` (the drafts sent on 29 September are v2.4.1
  and v0.3.1).
- `sim/`: the simulation, which drives the harness's market (`models/zi_traders.py`) unmodified through its own
  period driver; the prompt renderer and golden prompt files; the reliability screen and the diagnostics; the
  control runner; tests. Since K9 step 3 the production layer (the journal, the model clients and the decider, the
  paid-run coordinator `llm_runner.py`, the call record `calllog.py`, the service-identity rule `service.py` and
  the composition of the code identity) is the harness's: `experiments/agenticcapital_production/` in the pinned
  checkout, imported from there.
- `analysis/`: the registered decision procedure, the model-level driver, calibration, planner, freeze, tests.
- `config/experiment1_v12.json`, `config/analysis_v6.json`: the experiment and analysis settings in force since the
  re-pin to `harness-a12-v2` on 2 October (the new profile keys, the temperature-zero robustness cells and their seeds,
  the screen at both temperatures), read by the simulation, the analysis and the planner alike;
  `config/experiment1_v11.json` is kept for the record.
- `results/`: the 44,000 zero-cost control runs (summary `controls_v12.json`, every run's record in
  `controls_v12_runs.jsonl.gz`, and `regression_v11_v12.json`, which compares every cell mean with version 11),
  full event streams for three seeds per cell (`events_v12/`), the final comparator block (`final/`, generated after
  the analysis freeze recorded in `plan/ANALYSIS_FROZEN.json`), and the calibration, planning and
  production-check results the spec cites. No LLM results.
- `redteam/`: the dispositions of red-team rounds 1 to 7.

Kept from version 8: `config/experiment1_v8.json`, `config/analysis_v4.json` and the v8 results
(`controls_v8.json`, `controls_v8_runs.jsonl.gz`, `events_v8/` and the other `_v8` files), because
`experiments/harness/cda_parity_check.py` reads some of them. The v8 code itself is replaced; it remains in commit
`84042e9`.

Running: the code expects the harness checkout at `./baseAgent` (inside this folder) at the commit the
configuration pins (`harness.commit`: `c748d41`, the tag `harness-a12-v2`, Experiment 1's final harness with the sealed
backends, the uniformity manifest, the converged production layer and the robustness entry point), with the pinned
harness files and the production layer unmodified, for example
`git clone https://github.com/jlcatonjr/baseAgent.git baseAgent && git -C baseAgent checkout --detach harness-a12-v2`.
Python 3.9 or later with scipy. Tests: `python3 sim/test_ac_sim.py`, `python3 sim/test_pipeline.py`,
`python3 analysis/test_analysis.py` (167 in all: 57, 77 and 33; v3.1 added 1 analysis test for the fail-closed argmax check and updated three pipeline tests for v12 as the active configuration; v3.0 added 5 analysis tests for the robustness labels and the argmax check; K12 added 16 production tests to `test_pipeline.py`,
K13 eight more and one to `test_analysis.py`). `analysis/dryrun.py`,
`analysis/bootstrap_calibration.py` and `analysis/stats_checks.py` are development scripts whose earlier-version
inputs are not all included.
