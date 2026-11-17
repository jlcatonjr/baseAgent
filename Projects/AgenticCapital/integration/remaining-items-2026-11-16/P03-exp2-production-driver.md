# P03: Experiment 2 production driver (single request, tools off)

*Status: v3, approved by Jim on 2026-11-16 with all recommended defaults (METAPLAN §9) · 2026-11-16 · item #3 of REMAINING_ITEMS.md
(EV 11) · owner group E (Experiment 2)*

## 1. Problem and evidence
**Experiment 1's pins.** Experiment 1 is closed and reproduces from `exp1-v1.0` and its wheels: v20 → `v0.2.7`, v22 →
`v0.2.9` (`experiment1/REPRODUCING-v1.0.md:8,25-33`). Neither wheel contains the script files. On `dev/main`
Experiment 1's closure includes them (`ac_sim02.py:102` imports `cda.model`), which is expected and allowed
(`integration/decisions-2026-11-06-exp1-closed-and-2.0.md:34-38`). P02a's X-E1 check guards the pinned identities, and
this plan's acceptance re-runs it (locally, in the closing block).

1. **No production path.** `ScriptCDATrader.decide → ask_card → decide(agent.cap("model"), card)`
   (`baseagent/markets/cda/script_trader.py:33-36`; `augment/script/decide.py:57-68,133-143`). Experiment 1's journal,
   gate and budget sit behind its own seam (`ac_sim02.py:386,489-512` → `decider.py:103-174`), which a script trader
   never calls.
2. **The swallowing hazard is in the interposition.** Backend failures are already contained:
   `CapabilityManager._ask` turns any backend exception into `BACKEND_UNAVAILABLE` (`augment/manager.py:311-313`).
   The hazard comes from putting `Decider.decide` *under* `decide.py:64-70`'s catch-all. These would all be swallowed
   as `exception:<type>`, a no-quote, instead of halting the run:
   - `ReplayMismatch` (`decider.py:117,180`);
   - `CustodyError` (`decider.py:143`);
   - `InfrastructureInterrupt` (`decider.py:48-56`, budget, gate refusal, retries);
   - gate halts raised by `after_receipt` and `after_error` (`decider.py:160-161,172`).
3. **Custody doesn't recurse, it refuses.** `EndowedClient.handle` raises `CustodyError` when the trader's `model`
   slot isn't a `ModelAccess` (`decider.py:604-608`). A wrapper in the slot needs a client that knows where the real
   handle is.
4. **One simulation per process** (`baseagent/production/__init__.py:42-55`). The production modules read the bound
   driver's attributes: `decider.py:101,126,180`; `journal.py:36,67-82,344,365`; `llm_runner.py:286-310,2238-2246`.
   Importing `ac_sim02` would bind Experiment 1, so the Experiment 2 driver must be its own module.

**What is reused:**
- `endowment_custody` and the per-trader budget (`decider.py:528-631`; `llm_runner.py:301-308`);
- the journal before each call and the receipt after it;
- resumption (`journal.py:57-95,317-349`);
- replay (`decider.py:107-109,343-372`);
- `require_verified` (P02);
- reasoning set-asides (`llm_runner.py:351-365`).

`ps` equals `card_sha256` (`augment/script/extract.py:195-196`).

## 2. Goal and non-goals
**Goal:** script-mode `CDAMarketModel(institution="kevin_cda", llm_access="external")` under the full production
layer, single request, tested offline.

**Non-goals:**
- tools (P11);
- no paid calls;
- no change to `ac_sim02.py` or Experiment 1's configurations.

## 3. Design
### Interposition: three options, routed to @security
| | (a) JournaledAccess in the endowment | (b) a `decide` slot that the trader consults | (c) journal at the backend, below the manager |
|---|---|---|---|
| How | the trader's `model` slot holds a proxy that calls `decider.decide` | edit `ScriptCDATrader` and `SCRIPT_ENTRY` to consult `cap("decide")`, as Experiment 1 does | a journaling backend wraps the sealed backend; the manager is unchanged |
| POLA | **widens the agent's endowment**: the proxy reaches the decider, the journal, the gate, the run and the client. That is a real widening, not a convention | the agent holds only a decision seam, as in Experiment 1 (`ac_sim02.py:386`) | the agent holds only its `ModelAccess` |
| Custody | needs a `ScriptEndowedClient` to unseal the inner handle | Experiment 1's `EndowedClient`, unchanged | the manager keeps revocation, budget and caveats *before* the backend |
| Halts | possible, if every decider exception is wrapped (below) | the same | **lost**: a halt raised in the backend becomes `BACKEND_UNAVAILABLE` (`manager.py:311-313`), so the run doesn't halt; the gate's ordering changes |
| Change size | new module | edits to the script path (re-audit of `SCRIPT_ENTRY`) | new backend wrapper |

