# E2-12 and E2-5's per-cell machinery: the confirmatory runner (design, draft 1)

**Status:** a design for review, 23 November 2026, baseagent-3c (Experiment 2 lane). It builds the code half of X23's
design (`DESIGN.md` §4.1–4.4, §4.6). The PI's open choices (Q1–Q5) change only configuration values and the
analysis, not this code.

**Why now.** The operator's instruction (Jim, in session, 23 November 2026): every item the production battery needs
ships in v1.3.0; anything that misses the release freeze F goes into a later 1.3.0 release candidate.

**Rests on:**
- X18 (reasoning off for the confirmatory cells);
- X23 as decided on 20 November (effort low on the two no-rules choose cards, the same runs per cell);
- X24 (the approvers are the PI and the operator);
- `@security`'s conditions 1–7 on X23's design (21 November);
- the code on `dev/main` at `d1c51828`.

## 1. What a confirmatory run needs, and what is missing today

The paid gate already exists: `identity.require_paid_exp2` checks the approval, the card pins, the interpreter, the
renderer, the wheel and the code identity on every client build. What it lacks:

| need | today |
|---|---|
| an entry point | none: only the planning pilot has one (`exp2_pilot.py`) |
| a dry-run plan whose hash the approval names | none: the approval binds the config, not the blocks |
| a ledger that makes `spend_cap_usd_per_run` a hard stop | none: the cap is only checked to be positive (`identity.py:787`) and stamped on the start event (`ac_sim_exp2.py:245`) |
| the reasoning-off verdict | pilot path only (#467); `run_block` passes `gate=None` on the confirmatory path |
| per-cell settings | one setting for the whole plan |
| the served-provider check on each reply | pilot path only (`_paid_pilot.check_served`) |

**The packaging constraint.** Confirmatory runs use the installed wheel (`EXP2_FRAMEWORK=installed`; the approval binds
its sha256). The wheel holds `baseagent` and `augment` only (`pyproject.toml`). The pilot's ledger
(`experiments/exp2/_paid_pilot.py`), K2's worst-case formula (`experiments/harness/k2_preflight.py`) and the spend
arithmetic (`experiments/harness/_live_spend.py`) are not in it. So the confirmatory path gets its own small module
in the wheel.

## 2. The configuration (it stays a draft)

- **`settings`**: the one table of each setting's `reasoning` and `max_tokens`, which every runner reads. Its values
  are `_paid_pilot.SETTINGS`' today: `none` (effort none, 64), `low` and `medium` (4,096). `_paid_pilot.SETTINGS` is
  read from it, so the X10, X22 and X15 runners and the confirmatory runner can't disagree.
- **`setting`** on every cell. The eight existing cells get `"none"` explicitly.
- **The two X23 cells**, as decided on 20 November: `LC-0-L` and `LU-0-L` (seam `cda.zi.choose`, no extras, setting
  `low`, family `secondary (X23)`). If the PI chooses the rules-stated cells too (Q2 ii), `LC-R-L` and `LU-R-L` are
  added the same way, as a configuration change.
- **`llm.model`**: the model, its endpoint pin and the provider name every reply must carry (`openai/gpt-6-luna`,
  `openai`, `OpenAI`), so the gate's served check reads hashed configuration, not a constant in `experiments/`.
- **`harness.approval.required_approvers`**: `["PI", "operator"]` (X24).
- **`harness.approval.signature_keys`**: `opr-2026-11` (OD10), in place of the frozen `jim-operator-2026-10`.
- `draft` stays `true` and `pending_decisions` stays as it is. Clearing them is the battery freeze (E2-4).

## 3. Per-cell settings and profiles (X23 §4.2)

- `cell_setting(label)`: the cell's `setting`, which must name a row of `settings`. An unknown cell, or a cell without
  a setting, is refused.
- `cell_profile(label)`: the manifest's core profile for `llm.model` with only `reasoning` and `max_tokens` replaced
  from the cell's setting. The core profile comes from the uniformity manifest through `conformance.load()`, which
  reads the wheel's `_harness/` copy when installed.
- The none cells' profiles are byte-identical to today's single profile (`@security` condition 7; tested).
- Each runner's client factory takes the label and builds from `cell_profile(label)`. The label comes from the
  block's schedule, never from `run_info`.

## 4. The gate, per cell, on both paths (`@security` conditions 1 and 2)

One base class, `_CellGate`, holds what the pilot and the confirmatory gates share:
- **Pricing.** One refusing backend per setting, built from that setting's profile. `before_request` prices each
  request with the calling cell's backend and `max_tokens`, so a 4,096-token call reserves its own worst case.
- **The verdict.** `_reasoning_off(cell)` is true for a `none` cell, false for a reasoning-on cell, and true for an
  unknown cell (fail-closed: the check stays on). The cell comes from `run.run_info['cell']` on a live call. On a
  resume it comes from the journal's own start record, never from the caller (b3's note, 21 November).
