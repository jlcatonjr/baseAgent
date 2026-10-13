# Experiment 1 on baseAgent 0.2: what I need from you before the final runs

*To Kevin Vallier and John Schuler, from Jim Caton. 2026-10-13, under decision D26.*

## 1. In short

Every change the integration plan makes before the final runs is merged and tested (D21, D26); what remains is the
final runs themselves (T5-1) and the items that follow the release of results (T5-2, T5-3, and T5-5 if a study needs it). Experiment 1 can move to baseAgent v0.2.1
for its final runs, and nothing paid can start until you both approve: the code refuses every paid run until a
committed approval file names you both (amendment T5-1, Section 4).

What I need, in one list. Numbers refer to Section 2.

| # | Who | What | Blocks |
|---|---|---|---|
| 1 | Kevin | The roster: llama's replacement and gemma's place (D36) | the final configuration and the approval file |
| 2 | Kevin | Part C: the dollar allocation and four spending points (D35) | paid runs |
| 3 | Kevin | Sign-off on PR #123: the analysis edit, the v16 default, the end-to-end rehearsal, the operator script, one Jev profile | the re-freeze |
| 4 | Kevin | Approval of the 0.2 code identity (T3-1, T3-2) | the approval file |
| 5 | Kevin | Approval of the v15 specification and the market that reproduces your record (T1-6, T2-1, T2-2, T2-10) | the approval file |
| 6 | Kevin | numpy and scipy for the analysis: no objection to the locked versions, and whether they enter the analysis identity | the re-freeze |
| 7 | Kevin and John | Amendment T5-1 with its Part C addendum, and re-approval of Parts A to D | the re-freeze |
| 8 | Kevin and John | Two texts: the paper's Software subsection (T1-1) and the preflight proposal (T1-4) | nothing on the critical path |
| 9 | John | Whether your Bayesian plan joins the re-freeze (D34) | the re-freeze, if yes |
| 10 | Jim, Kevin and John | Closing the port timebox (D22) | nothing; it is moot |

A reply can be one line per item, in the format given under each item.

## 2. Decisions and approvals

### 1. Kevin: the roster (D36)

- **What.** llama is replaced, and gemma's place is open (amendment Section 1). I need the model and its provider
  endpoint for each place you fill.
- **Why it matters.** The roster goes into `config/experiment1_v16.json` before the approval file is written, because
  that file binds v16's SHA-256. Until then v16 carries v15's roster, and the paid gate refuses in any case. A new
  model also has no price in Part C until its endpoint is named and snapshotted (Part C addendum, Section 5).
- **Options.**
  - llama's place: the model and endpoint you choose.
  - gemma's place: (A) keep the current gemma entry; (B) a replacement you name; (C) leave the place empty, so the
    roster has one model fewer.
- **Reply:** `1: llama -> <model, endpoint>; gemma -> A | B <model, endpoint> | C`

### 2. Kevin: Part C, the dollar allocation and four points (D35; `spec/AMENDMENT-T5-1-PART-C-ADDENDUM-draft.md`)

Under T5-1-b (your answer, D31), every model needs a new cohort, new screens at both temperatures, a new pilot and a
newly approved plan on 0.2. The addendum counts the calls for that package. It gives no new prices; the dollars are
yours to set (D35), and the pilots are paid by you and John (D31).

**Call counts per model (addendum Sections 3 and 4).**

| Bound | Chat model | Decisions-only model (jev-1.13) |
|---|---|---|
| Expected, with Part C's 5% allowance | 83,243 | 82,991 |
| U1: successful calls, the protocol ceiling | 150,480 | 150,240 |
| U1 with the 5% allowance | 158,004 | 157,752 |
| U2: attempts, if the pilot runs with a 3,600 per-run cap and each screen completes in one pass | 181,440 | 180,720 |
| U3: attempts with no operator cap | no finite bound | no finite bound |

For N_c chat models and N_d decisions-only models (0 or 1), the expected total is 83,243 N_c + 82,991 N_d.

**At Part C's stated prices (addendum Section 5),** for the models whose place is not in question. Prices are checked
again before any purchase, and the addendum notes a disagreement in Part C about which snapshot they come from
(Section 6, item 9).

