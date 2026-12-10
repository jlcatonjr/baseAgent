# 08 — Language-Port Architecture: multi-language support with maximal POLA + low-level fidelity

**How baseAgent's language-neutral core ports to all target languages — C, Rust, C++, Python,
Julia, hardened-JS (Endo/SES) — while preserving object-capability / POLA guarantees AND low-level
/ bare-metal characteristics to the maximum extent each language allows. Design only; no reference
implementation is built (guardrail HARD STOP).**

- **Project:** baseAgent — a POLA-enforcing agent-based-modeling framework
- **Component:** Capability Architecture / `08-language-port-architecture.md`
- **Consolidates:** `03` (confinement layers + §7 port mapping — this doc expands it), `04` (WASM
  facilitator + WIT interface metalanguage), `05` (Capability-Manager site), `06`/`07` (caveat-policy)
- **Grounds in:** `01` (the base `Agent` is a plain OOP object; the LLM/harness is an *optional*
  POLA-governed capability). What ports here is that base object; the LLM capability ports as one
  more imported `resource` (Route W) or attenuated native reference (Route C) — see §1, §6.
- **Date:** 2026-08-27
- **Status:** ARCHITECTURE / DESIGN — not an implementation.

---

> ## ⚠ SCOPE BANNER
> This specifies *how* ports bind and *how much* POLA/low-level fidelity each preserves. It builds
> no port. Claims carry verification flags; keys in `references/bibliography.bib`. The Julia
> wasm-component situation is an honest **gap** (§4.5), grounded in negative evidence.

---

## 1. The design principle

Two properties baseAgent must preserve pull in opposite directions per language:

- **POLA axis** — no ambient authority, unforgeable capabilities, confused-deputy safety,
  attenuation/revocation, confinement of untrusted code.
- **Low-level axis** — native/bare-metal performance, direct ABI, explicit memory model.

No single language maximizes both natively (C is bare-metal but has zero native ocap; Endo/SES has
rich ocap but is managed and slow). **The architecture resolves the tension by making the load-
bearing guarantees properties of a language-neutral BOUNDARY, not of any one language** — so every
port *inherits* POLA from the boundary regardless of its native ocap support, and preserves the
low-level axis wherever the language is itself native.

> **Principle:** *Push POLA to the boundary; keep low-level where the language is native; bridge the
> two with a single invariant spine.*

**What actually ports is the plain base `Agent`** (`01`): a standard OOP object — state + a `step()`,
scheduled by the model — expressible in every target language below. The LLM/harness is not part of
that base; it is an **optional capability** an agent may be endowed with, and it ports the *same way
the spine does* — as a WIT `resource` the agent's `world` **optionally imports** (Route W) or an
attenuated native reference across the C ABI (Route C). Two corollaries the rest of this doc relies
on: (a) a **plain agent needs none of the Layer-B/caveat machinery** — its behavior is trusted
modeler code, so it is **native by default (Route C)**, which is the framework's efficiency path;
(b) endowing an agent with the LLM is *adding one imported `resource` to its `world`*, not switching
languages or port routes — augmentation rides the same boundary as every other capability (`01` §6).

## 2. The invariant spine (what every port binds to)

| Spine element | What it provides | Grounding |
|---|---|---|
| **WIT interface contracts** | the capability surface: unforgeable `resource` handles, `own`/`borrow` (confused-deputy-safe), least-authority `world`s | `WasmComponentModelWIT` (VERIFIED); `04` §3.2 |
| **Canonical ABI** | the shared lowering target C/Rust/… meet at (≈ the C ABI) — makes the spine language-agnostic | `WasmCanonicalABI` (VERIFIED); `03` §4.B |
| **Capability-Manager** | the enforcement SITE for attenuation/revocation policy (any consumer language) | `05` §F5; `03` §4.B.1 |
| **Caveat-policy layer** | portable policy DATA (proposed; reduces not eliminates the per-host burden) | `06`/`07` |
| **Confinement layers** | A = Endo/SES in-process (JS only); B = WASM/WASI substrate (any language compiled to it); C = OS sandbox (native code) | `03` §4 |

A port is "correct" when its capabilities are named by WIT resources, its authority is mediated by
the Capability-Manager, and its untrusted code is confined by Layer B (if in-wasm) and/or Layer C
(if native). The language supplies *behavior*; the spine supplies *authority discipline*.

## 3. The two binding routes

Every target language reaches the spine by one of two routes (a port may use both, for different
parts):

- **Route W — native WASM component** (compile the port to a component; bind via `wit-bindgen` /
  language tooling). Available for C/C++, C#, Go, JavaScript (jco), Python (componentize-py), Rust,
  MoonBit, WAT (`WasmComponentLanguageSupport`, VERIFIED). Gets Layer B confinement + WIT handles by
  construction. Best for *untrusted authored code*.
