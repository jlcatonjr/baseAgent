# K9 step 2: production/science seam map (Experiment 1 v11)

- **Status:** DRAFT for Kevin to approve or edit (2026-09-30). This is a read-only analysis; nothing has moved.
- **Code analysed:** Kevin's v11 (`251b39c`, merged `--no-ff` into `main` as `7a22221`; pushed to `origin/main` at `402f426`).
  Paths below are relative to `Projects/AgenticCapital/experiment1/`; harness paths are relative to the repo
  root.
- **Rule:** Kevin keeps the science (market worlds, prompts, the per-period checks that mirror the Lean
  theorems, the pre-registered analysis). The harness takes the production layer (K9, decision R7).
  Constants that production code reads but that are pre-registered science (cells, seeds, call caps, screen
  panel) are **provisional science decisions that Kevin reviews**.

## 1. Classification

**Whole files**

| File | Class | Reason |
|---|---|---|
| `sim/llm_runner.py` (1–1408) | PRODUCTION, with science constants inside | coordinator, lock, ledger, drift check, entry points, backends, pricing |
| `sim/calllog.py` | PRODUCTION | durable log of standalone calls; `_code_identity` |
| `sim/service.py` | PRODUCTION rule, hash pinned by science | `analyze.analysis_files()` puts it in the analysis freeze (`analyze.py:50`) |
| `sim/screen.py` | MIXED | panel and cutoff (30–83) are science; `run_screen` (89–115) is production |
| `sim/diagnostics.py` | MIXED | state selection and statistics (43–95, 157) are science; `run_reversed_menu` (97–155) is production |
| `sim/prompts.py`, `make_golden.py` | SCIENCE | renderer and golden prompts |
| `sim/run_controls.py` | SCIENCE | control runs; `final_preconditions` (125) calls `require_verified_harness` |
| `analysis/*.py` | SCIENCE | `analyze.py:264` `analyze_directory` reads `MODEL_STATE.json`, so it consumes production records; `planner.py:181` `simulation_code()` imports `ac_sim` |
| `config/experiment1_v11.json` | MIXED | worlds and arms are science; `harness.commit`, `llm.profile_keys`, `infra_retries`, `llm_cells`, `seed_blocks` and `screen` feed production |