| Model | Expected, with the 5% allowance | At U1, with the 5% allowance (approximate) |
|---|---|---|
| gpt-4o-mini | $7.46 | $13.97 |
| gemini-2.5-flash-lite | $4.97 | $9.31 |
| jev-1.13 | $3.93 | $7.38 |
| llama's replacement; gemma's place | no price until the endpoint is named | no price |

These are the T5-1-b package only. Whether it is additional to Part C's existing per-model core depends on which 0.1
work was carried out, which the addendum does not read (exposure rule; addendum Section 1). You know which applies.

Five answers are needed. They are spending controls, so I give the options and their consequences without a
recommendation. (The addendum, as drafted, recommends a 3,600 cap and a ceiling; I leave that to you.)

- **2a. The dollar allocation.** Per model or in total.
  Reply: `2a: <amount per model, or a total>`
- **2b. The pilot's per-run cap** (addendum Section 3.2, Section 6 item 2). The code default is none:
  `run_pilot(..., max_calls_per_run=None)` (`llm_runner.py:1584`). Part C's other market phases use 3,600
  (`analysis/planner.py:237`). v16 has no key for it.
  - (A) 3,600, as the other phases: U2 becomes a bound enforced in code.
  - (B) another value you set.
  - (C) none: the pilot's attempts are bounded only by a call ceiling, the allocation, the 5% reporting rule, or the
    operator stopping.

  Reply: `2b: A | B <value> | C`
- **2c. A per-model call ceiling** (Section 6 item 3). Neither v16 nor Parts B and C set one.
  - (A) a ceiling per model, at the value you give. Every run must then have a cap (`llm_runner.py:881-895`), and
    screen calls count against the ceiling one attempt at a time (`llm_runner.py:760-762`).
  - (B) no ceiling: U3 applies.

  Reply: `2c: A <value per model> | B`
- **2d. Where the 0.2 cohorts open** (Section 6 item 4). A model directory's ledger counts every record in it,
  earlier cohorts included.
  - (A) new model directories: the 0.1 calls and dollars do not count against the 0.2 ceiling and allocation.
  - (B) the 0.1 model directories: they do.

  The call counts are the same either way; what changes is how much allocation is left.
  Reply: `2d: A | B`
- **2e. Headroom for reservations** (Section 5). The allocation is enforced against reservations, not against
  Part C's estimate. A chat pilot attempt reserves about 4 x 563.46 + 64 ≈ 2,318 input tokens: about four times Part C's
  input-token estimate per call. Three kinds of attempt keep their full reservation (no receipt, an error the
  mediation layer did not deny, a receipt with an unreported priced component; `llm_runner.py:369-384`). Requests in
  flight also hold reservations: one per worker, 4 workers per model (Part D, D1).
  - (A) size the allocation to cover the reservations over the bound you choose in 2b and 2c.
  - (B) size it to Part C's estimate, accepting that the coordinator may refuse requests while attempts are failing,
    before the estimate is reached.
  - (C) another basis you set.

  Reply: `2e: A | B | C <basis>`

### 3. Kevin: sign-off on PR #123, the hand-back package (amendment Section 5, item 2, and step 3)

- **What.** One draft PR with everything that touches your files or your procedure:
  - **the analysis edit:** `analyze.py` and `planner.py` on v16 and the installed 0.2 framework;
    `planner.simulation_code()` imports `ac_sim02` and refuses if the driver's configuration is not the planner's;
  - **the default configuration switch** (step 3): the driver defaults to v16;
  - **an offline end-to-end rehearsal** (`tests/test_t51_e2e.py`) of the whole paid pipeline on 0.2, for a chat model
    and for Jev: screens, conformance gate, pilot, plan, `approve_plan`, confirmatory, robustness, extensions, finer
    grid, reversed menu, then `analyze_directory`, with the final comparator block made by `run_controls02.py --final`
    itself; scripted backends only, no paid or network call. It passes in full (37 tests, about 48 minutes) and in
    CI's fast mode. It found no bug in the framework, the driver or your analysis files; the only refusals are the
    designed ones (the gate without the approval file; no temperature-zero variant for Jev);
  - **an operator script** (`experiments/harness/t51_run_model.py`) that runs the per-model sequence one stage at a
    time and computes the planner's arguments from the records; every paid stage runs the gate first, and it has
    no offline route;
  - **one Jev profile** (`ac_sim02.jev_profile()`): the decisions-only model's profile was spelled out in several
    places, two 0.1-era scripts with an older instruction that the production layer would refuse; 0.2 now has one
    definition, from v16's instruction.
