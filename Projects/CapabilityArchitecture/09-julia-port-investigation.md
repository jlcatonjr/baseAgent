# 09 — Julia Port Investigation: closing the doc-08 §4.5 native-wasm gap

**Does Julia have a real NATIVE WASM / component-model path (Route W) today, or is it Route-C-only?
Grounded investigation of Julia's WebAssembly status, plus a design of the Julia binding to the
invariant spine (Route C: `ccall` → Canonical/C-ABI + Layer-C OS confinement), the POLA it
inherits, and its honest low-level profile. Design/research only — no port, binding, or toolchain
is built (guardrail HARD STOP).**

- **Project:** baseAgent — a POLA-enforcing agent-based-modeling framework
- **Component:** Capability Architecture / `09-julia-port-investigation.md`
- **Closes:** the flagged investigation in `08-language-port-architecture.md` §4.5 / §8 ("Investigate
  the Julia native-wasm path") and the §5 matrix's Julia "gap" cells.
- **Consumes:** `08` (per-language port + feature matrix), `04` §2.3 (Canonical ABI = WASM analogue
  of the C ABI), `03` §4.C (Layer C OS confinement), `03` §4.B.1 (Capability-Manager site).
- **Date:** 2026-08-27
- **Status:** INVESTIGATION / DESIGN — not an implementation.

---

> ## ⚠ SCOPE BANNER
> This settles the Route-W-for-Julia question with grounded negative evidence and designs Julia's
> Route-C binding to the spine. It builds nothing (no `ccall` binding, no wasm compile, no
> toolchain run). External claims carry verification flags with quotes (§2, §6). Keys named for
> `references/bibliography.bib` are **not** written by this doc (bib untouched, per guardrail).

---

## 1. The question and the verdict

Doc `08` §4.5 recorded Julia as the "honest GAP": absent from the verified Route-W tooling list,
Julia was routed via **Route C** (native + C-ABI FFI + Layer-C confinement) with the native-wasm
path flagged as an open investigation, not an assumed capability. This document runs that
investigation.

**Verdict (grounded below in §2):**

> **Julia is Route-C-only today.** There is **no** native WASM *component-model* path for Julia:
> Julia appears in **neither** the WebAssembly Component Model language-support list **nor** the
> `wit-bindgen` guest-language set, and the only Julia→wasm capability that exists is an
> **experimental, restricted-subset core-wasm-module** compile (StaticCompiler / WebAssemblyCompiler
> via GPUCompiler+LLVM) that is not a component, targets no WIT world, and is characterized by its
> own maintainers as "early support" and "mostly demos." Doc 08 §4.5's gap **stands, confirmed.**

This is a **strong documented-negative** on Route W — Julia is absent from two independent primary
tooling sources; that is strong negative evidence, **not** proof that no undocumented path exists —
combined with an **UNVERIFIED-for-production** core-wasm foothold (real but experimental, and in any
case not a component). The two are distinct and §2 keeps them apart.

## 2. Route-W investigation — grounded findings

Each finding is flagged and quoted. Route W requires *both* a guest-language wasm backend *and*
component-model / WIT binding tooling (`wit-bindgen` or a `componentize-*`). Julia has neither.

### 2.1 Julia is absent from the Component Model language-support list — VERIFIED (negative)

The Bytecode Alliance's authoritative language-support page enumerates the guest languages that can
build/consume components. Verbatim fetch (2026-08-27) returns the list **C/C++, C#, Go, JavaScript,
Python, Rust, MoonBit, WAT** and, on direct question, "**Julia is not mentioned anywhere on this
page.**" The page scopes itself to "languages with compilers and runtimes that support WebAssembly
with WASI as a target platform" — Julia is not among them.
*(Source S1; same source `08` cites as `WasmComponentLanguageSupport`, VERIFIED.)*

### 2.2 Julia is absent from `wit-bindgen` guest languages — VERIFIED (negative)

`wit-bindgen` (the Bytecode Alliance binding generator that is the mechanism for Route W) lists its
guest languages as **Rust, C/C++, C#, Go, TinyGo (unmaintained), MoonBit** (Java historically
supported, since removed). Verbatim fetch (2026-08-27), on direct question: "**Julia is not
mentioned** in the supported languages list." No `componentize-julia` exists (searches surface only
`componentize-py` / `componentize-js` analogues for other languages).
*(Source S2, new key proposed `WitBindgenGuestLanguages` — bib NOT edited here.)*

