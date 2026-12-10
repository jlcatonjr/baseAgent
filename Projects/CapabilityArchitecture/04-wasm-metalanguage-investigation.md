# 04 — WebAssembly as baseAgent's Portable Metalanguage: An Investigation

**Can WebAssembly (core + WASI + the Component Model / interface types) *serve as*, or merely
*facilitate*, the language-neutral metalanguage baseAgent needs — the template that "ports to
existing languages" while preserving object-capability / POLA confinement of a potentially
adversarial LLM agent?**

- **Project:** baseAgent — a generalized, POLA-enforcing agent-based-modeling framework
- **Component:** Capability Architecture / `04-wasm-metalanguage-investigation.md`
- **Track:** Track B — modeled-agent confinement, **reframed** to the WASM-metalanguage question
- **Plan:** `tmp/by-week/2026-W35/trackb-agent-confinement.plan.md` (reframed per the metaplan
  GLOBAL GUARDRAIL in `scratchpad/metaplan-coordination/CONSTRAINTS.md`)
- **Companion:** `03-architecture-spec.md` (the four-layer confinement spec — this document does
  **not** replace it; it answers a distinct question the 03 spec deliberately left open)
- **Date:** 2026-08-27
- **Status:** **INVESTIGATION / DESIGN — not an implementation.** See the banner and §0.

---

> ## ⚠ SCOPE & HONESTY BANNER — read before citing
>
> **This is a feasibility investigation, not a build.** Per the operator's reframe (metaplan
> GLOBAL GUARDRAIL), baseAgent is **not** proceeding to develop its shared/metalanguage or any
> C / Endo.js reference implementation. This document only *investigates whether WASM can be, or
> can enable, that metalanguage.* **C and Endo.js/SES appear here as substantive pseudo-templates**
> — illustrative reference points for what the metalanguage must express — **never as things built
> or specified for construction here** (§0, §4).
>
> **Grounding posture.** The core-WASM / WASI / Canonical-ABI claims rest on cited sources
> (`WASIDesignPrinciples`, `WasmCanonicalABI`, `EndoSESGuide`, `TC39Compartments`, and the Track B
> report `TrackBLanguageAnchor`). Claims that turn on **Component-Model / WIT specifics**
> (`resource` handles, shared-nothing instances, `world`/`interface` binding generation) are
> **corroborated against the WebAssembly Component Model specification but are not yet grounded by
> a dedicated entry in this project's bibliography** — they are flagged inline as
> **[CM-SPEC → VERIFIED 2026-08-27; see §8]** and must be read verbatim before appearing in a compiled
> deliverable (researchteam fail-closed rule).
>
> **Dependency on Agent A (corpus grounding).** The security/ABM/ocap source corpus
> (`source-corpus-surface5`) is **operator-OOB-pending** at the time of writing (Agent A had not
> yet posted `status-source-corpus-surface5.md`). This document therefore relies only on the
> already-grounded Phase-1/Track-B citations and does **not** assert anything that needs the
> corpus. Where a claim *would* benefit from corpus grounding, it is marked
> **[CORPUS-PENDING]**.

---

## 0. Framing — the reframe and the hard stop

The metaplan's original Track B intent — and the surrounding metaplan — was heading toward
*developing* baseAgent's shared/metalanguage and its C / Endo.js reference implementations. The
operator has **halted that** and substituted a prior question: **before building any metalanguage,
determine whether WebAssembly already is one, or can stand in for the confinement-critical part of
one.**

Two guardrails govern everything below:

1. **HARD STOP (guardrail).** No shared-language grammar, compiler, or runtime is authored here;
   no C or Endo.js *reference implementation of baseAgent* is written here. Permitted:
   feasibility analysis, comparison, spec/architecture writing, and **proof-of-*concept-denial***
   prototypes that *demonstrate a confinement mechanism* (not a language implementation). §7 maps
   each plan step to this line.
2. **C and Endo.js/SES are pseudo-templates.** They are used to *express what the metalanguage
   must capture* — object-capability semantics, POLA / no-ambient-authority, per-agent
   confinement of an adversarial LLM agent, confused-deputy safety, attenuated authority — not as
   deliverables (§4).

---

## 1. The question, made precise

"Metalanguage" is used loosely in the metaplan; the investigation only becomes tractable once the
two readings are separated, because **WASM scores very differently on each.**

