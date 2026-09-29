# Experiment 1: zero-intelligence traders versus LLM traders

Specification, simulation and analysis for the first Agentic Capital experiment, for review and approval by
James Caton (harness) and John Schuler (drafting). Written by Claude with Kevin Vallier. No paid model call has
been made; every result here comes from non-LLM control traders.

- `spec/EXPERIMENT_1_SPEC_PART_A_CONTENT.md`: Part A (content), draft v2.4.1.
- `spec/EXPERIMENT_1_SPEC_PARTS_B_C_D.md`: Parts B to D (procedure, cost, time), draft v0.3.1.
  Both are generated from their templates and the result files by `spec/build_parts_bcd.py` and
  `spec/build_v2_4.py`; earlier drafts are in `spec/archive/`.
- `sim/`: the simulation, which drives the harness's market (`models/zi_traders.py`) unmodified through its own
  period driver; the prompt renderer and golden prompt files; the LLM adapter, journal, paid-run coordinator,
  reliability screen, diagnostics and call record; the control runner; tests.
- `analysis/`: the registered decision procedure, the model-level driver, calibration, planner, freeze, tests.
- `config/experiment1_v8.json`, `config/analysis_v4.json`: the experiment and analysis settings.
- `results/`: the 44,000 zero-cost control runs (summary, and every run's record in `controls_v8_runs.jsonl.gz`),
  full event streams for three seeds per cell (`events_v8/`), and the calibration, planning and production-check
  results the spec cites. No LLM results.
- `redteam/`: the dispositions of red-team rounds 1 to 5.

Running: the code expects the harness checkout at `./baseAgent` (inside this folder) at commit `7cc1600`, with the
pinned harness files unmodified, for example
`git clone https://github.com/jlcatonjr/baseAgent.git baseAgent && git -C baseAgent checkout 7cc1600`.
Python 3.9 or later with scipy. Tests: `python3 sim/test_ac_sim.py`, `python3 sim/test_pipeline.py`,
`python3 analysis/test_analysis.py` (103 in all). `analysis/dryrun.py`, `analysis/bootstrap_calibration.py` and
`analysis/stats_checks.py` are development scripts whose earlier-version inputs are not all included.
