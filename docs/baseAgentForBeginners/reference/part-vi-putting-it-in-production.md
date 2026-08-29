# Part VI — Putting it in production

*The full investigation is [`../production-readiness-report.md`](../production-readiness-report.md);
this chapter is its handbook-level account. Status marks here add **🔨 build-required** (not in the
repo) and **⛔ architectural residual** (cannot be closed) to the usual ✅/⚙.*

## The deployment proposal & why the architecture fits {#S12}

A stated purpose of all this confinement machinery is practical: **safely run untrusted, LLM-driven
agents as a server-side service.** The plain/augmented split (S1, S6.6) is what makes that affordable —
**only augmented agents are confined**, so a server pays the boundary cost exactly where an untrusted
model is in the loop, and nowhere else.

The fit is not incidental. "Safely running untrusted agents on a server" simply *is* the
object-capability + sandbox problem, and baseAgent is a faithful instance of it: an explicit adversary
and TCB (S13), least authority with no ambient reach (S3), **complete mediation treated as an
obligation rather than assumed** (S6.6), deny-by-default egress, and "model output is data, not
authority" (S6.6). Most systems that claim to "sandbox an AI agent" get at least one of these wrong.

**Verdict:** the proposal is **reasonable**, and baseAgent is a **sound foundation** — but the running
repository is a design + logic-tier *reference*, so production is an **engineering build-out on a
correct architecture**, not a research problem and not a configuration change. S14 is the honest
scorecard; S15 is the build-out.

## The server threat model {#S13}

A server running untrusted agents needs a threat model, and baseAgent has an explicit one
([`doc 03`](../../../Projects/CapabilityArchitecture/03-architecture-spec.md)):

- **The adversary (§2.1):** a fully compromised — jailbroken, prompt-injected — LLM agent that authors
  malicious code and tries to read its peers or credentials and exfiltrate.
- **The TCB — what you must trust (§2.2):** the host kernel + sandbox primitives, SES `lockdown()`
  integrity, the WASM runtime (`wasmtime`), and **baseAgent's own wiring that instantiates the boundary
  correctly.** Explicitly *not* trusted: the agent's LLM, the code it writes, or any in-process gate.
- **Defense in depth (§4):** Layer A = SES in-realm (S6.2), Layer B = the WASM sandbox (S6.3), Layer C =
  the OS/kernel sandbox — **mandatory**, and including **`deny network*` by default** — plus the
  Capability-Manager enforcement site (S6.6).
- **The threat table (§5):** each abusable capability is bound to a fail-closed mechanism — T1 filesystem
  escape (kernel + WASI preopen), T2 confused deputy (the model object is never exposed), T3 ambient
  authority (no ambient scope), T4 lateral sibling read (kernel read-deny), T5 open egress (deny-network
  default). On a host with no sandbox, an agent runs non-executing/advisory — **never silently
  write-open.**

This is production-grade threat modeling: the boundary is defined by what it *denies*, and each denial
names its mechanism.

## Production readiness: built vs build-out, and the residuals you can't close {#S14}

The honest scorecard. This is the section an operator must read before trusting anything.

**Built ✅ (tested in-session).** The enforcement-site *logic*: `CapabilityManager._ask`
([`augment/manager.py`](../../../augment/manager.py)) — complete mediation, ordered
revoke → budget → caveats → backend, fail-closed, the backend reachable only through it. The Route-W
WASM components are validated by the operator (S6.3/S6.4).

**Build-out 🔨 (not in the running repo).** The parts that make it *unforgeable at runtime* and
*operable as a service*:
- the **unforgeable runtime boundary** wrapping the manager at deploy time (the manager alone is Python
  discipline — see the ceiling below);
- **resource quotas** — CPU / memory / wall-clock. Only a per-agent **call budget** exists today; there
  is no protection against a compute or memory DoS;
- **multi-tenancy** — there is no tenant-isolation model; it would rest entirely on the OS/WASM layers;
- **persistence** — revocation and budget state are in-memory, so a restart forgets who was revoked;
- a **secrets broker**, **audit/telemetry export**, and an actual **server process** (today it is an
  in-process library, not a daemon).

**Architectural residuals ⛔ (cannot be built away).**
- **T6 — exfiltration through the sanctioned LLM endpoint.** The one endpoint an agent *must* reach to
  call its model is a **bidirectional channel**: it can encode data into prompts and read it back. The
  layers **cannot close this**; it is only **bounded** by DLP, rate/size limits, and injection screening
  on an egress proxy. It "must be documented as an open channel, never as closed." **A "confined"
  modeled agent means filesystem-confined, sibling-read-excluded, and network-default-denied to one
  endpoint — not "cannot exfiltrate."**
