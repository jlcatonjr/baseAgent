# Part V — Reference matter

## Glossary {#S10}

Terms as this handbook uses them. Where a term names a security property, the honest ceiling is noted.

- **ABM (agent-based model)** — a model built from many agents, each with state and a `step()` the
  scheduler runs each tick; interesting behaviour *emerges* from local interaction.
- **Agent** — the base object: identity + endowment + `step()`. Reaches the world only through its
  endowment.
- **Ambient authority** — authority available "for free" (globals, a `model` back-reference) without
  being granted. baseAgent has **none**: authority is grant-only.
- **POLA (Principle of Least Authority)** — give each component exactly the authority it needs, no more.
  The framework's organizing principle.
- **Object-capability (ocap)** — a security model where authority *is* an unforgeable reference; you can
  act only through references you hold, and you delegate by passing them.
- **Capability** — a scoped, attenuated, unforgeable handle to one sliver of authority (a neighbourhood
  view, an RNG stream, a market handle, "ask the model").
- **Endowment** — the set of capabilities a model grants an agent at construction; the agent's entire
  "world."
- **Attenuation** — narrowing a capability to expose only the minimum (counts not neighbours; post
  orders not the order book). Monotonic: you can narrow, never widen.
- **Authority root** — the `Model`: it owns the world and mints/hands down every capability.
- **Mediation** — routing every use of an adversarial capability through a trusted checkpoint (the
  `CapabilityManager`) that verifies *before* it trusts.
- **Revocation** — withdrawing a granted authority after the fact (a caveat/mediation concern).
- **Augmentation** — adding a capability (notably `model-access`) to an agent's endowment; an augmented
  agent is the same base class plus that capability.
- **Plain vs augmented agent** — plain = trusted, no `model-access`, native/fast; augmented = holds
  `model-access`, assumed adversarial, confined tier.
- **SES (Secure ECMAScript)** — a hardened subset of JavaScript. `lockdown()` freezes shared
  intrinsics; `harden()` transitively freezes an object into a tamper-proof ocap handle. Ceiling:
  confines JS in one realm, not native code.
- **WIT (WebAssembly Interface Types)** — the language-neutral interface description; declares the
  `plain-agent` / `augmented-agent` **worlds** and the capability interfaces.
- **Component Model** — the WASM layer above raw modules that gives typed imports/exports and
  **resources** (host-owned handles). Turns "no ambient authority" into a link-time property.
- **WASI** — the WebAssembly System Interface; the (denied-by-default) way a component could reach
  system resources — granted only if the host imports it.
- **World** — a WIT unit naming exactly what a component imports/exports. `plain-agent` vs
  `augmented-agent` is the plain/confined split.
- **Resource** — a host-owned, unforgeable handle in the Component Model (e.g. the `model` behind
  `ask`). The guest holds the handle, never the thing.
- **Accessor** — the host-minted way a guest obtains its scoped handle (`get-view`, `get-model`); the
  guest cannot fabricate one.
- **Caveat** — a small typed predicate carried as *data* with a capability, checked on every call
  (macaroon/Biscuit lineage). Attenuation-as-data. Enforcement logic is ✅ built; the portable token
  engine is ⚙ design-only.
- **Confinement** — preventing code from reaching authority it wasn't granted; the strength depends on
  the tier (discipline → SES → wasm).
- **Blast radius** — how far a fault/compromise can reach. In the wasm tier, a memory-unsafe guest's
  blast radius is its *own* linear memory.
- **Route-C / Route-W** — the two ways a native language enters the framework: **Route-C** = the C-ABI
  seam (opaque handles; OS backstop), **Route-W** = compiled to a WASM component (the sandbox boundary).

## Sources & further reading {#S11}

The authoritative material behind this handbook. A consolidated claim→source map is in
[`../SOURCES.md`](../SOURCES.md).

**The design spine — `Projects/CapabilityArchitecture/`:**

- `01-agent-model-and-capability-augmentation.md` — the vision, the plain base, the augmentation relation (S1, S3, S6.6).
- `03-architecture-spec.md` — the Capability-Manager enforcement site.
- `04-wasm-metalanguage-investigation.md` — why wasm, the boundary (S6.3).
- `05-ses-wasm-composition-investigation.md` — SES inside wasm, §F3 (S6.4).
- `06-policy-expression-layer-design.md`, `07-caveat-policy-layer-spec.md`, `13-caveat-datalog-termination.md` — the policy/caveat direction (S6.5, ⚙).
- `08-language-port-architecture.md` — the ports and their POLA properties (S5, S6.1).
- `14`, `15`, `16` — architecture graphs and metaplans.
- `development/G-validation-evidence.md` — §F3 affirmation + Route-W validation + the in-wasm deny-probe shown in-component (RB1 PASS, 2026-08-30; S6.4).

**The code:**

- `baseagent/` — the runnable Python reference (`agent.py`, `capability.py`, `model.py`, `scheduler.py`, `space.py`) + the three models; `tests/` (46 tests).
- `augment/` — the Track-C/D logic tier: `manager.py` (complete mediation), `caveat.py` (caveat enforcement).
- `ports/` — C, C++, Rust, Endo.js, Julia realizations of the same contract.
- `wit/baseagent-abm.wit` — the interface spine; `viz/trace-schema.md` — the data spine.
- `wasm/` — the WASM components (Route-W) and `wasm/bench/` (the measured battery of S7).
- `viz/` — the live viewer (S8).

**Where to go next by edition:** developers → [`../for-developers/`](../for-developers/) (build/run/choose
a tier); researchers → [`../for-researchers/`](../for-researchers/) (ABM + ocap from first principles);
non-technical → [`../for-everyone/`](../for-everyone/) (the story without the code).
