# 14 — Architecture: directed graphs, the report, and security integration

**The intended baseAgent capability architecture as directed graphs, an explanation that references
them, the important architectural choices and how they translate across all target languages, and
how the security components integrate at the level of the agent, the model, the manager, and the
host. Consolidates docs `00`,`03`–`13`. Design/documentation only — no build (guardrail).**

- **Project:** baseAgent — a POLA-enforcing agent-based-modeling framework
- **Component:** Capability Architecture / `14-architecture-graphs-and-integration.md`
- **Date:** 2026-08-27
- **Status:** DOCUMENTATION — directed-graph views + integration report. Honest ceilings carried.

---

> ## ⚠ HONESTY BANNER
> The graphs are *intended-architecture* views; where a property is conditional (complete mediation,
> Route-W-only unforgeability) or UNVERIFIED (SES-on-StarlingMonkey), the report says so and the
> graph is annotated. Nothing here is built. Verification flags trace to docs `03`–`13`.

---

## 1. How to read this document

Four directed graphs, each with an explanation:
- **G1** — the two *confinement planes* (why "sandbox" means two different things).
- **G2** — the four-*layer* modeled-agent confinement stack.
- **G3** — the capability *enforcement flow* (where each security component bites, agent↔model).
- **G4** — the multi-*language* port structure (spine + two routes).

Then: §6 the architectural choices and how they translate across languages; §7 the security-component
integration by level (the sandbox-at-agent / at-model / at-host question); §8 ceilings.

> **Framing (read `01` first).** The "modeled agent" that **G2** and **G3** depict as *confined* is
> the **LLM-AUGMENTED** agent — a base agent endowed with the adversarial "ask the model" (+ Goose)
> capability. Per `01` (the foundational agent model), that augmentation *is* the tier boundary: a
> **plain OOP agent is a trusted native object** that sits **outside** the confined tier — its
> `step()` runs native/fast (Route C, `08`), it holds no adversarial capability, and Layers A/B and
> the Capability-Manager/caveat machinery do **not** engage for it. So the confinement stack below is
> the specification of the *augmented* case; a model may mix a million plain agents with a handful of
> augmented ones and pay the confinement cost only for the handful.

> **Rendering.** Each graph appears as inline **mermaid** (renders natively in the IDE/GitHub) AND as
> a committed, **visually-validated SVG** under `graphs/` (with `.dot` source + PNG). The SVGs were
> rendered browser-free with Graphviz `dot` and checked by reading the PNGs, because the live
> operating-team Seatbelt sandbox blocks headless-browser renderers (mmdc/Playwright chromium cannot
> launch — see `graphs/README.md`). Mermaid and SVG encode the same graph.

## 2. G1 — Two confinement planes (do not conflate)

The single most important structural fact (`03` §1.1): "confinement" names **two different problems**
on two planes with two threat models.

```mermaid
flowchart TB
  subgraph OT["OPERATING-TEAM PLANE — os-enforced-confinement (metaplan Track 1) — LIVE, verified"]
    direction TB
    OTA["baseAgent's own agents<br/>(the team BUILDING the framework)"]
    OTS["macOS Seatbelt sandbox<br/>.claude/settings.json<br/>allowWrite = repo; denyWrite = control plane"]
    OTC["Control plane<br/>agent-privilege switch, approver roster,<br/>SIGNED decisions log"]
    OTA -->|"every Bash/write kernel-confined"| OTS
    OTS -->|"denyWrite protects (exact paths)"| OTC
  end
  subgraph MA["MODELED-AGENT PLANE — inside the ABM (design)"]
    direction TB
    MAA["simulated agents INSIDE the model<br/>each holds LLM + Goose<br/>ASSUMED ADVERSARIAL"]
    MAL["Layers A / B / C confinement<br/>(per modeled agent)"]
    MAA -->|"confined by construction + OS"| MAL
  end
  NOTE["Same mechanism vocabulary (Seatbelt, WASI, Landlock)<br/>but DIFFERENT threat models:<br/>operating team cooperative-by-default; modeled agent hostile"]
  OT -.- NOTE
  NOTE -.- MA
```

![G1 — Two confinement planes (rendered SVG)](graphs/G1-two-planes.svg)

- **Operating-team plane (Track 1, live & verified).** The agents building baseAgent are confined by
  a real macOS Seatbelt sandbox merged into `.claude/settings.json`; a signed-decision control plane
  governs their privileged actions. This is *done and escape-tested* (`docs/runbooks/os-enforced-confinement-macos.md`).
- **Modeled-agent plane (design).** The simulated agents *inside* the ABM are the adversary; they are
  confined by Layers A/B/C (G2). This is the architecture docs `03`–`13` specify.

