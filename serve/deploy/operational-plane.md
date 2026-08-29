# Operational plane (Plan A) — in-session reference vs operator build-out

The full architecture is [`../../docs/production-deployment-spec.md`](../../docs/production-deployment-spec.md)
([A]–[G]). This indexes what Plan A produced **in-session** (reference/blueprint only — this repo has no
systems-engineering agent; the actual deployment is operator + adjacent-repo work) vs what is
**operator-OOB**. **No production is stood up here.**

| Spec item | In-session (reference) | Operator-OOB (the real thing) |
|---|---|---|
| **A1 egress control point** | ✅ [`egress_reference.py`](egress_reference.py) `EgressGuard` (allowlist + DLP + rate + size) + [`tests/test_egress_reference.py`](../../tests/test_egress_reference.py) (5 gates pass) — controls per [`../../docs/specs/t6-bounding.spec.md`](../../docs/specs/t6-bounding.spec.md) | the forward **proxy** that *enforces* this as the ONLY egress (OS netns / nftables `deny network*` except the proxy); **bounds T6, never closes it** |
| **A2 secrets broker** | interface contract (spec) | systemd-creds / Vault injection; the wiring-verification tests are [`../../docs/specs/host-tcb-hardening.spec.md`](../../docs/specs/host-tcb-hardening.spec.md) (Plan B) |
| **A3 gateway** | — | authN/Z + tenant routing service |
| **A4 orchestration** | — | one sandboxed wasmtime process per tenant (systemd template / container) + per-tenant cgroup/netns; isolation is proven (`serve/deploy/`), the supervisor isn't built |
| **A5 backend** | the `ModelBackend` Protocol (`augment/manager.py`) | a **real LLM/Goose** behind it — operator-supplied |
| **A6 telemetry** | — | OpenTelemetry + ship the durable ledger; the **single** alerting subsystem (Plan B's alert rules ride on it) |
| **[E] persistence** | ✅ already built (`serve/store.py`, tested) | deploy on a durable volume + the restart-survival gate on-target |
| **A7 deploy** | the acceptance-gate *definitions* | deploy + run the gate battery on non-prod; a gate is "green" only with a **captured on-target transcript** |

**Gates & honesty.** `@security` clearance (UNSIGNED, operator-confirmed — decision-signing is not active)
precedes A2/A7 go-live (C-5). Every deploy/run row is operator-OOB. T6 and host-as-TCB remain ⛔ permanent.
