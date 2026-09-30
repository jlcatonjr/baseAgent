# K4: A12 item 7 — adopting Kevin's `run_period` fixes into the harness

- **Parent:** `00-metaplan.md` · **Branch:** `ac-k4-runperiod` (only if adopted) · **Status:** REVISED v2 (after `@adversarial`, `@conflict-auditor`, `@technical-validator` and `@security` reviews, 2026-09-30);
  **decided: defer** (Jim, J1 / K6-D1, 2026-09-30; provisional, Kevin approves or edits through the K8a memo).
  Step 1 done; steps 2–6 not applicable (option A only). Parked (§4)
- **Source:** Kevin's letter L9; P0 packet §B row "Adopt Kevin's `run_period` fixes into the harness (A12 item 7:
  end-of-period settlement, capacity stop, transition check)"; Kevin's config `harness.model`: "models/zi_traders.py
  (unmodified); the period driver in sim/ac_sim.py reproduces ZIMarketModel.run_period and adds the capacity stop".

## 1. The decision

| Option | What happens | Consequence for Kevin | Consequence for the harness |
|---|---|---|---|
| **A. Adopt, opt-in, in the same tag as K1–K3** | A new, opt-in period driver (a separate method or flag, e.g. `run_period(..., settlement="end_of_period", capacity=Q, check_transitions=True)`) whose behaviour matches Kevin's `sim/ac_sim.py` driver; the default `run_period` stays unchanged | One re-pin (as Kevin asked). Kevin may keep their own driver for Experiment 1, since the config names theirs | `models/zi_traders.py`, a file Kevin pins, changes additively; the battery and other models keep the default path |
| **B. Defer** | Nothing changes in the harness this round | None: Kevin's simulation supplies the driver ("Deferring it is fine for this experiment") | The harness driver still lacks the capacity stop and end-of-period settlement that entry/exit work will need later |
| **C. Adopt as the default** | The default `run_period` changes | Same as A | Breaks byte-for-byte reproducibility of every earlier battery and ZI result; **not recommended** |

**Recommendation (not a decision): B, defer**, unless Jim wants the driver for the entry/exit and capacity work
soon. Reasons:
- Experiment 1 does not need it; Kevin's config names their driver.
- Adopting it widens this tag's diff to a file whose default behaviour must be proven unchanged. That adds a
  parity burden (step 4) to a release whose purpose is to unblock Kevin's screens.
- It fits better with the entry/exit work that P0 §D still has to ratify (the capacity Q, rent c, σ).

If Jim picks A, the steps below apply.

## 2. Steps (option A only)

| Step | Agent | Action | Outputs | Depends on |
|---|---|---|---|---|
| 1 | orchestrator | Record K6-D1 | decision row | Jim |
| 2 | primary-producer | Read Kevin's driver in `Projects/AgenticCapital/experiment1/sim/ac_sim.py` (read-only). Write down its three rules (settlement timing, capacity stop, transition check) precisely, with line references | `K4-run-period-spec.md` | 1 |
| 3 | primary-producer | Implement the opt-in driver in `models/zi_traders.py` (additive), with Kevin credited by commit | code | 2 |
| 4 | primary-producer | Parity tests: (a) the default path is byte-identical to the tag on a fixed seed grid (trace digests); (b) the opt-in path matches Kevin's driver draw by draw on a seed grid, using the P4 parity method (`experiments/harness/cda_parity_check.py`) | `tests/test_zi_run_period_k4.py`, evidence JSON | 3 |
| 5 | `@code-hygiene`, `@adversarial` | Audit, including whether (a) really covers every caller of `run_period` | findings | 4 |
| 6 | orchestrator | Merge into `ac-k-harness` before K5 tags | merge | 5 |

## 3. Acceptance (option A)

- The default `run_period` is byte-identical in behaviour: trace digests are equal on the seed grid, and every
  existing test passes.
- The opt-in path matches Kevin's driver in every parity run, with 0 differences.
- Kevin's attribution is recorded in the code and the re-pin manifest.

## 4. If deferred (option B)

- K6 records the deferral. The K8 memo tells Kevin that item 7 is deferred and that `harness-a12-v2` does not
  touch `models/zi_traders.py`, so their pinned sha256 for it is unchanged.
- K5's manifest records the sha256 of Kevin's `sim/ac_sim.py` (the driver Experiment 1 uses) as the reference
  implementation, so a later adoption has a fixed target.
- This plan is parked; it reopens with the entry/exit work.
