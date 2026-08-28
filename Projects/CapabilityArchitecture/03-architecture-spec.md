# 03 — Modeled-Agent Confinement Architecture (baseAgent Capability Architecture)

**How baseAgent confines the *simulated* agents inside its agent-based model (ABM) that are **LLM/Goose-AUGMENTED** — an optional capability (`01`) that makes them potentially compromised or adversarial — down to least authority, by construction and by OS mechanism. (Plain, un-augmented agents are trusted native objects, out of scope here.)**

- **Project:** baseAgent — a generalized, POLA-enforcing agent-based-modeling framework
- **Component:** Capability Architecture / `03-architecture-spec.md`
- **Track:** Track B — modeled-agent confinement (WASM/WASI substrate + Goose outside-in)
- **Plan:** `tmp/by-week/2026-W35/trackb-agent-confinement.plan.md`, step 1 (create + draft)
- **Foundational model:** `01-agent-model-and-capability-augmentation.md` — the base `Agent` is a
  plain OOP object (state + behavior, scheduler-driven); the LLM/Goose harness is an **optional,
  POLA-governed capability** an agent may be *endowed* with, and that endowment *is* the
  security/efficiency tier boundary. This spec is the specification of the **augmented** case; read
  `01` first for why a plain agent needs none of the machinery below.
- **Companion:** `04-wasm-metalanguage-investigation.md` — investigates whether WASM/WIT can *be* or
  *facilitate* the portable metalanguage (verdict: facilitator + partial WIT interface-metalanguage,
  not the whole metalanguage; §3.5 names the attenuation/revocation *policy* axis as still-unbuilt).
  Reinforces this spec's Layer-B placement of WASM/WASI.
- **Date:** 2026-08-27
- **Status:** **DRAFT — PRE-LITERATURE-REVIEW.** See the banner below.

---

