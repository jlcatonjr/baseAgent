# Production-Readiness Report — deploying agents on a server with baseAgent

*A critical evaluation of the proposal: "use baseAgent's security architecture as the means of safely
deploying untrusted, LLM-driven agents on a production server." This report is the investigation behind
the handbook's production chapter (SKELETON S12–S15). It is deliberately adversarial about
readiness — the value is an honest verdict, not a pitch.*

Status legend: **✅ implemented & validated** · **⚙ design / spec only** · **🔨 build-required for
production (not yet in the repo)** · **⛔ architectural residual (cannot be fully closed).**

---

## 1. Verdict

**The proposal is sound, and baseAgent is an unusually good *foundation* for it — but the repository
today is a design + logic-tier *reference*, not a deployable server. Production deployment is an
engineering build-out on a correct architecture, not a research problem and not a configuration
change.**

Why the strong "sound": "safely running untrusted agents on a server" *is* the object-capability +
sandbox problem, and baseAgent is a faithful, unusually honest instance of the patterns that problem
demands — explicit adversary and TCB, least authority with no ambient reach, **complete mediation
treated as an obligation rather than assumed**, deny-by-default egress, and "model output is data, not
authority." Most systems that claim to "sandbox an AI agent" get one or more of these wrong; baseAgent
gets them right and, critically, **names the residual it cannot close** (T6, below) instead of hiding
it.

Why the "not yet": the *unforgeable runtime boundary* (SES / WASM / OS) that makes the model safe
against a genuinely adversarial agent is largely operator-out-of-band or unbuilt in the running system;
the *operational plane* (resource quotas, multi-tenancy, persistence, secrets, audit, an actual server
process) is mostly absent. And two residuals are **architectural, not build-out**: exfiltration through
the sanctioned LLM endpoint, and the host as trust root.

---

## 2. Why the architecture fits the problem

The repo already frames itself as a confinement system for adversarial agents — this is its stated
purpose, not a stretch:

- **An explicit adversary** (`Projects/CapabilityArchitecture/03-architecture-spec.md` §2.1): "a fully
  compromised / adversarial LLM+Goose modeled agent" — jailbroken, prompt-injected, authoring malicious
  code, trying to read peers/credentials and exfiltrate.
- **An explicit TCB** (doc 03 §2.2): the host kernel + sandbox primitives, SES `lockdown()` integrity,
  the WASM runtime (`wasmtime`), and *baseAgent's own wiring that instantiates the boundary correctly*.
  Explicitly **not** trusted: the agent's LLM, the code it authors, the harness's in-process gates.
- **Defense in depth** (doc 03 §4): Layer A = SES in-realm hardening, Layer B = the WASM sandbox,
  Layer C = the OS/kernel sandbox (mandatory), plus the Capability-Manager enforcement site.
- **The trust boundary *is* the augmentation boundary** (doc 01 §4): a plain agent is trusted and fast;
  holding the "ask-the-model" capability is exactly what makes an agent the assumed-adversarial case
  that gets confined. This is the efficiency invariant that makes server deployment affordable — you
  pay for confinement only on the agents that need it.

This is the right shape for the job. The rest of the report tests how far the *implementation* backs it.

## 3. Threat-model-driven assessment

Assessed against what "safely running untrusted agents on a server" actually requires. Maturity is the
honest state **of the running repository**, not of the design.

