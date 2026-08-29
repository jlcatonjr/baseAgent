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

**Build-out 🔨 (you must add for production):**

- [ ] wrap the manager behind the **unforgeable runtime boundary** (host Route-W under `wasmtime`)
- [ ] **resource quotas** — CPU/memory/wall-clock (only a per-agent *call* budget exists; no DoS defense)
- [ ] **multi-tenancy** — no isolation model today
- [ ] **persistence** — revocation/budget are in-memory; a restart forgets revocations
- [ ] **secrets broker**, **audit/telemetry export**, an actual **server process** (it's a library now)

**Residuals ⛔ (cannot be closed — design around them):**

- **T6 — LLM-endpoint exfiltration.** The endpoint the agent must call is bidirectional; it can encode
  data out and read it back. **Bounded** by DLP/rate/size/injection screening, **never closed**.
  "Confined" = fs-confined + sibling-read-excluded + network-default-denied-to-one-endpoint — *not*
  "cannot exfiltrate."
- **Host = trust root.** Mis-wiring is a first-class failure mode (doc 03 §6.4).

**Ceiling of the shipped tier (its own docstring):** the Python manager is **"discipline, not a runtime
boundary"** — reflection reaches `handle._manager._backend`, and `test_augment.py` demonstrates it.
Unforgeability arrives only when Layers A/B/C wrap it. Don't ship the reference as your boundary.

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

**Already built (app tier):** [`serve/`](../../../serve/) (`AppTierHost`) implements items 2–5 as tested
Python — durable persistence + audit ledger, egress DLP/rate/size, backend-timeout + token budgets,
multi-tenant structuring (`pytest tests/test_serve.py` → 13 passed, incl. two bypass tests). It is
**app-tier discipline + durability, bypassable in-process** — it does *not* flip items 2–5 to done;
they stay 🔨 until item 1 (the runtime boundary) wraps `serve/`. Start there, then build item 1 around it.

Full detail + the mapping table: [Reference S15](../reference/part-vi-putting-it-in-production.md#S15).
See also [`docs/modeling-vs-production.md`](../../modeling-vs-production.md).