### 2.3 The only Julia→wasm capability is experimental, restricted-subset CORE wasm — UNVERIFIED (for any production/component use)

Julia's own web-platform materials describe the state of the art:

- Julia project (GSoC web-platform page), verbatim: "**Julia has early support for targeting
  WebAssembly and running in the web browser.**" The page mentions **no** component model, **no**
  WASI, **no** `wit-bindgen`. *(Source S3.)*
- The compile path is StaticCompiler.jl / WebAssemblyCompiler.jl over GPUCompiler+LLVM, and it
  compiles only a **restricted subset**: per the Julia-packages summary, "StaticCompiler can compile
  Julia code to WebAssembly files using `compile_wasm`, though it can only compile a **restricted
  subset of Julia code**." *(Source S4.)*
- Community status (Discourse "Julia and WASM"), verbatim: "**I think they are still mostly demos,
  nobody using in production.**" *(Source S5.)*

Critically, this foothold produces a **core wasm module**, not a **component**: it targets no WIT
world, exports no `resource` handles, and gains **no Layer-B unforgeability by construction**. It is
therefore *not* Route W even where it works — it is, at most, a *manual* way to get Julia numeric
code into a wasm sandbox, still needing hand-written glue and still lacking the component boundary
the spine binds to.

### 2.4 Why even a future Julia→wasm would be degraded — VERIFIED (mechanism), name as a ceiling

Julia's runtime model fights wasm at two points, both from primary sources:

- **Task stacks / stack switching.** Julia project, verbatim: "Julia relies on an asynchronous task
  runtime and WebAssembly currently lacks native support for stack management, Julia needs to
  **explicitly manage task stacks in the wasm heap and perform a compiler transformation** to use
  this stack instead of the native WebAssembly stack," and "**The overhead of this transformation
  directly impacts the performance of Julia on the wasm platform.**" *(Source S3.)*
- **JIT vs. small binaries.** Discourse, verbatim: "**Julia's JIT compiler is one of its great
  strengths, but it prevents programs from being compiled into small and easily distributed
  binaries**"; AOT needs type stability — "dynamic dispatches with few enough options could be
  feasible, but otherwise supporting too many runtime branches requires too much AOT-compilation."
  *(Source S5.)*

So a hypothetical future Route-W Julia would (a) still need the runtime/GC/task machinery marshalled
into the wasm heap, and (b) lose Julia's JIT advantage under the AOT/subset constraint — i.e. the
managed-runtime cost that makes Julia a **hot-loop-native** anchor is exactly what wasm penalizes.
This is an argument for keeping Julia on **Route C** even if Route-W tooling later appears.

## 3. Route-C binding design (the decided path)

Julia binds to the invariant spine (`08` §2) exactly as the other native, no-native-ocap anchors
(C, C++, Python native) do — **outside-in**, through the C ABI the Canonical ABI mirrors, confined
by Layer C.

