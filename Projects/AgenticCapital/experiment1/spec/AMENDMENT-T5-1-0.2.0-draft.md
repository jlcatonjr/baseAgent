# Experiment 1: amendment T5-1, the final runs on baseAgent 0.2 (v0.2.3) (DRAFT)

*Draft, 2026-10-12; revised 2026-10-13 with Kevin's decisions (Section 5), and 2026-10-18 with Kevin's answers of 13
and 17 October (the roster and the A0 sentence, Section 1; Section 5, items 7 and 10) and of 18 October (R2's
precision exception, Section 1; John's files beside the analysis identity, Section 5, item 8), and 2026-10-19 with
the meeting of 19 October (John's A0 statement, who sees results and the next pin, v0.2.3, Section 1; the allocation
basis, Section 5, item 9; plan approval, Section 6, step 7). Not approved and not in force. Prepared for Kevin Vallier (simulation) and John Schuler (drafting),
for James Caton (harness), under integration-plan item T5-1 and decisions D21 and D26. Nothing in it has been executed:
no paid call, no freeze, no approval artifact. It amends Part A (content, draft v3.7) and Parts B to D (procedure, cost
and time, draft v0.15). The procedure and the decision rules do not change; the code that runs them does.*

## 1. What changes

| | v0.1 (in force) | T5-1 (proposed) |
|---|---|---|
| Framework pin | `harness-a12-v5`, commit `281a8def88e91143d6722989c0718cadc51548ed`, a nested checkout (`experiment1/baseAgent`) | baseAgent `v0.2.3` (signed tag; `release/0.2`), commit `3b4306df15293c85344c0e0b022741018a280a50`, installed as the hash-pinned wheel `baseagent-0.2.3-py3-none-any.whl`, SHA-256 `366a59c573bc76bbc7231d7ff7a0af903e57cdf49fe1888c5ad7d5514f57c337` (offline build from `git archive`, `SOURCE_DATE_EPOCH`; `docs/operator/install-0.2.md`, whose step 1 for v0.2.3 also exports the two preflight evidence files the wheel ships) |
| Driver | `sim/ac_sim.py` on `models/zi_traders.py`, with four workarounds | `sim/ac_sim02.py` on `baseagent.markets.cda` (T3-1), with none of them |
| Science scripts | `sim/run_controls.py`, `sim/screen.py`, `sim/diagnostics.py` | `sim/run_controls02.py`, `sim/screen02.py`, `sim/diagnostics02.py`: the same functions, statement for statement (Section 3.1) |
| Configuration | `config/experiment1_v15.json` | `config/experiment1_v16.json` (Section 2) |
| Code identity | `ac_sim.CODE_ID` (0.1 schema: science, production and harness parts) | `ac_sim02.CODE_ID`, schema `exp1-code-identity/0.2`: the driver, the prompts, the configuration and the three science scripts (`sim_modules`); the framework version; every framework module in the static import closure, plus the uniformity manifest, its policy pin and the endpoint snapshots, by SHA-256; `harness_head`, the installed commit |
| Model access | client custody (`MediatedClient`) | endowment custody (T2-5): each LLM trader holds its own `ModelAccess`; the production client factory gives every market run this custody (`client_for(...).for_run`) |
| Per-trader budget | none in paid runs | 100 successful calls per trader per run (`llm.trader_budget_paid`, T5-1-c) |
| Interpreter | recorded, not pinned | exactly Python 3.11.15 (`harness.python`, T5-1-a), checked by the paid gate |
| Paid-path check | `identity.require_verified_harness` | `identity.require_paid_v02` (Section 4), reached from `llm_runner.require_verified` |
| Analysis identity | frozen (`plan/ANALYSIS_FROZEN.json`, 2026-10-06 UTC, `analysis_code` `cdb6d399...`) | re-frozen with the v16 configuration (Section 5); the procedure, `analysis.py` and `config/analysis_v6.json` are unchanged |

What does not change: every world, arm, cell, seed block, the screen's design and pass rule,
the prompts (`prompts.py`, SHA-256 `ead2fbb53a499a52f0ac191602ced90e5ebecddf972f698ad3432b1201c14dcf`, checked by the
0.2 renderer), the decision rules (`config/analysis_v6.json`), the allocations and the call caps. The 0.1 record
(pilot, screens, control runs) stays attached to v0.1.0 and is never relabelled (D21).

**The roster changes (Kevin, 12 and 13 October; D36).** llama-3.3-70b-instruct is left out for now, with no model in
its place. gemma's place goes to Gemma 4 31B, `google/gemma-4-31b-it` at the endpoint `crusoe/bf16`, which takes all
eight standard parameters at full precision (Kevin's answers of 13 October, item 1). v16 has no separate model list:
the roster lives in the uniformity manifest of the wheel v16 pins, baseAgent 0.2.3, which carries Gemma 4 31B at
`crusoe/bf16` (in since 0.2.2). With the re-pin to v0.2.2 (18 October), and v0.2.3 since 19 October, Kevin's roster is in v16 before the approval artifact is
written, as D36 requires, since the artifact binds v16's SHA-256; the paid gate refuses until that artifact exists.
Gemma 4 31B's price and allocation are in the Part C addendum (Section 5).
Gemma 4 31B at `crusoe/bf16` is the roster's one open-weights model and runs at bf16 under R2's one named exception (baseAgent 0.2.2, PR #150), agreed by Kevin on 18 October; `precision` stays outside the pinned policy blocks.

**The pin: v0.2.3 (19 October).** v16's pin moved from v0.2.2 to v0.2.3. The operator decided a v0.2.3 that ships
the uniformity manifest's `reasoning_reporting` evidence files in the wheel, because on an installed wheel the
conformance gate fails closed without them; with v0.2.3 it passes on an installed wheel. The signed tag `v0.2.3`
peels to commit `3b4306df15293c85344c0e0b022741018a280a50`, and the wheel's SHA-256 is `366a59c573bc76bbc7231d7ff7a0af903e57cdf49fe1888c5ad7d5514f57c337` (Section 3.3).

**The look at the 0.1 pilots (item A0; Kevin, 17 October).** On 9 October 2026, just after 18:05 EDT, after item 24
was pushed (`1d5bab9`), and at Kevin's decision, Kevin's Claude read the published results of the three completed 0.1
pilots (gpt-4o-mini, gemini-2.5-flash-lite and jev-1.13) and reported them to Kevin. No test was computed on them, and
no hypothesis, margin, contrast or decision rule was changed after the look. The table was kept with the production
records and not committed, and Jim has not seen it. The roster was changed after the look: on 12 October Kevin decided
not to resume gemma-3-27b's pilot and to replace llama-3.3-70b-instruct; on 13 October he left llama's place empty and
put Gemma 4 31B (crusoe/bf16) in gemma's place. Both decisions rested on the two endpoints (gemma-3-27b's failures at
Parasail, llama-3.3-70b-instruct's slow endpoint) and on the wish for newer open-weights models, not on the look. The
pilot results of gemma-3-27b and llama-3.3-70b-instruct have not been read. The look is recorded in item A0 of Part A
v3.6 (branch `agentic-capital-experiment1-spec-v3-6`, commits `3dc3c37` and `9bf069c`, never merged; tag
`exp1-spec-v3.6-a0`). The 0.2 pilots replace those runs.

**John, for the A0 record (19 October):** "I have not seen any pilot results. That includes the three 0.1 pilots read
on 9 October and the gemma-3-27b and llama-3.3-70b-instruct pilots."

**Who sees results, from when (Kevin, 19 October; John to confirm):** "From the first paid stage under T5-1, results
are committed to the repository whenever a stage completes (each model's screens, pilot and plan, and each main-run
cell), at least every eight hours while paid runs are in progress, and at once after any halt; from then on Jim and
John may see them. Run sizes are fixed by the frozen plans, and no decision rule depends on these looks." The commits
go through pull requests to `main`, as `docs/CONTRIBUTING.md` sets out.

## 2. The configuration: v15 to v16

`config/experiment1_v16.json` (SHA-256 `36333465549a521d4bfd0d0f101501ac4b01bac25f4193ebf4372202cb7b2df7` as re-pinned to v0.2.3; it was `c1743c171a5b28c6a01ac632a0285b68836da46282b6c21a44bbb8d00a9c7c3a` at v0.2.2 with Kevin's roster of 13 October, and `2fa55210f47d4ef47d8cc4c287b2dcfdc2108d0a9c78db9562f9c33c575c4b00` at v0.2.1; any later edit changes it again, and the approval artifact binds the final value; v15 is
`28bc569ea3e8353d7a4480aad92668fa32c9a1ca29c9ebbea2299853b43d21f2`) has the same keys in the same order as v15.
Exactly three values differ (checked by
`tests/test_t51_prep.py::test_v16_differs_from_v15_only_in_the_framework_pin_interpreter_and_budget`):

* `version`: the v16 line, marked DRAFT.
* `llm`: one key added, `trader_budget_paid` (100, T5-1-c), and the `trader_budget` description says runs of the 0.2
  driver use it; the `sampling_standard` description gains one clause (Crusoe, for google/gemma-4-31b-it, accepts all
  eight standard parameters, so it has no provider-fixed value; reasoning off is sent and checked by the capped
  preflight). No value that code reads changes.
* `harness`: the framework pin. `repo`, `tag` (`v0.2.3`), `commit`, `framework_version` (`0.2.3`), `install`
  (`installed`), `wheel` (`file`, `sha256`, `build`, `check`), `model`, `model_access`, `python` (`3.11.15`,
  T5-1-a), and `approval`:
  * `path`: `plan/T5-1-APPROVED.json`;
  * `item`: `T5-1`;
  * `required_approvers`: Kevin Vallier, John Schuler, James Caton;
  * `binds` and `provenance`;
  * `signature_keys`: Jim's committed verify key `jim-operator-2026-10`
    (`.github/agents/references/authorized-verify-keys/`), pinned by its SHA-256 `faed8158…`.

The driver reads the configuration named by `EXP1_CONFIG` (default `experiment1_v16.json` once Kevin merges #123,
which carries the switch of step 3; `experiment1_v15.json` before). `DECLARED_COMMIT` and `DECLARED_WHEEL_SHA256` come from `harness.commit` and `harness.wheel.sha256`; neither is
written in code. On v15 both are `None` and the paid path refuses.

## 3. Evidence

### 3.1 The 0.2 science scripts are the 0.1 code

* `screen02.py` and `diagnostics02.py`: every top-level function and class, and every module-level assignment, is the
  0.1 file's, compared as Python syntax trees. Only two imports differ: `ac_sim02` for `ac_sim`, and
  `baseagent.production` for `experiments.agenticcapital_production`. The installed wheel carries no `experiments`
  package.
* `ac_sim02.state_prompt` and `legal_range`, which the screen and the diagnostic call, are `ac_sim.py`'s, syntax tree
  for syntax tree. For every opportunity of scripted LLM-A, LLM-B and LLM-B-U runs, in both menu orders,
  `state_prompt` gives the same prompt, by hash, as the 0.2 driver's own LLM trader rendered from its views.
* `run_controls02.py`: every function of `run_controls.py` is unchanged. Four things differ, all naming and
  provenance:
  * outputs are named after the configuration's version (`controls_v16*`, `events_v16/`);
  * no output is ever overwritten, in either mode, so a 0.2 run cannot replace `controls_v15*`;
  * the log goes to the output directory;
  * `--final` requires `require_paid_v02`.
* The production layer loads the 0.2 editions by their 0.1 names. `science_module('screen')` gives `screen02` when
  the 0.2 driver is bound, through `SCIENCE_MODULES`.

### 3.2 run_controls02 against the 0.1 record (development mode, a seed subset)

`EXP1_CONFIG=experiment1_v16.json python3 sim/check_controls02_equivalence.py --out <scratch> --seeds 10`. This runs
`run_controls02.py` in a scratch directory, with nothing written under `results/`: the full ZIP tuning, then every
control cell on evaluation seeds 100001 to 100010. It then compares the result with `results/controls_v15_runs.jsonl.gz`
and `results/events_v15/`, the only inputs D9 allows here.

| Check | Python 3.11.15 | Python 3.12.7 |
|---|---|---|
| Tuning winner equals the configured `zip_tuned` (candidate 44; stage 2: published 0.81791, winner 0.86092) | yes | yes |
| Run rows (44 cells x 10 seeds) | 440 / 440 equal | 440 present; 123 differ in the last bits of a float measure |
| Trace hashes, with the start event carrying the recorded 0.1 identity | 440 / 440 equal | 440 / 440 equal |
| Saved streams (first 3 seeds per cell), event by event, `start.code` aside | 132 / 132 equal | 132 / 132 equal |
| Replay, record-vs-evaluation, fresh-process rerun (run_controls02's own step 3) | 0 / 0 / 0 mismatches | 0 / 0 / 0 mismatches |
| Cell summaries (`summarize_runs` over the 0.1 rows of the same seeds) | 44 / 44 equal | 8 / 44 equal |

**Finding: the interpreter version.** The events, decisions, trades and trace hashes are the same under every
interpreter tested. Three run-level float measures (`take_null`, `rms_err`, `rmsd_band`) differ under Python 3.12 or
later in the last bits: at most 4.0e-16 relative.

The cause is a change in Python 3.12: built-in `sum()` over floats became compensated (Neumaier) summation. The 0.1
record's measures are reproduced bit for bit by 3.9.6 and 3.11.15, and not by 3.12.7, 3.13.12 or 3.14.6. The record's
own interpreter is in `controls_v15.json`'s `runtime` field, which D9's allowlist kept out of this check.

The difference is immaterial to every decision rule, but bitwise reproduction needs the same interpreter. **Decided
(T5-1-a; Kevin, 2026-10-13; D33):** the final runs use exactly Python 3.11.15, the version tested here. v16 declares
it (`harness.python`), and the paid gate refuses any other interpreter (Section 4).

### 3.3 The driver and the framework (T3-1, T2, T3-2; recorded evidence in `experiments/harness/evidence/`)

* Replay oracle, `t31_driver_acceptance_2026-10-12.json`: all 44,000 control runs and all 132 saved streams of v15,
  replayed through `ac_sim02`, 0 mismatches. The trace hashes are taken under the recorded 0.1 identity.
* Journal equivalence, the same file's `scripted` section. For LLM-A, LLM-B and LLM-B-U, scripted journals were made
  by `ac_sim.py` at v0.1.0 in client custody and by `ac_sim02` in endowment custody. Five scenarios were run: a full
  run, a stop and resume, an exhausted budget, a capped run with a descending menu, and trading. The journals are
  equal record for record, apart from `wall`, `latency_ms` and the start event's identity. The prompts are
  byte-identical.
* The market against the record, `cda_v15_conformance_2026-10-12.json`: `baseagent.markets.cda` reproduces all 44,000
  runs, 0 mismatches.
* The installed identity, `t32_installed_identity_2026-10-12.json`: an installed wheel has the identity of a
  checkout at the same commit. Editable installs, wrong wheel hashes and modified files are refused.
* The 0.2.0 wheel, rebuilt from `a7815c5` offline by the documented procedure (setuptools 75.1.0, Python 3.12.7):
  SHA-256 `b83805d49b60b88fd384591b4f9538511c00f6743eb664ac1a8065f66ebea28c`, equal to the declared hash.
* The 0.2.3 wheel (the pinned release), built reproducibly three times from `3b4306df` by
  `docs/operator/install-0.2.md`, steps 1 and 2, with step 1's inputs including
  `experiments/harness/evidence/manifest_preflight_2026-10-02_core_probe.json.gz` and
  `experiments/harness/evidence/manifest_preflight_2026-10-02_core_probe_gemini-int31.json.gz`: SHA-256
  `366a59c573bc76bbc7231d7ff7a0af903e57cdf49fe1888c5ad7d5514f57c337`. The annotated tag `v0.2.3` (tag object
  `0eff926f76652a789b15a0b80f080e8067101693`) peels to that commit and is signed with the release key; `release/0.2`
  is at `3b4306df`. v0.2.3 ships the uniformity manifest's `reasoning_reporting` evidence in the wheel, so the
  conformance gate passes on an installed wheel; Gemma 4 31B at `crusoe/bf16` came in v0.2.2.
* The 0.2.2 wheel (pinned 18 to 19 October, before v0.2.3), built reproducibly twice from `00375bbd` by `docs/operator/install-0.2.md`,
  steps 1 and 2 (setuptools 75.1.0, Python 3.12.7 builder): both builds SHA-256
  `e1260ab6394593066bf951266b42996a83977b9a955104976b4135a4ce78679c`. The annotated tag `v0.2.2` (tag object
  `cbad67c5bb433bcc46993a052a734217a75a920a`) peels to that commit and is SSH-signed with the release key;
  `release/0.2` is at `00375bbd`. v0.2.2 carries Gemma 4 31B's endpoint snapshot at `crusoe/bf16` and R2's one named
  precision exception (PR #150); the policy pin is unchanged.
* The 0.2.1 wheel (pinned before v0.2.2, D32), built twice from `c420114` offline by the same procedure (setuptools
  75.1.0, Python 3.12.7): both builds SHA-256 `8748a5f46a3f0b5e65377bd64804e083f442e22460b673f841f632d3303fbfe7`. The annotated tag `v0.2.1` is on that commit (CI green on
  #115, which merged it into `main`).
* The wheel check, end to end: the T3-2 round trip (`tests/test_installed_02.py::test_installed_round_trip` with
  `BASEAGENT_WHEEL_PYTHON`, on the T5-1 commit) builds a wheel, installs it with `--require-hashes`, and then:
  * `require_verified_v02` accepts the commit together with the installed `direct_url.json` wheel hash;
  * it refuses another wheel hash, another commit, and a modified file;
  * the paid path's check refuses on v15.

Cross-port integration at this point covers control runs and scripted fixtures only. LLM-arm records join the checks
after release (D9, D23).

## 4. The gate: paid runs refuse until this amendment is approved

Every paid entry point goes through `llm_runner.require_verified`: `run_task`, the collection entry points'
`_authorize`, and the screens. So does `run_controls02.py --final`. With the 0.2 driver bound, every one of them
reaches `identity.require_paid_v02`, which refuses unless all of the following hold:

1. The configuration file still has the SHA-256 in the identity. It declares `harness.commit` (a full SHA),
   `harness.wheel.sha256` and `harness.approval`. v15 declares none of them, so it is refused.
2. **The approval artifact.** It is at `harness.approval.path` (`plan/T5-1-APPROVED.json`), inside the experiment's
   folder, and is a JSON object with these fields:
   * `item`: `"T5-1"`.
   * `config_sha256`: the configuration's SHA-256.
   * `framework_commit` and `wheel_sha256`: equal to the declarations.
   * `simulation_code`: the SHA-256 of the canonical JSON of the 0.2 identity, the `code_sha` that runs and plans
     carry.
   * `approvers`: a list holding every `required_approvers` name, each with an ISO `date`.
   * `date`: an ISO date.

   The artifact must also be committed: tracked and unmodified in the experiment's checkout, with the configuration.
   No agent creates it.

   **Provenance (@security, T5-1 review).** Anyone can make a local commit, so a commit alone does not prove approval.
   `identity.approval_provenance` therefore also requires one of two things:
   * **origin/main.** The last commit that touched the artifact is an ancestor of `origin/main`
     (`git merge-base --is-ancestor`), and the file is the same blob there.
   * **Jim's signature.** The record carries an Ed25519 signature by Jim:
     `signature` = `{"scheme": "ed25519", "key_id": "jim-operator-2026-10", "value": <base64>}`. It signs the canonical
     JSON of the record without `signature` (`identity.approval_signed_bytes`: sorted keys, compact separators). It is
     verified offline with `cryptography` against the committed verify key that v16 pins by SHA-256.

   agentteams' own decision verifier is not importable in this environment, so the check uses the same key file
   directly. Honest ceiling: `origin/main` is a local ref, refreshed by `git fetch`; anyone who can rewrite the local
   repository can move it.
3. **The client.** The production `client_for` factory runs the same check each time it builds a client, so a
   production client handed straight to `screen02.run_screen` cannot skip the gate. Fixture factories, with a scripted
   transport or snapshot, are not gated.
4. **The interpreter.** `platform.python_version()` equals `harness.python` exactly (T5-1-a). A configuration that
   declares none is refused.
5. **The framework.** It is the installed wheel, and a checkout is refused. Its commit, from the stamp or
   `direct_url.json`, is the declared one. Its `direct_url.json` `archive_info.hashes.sha256` (the hash pip checked
   under `--require-hashes`) is the declared wheel hash (`check_wheel_hash`, @security T3-2 condition 1). Every file of
   the identity matches RECORD and is unchanged since load (`require_verified_v02`, recomputed).

`tests/test_t51_prep.py` covers the gate:
* acceptance on origin/main, and acceptance with a local commit signed by the operator key;
* refusal of a local-only commit, a foreign or post-signing-edited signature, an artifact changed after it reached
  origin, and a last commit that is not on origin/main although the content is;
* refusal when a production client is built without approval;
* `run_controls02` refusing configuration v15;
* refusal on v15;
* refusal on v16 with no artifact, at `run_task` too;
* acceptance with a matching, committed artifact in a temporary checkout, with a stand-in installed wheel;
* refusal for each of eight mismatches;
* refusal of another interpreter than `harness.python` (T5-1-a);
* a market run through `run_task` takes endowment custody with v16's budget of 100, recorded in the journal's limits;
  a production run client is gated like the factory's own; a configuration without the budget is refused;
* refusal of an uncommitted or malformed artifact, a wrong wheel hash, another installed commit, a checkout, a changed
  identity, a changed configuration, and an approval path outside the folder.

A mutation check removed each of the four main checks in turn, and the tests caught each one.

## 5. Open items the approvers must settle before execution

1. **The pinned release must contain this wiring. Resolved (2026-10-13, D32):** v0.2.1, commit `c420114`, contains
   it, and v16 pinned it; v16 then pinned v0.2.2 (`00375bbd`), which brought Gemma 4 31B's endpoint snapshot, and now pins v0.2.3 (`3b4306df`), which ships the manifest's `reasoning_reporting` evidence (Section 3.3). The account below is kept as the reason for the release. The T5-1 wiring is code inside
   the framework:
   * `require_paid_v02` and the extended `require_verified_v02` in `identity.py`;
   * `llm_runner.require_verified`;
   * `science_module`'s mapping.

   The v0.2.0 wheel (`a7815c5`) predates all of it. Its `llm_runner` still calls the 0.1 check, which refuses because
   no 0.1 identity is composed. Its `science_module('screen')` would load `screen.py`, which imports the 0.1 driver
   and fails.

   A second gap, found on 2026-10-13: the production client factory (`client_for`) still built a client-custody
   `MediatedClient`, which the 0.2 driver refuses, so a paid pilot or confirmatory run could not have run on 0.2
   either. The factory now has `for_run`, which `run_task` uses. For a driver that declares `CUSTODY = 'endowment'`,
   it builds endowment custody with v16's per-trader budget. Screens and diagnostics ask without a market and keep
   the factory's own client. Both fixes are framework code, so they ship in the same release.

   So paid runs on the v0.2.0 wheel refuse. That is fail-closed, but it is not executable. This was observed on
   2026-10-12, with the v0.2.0 wheel installed offline under `--require-hashes` and run with v16 and
   `EXP1_FRAMEWORK=installed`:
   * the identity composes, with `harness_head` `a7815c5…` and `simulation_code` `d46efa63…` (v16 as of commit
     a5d50d9; the value changes with every later v16 edit);
   * the driver's check fails, because the wheel's `identity` has no `require_paid_v02`;
   * the wheel's own paid path refuses (the 0.1 check: no 0.1 identity). Before approval, the
   `harness` block of v16 must name a release that contains this branch (for example `v0.2.1`): its commit and its
   wheel's SHA-256, built and recorded as in `docs/operator/release-0.2.0.md` step 4. Only those fields (and `tag`,
   `framework_version` and the wheel's file name) change. **Decided (Jim, 2026-10-13; D32):** v0.2.1 is cut now.
2. **The analysis files are Kevin's, and three of their lines still bind 0.1.** In `analysis/analyze.py`:
   * `CONFIG` names `experiment1_v15.json`;
   * the service and plans modules are imported from the nested `experiment1/baseAgent` checkout through
     `experiments.agenticcapital_production`, which the installed wheel does not carry;
   * `UNIFORMITY_MANIFEST` points into that nested checkout.

   In `analysis/planner.py`, `CFG` names `experiment1_v15.json`. Proposed edit, not applied:
   `CONFIG = ... 'experiment1_v16.json'`; `from baseagent.production import service as SV, plans as PLANS`;
   `UNIFORMITY_MANIFEST = baseagent.production.conformance.MANIFEST`; the planner's `CFG` from v16; and
   `planner.simulation_code()` importing `ac_sim02`, not `ac_sim` (found 2026-10-13: otherwise a 0.2 pilot is checked
   against the 0.1 identity, and the 0.1 driver needs the nested checkout). The edit is drafted for Kevin on branch
   `feat/t5-1-analysis-edit-draft`; `test_analysis.py` passes 33/33 with it. This changes
   `analysis_code`, which is re-frozen anyway (Section 6, step 5). The decision procedure (`analysis.py`,
   `analysis_v6.json`) is untouched.
3. **Screens, pilots and plans do not carry over (Part C, cost; Part D, time).** As the production layer stands, a
   passed screen counts only under the current `code_sha` (`screen_passed`). A plan is approved only if its
   `simulation_code` is the current one, and its pilot validates against it (`approve_plan`,
   `planner.validate_pilot`).

   Under the 0.2 identity, every model therefore needs a new cohort, new screens at both temperatures, a new pilot,
   and a newly approved plan before its confirmatory runs. That is paid work Part C has not costed. **Decided
   (T5-1-b; Kevin, 2026-10-13; D31):** every model gets new screens, a new pilot and a new plan on 0.2 (v0.2.1 then, now v0.2.3); Kevin and
   John will pay for the pilots. A Part C addendum with the call counts is drafted separately (D35), and Kevin sets
   the dollar allocation.
4. **The interpreter version** (Section 3.2). **Decided (T5-1-a):** exactly Python 3.11.15.
5. **The run-level spend cap and termination condition (PLAN T5-1).** The coordinator's existing controls apply: the
   call ceiling, the dollar allocation, `max_calls_per_run`, and the halts. Endowment custody adds a per-trader budget
   (`decider.endowment_custody(budget=...)`, or an opt-out with a reason). **Decided (T5-1-c; Kevin, 2026-10-13;
   D28, D31):** a budget of 100 successful calls per trader per run. That is the most opportunities a trader can have
   (one per quote turn, 20 turns, 5 periods; `docs/specs/cda-v15.spec.md` §5), so it never stops a legitimate run;
   the run's call cap and the dollar allocation still bind first.
6. **`screen.states_from`** stays `results/events_v11` (unchanged from v15), so the screen panel is the same 240
   prompts. **Confirmed (Kevin, 2026-10-13).**
7. **The roster** (Section 1): it is in v16 before the approval artifact (D36), through v16's pin: the roster lives in
   the pinned baseAgent wheel's uniformity manifest (v0.2.3; Gemma 4 31B since v0.2.2), since v16 has no separate model list. **Decided (Kevin,
   2026-10-13):**
   llama-3.3-70b-instruct left out for now; gemma's place to Gemma 4 31B (`google/gemma-4-31b-it`, `crusoe/bf16`).
8. **John's Bayesian plan** joins the re-freeze (Section 6, step 5) if it is ready in time; otherwise it is frozen
   later under its own amendment (D34). **Decided (John, 14 October: A; binding, Kevin, 18 October; John to
   confirm):** his two files, `plan/bayesian_analysis_plan_v1.md` and `../Statistics/bayesian_analysis.R`, are bound at
   the re-freeze by SHA-256, recorded in the freeze marker's `secondary_analysis` field, beside the analysis identity and
   not inside it (`analysis/freeze_analysis.py`; `analyze.analysis_files()` and `analysis_code_hash()` are unchanged),
   so the secondary analysis can never block or change the primary one.
9. **Cost (Part C).** The call counts for the redone screens and pilots are in
   `spec/AMENDMENT-T5-1-PART-C-ADDENDUM-draft.md` (D35). Kevin sets the dollar allocation. The addendum raises four
   points for Kevin and John: the pilot has no per-run call cap unless the operator gives one; no per-model call
   ceiling is set; whether the 0.2 cohorts open in the 0.1 model directories (whose ledgers would count the 0.1
   spend) or in new ones; and the reservation per call, about four times Part C's estimate. **The allocation basis
   (Kevin, 19 October; consolidated report item 2e: C):** "The basis is the 5% rule. Each model's allocation must
   cover its plan's expected cost with failed attempts charged at their full reservation at the 5% failure share (the
   expected cost times 1.15), plus the reservations in flight (one per worker)." At each plan freeze, Kevin's Claude
   checks the plan against this basis; an allocation a plan exceeds is raised then, with Kevin's approval and a
   recorded reason (Part C addendum, Section 5).
10. **Part A's per-trader budget.** Part A says paid runs set no per-trader budget. T5-1-c replaces that for the runs
    of the 0.2 driver: 100 per trader per run. **Accepted (Kevin, 2026-10-13, item 7):** Part A v3.7 makes the edit,
    with a second one Kevin asked for: in capped cells Tier B also shows the trades so far this period.
11. **numpy and scipy in `.venv-exp1` (blocker for the re-freeze and the screens).** The wheel is installed with
    `--no-deps`, but `analyze.py`, the planner, `screen02.py` and `diagnostics02.py` import numpy and scipy. Installing
    them needs a dependency check under Rule S-10, hash-pinned wheels and a `@security` verdict. The control block
    (`run_controls02.py`) needs neither. **Resolved (2026-10-13):** `requirements-exp1-analysis.txt` locks numpy 2.4.6
    and scipy 1.17.1 by hash (S-10 cooldown and OSV check; Jim's decision: the newest set past the cooldown). On the
    control data the analysis's classifications and numbers are identical with this set and with numpy 1.26.4 and
    scipy 1.13.1 (`experiments/harness/evidence/t51_analysis_versions_2026-10-13.json`). The preflight checks the
    installed versions. Kevin may still ask for other versions. Operator steps:
    `docs/operator/t5-1-final-runs-checklist.md`.

## 6. Approval and execution steps

Nothing below has been run. Keys stay in the operator's process, and no agent reads `.env`.

1. **Kevin and John:** review this amendment, the v16 diff (Section 2), the evidence (Section 3) and the gate
   (Section 4). T5-1-a, T5-1-b, T5-1-c and item 6 are decided (Kevin, 2026-10-13); Kevin sent the roster on 13 October (item 7).
2. **Jim:** merge this branch after `@security`'s verdict, logged in `references/security-decisions.log.csv`. Cut the
   release that contains it (open item 1), following `docs/operator/release-0.2.0.md`: name the commit, CI green,
   build the wheel offline, record its SHA-256 and the setuptools version, tag, verify. Then put that commit and hash
   in v16's `harness` block. **Done (2026-10-13):** #115 merged, v0.2.1 tagged, v16 re-pinned. **Done (2026-10-18):** v0.2.2 tagged (signed; Gemma 4 31B's snapshot, PR #150), v16 re-pinned to it. **Done (2026-10-19):** v0.2.3 tagged (signed; the `reasoning_reporting` evidence in the wheel), v16 re-pinned to it. "DRAFT" stays in the
   `version` line until the approvers agree; Kevin's roster is in v16 through the pin (v0.2.3).
3. **Kevin:** apply the analysis edit (open item 2) to `analysis/analyze.py` and `analysis/planner.py`. Switch the
   default configuration, so that `EXP1_CONFIG` is no longer needed, as at earlier re-pins:
   `ac_sim02.CONFIG_NAME = 'experiment1_v16.json'`. Both are drafted for Kevin in PR #123, with a planner check that
   the driver's configuration is the planner's.
4. **Jim, operator machine:** install the wheel (`docs/operator/install-0.2.md`, steps 3 and 4) into `.venv-exp1`
   with the decided interpreter, then confirm the identity:

   ```bash
   EXP1_FRAMEWORK=installed EXP1_CONFIG=experiment1_v16.json .venv-exp1/bin/python -I -c "
   import sys, hashlib; sys.path.insert(0, 'Projects/AgenticCapital/experiment1/sim')
   import ac_sim02 as S
   print(S.FRAMEWORK_SOURCE, S.CODE_ID['harness_head'])                        # installed <the declared commit>
   print('simulation_code', hashlib.sha256(S.canon(S.CODE_ID).encode()).hexdigest())
   print('config_sha256', hashlib.sha256(open(S.CONFIG_PATH, 'rb').read()).hexdigest())"
   ```

   Run the replay oracle on the release commit (it exports the committed tree; PLAN T5-1 "done when"):
   `python3 experiments/harness/t31_driver_acceptance.py oracle --all`. Then run the development control block into
   `results/`:
   `EXP1_FRAMEWORK=installed EXP1_CONFIG=experiment1_v16.json .venv-exp1/bin/python -I Projects/AgenticCapital/experiment1/sim/run_controls02.py`.
   Without `EXP1_FRAMEWORK=installed` the driver, run from a checkout, uses the checkout's framework.
   Its regression step compares every cell mean with `controls_v15.json`. The largest difference is expected to be 0
   under the 0.1 interpreter, and at most last-bit under 3.12 or later.
5. **Re-freeze the analysis.** First, Kevin, John and Jim approve Parts A to D with this amendment. The freeze marker
   is "never overwritten" (`os.link`), so the operator moves the 0.1 marker into the record first:
   `git mv Projects/AgenticCapital/experiment1/plan/ANALYSIS_FROZEN.json Projects/AgenticCapital/experiment1/plan/archive/ANALYSIS_FROZEN_v15.json`.
   Then:
   `EXP1_FRAMEWORK=installed .venv-exp1/bin/python -I Projects/AgenticCapital/experiment1/analysis/freeze_analysis.py`.
   Commit the new marker. The procedure is unchanged; only `analysis_code` changes, because the configuration and
   the analysis imports changed.
6. **The approval artifact.** Kevin, John and Jim each confirm the values printed in step 4. The operator then writes
   and commits `Projects/AgenticCapital/experiment1/plan/T5-1-APPROVED.json`:

   ```json
   {"item": "T5-1", "config_sha256": "<step 4>", "framework_commit": "<harness.commit>",
    "wheel_sha256": "<harness.wheel.sha256>", "simulation_code": "<step 4>", "date": "YYYY-MM-DD",
    "approvers": [{"name": "Kevin Vallier", "date": "YYYY-MM-DD"}, {"name": "John Schuler", "date": "YYYY-MM-DD"},
                  {"name": "James Caton", "date": "YYYY-MM-DD"}]}
   ```

   The artifact then needs its provenance. Either it reaches `origin/main` through the reviewed merge path, or Jim
   signs it in his own shell, with his private key never in the repository or an agent's environment:

   ```python
   import base64, json, sys; sys.path.insert(0, '.')
   from baseagent.production.identity import approval_signed_bytes
   from cryptography.hazmat.primitives.serialization import load_pem_private_key
   p = 'Projects/AgenticCapital/experiment1/plan/T5-1-APPROVED.json'; rec = json.load(open(p))
   key = load_pem_private_key(open('<Jim private key>', 'rb').read(), password=None)
   rec['signature'] = {'scheme': 'ed25519', 'key_id': 'jim-operator-2026-10',
                       'value': base64.b64encode(key.sign(approval_signed_bytes(rec))).decode()}
   json.dump(rec, open(p, 'w'))
   ```

   Then log `@security`'s verdict for execution.
**Recorded departures (2026-10-20, `references/security-decisions.log.csv`):**
- Step 6: John Schuler approved by accepting Kevin Vallier's and James Caton's approval as authoritative, verbally at
  the meeting of 19 October, rather than confirming the four values himself with the preflight (recorded in
  `T5-1-APPROVED.json`). He confirmed this in writing by email of 20 October
  (`integration/john-email-2026-10-20-t51-step10-written-confirmation.md`). In it he compared `config_sha256`, the
  commit and the wheel hash with the repository himself; he did not run the preflight, so for `simulation_code` he
  relies on Kevin Vallier's and James Caton's checks. The departure now covers only that.
- Step 7: Kevin Vallier, not the operator named elsewhere in this amendment, runs the paid runs on his own machine,
  using his own OpenRouter key and account. (Corrected 20 October: an earlier version of this line said one key and
  account shared with James Caton.) Conditions: log scope `exp1-t51-step13-14-operator-kevin-r2`, which supersedes
  `exp1-t51-step13-14-operator-kevin`.
- Step 7, the key: it passed once through Kevin's own Claude session while he set up the first run. Kevin keeps it
  for the campaign rather than rotating it (James Caton's decision, 20 October).
- Step 7, who starts the paid stages: Kevin's Claude may start them in a Terminal that Kevin opens and loads with the
  key himself, in Part B's order, stopping at any refusal. Kevin approves each plan. The bar on reading the key there
  is an instruction, not enforced.
- Section 1, who sees results: each stage's full records are committed to the branch `exp1/t51-results` when the
  stage completes, where James Caton and John Schuler may see them. `main` takes only the accounting records (each
  model's state, screen results and plans) until the last paid run; one pull request then merges the outcomes into
  `main`. During the campaign, agents read only those accounting records (a partial release of D9 asked for by Kevin;
  John's concurrence to be recorded).

7. **Execution (paid), in the order of Part B.** Per model: a new cohort, screens, pilot, plan and `approve_plan`
   (under decision T5-1-b). "Main-run plans are approved by Kevin; John's approval is not required (decided at the
   meeting of 19 October)." Then the confirmatory runs, and the final comparator block:
   `EXP1_FRAMEWORK=installed EXP1_CONFIG=experiment1_v16.json .venv-exp1/bin/python -I Projects/AgenticCapital/experiment1/sim/run_controls02.py --final`
   (the gate refuses a checkout framework), which writes to
   `results/final/` and never overwrites.

## 7. Deferred after T5-1

* **Split `baseagent/production/identity.py`** (@code-hygiene). It now holds the 0.1 identity, the 0.2 identity, the
  installed-distribution checks and the T5-1 gate. Splitting it would move code inside the identity's own import
  closure, and so change `simulation_code`, so it is deferred until T5-1 has run. It then needs a release of its own.
