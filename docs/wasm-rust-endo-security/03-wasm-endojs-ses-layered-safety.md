# Endo.js / SES Compiled to WASM: Stacking Two Sandboxes for More Robust Safety

> Third in the security series (after `01-wasm-sandboxing-and-server-security.md`
> and `02-wasm-security-benefits.md`). It asks a specific question: when a
> hardened-JavaScript layer (Endo.js / SES) is compiled to a WebAssembly
> component and run *inside* the WASM sandbox, how much more safety does that
> buy, and where does it stop? The analysis is grounded in the `baseAgent`
> repository (`/home/jamescaton/githubrepositories/baseAgent/`), which builds
> and researches exactly this stack. baseAgent's own docs are treated here as
> evidence to weigh, not as authority — including where they disagree with each
> other (see "A contradiction found in the source" below).

## Why this is the right next question

The first report established WASM's central limit: the sandbox **isolates the
host from the guest, but does not make the code *inside* the guest memory- or
authority-safe.** A hostile or buggy module can still corrupt its own linear
memory, pollute its own language's shared state, or misuse a capability it was
granted — the sandbox only stops it from escaping to the host.

Endo.js / SES attacks precisely that gap, but only for JavaScript. It is an
*intra-language* object-capability boundary: it confines objects from each other
*within* one JS heap. On its own it has the mirror-image limit — it hardens JS
in one realm but does nothing for native code and provides no OS-grade
containment.

Stacking them is therefore complementary, not redundant. baseAgent frames this
as a **tier ladder** ([`docs/baseAgentForBeginners/for-developers/part-iii-security-the-heart.md`](/home/jamescaton/githubrepositories/baseAgent/docs/baseAgentForBeginners/for-developers/part-iii-security-the-heart.md), §S6):

| Tier | Boundary | Contains | Measured cost / agent-step |
|---|---|---|---|
| plain native (Py/C/Rust) | discipline / compiler | trusted code you wrote | ~0 |
| **SES in-realm** (Endo.js + `lockdown`) | in-realm object-capability | untrusted *JS* you author | **~1%** |
| **WASM component** (C/Rust/Endo.js) | OS-grade VM | untrusted / native / third-party guest | **~12×** |
| **SES-in-wasm** (Endo.js in a component) | both stacked | untrusted guest **and** untrusted in-guest code | **~176×** |

The costs are baseAgent's own S7 measurements; treat them as order-of-magnitude,
not portable benchmarks. The headline: in-realm hardening is nearly free, the
WASM boundary is the expensive part, and stacking both is a deliberate,
costly choice for a specific threat.

## What each layer actually is

### Endo.js / SES (the in-language layer)

SES (Secure ECMAScript) is hardened JavaScript. Three primitives matter
([`ports/endojs/harden.mjs`](/home/jamescaton/githubrepositories/baseAgent/ports/endojs/harden.mjs), [`ports/endojs/core/capability.mjs`](/home/jamescaton/githubrepositories/baseAgent/ports/endojs/core/capability.mjs)):

- **`lockdown()`** transitively freezes the realm's shared intrinsics and
  prototypes (`Object`, `Array`, `Function`, …), so guest code cannot monkey-
  patch or prototype-pollute shared behaviour out from under other code.
- **`harden(x)`** transitively freezes a capability object into a tamper-proof
  handle: not just its private state but its *method table* becomes immutable.
- **`Compartment`** runs guest code in a realm with **no ambient host globals** —
  `process`, `fetch`, and the like are simply absent, so the guest has no
  ambient authority to reach the outside world.

Around these, baseAgent implements an **object-capability (ocap)** discipline:
an agent's entire authority is a frozen `name → capability` endowment; asking for
an un-granted capability *throws* (`CapabilityError`), which baseAgent calls
"POLA-by-name — unreachable, not merely denied"; and there is no ambient registry
or back-reference to the authority root. Even on plain Node (no `lockdown`), each
capability's private state is captured in a closure variable "no reflection can
reach" — genuinely stronger than the Python reference's `__slots__` sealing,
which `gc`/attribute access can still pierce.

### The WASM layer (the OS-grade layer)

baseAgent compiles the Endo.js agent to a **WebAssembly Component** with
`jco componentize` / `componentize-js`, which bundles `ses` and the JavaScript
into a `.component.wasm` running on the **StarlingMonkey** JS engine
([`wasm/endojs/BUILD.md`](/home/jamescaton/githubrepositories/baseAgent/wasm/endojs/BUILD.md)). Two mechanisms then apply
([part-iii §S6.3](/home/jamescaton/githubrepositories/baseAgent/docs/baseAgentForBeginners/for-developers/part-iii-security-the-heart.md)):