| # | Server requirement | baseAgent asset | Maturity | What remains |
|---|---|---|---|---|
| A | **Guest containment** (agent can't reach host/peers) | WASM sandbox (Layer B) + SES (Layer A) | ✅ design, ✅ Route-W validated by operator (2026-08-28); 🔨 builders are OOB in-session | run the components under a real host runtime as a service |
| B | **Complete mediation** (every authority use checked) | `CapabilityManager._ask` — ordered revoke→budget→caveats→backend, fail-closed (`augment/manager.py`) | ✅ logic built & tested (Python); ⛔ *"discipline, not a runtime boundary"* until Layers A/B/C wrap it | wrap the manager behind the unforgeable boundary (its own docstring says so) |
| C | **Resource control** (CPU/mem/time; DoS) | per-agent **call budget** in the manager | ⚙/🔨 only a call count; **no CPU/memory/wall-clock quotas anywhere** | wire runtime limits (e.g. wasmtime fuel/epoch/memory), per-tenant caps |
| D | **Multi-tenancy** (agents isolated from each other) | per-agent endowment + per-instance sandbox, sibling-read denial (T4) | 🔨 **no multi-tenant model exists**; rests entirely on the unbuilt OS/WASM layers | a tenant isolation + scheduling layer |
| E | **Network / egress** (no exfiltration) | WASI deny-by-default; Layer C `deny network*` + one-endpoint proxy | ✅ default-deny design (T5); ⛔ **T6 open** (below) | stand up the egress proxy + DLP; verify deny-network is in force |
| F | **Secrets / keys** | signing-key custody: Keychain, per-command OOB injection, never in a session | ✅ procedure documented & followed; 🔨 no vault/secrets-manager integration; OS sandbox denies *writes*, not `env` readout | a real secrets broker for backend creds |
| G | **Audit / observability** | signed decisions ledger (`references/security-decisions.log.csv`) + manager call/denial counters | ⚙/🔨 ledger + in-memory counters only; **not exported**; no metrics/tracing/central logs | an audit sink + telemetry |
| H | **Trust root** (the host is the TCB) | acknowledged explicitly (doc 03 §2.2) | ⛔ inherent — if the host is compromised, all bets are off (true of every sandbox) | host hardening; this never disappears |
| I | **Supply chain** (backend + toolchain integrity) | `ModelBackend` Protocol; integrity-pinned hooks/scanner | ⚙ design-level | dependency pinning/attestation for the runtime + backend |
| J | **Governance** (who may authorize a privileged action) | signed, scoped, time-bounded, use-counted **waivers**; **HALT is final**; a waiver never overrides a HALT (Constitutional Core C-2) | ✅ contract + key custody; 🔨 fail-open residuals (below) | close the fail-open paths; persist the ledger |

### The enforcement site, concretely

`CapabilityManager._ask` (`augment/manager.py`) is a textbook **reference monitor**: every `ask` re-enters
the single mediation path and is checked **before** the backend is trusted, in order —
(1) call-time revocation (agent + delegated token), (2) budget/rate, (3) caveat evaluation
(fail-closed, unknown-op-reject), (4) *then* the backend; any backend exception fails closed as
`backend-unavailable`. The agent holds only an unforgeable `ModelAccess` handle bound to its `agent_id`
(confused-deputy-safe); the backend lives solely inside the manager. This is exactly the right
structure — and its **own docstring states the ceiling**: in Python it is "discipline + policy, not a
runtime boundary" (reflection can reach `handle._manager._backend`; `test_augment.py` *demonstrates*
this rather than papering over it). The unforgeability comes only when Layers A/B/C wrap it.

## 4. The residuals you cannot build away

Two limits are architectural. A production chapter that omits them would overstate the boundary.

- **⛔ T6 — exfiltration through the sanctioned LLM endpoint** (doc 03 §5.1). The one endpoint the agent
  *must* reach to call its model is a **bidirectional channel**: an adversarial agent can encode data
  into prompts/tool-args and read it back. Layers A–D **cannot close** this; it is only **bounded** by
  DLP/rate/size limits and prompt-injection screening on an egress proxy. It "must be documented as an
  open channel, never as closed." A "confined" modeled agent means *filesystem-confined, sibling-read-
  excluded, network-default-denied to one endpoint* — **not** "cannot exfiltrate."
- **⛔ H — the host is the trust root.** Complete mediation, the sandbox, and the key custody all assume
  a correctly-wired, uncompromised host. Doc 03 §6.4 names **mis-wiring** as a first-class failure mode:
  "a boundary is only as good as its instantiation." This is true of every sandbox, but it must be
  stated.

And several **fail-open residuals** that are build-out, not architecture:
- The `enforce_decision_signing` switch **fails open** if `references/` is renamed (the guard matches
  exact paths, no globs); real protection rests on OOB key custody, not the sandbox
  (`docs/runbooks/os-enforced-confinement-macos.md` §5).
- The constitutional PreToolUse gate **fails open on internal error** (accepted, mitigated by
  integrity-pinning the hook + scanner).
- Manager revocation/budget state is **in-memory** — a restart loses it (no persistence).
- macOS Seatbelt is **Apple-deprecated** (interim); the portable primary is WASI/container (Layer B),
  and the Linux path (bwrap + userns + seccomp-bpf + Landlock) is specified, not built.

## 5. A reference deployment architecture

What a real deployment would look like, mapping the tiers onto a server. Items are marked with the work
they require.

```
                 ┌──────────────────────────────────────────────────────────┐
   client ──────▶│  request gateway (authN/Z, per-tenant rate limits) 🔨     │
                 └───────────────┬──────────────────────────────────────────┘
                                 ▼
        ┌────────────────────────────────────────────────────────────────────┐
        │  TRUSTED HOST (the TCB) — must stay uncompromised (⛔ H)             │
        │                                                                      │
        │   CapabilityManager  ✅  — sole importer of the backend;            │
        │      complete mediation (revoke→budget→caveats→backend)              │
        │      + persistent revocation/budget store 🔨                         │
        │   secrets broker 🔨 (backend creds; signing key stays in custody ✅) │
        │   audit sink + telemetry 🔨                                          │
        └───────┬───────────────────────────────────────────┬────────────────┘
                ▼ mints scoped handles                        ▼ egress
   ┌─────────────────────────────┐              ┌──────────────────────────────┐
   │ per-agent WASM instance     │  Layer B ✅  │ egress proxy 🔨               │
   │  (wasmtime, per tenant)     │  Layer A ✅  │  deny network* by default ✅  │
   │  + fuel/epoch/mem limits 🔨 │  Layer C 🔨  │  one LLM endpoint + DLP ⛔T6   │
   │  agent code (untrusted)     │              │  (bounded, never closed)      │
   └─────────────────────────────┘              └──────────────────────────────┘
```

