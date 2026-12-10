# Part VI — Putting it in production

*Full investigation: [`../production-readiness-report.md`](../production-readiness-report.md). Status:
✅ built · ⚙ design-only · 🔨 build-required · ⛔ can't be closed.*

## The deployment proposal & why it fits {#S12}

The practical payoff of all the confinement work: **run untrusted, LLM-driven agents as a server-side
service, safely.** The plain/augmented split means you confine **only** the agents holding
`model-access` — so the boundary cost lands exactly where an untrusted model is in the loop.

The fit is real: "sandbox an untrusted agent" *is* the ocap + sandbox problem, and baseAgent gets the
pieces right — explicit adversary + TCB (S13), no ambient authority, complete mediation (S6.6),
deny-by-default egress, output-is-data. **But** the repo is a design + logic-tier reference. **Verdict:
a sound foundation to build on, not a server to deploy as-is** (S14).

## The server threat model {#S13}

From [`doc 03`](../../../Projects/CapabilityArchitecture/03-architecture-spec.md):

- **Adversary (§2.1):** a jailbroken/injected LLM agent writing malicious code, trying to read peers or
  creds and exfiltrate.
- **TCB you must trust (§2.2):** host kernel + sandbox primitives, SES `lockdown()`, `wasmtime`, and
  **your own wiring**. *Not* trusted: the LLM, its code, in-process gates.
- **Layers (§4):** A SES · B WASM sandbox · C OS sandbox (mandatory, `deny network*` by default) · +
  the Capability-Manager.
- **Threat table (§5), each fail-closed:** T1 fs-escape · T2 confused deputy · T3 ambient authority ·
  T4 sibling read · T5 open egress. No-sandbox host → agent runs non-executing, never silently
  write-open.

Design your deployment to *these* denials; if a layer is off, the table tells you which threat reopens.

## Production readiness: built vs build-out, and residuals {#S14}

**Built ✅ (tested):** the mediation *logic* — `CapabilityManager._ask`
([`augment/manager.py`](../../../augment/manager.py)): revoke → budget → caveats → backend, fail-closed;
backend reachable only through it. Route-W components validated by the operator.

**Now demonstrated on real Linux ✅** (was build-out; see [`serve/deploy/`](../../../serve/deploy/)):

- [x] **runtime boundary** — the real C component runs under **wasmtime 48** with mediation enforced
  (revoke → `backend-calls=0`) + fuel/memory limits (`component-host/`) — the enforcing runtime, not the
  node behaviour gate.
- [x] **resource quotas** — wasmtime **fuel** kills a runaway, `StoreLimits` contains a memory-bomb (`wt-limits/`).
- [x] **persistence** — durable SQLite revocations/budgets + audit ledger survive restart (`serve/store.py`).
- [x] **Layer-C OS sandbox** — 4/4 on a real Linux VM (netns egress-deny, `bwrap` fs, cgroup mem-cap, no-new-privs).
- [x] **end-to-end composition** — the wasmtime host runs *inside* the Layer-C gates on real Linux (`linux-e2e/`).

