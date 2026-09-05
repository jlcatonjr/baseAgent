# Live-LLM runs on the Linux VM via Goose → OpenRouter `qwen/qwen3.8-flash`

**Date:** 2026-09-03 · **Author:** Claude (Opus 4.8), on operator request · **Status:** REFERENCE (operator-OOB)
**Plan:** `tmp/by-week/2026-W36/live-openrouter-vm.plan.md` (audited by `@adversarial` + `@conflict-auditor`)

This is an **addendum**, not a replacement. It layers the OpenRouter provider and the egress decision
onto two existing documents; do not duplicate their steps here:

- VM bring-up, toolchain, Goose musl binary, lifecycle → `docs/lima-vm-agentic-protocol.md`
- The tiers, the S4 validity gates, S2 gating, reporting discipline → `Projects/LLMAgentStrategies/06-live-llm-runbook.md`

The runner (`experiments/live/`) is already built and stub-verified. **Nothing new is coded here** — this
only changes the provider/model and the egress posture. The live run **spends money and is operator-OOB**;
the agent prepares config/docs and runs only the zero-spend stub.

---

## The one rule for this path: `--egress host`, never `--egress proxy`

OpenRouter needs real egress to `openrouter.ai`. The `baseagent-egress` netns (`--egress proxy`) permits
only `127.0.0.1:8443` and the reference proxy forwards nothing (`serve/deploy/egress_proxy.py:43`), so a
proxy-confined OpenRouter run cannot reach the provider. On this VM the netns was already applied
(2026-08-29, OP1 green), so `--egress proxy` **won't abort** — it runs and 100%-falls-back
(`[DEGRADED]` + non-zero H4 exit; spend wasted). Always pass `--egress host` here (fs/read/NNP confined,
**egress OPEN** — a deliberate, warned opt-in), and report `confine_egress=host` with every result.

Sanity check before running:

```bash
ip netns list 2>/dev/null | grep -w baseagent-egress   # if this prints, --egress proxy would degrade
```

---

## 1. Configure Goose → OpenRouter in the VM

Replace the Ollama block from Lima protocol §5.4 with the OpenRouter provider. Write
`~/.config/goose/config.yaml` in the VM:

```yaml
GOOSE_PROVIDER: openrouter
GOOSE_MODEL: qwen/qwen3.8-flash
# CRITICAL: base host only — NO /api/v1 suffix. Goose appends the path; a doubled base
# produced a .../api/v1/api/v1/... 404 last session and every decision then fell back.
OPENROUTER_HOST: https://openrouter.ai
```

Then inject the key into the VM shell **from operator custody** (never commit it, never echo it into a
log or the command line):

```bash
export OPENROUTER_API_KEY=…            # operator secret; per-session env only
```

Note: `qwen/qwen3.8-flash` is the operator-confirmed served slug (verified against OpenRouter's
`/api/v1/models`, per `workSummaries/daily/2026-08-31.md:246`). `preflight.sh` checks only that the key
is *set*, not that the slug still serves — a stale slug surfaces as spend-time 400s.

Verify headless Goose end-to-end (a tiny real call — the first spend):

```bash
export PATH="$HOME/goose-bin:$PATH"
goose run -t "Reply with the single token OK" --quiet --no-session --no-profile --max-turns 3
```

## 2. Preflight (never spends)

```bash
source ~/venv/bin/activate && cd ~/baseAgent
bash experiments/live/preflight.sh        # expect GO; confirms imports, key set, confine-run.sh, stub self-test
```

## 3. Live run — start small, then scale (operator; SPENDS)

```bash
# S10/S3/S1 — no @security row required
bash experiments/live/run-live.sh --confirm --budget 30 \
     --tiers s10,s3,s1 --seeds 1,2,3 --egress host        # tiny shakedown run first

# after confirming decided>0 and fallback_share is not ~1.0, scale to a reportable distribution
bash experiments/live/run-live.sh --confirm --budget 120 \
     --tiers s10,s3,s1 --seeds 1,2,3,4,5,6 --egress host
```

`--budget` is **per tier, split across seeds** (`run_live.py:55`). Confirm the shakedown produced
non-zero `decided` and a `fallback_share` well below 1.0 before spending on the full run — a run that
100%-degrades means the provider call is failing (check the §1 404 landmine and the netns sanity check).

### S2 (policy) — only after the signed clearance

```bash
python3 -m pytest -q tests/test_sugarscape_policy_breed.py          # I1-I9 evidence, must be green
bash experiments/live/append-security-row.sh                        # needs your signing key
export AGENTTEAMS_DECISION_SIGNING_KEY=…                             # so the row signature verifies
bash experiments/live/run-live.sh --confirm --budget 120 --tiers s2 --seeds 1,2,3,4,5,6 --egress host
```

## 4. Capture + report (binding)

Results land in `experiments/results/live/{TIER}.json` + `SUMMARY.md`. Record, for every tier:

- provider/model = `openrouter / qwen/qwen3.8-flash`, `confine_egress=host`
- seeds, budget/tier, total LLM calls (spend)
- each tier's S4 `MechanismReport` verdict; `[DEGRADED]` if a majority fell back
- S1 reaches `SUPPORTED` only on a paired majority win over **both** random and elitist controls

Never present a single-seed number as a result. See `06-live-llm-runbook.md` §5.

---

## What is NOT done here (residual / OOB)

- The root-netns forwarder for egress-confined OpenRouter (Posture B) — no such script exists in-repo;
  it must be written from scratch. Deferred.
- The actual spend run, secret injection, and VM/netns-as-root — operator-OOB by design.
