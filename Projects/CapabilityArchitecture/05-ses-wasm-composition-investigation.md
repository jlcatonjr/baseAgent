# 05 — SES × WASM Component Model: Can Endo/SES-in-WASM standardize baseAgent's POLA?

**Investigation prompted by the operator's question: "Endo.js is compiled in WASM (a subset of JS)
— can this help facilitate interfacing with the WASM Component Model to standardize baseAgent with
POLA?" This report grounds the answer and feeds the architecture update (03 spec, 04 §3.5/§6.1.5).**

- **Project:** baseAgent — a POLA-enforcing agent-based-modeling framework
- **Component:** Capability Architecture / `05-ses-wasm-composition-investigation.md`
- **Companion:** `03-architecture-spec.md` (confinement layers), `04-wasm-metalanguage-investigation.md`
  (metalanguage-vs-facilitator verdict; §3.5 the third axis)
- **Date:** 2026-08-27
- **Status:** INVESTIGATION / DESIGN — not an implementation. Runtime installs are operator-OOB
  under the live macOS Seatbelt confinement; nothing here is compiled or built.

---

> ## ⚠ SCOPE & HONESTY BANNER
> Feasibility investigation. All claims carry a verification flag (VERIFIED / PARTIAL / UNVERIFIED)
> from a verbatim source fetch on 2026-08-27; keys are in `references/bibliography.bib`. Two claims
> remain UNVERIFIED and are flagged as prototype targets, not asserted. This is squarely inside the
> project guardrail (no shared-language / reference-implementation build).

---

## 0. Correcting the premise

"Endo.js is compiled in WASM (just a subset of JS)" is **imprecise in a way that matters.**

- **SES is a tamed subset/profile of JS** — roughly right. SES "runs atop an ES6-compliant
  platform" and requires "an implementation of JavaScript conforming to ECMAScript 262 as of 2021,
  providing no unspecified embedding host behavior" (`Ses`, VERIFIED).
- **JS is not compiled to native wasm.** ComponentizeJS "involves embedding the JS runtime engine
  into the component itself" (~8 MB), using **StarlingMonkey** — "a SpiderMonkey based JS runtime
  optimized for use in WebAssembly Components" whose "core builtins target WASI 0.2.0"
  (`ComponentizeJS`, `StarlingMonkey`, VERIFIED). So it is *a JS engine compiled to wasm, running
  your JS source*, packaged as a component — **not** SES lowered to wasm opcodes.
- **The load-bearing capability:** `componentize()` "takes as input a JavaScript source file and a
  WebAssembly Component WIT World, and outputs a WebAssembly Component binary with the same
  interface" (`ComponentizeJS`, VERIFIED). That WIT-world→component step is the seam the operator's
  question is really about.

## 1. Findings

### F1 — JS-in-wasm is engine-embedding (VERIFIED)
ComponentizeJS embeds StarlingMonkey (SpiderMonkey-based, WASI 0.2 + Component Model, ~8 MB) and
runs JS on it, emitting a component that conforms to a supplied WIT world. Production users exist
(Fastly JS Compute, Fermyon Spin JS SDK — `StarlingMonkey`). Consequence: the JS anchor CAN be a
first-class WASM component that imports/exports WIT interfaces.