**Still to build 🔨 (operational plane — engineering, not capability):** multi-tenant **orchestration**
(per-instance isolation is shown; the scheduler/supervisor isn't built), a **secrets broker**, the
**egress proxy** (bounds T6), **request gateway** (authN/Z), and **telemetry/audit export**.

**Residuals ⛔ (cannot be closed — design around them):**

- **T6 — LLM-endpoint exfiltration.** The endpoint the agent must call is bidirectional; it can encode
  data out and read it back. **Bounded** by DLP/rate/size/injection screening, **never closed**.
  "Confined" = fs-confined + sibling-read-excluded + network-default-denied-to-one-endpoint — *not*
  "cannot exfiltrate."
- **Host = trust root.** Mis-wiring is a first-class failure mode (doc 03 §6.4).

**Both residuals are on a register with a CI guard you can wire in.**
[`docs/residuals-register.md`](../../residuals-register.md) tracks R1 (T6) and R2 (host-as-TCB) — bound,
monitoring, owner, cadence — and [`scripts/check_no_closed_residual.py`](../../../scripts/check_no_closed_residual.py)
(`tests/test_no_closed_residual.py`, 7 tests) is a stdlib-only lint that **exits non-zero the moment any
doc attaches a closure word — closed, eliminated, resolved — to either permanent residual.** Run it in
CI: it's sentence-scoped and negation-aware, so honest "T1/T4/T5/DoS closed on Linux" claims pass while
overclaims on the two permanent residuals fail. Handoff specs for the bounding work:
[`docs/specs/t6-bounding.spec.md`](../../specs/t6-bounding.spec.md) (egress controls + acceptance gates)
and [`docs/specs/host-tcb-hardening.spec.md`](../../specs/host-tcb-hardening.spec.md) (minimal-TCB +
wiring-verification checklist).

**Ceiling of the *Python* tier (its own docstring):** the Python manager is **"discipline, not a runtime
boundary"** — reflection reaches `handle._manager._backend`, and `test_augment.py` demonstrates it.
Unforgeability arrives only when Layers A/B/C wrap it — **now demonstrated and composed on real Linux**
(`serve/deploy/linux-e2e/`). So: don't ship the *Python* reference as your boundary; run untrusted agents
in the **wasmtime + OS-sandbox** composition (the `component-host` inside the Layer-C gates).

## A reference deployment architecture & roadmap {#S15}

```
 client ─▶ gateway (authN/Z, per-tenant limits) 🔨
             ▼  TRUSTED HOST ⛔
        CapabilityManager ✅ + persistent store 🔨 + secrets broker 🔨 + audit 🔨
             ▼ scoped handles                    ▼ egress
   per-tenant WASM (wasmtime) A✅ B✅ C🔨     egress proxy 🔨: deny-network ✅,
     + fuel/epoch/memory limits 🔨              one endpoint + DLP ⛔T6
```

**Roadmap (most safety per effort):**

1. **Host Route-W under `wasmtime`** → mediation runs behind an unforgeable boundary (converts
   "discipline" → "enforced"); close the SES-in-wasm deny-probe (S6.4).
2. **Wire resource limits** (wasmtime fuel/epoch + memory; per-tenant CPU/wall-clock).
3. **Egress plane** — deny-network default + one-endpoint proxy + DLP/rate/injection screening (bounds T6).
4. **Persist** governance state; export audit + telemetry.
5. **Multi-tenancy** over per-tenant instances.
6. **Portable policy engine** (⚙, optional) — Biscuit/Datalog + G2 proof, for cross-language delegation.

**Already built & demonstrated:** [`serve/`](../../../serve/) (`AppTierHost`) is the tested app-tier
(persistence + audit ledger, egress DLP/rate/size, budgets, tenancy — `test_serve.py` → 13 passed, incl.
two bypass tests). **And the runtime boundary + OS sandbox are no longer 🔨:** the real component runs
under **wasmtime** with mediation + limits (`serve/deploy/component-host/`), the **Layer-C** gates pass
4/4 on real Linux, and the **end-to-end composition** (host *inside* Layer-C) passes on Linux
(`serve/deploy/linux-e2e/`). What's left is the operational plane (orchestration, secrets, egress proxy,
gateway, telemetry) — see the S14 list.

**The operational plane now has a blueprint to build against 🔨 (reference, not a deployment).**
[`serve/deploy/operational-plane.md`](../../../serve/deploy/operational-plane.md) is an **A1–A7 index**
mapping each op-plane box to what exists in-session vs what's operator-OOB. The egress control point has a
tested reference — [`serve/deploy/egress_reference.py`](../../../serve/deploy/egress_reference.py)
(`EgressGuard`: allow-list one endpoint + DLP + rate + size; `tests/test_egress_reference.py`, 5 gates) —
but treat it as **reference logic, not a network boundary**: in-process it's bypassable exactly like
`serve/`'s egress, and it *bounds* T6 only once Layer C forces the sole egress through the enforcing proxy
you deploy. **No production is stood up in-session.** Repo suite is now **71 passing** (46 core + 13 serve
+ 5 egress + 7 guard).

Full detail + the mapping table: [Reference S15](../reference/part-vi-putting-it-in-production.md#S15).
See also [`docs/modeling-vs-production.md`](../../modeling-vs-production.md).