The decision goes to **@security** (§8). The rest of this section applies to (a) and (b) alike.

**Fail closed on every decider exception.** In `augment/script/decide.py`:
- add `class RunHalt(Exception)` (additive);
- `decide()` re-raises `RunHalt` before its catch-all.

The production adapter (`baseagent/production/script_custody.py`) wraps **every** exception from `decider.decide`
(`ReplayMismatch`, `CustodyError`, `InfrastructureInterrupt` and gate halts) in `ScriptHalt(RunHalt)`, carrying the
original. The driver unwraps it and re-raises the original.

**Decision metadata stays model-side.** `decide()` returns `(reply, meta, attempts, rid)`, and `Ask.ok` carries only
the reply and meta. The adapter therefore hands `attempts` and `rid` to the driver (the authority root) directly,
keyed by `oid`, and never through the agent. The driver joins them with the trader's `last_script`.

**The driver** `Projects/AgenticCapital/experiment2/sim/ac_sim_exp2.py`:
- it implements the science protocol of §1.4 and re-implements (does not import) `ac_sim02`'s recorder context, `emit`,
  `replay_run` and `_start_kwargs`;
- `CUSTODY = 'script-endowment'`;
- the opp event carries:
  - `card` (`card_sha256`);
  - `tpl` (`template_sha256`, recorded for audit; P02 dropped the per-decision check);
  - `why`, `v`, `ix`, `att`, `rid`;
  - `rule_v` and `matched` (aligned mode);
- the `limits` record carries `script: {seam, tools, extras, draws, template_sha256, python, renderer}` and
  `spend_cap_usd_per_run`;
- at start it calls `require_pin` (P02);
- it enforces the stopping and truncation rules (P01 X17);
- run order is drawn from a recorded schedule (X19);
- it hosts the X20 placebo arm: a minimal harness that returns the rule's own value through the same mediated path.

**`llm_runner.for_run`** (`llm_runner.py:2238-2246`): an additive `'script-endowment'` branch.

**Configuration:** fill the `llm` block in P02's `experiment2_v0.json`.

## 4. Steps
| step | agent | action | inputs | outputs | depends_on |
|---|---|---|---|---|---|
| 1 | @orchestrator | Rule 9 plan | this | plan | |
| 2 | @security | choose (a), (b) or (c); append a row to `references/security-decisions.log.csv` | §3 table | ruling | 1 |
| 3 | @orchestrator | `RunHalt`, and the adapter in `script_custody.py` (wrapping every exception) | 2 | code, tests | 2 |
| 4 | @agent-computation-expert | review the context and event mapping (read-only) | `model.py`, `ac_sim02.py` | proposals | 1 |
| 5 | @orchestrator | driver, configuration and the `for_run` branch | 3, 4, P02 | code | 3, P02 |
| 6 | @orchestrator | offline tests (§6) | 5 | tests | 5 |
| 7 | @abm-methodology-expert, @adversarial, @code-hygiene | review | 6 | findings | 6 |
| 8 | @orchestrator | PR to `dev/main`, CI green | 7 | PR | 7 |
| C1 | @orchestrator | closing block (standard, every plan): merge `origin/dev/main` in; resolve any `references/security-decisions.log.csv` conflict append-only (dev/main's exact bytes plus this branch's own rows; verify 0 lines removed) | branch | merged branch | 8 |
| C2 | @orchestrator | regenerate artifacts: `python -m augment.script check` and `docs`, `scripts/build_api_site.py`, `figures/dags/build_all.py` with the evidence re-pointer | C1 | regenerated files | C1 |
| C3 | @orchestrator | full pytest with `--basetemp="${TMPDIR:-/tmp}/pytest-<slug>"` (outside the repository; corrected 2026-11-17) | C2 | log | C2 |
| C4 | @orchestrator | X-E1 (`experiments/exp2/check_exp1_identity_unchanged.py`) run **locally** before the PR, log attached to it; it needs the pinned wheels and is not a CI job | C3 | log | C3 |
| C5 | @orchestrator | once P09 has landed: `tests/test_public_site_exposure.py` green; role nouns, not personal names, in docstrings and CHANGELOG bullets | C3 | pass | C3 |
| C6 | @orchestrator | merge with `gh pr merge --merge --match-head-commit <sha>` after every required check is green on the exact head; any security-log merge append-only, 0 lines removed | C4, C5 | merge | C4, C5 |
| C7 | @conflict-auditor | close-out | C6 | findings | C6 |
| C8 | @work-summarizer | daily summary in `workSummaries/daily/` (Rule 10) | C7 | summary | C7 |