Science constants inside `llm_runner` (provisional science decisions, for Kevin's review): `manifest` (99),
`pilot_seeds` (1032), `interleave` (879), `MAX_CALLS_PER_RUN=3600` (897), `EXTENSION_CELLS` (1187).

**`sim/ac_sim.py`, part by part**

| Lines | Item | Class |
|---|---|---|
| 35–47 | `sys.path` bootstrap, `CFG`, `BA=ROOT/baseAgent` | MIXED |
| 51–123 | `HARNESS_FILES`, `_harness_head`, `SIM_MODULES`, `CODE_ID`, `RUNTIME`, `require_verified_harness` | PRODUCTION (identity and pins) |
| 126–145 | `InfrastructureInterrupt`, `JournalCorrupt`, `KEEP` | PRODUCTION (`ReplayMismatch` is shared) |
| 149–268 | grid, gains, `canon`/`stream_sha`, `classify_reply`, `resolve_arm`/`llm_arm` | SCIENCE |
| 271–277 | `Trader` | SCIENCE |
| 280–295 | `Journal`, `PENDING_KEYS` | PRODUCTION |
| 300–374 | `Run.__init__` | MIXED: world setup (300–351); client, journal, `max_calls`, `next_rid`, `gate` and `fixture` (339–360); limits and session records (368–374) |
| 376–391 | `emit` | MIXED: the replay comparison is science, the journal write is production |
| 399–527 | views, ZI/TAKE/ZIP/GD policies, `state_snapshot` | SCIENCE |
| 528–540 | `_j` (PRODUCTION), `_finish_llm` (SCIENCE) | |
| **542–616** | **`decide_llm`** | **MIXED, the main knot.** Rendering (543–552) is science. Replay and pending (553–570), the retry loop, call cap, `gate.before_request`, journal request/receipt, `gate.settle`, `after_error` and `after_receipt` (571–616) are production. |
| 619–917 | `decide`, `decision_stats`, `agent_step`, `expected_transition`, `check_mirror`, `submit`, `run_period`, `end_period` | SCIENCE (the per-period checks), except 697 `calls_committed` (PRODUCTION) |
| 919–949 | `Run.run` | MIXED: pending check; returns `next_rid`, `model_calls`, `calls_this_session` |
| 957–1039 | `_Ok`, `_InvalidUsage`, `RecordedClient` (MIXED), `MediatedClient` (PRODUCTION) | |
| 1058–1075 | `replay_run` | MIXED: replay is science, gated by `CODE_ID` |
| 1078–1382 | `resume_run`, scan/recover/`journal_state`, `call_accounting`, `read_journal`, `journal_header`, `resume_from_journal`, `finalize_journal` | PRODUCTION |
| 1385–1472 | `run_measures`, `describe`, `summarize_runs`, `state_prompt` | SCIENCE |

## 2. Calls across the seam

**Production calling science:**
- `run_task` (`llm_runner:688`) calls `S.run_one(world, llm_arm(...), client=factory(), journal, max_calls,
  gate=self, run_info)`.
- `result_record` (844) calls `S.run_measures`.
- `verify_screen` (904) and `screen.run_screen` call `S.classify_reply`.
- `diagnostics.run_reversed_menu` calls `S.state_prompt`.
- `approve_plan` (1062) and `run_confirmatory` (1115) import `analyze.verify_plan` and `planner.validate_pilot`.

**Science calling production:**
- `decide_llm` calls `gate.before_request`, `settle`, `after_error`, `after_receipt`, `client.ask` and
  `Journal.write`.
- `Run.__init__` reads the live `profile`/`budget` and `CODE_ID`.
- `CODE_ID` hashes the production files (`SIM_MODULES`, `ac_sim:91`) at import time.
- `planner.simulation_code` and the analysis read `ac_sim.CODE_ID`.
- `analyze_directory` parses `MODEL_STATE.json`.
- `analyze.py:45` imports `service`.

**Production depending on science types:**
- `isinstance(run, S.Run)` (`llm_runner:497, 511, 546`);
- `run.run_info` and `run.seed`;
- `S.KEEP` and `S.CFG`.

**Data crossing the seam:**
- the frozen profile dict;
- the prompt text and its hash `ps`;
- the opportunity `ctx` (`PENDING_KEYS`);
- the reply string and `meta` (provider, model, usage, fingerprint);
- request and receipt records (`rid`, `reserve`, `pricing_rev`, `cost`, `cost_source`, `usage_invalid`);
- the start event (`code=CODE_ID`, and `run_info` with the cell, phase and cohort);
- the `limits` and `session` records;
- result records (`measures`, `trace_sha`, `code_sha`, `served_by`, `cohort`);
- `MODEL_STATE.json` (`approved_plan.path`, `execution.expected_service`).

## 3. Proposed interface

**Production gives science one object**, a `Decider` (a mediated, journaled client):
`decider.decide(ctx, text, n_options) -> (reply, meta, attempts, rid)`.
- It raises `InfrastructureInterrupt` on failure.
- It hides the journal, gate, call cap, pending/replay, retries and `rid`.
- Event journaling is a callback: `Run(..., sink=callable)`.
- Science never sees `Journal`, the `Coordinator` or `KEEP`.

**Science gives production:**
- `Run(world, arm, Q, seed, decider, sink, expect)` returning a result;
- `resolve_arm`/`llm_arm`, `classify_reply`, `render`/`state_prompt`, `run_measures`;
- `science_identity()`: a dict of the hashes of `ac_sim`, the prompts and the config, which replaces the sim
  part of `CODE_ID`;
- a declared constants block (cells, seeds, cap, screen panel).

**Proposed changes on Kevin's side (minimal; each needs Kevin's approval):**

| ID | Change |
|---|---|
| K-a | Move `decide_llm` lines 571–616 behind `decider.decide`. Rendering and `_finish_llm` stay Kevin's. |
| K-b | Take `SIM_MODULES` and the harness pins out of `ac_sim`'s import-time `CODE_ID`. Production composes `CODE_ID = {science: science_identity(), production: …, harness: …}`. |
| K-c | Replace `isinstance(run, S.Run)` with a `run.kind`/`cohort` attribute. |
| K-d | `analyze_directory` resolves the plan path relative to `out_dir`, not the recorded absolute path. This also closes the `@security` condition on `MODEL_STATE.json`. |
| K-e | The analysis freeze keeps `service.py`, or points to its new location. |

## 4. Where each harness equivalent plugs in (K9 step 4 a–g)

- **a.** `MediatedClient`/`backend_for`/`client_for` (`llm_runner:1293–1330`) move to the sealed backends
  (`augment/backends/openrouter.py`: `from_profile`, `effective_settings`). `ValidatedTransport` and
  `_usage_problem` (1239–1290) become redundant with `meta['usage_invalid']`/`reply_invalid`.
- **b.** `assert_session` (K1 X5, in progress) goes into `Coordinator.__init__` (337) and into every worker
  thread's `one()` (770).
