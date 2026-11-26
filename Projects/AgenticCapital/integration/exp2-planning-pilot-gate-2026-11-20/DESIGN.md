# The planning pilot's gate (X15): design for @security's ruling

**Status:** design, 20 November 2026; nothing built. **Operator's choices** (Jim, 20 Nov, in the selection interface):
1. a light gate, like plan B: an approval file on `origin/main` naming the plan hash, the PI's D26, the operator's go
   and a `@security` row; the run's code identity recorded, no wheel verified; the configuration may stay a draft;
2. X10 and X18 may still be open (`pending_decisions` need not be empty);
3. the pilot seed namespace is enforced: a pilot run can never use the confirmatory seeds (X15).

## The problem

The driver's paid client (`ac_sim_exp2.paid_client_for`) goes through `llm_runner.client_for(...).for_run()`. A
production factory calls `llm_runner.require_verified()` each time it builds a client, which for an Experiment 2
identity is `identity.require_paid_exp2`: the full confirmatory gate (no draft, no open decisions, minted pins,
wheel, commit, named approvers). The pilot can't pass it, and it mustn't be weakened, because it guards the
confirmatory runs.

Rejected: building the client with an injected transport. That makes `client_for` a non-production factory, which
skips `require_verified` entirely and labels the runs as fixtures. It is a bypass, and it records the wrong thing.

## Proposed mechanism

1. **A second check, selected by scope, never authorised by it.** `identity.require_pilot_exp2(science)` is the
   pilot's complete check. `llm_runner.require_verified()` calls it in place of `require_paid_exp2` only when the bound
   driver carries `PILOT_SCOPE` (a dict the driver's `pilot_run` sets after its own gate passes). `PILOT_SCOPE` only
   chooses which check runs: `require_pilot_exp2` re-verifies everything on every client build, so setting the
   attribute by hand gains nothing. Without it, the confirmatory path is unchanged.
2. **`require_pilot_exp2` checks**, in this order:
   - the identity is `EXP2_SCHEMA`, and the configuration is unchanged since load (as `require_paid_exp2`);
   - `PILOT_SCOPE` holds a plan whose sha256 equals the plan recomputed now from the configuration's sha256, the
     code identity's sha256, the cells, the blocks, the periods, the profile and the namespace `pilot`;
   - the approval `experiment2/approvals/X15-planning-pilot.json` is byte-identical to `origin/main`'s and passes
     `_paid_pilot.check_approval` (item X15, go, D26, cap, plan hash, `@security` row, no HALT on X15);
   - a terminal, as for plan B.
3. **Seeds.** `pilot_run` runs only `run_block(..., namespace='pilot')` for the plan's blocks. `run_block` and
   `run_one` refuse the `confirmatory` namespace while `PILOT_SCOPE` is set, and refuse `pilot` while it isn't.
4. **Spend.** A fixed USD ledger per item, as plan B (`tmp/exp2-planning-pilot/`), through the armed transport. The
   plan's worst case is the K2 per-call worst case × the most attempts a run can make (traders ×
   `trader_budget_paid` × (1 + `infra_retries`)) × runs. It aborts if that exceeds the approved cap. The production
   layer's per-trader call budget stays as it is.
5. **Records.** Every run's `run_info` carries the plan sha256 and the code identity's sha256. The journals go under
   `tmp/exp2-planning-pilot/`. The summary gives each cell's efficiency mean and variance, which are what X15 needs.
   These runs are excluded from the confirmatory analysis.
6. **What it never opens.** The confirmatory namespace, any approval but X15's, and Experiment 1's paths.

## Questions for @security
- Is "scope selects, the check re-verifies" acceptable on the paid path, or should the pilot use its own client
  factory, with `require_verified` untouched?
- Is the terminal requirement enough, given the driver can also be imported?
- Is a USD ledger alongside the per-trader call budget the right bound?

## @security's ruling (20 November 2026): CONDITIONAL PASS

Logged in `references/security-decisions.log.csv` (scope `exp2-planning-pilot-gate-2026-11-20`, conditions pending).
The design stands with these conditions on the implementation; no paid call is cleared.

- **C1.** `require_verified` takes the confirmatory path when `PILOT_SCOPE` is None, and otherwise
  `require_pilot_exp2`, which refuses a malformed scope. `require_paid_exp2` is not edited, and a test pins its source
  and the confirmatory dispatch.
- **C2.** The pilot has its own entry point. `paid_client_for` calls `require_paid_exp2` directly and stays as it is.
- **C3.** The code identity is recomputed at check time; the `CODE_ID` stored at load is not trusted. The commit, the
  interpreter and the renderer are recorded.
- **C4.** The terminal check runs inside `require_pilot_exp2` on every client build, not only in the CLI.
- **C5.** The USD ledger reserves on the production path with `production` True. An injected transport would make the
  factory non-production, the bypass rejected above.
- **C6.** The worst case counts `run_block`'s resumes (`retries`) as well as `infra_retries`. The ledger is the item's
  own, `tmp/exp2-planning-pilot/`, and `check_served` checks every reply.
- **C7.** `run_one` and `resume_from_journal` check that the seed equals `block_seed(b, 'pilot')` for one of the
  plan's blocks; the namespace label alone is not enough. Confirmatory analysis refuses any run whose namespace is
  `pilot`.
- **C8.** `run_info` records `draft` and the open `pending_decisions`. A test shows `require_paid_exp2` rejects the
  X15 approval. The pilot writes no pins, approvals or configuration.

## The operator's ruling on C6 and the ceiling (Jim, 20 November 2026, in the selection interface)

- **The cap the approval must cover is the no-retry bound, as for the X22 pilot**: every successful call (traders ×
  `trader_budget_paid` per run) at its worst case. The bound counting every `infra_retries` attempt and every
  `run_block` resume is computed and printed beside it (`worst_case_with_retries_usd`). Failed attempts are still
  reserved in the ledger as they happen, so the approved cap stays a hard stop. This relaxes C6 as @security wrote it,
  so @security reviews it with the implementation.
- **The ceiling on any X15 approval is $100** (`PILOT_CAP_CEILING_USD`). *Raised to $350 by X25 (the operator, 24 November
  2026; the PI agreed), for 10 blocks with four reasoning-on cells at medium (about $327 at the worst case). Raised to $380 by X25 as amended (the operator, 25 November 2026), on the PI's $363 dearest-card bound for 10 blocks.*
- For scale, at reasoning off: 10 blocks (80 LLM runs) have a worst case of about $81 (about $485 counting every retry
  and resume); 5 blocks, about $40.

## Implementation (20 November 2026)

- `llm_runner.require_verified`: a `PILOT_SCOPE` selects `identity.require_pilot_exp2`; otherwise the confirmatory
  path is unchanged, and `require_paid_exp2` is byte-identical (C1; pinned by a test).
- `identity.require_pilot_exp2`: the scope's shape, the schema, the configuration unchanged, the code identity
  recomputed (C3), the pilot namespace, a terminal (C4), then the driver's `verify_pilot` (the plan recomputed, the X15
  approval through the shared gate).
- `ac_sim_exp2.py`: `pilot_plan`, `verify_pilot`, `PilotGate` (C5, C6), `pilot_run` (C2), the seed checks in `Run`
  (so in resumes too) and in `complete_blocks` (C7), and `run_info` records (C3, C8). Command line:
  `python Projects/AgenticCapital/experiment2/sim/ac_sim_exp2.py pilot --blocks 1-5 --setting none [--live]`.
- Tests: `tests/test_exp2_pilot_gate.py` with `tests/exp2_pilot_child.py`.