The rest of this document is the **modeled-agent plane** unless it says "operating team."

## 3. G2 — The four-layer modeled-agent confinement stack

Per modeled agent (`03` §3–§4). The three inner layers are *enforcement*; Layer D is *provenance*.
(The nesting depicts the **JS anchor** — the fullest case A⊂B⊂C. **Non-JS authored code has no
Layer A**; it sits directly in Layer B. Native-only code has neither A nor B and relies on Layer C.)
The agent shown here is the **augmented** case (`01`) — a *plain* agent holds no adversarial
capability, so none of these layers apply to it; it runs native/fast outside the stack.

```mermaid
flowchart TB
  HOST["Host OS — full ambient authority"]
  subgraph C["Layer C — OS sandbox (Seatbelt / Landlock+seccomp) — MANDATORY for native code"]
    subgraph B["Layer B — WASM / WASI substrate (portable primary; confines authored code)"]
      subgraph A["Layer A — Endo/SES in-process ocap (JS anchor ONLY)"]
        AGENT["Modeled agent's AUTHORED code (untrusted)"]
      end
    end
    GOOSE["Native Goose harness / hot loops<br/>(embedder — OS authority, NOT in Layer B)"]
  end
  D["Layer D — agentteams goose:sandbox emission<br/>(who AUTHORS the Layer-C profile — provenance)"]
  AGENT --> B
  B --> C
  GOOSE --> C
  C --> HOST
  D -. emits .-> C
```

![G2 — Four-layer confinement stack (rendered SVG)](graphs/G2-layer-stack.svg)

- **Layer A (Endo/SES)** confines *cooperative single-realm JavaScript* by an in-process membrane —
  richest attenuation, JS-only, softest boundary.
- **Layer B (WASM/WASI)** confines *any-language adversarial authored code* by the engine — the
  portable primary; a WASI guest starts with no ambient authority (import-only, preopen-only).
- **Layer C (OS sandbox)** confines the *native process* (the Goose embedder, native hot loops) —
  mandatory because WASM confines the guest, **not the host**.
- **Layer D** is not a boundary; it records *who emits* the Layer-C profile (agentteams).
- **No single layer is trusted alone** (`03` §6.5): if lockdown is bypassed B/C hold; if the engine
  has a bug C holds.

## 4. G3 — Capability enforcement flow (where each security component bites)

This is the answer to "how does the sandbox integrate at the level of the agent, of the model." The
agent never holds the model — it holds an unforgeable *handle*, and the **Capability-Manager is the
sole path** from handle to model.

```mermaid
flowchart LR
  subgraph SBX["Layer B / C sandbox boundary (agent cannot escape)"]
    AGENT["Modeled agent code<br/>(no ambient authority)"]
    HANDLE["WIT resource handle<br/>the CAPABILITY, not the model<br/>(unforgeable on Route W)"]
  end
  MGR["Capability-Manager component<br/>sole importer of the model — IF wired for<br/>complete mediation (verify per composition)<br/>authorizer / caveat evaluator"]
  CAVEAT["Caveat token = policy DATA<br/>+ revocation set"]
  MODEL["Underlying model backend / LLM"]
  AGENT -->|"holds only what its WIT world imports"| HANDLE
  HANDLE -->|"ask(prompt) — own/borrow"| MGR
  MGR -->|"per call: verify + inject facts"| CAVEAT
  CAVEAT -->|"allow / DENY (attenuation, budget, call-time revoke)"| MGR
  MGR -->|"iff ALLOW"| MODEL
  MODEL -->|"completion"| MGR
  MGR -->|"result (never the model object)"| AGENT
```

![G3 — Capability enforcement flow (rendered SVG)](graphs/G3-capability-flow.svg)

Where each security component integrates in this flow:
- **The sandbox (Layer B/C)** wraps the *agent* and its handle: the agent can reach the model **only**
  by calling through `HANDLE`; there is no ambient `fetch`/socket/model reference to grab (S1). The
  sandbox is what makes "sole path" enforceable.
- **The WIT handle** integrates at the *boundary between agent and model*: it is the model
  *capability*, unforgeable (Route W) so the agent cannot fabricate a stronger one; passing it is
  confused-deputy-safe (S3) — invoking `ask` cannot leak the model's authority back to the agent.
- **The Capability-Manager** integrates at the *model side*: it is the only importer of the real
  backend, so every call is mediated. It applies the caveat policy per call.
- **The caveat token** integrates as *policy data* the manager evaluates: attenuation (narrowed
  rights), budget, and **call-time** revocation.
- **CRITICAL CONDITION:** all of this binds only under **complete mediation** — if a composition
  hands the agent a *direct* import of the model (a mis-wire), enforcement drops to zero (`05` §3).
  The graph's "SOLE importer" is a property to *verify per composition*, not a given.