- **WASM *as* the metalanguage (the strong claim).** baseAgent's language-neutral template *is*
  authored as — or compiled to — WebAssembly, and every "port to an existing language" is derived
  from that WASM artifact (either by running the WASM under that language's host, or by generating
  that language's bindings from the WASM interface). Here WASM is the **source of truth** for the
  template.
- **WASM *as* a facilitator (the weak claim).** baseAgent's template is authored in some *other*
  metalanguage (or maintained as parallel idiomatic ports), and WASM is one **confinement /
  sandbox substrate those ports target** when they must run untrusted agent-authored code. Here
  WASM is a **runtime boundary**, not the source of truth. **This is exactly the role the 03 spec
  already assigns WASM (its Layer B).**

The investigation's job is to test the strong claim honestly and, where it fails, to say *which
narrower claim survives*. The answer that emerges (§3) is a split:

- **WASM core is a facilitator, not the metalanguage** — it is a compile *target* and execution
  substrate, not a language you author the template's behavior in.
- **The Component Model's interface layer (WIT) is a genuine candidate for the *interface /
  capability-contract* slice of a metalanguage** — the language-neutral description of *which
  capabilities exist and how they are passed*, from which C/Rust/JS/Python bindings are generated.
  It is a metalanguage of *interfaces*, not of *behavior*.

---

## 2. Can WASM express the ocap / POLA capability-passing model baseAgent needs?

Measured against the Track B POLA criteria (`TrackBLanguageAnchor` §2: S1 no-ambient-authority,
S2 unforgeable/attenuable capabilities, S3 confused-deputy safety, S4 confinement of untrusted
code). The short answer: **at the capability-*passing* and confinement level, remarkably well; at
the capability-*attenuation/revocation* and behavioral-authoring level, only partially.**

### 2.1 Core WASM

A core WASM module **starts with no ambient authority and can only do what the host explicitly
grants**: it can call only the functions the host *imports* into it, touches only its own **linear
memory**, and has no built-in filesystem, socket, clock, or process API (`WASIDesignPrinciples`,
PRIMARY/DOCS). This is a strong structural realization of **S1 (no ambient authority)** and **S3's
precondition (import-only surface)**: an un-imported capability is not "denied by policy," it is
*unreachable by construction*.

The limit at the core level: core WASM's only types are numbers (`i32/i64/f32/f64`, plus
references in later proposals). A "capability" at this level is, at best, an integer index into a
host-side table — which the host must interpret and guard. Unforgeability is therefore a *host*
property, not yet a *language* property. That gap is what the Component Model closes (§2.3).

### 2.2 WASI (the system-interface layer)

WASI is capability-oriented by design: **no ambient authority; handles are unforgeable; filesystem
access exists only through *preopened* directories handed in at instantiation** — a directory file
descriptor *is* the capability, and there is no "open any path by name" primitive
(`WASIDesignPrinciples`, PRIMARY/DOCS). This is the direct WASM analogue of the C/OS
**"the fd is the capability"** model (Capsicum `cap_enter()`; Landlock path-beneath rules;
`SCM_RIGHTS` fd-passing — `Watson2010Capsicum`, `Landlock`, `UnixScmRights`). WASI Preview 1 is the
POSIX-flavored fd/preopen snapshot; **WASI 0.2 / Preview 2 is a stable set of WIT definitions that
components target** (`WasmComponentIntro`), expressing these same capabilities as typed interfaces
**[CM-SPEC → VERIFIED 2026-08-27; see §8]**. Either way, WASI delivers real **S1** and a real **S4 (confinement of untrusted code)**
substrate — it is purpose-built to run components you do not trust.

### 2.3 The Component Model, WIT, and the Canonical ABI

This is where WASM most closely resembles an ocap *language* rather than only a sandbox:

- **Shared-nothing instances.** Each component instance has its **own linear memory**; components
  cannot see each other's memory. Values crossing a component boundary are **copied** through the
  **Canonical ABI**, which lowers high-level interface types to core WASM (`WasmCanonicalABI`,
  PRIMARY/DOCS). This is a stronger isolation default than a shared heap — it is *isolation by
  construction between instances*, not merely *within* one.
- **`resource` types = unforgeable, typed handles.** WIT (the Component Model's interface
  definition language) lets an interface declare `resource` types: opaque handles the guest holds
  but cannot fabricate, forge, or dereference — they are engine-managed references, passed
  `own`/`borrow`, that name a capability held on the other side of the boundary **[CM-SPEC → VERIFIED 2026-08-27; see §8]**. This is a language-level realization of **S2 (unforgeable
  capabilities)** and the core of **S3 (confused-deputy safety)**: a component receives a *handle
  to* "ask the model," never the model instance, so calling through the handle cannot leak the
  callee's authority to the caller — the same property the 03 spec assigns to Endo.js attenuated
  facets (§4.A of `03-architecture-spec.md`), obtained here by the ABI rather than by a JS
  membrane.