- **The host is the trust root.** Everything assumes a correctly-wired, uncompromised host; doc 03 §6.4
  names **mis-wiring** a first-class failure mode ("a boundary is only as good as its instantiation").

**The ceiling of the shipped tier, in its own words.** The Python manager's docstring states it is
**"discipline + policy, not a runtime boundary"** — reflection can reach `handle._manager._backend`, and
`test_augment.py` *demonstrates* this rather than papering over it. Unforgeability arrives only when
Layers A/B/C wrap the manager. This candor is a feature: the system tells you exactly where the reference
stops and the deployment must begin.

## A reference deployment architecture & roadmap {#S15}

What a real deployment looks like, mapping the tiers onto a server (✅ = the model piece exists;
🔨 = build it):

```
 client ─▶ request gateway (authN/Z, per-tenant limits) 🔨
             │
             ▼   TRUSTED HOST (the TCB — must stay uncompromised ⛔)
        CapabilityManager ✅  (sole backend importer; complete mediation)
          + persistent revocation/budget store 🔨
          + secrets broker 🔨   + audit sink / telemetry 🔨
             │ mints scoped handles                    │ egress
             ▼                                         ▼
   per-tenant WASM instance                    egress proxy 🔨
     (wasmtime) A✅ B✅ C🔨                       deny network* by default ✅
     + fuel / epoch / memory limits 🔨            one LLM endpoint + DLP ⛔T6
     agent code (untrusted)                       (bounded, never closed)
```

**Roadmap — ordered by safety gained per unit effort:**

1. **Wrap the manager in the runtime boundary.** Host the Route-W components under `wasmtime` (or a
   Component-Model host) so mediation runs behind an *unforgeable* boundary — this converts the
   enforcement from "discipline" to "enforced." Close the SES-in-wasm deny-probe (S6.4) at the same time.
2. **Wire resource limits** — wasmtime fuel/epoch + memory caps per instance; per-tenant CPU/wall-clock
   budgets. Closes the DoS gap.
3. **Stand up the egress plane** — the deny-network default plus the one-endpoint proxy with DLP, rate,
   and size limits and outbound injection screening. Bounds ⛔ T6 to its documented minimum.
4. **Persist governance state** and export audit + telemetry.
5. **Multi-tenancy** — a tenant isolation + scheduling layer over per-tenant WASM instances.
6. **Portable policy engine** (optional, ⚙) — the Biscuit/Datalog caveat token + G2 termination proof,
   if cross-language delegation policy is needed beyond the shipped finite vocabulary (S6.5).

**What now exists — the app-tier reference.** Roadmap items 2–5 have a tested Python reference in
[`serve/`](../../../serve/) (`AppTierHost`): durable persistence of revocations/budgets + an audit
ledger (item 4 — the one piece genuinely real at the app tier, closing the "restart forgets
revocations" residual), egress DLP/rate/size mediation (3), a backend-latency timeout + token budgets
(2), and multi-tenant structuring (5). It is **app-tier discipline + durability, bypassable in-process**
— its own tests demonstrate the egress bypass and cross-tenant co-residence — so it does **not** move
any item to "done": items 2–5 stay 🔨 *for production* until item 1 wraps them in the runtime boundary.
`serve/` is the trusted host's *inside*, still waiting for its boundary. See
[`../../modeling-vs-production.md`](../../modeling-vs-production.md).

**Runtime-boundary tier — the confinement property is now demonstrated (item 1, partially).** On the
real C component, the conformance harness proves the backend is unreachable from the guest's imports and
mediation fails closed ([`../../../wasm/boundary-evidence.md`](../../../wasm/boundary-evidence.md)) — the
exact reflection bypass `serve/` cannot stop, closed for a wasm-hosted guest. Read it precisely, though:
`jco`→`node` is a **conformance gate, not the runtime boundary** (the guest's isolation is the wasm
sandbox's job — V8 in-session, **wasmtime in production** — which the harness trusts, not tests); it
**confines authority, not resources** (no CPU/memory/time bound); and "no egress but model-access" holds
for the **C component only** (Rust imports `wasi:filesystem`, Endo.js imports `wasi:http/outgoing-handler`,
closed in-session only by the host's inert WASI stubs). So item 1's *enforcing runtime* (wasmtime + OS
sandbox) stays 🔨; only its confinement *property* is shown. **This does not make baseAgent
production-ready.**

**Bottom line:** deploy baseAgent's *architecture* as your foundation and head start — it gets the hard,
easy-to-botch security decisions right and is honest about its limits. **Do not deploy the reference
implementation as-is as your safety boundary**: the runtime-unforgeability and the service plane are the
build-out above, and two limits (T6, host-as-TCB) are permanent and must be designed around.