- **Breach.** A reasoning breach stops the runner, as in #467: a halt record in the journal, then
  `LR.ReasoningBreach`, and a journal holding one is never resumed.
- **Served.** Every successful receipt must be served by `llm.model`'s provider and model. Anything else stops the
  run.

`PilotGate` becomes a `_CellGate` with the pilot's fixed ledger. `ConfirmatoryGate` is a `_CellGate` with the
per-run ledger (§5).

## 5. The per-run ledger: `baseagent/production/spend.py` (`@security` condition 5)

- **`worst_case(snapshot, pin, body, max_tokens)`**: K2's formula, with its prompt-overhead constant. A test checks
  that it equals `k2_preflight.worst_case` on every cell's first card.
- **`committed`, `over_cap`, `settled_cost`**: `_live_spend`'s arithmetic. A test checks that they agree with it.
- **`RunLedger(path, cap)`**:
  - an append-only JSONL file under an exclusive lock;
  - each attempt reserves its worst case under its run's key (`b<block>/<cell>`) before the transport may be used, and
    is refused when the run's committed spend plus the reservation would pass the cap;
  - it settles at the reported cost, or keeps the reservation;
  - a resumed run continues its own key, so a resume can't reset its spend.
- **Where it lives:** the main checkout's `tmp/exp2-confirmatory/<plan sha12>/ledger.jsonl`, found through git's common
  directory, as the pilot's ledger is. That makes it one ledger per plan, for every process and worktree on the
  machine.
- **`read_env_key(path)`**: reads the key from `.env`, as `_live_spend.read_env_key` does. It is used only after the
  gate passes.

**A cap hit** is a budget stop. The gate marks itself capped, so `run_block` does not resume that run, and the runner
stops before the next block. The run is recorded as stopped at the cap, so its block is incomplete (X17). A per-run
cap hit means a run cost more than the approval allowed. The operator looks at it before anything else runs.

## 6. The plan, the approval and the entry point

- **`confirmatory_plan(blocks)`** records:
  - the item `EXP2` and the namespace `confirmatory`;
  - the config and code-identity hashes, and the hashes of the files that bound the spend (`spend.py`,
    `openrouter.py`, the endpoint snapshot);
  - the blocks and their seeds, the cells and the required arms;
  - each cell's setting, profile and worst case a call;
  - the calls and attempts a run can make, the per-run cap, the number of LLM runs, and the plan's worst-case total
    (the cap times the LLM runs).

  Its `plan_sha256` is the hash F's diff-gate check 2 compares.
- **The approval:**
  - `EXP2-APPROVED.json` must name `plan_sha256`;
  - `confirmatory_run` refuses an approval that doesn't, or names another plan;
  - every client build recomputes the plan, after `require_paid_exp2` passes, and refuses if its hash has changed.

  The approval's other fields are unchanged: `require_paid_exp2` already binds the config's hash, the commit, the
  wheel, the code identity, the card pins, the Python and renderer versions, and the cap. No agent writes the approval.
- **The scope.** While `CONFIRMATORY_SCOPE` is set, a run must be one of the plan's blocks on its own confirmatory
  seed. While it isn't set, a confirmatory-namespace run with a production client is refused. This mirrors the pilot's
  C7.