- **Why it matters.** Without the `ac_sim02` change a 0.2 pilot would be checked against the 0.1 identity. The edit
  moves `analysis_code` on purpose; it is re-frozen anyway. The decision procedure (`analysis.py`,
  `config/analysis_v6.json`) is untouched, and `freeze_analysis.py` was not run.
- **Tests.** `test_analysis.py` passes 33 of 33; the 0.2 suites pass. `test_the_analysis_identity_is_unchanged`
  (in `tests/test_reasoning_breach.py` and `tests/test_failure_labels.py`) fails until the re-freeze updates its
  expected value; that is expected.
- **One disclosure.** While standardizing Jev, a broad repository search printed four lines from
  `results/final/controls_final_v1x.json`; each held only the hash of the Jev endpoint snapshot file, no outcome.
  It is recorded in the security log, and searches now exclude `results/`.
- **Options.** (A) merge as drafted; (B) merge with changes you name; (C) do not merge.
  My recommendation: A.
- **Reply:** `3: A | B <changes> | C`

### 4. Kevin: approval of the 0.2 code identity (T3-1, T3-2)

- **What.** The code identity changes from the 0.1 schema to `exp1-code-identity/0.2` (amendment Section 1). It
  hashes the driver, the prompts, the configuration and the three science scripts; the framework version; every
  framework module in the static import closure; the uniformity manifest, its policy pin and the endpoint snapshots;
  and `harness_head`, the installed commit. T3-2 makes an installed wheel carry the same identity as a checkout at the
  same commit, and refuses editable installs, wrong wheel hashes and modified files
  (`experiments/harness/evidence/t32_installed_identity_2026-10-12.json`).
- **A disclosure.** `@security`'s verdict on T3-1 (#105) required your approval before merge. #105 was merged on
  2026-10-12 without it, under D26, and the condition is recorded as unmet at merge and deferred to this report
  (`references/security-decisions.log.csv`, rows at 2026-10-12T23:00:01Z and 2026-10-13T11:08:24Z). No paid run on
  the 0.2 driver is possible before your approval: the gate enforces that in code.
- **What you approve now** is the identity's design. Its values (`simulation_code`, `config_sha256`) are fixed only
  after the roster is in v16; you confirm them at the approval file (Section 4 below, step 10).
- **Options.** (A) approve; (B) approve with changes you name; (C) do not approve. My recommendation: A.
- **Reply:** `4: A | B <changes> | C`

### 5. Kevin: the v15 specification and the market that reproduces your record (T1-6, T2-1, T2-2, T2-10)