## 5. G4 — Multi-language ports (spine + two routes)

Every language binds to the same invariant spine by one of two routes (`08`).

```mermaid
flowchart TB
  subgraph SPINE["INVARIANT SPINE (language-neutral)"]
    WIT["WIT interface contracts<br/>(resource handles, own/borrow)"]
    ABI["Canonical ABI (≈ C ABI)"]
    MGRs["Capability-Manager (enforcement site)"]
    POL["Caveat-policy (portable data — proposed)"]
  end
  subgraph RW["Route W — native wasm component (wit-bindgen / componentize-*)"]
    Rust1["Rust"]
    Cpp1["C / C++"]
    Py1["Python"]
    JS1["JS / Endo-SES"]
  end
  subgraph RC["Route C — native + C-ABI FFI + Layer-C OS sandbox"]
    Rust2["Rust"]
    Cpp2["C / C++"]
    Jl["Julia — ONLY this route (no Layer B)"]
  end
  RW -->|"WIT bindings; Layer-B confinement by construction"| SPINE
  RC -->|"C-ABI FFI; confinement OUTSIDE-IN via Layer C"| SPINE
```

![G4 — Multi-language ports (rendered SVG)](graphs/G4-language-ports.svg)

- **Route W** (untrusted authored code): compile the port to a wasm component; it gets Layer-B
  confinement + unforgeable WIT handles by construction. Tooling exists for C/C++, Rust, JS, Python.
- **Route C** (trusted hot loops, or languages without Route-W tooling): native + C-ABI FFI, confined
  outside-in by Layer C. **Julia is Route-C-only** (`09`): no native wasm-component path exists today.
- The two routes are the common case, not proven exhaustive (`08` §6).

## 6. Important architectural choices — and how they translate across ALL languages

| Choice | What it is | How it translates to EVERY language |
|---|---|---|
| **POLA at the boundary, not the language** | The load-bearing guarantees are properties of the WIT boundary + Capability-Manager, not of any language | Any port inherits **no-ambient-authority + confused-deputy-safety** from the boundary, even C/Python/Julia (zero native ocap). **Unforgeability is NOT universal — it is Route-W-only:** a native Route-C handle is a raw integer in a flat address space, forgeable, so it rests on OS-mediation + sole-path, not the runtime (Julia never gets Layer-B unforgeability — `08` §5, `09`, `10` L1). Floor = "boundary-mediated POLA" *given complete mediation*; **forgeability is a SEPARATE ceiling that complete mediation does not cure** (consistent with §8) |
| **WASM as facilitator + WIT as the *interface* metalanguage** | WASM is a compile target/substrate; WIT is the language-neutral capability contract; behavior is authored per language (`04`) | The *capability contract* is written once in WIT and generates idiomatic bindings for each language (wit-bindgen); the *behavior* is idiomatic native source, so ports stay real source, not one binary |
| **Two binding routes (W / C)** | Native wasm component OR native + C-ABI FFI + OS sandbox (`08`) | Each language picks the route its tooling supports; Julia (no Route W) still participates via Route C — nobody is excluded, but confinement differs |
| **Capability-Manager as the enforcement SITE** | A component that exports the capability resource and mediates every call (`05` §F5) | Attenuation/revocation is enforced uniformly for a C, Rust, or JS consumer — the policy is applied at the boundary, not re-implemented per language |
| **Policy as portable DATA (caveat token)** | Attenuation/revocation expressed as a signed caveat token, evaluated at the manager (`06`/`07`) | The *policy logic* travels as the same data to every host; a *reduction* to one reusable evaluator per host (not elimination — evaluators can diverge, and the fact vocabulary stays per-host, `07` §5.2) |
| **Layered defense-in-depth (A/B/C)** | Three independent enforcement layers; no one trusted alone (`03` §6.5) | JS gets all three (A+B+C); any Route-W language gets B+C; native/Route-C languages get C (mandatory). Each language lands at the strongest layer set its route allows |
| **Two-tier deployment (confined ↔ fast)** | Untrusted authored code confined (B/C); trusted hot loops native (C) (`08`, `11`) | Per language: managed anchors (Python/JS) are confined consumers/orchestration; native anchors (C/Rust/C++/Julia) can be trusted hot loops under Layer C |

The unifying translation rule: **the security-critical invariants live at the language-neutral spine,
so porting a language means writing its behavior + choosing its route — not re-deriving POLA.**

## 7. Security-component integration — by level

*"How does the sandbox integrate at the level of the agent, of the model, etc.?"* — explicitly.
Throughout §7, **"agent" means the LLM-augmented agent** (`01`); a plain agent imports none of the
adversarial capabilities below and integrates with no sandbox at all (trusted native object).

