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

**The residuals are now on a standing register, and "never closed" is mechanically enforced.**
[`docs/residuals-register.md`](../../residuals-register.md) records **R1 (T6)** and **R2 (host-as-TCB)**
— each with its precise statement, why it cannot be closed, its current bound, monitoring, owner, and
review cadence. And a CI lint, [`scripts/check_no_closed_residual.py`](../../../scripts/check_no_closed_residual.py)
(with `tests/test_no_closed_residual.py`, 7 tests), **fails the build the moment any prose in the repo
attaches a closure word — closed, eliminated, resolved — to either permanent residual.** The guard is
sentence-scoped and negation-aware, so it still permits the honest, *legitimate* closures —
"T1/T4/T5/DoS *are* closed on Linux" passes — while catching any drift toward overclaiming the two
permanent residuals. The discipline this whole chapter
insists on ("document T6 as an open channel, never as closed") is thus no longer a convention a writer
must remember; it is a test that fails.

Two **handoff specs** accompany the register: [`docs/specs/t6-bounding.spec.md`](../../specs/t6-bounding.spec.md)
(the egress controls that *bound* T6 — single-endpoint allow-list, outbound DLP, rate/size caps, OWASP-LLM
injection screening, with acceptance gates) and [`docs/specs/host-tcb-hardening.spec.md`](../../specs/host-tcb-hardening.spec.md)
(a minimal-TCB + wiring-verification checklist against the doc 03 §6.4 mis-wiring failure mode). Both frame
every control as a **bound, never a closure.**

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
`serve/` is the trusted host's *inside*; its wasmtime runtime boundary + Layer-C OS sandbox are now
demonstrated and composed around it on real Linux (next). See
[`../../modeling-vs-production.md`](../../modeling-vs-production.md).

**Runtime boundary + OS sandbox — now demonstrated *and composed* on real Linux** (what was 🔨 above).
The tiers are shown working on the target ([`../../../serve/deploy/`](../../../serve/deploy/)):
- **Item 1 — enforcing runtime ✅.** The real C component runs under a genuine **wasmtime 48** runtime
  with model-access **mediated** (revoke → the backend is *not reached*, `backend-calls=0`), the backend
  a host closure with no guest path, under fuel + memory limits (`component-host/`). This is the real
  Component-Model runtime enforcing the boundary — stronger than the `jco`→`node` behaviour gate.
- **Item 2 — resource limits ✅.** wasmtime fuel kills a runaway; `StoreLimits` contains a memory-bomb.
- **Layer-C OS sandbox ✅ 4/4 on a real Linux VM:** network-namespace egress-deny (**T5**), `bwrap`
  read-only-root (**T1/T4**), cgroup `MemoryMax` OOM-kills a memory-bomb (**DoS**), `NoNewPrivs=1`.
- **End-to-end composition ✅ on Linux** (`linux-e2e/`): the wasmtime host runs *inside* the Layer-C
  gates — the mediated agent, network-isolated and memory-capped, on the real kernel.

**This still does not make baseAgent a finished product.** What remains is the **operational plane** —
egress proxy, secrets broker, request gateway, telemetry, multi-tenant orchestration — which is
deployment engineering, not new capability. And two limits stay ⛔ **permanent**: T6 (LLM-endpoint
exfiltration, bounded but never closed) and host-as-TCB.

**The operational plane now has an in-session blueprint 🔨 (reference, not a deployment).**
[`serve/deploy/operational-plane.md`](../../../serve/deploy/operational-plane.md) is an **A1–A7 index**
that separates, item by item, what exists in-session (reference/spec) from what stays operator-OOB (the
real thing). The egress control point has a tested reference,
[`serve/deploy/egress_reference.py`](../../../serve/deploy/egress_reference.py) — an `EgressGuard` that
allow-lists one endpoint and applies DLP + rate + size (5 acceptance gates,
`tests/test_egress_reference.py`) — but it is marked, emphatically, **reference logic, not a network
boundary**: in-process an agent bypasses it exactly as `serve/`'s reflection bypass shows, and it *bounds*
T6 only once the OS layer (Layer C) forces the agent's sole egress through the proxy that enforces it. The
enforcing proxy, the secrets broker, the gateway, and telemetry themselves stay 🔨 **operator-OOB** — the
blueprint indexes them, it does not stand them up. **No production is stood up in-session.** (The
handbook-scoped suite is **71 `pytest` passing**: 46 modeling core + 25 app-tier/production reference —
13 `serve/`, 5 egress, 7 never-closed guard. A bare `pytest tests/` now collects the whole repo, ~600+
tests across all tiers; these 71 are the handbook subset.)

**Bottom line:** every security tier is now **demonstrated and composed on real Linux** — the hard,
easy-to-botch decisions are right and shown working — and the operational plane above it now has a
**blueprint + specs + a tested egress reference**, with its enforcing deployment (proxy / secrets /
gateway / telemetry) the remaining engineering. A production deployment is that operational plane plus the
two permanent ⛔ residuals; it is no longer a question of unproven capability.