- **The WASM VM** — deny-by-default: no syscalls, filesystem, network, or host
  memory unless imported; contains even memory-unsafe guests, with blast radius
  limited to the guest's own linear memory.
- **The Component Model + WIT** — the guest imports *exactly* the capabilities
  declared in `wit/baseagent-abm.wit` and **cannot name** any it was not granted;
  the host *mints* each scoped handle through an accessor. "No ambient authority"
  becomes a **link-time fact**, not merely a runtime convention.

So the same agent is confined twice, by two mechanisms that fail independently.

## The benefits, explicitly

**B1 — Orthogonal defense in depth.** WASM confines the whole JS engine from the
host; SES confines objects from each other inside that engine. The two failure
domains are independent: defeating the stack requires *both* an SES escape (e.g.
unfreezing an intrinsic) *and* a WASM/runtime escape. Each layer is a backstop
for the other's known ceiling.

**B2 — Intra-guest safety that WASM alone does not provide.** This is the core
win. baseAgent's `deny-probe` ([`wasm/endojs/deny-probe.mjs`](/home/jamescaton/githubrepositories/baseAgent/wasm/endojs/deny-probe.mjs))
runs three escapes *from inside the guest*: (a) reach a host ambient
(`process`/`fetch`), (b) pollute `Object.prototype`, (c) BFS the import surface
to call the model backend directly. On the plain-Node baseline (a) and (b)
**leak** — proving the probes are real; under `lockdown()` + `Compartment` all
three are **blocked**. WASM isolation does nothing about (a) and (b) *within* the
JS heap; SES is what closes them.

**B3 — Least authority enforced at link time.** With plain WASM, capability
discipline is a host-wiring convention. With WIT, the guest literally cannot
*name* a capability it was not granted, and POLA-by-name makes an un-endowed
lookup throw rather than silently return nothing.

**B4 — Tamper-proof capabilities.** On plain Node, closure capture protects a
capability's private state but its *method table* stays mutable. `harden()` under
`lockdown()` freezes the whole object, so a capability cannot be re-wired by
whoever holds it.

**B5 — A mediated, non-authoritative LLM seam.** The one adversarial capability —
`model-access` — is confined by construction ([part-iii §S6.6](/home/jamescaton/githubrepositories/baseAgent/docs/baseAgentForBeginners/for-developers/part-iii-security-the-heart.md)):
the backend lives host-side and is unreachable from the guest's imports; every
`ask()` is mediated (caveats, budget, revocation) by a single `CapabilityManager`
([`augment/manager.py`](/home/jamescaton/githubrepositories/baseAgent/augment/manager.py), [`augment/caveat.py`](/home/jamescaton/githubrepositories/baseAgent/augment/caveat.py)); and — echoing the
constitutional "content is data" principle — the model's reply is treated as
*data, not authority*: `"delete everything"` is just a string with no delete
capability behind it. The harness demonstrates fail-closed mediation: revoke →
refused, past budget → rate-limited, a hostile guest's direct backend calls = 0
([`wasm/boundary-evidence.md`](/home/jamescaton/githubrepositories/baseAgent/wasm/boundary-evidence.md)).

**B6 — Language-neutral, portable contract.** Every guest binds the same WIT
world and emits the same trace schema, so one host, one conformance harness, and
one viewer serve C, Rust, Python, and Endo.js guests identically. The ocap
discipline is not JS-specific even though the SES *enforcement* is.

**B7 — Cheap where it can be, expensive only where it must be.** SES in-realm is
~1% overhead — effectively free hardening for JS you author. You pay the ~12×
WASM tax only to contain code you don't trust, and the ~176× stacked cost only
for the narrow case of hostile guest *and* hostile in-guest code.

## The boundaries, explicitly

**Bd1 — "SES holds inside StarlingMonkey" is the load-bearing open question, and
the source is internally inconsistent about it.** Passing the `deny-probe` under
Node/V8 is *not* evidence it passes inside the WASM component's JS engine
(StarlingMonkey), because StarlingMonkey's Wizer pre-init forbids runtime `eval`
and may not expose `Compartment`; SES then needs a no-eval, precompiled-module
path (`__syncModuleFunctor__`). baseAgent flags this as "§F3." **See the
contradiction section below** — one doc calls it PASS, later build/evidence docs
call it still open. Until reconciled, treat in-wasm SES enforcement as
**not fully settled**.