- **`exp2_confirmatory.py --blocks 1-N [--live]`** follows the pilot's sequence:
  - the dry run prints the plan, its worst case and its hash, and reads no key;
  - `--live` refuses without a terminal, then runs the gate (`require_paid_exp2` and the plan check), and only then
    reads `.env`;
  - journals go to `tmp/exp2-confirmatory/<sha12>/journals/`, with a summary file beside them;
  - the runner itself makes no confirmatory call until the configuration is no longer a draft.

## 7. What stays as it is

- The primary cells' cards, seeds and goldens.
- `require_paid_exp2`'s checks and order.
- The X10 and X22 runners' behaviour, except that their settings come from the configuration (their plan hashes change
  because `gate_sources` adds the configuration, `@security` condition 3).
- Experiment 1's paths.

## 8. Tests (with mutation checks)

- Settings and cells round-trip; an unknown cell or setting is refused; the none cells' profiles are byte-identical.
- Mixed-plan reservation: a low cell reserves its 4,096-token worst case.
- The per-cell verdict on both paths, with the cell taken from the journal on resume: a breach in a none cell stops
  the run; reasoning in a low cell doesn't.
- The probe (X23 §4.4): a reply carrying reasoning, sent through the confirmatory path in a none cell, is recorded as
  a breach.
- The ledger: a per-run cap stops at the cap; a resume continues the run's spend; two processes share one file.
- `spend.worst_case` equals K2's, and the arithmetic equals `_live_spend`'s.
- The plan hash changes with any setting, cell, block or gate source.
- The approval without the plan's hash is refused.
- The entry point: the dry run reads no key; `--live` without a terminal is refused before the gate.

## 9. Open for the PI (not blocking this build)

- **Q1–Q5** (X23 `DESIGN.md` §2).
- **A confirmatory reasoning breach.** This design stops the runner (fail-closed). Experiment 1 instead sets the run
  aside and reruns it. The PI chooses; the code change is small either way.

## 10. Draft 2: what the reviews changed (23 November 2026)

Reviews of draft 1: `@security` CONDITIONAL PASS (conditions S1–S11), `@abm-methodology-expert` (B1–B2, M1–M3,
m1–m3), `@adversarial` (A1–A6). Where this section and §1–9 differ, this section holds.

**The gate can't be left out** (S1, S2; HIGH).
- `llm_runner.require_verified` refuses an Experiment 2 production client unless a pilot or confirmatory scope is
  set. With the confirmatory scope it calls a new `identity.require_confirmatory_exp2`, which runs
  `require_paid_exp2` unchanged, then recomputes the plan and requires the approval's `plan_sha256` to equal it. That
  happens on every client build.
- `paid_client_for` goes.
- `Run` refuses a production client unless its gate is a `_CellGate`, on every namespace. So does a resume, because a
  resumed run is a `Run`. Every production run is checked against the scope and seed.

**The transport is armed** (S3; HIGH). `llm_runner.client_for` takes an optional `permit`, an object with
`consume()`. Its sealed backend's transport calls `permit.consume()` before each call, so a call without a reservation
is refused at the transport. The client stays a production one. `RunLedger.reserve` arms one permit, and it is never
accumulated.

**The signature key** (S6; HIGH). Experiment 2's `signature_keys` becomes `{}`. Its approval must then be on
`origin/main` (`approval_provenance`), which B10's approval will be, by the operator's merge. That removes both the
frozen key and the self-minting route for Experiment 2. Two things are reported to `@security` as separate findings,
not changed here:
- the same route in `_signed` for Experiment 1's signed approvals;
- `opr-2026-11.pub.pem` not yet being on `dev/main`, which arrives with the main → dev/main sync (E2-9).

**One source for the arithmetic** (S5). `baseagent/production/spend.py` holds the worst-case formula and the
committed, over-cap and settled-cost arithmetic. `k2_preflight.worst_case` and `_live_spend`'s three functions import
from it, so no copy can drift.