```
   ┌────────────────────────────── Layer C — OS sandbox (MANDATORY, 03 §4.C) ───────────────┐
   │  Seatbelt (macOS) / Landlock+seccomp+container (Linux) / Capsicum (FreeBSD)             │
   │  write-confine · read-exclude siblings · deny-network + one sanctioned endpoint         │
   │                                                                                         │
   │   ┌─────────────── Julia process (ambient OS authority until Layer C denies it) ──────┐ │
   │   │   Julia hot loop (ABM kernel: agent update, interaction, numeric core)            │ │
   │   │            │  ccall  (Julia's mature C FFI)                                        │ │
   │   │            ▼                                                                       │ │
   │   │   C-ABI shim  ══════════════════════════════════════════╗  the Canonical ABI is   │ │
   │   │   (the shared lowering target; 04 §2.3)                  ║  the WASM analogue of   │ │
   │   │            │                                             ║  the C ABI (04 §2.3)    │ │
   │   │            ▼                                             ▼                         │ │
   │   │   Capability-Manager  ── sole path to authority ──►  spine (WIT resources,         │ │
   │   │   (enforcement SITE, 03 §4.B.1 / 05 §F5)             Canonical ABI, caveat-policy) │ │
   │   └───────────────────────────────────────────────────────────────────────────────────┘ │
   └─────────────────────────────────────────────────────────────────────────────────────────┘
```

**The binding, concretely (design; nothing built):**

1. **`ccall` is the FFI.** Julia's `ccall` calls C-ABI functions directly with no wrapper library —
   this is Julia's most mature interop surface. The spine is reached by having Julia `ccall` into the
   C-ABI shim that the Capability-Manager exposes (the same C ABI that `04` §2.3 names as the
   Canonical ABI's analogue). Julia is a *consumer* of capabilities, never a definer of them.
2. **Capabilities are named by WIT resources on the manager's side** (`08` §2 spine element 1); on
   Julia's side they arrive as opaque handles (integers/pointers) passed back through `ccall`. Julia
   holds a *reference*, not the object.
3. **Authority is mediated by the Capability-Manager** (`03` §4.B.1 / `05` §F5): attenuation,
   budget, and revocation are applied at that site, in the manager's language (Rust/JS per the A2 and
   caveat-policy prototypes), and enforced against the Julia caller across the C-ABI boundary — Julia
   authors no policy and cannot widen its own authority.
4. **Untrusted code is confined by Layer C** (`03` §4.C): the Julia process is wrapped in the OS
   sandbox. There is **no Layer B** for Julia (that is the gap of §2) — so Layer C is not optional
   reinforcement here, it is the *only* confinement Julia gets.

## 4. How POLA is preserved (boundary + Capability-Manager + OS; no native ocap)