- **c.** `params_digest` is already in every `Reply.meta` and in `effective_settings()`, so it enters
  `execution_identity` (1391). Add it to `approve_plan` (1062) and to `MODEL_STATE.execution`.
- **d.** `after_receipt` (568) and `service.py` become `uniformity.check_receipt`/`expected_service`. Kevin's
  `expected_service_aliases` in the config needs a mapping.
- **e.** The conformance gate goes into `_authorize` (972) and `run_screen_for_model` (996).
- **f.** `pricing_for`/`_tariff_price` (1342–1389) become `endpoint_tariff()`, and `_settle_receipt` (267) reads
  `usage_invalid`.
- **g.** The per-trader budget already uses `CapabilityManager.grant(budget=)`. The dollar reservation
  (`before_request`, 500) matches the battery's reservation cap (`experiments/battery/run_battery.py:21,
  267–273`). Kevin's ledger is richer: keep it, and unify only the receipt schema.

## 5. The 136 tests as the acceptance gate

- **`sim/test_ac_sim.py` (57):**
  - science 30: lines 49–293 (21 tests) plus 341, 357, 389, 524, 893, 905, 934, 941, 950;
  - mixed 3: 332, 479, 510;
  - production 24: 399, 410, 435, 452, 471, 495, 542, 554, 567, 623, 636, 650, 681, 696, 709, 737, 776, 795,
    852, 883, 913, 920, 956, 967.
- **`sim/test_pipeline.py` (53):**
  - science 6: 63, 135, 153, 184, 193, 687;
  - mixed 5: 77, 495, 517, 566, 576;
  - production 42: the rest (91–1322).
- **`analysis/test_analysis.py` (26):**
  - science 21;
  - record-contract 5: 402, 445, 472, 487, 547.

**Acceptance:** the 66 production, 8 mixed and 5 record-contract tests stay green through every step. The 51
science tests are the no-regression guard.

## 6. Risks

1. **`CODE_ID` is built at import time** (`ac_sim:102`) and hashes `HERE/llm_runner.py` and the other
   production modules. Moving them makes `import ac_sim` fail, so K-b must land first, or shims must be left in
   place.
2. **Circular pins.** `HARNESS_FILES`/`harness_head` require `ROOT/baseAgent` at `CFG['harness']['commit']`.
   Once production lives in the harness, every production commit moves that commit, the config hash,
   `CODE_ID`, the screens, the plans and the cohorts. `test_ac_sim:956` hard-codes `06fdbc7`, so a re-pin
   needs a test edit, which Kevin approves.
3. **`test_ac_sim:967` writes into `BA/augment/backends/openrouter.py` and then runs `git checkout`.** If
   `BA` resolves to a live repository, this is destructive. Run it only with the nested clone present (a
   `@security` condition, 2026-09-30).
4. **The absolute path in `MODEL_STATE.json`:** `approve_plan` records `os.path.abspath(plan_path)`
   (`llm_runner:1109`). `run_confirmatory` (1135) and `analyze_directory` (`analyze.py:280`) both open it, so
   relocation breaks it. Fixed by K-d plus a relative path.
5. **Threading:**
   - `_BUILD_LOCK` monkeypatches the global `Z.make_schedule` (`ac_sim:309`);
   - `ValidatedTransport` keeps a per-thread verdict;
   - `_SECRETS` is a module-global set;
   - the `fcntl` directory lock is POSIX-only and per-process;
   - `assert_session` must run inside `one()`, not only in the parent thread.
6. **Bare-module imports via `sys.path`** (`analysis`, `analyze`, `service`, `screen`, `planner`). The harness
   already has `experiments/battery/analyze.py`, so name shadowing is likely after a move. Use package imports,
   with Kevin's approval for the edits.
7. **Frozen hashes elsewhere:**
   - `CallLog` headers and `verify_screen` bind to `_code_identity([screen.__file__])`;
   - results record `writer_sha` (`llm_runner:857`).

   A move invalidates existing records. That is harmless now, since there are no paid records yet, but after
   K5 a move forces a new cohort.
8. **The analysis freeze includes `sim/service.py`.** Converging it into `uniformity` changes Kevin's analysis
   hash, so it needs a re-freeze.

## 7. Consequence for sequencing (orchestrator's note)

Risks 1, 2 and 7 point to one order. Kevin approves K-a to K-e. Then the move (K9 step 3) and the convergence
commits (step 4) land **before** the `harness-a12-v2` tag (K5), because any move after a paid record forces a
new cohort. There are no paid records yet, so doing it now costs nothing.