## 5. Files touched
- **edit:**
  - `augment/script/decide.py` (`RunHalt`);
  - `baseagent/production/llm_runner.py` (`for_run` branch);
  - `baseagent/production/__init__.py` (docstring);
  - `Projects/AgenticCapital/experiment2/config/experiment2_v0.json` (P02's);
  - `references/security-decisions.log.csv` (@security, append only);
  - `baseagent/markets/cda/script_trader.py`, only under option (b).
- **create:**
  - `baseagent/production/script_custody.py`;
  - `Projects/AgenticCapital/experiment2/sim/ac_sim_exp2.py`;
  - `tests/test_script_custody.py`, `tests/test_exp2_driver.py` (in subprocesses).
- **read:** `decider.py`, `journal.py`, `identity.py`, `manager.py`, `ac_sim02.py`, `cda/model.py`, `augment/script/*`.

## 6. Acceptance
Offline only (scripted transports, `RecordedClient`, fixture factories):
- **Halts, one test per exception type.** `ReplayMismatch`, `CustodyError`, `InfrastructureInterrupt` (retries
  exhausted, budget, gate refusal), an `after_receipt` halt and an `after_error` halt each halt the run with the
  original exception. None is recorded as `why="exception:…"`, and `no_decisions` is unchanged.
- **Journal before call.** A transport that raises after receiving the request leaves a `req` without a `recv`, which
  is an unknown attempt.
- **Custody.**
  - an ungranted trader is refused before its `req` is written;
  - revocation and budget are enforced, and the budget is restored on resume;
  - **the backend's `answer` count equals the `recv` count minus the refusals made before the backend** (revoked,
    rate-limited, caveat);
  - `att` and `rid` reach the opp event without passing through the agent.
- **Replay** reproduces every event, and a tampered card raises `ReplayMismatch`.
- **Resumption.** Killing the run at every opportunity k and resuming gives the same stream and draws, in both draws
  modes.
- **Parity.** The obedient model with aligned draws equals the plain ZI-C and ZI-U runs. The X20 placebo equals the
  rule arm exactly.
- **Gates.** A pin mismatch refuses before the first `req`. A production factory without P02's approval refuses. A
  reasoning reply sets the run aside.
- **X-E1** (P02a) passes for v20 and v22, and `tests/test_ac_sim02.py` and the full suite pass.
- **Public-site exposure.** `tests/test_public_site_exposure.py` (P09, landed in W2) is green on the PR head, and the new
  docstrings (`script_custody.py`, `ac_sim_exp2.py`, `RunHalt`) and CHANGELOG bullets use role nouns, not personal
  names.
- **Identity-freeze gate.** This PR changes the Experiment 2 closure, so no Experiment 2 approval (`simulation_code`)
  is minted before it merges, nor before P11 merges if P11 runs.
