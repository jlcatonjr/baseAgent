# Experiment 1, T5-1: the model folders (index)

One folder per model, `results/t51/<model>`, named by the `--model` name given to
`experiments/harness/t51_run_model.py`. Each folder is one coordinator's directory: one process and one model at a
time (D1). The runner writes it and nothing else edits it. Operator: Kevin Vallier, on his own machine and his own
OpenRouter account (clearance: `references/security-decisions.log.csv`, scope `exp1-t51-step13-14-operator-kevin-r2`).
Checklist: `docs/operator/t5-1-final-runs-checklist.md`, steps 13 and 14.

**Keep this file current after each stage.** It holds accounting only, never an outcome.

## What every folder was run under

| Item | Value |
|---|---|
| Configuration | `config/experiment1_v16.json`, SHA-256 `36333465549a521d4bfd0d0f101501ac4b01bac25f4193ebf4372202cb7b2df7` |
| simulation_code | `a16da698a40d1425864e909e3a192e138498cb897e825240f40c14e85fa55128` |
| Framework | baseAgent v0.2.3, commit `3b4306df15293c85344c0e0b022741018a280a50` |
| Wheel | `baseagent-0.2.3-py3-none-any.whl` (the release asset), SHA-256 `366a59c573bc76bbc7231d7ff7a0af903e57cdf49fe1888c5ad7d5514f57c337` |
| Approval | `plan/T5-1-APPROVED.json` (Kevin Vallier, John Schuler, James Caton) |
| Interpreter | Python 3.11.15, `-I`, `EXP1_FRAMEWORK=installed` |

Any change to the configuration, code, wheel or roster voids the clearance.

## Where the records are

- **`main`**: this index, plus each folder's accounting records: `MODEL_STATE.json`, `SCREEN_RESULT*.json` and their
  labels, and `plan_c*.json` with `.args.json`.
- **Branch `exp1/t51-results`**: each completed stage's full records, pushed when the stage completes. They reach `main`
  in one pull request after the last paid run, which is when agents may read them.
- **Never committed**: `LOCK`, `.tmp-*`.
- **Held for now**: journals (`*.journal.jsonl`) and call logs (`*.calllog.jsonl`), until their sizes are measured and
  their redaction is checked. GitHub refuses any file over 100 MB.

## Models

Stages in Part B's order: cohort, screen core, screen t0, pilot, plan, approve, confirmatory, robustness, extensions, finer grid, reversed menu, analyze. Spend here is the runner's recorded ledger; the account's change over each session, from Kevin's before-and-after record, is kept beside it in Part C. Updated 2026-10-20 12:01 EDT.

| Model (`--model`) | Cohort | Stages done | Last stage's commit (branch / main) | Spend to date (USD) | Notes |
|---|---|---|---|---|---|
| gemini-2.5-flash-lite | 1 | screen core not passed; published runs 0; plan not approved | 8acebbe3 / (this index's pull request) | 0.00 (runner ledger) | Core screen halted twice on 20 Oct (prompts 0 and 7), calls refused upstream (HTTP 429, Google rate limit); no model halt recorded. 21 direct diagnostic calls outside the runner on 20 Oct: 1 billed (counted in Part C spend), 20 rejected with HTTP 429 (not billed). To resume when the limit lifts. |
| gpt-4o-mini | 1 | screen core passed; screen t0 passed; published runs 81; plan approved (c451812d); robustness incomplete | 8acebbe3 / (this index's pull request) | 8.55 (runner ledger) | Plan approved by Kevin on 20 Oct (c451812d). Kevin's Claude has seen the screens' pass lines and unusable counts and the plan stage's printed summary (runs per cell, cost per run, one planner note). |
| jev-1.13 | 1 | screen core passed; published runs 50; plan not approved | 8acebbe3 / (this index's pull request) | 4.67 (runner ledger) | Kevin's Claude has seen the screen's pass line and unusable count; from the plan on, only budget totals. |