Julia has **zero native object-capability support** (it is a dynamic language with a flat FFI and a
GC'd heap; no membranes, no `harden()`, no ownership types). POLA is therefore **entirely
inherited**, reconstructed outside-in — identical in structure to `08` §4.2/§4.4 (C, Python native):

| POLA property | How Julia gets it (Route C) | Grounding |
|---|---|---|
| No ambient authority | Layer C `deny`-by-default denies the Julia process ambient OS authority; only handed-in fds/endpoints reach it | `03` §4.C (T1/T4/T5) |
| Unforgeable capabilities | **OS mediation + Capability-Manager as sole path** — NOT runtime-unforgeable (§5) | `08` §5 reading |
| Confused-deputy safety | boundary: the WIT `own`/`borrow` discipline on the manager side, Julia passes references not authority | `08` §2; `04` §2.3 |
| Attenuation / revocation | boundary(manager): applied at the `05` §F5 site, enforced against the Julia caller | `03` §4.B.1; A2 prototype |
| Confine untrusted code | **Layer C only** (no Layer B for Julia) | §2; `03` §4.C |

**Complete-mediation caveat carries in full.** As with every "boundary" cell in `08` §5, these hold
**only if the composition denies Julia any direct path to the underlying capability** — the
Capability-Manager must be the sole path; a mis-wire (Julia handed a raw import/pointer) drops the
floor to **zero**, not "boundary-POLA" (`05` §3; `08` §7). This is a per-composition
verify-before-trust obligation, sharper for Julia because there is no Layer-B backstop if mediation
is mis-wired.

## 5. Route-C handle forgeability (per doc 08) — Julia is the strict case

Doc `08` §5's reading applies to Julia in its strongest form, because Julia is **Route-C-only**:

> On Route C the handle is a raw integer/pointer in a flat address space — a native consumer can
> rebuild/forge the underlying index, so unforgeability rests on **OS mediation + the
> Capability-Manager being the sole path**, not on the runtime.

For C/C++/Python, `08` notes unforgeability *is* available on their **Route-W builds**; Julia has no
Route-W build, so **Julia never gets Layer-B unforgeability at all** (`08` §5, verbatim: "Julia is
Route-C-only → it never gets Layer-B unforgeability"). A Julia component cannot receive an opaque,
runtime-managed handle index by construction; every capability it holds is a raw value it could, in
principle, forge in its own address space. Unforgeability for Julia is therefore **wholly** a
property of (a) Layer C keeping the process from reaching authority it was not handed, and (b) the
Capability-Manager being the only route to authority — never a property of the Julia runtime.
Confirmed consistent with `08` §5; this doc adds no new claim, it localizes the existing one.

## 6. Julia's low-level profile (honest) — for the partitioning decision

**JIT + GC = near-native *numeric*, NOT bare-metal.** Julia compiles to native code via LLVM but
runs a managed, garbage-collected, dynamically-typed runtime:

- Julia project, verbatim: "Julia programs **automatically compile to efficient native code via
  LLVM**," while "Julia is **dynamically typed**, feels like a scripting language … but can also
  optionally be separately compiled." *(Source S6.)* Note the page makes **no** explicit "matches C"
  claim — the honest reading is *near-native on type-stable numeric kernels*, not bare-metal parity.

Honest qualifiers to carry (do not soften):

- **Not bare-metal.** A GC and a runtime sit under every allocation; there is no explicit memory
  model and no zero-overhead abstraction guarantee. C/Rust/C++ are the bare-metal anchors (`08`
  §5); Julia is one tier below them, alongside "near-native (JIT/GC)."
- **JIT warmup / first-call latency.** The JIT that makes Julia fast also imposes compile-on-first-
  call latency and defeats small-binary AOT (§2.4, Source S5) — irrelevant to a long-running ABM hot
  loop, relevant to short-lived invocations.
- **Type-stability cliff.** Peak (near-native) performance requires type-stable code; type-unstable
  code degrades to boxed dynamic dispatch. The "near-native" claim is conditional on well-written
  numeric kernels, which ABM hot loops typically are.
- **GC pauses.** A managed heap means non-deterministic GC pauses — acceptable for throughput-
  oriented ABM stepping, a caveat for hard-real-time.

**Net:** Julia is a **viable hot-loop / numeric-kernel anchor on Route C** — its actual value for
ABMs (fast, expressive numeric code with a mature package ecosystem) — provided the confinement is
Layer C and the kernel is type-stable. It is **not** a confinement anchor (no Layer B) and **not** a
bare-metal anchor.

## 7. Honest ceilings (Julia-specific, on top of doc 08 §7)

- **No Route W today (the closed gap).** VERIFIED-negative on the component/wit-bindgen path;
  experimental restricted-subset core-wasm only, "mostly demos" (§2). Julia is Route-C-only.
- **No Layer-B confinement.** Untrusted Julia-authored code has **only** Layer C — there is no
  in-wasm backstop if OS confinement or mediation is mis-wired. This makes the Layer-C precondition
  (`03` §4.C fail-closed `GOOSE_SANDBOX`/Landlock verification) load-bearing for Julia specifically.
- **Route-C handle forgeability, strict case (§5).** No runtime-unforgeable handles ever; rests
  entirely on OS mediation + sole-path.
- **Complete mediation required, no backstop.** A mis-wire drops POLA to zero (`05` §3) and — unlike
  Route-W languages — Julia has no Layer B to catch it.
- **Near-native, not bare-metal, and conditional (§6).** GC pauses, JIT warmup, type-stability cliff.
- **Even a future Route-W would be degraded** (§2.4) — task-stack marshalling + AOT-subset cost —
  which is an affirmative reason to keep Julia on Route C, not merely an absence of tooling.
- **`ccall` is a raw C-ABI call** — memory-unsafe at the boundary crossing itself (a wrong signature
  is UB), so the C-ABI shim is TCB and must be verified like any C boundary (`04` §2.5.4 spirit).
- **Design only** — no `ccall` binding, no wasm compile, no toolchain run (guardrail).

## 8. What this settles for doc 08

- §4.5 "flagged investigation" → **resolved as a confirmed gap**: Route-C-only, with grounded
  negative evidence, not an assumed capability. The §8 next-step "Investigate the Julia native-wasm
  path" is **discharged** (answer: no *documented/supported* component path exists today — strong
  negative evidence, not a proof of nonexistence).
- §5 matrix Julia cells (**"OS(C) only — no Layer B"**, **"C only (gap: no B)"**, **"near-native
  (JIT/GC)"**, "via ccall") are **all confirmed** by this investigation; none need revision.
- §7 ceiling "Julia wasm-component gap — Route-C only today; native-wasm Julia is an open
  investigation" can be updated to "**investigated 2026-08-27; confirmed Route-C-only** (doc 09)."

## 8a. Empirical addendum (2026-09-06) — the toolchain transcript §2 declined to run

doc 09 was design-only under its guardrail. The Route-W-research spike
(`tmp/by-week/2026-W36/julia-wasm-route-w-research`) has now **run the StaticCompiler/
WebAssemblyCompiler toolchain empirically**; the full grounded transcript is
`wasm/julia/FEASIBILITY.md`. It **reproduces §2.3's restricted-subset boundary empirically** and is
careful to distinguish that from §2.4 (which it does not measure — see the last bullet):

- **Julia numeric kernels DO compile to valid wasm.** `WebAssemblyCompiler.jl` (Julia 1.10.5) lowered
  the ABM `y N` hot-loop and a polynomial to valid core wasm, and a **hand-authored WIT world +
  `wasm-tools component embed`/`component new`** lifted the core export into a **valid Component-Model
  component** (`export f: func(n: s64) -> f64`). So a Julia *numeric* component is achievable, and we
  can hand-build the missing wit-binding layer ourselves.
- **The Julia `String` TYPE does not compile** (`length(s::String)` → `KeyError`) — but the agent's
  logic over **`Vector{UInt8}`** DOES (integer parse, action dispatch, byte reply all compile), and
  WAC can also **call host imports** (`@jscall` emits `(import "js" …)`). So §2.3's subset blocks the
  `String` type, **not** the agent's decision logic. **Correction to the first pass:** the earlier
  claim that this "forecloses a Julia augmented-agent guest" was too strong. What is missing is the
  **Component-Model ABI shim** — WAC emits flat `("js", fn)` numeric-ABI imports and its own byte-array
  memory, not the frozen world's resource-typed, Canonical-ABI-string imports. Bridging that is a
  hand-built wit-bindgen-for-Julia layer: substantial and unproven, but an engineering task, not a
  language wall.
- **§2.4 is NOT measured by this spike.** Its *performance* argument (task-stack marshalling + JIT→AOT
  loss of a working Route-W Julia) was never exercised; §2.4 **stands unrefuted, not confirmed**.
- **Net (revised):** a Julia *agent* is reachable by hand-building the CM ABI shim (Route J1-agent) or
  by running the Julia core module under a JS host without a component (Route J1b, weaker confinement);
  a numeric-only path is Route J2 (C agent + Julia kernel). doc 09's Route-C (J3) remains the safe
  floor, especially for *untrusted* Julia. No bibliography edit (doc-09 rule preserved).
- **UPDATE (2026-09-06, FEASIBILITY §7):** Route **J1b is now BUILT** — a Julia agent whose byte-based
  `step` runs as a **WasmGC** module under a JS host (`wasm/julia/`), live+mediated+confined (6 earned checks + GK5 by construction)
  (incl. fail-closed on refusal). It is **not** a Component-Model spoke: a Julia *component* stays
  **unavailable in-session** — WAC emits WasmGC (no linear memory) that the linear-memory Canonical
  ABI cannot bind, and StaticCompiler is linear-memory but Julia's LLVM has **no wasm backend**. So a
  Julia *agent in the wasm sandbox* exists (J1b, sandbox+trusted-host confinement); a Julia
  *Route-W/Layer-B component* does not. doc 09's Route-C floor is unchanged for untrusted Julia.

## 9. Sources (URL + flag + quote) — bib NOT edited by this doc

Per guardrail, the bibliography is untouched. Keys are proposed for a later `@reference-manager`
pass; S1 reuses an existing key.

- **S1** — `WasmComponentLanguageSupport` (EXISTING KEY, VERIFIED 2026-08-27).
  <https://component-model.bytecodealliance.org/language-support.html>
  Quote: "Julia is not mentioned anywhere on this page." List: "C/C++, C#, Go, JavaScript, Python,
  Rust, MoonBit, WAT." Scope: "languages with compilers and runtimes that support WebAssembly with
  WASI as a target platform."
- **S2** — proposed key `WitBindgenGuestLanguages` (VERIFIED-negative 2026-08-27).
  <https://github.com/bytecodealliance/wit-bindgen>
  Quote: guest languages "Rust, C/C++, C#, Go, TinyGo (unmaintained), MoonBit" (Java removed);
  "Julia is not mentioned in the supported languages list."
- **S3** — proposed key `JuliaWasmGSoC` (VERIFIED as project statement, 2026-08-27).
  <https://julialang.org/jsoc/gsoc/wasm/>
  Quotes: "Julia has early support for targeting WebAssembly and running in the web browser."
  "Julia relies on an asynchronous task runtime and WebAssembly currently lacks native support for
  stack management, Julia needs to explicitly manage task stacks in the wasm heap and perform a
  compiler transformation to use this stack instead of the native WebAssembly stack." "The overhead
  of this transformation directly impacts the performance of Julia on the wasm platform." (No
  mention of component model / WASI / wit-bindgen.)
- **S4** — proposed key `JuliaStaticCompilerWasm` (UNVERIFIED-for-production, 2026-08-27).
  StaticCompiler.jl / WebAssemblyCompiler.jl (via GPUCompiler+LLVM).
  <https://juliapackages.com/p/staticcompiler>
  Quote (summary): "StaticCompiler can compile Julia code to WebAssembly files using `compile_wasm`,
  though it can only compile a restricted subset of Julia code." Produces a core wasm module, not a
  component.
- **S5** — proposed key `JuliaWasmDiscourse` (COMMUNITY/UNVERIFIED, 2026-08-27).
  <https://discourse.julialang.org/t/julia-and-wasm/108482>
  Quotes: "I think they are still mostly demos, nobody using in production." "Julia's JIT compiler is
  one of its great strengths, but it prevents programs from being compiled into small and easily
  distributed binaries."
- **S6** — proposed key `JuliaHomePerformance` (VERIFIED as project statement, 2026-08-27).
  <https://julialang.org/>
  Quotes: "Julia programs automatically compile to efficient native code via LLVM." "Julia is
  dynamically typed, feels like a scripting language … but can also optionally be separately
  compiled." (No explicit "matches C" claim.)

---

*End of Julia port investigation. Settles the doc-08 §4.5 native-wasm gap with grounded negative
evidence (Route-C-only, VERIFIED), designs Julia's Route-C binding to the invariant spine (ccall →
Canonical/C-ABI + Capability-Manager + Layer-C), preserves POLA outside-in with no native ocap and
no Layer-B backstop, and records Julia's honest near-native-not-bare-metal profile. Builds no port,
binding, or toolchain (guardrail HARD STOP). Bibliography not edited.*