The security-model pieces (mediation, POLA handles, deny-by-default, the tier stack) are **✅ present in
design and mostly validated**; the boxes marked 🔨 are the deployment build-out.

## 6. Roadmap: reference → production

Ordered by what unblocks the most safety per unit effort:

1. **Wrap the manager in the runtime boundary.** Host the Route-W components under `wasmtime` (or a
   Component-Model host) so the mediation runs behind an unforgeable boundary — this converts B from
   "discipline" to "enforced." Close the SES-in-wasm deny-probe (S6.4) at the same time.
2. **Wire resource limits.** wasmtime fuel/epoch + memory caps per instance; per-tenant CPU/wall-clock
   budgets. Closes C and hardens against DoS.
3. **Stand up the egress plane.** The deny-network default + the one-endpoint proxy with DLP, rate, and
   size limits, and outbound prompt-injection screening. Bounds ⛔ T6 to its documented minimum.
4. **Persist governance state.** A durable store for revocations, budgets, and the signed-decision
   ledger; export audit + telemetry (G, J).
5. **Multi-tenancy.** A tenant isolation + scheduling layer over per-tenant WASM instances (D).
6. **Portable policy engine (optional, ⚙).** The Biscuit/Datalog caveat token + G2 termination proof,
   if cross-language delegation policy is needed beyond the shipped finite vocabulary.

### 6.1 What now exists — the app-tier reference (`serve/`)

Roadmap items 2–5 now have a **tested application-tier reference** in [`../../serve/`](../../serve/)
(`AppTierHost`): durable persistence of revocations/budgets + an audit ledger (item 4 — the one
genuinely-real-at-the-app-tier piece, closing the "restart forgets revocations" residual in §4), egress
DLP/rate/size mediation (item 3), backend-latency timeout + token budgets (item 2), and multi-tenant
structuring (item 5). **This does not move any item to "done" for production.** Everything in `serve/`
runs in the agent's address space, so it is app-tier *discipline + durability*, bypassable in-process
(its test suite demonstrates the egress bypass and cross-tenant co-residence on purpose). Items 2–5
remain **🔨 for production** until item 1 (the runtime boundary) wraps them; item 6 stays ⚙; T6 and the
host-TCB stay ⛔. `serve/` is the trusted host's *inside*, still waiting for its boundary.

### 6.2 What now exists — the runtime-boundary tier, demonstrated (item 1, partially)

> **This demonstrates the boundary TIER (Layer B authority-confinement) via a `jco`→`node` conformance
> harness. It does NOT make baseAgent production-ready.** Production remains gated on: wasmtime resource
> limits, the Layer C OS sandbox, the egress proxy, secrets, persistence, multi-tenancy, and
> orchestration; T6 and host-as-TCB are permanent.

Item 1 (the runtime boundary) now has **in-session evidence for its authority-confinement property** —
[`../../wasm/boundary-evidence.md`](../../wasm/boundary-evidence.md). On the real C component, the
conformance harness proves the backend is **unreachable from the guest's imports** and mediation
**fails closed** (revoke→refused, budget→rate-limited; a hostile guest reaches the backend 0×). This is
the tier that closes the exact reflection bypass `serve/` cannot (`test_egress_is_bypassable_by_reflection`).

Read precisely (it is easy to over-read): the harness proves the *host's import surface* does not leak
the backend (ocap hygiene — holds independent of any sandbox) and that mediation works; the guest's
*isolation itself* is the wasm sandbox's job — **V8 in-session, `wasmtime` in production** — which the
harness trusts, not tests. `jco`→`node` is a **conformance gate, not the runtime boundary**; it confines
**authority, not resources** (no CPU/memory/time bound). And "no egress but model-access" holds for the
**C component only** — Rust imports `wasi:filesystem`, Endo.js imports `wasi:http/outgoing-handler`, both
closed in-session only by the host's inert WASI stubs (a Layer-C policy), not by their import surface. So
item 1's *enforcing runtime* (wasmtime + OS sandbox) stays 🔨; only its confinement *property* is shown.

## 7. Bottom line

Use baseAgent to deploy agents on a server **as a security architecture and a head start on the hard
decisions** — it is a genuinely sound foundation and it is honest about its own limits. **Do not deploy
the reference implementation as-is as your safety boundary against untrusted agents**: the parts that
make it *unforgeable at runtime* and *operable as a service* are the build-out in §5–6, and two limits
(T6 egress, host-as-TCB) are permanent and must be designed around, never claimed closed.

*Sources: `Projects/CapabilityArchitecture/03-architecture-spec.md` (§2 adversary/TCB, §4 layers, §5
threat table + T6, §6 residuals); `augment/manager.py`, `augment/caveat.py`, `augment/README.md`;
`docs/runbooks/os-enforced-confinement-macos.md`; `docs/track1-security-enforcement-runbook.md`;
`docs/operator-oob-runbook.md` (gate statuses); `Projects/CapabilityArchitecture/16-wasm-baseline-metaplan.md`,
`wasm/README.md`, `wasm/host/host.mjs`; Constitutional Core `.claude/CLAUDE.md`. Investigated 2026-08-28.*