- **`world` / `interface` = the capability contract.** A component's `world` names exactly the
  imports it requires and the exports it offers. That is a machine-checkable statement of *least
  authority*: the component's total possible authority is the closure of its imports, and nothing
  else is in scope **[CM-SPEC → VERIFIED 2026-08-27; see §8]**. Note that an adversarial capability
  such as "ask the model" is one an agent's `world` **optionally imports** — a *plain* agent
  (`01-agent-model-and-capability-augmentation.md` §2, §6) imports **none** of the adversarial
  capabilities, so its import closure names no LLM/harness at all; endowing that capability is one
  added `world` import, which is exactly what pulls the agent into the confined tier (`01` §4–§5).

### 2.4 Scorecard (WASM vs the Track B POLA criteria)

| Criterion | Core WASM | WASI | Component Model + WIT | Verdict |
|---|---|---|---|---|
| **S1 no ambient authority** | Yes (import-only) | Yes (preopens) | Yes (`world` imports) | **Strong fit** |
| **S2 unforgeable capabilities** | Host-side only (integer indices) | Yes (unforgeable handles) | **Yes — `resource` handles** | **Strong fit** at CM level |
| **S3 confused-deputy safety** | Precondition only | Partial | **Yes — pass a handle, not the object** | **Strong fit** at CM level |
| **S4 confine untrusted code** | Sandboxed linear memory | Purpose-built | Shared-nothing instances | **Strong fit** |
| **S2b attenuation / revocation** | No | No | **Handle exists, but attenuation/revocation is library-level, not language-level** | **Partial — same macaroon gap as agentteams P2** |

### 2.5 Where WASM falls short of the ocap model baseAgent needs

Honest ceilings — each is a reason the *strong* metalanguage claim does not hold outright:

1. **Attenuation and revocation are not in the language.** A WIT `resource` is unforgeable, but
   WASM gives you no built-in *caretaker* (a revocable forwarder) or *attenuated* capability
   (a handle strictly weaker than the one you hold). Those must be built as host-side or
   guest-side library patterns — precisely the gap the 03 spec flags for agentteams **P2**
   ("a macaroon without a macaroon's guarantees") and that the Miller caretaker lineage and the
   macaroon/Biscuit work address (`Miller2006`, `Birgisson2014`, `Biscuit`). WASM does **not**
   close it for free. **[CORPUS-PENDING]** for the deeper ocap-literature grounding.
2. **WASM confines *code*, it does not *author behavior*.** Core WASM is a compile target; you do
   not realistically hand-write an agent's decision logic in `.wat`. So even in the strongest
   reading, the *behavioral* half of a "template" must come from some source language that *emits*
   WASM — meaning the authoring metalanguage is upstream of WASM, not WASM itself (§3).
3. **The host is still ambient below the sandbox.** WASM confines the guest, but the *host* that
   instantiates it (the WASM engine embedder — e.g. the native Goose process, a Node/Endo host)
   runs with full OS authority. If the untrusted agent's reach includes native code *outside* the
   WASM guest (a native hot-loop, the Goose harness itself), WASM confines none of it — that is
   Layer C's job (§5).
4. **Intra-instance memory unsafety remains.** WASM guarantees the guest cannot escape its linear
   memory, but *within* that memory it offers no memory safety — a bug in agent-authored C→WASM
   can corrupt the guest's own state (a control-flow-integrity concern *inside* the sandbox), even
   though it cannot escape it. The confinement boundary holds; the guest's internal integrity is
   the guest's problem.
5. **Cross-boundary copy cost.** Shared-nothing isolation means values are *copied* across
   component boundaries. For a large ABM (many agents, frequent boundary crossings) this is the
   **same partitioning question** the Track B report raised for Endo.js↔native
   (`TrackBLanguageAnchor` §7): where is the line drawn between confined (WASM) and fast (native)?
   It does not change the confinement claim, but it constrains *how much* of the model can live
   inside the boundary.

---

## 3. Metalanguage vs facilitator — arguing the distinction

**Definitions (restated for the argument).** *Metalanguage* = the language-neutral **source of
truth** for the template, from which ports are derived. *Facilitator* = a **runtime boundary** the
ports target. The two are not mutually exclusive, and the honest result is that WASM lands mostly
on the facilitator side, with one real foothold on the metalanguage side.

### 3.1 The strong claim (WASM *is* the metalanguage) — rejected as stated

If WASM were the metalanguage, baseAgent's template would be authored as / compiled to a WASM
artifact, and "porting to C / Rust / Python / Julia / Endo.js" would collapse into one of two
narrower operations:

- **"Run the WASM under each language's host embedder."** But then the *port* is not idiomatic
  source in that language — it is the same WASM binary hosted differently. That contradicts the
  metaplan's own premise, articulated in the Track B report, of a **"template that ports to many
  languages"** as *source* (`TrackBLanguageAnchor` §1, §3: the anchor is "the thing the ports can
  all bind to," and the named ports are C, Rust, C++, Python, Julia, Endo.js as **languages**, not
  as WASM hosts).
- **"Generate each language's bindings from the WASM/WIT interface."** This is real and valuable —
  but it generates the *interface surface*, not the *behavior*. You still author the behavior
  somewhere, and that somewhere is the actual metalanguage.

Either way, WASM core cannot be the whole metalanguage, for the structural reason in §2.5.2: it is
a **target**, not an authoring language. The template's behavior must originate upstream.

### 3.2 The surviving foothold — WIT as an *interface* metalanguage

WIT is language-neutral **by design**: its purpose is to describe an interface once and generate
idiomatic bindings for many languages (C, Rust, JS, Python, …) that meet at the Canonical ABI
**[CM-SPEC → VERIFIED 2026-08-27; see §8]**. That is *exactly* the shape of the capability-contract slice
of baseAgent's metalanguage: **"here are the capabilities a modeled agent may hold, their types,
how they are passed (`own`/`borrow`), and which are unforgeable `resource` handles."** For that
slice — the **ocap interface**, the part most load-bearing for confinement — WIT is a credible
*metalanguage of interfaces*: author the capability contract in WIT, derive C / Rust / Endo.js
capability shims from it. It does not describe agent decision logic, and it should not be asked to.

### 3.3 The facilitator claim (WASM as confinement substrate) — accepted, and already the 03 position

The 03 spec already places WASM/WASI as **Layer B: the language-agnostic substrate for running an
adversarial agent's *authored code***, the bridge between the Endo.js (managed) and C (bare-metal)
anchors (`03-architecture-spec.md` §4.B). Nothing in this investigation weakens that; it
*strengthens* it, because the facilitator reading is where WASM's S1/S3/S4 strengths (§2.4) pay off
without over-claiming an authoring role it cannot fill.

### 3.4 Verdict

| Reading | Holds? | Why |
|---|---|---|
| WASM core **is** the metalanguage (author/derive the whole template) | **No** | Compile target, not an authoring language; ports would stop being idiomatic source (§3.1) |
| **WIT is the *interface* metalanguage** (capability contract → generated bindings) | **Promising / partial-yes** | Language-neutral IDL with unforgeable `resource` handles; captures the ocap *interface*, not behavior (§3.2) |
| WASM **facilitates** (confinement substrate the ports target) | **Yes** | Strong S1/S3/S4 fit; already the 03 spec's Layer B (§3.3) |

**Net:** WASM is best understood as **a facilitator plus a partial interface-metalanguage (via
WIT)** — not as baseAgent's whole portable metalanguage. The authoring metalanguage for *behavior*
remains an open, separate question the operator has (correctly) not yet committed to building.

### 3.5 A third axis the interface/behavior split omits (adversarial review, 2026-08-27)

The interface-vs-behavior dichotomy above is **incomplete**, and the omission is load-bearing.
baseAgent's defining purpose is not merely to *name* capabilities (interface) or *author* agent
logic (behavior) — it is to enforce **POLA attenuation and revocation policy**: capabilities that
are *strictly weaker* than the ones held, and that can be *revoked*. That is a **third axis**, and:

- **WIT does not type it.** WIT has no subtyping; nothing in the interface language expresses that
  one handle is a weaker facet of another (§2.5.1). So the "surviving foothold" (WIT-as-interface-
  metalanguage, §3.2) covers *which* capabilities exist and *how they pass* — but **not** the
  attenuation/revocation policy that is the confinement-critical part.
- **WASM does not provide it.** No built-in caretaker or attenuated capability (§2.5.1) — it is a
  host/library pattern (the macaroon/caretaker lineage: `Miller2006`, `Birgisson2014`, `Biscuit`).

**Consequence for the verdict:** the headline "build the interface + facilitator slice" is correct
but **understates the gap**. The attenuation/revocation *policy metalanguage* has **no home** in
either WASM or WIT — it is neither the interface slice (done here, illustratively) nor the
behavioral slice (deferred). It is a distinct, still-unbuilt piece, and it is precisely the layer
baseAgent exists to provide. Any future "build the metalanguage" decision should treat the **policy
axis** as a first-class deliverable, not a corollary of the interface or behavior work.