**The ledger** (S4, A5, A6, M1).
- One file per item (`EXP2`): the main checkout's `tmp/exp2-confirmatory/ledger.jsonl`. The checkout is found from the
  configuration's real path (git's common directory), and the run is refused if that isn't the checkout the identity
  verified. Entries are keyed `<plan sha12>/b<block>/<cell>`.
- **Enforced:** each cell's per-run cap, and the plan's total.
- **Refused:** a reported cost above its reservation (a halt), and a missing ledger when the plan's journals exist.
- It raises `spend.Refused`, an ordinary exception, not `SystemExit`.
- `flock` holds on one machine only.
- A cap hit abandons the current block. The block is reported separately and not rerun. After the operator's review, a
  fresh invocation of the same plan runs only the blocks whose folders don't exist. Every block's folder is written
  once.

**Caps per setting** (B2, A3). Each settings row has `cap_usd_per_run`.
- The plan refuses a cap below that setting's worst-case run, or above `spend_cap_usd_per_run`.
- `spend_cap_usd_per_run` is still the approval's bound (`require_paid_exp2`, unchanged).
- A cap hit is therefore a fault in the arithmetic or the provider, never a stop that depends on the data.

**Families** (B1, A2). Each cell has a `family`.
- `required_arms(family)` and `complete_blocks(results, family=...)`: a block counts for a family when that family's
  cells, their plain twins and their controls all finished. Rule arms count for every family.
- A failure in a secondary cell no longer removes a block from the primary analysis. The PI amends X17 to say so.
- The block's schedule still shuffles every arm (X19, as X23's design accepted). Position goes into the registration
  as a covariate (m1).

**Two hashes** (A1).
- **`shape_sha256`** covers the design, which F's diff-gate check 2 compares. It includes:
  - cells, families and settings, with their profiles, caps and worst cases;
  - blocks, seeds and each block's schedule;
  - periods, world, retries, trader budget and rule arms;
  - the stopping and breach rules;
  - the hashes of the gate's source files and of the registration spec (M3).
- **`plan_sha256`** adds the configuration's hash, the code identity, the commit and the wheel, which B10 approves. It
  is reproduced from `shape_sha256` (a test checks this).

**The approval** (S8). `require_confirmatory_exp2` also checks, on `origin/main`'s security log:
- a `@security` PASS row (or a CONDITIONAL PASS with its conditions verified) naming the `plan_sha256`;
- no HALT on `EXP2`.

**Settings with no `reasoning` key** (A4, S9).
- A settings row may set `"reasoning": null`, which removes the key from the profile, for the battery's `default`
  measurement.
- The verdict has three values: under the contract (`none`), an explicit effort (off), and no key (off). A registered
  cell may not use the no-key setting.
- An unknown cell raises before any pricing or reservation.
- The sealed backend's `max_tokens` must equal the cell's setting.

**Breaches** (M2). The default stays: stop on a breach, never rerun the breached run, and drop its block from that
cell's family only. The recommendation going to the PI: register a per-cell breach count and a threshold (for example
1% of runs) above which the treatment counts as undelivered.

**Other.**
- X24 is cited in the config's note (S7).
- The key is read only after every gate passes, and a test checks that it never appears in `run_info`, the journals
  or the summary (S10).
- The X23 cells' controls are labelled as duplicates of LC-0's and LU-0's (m2).
- A probe checks that a low reply cut off at the cap with no content counts as unusable (m2).
- The registration states the new ways a run can end (m3).
- Every new test is mutation-checked (S11).

## 11. Built (23 November 2026)

Branch `feat/exp2-confirmatory-runner-2026-11-23`. `@security` reviewed the code: CONDITIONAL PASS, rows
2026-11-23T19:59:17Z (design) and 2026-11-23T20:55:10Z (code). Its mitigation 3 (the HALT match, a test for a resume
with no gate, the provenance text) and `@code-hygiene`'s findings 1-8 are in the code. Its item 4, the Experiment 1
`_signed` self-mint route, is a separate `@security` item. The mutation check is in `MUTATION-E2-12.md`: 15 of 15
mutants killed. The full suite: 3985 passed, with 18 failures that fail identically on clean `dev/main` (this
machine's environment).