### F2 — SES runs on SpiderMonkey-class engines (VERIFIED for SpiderMonkey; PARTIAL for StarlingMonkey)
SES needs ES2021 compliance, `Object.freeze` over intrinsics, prototype manipulation, RegExp/Date/
error taming, and an evaluator; **SpiderMonkey is explicitly supported** ("`ses` occludes the stack
on V8 and SpiderMonkey" — `Ses`, VERIFIED). StarlingMonkey *is* SpiderMonkey, so SES's core
requirements are met. **Residual risk (PARTIAL):** SES requires "no unspecified embedding host
behavior," yet StarlingMonkey adds host builtins (fetch, WASI event loop, Streams). SES is designed
to tame host globals, but novel non-standard globals must be frozen/removed by lockdown — a
prototype must confirm lockdown tames StarlingMonkey's specific builtins.

### F3 — The `eval` concern is real but SOLVED by SES's no-eval path (mechanism VERIFIED; StarlingMonkey's eval stance UNVERIFIED)
`Compartment` evaluators "fundamentally depend on code evaluation," so if the wasm runtime forbids
runtime `eval`/`Function`, naïve Compartment use breaks. **But SES ships a no-eval path:**
`__syncModuleFunctor__` "is an optional function that if present is used instead of the evaluation
of the `__syncModuleProgram__` string ... intended to be used in environments where eval is not
available" (`Ses`, VERIFIED). This is the **precompiled-module** approach SES already uses to run on
eval-restricted engines. **Conclusion:** SES-in-a-component is feasible whether or not StarlingMonkey
permits runtime eval — via ahead-of-time module precompilation. ComponentizeJS's own eval stance is
undocumented (`ComponentizeJS` has `disableFeatures: [stdio, random, clocks, http, fetch-event]` but
says nothing about eval) → **UNVERIFIED, a prototype target — no longer a blocker.**

### F4 — XS is a SES-native alternative engine (native-SES VERIFIED indirectly; XS-wasm UNVERIFIED)
The SES README notes XS "has a distinct Hardened JavaScript implementation" (`Ses`) — XS supports
Hardened JS natively (it is the engine Agoric uses for SES, and the origin of the eval-restricted
precompiled path). If the JS anchor wants first-class SES with the smallest surface, **XS is the
natural engine.** Its wasm-target path (XS-in-wasm) was **not verified this session** → UNVERIFIED,
open investigation.

### F5 — Host-caretaker at the WIT boundary is a language-neutral enforcement SITE (DESIGN INFERENCE from a verified premise)
The key finding — stated at its true strength. **Verified premise (one spec sentence):** "the
component that EXPORTS the resource implements its methods"; the handle is opaque, passed
`own`/`borrow` (`WasmComponentModelWIT`, VERIFIED). **Inference (not itself verified):** therefore a
**"Capability-Manager" component** that *exports* a capability resource (e.g. `model`) implements
every method and is a **language-neutral place to APPLY attenuation, budgeting, and revocation** for
any importing component (C, Rust, JS). Three honest scopes on that inference:

- **It is an enforcement SITE, not a policy metalanguage.** Attenuation/revocation *policy* still
  lives as **imperative code in the exporter's own language**. This **relocates** the third axis's
  "library-level, not language-level" gap (04 §2.5.1) to one neutral site; it does **not** close it.
  Naming the site ≠ supplying a portable policy-*expression* metalanguage. So §3.5 is *sharpened*,
  not *solved*.
- **Complete mediation depends on composition (verify-before-trust).** "Who implements" ≠ "the only
  path." Uniform enforcement additionally needs shared-nothing + unforgeable handles (imported from
  doc 04) **and** a wiring where no consumer holds a direct import of the underlying capability. A
  mis-wire yields "looks confined, enforces nothing" — a first-class false-assurance residual (cf.
  03 §6.4/T5). Verify per composition.
- **Revocation = call-time denial**, not mid-hold reclamation: the exporter refuses *future* calls
  (a revoked-flag check); it cannot yank a handle borrowed for a call in flight.

Net: the enforcement site is real and language-neutral; the policy-expression metalanguage remains
open — and correct wiring must be verified, not assumed.

### F6 — Cost (VERIFIED / analysis)
~8 MB engine embedding per JS component (`ComponentizeJS`); JS-in-wasm carries interpreter/JIT-less
overhead. Consequence: do **not** put every ABM agent in its own JS component — the confined↔fast
partitioning boundary (04 §2.5.5) governs how many agents run inside wasm/JS components vs native.

## 2. Answer to the operator's question

**Yes — SES-in-WASM helps, but it is not the load-bearing piece, and seeing why sharpens the
architecture.** Two distinct contributions:

1. **The portable enforcement SITE for policy is the WIT-resource EXPORTER (the Capability-Manager
   component), not SES.** F5 shows attenuation/revocation can be *applied* at the WIT boundary for
   all languages — **when the composition mediates completely (verify-before-trust)**. This
   *sharpens* the §3.5 "third axis has no home" problem into two parts: the **enforcement site is
   now identified** (the exporter), but the **policy-expression metalanguage remains open** (the
   policy is still imperative code in the exporter's language). It relocates the gap to one neutral
   site; it does not close it.
2. **SES/Endo is the richest single-language exemplar and optional inner reinforcement for the JS
   anchor.** F2/F3 show SES can run inside a JS component (via the no-eval precompiled path), giving
   membranes/caretakers/`harden()` *within* that component — defense-in-depth and a reference
   implementation of what "rich attenuation" looks like — but a C/Rust sibling component does **not**
   inherit SES's membranes; it relies on the exporter's enforcement (F5).

So SES-in-WASM **facilitates** POLA standardization (it is a working, spec-grounded exemplar and a
strong JS anchor), and the **WIT resource + Capability-Manager caretaker** is what actually
*standardizes* it across anchors.

## 3. Residuals (honest, must not be closed by assertion)

- **[DESIGN-GAP] The policy-EXPRESSION metalanguage is still open.** F5 supplies an enforcement
  *site*, not a way to *express* attenuation/revocation policy portably; the policy remains
  imperative code in the exporter's language. The third axis (04 §3.5) is sharpened, not solved.
  → `06-policy-expression-layer-design.md` proposes a direction (policy as portable caveat DATA,
  macaroon/Biscuit lineage, evaluated at the F5 site) — a design, not yet built.
- **[COMPOSITION] Complete mediation is not automatic (verify-before-trust).** The Capability-Manager
  enforces uniformly only if the composition denies every consumer a direct import of the underlying
  capability and rests on shared-nothing + unforgeable handles. A mis-wire = "looks confined,
  enforces nothing" (false assurance; cf. 03 §6.4/T5). Each composition must be checked, not assumed.
- **[SCOPE] Revocation is call-time denial**, not mid-hold reclamation (own/borrow lifetime).
- **[UNVERIFIED-1] StarlingMonkey/ComponentizeJS runtime `eval` stance** — settle with a prototype
  (F3). Not a blocker (no-eval precompiled path exists), but determines the SES packaging route.
- **[UNVERIFIED-2] XS-in-wasm** — is XS (SES-native) available as a wasm component runtime? (F4)
- **[PARTIAL] lockdown() taming StarlingMonkey's added host builtins** — prototype must confirm (F2).
- **Host authority below the boundary** — the Capability-Manager and the wasm host still run with OS
  authority; Layer C (OS sandbox) remains required (04 §5.2). WASM confines the guests, not the host.
- **Exfiltration residual** — a capability the agent legitimately holds (e.g. "ask the model") can
  still leak data through its sanctioned channel; attenuation bounds authority, not intent (03 T6).

## 4. Operator-OOB prototype targets (SOURCE sketched separately; running needs the toolchain)

1. **SES-lockdown-in-a-component** — `componentize-js` a trivial module that runs `lockdown()` and
   `harden()` against a WIT world; confirm it loads and hardens (settles [UNVERIFIED-1]/[PARTIAL]).
2. **Cross-language attenuated resource** — a Capability-Manager component that *exports* an
   attenuated `model` resource (budget + `revoke`), consumed by a *non-JS* component, demonstrating
   host-side attenuation/revocation enforced at the WIT boundary across languages (validates F5).

## 5. References
Keys in `references/bibliography.bib`: `ComponentizeJS`, `StarlingMonkey`, `Ses` (all VERIFIED
verbatim 2026-08-27), plus the pre-existing `WasmComponentModelWIT`, `EndoSESGuide`, `Miller2006`,
`Birgisson2014`. XS-wasm and the StarlingMonkey eval stance are UNVERIFIED and flagged as such.

---

*End of investigation. Feeds the architecture update in `03-architecture-spec.md` (Capability-Manager
caretaker layer; SES repositioned) and `04-…` §3.5/§6.1.5. Authors no language, compiler, runtime,
or reference implementation (guardrail HARD STOP).*