### 7.1 At the AGENT level
The modeled agent's authored code executes **inside Layer B (WASM/WASI)** — it begins with **no
ambient authority**: no `fetch`, filesystem, socket, clock, or process API unless its WIT `world`
*imports* it, and its filesystem is preopen-only (an un-imported capability is *unreachable by
construction*, not merely denied). If the agent also runs native code (Route C / a hot loop), that
native part is confined **outside-in by Layer C** (Seatbelt/Landlock). The sandbox integration at the
agent level = *the agent is a guest that can only exercise the handles it was explicitly granted.*

### 7.2 At the MODEL level
The model ("ask the model") is exposed to the agent as an **unforgeable WIT `resource` handle, never
the model object**. The **Capability-Manager is the sole importer** of the real backend — **but only
when the composition is wired for complete mediation** (no consumer is given a direct import of the
model; this is verify-before-trust, not a construction guarantee — a mis-wire = "looks confined,
enforces nothing", `05` §3). *Under that condition*, the sandbox + WIT topology make the agent's only
path to the model a mediated call. Integration at the model level = *the model's authority is held by
the manager and lent as an attenuated handle; the confused-deputy path (call the model, inherit its
authority) has no representation — provided mediation is complete.*

### 7.3 At the MANAGER / policy level
The Capability-Manager runs as its own component (ideally native Rust TCB — `11`). On each call it
evaluates the **caveat token** (attenuation, budget) and checks the **revocation set** (call-time
revoke), then forwards to the model *iff allowed*. Integration here = *policy is enforced at the one
choke point every consumer language shares.* Ceiling: the **fact vocabulary** the caveats read is
manager-injected per host (`07` §5.2), and the evaluator must be terminating (`13`).

### 7.4 At the HOST level
The wasm **engine embedder** and the **native Goose harness** run with full OS authority — WASM
confines the guest, **not the host**. So **Layer C (OS sandbox) is mandatory** around the native host
process. Integration at the host level = *the sandbox that confines the confiner.* On Linux this is
container + seccomp + Landlock + egress filter; on macOS, Seatbelt (deprecated — WASI/Layer B is the
durable primary).

### 7.5 On the operating-team plane (distinct — G1)
Separately, baseAgent's **own** agents are confined by the Track-1 Seatbelt sandbox, and their
privileged actions require **signed `@security` decisions** (the control plane the sandbox's
`denyWrite` protects). This is live and escape-tested; it is *not* the modeled-agent confinement, and
the two must not be conflated.

### 7.6 How they compose
Defense-in-depth: **A (in-process, JS)** ⊂ **B (WASM guest)** ⊂ **C (OS host)**, with the
**Capability-Manager + caveat-policy** cutting across as the *authority* discipline and the **WIT
handle** as the *capability* representation. A break in any one layer is caught by the others; a
break in **complete mediation** (mis-wire) bypasses all of them at once — which is why mediation is a
verify-before-trust obligation, not a construction guarantee.

## 8. Honest ceilings (carried from `03`–`13`)
- **Complete mediation is required, not automatic** — a mis-wire drops enforcement to zero (`05` §3).
- **Host runs with OS authority** — Layer C mandatory; WASM confines guests, not the host (`03`, `08`).
- **Route-C handles are not runtime-unforgeable** — forgeable in a flat address space; Julia is the
  strict case (no Layer B) (`08` §5, `09`, `10` L1).
- **Attenuation/revocation is the axis of least equivalence** across handle mechanisms (`10` L4); WIT
  has neither in-language — only via the manager, revocation call-time only.
- **Caveat policy:** fact-vocabulary is per-host code; evaluators can diverge; termination is a
  fragment to *prove*, not given (`07` §5, `13`).
- **SES-on-StarlingMonkey UNVERIFIED**; XS-in-wasm absent as a component host (`05` §F3, `12`).
- **T6 exfiltration** — bounds authority, not intent; a sanctioned channel can still leak (`03` §5.1).
- **Everything above is design/spec + concept prototypes — nothing is built.**

## 9. References
Internal: `01-agent-model-and-capability-augmentation.md` (the foundational agent model — the agent
G2/G3 confine is the *augmented* case; read it first), `00-README.md`, `03`–`13`. Bibliography:
`references/bibliography.bib` (WIT, Canonical ABI, WASI, SES, Biscuit, ocap/OS-mechanism entries),
each doc's own References the detailed source-of-record.

---

*End. Directed-graph views (G1–G4) + the integration report + architectural choices across languages
+ security-component integration by level. Documentation only; authors no code (guardrail HARD STOP).*