- **Route C — native + Canonical/C ABI FFI** (compile natively; bind to the spine through the C ABI
  the Canonical ABI mirrors; confine outside-in with Layer C). Available to any language with a C
  FFI. Best for *trusted hot loops* and for languages lacking Route-W tooling (Julia, §4.5).

The **partitioning question** (`04` §2.5.5, `03` §4.B) chooses the route per component: untrusted
authored code → Route W; fast native hot loop → Route C. No untrusted code may sit on Route C
unconfined by Layer C.

## 4. Per-language port architecture

### 4.1 Rust — the reference anchor (dual-axis maximum)
Route W (wit-bindgen) **and** Route C. **POLA:** ownership/`&`/`&mut` map naturally onto WIT
`own`/`borrow`; memory-safe; can itself **be** the Capability-Manager / caveat evaluator host
(`biscuit-auth` is Rust — `07`). **Low-level:** near-C performance, explicit memory, no GC. **Ceiling:**
essentially none among the targets — Rust is where POLA and low-level fidelity coincide, which is
why the prototypes put the TCB evaluator in Rust.

### 4.2 C — the bare-metal / ABI anchor (low-level maximum)
Route W (wit-bindgen C) or Route C (it *is* the C ABI). **POLA:** no native ocap — reconstructed
**outside-in**: WIT `resource` handles for capabilities + Capability-Manager mediation + Layer-C OS
confinement (Capsicum/Landlock/Seatbelt — `03` §4.C). **Low-level:** maximal (bare metal, direct
ABI, the Canonical-ABI reference point). **Ceiling:** memory-unsafe — the confinement boundary holds,
but the guest's internal integrity is the guest's problem (`04` §2.5.4); leans hardest on the
boundary + OS.

### 4.3 C++ — like C, with RAII
Route W (wit-bindgen C/C++) or Route C. **POLA:** RAII scoping aids `own`/`borrow` discipline, but
no native ocap → boundary + OS, as C. **Low-level:** maximal. **Ceiling:** memory-unsafe (as C).

### 4.4 Python — managed orchestration anchor
Route W (componentize-py, embeds an engine) or Route C (CPython C-API/ctypes). **POLA:** no native
ocap → **entirely** via the WIT boundary + Capability-Manager; runs as a confined component (Layer B)
or native under Layer C. **Low-level:** none — managed, GC, slow. **Ceiling:** not a hot-loop anchor;
its role is orchestration / glue / analysis, where its ecosystem matters more than speed.

### 4.5 Julia — the honest GAP (native hot-loop via Route C)
**Julia is NOT in the verified Route-W tooling list** (`WasmComponentLanguageSupport` lists C/C++,
C#, Go, JS, Python, Rust, MoonBit — **not Julia**; UNVERIFIED/immature native wasm-component path).
**Architecture decision:** Julia participates via **Route C** — its mature C FFI (`ccall`) binds to
the Canonical/C-ABI spine, and Layer-C OS confinement applies. **POLA:** boundary + Capability-Manager
+ OS (no native ocap). **Low-level:** JIT-compiled, near-native numeric performance → a **viable
hot-loop anchor** (Route C), which is Julia's actual value for ABMs. **Ceiling:** it does **not** get
Route-W (in-wasm) confinement today; untrusted Julia-authored code would need Route C + Layer C, and
a native-wasm Julia path is a **flagged investigation**, not an assumed capability.

> **Empirically probed 2026-09-06** (`wasm/julia/FEASIBILITY.md`; doc 09 §8a). The
> StaticCompiler/WebAssemblyCompiler path was run for real: a Julia **numeric kernel** compiles to a
> valid wasm component (hand-authored WIT world + `wasm-tools component embed`/`new`). The Julia
> **`String` type** does not compile — **but the agent's logic over `Vector{UInt8}` does** (parse,
> dispatch, byte reply), and WAC emits host-import calls (compiled, not run). So the ceiling is **not** "no agent logic in
> Julia-wasm"; it is the missing **Component-Model ABI shim** (WAC emits flat `("js", fn)` imports, not
> the world's resource/Canonical-ABI-string imports). A Julia agent is therefore reachable by
> hand-building that shim (Route J1-agent) or via a Julia core module under a JS host (Route J1b,
> weaker confinement) — substantial, unproven development; numeric-only lands via **Route J2** (a C
> agent + Julia kernel). doc 09's Route-C (J3) stays the safe floor for untrusted Julia. This
> reproduces §2.3's restricted-subset boundary for the `String` *type* only; §2.4's performance
> argument was not measured and stands unrefuted, not confirmed.
>
> **UPDATE (2026-09-06, FEASIBILITY §7):** a Julia agent now **runs in wasm** as Route **J1b** — a
> WasmGC guest under a JS host (`wasm/julia/`, live+mediated+confined (6 earned checks + GK5 by construction)). It is a **separate
> Julia-WasmGC track, not a Route-W spoke**: a Julia *component* is unavailable in-session (WAC =
> WasmGC / no linear memory; StaticCompiler = Julia-LLVM has no wasm backend), so J1b's confinement is
> sandbox + trusted-JS-host, **not** Component-Model Layer-B.

