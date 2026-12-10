# `experiments/live/` — operator tooling for the live-LLM integration runs

Everything else in this repo's LLM-integration work runs against a **zero-spend stub**. These four
scripts are the *only* path that talks to a real model, and they are **operator-OOB**: they spend money,
make network egress, run model-mediated agent decisions, and touch a sandbox-protected log — so you run
them, not the agent. They are safe-by-default and were validated here with the stub (`run_live.py`'s
self-test is green; see `tests/test_live_runner.py`).

## What each file is

| File | Spends? | What it does |
|------|---------|--------------|
| `run_live.py` | no (stub) / yes (goose) | Backend-agnostic runner. Runs each tier (S10/S3/S1/S2) with an injected backend + a **per-tier budget split across seeds**, applies the S4 validity harness, writes `experiments/results/live/{TIER}.json` + `SUMMARY.md`, and **exits non-zero if a configured tier silently fell back (H4)**. `--backend goose` requires `--confirm` + an explicit `--budget` (no default spend path). Non-deterministic on a live backend → reports distributions + S4 verdicts, never a single number. |
| `preflight.sh` | **never** | GO/NO-GO readiness check: imports, provider (OpenRouter key / local Ollama), `confine-run.sh`, netns status, the S2 security row, and the runner's stub self-test. |
| `run-live.sh` | **yes** | The live wrapper. Requires `--confirm` + `--budget`; `--egress proxy` by default and **aborts if no netns** (no silent egress-open); refuses S2 unless the `@security` row is present. |
| `append-security-row.sh` | no | Appends the S2 CONDITIONAL-PASS row to `references/security-decisions.log.csv` via the real signing tool (`scripts/append_signed_decision.py` — genuine keychain signature). Idempotent. |

## Order to run

```bash
# 0. (once) prove the wiring at zero spend
python3 experiments/live/run_live.py --backend stub

# 1. readiness — never spends
bash experiments/live/preflight.sh

# 2. (only if you will run S2) record the @security clearance — needs your keychain.
#    It first re-runs the I1-I9 evidence test and only attests conditions_verified=yes if green;
#    verdict is recorded as "CONDITIONAL PASS". Use --unverified to record the clearance without
#    re-running the evidence (writes conditions_verified=no).
python3 -m pytest -q tests/test_sugarscape_policy_breed.py   # I1-I9 evidence (must be green)
bash experiments/live/append-security-row.sh

# 3. live run — SPENDS. Start small. --egress proxy needs a Linux host + the OOB root netns (else it
#    aborts); on macOS use --egress host (egress OPEN) deliberately, or run on the Linux VM.
#    --budget is PER TIER (split across seeds); use >=6 seeds for a reportable distribution.
bash experiments/live/run-live.sh --confirm --budget 200 --tiers s10,s3,s1 --seeds 1,2,3,4,5,6
# add S2 only after step 2 (and with the signing key injected so its signature verifies):
bash experiments/live/run-live.sh --confirm --budget 200 --tiers s2 --seeds 1,2,3,4,5,6
```

## The safety posture (binding — do not weaken)

- **Budgets are mandatory and are per-tier.** `run-live.sh` refuses to start without `--budget`; the
  runner **splits that budget across seeds** so total calls per tier stay ≤ `--budget` (births reach
  thousands — without a cap, spend scales with population). `run_live.py --backend goose` independently
  refuses to spend without `--confirm` and an explicit `--budget`, so the safe posture holds even if the
  wrapper is bypassed.
- **Egress is not silently open — and proxy is Linux-only.** `augment.augmented_goose_backend` defaults
  `confine_egress="host"` (fs/NNP confined, **egress open**). `run-live.sh` flips the default to `proxy`
  and, if `ip netns` or the `agentteams-egress` netns is absent, **aborts with instructions** rather than
  running egress-open. **`ip netns` does not exist on macOS**, so on a Darwin host `--egress proxy` always
  aborts — a proxy-confined run must happen on a Linux host/VM (e.g. the Lima `baseagent-vm`); otherwise
  `--egress host` (egress OPEN) is a deliberate, warned opt-in. Standing up the root netns is itself OOB.
- **S2 is gated twice.** In code by POLA (I5: the child holds no capability; the move is pure
  arithmetic). In process by `run-live.sh` → `run_live.py --check-s2-row`, which parses the decisions log
  for an S2/policy row with a **PASS-family verdict and `conditions_verified=yes`**, and **verifies the
  ledger signature** (needs `AGENTTEAMS_DECISION_SIGNING_KEY` injected) — a substring or unsigned/rejected
  row does not open it.
- **Results are honest.** Every tier's `report` is its S4 `MechanismReport` verdict
  (necessary-not-sufficient), annotated `[DEGRADED]` if a majority of decisions fell back. **S1 can reach
  `SUPPORTED` only when** the elitist control is distinct from random, the outcome moved beyond the
  cross-seed noise floor, **and** the LLM arm wins a strict majority of seeds against *both* controls
  (a paired per-seed comparison, not a means-of-means); otherwise it reports `INCONCLUSIVE`/`FAIL`. Use
  `--seeds` with ≥6 seeds for a reportable distribution; record provider/model, egress posture, seeds,
  budgets, and total calls (spend).

See `Projects/LLMAgentStrategies/06-live-llm-runbook.md` for the full runbook and reporting discipline.