- **What.** The plan assigns these to you for this report (PLAN.md, Section 6):
  - T1-6, the v15 specification `docs/specs/cda-v15.spec.md` with its test vectors (#95);
  - T2-1 and T2-2, the v15 period rules and strategies (#99, then in `models/cda`; moved to `baseagent.markets.cda`
    in T2-8, #107);
  - T2-10, the evidence that it reproduces your control record (#101):
    `experiments/harness/evidence/cda_v15_conformance_2026-10-12.json`, all 44,000 control runs, 0 mismatches.
- **Why it matters.** The 0.2 driver runs on this market instead of `models/zi_traders.py` with its four
  workarounds.
- **Options.** (A) approve; (B) approve with changes or questions; (C) do not approve. My recommendation: A.
- **Reply:** `5: A | B <points> | C`

### 6. Kevin: numpy and scipy for the analysis (amendment Section 5, item 11)

- **What.** The wheel is installed without dependencies, but `analyze.py`, the planner, `screen02.py` and
  `diagnostics02.py` import numpy and scipy. **My decision:** the newest releases past a 14-day cooldown, checked for
  known vulnerabilities and installed locked by hash. That is **numpy 2.4.6 and scipy 1.17.1**, the newest releases
  with Python 3.11 wheels for macOS arm64 (numpy 2.5 and scipy 1.18 publish none); OSV lists no known vulnerability
  for either. The lock is `requirements-exp1-analysis.txt`, and the preflight refuses any other installed version.
- **The control-only check.** For each of the 42 (arm, world, cap) groups in the control record, 60 even-seed runs
  stand in for an LLM cell and the odd-seed runs are the comparator, and the analysis's own `three_way` (efficiency, and price error) and `price_discovery` run at their
  defaults (B = 9,999, seed 20261001). The locked set (Python 3.11.15, numpy 2.4.6, scipy 1.17.1) and the set I had
  before (Python 3.12.7, numpy 1.26.4, scipy 1.13.1) give **identical classifications and identical numbers** in all
  126 contrasts over 42 cells (`experiments/harness/evidence/t51_analysis_versions_2026-10-13.json`). It uses control
  data only, so it is a stand-in, not the confirmatory analysis.
- **Your questions.** Do you object to these versions? And should the numpy and scipy versions enter the analysis
  identity? Today `analyze.py` records them in each run's `runtime` field (line 699), but the frozen `analysis_code`
  does not bind them.
  - (A) yes: the freeze binds them, and `analysis_code` changes with them.
  - (B) no: they stay recorded per run, as now.

  My recommendation: A, so that the frozen identity names the libraries the analysis ran on.
- **Reply:** `6: versions OK | <objection>; A | B`

### 7. Kevin and John: amendment T5-1, its Part C addendum, and Parts A to D

- **What.** Approve `spec/AMENDMENT-T5-1-0.2.0-draft.md` and `spec/AMENDMENT-T5-1-PART-C-ADDENDUM-draft.md`, and
  re-approve Part A (draft v3.5) and Parts B to D (draft v0.14) with them. This comes before the re-freeze
  (amendment Section 6, step 5).
- **What the amendment changes.** The code that runs the procedure, not the procedure. Every world, arm, cell, seed
  block, the screen's design and pass rule, the prompts, the decision rules, the allocations and the call caps are
  unchanged. v16 differs from v15 in exactly three values: the version line, the per-trader budget
  (`llm.trader_budget_paid`, 100) and the framework pin (`harness`, including `python` 3.11.15).
- **Two edits to your Parts** that the addendum found (Section 6, items 8 and 9), for you to make or decline:
  - Part A, line 582: "Paid runs set no per-trader budget." Under v16 they do (100; T5-1-c).
  - Part C: C2 says its prices are from the snapshots at `harness-a12-v3`; its head note says `harness-a12-v5`.
- **Options.** (A) approve; (B) approve with changes you name; (C) do not approve. Each of you replies.
- **Reply:** `7: A | B <changes> | C`

### 8. Kevin and John: two texts (T1-1, T1-4)

- **T1-1, the paper's Software subsection** (#97; `paper/manuscript.Rmd`, lines 361 to 379, with the revision note at 381 to 384). It names baseAgent
  0.1.0 (`281a8de`) and says model calls are mediated and sealed, not sandboxed. It notes that it must be revised when
  Experiment 1 moves to 0.2; that revision to v0.2.1 is pending until the final runs' pin is approved.
  Options: (A) approve the text; (B) approve with changes; (C) do not approve.
- **T1-4, baseAgent's check runners in the preflight** (#98;
  `integration/preflight-baseagent-checks-2026-10-12/README.md`). Two offline checks (`baseagent.checks.manifest`
  and `baseagent.checks.drift`), both PASS on v0.1.0. The runbook is yours, so nothing in it was changed. The
  proposal's commands are written for the 0.1 nested checkout; if you adopt it, I restate them for the installed
  v0.2.1 wheel.
  Options: (A) adopt; (B) adopt with changes; (C) decline.
- **Reply:** `8: T1-1 A | B | C; T1-4 A | B | C`

### 9. John: your Bayesian plan (D34)

- **What.** If it is ready in time, it is frozen in the same re-freeze as the 0.2 analysis; otherwise it is frozen
  later under its own amendment.
- **Options.** (A) it joins the re-freeze, and you send it with your reply to item 7; (B) it is frozen later, under
  its own amendment.
- **Reply:** `9: A | B`

### 10. Jim, Kevin and John: close the port timebox (D22)

- **What.** D22 kept the port gate with a timebox: a port or the Wasm component not conformant by an agreed date
  would come to the three of us. No date was set (PLAN.md, Section 12).
- **Why it is moot.** Every port conforms. C, C++, Rust, Julia, Endo.js, the Wasm module and the Python reference each
  reproduce all 44,000 control runs at draw level and the 132 saved streams by replay, with 0 mismatches
  (`experiments/harness/evidence/cda_v15_port_*_2026-10-13.json`, verdict PASS).
- **Proposal.** Close D22 with no date. The conformance check keeps running in CI on every pull request (a subset)
  and nightly (the full record).
- **Reply:** `10: close | keep <date>`

## 3. What is done

| Item | State | Where to check |
|---|---|---|
| The integration plan | 37 of 41 items done; T5-1, T5-2, T5-3 and T5-5 open | `integration/baseagent-integration-plan-2026-10-12/data/item-status.json` |
| v0.2.0 | annotated tag on `a7815c5`; the wheel rebuilt offline from `git archive` reproduces SHA-256 `b83805d49b60b88fd384591b4f9538511c00f6743eb664ac1a8065f66ebea28c` | D30 |
| v0.2.1, the release the final runs pin | annotated tag on `c420114626a2a96b83f2cbfa86d0888399293243`, merged through #115 (merge `941ad7d`); wheel `baseagent-0.2.1-py3-none-any.whl`, built twice offline, both SHA-256 `8748a5f46a3f0b5e65377bd64804e083f442e22460b673f841f632d3303fbfe7`; v16 pins it (#118) | D32; amendment Section 3.3; `config/experiment1_v16.json` |
| The 0.2 driver against your control record | all 44,000 control runs and all 132 saved streams replayed through `ac_sim02`, 0 mismatches; re-run on the v0.2.1 tag, PASS | `experiments/harness/evidence/t31_driver_acceptance_2026-10-12.json`; `integration/baseagent-integration-plan-2026-10-12/evidence/T3-1-closure-2026-10-13.json` |
| The market against your control record | all 44,000 runs, 0 mismatches | `experiments/harness/evidence/cda_v15_conformance_2026-10-12.json` |
| Every port and the Wasm module | 44,000 runs and 132 streams each, 0 mismatches (evidence at `bc26e44`). The nightly full-record run 38352090033 (on `01f6749`, before v0.2.1) passed all seven; the port sources, the conformance harness and the v15 specification are unchanged from `01f6749` to v0.2.1 | `experiments/harness/evidence/cda_v15_port_*_2026-10-13.json`; `.github/workflows/conformance.yml` |
| Linux full-record nightly on a v0.2.1 commit | the last nightly (run 38352090033, on `01f6749`) passed all seven; the port code is unchanged to v0.2.1. The first nightly on a v0.2.1 commit runs tonight, and I will confirm it | `.github/workflows/conformance.yml` |
| Scripted LLM runs (no model called) | on the v0.2.1 tag, 1,756 distinct prompts byte-identical to v0.1.0's; LLM-A, LLM-B and LLM-B-U journals identical record for record, apart from wall time, latency and the start event's identity | `T3-1-closure-2026-10-13.json`; amendment Section 3.3 |
| The 0.2 control script against the 0.1 record (10 seeds per cell, zero spend) | Python 3.11.15: 440 of 440 rows, 132 of 132 streams and 44 of 44 cell summaries equal, bit for bit. Python 3.12.7: events, trades and trace hashes equal, but 123 rows differ in the last bits of three float measures (at most 4.0e-16 relative) and 8 of 44 cell summaries are equal. The cause is Python 3.12's compensated `sum()` over floats | `experiments/harness/evidence/t51_controls02_dev_v021_2026-10-13.json`; amendment Section 3.2 |
| The analysis's dependencies | numpy 2.4.6 and scipy 1.17.1, locked by hash; identical classifications and numbers on the control data against numpy 1.26.4 and scipy 1.13.1; the preflight passes in a scratch Python 3.11.15 environment installed offline by the documented route | `requirements-exp1-analysis.txt`; `experiments/harness/evidence/t51_analysis_versions_2026-10-13.json` |
| The paid gate | refuses every paid entry point until the approval file is committed and verified, the interpreter is exactly 3.11.15, and the installed wheel and identity match; covered by `tests/test_t51_prep.py`, and a mutation check removed each of the four main checks in turn and the tests caught each | amendment Section 4 |
| `@security` | verdicts logged for the T5-1 gate (#115), the re-pin to v0.2.1, the operator preparation (#121), the analysis dependencies and the draft analysis edit (#123, draft only; a fresh review is needed before merge) | `references/security-decisions.log.csv` |

**What you have already decided.** Kevin, 2026-10-13 (recorded as D31): new screens, a new pilot and a new plan
for every model on 0.2 (T5-1-b), paid by Kevin and John; Python 3.11 (T5-1-a); a per-trader budget of 100 successful
calls per run (T5-1-c; D28 left that choice to Kevin); the screens keep the 240 prompts from `events_v11` (the amendment's item 6).

**What I have decided** (`integration/baseagent-integration-plan-2026-10-12/data/decisions.json`; open to your
objection): all changes are integrated before the final runs, and the 0.1 record stays frozen at v0.1.0 (D21);
cross-port checks at T5-1 cover control runs and scripted fixtures only (D23); your approvals are collected here
before T5-1 runs (D26); Python 3.11 is pinned to exactly 3.11.15 (D33); v0.2.1 is the release the final runs pin
(D32); numpy and scipy are the newest releases past the cooldown (D39; item 6 above).

## 4. What happens after your replies

From `docs/operator/t5-1-final-runs-checklist.md`. Steps 1 to 12 spend nothing and call no model.

| Step | Who | What |
|---|---|---|
| — | Jim | Put the roster into v16 (item 1); after #123 is merged (item 3), the default configuration switch |
| 1 to 6 | Jim | A clean checkout of `main`; Python 3.11.15; the v0.2.1 wheel, hash-checked, into `.venv-exp1`, with numpy and scipy as locked; the read-only preflight and the identity check, which print `simulation_code` and `config_sha256` |
| 7 | Jim | The replay oracle on the release commit |
| 8 | Jim | The development control block into `results/` (never overwrites) |
| 9 | Jim, after items 3, 6 and 7 | Re-freeze the analysis; the 0.1 freeze marker is archived, not overwritten |
| 10 | Kevin, John and Jim, then Jim | Each of us confirms the printed values; I write and commit `plan/T5-1-APPROVED.json` naming all three approvers. No agent creates it |
| 11 | Jim | Its provenance: merged to `origin/main`, or signed with my key in my own shell; the preflight re-run against the confirmed values |
| 12 | `@security` | The verdict for execution, logged before any paid call |
| 13 | Jim | Per model, paid: a new cohort, screens at both temperatures, a new pilot, a new plan, `approve_plan`; then the confirmatory runs |
| 14 | Jim | The final comparator block, into `results/final/` (never overwrites) |
| 15 | Jim | Close-out: the runs recorded in the amendment |

## 5. What this report does not contain, and why

- **No pilot, screen or LLM-arm outcome, and no figure derived from one.** The exposure rule (D9) keeps me unexposed
  to them until you release the results, and this report too. Every check above uses only the control runs and
  scripted fixtures. The call counts come from the protocol, the configuration and the code, not from any record.
- **No LLM-arm replay.** LLM-arm records join the cross-port checks only after you release the results (T5-2, D23).
  The companion report on cross-port reproduction (T5-3, a draft on `main` at
  `paper/companion-cross-port-reproduction/REPORT-draft.md`) waits for that release for its LLM-arm
  section.