> **UPDATE (2026-08-27, `05-ses-wasm-composition-investigation.md`) — a SITE, not (yet) a
> metalanguage.** The third axis gains a language-neutral **enforcement SITE**: the **WIT-resource
> EXPORTER** (a "Capability-Manager" component). Because "the component that EXPORTS the resource
> implements its methods" (`WasmComponentModelWIT`, verified — one spec sentence), that exporter is
> the place attenuation/revocation *policy is applied*, and it applies uniformly to any importing
> component (C, Rust, JS) **only if** the composition is wired for complete mediation (shared-nothing
> + unforgeable handles, and no consumer holds a direct import of the underlying capability — a
> mis-wire yields "looks confined, enforces nothing"; verify per composition). **What is NOT
> resolved:** the policy is still *imperative code in the exporter's own language* — the third axis
> was a policy-*expression metalanguage*, and that remains open (this relocates the "library-level,
> not language-level" gap of §2.5.1, it does not close it). Scope note: revocation here is
> **call-time denial** (future calls refused), not reclaiming a handle held mid-call. SES/Endo is
> repositioned to the richest *single-language exemplar* + optional inner reinforcement for the JS
> anchor (feasible via SES's no-eval precompiled path — **UNVERIFIED on StarlingMonkey; prototype
> target**). See doc 05 §2 and `03-architecture-spec.md` §4.B.1.

---

## 4. C and Endo.js/SES as pseudo-templates, mapped onto the WASM story

Both are used **only** to express what the metalanguage must capture, and to locate where a WASM
model would *converge with* and *diverge from* each. Neither is implemented here.

| Pseudo-template | What it illustrates the metalanguage must capture | Converges with WASM | **Diverges from WASM** |
|---|---|---|---|
| **Endo.js / SES** | In-process ocap: `lockdown()`/`harden()`, Compartments with **no ambient authority by default**, the model exposed only as an **attenuated hardened facet** (confused-deputy-safe), revocable via caretaker (`EndoSESGuide`, `TC39Compartments`, `Miller2006`) | Both: no ambient authority; a capability is a handle/facet, not the object; confused-deputy-safe by passing an attenuated reference | **SES Compartments share one JS realm/heap** (lockdown *freezes shared intrinsics*; confinement is of *cooperative* JS by an in-process membrane). **WASM component instances are shared-nothing, separate linear memories, values copied across the Canonical ABI**, and confine *any-language, adversarial* compiled code. SES attenuation/revocation is a first-class object-graph pattern (membranes, caretakers); WASM `resource` handles are unforgeable but attenuation/revocation is library-level (§2.5.1). SES is dynamic/reflective; WASM is static/AOT. |
| **C (+ OS mechanisms)** | The bare-metal / **canonical-ABI porting target** every other language's FFI routes through, and **POLA reconstructed "outside-in"** by the kernel (fd = capability: Capsicum, Landlock, `SCM_RIGHTS`) (`TrackBLanguageAnchor` §3, §6; `Watson2010Capsicum`, `Landlock`, `UnixScmRights`) | The **Canonical ABI is the WASM analogue of the C ABI** — the shared lowering target C, Rust, others meet at (`WasmCanonicalABI`); **WASI preopen fd ≈ Capsicum fd capability** | **C runs on bare metal with a flat address space and *ambient* OS authority** — it must be confined *outside-in* by a kernel sandbox (Seatbelt/Landlock/Capsicum), because the language grants no confinement. **WASM is sandboxed *inside-out* by the engine** — the guest is confined by construction and the "capability" is an engine-managed handle, not a kernel object. C offers no memory safety at all; WASM is memory-safe at the sandbox boundary (cannot escape linear memory) though not within it (§2.5.4). |

**Reading of the two pseudo-templates together.** Endo.js shows the *managed-ocap* endpoint (rich
attenuation/revocation, but cooperative, single-language, shared-heap); C shows the *bare-metal*
endpoint (universal ABI + outside-in OS confinement, but zero native ocap). **WASM sits between
them as the confinement bridge** the Track B report already named: it takes C's "capability = fd /
handle" and makes it *inside-out and language-agnostic*, and it takes Endo.js's "no ambient
authority, pass a facet not the object" and makes it *cross-language and adversarial-code-safe* —
**while capturing less of Endo.js's attenuation/revocation richness** and **none of C's authoring
role as the behavior substrate.** That in-between position is precisely why it is a *facilitator/
bridge*, not either anchor and not the whole metalanguage.

---

## 5. Relationship to the confinement work already landed

### 5.1 Two different confinement problems (do not conflate)

- **Track 1 — macOS Seatbelt operating-team confinement (LIVE this session;
  `docs/runbooks/os-enforced-confinement-macos.md`).** Confines baseAgent's **own operating
  agent team** (the agents *building* the framework). Out-of-root writes are kernel-denied now —
  which is *why* this investigation touches no site-packages, pulls no models, and installs no
  WASM engine (those are out-of-root; §6.3).
- **This investigation / the 03 spec — modeled-agent confinement.** Confines the **simulated
  agents inside the ABM** (LLM + Goose harnesses that may be adversarial). Different layer,
  different lifecycle (`03-architecture-spec.md` §1.1).

The two share a *mechanism vocabulary* (Seatbelt, Landlock, WASI preopens) but not a *threat
model*: the operating team is cooperative-by-default; the modeled agent is assumed hostile.

### 5.2 WASM as the **portable primary** vs OS-specific sandboxes

This is the sharpest payoff of the facilitator reading, and it directly reinforces the 03 spec:

- **OS sandboxes are per-platform and eroding.** Layer C is **macOS Seatbelt** (`sandbox-exec`,
  which Apple has **deprecated** in favor of App Sandbox — `03-architecture-spec.md` §6.3) OR
  **Linux Landlock + seccomp** OR a Windows story that Goose does not natively provide at all
  (`TrackBLanguageAnchor` §6; `GooseSecurity`). That is *N* distinct, separately-verified,
  separately-rotting boundaries.
- **WASM/WASI is one boundary with the same semantics on every host that runs the engine.** It
  does not depend on Seatbelt's survival or on a given kernel's LSM. For *untrusted
  agent-authored code*, WASM is therefore the **portable primary**, and the OS sandboxes become
  the *host-level* backstop for the parts that are **not** in WASM.
- **But WASM only confines what is compiled into it.** The **native Goose process** and any
  **native hot-loop** run outside the WASM guest and still require Layer C. So the honest split is:
  **untrusted authored code → WASM (portable, Layer B); the native harness that embeds it →
  OS sandbox (Layer C, per-platform).** WASM narrows how much must rely on the OS-specific,
  deprecating sandboxes — it does not eliminate them. This is the §2.5.3 / §2.5.5 partitioning
  boundary restated at the deployment level.

### 5.3 Consequence for the "portable metalanguage" ambition

If baseAgent's goal is *portable confinement*, WASM is the strongest single lever it has, and the
reframe is well-founded: **prefer WASM/WASI as the portable confinement primary over betting the
architecture on OS-specific sandboxes.** If the goal is a *portable authoring metalanguage*, WASM
supplies the *interface* slice (WIT, §3.2) but not the behavioral slice — so the metalanguage
question remains genuinely open and should not be closed by declaring "WASM is it."

---

## 6. Open questions and a proposed investigation path

### 6.1 Open questions (honest, not rhetorical)

1. **Behavioral authoring.** If WIT supplies the capability *interface* metalanguage, what supplies
   the *behavior* metalanguage the ports derive from? (Candidates: a small DSL that emits both WASM
   components *and* idiomatic native source; or parallel hand-maintained ports with WIT as the
   shared contract. Both are future design, explicitly **not** built now.)
2. **Attenuation / revocation in a WASM world.** Can the caretaker / macaroon patterns
   (`Miller2006`, `Birgisson2014`, `Biscuit`) be expressed as a reusable WIT interface +
   host-side library so that WASM `resource` handles gain the attenuation/revocation the language
   lacks (§2.5.1)? **[CORPUS-PENDING]** for the ocap-literature grounding from Agent A.
3. **Component Model maturity.** WASI 0.2 / Preview 2 stability, async support, and toolchain
   coverage (which of C/Rust/JS/Python/Julia actually produce and consume components today)
   **[CM-SPEC → VERIFIED 2026-08-27; see §8]** — this gates whether WIT-as-interface-metalanguage is
   usable now or aspirational.
4. **ABM partitioning.** Where is the confined-WASM ↔ fast-native line drawn for a model with many
   agents and frequent boundary crossings (§2.5.5)? This is the same open question the Track B
   report and the 03 spec both flagged; it is a *quantitative* study, not a design decision.
5. **WIT resource ≟ Endo.js facet ≟ OS fd — the three-way equivalence.** How exactly do the three
   unforgeable-handle models (WIT `resource`, SES hardened facet, kernel fd/`SCM_RIGHTS`) map onto
   each other, and where does the mapping leak? (§4 sketches this; a rigorous treatment is owed.)

### 6.2 Proposed investigation path (design + permitted concept-denial prototypes only)

Ordered, each item respecting the HARD STOP (no language implementation):

1. **Confirm the CM/WIT claims verbatim** — read the Component Model + WIT + Canonical-ABI specs
   and discharge every **[CM-SPEC]** flag; add a grounded bibliography entry for them. (Design/
   reading task; no build.)
2. **Concept-denial prototype — WASI preopen (PERMITTED, tool-install is operator-OOB; §6.3).**
   Run an agent-authored WASM guest under a WASM engine (e.g. `wasmtime`) with exactly **one**
   preopened directory, and *demonstrate denial*: a write outside the preopen is denied by the
   runtime, and an un-imported capability is unreachable. This demonstrates a **confinement
   mechanism**, not a language — it is the plan's prototype 2 and is explicitly allowed by the
   guardrail. It does **not** require authoring baseAgent's template.
3. **Paper study — WIT capability contract for one modeled-agent capability** (e.g. "ask the
   model"): express it as a WIT `world`/`interface` with a `resource` handle **on paper**, and
   show the confused-deputy-safe passing (`own`/`borrow`), *without* generating or building an
   implementation. Illustrative only.
4. **Partitioning micro-analysis** — estimate boundary-crossing cost for a representative ABM
   scale to inform §6.1.4. (Analysis, not build.)
5. **Fold the confirmed findings** back into `03-architecture-spec.md` §4.B/§7 and this document.

### 6.3 What is blocked, and why (confinement + guardrail)

- **WASM engine / Node+Endo / Goose installs are out-of-root writes → KERNEL-DENIED this session**
  (macOS Seatbelt operating-team confinement is LIVE; `CONSTRAINTS.md`). The concept-denial
  prototypes (§6.2.2) are **permitted by the guardrail but tooling-blocked in-session** → they are
  an **OPERATOR OUT-OF-BAND** action (install `wasmtime` in a scratch env outside the confined
  session, run the denial demo, capture the transcript into `tmp/prototypes/`). They are **not**
  BLOCKED-BY-GUARDRAIL — the guardrail explicitly allows concept-denial prototypes; only the
  session's write-confinement blocks the install.
- **Authoring the shared-language grammar/compiler/runtime, or a C/Endo.js reference
  implementation of baseAgent → BLOCKED-BY-GUARDRAIL.** Not attempted anywhere in this document.

---

## 7. Reconciliation with the plan steps and guardrail status

| Plan step | Original intent | Status under the reframe |
|---|---|---|
| 1 — create/draft `03-architecture-spec.md` | Four-layer confinement spec | **DONE (pre-existing, audited).** This doc (`04-…`) adds the reframed metalanguage investigation the 03 spec left open. |
| 2 — `@security`/`@adversarial` threat-model review | Bind each capability to a mechanism; state the T6 LLM-channel exfil residual | **Design — carried by 03 spec §5; unaffected.** No implementation. Recommend a review pass folds in §2.5 ceilings. |
| 3 — three proof-of-denial prototypes | Endo.js facet / WASI preopen / Goose sandbox denial | **PERMITTED (concept-denial), but tool-install is OPERATOR-OOB under live confinement** (§6.3). Not run in-session; not BLOCKED-BY-GUARDRAIL. |
| 4 — Language-Port Mapping | Endo.js=A, C=C, WASM/WASI=B | **Design — carried by 03 spec §7 and refined here in §3–§4** (adds the metalanguage-vs-facilitator distinction). |
| 5 — track agentteams P1-1 | Upstream Goose OS-confinement emission | **Design/tracking — carried by 03 spec §4.D.** Cross-repo write remains operator-OOB. |
| 6 — verify + compile | Fold section into spec | **This document is the reframed §; §6.2.1 lists the verbatim-confirmation debt before compilation.** |

**No plan step required authoring the shared language or a C/Endo.js reference implementation**, so
no step is strictly BLOCKED-BY-GUARDRAIL. The *metaplan-level* intent to develop the metalanguage
is what the guardrail halts, and this investigation is its replacement.

---

## 8. References

Cited by key from `Projects/CapabilityArchitecture/references/bibliography.bib` (source of record
for the external ocap/ABI/OS entries: `Projects/LanguageAnchorSelection/references/bibliography.bib`).
**No bibliography file was edited by this investigation.**

**Grounded (cited as this document's basis):**

- WASM/WASI no ambient authority, unforgeable handles, preopens, import-only —
  `WASIDesignPrinciples` (PRIMARY/DOCS).
- Canonical ABI as the shared lowering target (the WASM analogue of the C ABI) —
  `WasmCanonicalABI` (PRIMARY/DOCS).
- SES Compartments / no ambient authority / `lockdown`/`harden`; standards-track Compartments —
  `EndoSESGuide` (DOCS, verbatim), `TC39Compartments` (PRIMARY).
- OS "the fd is the capability" mechanisms — `Watson2010Capsicum` (PRIMARY, ⚠ PDF 403),
  `Landlock` (PRIMARY), `UnixScmRights` (PRIMARY).
- Caretaker/attenuation/revocation and the macaroon lineage (the ocap richness WASM lacks) —
  `Miller2006` (PRIMARY, READ-VERBATIM), `Birgisson2014` (PRIMARY, VERIFIED), `Biscuit` (DOCS).
- Two-anchor design; WASM as orthogonal confinement substrate; "template that ports to many
  languages"; Goose-confines-nothing finding — `TrackBLanguageAnchor`
  (`Projects/LanguageAnchorSelection/language-anchor-selection.report.md`, INTERNAL,
  itself UNVERIFIED/source-grounded).
- The four-layer confinement architecture and Layer-B/D placement of WASM —
  `03-architecture-spec.md` (this project, DRAFT).

**[CM-SPEC] — DISCHARGED 2026-08-27 (verbatim spec fetch; now grounded):**

- **`resource` handles (`own`/`borrow`), `world`/`interface`** — VERIFIED against the WIT design
  spec, keyed `WasmComponentModelWIT` ("A resource is a handle to some entity that exists outside of
  the component"; borrow/own drop semantics; world = "a set of imports and exports"; interface =
  "a named set of types and functions").
- **Shared-nothing instances + Canonical ABI copy** — VERIFIED, keyed `WasmComponentModelWhy`
  ("a component may not export a memory and thus it cannot indirectly communicate to others by
  writing to its memory"; Canonical ABI specifies "the bit-level representations of types"). The
  "stronger than a shared heap" phrasing is this document's own analysis, not a spec claim.
- **WIT multi-language binding generation** — VERIFIED, keyed `WasmComponentLanguageSupport`
  (C/C++, C#, Go, JS/jco, Python/componentize-py, Rust, MoonBit, WAT via wit-bindgen).
- **WASI 0.2 relationship** — PARTIAL, keyed `WasmComponentIntro`: grounded as "WASI 0.2.0 is a
  stable set of WIT definitions that components can target"; the stronger "built on the Component
  Model" is softened to this WIT-based phrasing (see §2.2).
- **[CORPUS-PENDING]** Deeper ocap / ABM / security-literature grounding is owed to Agent A's
  `source-corpus-surface5`, which was **operator-OOB-pending** at authoring time. No claim here
  depends on it; items so marked would be *strengthened*, not established, by it.

---

---

## 9. Follow-on artifacts (plan `wasm-facilitator-foundation`, 2026-08-27)

Acting on this investigation's verdict — *build the facilitator + interface slice; do not build the
behavioral metalanguage* — the following were produced this session, all inside the guardrail
(nothing compiled, bound, or implemented):

1. **`[CM-SPEC]` flags discharged.** The Component-Model / WIT / Canonical-ABI claims this document
   rests on were verified verbatim against the spec (fetched 2026-08-27) and grounded with keyed
   bibliography entries `WasmComponentModelWIT`, `WasmComponentModelWhy`,
   `WasmComponentLanguageSupport`, `WasmComponentIntro`. The only softened claim is WASI-0.2 (now
   stated precisely as "a stable set of WIT definitions that components target"; §2.2, §8).
2. **Illustrative WIT capability contract — `wit/ask-the-model.wit`.** The interface-metalanguage
   slice (§3.2) made concrete for one capability: a `model` `resource` handle (unforgeable;
   confused-deputy-safe `own`/`borrow`), an `attenuated-model` facet that *names the attenuation/
   revocation gap as a host pattern* (§2.5.1, honest ceiling), and `modeled-agent` /
   `confined-modeled-agent` `world`s whose import closure IS their least authority. **Not compiled,
   not bound** — a design artifact "on paper" (§6.2.3).
3. **WASI preopen proof-of-denial prototype — `prototypes/wasi-preopen-denial/`.** Source + an
   operator-OOB run harness demonstrating S1/S4: an in-preopen write succeeds, an out-of-preopen
   write is denied, an un-imported capability is unreachable. Running it needs a `wasmtime`/`rustup`
   install (out-of-root → confinement-denied in-session), so it is an **operator-OOB** step; the
   guardrail *permits* the concept-denial prototype, only the session's write-confinement blocks the
   install (§6.3).

**What remains deliberately un-started:** the *behavioral* authoring metalanguage (§6.1.1) — the
open question the operator has not committed to building. This session strengthened the *interface*
and *confinement* foundations it would sit on, without touching it.

---

*End of investigation. This is Track B's reframed deliverable: a feasibility/design analysis of
WASM as portable metalanguage vs facilitator. It authors no language, compiler, runtime, or
reference implementation (guardrail HARD STOP), and is intended to sit beside — not replace — the
`03-architecture-spec.md` confinement design.*