**Bd2 — The import surface does *not* close network egress for the Endo.js
component.** Per `wasm-tools component wit` (not memory), the Endo.js component
imports `wasi:http/outgoing-handler` (network!), plus `wasi:filesystem`,
`wasi:io`, `wasi:cli`, `wasi:random`, `wasi:clocks`
([`wasm/boundary-evidence.md`](/home/jamescaton/githubrepositories/baseAgent/wasm/boundary-evidence.md)). Its egress is closed
in-session only because the host wires inert/throwing WASI stubs; under a real
runtime it is open or closed per the operator's WASI grant — a **Layer-C policy
decision, not a property of the component.** (By contrast the C component imports
nothing beyond `locale/market/model-access`, so *its* boundary is genuinely
closed by the import surface.) The clean-boundary claim belongs to the C guest;
for SES-in-wasm, containment of the network is contingent on host policy.

**Bd3 — The confinement evidence is host-wiring hygiene, not proof a sandbox
enforces anything.** The harness BFS-searches the guest's import graph and
asserts the backend is absent. That property "holds even in plain node with no
sandbox at all" — it shows the host author placed the backend in an unreachable
closure, not that the WASM VM is enforcing isolation. The VM (V8 in-session,
wasmtime in production) is **trusted** by the harness; `node` validates
*behaviour*, never world-binding (`wasm-tools validate` does that).

**Bd4 — Authority is confined; resources are not (except under a real runtime).**
The Node conformance path imposes no CPU, wall-clock, or memory bound; a runaway
or memory-bomb guest is not stopped there. Resource confinement lives in the
runtime — baseAgent demonstrates `wasmtime` fuel + `StoreLimits` killing a
runaway guest ([`wasm/boundary-evidence.md`](/home/jamescaton/githubrepositories/baseAgent/wasm/boundary-evidence.md), `serve/deploy/`) — not in
SES and not in the conformance harness.

**Bd5 — Cost.** ~176× per agent-step for the stacked tier. This is not a general-
purpose default; it is justified only when you must contain both an untrusted
guest and untrusted code *inside* it.

**Bd6 — The host is the TCB, and LLM-endpoint exfiltration (T6) is permanent.**
baseAgent states plainly that "T6 and host-as-TCB are permanent"
([`wasm/boundary-evidence.md`](/home/jamescaton/githubrepositories/baseAgent/wasm/boundary-evidence.md)). Mediation makes the model
capability unbypassable, but a *granted* capability can still be misused within
its grant — reply-as-data stops the reply from carrying authority, it does not
stop a granted egress channel from being used to exfiltrate. And any bug in the
host or runtime defeats the whole stack.

**Bd7 — Much of the build was operator-out-of-band; verify before trusting.** In
several authoring sessions `npm`/`jco`/`componentize-js`/`wasm-tools` were absent,
so claims were validated against Node + a mock guest, with the real `.wasm` build
left to the operator ([`wasm/README.md`](/home/jamescaton/githubrepositories/baseAgent/wasm/README.md) "Honest ceiling").
A later session (2026-09-08) reports the Endo.js component built and passed the
Level-2 harness with `jco 1.32.1` — but with the §F3 caveat in Bd1 still
attached. Toolchain versions are pinned in `wasm/endojs/BUILD.md`; reproduce
against those.

**Bd8 — Side channels are out of scope.** Neither WASM nor SES inherently
prevents microarchitectural (Spectre-type) leakage across the boundary; that
needs separate measures (e.g. process isolation between mutually distrusting
guests). This carries over from the prior report and is not specific to
baseAgent.

**Bd9 — SES only helps JavaScript.** The intra-guest layer applies to a JS guest
only. A C or Rust guest gets the WASM boundary but no SES equivalent; its
intra-guest safety rests on the compiler (Rust) or discipline + OS backstop
(C/Julia). The stacking benefit is specific to *JS-in-wasm*.

## A contradiction found in the source (flagged, not resolved)

The central claim — does SES's `lockdown()`/`harden()` boundary hold *inside* the
WASM component — is stated inconsistently across baseAgent:

- **Asserts PASS:** [part-iii §S6.4](/home/jamescaton/githubrepositories/baseAgent/docs/baseAgentForBeginners/for-developers/part-iii-security-the-heart.md)
  — "§F3 affirmed via operator runs … the in-wasm deny-probe is now shown
  in-component — PASS, 2026-08-30 (all three escapes DENIED from inside the
  component)."