> ## ⚠ DRAFT STATUS — read before citing
>
> **This document precedes two grounding activities and must be refined after both land:**
>
> 1. **The Phase 1 security / POLA literature review.** The formal principles invoked here
>    (least privilege, fail-safe defaults, complete mediation, confused-deputy avoidance,
>    the caretaker/attenuation pattern) are used as **design rationale**, not as a claim that
>    this architecture formally realizes any of them. The canonical treatments — Saltzer &
>    Schroeder's protection principles, Miller's *Robust Composition* thesis read in full,
>    the OWASP LLM risk taxonomy, and the macaroon attenuation lineage — are **now GROUNDED**
>    by the completed Phase 1 security/POLA literature review
>    (`Projects/SecurityPOLA/01-literature-review.md`; see §9–§10); their citations are **no
>    longer flagged.** They remain **design rationale** here, and the architecture still
>    formally realizes none of them until the proof-of-denial prototypes run (§6.4, §9). The
>    review's remaining domains are still owed.
> 2. **The source-corpus grounding** (`source-corpus-surface5`, built from the security
>    literature; reference impl at
>    `/Users/jamescaton/githubrepositories/researchRepositories/SocialScienceHumanities`).
>    Until it lands, several primary sources cited here were **corroborated via search but not
>    read verbatim** (fetch-blocked; inherited from the Track B report's verification debt).
>
> **Honesty posture (non-negotiable for this document).** Every boundary is described as
> exactly as strong as the mechanism delivers — never stronger. Where a control *bounds* a
> risk without *closing* it, that is stated as a **residual**, not glossed. The single most
> important residual — exfiltration through the one sanctioned LLM endpoint — is called out in
> §5 and §6 and is **explicitly NOT claimed closed.** Fail-closed is the default everywhere: a
> boundary that cannot be enforced degrades to a *visible* advisory or a hard stop, never to a
> silent "looks confined, enforces nothing."

---

## 1. Purpose and scope

### 1.1 The critical distinction — two confinement layers, do not conflate

baseAgent has **two** entirely separate confinement problems, at different layers with
different lifecycles. This document addresses **only the second.**

| | Who is confined | Lifecycle | Where specified |
|---|---|---|---|
| **`os-enforced-confinement` (Plan 1)** | baseAgent's **own operating agent team** — the team of agents *building* the framework | Build/authoring time | elsewhere (Plan 1) — **out of scope here** |
| **This document** | The **modeled agents *inside* the ABM** — simulated agents holding LLM + Goose harnesses, which may be adversarial or compromised | Simulation runtime | here |

Conflating the two is the most common way this design goes wrong: the operating-team
boundary is a cooperative-by-default developer convenience; the modeled-agent boundary
assumes an **actively hostile** occupant and must hold against it. This spec is written to the
second, adversarial, threat model throughout.

**A second distinction, within the modeled-agent problem (see `01`).** "The modeled agents inside
the ABM" is not a uniform population. A **plain** modeled agent — a base OOP object with state, a
`step()`, and grant-only references, holding **no LLM and no Goose harness** — is *trusted native
code* and runs on the fast path with **none** of the confinement machinery below; ordinary POLA
(grant-only handles) is its whole security story (`01` §2, §8). What pulls a modeled agent into the
adversarial tier this document specifies is **augmentation**: endowing it with the "ask the model"
(LLM) and/or Goose-harness capability. Augmentation *is* the security/efficiency tier boundary
(`01` §5, §7): plain → trusted/native/fast; augmented → confined/mediated/assumed-adversarial. So
every boundary in this spec targets the **LLM-augmented** modeled agent; a model with a million
plain agents and a handful of augmented ones pays this confinement cost only for the handful. The
threat and mechanism claims below are unchanged — they simply have their subject named precisely:
the augmented occupant.

### 1.2 What a "modeled agent" is here — specifically, the *augmented* one

The base modeled agent is just an OOP object — state, a `step()`, and the grant-only references it
was handed at construction (`01` §2). **This section describes the confined case: an
LLM-*augmented* modeled agent** — the base object *endowed* with the "ask the model" (LLM) and
Goose capabilities. A plain (un-augmented) modeled agent holds neither, is trusted native code, and
needs none of the four-layer machinery below; the confinement engages precisely *because* an agent
was augmented (`01` §4–§5, §8).

An augmented modeled agent is a simulated ABM entity that is granted an **LLM harness** (it can call
a language model) and a **Goose harness** (it can run agentic tool-use — filesystem, shell,
network — via the Goose runtime). It authors and runs code, calls tools, and reads/writes a
private scratch area. In the adversarial case, its LLM has been jailbroken or prompt-injected,
or the code it authored is deliberately malicious. The architecture must confine it so that a
fully hostile augmented modeled agent still cannot: write outside its own scratch root, read a
sibling agent's or the model's private state, obtain ambient authority, inherit the model's write
authority (confused deputy), or exfiltrate freely to the network. (The "adversarial" posture is a
property of the *LLM/harness capability*, not of ABM agents as such — holding that capability is
what makes the occupant the assumed-hostile case; `01` §4.2.)

### 1.3 Why this is mandatory, not optional

A load-bearing finding from the Track B language-anchor research: **Goose does not confine
itself.** Its permission modes (`GOOSE_MODE = auto | approve | smart | chat`) are *in-process
approval gates* that decide *whether a tool runs*, not what the tool process may touch on the
OS; it runs with **full user privileges** by default; and its only OS sandbox is **optional,
off-by-default, and macOS-only** (Apple Seatbelt), with **no** native Linux/Windows
confinement (`GooseSecurity`, PRIMARY/DOCS — some pages fetch-blocked, corroborated; Track B
report §6). An LLM+Goose modeled agent therefore **cannot be trusted to confine itself**;
baseAgent must impose the boundary from outside. That is the reason this architecture exists.

---

## 2. Threat actor and trust boundaries

### 2.1 The adversary

**A fully compromised / adversarial LLM+Goose modeled agent.** Assume the worst realistic
occupant of a modeled-agent slot:

- The LLM is **jailbroken or prompt-injected** (via task content, tool output, or retrieved
  data) and is actively trying to exceed its authority.
- The **code it authors is malicious** — it will attempt syscalls, file access, and network
  connections it was never granted.
- It will attempt to **read peers**: other modeled agents' scratch roots, the model's private
  state, and credential stores on the host.
- It will attempt to **exfiltrate**: move data off the host by any available channel.

### 2.2 Trusted computing base (TCB)

Trusted (must be correct for the architecture to hold):

- The **host kernel** and its sandbox primitives (Seatbelt on macOS; seccomp-bpf + Landlock +
  namespaces on Linux; the WASM engine's capability enforcement).
- The **SES/Endo runtime** in Layer A (its `lockdown()` integrity), and the **WASM runtime**
  in Layer B (e.g. `wasmtime`).
- baseAgent's **wiring** that instantiates the boundary correctly (the emitter, the profile,
  the launch invocation). Mis-wiring is a real failure mode (§6.4).

Explicitly **not** trusted: the modeled agent's LLM, the code it authors, and the Goose
runtime's own in-process gates.

### 2.3 Design principles (rationale — Phase 1 will formalize)

Invoked as **design rationale**, not as a formal-realization claim (see DRAFT banner):

- **Least privilege / POLA** — a modeled agent starts with *nothing* and receives only the
  narrow authority it is explicitly granted (`EndoSESGuide`, `WASIDesignPrinciples`).
- **No ambient authority** — no globally-reachable `fetch`, filesystem, or process API is in
  scope by default (`EndoSESGuide` — *"By default, Compartments receive no ambient
  authority"*).
- **Fail-closed / fail-safe defaults** — where a boundary cannot be enforced (host without a
  sandbox, unverified Goose build, egress proxy absent), the agent degrades to *network-isolated
  / non-executing / visible-advisory*, never to silently-unconfined.
- **Confused-deputy avoidance** — the model is never handed to an agent as an object; only
  attenuated, non-amplifiable facets are (§4.A).
- **Complete mediation** — every path to authority (grant a capability, open a file, open a
  socket) passes through the boundary, not only the "front door."

*(Formal citations — Saltzer & Schroeder 1975 (`SaltzerSchroeder1975`, DOI
10.1109/PROC.1975.9939); Miller 2006 read in full (`Miller2006`, READ-VERBATIM) — are **now
GROUNDED** by the Phase 1 security/POLA literature review
(`Projects/SecurityPOLA/01-literature-review.md`; see §10). They remain design rationale, not a
formal-realization claim.)*

---

## 3. The four-layer architecture (overview)

Defense in depth. Each layer is independent and fails closed; the design does **not** rely on
any single layer. Reading inward-to-outward:

```
  ┌────────────────────────────────────────────────────────────────────────────┐
  │  Layer C — Goose outside-in (OS/kernel boundary, MANDATORY)                  │
  │  macOS: sandbox-exec + sandbox.sb (write-confine; deny network* by default,  │
  │         one sanctioned endpoint; deny file-read* of creds AND sibling roots) │
  │  Linux/Windows: container + seccomp-bpf + Landlock + egress filter           │
  │                                                                              │
  │   ┌──────────────────────────────────────────────────────────────────────┐  │
  │   │  Layer B — Untrusted-code confinement (WASM/WASI substrate)           │  │
  │   │  agent-/LLM-authored code = a WASM component; no ambient authority;   │  │
  │   │  unforgeable handles; filesystem only via preopened dirs.            │  │
  │   │  The language-agnostic bridge between the Endo.js and C anchors.     │  │
  │   │                                                                      │  │
  │   │   ┌──────────────────────────────────────────────────────────────┐   │  │
  │   │   │  Layer A — In-process ocap (Endo.js / SES, managed anchor)   │   │  │
  │   │   │  agent = SES Compartment, no ambient authority; model reachable│  │  │
  │   │   │  only as an attenuated hardened facet — never the model object.│  │  │
  │   │   └──────────────────────────────────────────────────────────────┘   │  │
  │   └──────────────────────────────────────────────────────────────────────┘  │
  └────────────────────────────────────────────────────────────────────────────┘

  Layer D — Upstream enabler (agentteams `goose:sandbox` emission): supplies Layer C's
            macOS boundary as emitted config. IMPLEMENTED + MERGED (agentteams main,
            commit f932f15). An optimization, not a blocker.
```

The three inner layers (A, B, C) are enforcement; Layer D is *provenance* — who authors the
Layer-C artifact. Layers map to the two language anchors plus the confinement substrate:
**Endo.js = Layer A**, **C / OS mechanisms = Layer C**, **WASM/WASI = Layer B** (see §7).

---

## 4. The layers

### 4.A Layer A — In-process object-capability confinement (Endo.js / SES)

**Anchor:** Endo.js (SES / Hardened JavaScript) — the managed-ocap endpoint of baseAgent's
two-anchor design (Track B report §4, §5).

**Mechanism.** Each modeled agent runs as a **SES `Compartment`**. `lockdown()` hardens the
JavaScript realm into an object-capability system; `harden()` transitively freezes any
capability handed across the boundary. Decisively, **a Compartment receives no ambient
authority by default** — it is created *without* host-provided APIs (no `fetch`, no filesystem,
no process) and is *selectively endowed* only with what it is explicitly given (`EndoSESGuide`,
DOCS — verbatim: *"By default, Compartments receive no ambient authority. They are created
without host-provided APIs (for example no `fetch`)"*). The Compartment model is standards-track
(`TC39Compartments`, PRIMARY — Stage 1) and production-proven (Agoric, MetaMask —
`EndoRepo`, DOCS).

**The confused-deputy-safe exposure of the model (the core Layer-A property).** The language
model is **never** handed to an agent as an object. Instead each agent receives a **narrow,
hardened, attenuated facet** — a forwarder that exposes exactly the "ask the model" operation
and nothing else. The facet holds no write authority, no filesystem handle, no reference to
sibling agents. Therefore **calling the model cannot leak the model's authority to the caller**:
an agent that invokes the facet does not thereby inherit the model's ability to write, read
peers, or reach the network. This is the caretaker / attenuated-forwarder pattern from the
object-capability lineage (Miller's *Robust Composition* — `Miller2006`, PRIMARY, **VERIFIED +
READ-VERBATIM** in the Phase 1 review, Sec. 9.3 "Selective Revocation: Redell's Caretaker
Pattern"), and it is precisely baseAgent's stated requirement: *agents call the model without
inheriting its write access*.

**Revocation.** Because authority is a facet and not the object, it is **revocable**: dropping
or trapping the forwarder severs the agent's reach to the model without touching the model.
(The caretaker-revocation treatment (`Miller2006`, Sec. 9.3) and the macaroon-style attenuation
lineage (`Birgisson2014`, `Biscuit`) are now **GROUNDED** by the Phase 1 review — see §10.)

**What Layer A does *not* do.** It confines *cooperative-language* (JavaScript) authority. It
does **not** by itself confine native code the agent may shell out to, nor a compromised WASM
guest, nor the Goose process's OS-level reach — those are Layers B and C. Layer A is the
in-process analogue of what Layers B/C give at the substrate/OS level; it is the *first*, not
the *only*, boundary.

**Repositioned (2026-08-27, §4.B.1).** Layer A's rich attenuation/revocation (membranes,
caretakers, `harden()`) is the **best single-language exemplar** of the policy axis — but it is
JavaScript-only. The *language-neutral* attenuation/revocation home is the **Capability-Manager**
at the WIT boundary (§4.B.1); Layer A becomes optional inner reinforcement for the JS anchor,
runnable inside a JS component via SES's no-eval precompiled path (doc 05 §F2–F3).

---

### 4.B Layer B — Untrusted-code confinement (WASM / WASI substrate)

**Substrate:** WebAssembly + WASI — not an authoring anchor, but the best available
**confinement substrate for running an adversarial agent's *code*** (Track B report §1, §4.S4).
It is the **language-agnostic bridge** between the managed-ocap anchor (Endo.js, Layer A) and
the bare-metal anchor (C, whose OS mechanisms are Layer C).

**Mechanism.** Agent-/LLM-authored code runs as a **WASM component**, not as a native process:

- **No ambient authority.** *"A Wasm module or component starts with no ambient authority and
  can only do what the host explicitly grants"* (`WASIDesignPrinciples`, PRIMARY/DOCS).
- **Unforgeable handles.** Capabilities are host-granted handles the guest cannot fabricate or
  guess; there is no "open any path by name" primitive.
- **Filesystem only via preopens.** File access exists **only** through **preopened
  directories** handed in at instantiation (a directory fd capability). Code that tries to open
  a path outside its preopens is denied by the runtime, not by policy.
- **Syscall surface is import-only.** The guest can invoke only the functions the host imported
  into it; an un-imported capability is simply unreachable.

**Role in the stack.** Layer B is where the agent's *own authored code* is executed. It gives,
at the substrate level, the same "start with nothing, receive only granted handles" property
Layer A gives at the language level and Layer C gives at the OS level — which is why it is the
portable primary for untrusted code across hosts (it does not depend on Apple Seatbelt, which
is deprecated — §6.3). The Component Model's **Canonical ABI** is the shared lowering target
that C, Rust, and others meet at (`WasmCanonicalABI`, PRIMARY/DOCS), which is what makes this
substrate language-agnostic.

**Partitioning caveat (open question, not a boundary claim).** WASM↔native has a performance
boundary. For large ABMs the *hot loop* may run native (Layer C-confined) while *untrusted
authored code* runs in WASM (Layer B). Where that line is drawn is a **partitioning question**
(Track B report §7) — it does not change the confinement claim, but the split must be chosen so
that no untrusted code escapes into the native side unconfined.

#### 4.B.1 The Capability-Manager — attenuation/revocation ENFORCEMENT SITE at the WIT boundary (language-neutral)

*(Added 2026-08-27 from `05-ses-wasm-composition-investigation.md`; see also
`04-wasm-metalanguage-investigation.md` §3.5.)*

Layers A/B/C confine **authority reach** (no ambient authority; unforgeable handles; OS boundary).
They do **not**, on their own, express **attenuation/revocation policy** — a capability *strictly
weaker* than the one held, and one that can be *revoked*. That policy is the layer baseAgent exists
to provide, and it has no home in WIT (no subtyping) or in core WASM (no built-in caretaker). Doc 04
§3.5 named this the "third axis."

**Its enforcement SITE is the WIT-resource EXPORTER — a site, not (yet) a metalanguage.** In the
Component Model, "the component that EXPORTS the resource implements its methods," and the handle is
opaque — all access is through those methods (`WasmComponentModelWIT`, VERIFIED — one spec sentence).
So a dedicated **Capability-Manager component** that *exports* a capability `resource` (e.g. `model`)
implements every method and is the **language-neutral place to APPLY attenuation (bounded/weaker
authority), budgeting, and revocation** — uniformly for any importing component (C, Rust, JS),
enforced at the Layer-B interface rather than inside any one anchor's runtime. This is the Redell
caretaker (`Miller2006`) and macaroon-caveat (`Birgisson2014`) pattern realized at the component
boundary. It is a **design inference from a verified premise**, not a verified fact, and it holds
only under two conditions:

- **Complete mediation depends on composition (verify-before-trust).** "The exporter implements the
  methods" says *who* implements, not that methods are the *only* path. Uniform enforcement requires
  shared-nothing isolation + unforgeable handles **and** a wiring where no consumer holds a direct
  import of the underlying capability. A mis-wire yields "looks confined, enforces nothing" — the
  same false-assurance class as the T5 / §6.4 residuals. Each composition must be checked.
- **Revocation is call-time denial**, not mid-hold reclamation — the exporter refuses *future* calls
  (a revoked-flag check inside the method); it does not yank a handle borrowed for a call in flight.

**What this does NOT resolve.** The third axis (04 §3.5) was a policy-*expression metalanguage* —
*how* attenuation/revocation is written portably. The Capability-Manager gives a neutral *place to
enforce* policy; the policy itself remains **imperative code in the exporter's own language**. So it
**relocates** the "library-level, not language-level" gap (§4.A / 04 §2.5.1) to a single neutral
site — real progress — but does **not** close it. Naming the enforcement site ≠ supplying the
policy metalanguage.

**Consequence — SES/Endo (Layer A) is repositioned.** SES is no longer the *sole* home of
attenuation/revocation; it is the **richest single-language exemplar** and an **optional inner
reinforcement** for the JS anchor (defense-in-depth *within* a JS component), feasible via SES's
**no-eval precompiled path** (`Ses` — `__syncModuleFunctor__`, for engines without runtime eval;
doc 05 §F3 — **the mechanism is verified, but SES-on-StarlingMonkey is UNVERIFIED, a prototype
target**). A C or Rust sibling component does **not** inherit SES's membranes — it relies on the
Capability-Manager's boundary enforcement. So T2 (confused deputy) and attenuation extend
**across anchors** — **when the composition mediates completely** (the verify-before-trust condition
above) — not only in JavaScript.

**Residuals (do not over-claim — doc 05 §3).** The Capability-Manager and the wasm host still run
with OS authority (Layer C remains required). Whether SES lockdown tames StarlingMonkey's added
builtins, ComponentizeJS's runtime-`eval` stance, and XS-in-wasm are **UNVERIFIED** and are
operator-OOB prototype targets (`prototypes/`), not asserted here.

---

### 4.C Layer C — Goose-harness confinement, outside-in (MANDATORY)

Goose supplies **no** boundary by default (§1.3). baseAgent therefore imposes one **around each
Goose-enabled modeled agent**, per platform. This is the C / OS-mechanism anchor's remit
reconstructing POLA "outside-in" on an otherwise-ambient process (Track B report §6).

#### 4.C.1 macOS — `sandbox-exec` + a `sandbox.sb` Seatbelt profile

Wrap the Goose process in `/usr/bin/sandbox-exec` with a kernel-enforced Seatbelt profile that
enforces three properties:

1. **Write-confinement.** `deny file-write*` everywhere except the agent's own scratch root
   (`workspace_write_roots`). A write outside the root is **kernel-denied**, not judgment-based.
2. **Read-exclusion — of credential stores *and* sibling roots.** `deny file-read*` of (a)
   credential stores (`~/.ssh`, `~/.aws`, `~/.gnupg`, `~/.kube`, `~/.config/gcloud`, `~/.azure`,
   …) **and (b) sibling modeled agents' / the model's private scratch roots.** The sibling
   exclusion is essential and easy to omit: a modeled agent must not be able to read a *peer's*
   private state, not merely secrets. This is the P3 mapping and it must match the mechanism
   (§8).
3. **Network default-deny, one sanctioned endpoint.** `deny network*` **by default**, allowing
   only the single sanctioned LLM endpoint, routed through Goose's local egress proxy
   (`GOOSE_SANDBOX`). **This is load-bearing and a common over-claim:** Seatbelt *file*-denies
   do **not** restrict sockets, so a profile that write-confines but omits `deny network*`
   yields a "confined" agent with **unrestricted egress** — the exact false assurance this
   architecture exists to prevent. The deny-network default is therefore mandatory; the egress
   proxy re-allows exactly one endpoint (see §6.1, §6.4 for the residual and the proxy-absent
   posture).

**Verification precondition (fail-closed).** `GOOSE_SANDBOX` presence and semantics **differ
between Goose Desktop and the Goose CLI and across versions** (`GooseSecurity`, DOCS — flagged;
handoff report scope-boundaries). Before relying on Layer-C macOS enforcement, baseAgent must
**verify `GOOSE_SANDBOX` exists and actually enforces in the exact Goose build in use**, and
refuse to claim enforcement it cannot confirm in that build. This is a precondition, not an
assumption.

#### 4.C.2 Linux / Windows — container + seccomp-bpf + Landlock + egress filter

Goose has **no native OS sandbox** on Linux or Windows. Confine from outside the process:

- **Container** + **non-privileged user** (Goose's own `SECURITY.md` recommends a
  VM/container; `GooseSecurity`, PRIMARY).
- **seccomp-bpf** to cut the *syscall* surface (`Landlock`/seccomp, PRIMARY).
- **Landlock** for filesystem scoping — write-confinement to the scratch root **and**
  read-exclusion of sibling roots (the same sibling exclusion as macOS). Landlock's own docs
  list what it *cannot* restrict (`chmod`, `stat`, …) — it is filesystem/network scoping, not a
  general ocap model, so seccomp complements it (`Landlock`, PRIMARY).
- **Egress filtering** to the one sanctioned endpoint.
- Legitimately-needed authority is **handed in** as a scoped **fd-pass (`SCM_RIGHTS`) / WASI
  preopen**, never regained as ambient authority (`UnixScmRights`, PRIMARY; Track B report §6).

**Honesty for Linux/Windows.** Do **not** claim Seatbelt covers Linux, and do **not** claim the
Linux path is verified end-to-end. The kernel mechanisms are real and (for the analogous
agentteams work) mechanism-verified, but the *translation* from policy to correct
seccomp/Landlock/bwrap arguments is a separate, still-untested link (the agentteams
workspace-privilege work records exactly this "mechanism-observed, translation-unverified"
status on Linux — `workspace-privilege-scoping.md`). Treat Linux as **mechanism-grounded,
wiring-unverified** until a baseAgent proof-of-denial prototype confirms it.

**FreeBSD note.** On FreeBSD the same "the fd is the capability" model is available natively via
**Capsicum** (`cap_enter()` + `cap_rights_limit()`; `Watson2010Capsicum`, PRIMARY, ⚠ PDF fetch
403). Not a primary target, but it is the cleanest expression of the Layer-C model and worth
tracking.

---

### 4.D Layer D — Upstream enabler (agentteams `goose:sandbox` emission)

**Status: IMPLEMENTED and MERGED — no longer an open item.**

Layer C's macOS boundary need not be hand-written by baseAgent: it can be **emitted by
agentteams**. The agentteams open item **P1-1** ("Non-Claude host write-enforcement" for the
`goose` framework) — the subject of the baseAgent→agentteams handoff
(`goose-os-confinement.handoff.report.md`) — has been **implemented and merged to agentteams
local `main` at commit `f932f15`** ("feat(security): P1-1 — macOS Seatbelt OS-confinement for
the Goose framework"). *(Verified locally 2026-08-27 via `git`: `f932f15` is on `main`;
flagged **VERIFIED-LOCAL** — not yet a released/tagged agentteams version. See §10.)*

What the merged commit provides (from the commit's file set, verified locally; behavior per the
handoff design):

- **`agentteams/frameworks/_goose_sandbox_emit.py`** (new emitter, ~500 lines) — emits the
  `sandbox.sb` Seatbelt profile (`deny file-write*` outside the write roots; for `exclusive`,
  `deny file-read*` of the protected-read set; **`deny network*` by default**) plus an inert
  `~/.config/goose/config.yaml.agentteams.example` carrying `GOOSE_SANDBOX=1` and the profile
  path — following the "ship an example, never clobber the operator's live config" convention.
- **`agentteams/host_features.py`** — a platform-guarded `goose:sandbox` token and a
  **framework-aware** `confined`/`exclusive` → `goose:sandbox` expansion (macOS only; Linux/
  Windows stay out of `SANDBOX_CAPABLE_FRAMEWORKS`, so the honest fail-closed advisory still
  fires).
- **`agentteams/cli/standalone_modes.py`** — a `--check-wiring` analog
  (`verify_goose_sandbox_wiring`) that checks `GOOSE_SANDBOX` is enabled in the **live**
  config, the referenced `sandbox.sb` exists, its write roots match, no escape hatch is present,
  and on Linux/Windows returns the honest *"not enforceable — Goose has no native OS sandbox on
  this platform"* notice rather than a misleading clean pass.
- **Docs + tests** — `docs_src/goose-privileges.md`, `docs_src/api-reference/
  workspace-privilege-scoping.md`, and `tests/test_goose_os_confinement.py` (the prior
  "advisory fires for goose" assertion flipped to "emits an enforced profile on macOS, advisory
  elsewhere").

**Switch-over (baseAgent's own wrapper → the emitted boundary).**

- **Before P1-1 landed:** baseAgent shipped its **own** macOS `sandbox-exec` + `sandbox.sb`
  wrappers for Goose modeled agents (Layer C.1 above), and its own container+seccomp+Landlock
  path for Linux.
- **Now (P1-1 merged):** the macOS Layer-C boundary can be **emitted by agentteams** (`confined`
  / `exclusive` on the `goose` framework, macOS), and verified with the goose `--check-wiring`
  analog (`verify_goose_sandbox_wiring`) in place of baseAgent's own ad-hoc verification.
  baseAgent switches its macOS Goose agents from the hand-written wrapper to the
  agentteams-emitted `sandbox.sb` + inert `config.yaml.agentteams.example`, then runs the
  check-wiring analog to confirm the boundary is live before trusting it.
- **Unchanged:** Linux/Windows still confine **outside-in** (agentteams emits nothing
  enforceable there and says so — honest fail-closed). P1-1 is macOS-only enforcement; it is an
  **optimization** for the macOS path, **not a blocker** for the architecture, which stands on
  baseAgent's own Layers A/B/C regardless.

**Cross-repo write caveat (operational).** Any write *into* the sibling agentteams repo (e.g. to
consume or extend P1-1) must happen either **before** baseAgent's own operating-team confinement
(Plan 1) is live, or as an **operator out-of-band** action — a confined baseAgent operating
agent cannot write outside `["."]`. This document and all Track-B work stay **inside**
`Projects/CapabilityArchitecture/`; nothing here writes to agentteams.

---

## 5. Threat model — every capability bound to a mechanism

For the adversary of §2.1. Each abusable capability is bound to the concrete mechanism(s) that
denies it, and the residual is named where the denial is partial.

| # | Capability the adversary seeks | Bound to mechanism | Layer(s) | Fail-closed posture |
|---|---|---|---|---|
| T1 | **Filesystem write escape** (write outside its scratch root) | Layer C write-confinement (Seatbelt `deny file-write*` / Landlock path rules) **+** Layer B WASI **preopen-only** filesystem | C + B | Denied by kernel/runtime. On a host with no sandbox, agent runs **non-executing / advisory**, never silently write-open. |
| T2 | **Confused deputy** (call the model, inherit the model's write authority) | Layer A **attenuated hardened facet** — the model object is **never** exposed; the facet carries no write authority | A | No design path exposes the model object. Structural, not policy. |
| T3 | **Ambient authority** (reach `fetch`/fs/process globally) | Layer A Compartment (**no ambient authority by default**) **+** Layer B WASI (**import-only**, no ambient syscalls) | A + B | Nothing is in scope unless explicitly endowed/imported. |
| T4 | **Lateral read of siblings / model private state** | Layer C `deny file-read*` / Landlock over **sibling agents' and the model's scratch roots** (**not** just credential dirs) | C | Kernel read-deny. Sibling exclusion is explicit (§4.C.1.2, §8-P3). |
| T5 | **Network exfiltration (open egress)** | Layer C `deny network*` **by default** + egress proxy allowing **one** sanctioned endpoint | C | With the proxy **off/absent**, the agent is **network-isolated (deny-all)**, never silently open (§6.4). |
| T6 | **Exfiltration *through* the one sanctioned LLM endpoint** | **RESIDUAL — bounded, NOT closed.** See below. | (C, at the proxy) | Bounded by DLP/rate/size/injection controls; the channel remains **open**. |

### 5.1 The named residual (T6) — do not claim this closed

**The single sanctioned egress is a bidirectional channel.** An adversarial modeled agent can
**encode data into the prompts and tool-arguments it sends to the model API** and read data back
in responses. The one endpoint baseAgent *must* allow (so the agent can call its LLM at all) is
therefore an **exfiltration channel that Layers A–D cannot close.**

This residual is **bounded, not eliminated**, by:

- **Content / DLP filtering** on the egress proxy (scan outbound prompts/args for secrets and
  policy-violating payloads);
- **Rate and size limits** on the proxy (cap the channel's bandwidth);
- **Prompt-injection / outbound screening** (the OWASP LLM risk taxonomy — `OWASP-LLM-2025`,
  DOCS, VERIFIED; now **GROUNDED** by the Phase 1 review, §10. Load-bearing IDs: LLM01:2025
  Prompt Injection, LLM02:2025 Sensitive Information Disclosure, LLM06:2025 Excessive Agency).

**It must be documented as an open channel, never as closed.** A "confined" claim for a modeled
agent means *filesystem-confined, read-excluded, and network-default-denied to one endpoint* —
**not** "cannot exfiltrate." Any statement that omits T6 overstates the boundary.

---

## 6. Residuals and honest ceilings

Collected so nothing is buried:

- **§6.1 — LLM-endpoint exfiltration (T6).** The primary residual, above. Bounded by
  proxy/DLP/rate controls; **open**, not closed.
- **§6.2 — Egress-proxy dependency.** Network confinement's *default* (`deny network*`) is
  Seatbelt/kernel-level and always emittable; the *proxy* that re-allows one endpoint is
  Goose-version-dependent. **Never claim egress-denied without verifying the proxy is on and the
  deny-network default is in force.** With the proxy absent, the honest state is
  *network-isolated (deny-all)*, not *open* — but also not *"one-endpoint-allowed"*.
- **§6.3 — Apple Seatbelt deprecation.** `sandbox-exec`/Seatbelt is Apple-deprecated (App
  Sandbox preferred). Layer C.1 depends on it on macOS today; the **portable primary for
  untrusted code remains WASI/container (Layer B)**, so the architecture does not rest on
  Seatbelt alone. Track the deprecation; keep Layer B as the durable path.
- **§6.4 — Mis-wiring / verification debt.** A boundary is only as good as its instantiation.
  `GOOSE_SANDBOX` build variance (Desktop vs CLI vs version), Linux
  policy→seccomp/Landlock-argument translation, and `~`-expansion in deny paths are all
  **verify-before-trust** items. The three proof-of-denial prototypes (plan step 3) exist to
  close this debt: (a) Endo.js Compartment reaching the model only via a facet, direct write
  unreachable; (b) WASM/WASI code with one preopen, write-outside-preopen and un-imported
  syscall denied; (c) Goose-macOS wrapped agent — **first verify `GOOSE_SANDBOX` enforces in the
  exact build**, then show write-outside-root denied, sibling-scratch read denied, and **raw
  (non-proxied) egress denied.**
- **§6.5 — Layer independence.** No single layer is trusted alone. If Layer A's `lockdown()` is
  bypassed, Layers B/C still hold; if the WASM engine has a bug, Layer C still holds; if the
  Seatbelt profile is imperfect, Layers A/B still constrain the in-process/authored-code reach.
  A claim of confinement should name *which* layer delivers it (per §5), not assert an
  undifferentiated "sandboxed."

---

## 7. Language-Port Mapping (anchors ⟷ layers)

> **Expanded (2026-08-27):** `08-language-port-architecture.md` develops this into the full
> multi-language architecture — the invariant spine (WIT + Canonical ABI + Capability-Manager +
> caveat-policy), two binding routes (native wasm component vs native + C-ABI FFI), a per-language
> port story for all six targets (C, Rust, C++, Python, Julia, Endo/SES), and a
> **feature-preservation matrix** showing how POLA is preserved via the boundary for every language
> and low-level fidelity per language (incl. the honest Julia wasm-component gap). The two-anchor
> table below is the seed of that matrix.

baseAgent's two-anchor design (Track B report §5) maps directly onto the confinement layers:

| Anchor / substrate | Role in Track B | Confinement layer | What it enforces here |
|---|---|---|---|
| **Endo.js / SES** | managed-ocap authoring anchor | **Layer A** | in-process ocap: Compartment, no ambient authority, attenuated model facet (confused-deputy-safe) |
| **C / OS mechanisms** | bare-metal ABI anchor; POLA reconstructed outside-in | **Layer C** | Seatbelt / Landlock+seccomp / Capsicum / `SCM_RIGHTS` — write-confine, read-exclude siblings, deny-network |
| **WASM / WASI** | orthogonal confinement substrate | **Layer B** | untrusted authored code: no ambient authority, unforgeable handles, preopen-only fs, import-only syscalls |
| *(Rust, C++, Python, Julia)* | interpolating **port targets**, not anchors | *(run within B and/or under C)* | bind through the C ABI / Canonical ABI; confined by the surrounding layer, not an anchor themselves |

The topology: **managed-ocap (Endo.js / Layer A) ⟷ bare-metal (C / Layer C)**, with **WASM/WASI
(Layer B)** as the language-agnostic bridge both anchors hand untrusted agent code to.

---

## 8. Mapping to agentteams' privilege model (P1 / P2 / P3 traceability)

baseAgent reuses, rather than reinvents, agentteams' shipped privilege model
(`workspace-privilege-scoping.md`, `workspace-privilege-scoping.report.md`). The mapping keeps
each modeled-agent mechanism traceable to a named property and its ocap analogue:

| agentteams property | Modeled-agent mechanism (this spec) | ocap / OS analogue |
|---|---|---|
| **P1 — write confinement** (`privilege_profile: confined`; OS write-scoping to `workspace_write_roots`) | Layer C write-confinement (T1) | Capsicum / Landlock directory capability; WASI preopen; "the fd is the capability" (`Watson2010Capsicum`, `Landlock`, `WASIDesignPrinciples`) |
| **P2 — signed cross-workspace grants** (delegate an attenuated capability by explicit, scoped, expiring grant) | delegating an **attenuated** capability into an agent (facet in A; handed-in fd/preopen in C) | `SCM_RIGHTS` fd-passing (`UnixScmRights`); WASI preopen; caretaker/macaroon-style attenuation (`Miller2006`, `Birgisson2014`, `Biscuit` — now grounded, §10) |
| **P3 — read-exclusion** (`privilege_profile: exclusive`; `denyRead` of protected paths) | Layer C `deny file-read*` / Landlock over **credential stores AND sibling/model scratch roots** (T4) | Seatbelt / Landlock read-deny of excluded domains |
| Endo.js attenuated facets | Layer A model exposure (T2, T3) | caretaker / attenuation / revocation (`Miller2006`, *Robust Composition*, READ-VERBATIM — now grounded, §10) |

**Two honest ceilings inherited from agentteams (do not overstate):**

- **P3 is the *outbound* dual.** `exclusive`/`deny file-read*` seals *this* agent's reads (it
  cannot read siblings). It does **not**, by itself, stop *another* process from reading *this*
  agent's tree — that inbound property is OS filesystem hardening (per-agent user/`chmod 700`
  isolation), an operator/orchestration concern, not something the emitted profile delivers
  (`workspace-privilege-scoping.md` P3b).
- **The macaroon gap in P2.** agentteams' own audits note its signed grants are *"a macaroon
  without a macaroon's guarantees"* — attenuation, third-party caveats, and prompt revocation
  are the open edges. baseAgent's capability model should close these using the caretaker /
  macaroon lineage now **grounded** by the Phase 1 review (`Birgisson2014` macaroons +
  `Biscuit` offline attenuation; `Miller2006` caretaker/attenuation — §10); the citations are
  grounded, but the *implementation* that closes the gap is still design work.

---

## 9. Open items and what this draft owes Phase 1

The Phase 1 security/POLA literature review has **landed for the citation grounding** below
(`Projects/SecurityPOLA/01-literature-review.md` and its `references/bibliography.bib`, verified
2026-08-27). The **source-corpus grounding**, the three proof-of-denial prototypes, the
`@security`/`@adversarial` threat-model review, and the review's remaining domains are still
open — **only the citations are now grounded, not the whole document**, which stays DRAFT.

**Now GROUNDED by the Phase 1 security/POLA review (citations discharged — see §10):**

1. **Principle citations grounded** — Saltzer & Schroeder 1975 (`SaltzerSchroeder1975`, DOI
   10.1109/PROC.1975.9939: least privilege, fail-safe defaults, complete mediation) and Miller
   *Robust Composition* **read in full** (`Miller2006`, READ-VERBATIM: caretaker, attenuation,
   revocation). No longer design-rationale-*only* at the citation level; the architecture still
   does not *formally realize* them (that is prototype work, item 5).
2. **OWASP LLM risk taxonomy grounded** — `OWASP-LLM-2025` (DOCS, VERIFIED; LLM01 Prompt
   Injection, LLM02 Sensitive Information Disclosure, LLM06 Excessive Agency) for the T6
   DLP/injection-screening bounding.
3. **Macaroon / attenuation treatment grounded** — `Birgisson2014` (macaroons, contextual and
   third-party caveats) + `Biscuit` (public-key, offline attenuation) for P2 delegation and
   Layer-A revocation.

**Still owed — this document remains DRAFT until these land:**

4. **Read the remaining fetch-blocked primaries verbatim** — Miller 2006 is now read verbatim
   (item 1); the **Capsicum PDF** (`Watson2010Capsicum`) and the **Goose security/sandbox
   pages** (`GooseSecurity`) remain corroborated-not-verbatim and must be read before either is
   *quoted* in a compiled deliverable (researchteam fail-closed rule).
5. **Run the three proof-of-denial prototypes** (§6.4) and fold the results back in, especially
   the `GOOSE_SANDBOX`-build verification and the Linux policy→argument translation.
6. **Confirm P1-1 provenance beyond local** — `f932f15` is verified on agentteams local `main`;
   confirm the released/tagged version and the `verify_goose_sandbox_wiring` behavior against the
   Goose build baseAgent actually runs before switching macOS agents onto the emitted boundary.
7. **Complete the remaining Phase 1 literature-review domains and the source-corpus grounding**
   (`source-corpus-surface5`) and the `@security`/`@adversarial` threat-model review; refine this
   spec once they land.

---

## 10. References and verification status

**Verification legend:** **PRIMARY** = paper/thesis/spec/standard · **DOCS** = official project
docs · **BLOG** = expert opinion · **INTERNAL** = baseAgent/agentteams doc · **VERIFIED-LOCAL** =
confirmed by this author against the local repo · **VERIFIED** = record confirmed 2026-08-27
against an authoritative resolver (DOI/IEEE/USENIX/NDSS/OWASP) · **READ-VERBATIM** = source body
opened and read in the Phase 1 session · "⚠ fetch-blocked" = URL valid, content
corroborated via search, **not read verbatim** — confirm before direct quotation.
Full BibTeX for the external entries: `references/bibliography.bib` (this project) and the Track B
bibliography (`Projects/LanguageAnchorSelection/references/bibliography.bib`). The four
formerly-flagged citations are grounded verbatim from the Phase 1 review's bibliography,
`Projects/SecurityPOLA/references/bibliography.bib`.

**Grounded in a cited source (this draft's claims rest on these):**

- Compartments / no ambient authority / `lockdown`/`harden` — `EndoSESGuide` (DOCS, verbatim);
  standards-track `TC39Compartments` (PRIMARY); production use `EndoRepo` (DOCS).
- WASM/WASI no ambient authority, unforgeable handles, preopens, import-only — `WASIDesignPrinciples`
  (PRIMARY/DOCS); Canonical ABI `WasmCanonicalABI` (PRIMARY/DOCS).
- Goose confines nothing by default; in-process gates; full user privileges; optional
  off-by-default macOS-only Seatbelt sandbox — `GooseSecurity` (PRIMARY/DOCS, ⚠ some pages
  fetch-blocked/corroborated).
- OS mechanisms: Capsicum `Watson2010Capsicum` (PRIMARY, ⚠ PDF 403); Landlock + seccomp
  `Landlock` (PRIMARY); fd-passing `UnixScmRights` (PRIMARY).
- agentteams shipped privilege model P1/P2/P3 —
  `/Users/jamescaton/githubrepositories/agentteams/docs_src/api-reference/workspace-privilege-scoping.md`
  and `.../references/plans/workspace-privilege-scoping.report.md` (INTERNAL, read this session).
- The P1-1 handoff design —
  `/Users/jamescaton/githubrepositories/agentteams/references/plans/goose-os-confinement.handoff.report.md`
  (INTERNAL, read this session).
- **P1-1 IMPLEMENTED + MERGED at `f932f15`** on agentteams `main` — **VERIFIED-LOCAL**
  (2026-08-27, `git log`/`git branch --contains`/`git show --stat`; the commit adds
  `_goose_sandbox_emit.py`, `host_features.py` changes, the `verify_goose_sandbox_wiring`
  check-wiring analog, docs, and `test_goose_os_confinement.py`). **Caveat:** verified on the
  local checkout only — not confirmed as a released/tagged agentteams version.
- Two-anchor design; Goose-confinement finding; OS-mechanism→P1/P2/P3 mapping — the Track B
  report `Projects/LanguageAnchorSelection/language-anchor-selection.report.md` (INTERNAL,
  itself UNVERIFIED/source-grounded).

**Newly grounded by the Phase 1 security/POLA literature review (formerly flagged; grounded
2026-08-27 from `Projects/SecurityPOLA/01-literature-review.md` and its bibliography):**

- Formal POLA principles — **Saltzer & Schroeder 1975** (`SaltzerSchroeder1975`, PRIMARY,
  **VERIFIED**; DOI 10.1109/PROC.1975.9939): least privilege, fail-safe defaults, complete
  mediation, open design, separation of privilege.
- **Miller *Robust Composition*** (`Miller2006`, PRIMARY, **VERIFIED + READ-VERBATIM**
  2026-08-27): caretaker/attenuation/revocation, the membrane pattern, permission-vs-authority
  (Sec. 9.3–9.5). Was ⚠ fetch-blocked; now read in the source.
- **OWASP LLM risk taxonomy** (`OWASP-LLM-2025`, DOCS, **VERIFIED**): LLM01 Prompt Injection,
  LLM02 Sensitive Information Disclosure, LLM06 Excessive Agency — bounds (does not close) the
  T6 residual.
- **Macaroon attenuation lineage** (`Birgisson2014`, PRIMARY, **VERIFIED**; `Biscuit`, DOCS,
  **VERIFIED**): contextual / third-party caveats + offline attenuation for P2 delegation and
  Layer-A revocation.

**Still flagged NOT-YET-GROUNDED (cited here only as rationale, never as proof):**

- The **Capsicum PDF** (`Watson2010Capsicum`, ⚠ PDF 403) and the **Goose security/sandbox
  pages** (`GooseSecurity`, ⚠ some pages fetch-blocked) remain **corroborated, not read
  verbatim** — read before either is directly quoted in a compiled deliverable.
- Empirical enforcement of every Layer-C mechanism in baseAgent's own context (esp.
  `GOOSE_SANDBOX` build variance and Linux policy→argument translation): **owed to the three
  proof-of-denial prototypes**, not yet run.

---

*End of draft. This document is Track B step 1 output and is intended to be reviewed by
`@security` + `@adversarial` (threat-model completeness; the T6 residual stated-not-closed),
validated by `@technical-validator` (the three proof-of-denial prototypes), and refined after
the Phase 1 security/POLA literature review and the source-corpus grounding.*