### 4.6 Hardened-JS (Endo/SES) — managed-ocap anchor (POLA maximum)
Route W (componentize-js / StarlingMonkey; jco bindings). **POLA:** the **richest** — in-process
membranes, caretakers, `harden()`, revocable forwarders (Layer A) *inside* a component, over the
boundary's guarantees; SES runnable in-component via the no-eval precompiled path (`05` §F3,
**UNVERIFIED on StarlingMonkey — prototype target**). **Low-level:** none — managed, ~8 MB embedded
engine. **Ceiling:** slow/heavy; the reference implementation of *rich attenuation*, not a hot loop;
its membranes are JS-internal and don't cross to sibling components (that's the Capability-Manager's job).

### 4.7 WASM — not a port target
The **facilitator + interface metalanguage** (Route W's substrate + WIT), not an authoring language
(`04` verdict). Listed to prevent the category error of "port baseAgent to WASM."

## 5. Feature-preservation matrix

`native` = the language provides it directly · `boundary` = inherited from WIT/Capability-Manager ·
`OS` = via Layer-C sandbox · `A(SES)` = via in-process Layer A · `gap` = not preserved today.

| Feature | Rust | C | C++ | Python | Julia | JS/Endo |
|---|---|---|---|---|---|---|
| **No ambient authority** | native+boundary | boundary+OS | boundary+OS | boundary+OS | boundary+OS | native(A)+boundary |
| **Unforgeable capabilities** | native+boundary(W) | boundary(W)/OS(C) | boundary(W)/OS(C) | boundary(W)/OS(C) | **OS(C) only — no Layer B** | native(A)+boundary |
| **Confused-deputy safety** | native(own/borrow) | boundary | native(RAII)+boundary | boundary | boundary | native(A)+boundary |
| **Attenuation / revocation** | boundary(mgr) | boundary(mgr) | boundary(mgr) | boundary(mgr) | boundary(mgr) | native(A membranes)+boundary |
| **Confine untrusted code** | B or C | B or C | B or C | B (heavy) or C | **C only (gap: no B)** | B (heavy) |
| **Native / bare-metal perf** | native | native | native | gap (managed) | near-native (JIT/GC) | gap (managed) |
| **Direct / Canonical ABI** | native | native (ref) | native | via C-API | via ccall | via jco/CanonicalABI |
| **Memory safety** | native | gap | gap | native(managed) | native(managed) | native(managed) |

**Reading (with the honest qualifiers the audit surfaced):**
- POLA rows are preserved for every language **only where the composition mediates completely** — a
  mis-wire drops the floor to *zero*, not "boundary-POLA" (`05` §3; §7). "Boundary-mediated" is a
  guarantee *conditional on* verify-before-trust, not by construction.
- **Unforgeability is a Route-W property, not universal.** On Route W the handle is an opaque,
  runtime-managed index (unforgeable by construction). On **Route C** (native + C-ABI FFI) the handle
  is a raw integer/pointer in a flat address space — a native consumer can rebuild/forge the
  underlying index, so unforgeability there rests on **OS mediation + the Capability-Manager being
  the sole path**, not on the runtime. **Julia is Route-C-only → it never gets Layer-B
  unforgeability**; C/C++/Python get it only on their Route-W builds.
- **Ambient authority:** every *native* (Route C) anchor — C, C++, Python, Julia — needs **Layer C**
  to deny ambient OS authority; without it the native process is unconfined.
- Low-level rows: C/Rust/C++ are native; **Julia is near-native (JIT + GC, not bare-metal)**;
  Python/JS trade speed for ecosystem (Python) or managed-ocap richness (JS). The one **gap** is
  Julia's lack of Route-W (in-wasm) confinement (§4.5).

## 6. The resulting architecture (summary)

- **One spine, (typically) two routes.** WIT + Canonical ABI + Capability-Manager + caveat-policy is
  invariant; each language binds via Route W (native wasm component, where tooling exists) or Route C
  (native + C-ABI FFI + OS confinement). The two routes cover the six targets but are not proven
  exhaustive — a language with neither wit-bindgen nor a clean C FFI would fit neither. Rust and
  JS/Endo are the two anchors (`03` §7): Rust for dual-axis fidelity, JS/Endo for POLA richness.
- **POLA is maximized *given complete mediation*, not "by construction."** The load-bearing
  guarantees live at the boundary — but only bind if the composition mediates completely (the
  Capability-Manager is the sole path; no consumer holds the raw capability). A mis-wire drops the
  floor to **zero**, not "boundary-POLA" (`05` §3). So the honest claim is: *no port is worse than
  boundary-mediated POLA **when mediation is verified per composition***; several add native POLA on
  top (Rust ownership, SES membranes).
- **Low-level is maximized per language** — native anchors keep near-native perf via Route C
  (C/Rust/C++ bare-metal; Julia JIT+GC, near-native not bare-metal); managed anchors accept the cost
  of Route W's embedded engine.
- **Two-tier deployment** — untrusted authored code runs confined (Route W / Layer B, or Route C /
  Layer C); trusted hot loops run native (Route C / Layer C). The partition is per-component.
- **Augmentation ports like the spine, not as a special case** (`01`). The base `Agent` ports to
  every anchor above; the LLM/harness capability rides in as one imported WIT `resource` (Route W) or
  one attenuated native reference (Route C) on top of that base. So a **plain** Julia or C agent is
  just a native Route-C object (no Layer B, no Capability-Manager call, no caveat eval) — the
  efficiency path — while the *same* agent, once endowed with the adversarial LLM/harness capability,
  inherits exactly the confinement its language's row in §5 already specifies. No new port machinery
  is introduced by augmentation; it reuses the boundary the matrix already grades.

## 7. Honest ceilings

- **Complete mediation is required, not automatic (the load-bearing one).** Every "boundary" cell in
  §5 binds only if the composition denies each consumer a direct path to the underlying capability. A
  mis-wire = "looks confined, enforces nothing" (`05` §3; `03` §4.B.1) — the floor is zero. This is a
  per-composition verify-before-trust obligation, not a construction guarantee.
- **Native anchors need Layer C — mandatory, not optional.** On Route C (C/C++/Python/Julia native),
  the host process carries full ambient OS authority; without the Layer-C sandbox (`03` §4.C) there
  is no confinement. WASM confines the guest, not the host.
- **Bounds authority, not intent (T6).** A legitimately-held, in-policy capability can still
  exfiltrate through its sanctioned channel — the named LLM-endpoint residual (`03` §5.1), unchanged
  and unclosed by any port choice.
- **Route-C handles are not runtime-unforgeable** — see §5's reading; native consumers can forge the
  underlying index in a flat address space, so unforgeability rests on OS mediation + sole-path.
- **Julia wasm-component gap** (§4.5) — Route-C only today; native-wasm Julia is an open investigation.
- **Managed anchors are not hot loops** (Python, JS/Endo).
- **Memory-unsafe anchors** (C, C++) — POLA at the boundary, internal integrity is the guest's.
- **Caveat-policy residuals carry per host** — the fact-vocabulary is per-host imperative code
  (`07` §5.2); cross-language evaluator divergence (`07` §5.1); both apply to any multi-language use.
- **Route-W SES is UNVERIFIED on StarlingMonkey** (`05` §F3) — prototype target.
- **"Plain agent = free native path" is POLA-but-trusted, not adversarially confined** (`01` §8). A
  plain Route-C agent skips Layer B and the caveat machinery *because its code is the modeler's* — a
  buggy plain agent is a correctness fault, not a confinement breach. The moment an agent is endowed
  with the LLM/harness it becomes the adversarial case and takes on its language's full §5/§7
  residuals (complete-mediation-required, Route-C forgeability, T6 exfiltration). Augmentation buys
  none of them off.
- **Design only** — no port, binding, or engine is built here (guardrail).

## 8. Next steps
- Fold this into `03` §7 (the port-mapping table becomes a pointer to §5's matrix).
- **Investigate the Julia native-wasm path** (Route W for Julia) — the one gap; until then Route C.
- Per-anchor **binding prototypes** (operator-OOB, source-only): a Rust and a JS component against a
  shared WIT world (Route W); a C or Julia native binding (Route C) — to validate the matrix's
  "boundary" cells empirically. Feeds a future decision gate like `07` §8.

## 9. References
`WasmComponentModelWIT`, `WasmCanonicalABI`, `WasmComponentLanguageSupport`, `ComponentizeJS`,
`StarlingMonkey`, `Ses`, `Biscuit` (all VERIFIED 2026-08-27), and internal docs `03`–`07`.

---

*End of language-port architecture. Specifies a language-neutral spine + per-language port stories +
a feature-preservation matrix, maximizing POLA (via the boundary) and low-level fidelity (per
language). Authors no port, binding, or reference implementation (guardrail HARD STOP).*