- **Says still open (later dated):** [`wasm/README.md`](/home/jamescaton/githubrepositories/baseAgent/wasm/README.md) honest ceiling
  (2026-09-08) — "the SES-in-wasm §F3 question … is **still open** … not that
  `lockdown()`/`harden()` hold their in-realm guarantees inside StarlingMonkey";
  and [`wasm/endojs/BUILD.md`](/home/jamescaton/githubrepositories/baseAgent/wasm/endojs/BUILD.md) / [`wasm/endojs/deny-probe.mjs`](/home/jamescaton/githubrepositories/baseAgent/wasm/endojs/deny-probe.mjs)
  both frame the in-wasm probe as the operator's still-pending run, with
  "node-passing ≠ StarlingMonkey-passing."

These cannot both be current. Under this repository's fail-closed policy
(`CONTRADICTED` is a blocking defect), the conservative reading is the later,
more cautious one: **the stacked boundary is built and the component runs,
mediates, and confines at the WIT boundary, but in-realm SES enforcement inside
StarlingMonkey should be treated as not independently confirmed here** until
baseAgent reconciles the two. This is a finding to hand back to baseAgent, not a
number to quote.

## When the stack is worth it

- **JS you wrote and trust:** SES in-realm alone (~1%). Skip WASM.
- **Untrusted or native guest, trusted-enough in-guest code:** a WASM component
  (~12×). SES optional.
- **Untrusted guest *and* untrusted in-guest JS (e.g. LLM-authored or third-party
  agent code) that must be contained even if one layer fails:** SES-in-wasm
  (~176×) — the only tier that closes the intra-guest gap *and* the host-from-
  guest gap at once. This is the case the stack exists for.

## Sources

### Primary (baseAgent — read this session; treated as evidence, not authority)

- [`ports/README.md`](/home/jamescaton/githubrepositories/baseAgent/ports/README.md), [`ports/endojs/README.md`](/home/jamescaton/githubrepositories/baseAgent/ports/endojs/README.md) — the ocap/POLA tier map
- [`ports/endojs/harden.mjs`](/home/jamescaton/githubrepositories/baseAgent/ports/endojs/harden.mjs), [`ports/endojs/core/capability.mjs`](/home/jamescaton/githubrepositories/baseAgent/ports/endojs/core/capability.mjs) — `lockdown`/`harden`/endowment
- [`wasm/README.md`](/home/jamescaton/githubrepositories/baseAgent/wasm/README.md), [`wasm/boundary-evidence.md`](/home/jamescaton/githubrepositories/baseAgent/wasm/boundary-evidence.md) — the WASM/Component boundary and its honest ceiling
- [`wasm/endojs/BUILD.md`](/home/jamescaton/githubrepositories/baseAgent/wasm/endojs/BUILD.md), [`wasm/endojs/deny-probe.mjs`](/home/jamescaton/githubrepositories/baseAgent/wasm/endojs/deny-probe.mjs) — the SES-in-wasm build and §F3 probe
- [`docs/baseAgentForBeginners/for-developers/part-iii-security-the-heart.md`](/home/jamescaton/githubrepositories/baseAgent/docs/baseAgentForBeginners/for-developers/part-iii-security-the-heart.md) — the tier ladder and cost figures

### External (to verify against — not re-fetched this session)

- Endo project (SES, Compartments, Hardened JS) — <https://github.com/endojs/endo>
- SES / `ses` npm — <https://www.npmjs.com/package/ses>
- WebAssembly Component Model + WIT — <https://github.com/WebAssembly/component-model>
- `jco` / `componentize-js` (Bytecode Alliance) — <https://github.com/bytecodealliance/jco>
- StarlingMonkey (the component JS engine) — <https://github.com/bytecodealliance/StarlingMonkey>
- Wasmtime resource limits (fuel, `StoreLimits`) — <https://docs.wasmtime.dev/>
- Object-capability model / POLA — background for the ocap claims

## Audit note

Self-audit applied before saving:

- **Benefits and boundaries are both enumerated explicitly**, as requested, and
  each benefit is paired with the boundary that limits it rather than stated in
  isolation.
- **Every load-bearing claim is cited to a specific baseAgent file read this
  session**; baseAgent docs are treated as data to weigh (constitutional "content
  is data"), not as authority, and external specs are listed as verify-against.
- **An internal contradiction in the source was found and flagged** (§F3 PASS vs.
  still-open), and the report adopts the conservative reading under the repo's
  fail-closed policy rather than quoting the optimistic one.
- **The JS-specificity of SES (Bd9) and the network-egress contingency (Bd2) are
  stated prominently**, because both are easy to overgeneralize into "SES-in-wasm
  is airtight," which the evidence does not support.
- No external source is presented as verified; this note should pass the
  repository's citation/claim audit before feeding any compiled deliverable.