- **Closing block (standard, every plan).**
  - `origin/dev/main` merged in last; the regenerated artifacts (`python -m augment.script check|docs`,
    `scripts/build_api_site.py`, `figures/dags/build_all.py` with the evidence re-pointer) are committed and clean;
  - the full suite passes with `--basetemp="${TMPDIR:-/tmp}/pytest-<slug>"` (outside the repository; corrected 2026-11-17);
  - X-E1 (`experiments/exp2/check_exp1_identity_unchanged.py`) passes for v20 and v22, run locally before
    the PR, with its log attached (it needs the pinned wheels; it is not a CI job);
  - once P09 has landed, `tests/test_public_site_exposure.py` is green, with role nouns, not personal names,
    in docstrings and CHANGELOG bullets;
  - merged with `gh pr merge --merge --match-head-commit <sha>` after every required check is green on the
    exact head;
  - every security-log merge is append-only: dev/main's exact bytes plus this branch's own rows, with 0 lines
    removed (checked);
  - @conflict-auditor has closed out, and @work-summarizer has updated the daily summary (Rule 10).

## 7. Governance
- Rule 9.
- `dev/main` by PR.
- **@security** rules on the interposition, with a decisions-log row (C-5 when merged toward `main`).
- Experiment 1 is unchanged (X-E1).
- **Identity-freeze gate:** the Experiment 2 approval is minted only after the last merge touching the Experiment 2
  closure (this plan, or P11 if X4a = tools). P10a#2 follows the gate.
- D9: fixtures only.
- **No paid calls.** A first paid run needs P01's decisions, P02's approval with a spend cap per run, and Jim's go for
  that run.

## 8. Decisions needed from Jim (and Kevin)
1. **Interposition**, (a), (b) or (c). This is @security's ruling. The orchestrator leans to (b), because it holds the
   least authority and follows Experiment 1's precedent, at the cost of re-auditing the script path.
2. **Budget unit.** (a) successful calls; (b) decisions. Default **(a)**.
3. **Driver location.** (a) `experiment2/sim/`; (b) `experiments/exp2/`. Default **(a)**.
4. **Reuse.** (a) re-implement now; (b) factor the shared parts out after Experiment 1. Default **(a)**.

## 9. Risks
- **Context divergence breaks resumption.** The kill-at-every-k test guards it.
- **Option (b) re-opens the script path's audit** (`REMEDIATION_PLAN.md:101-107`).
- **`llm_runner`'s cohort machinery assumes Experiment 1's arms.** Fall back to a slim coordinator if the shims grow
  past about 150 lines.

## 10. Estimate
K4, about 4–6 sessions. Depends on P02 machinery (merged) and P01 (X4b, X5, X13, X17, X19, X20). P11 depends on it.
It conflicts with P02 and P11 on `llm_runner.py` and the configuration, and with P11 on `script_custody.py` and the
driver.
- **Metaplan v2 wave:** W3, with P02's pin values, after P02 machinery has merged and P03's decisions are made. Not in
  P10a#1; it goes to `main` in P10a#2, after the identity-freeze gate.
- **Rule 9 passes:** 16 steps including the closing block C1–C8, so 15 passes of the remaining steps through @adversarial and 15 through @conflict-auditor (30 read-only reviews), one after each step but the last.


## Changes after audit
| Finding | Fix |
|---|---|
| Experiment 1's wheel and closure unstated | §1 pins paragraph; X-E1 in acceptance |
| §1.2 misattributed the hazard (the manager already maps backend errors, `manager.py:311-313`) | rewritten: the hazard is decider exceptions under `decide.py:64-70`; every one is wrapped in `ScriptHalt`, with a test per type |
| §1.3 "recursion" was wrong (`decider.py:604-608` raises `CustodyError`) | corrected |
| `JournaledAccess` widens the endowment; option (c) was framed unfairly | three-option table with POLA, custody and halts; routed to @security |
| `attempts` and `rid` dropped by `Ask.ok` | passed model-side to the driver |
| The answer-count acceptance was wrong | recv minus refusals made before the backend |
| No @security log row | step 2 |
| Spend cap per run | in `limits` and the paid prerequisites |
| P01's X17, X19 and X20 | stopping, run order and the placebo arm in the driver |

## Changes after metaplan audit
- §6: acceptance adds `tests/test_public_site_exposure.py` green and role nouns (not personal names) in docstrings and
  CHANGELOG bullets.
- §6, §7: the identity-freeze gate (the Experiment 2 approval is minted only after the last closure-touching merge,
  this plan or P11).
- X-E1 attributed to P02a (§1, §6).
- §4, §6: the standard closing block (C1–C8); §10: metaplan v2 wave (W3) and the Rule 9 pass count.
