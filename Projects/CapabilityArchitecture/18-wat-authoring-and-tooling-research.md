# 18 — Authoring baseAgent ABMs directly in WAT: a tooling-and-semantics research note

**If the template ABMs were written *directly in WebAssembly Text format (WAT)* and assembled to
`.wasm` — rather than compiled to Wasm from C / Rust / C++ / Julia / JavaScript — would that generate
any benefit to speed, security, or any other aspect, measured against baseAgent's goals?**

- **Project:** baseAgent — a generalized, POLA-enforcing agent-based-modeling framework
- **Component:** Capability Architecture / `18-wat-authoring-and-tooling-research.md`
- **Companions:** `04-wasm-metalanguage-investigation.md` (Wasm as portable metalanguage/facilitator),
  `08-language-port-architecture.md` (the source-language ports), `16-wasm-baseline-metaplan.md`
  (Route-W), `17-wasm-as-abm-implementation-strategy-assessment.md` (the compile-to-Wasm assessment
  this note extends to the *author-in-WAT* case)
- **Date:** 2026-09-29
- **Status:** RESEARCH NOTE / ANALYSIS. Runs no new build or benchmark; grounds the WAT-specific
  claims that doc 17's compile-to-Wasm evidence did not cover, using in-repo measured evidence + cited
  external tooling/spec sources routed through the researchteam research + reference surfaces.

---

> ## ⚠ SCOPE & HONESTY BANNER — read before citing
>
> **Nothing here is built or benchmarked new.** baseAgent quantitative facts are taken verbatim from
> on-disk artifacts (`wasm/bench/README.md`, `wasm/boundary-evidence.md`) and attributed at use. The
> WAT/tooling claims rest on external sources (WebAssembly core spec text format; WABT; Binaryen;
> the SIMD proposal), **rated and claim-verified through the framework's `@research-analyst`
> (agentteams[research]) surface and now keyed in `references/bibliography.bib` by `@reference-manager`
> (final ratification still required)** before this note feeds a
> *compiled* deliverable (researchteam fail-closed rule). Provenance of the in-repo research was
> located through the researchteam retrieval surfaces: the memory index (`agentteams --query-index`)
> and the code index (`agentteams --query-code`), which surface the bench battery (work summary
> 2026-08-28), the Julia/Python/Endo.js Route-W builds, and the `wasm/scripts/build-*.sh` →
> `jco transpile` → `harness/run-component.mjs` toolchain.
>
> **Guardrail.** Authors no language, engine, port, or reference implementation; edits no Phase-0
> Route-W contract; runs no build (WAT/Wasm builds are operator-OOB in-session).

---

## 0. What "author in WAT" means, and why it is a *different* question from doc 17

**WAT is the WebAssembly Text format** — a textual S-expression rendering of a module's abstract
syntax, the textual counterpart of the binary format, defined by the WebAssembly Community Group
specification (current 3.0 draft; the frozen W3C Recommendation snapshot is 2.0) `[WasmSpecTextFormat]`.
Authoring "in
WAT" means writing the model's logic as WAT source and assembling it to `.wasm` with an assembler
(`wat2wasm` / `wasm-tools parse`), instead of writing it in C / Rust / C++ / Julia / JS and
*compiling* to `.wasm`. WAT is, in effect, a portable **assembly language** for the Wasm virtual ISA.

Doc 17 assessed **Wasm as a compilation target reached from a high-level source language**. This note
assesses **WAT as the authoring source itself.** The two share a runtime (the same `.wasm`, the same
engine) but differ entirely on the *authoring* axis — optimizer, memory safety, effort, auditability —
which is where any WAT-specific benefit or cost must live.

## 1. WAT in the toolchain (what the assembler does and does not do)

The single fact that governs most conclusions: **the `.wasm` that reaches the engine is the same
format regardless of source, and the engine (V8 / `wasmtime`) JIT/AOT-compiles it identically.** So
every *runtime* property is a property of the module and its declared imports, not of the source.

Two authoring-time tool facts matter:

1. **`wat2wasm` (WABT) is a straight assembler, not an optimizer.** WABT "does not aim to provide an
   optimization platform or a higher-level compiler target"; it targets "full fidelity … 1:1
   round-trips with no changes to instructions" `[WABT]`. So WAT authoring gets **no optimizer from the
   assembler** — the emitted instructions are exactly what you wrote.
2. **`wasm-opt` (Binaryen) is a separate wasm→wasm optimizer.** It has "many passes that … improve
   code size and speed," focuses on "wasm minification" and "WebAssembly-specific optimizations (that
   general-purpose compilers might not do)," and is "powerful enough to be used as a compiler backend by
   itself" `[Binaryen]`. So WAT + `wasm-opt` recovers **some** optimization. *This note's analysis (an
   inference from the tool roles, not a claim on Binaryen's page):* because C/Rust reach Wasm through
   clang/LLVM's high-level and autovectorizing passes **before** the assembler stage, WAT + `wasm-opt` —
   a wasm→wasm minifier applied **after** — narrows but does not close the gap to LLVM-compiled C/Rust
   for non-trivial kernels.

The in-repo build path is a further datum: every language guest builds through
`wasm/scripts/build-*.sh` → `jco transpile` → `harness/run-component.mjs` (located via the code index).
A WAT guest would slot into the same conformance harness — but would still need to be wrapped as a
Component (canonical-ABI world binding), which WAT does not author for free (below).

## 2. Speed — no credible benefit for baseAgent's models, likely a regression

Three grounds, ordered by how decisively they apply to baseAgent specifically:

1. **The measured bottleneck is the boundary crossing, not the guest body.** The bench battery shows
   the augmented-agent actuator costs **~12× per agent-step** relative to the in-realm framework, and
   that cost is the Component-Model boundary (handle acquire/borrow/drop + canonical-ABI copy + the
   `ask` round-trip), paid per agent per tick — C and Rust land within ~1% of each other because the
   crossing dominates and nothing language-specific is measured `[wasm/bench/README.md]`. **WAT
   authoring does nothing to the boundary tax** (it is the host↔guest ABI, `[WasmCanonicalABI]`), so
   for the actuator-shaped design a hand-tuned WAT body moves the step time ≈ 0%.
2. **For in-guest compute, C/Rust already run near-native and WAT has no optimizer.** With work moved
   into the guest, C and Rust hit **2.45 / 2.49 ns/iter (×1.02)** `[wasm/bench/README.md]` because
   both are LLVM→Wasm. Hand-written WAT starts from an assembler with no optimizer `[WABT]`; recovering
   ground needs `wasm-opt` `[Binaryen]` and still lacks LLVM's high-level passes. Realistically WAT
   **ties at best and regresses at worst** for real numeric kernels.
3. **Hardware SIMD is hard to exploit by hand.** Wasm's fixed-width 128-bit SIMD (the `v128` vector
   type) is now standardized into the core specification `[WasmSpecTextFormat]` (the original proposal
   repo `[WasmSIMD]` is archived), and is emitted by LLVM autovectorization for C/Rust; in WAT the
   author must hand-write `v128` instructions. For the vectorizable inner loops of ABM numeric kernels
   (sugar diffusion,
   distance computations) this is a further practical speed disadvantage for WAT.

**Verdict (speed):** no benefit; a likely regression for non-trivial kernels; and irrelevant to the
metric that dominates baseAgent's own measurements (the crossing).

## 3. Security — no benefit over compiling C/Rust, and worse on intra-module memory safety

- **The sandbox and object-capability confinement come from the Wasm model and the module's declared
  imports — not the source language.** A `.wasm` assembled from WAT has the same linear-memory
  isolation, the same import-surface-as-least-authority, and the same fail-closed mediation the
  compiled guests get `[WASIDesignPrinciples]`, `[WasmComponentModelWIT]`,
  `[wasm/boundary-evidence.md]`. WAT authoring adds **no confinement property** the compiled path lacks.
- **On the *intra-module* memory-safety axis WAT is on the worse side.** Wasm traps on
  linear-memory-*bounds* violations, but *within* its linear memory a guest can freely corrupt its own
  data structures — WAT gives C-level (un)safety, hand-managed, with no borrow checker or bounds
  checks beyond what the author writes. This places WAT in the same "memory-unsafe" column as the C
  anchor and *below* Rust / AssemblyScript (memory-safe by construction) on the axis doc 17 §3.4
  added. A bug here is contained by the sandbox (it cannot escape the guest) but still corrupts the
  model's own results — a correctness hazard, not a confinement hazard.
- **Auditability is a wash-to-negative.** WAT is inspectable, but so is any `.wasm` via
  `wasm-tools component wit` / `wasm-objdump` (the repo already reads import surfaces this way,
  `[wasm/boundary-evidence.md]`). A hand-written WAT module of real size is *harder* to audit than the
  equivalent C/Rust source, so WAT does not improve reviewability beyond trivial modules.
- **TCB-minimization ("trusting trust") is real in general but neutralized here.** Hand-writing WAT +
  a tiny assembler shrinks the compiler one must trust vs the full clang/LLVM/rustc stack. But
  baseAgent already treats the guest as **untrusted and sandboxed**, and the host **mediates** every
  capability `[wasm/boundary-evidence.md]`; a compiler bug in a confined, mediated guest cannot escape
  the boundary, so this argument buys little in baseAgent's specific threat model. (T6 and host-as-TCB
  remain the permanent limits regardless.)

**Verdict (security):** no gain over compile-to-Wasm; a loss on intra-module memory safety; auditability
neutral-to-worse.

## 4. Other aspects — the only places WAT has a genuine, if narrow, edge

1. **Small binaries + minimal footprint.** WAT emits exactly what is written — no libc init, no
   runtime, no GC, no panic machinery — so a WAT module can be very small with fast instantiation and
   a lean memory footprint. This *could* matter in the confined tier if one instantiates a module per
   augmented agent at scale (lower per-instance memory / instantiation). It is **unmeasured** and marked
   `[AWAITS-EMPIRICAL]`. Note the edge is not unique: C `-Os` / `no_std` Rust also produce small
   modules `[WasmComponentLanguageSupport]`.
2. **Lightweight, deterministic build — relevant to the repo's recurring "operator-OOB build"
   ceiling.** Route-W's honest ceiling is that Wasm builds need heavy toolchains often absent
   in-session (no `cargo`/`rustc`/clang `wasm32`) `[wasm/README.md]`. A WAT → `.wasm` step needs only a
   small assembler (WABT `wat2wasm`) `[WABT]`, is deterministic, and is the one authoring path whose
   build is trivially in-reach. This is a real (modest) reproducibility/build-simplicity benefit —
   though it still needs the Component wrapping step (canonical-ABI world binding) that WAT does not
   author for free.
3. **A canonical, language-neutral semantic reference.** A WAT module is an unambiguous low-level
   statement of a model's exact semantics — precisely the "portable metalanguage / facilitator" idea
   of doc 04. WAT could serve as a *conformance/reference* artifact the higher-level ports are checked
   against, tying to the interface spine in `wit/baseagent-abm.wit`. This is a spec/reference use, not
   a productivity or performance use.

**The disqualifier for general authoring:** writing real ABM logic — grid neighbourhoods, market
matching, agent state machines — directly in WAT is laborious, error-prone, and unmaintainable, and it
forfeits the memory safety and optimizer that Rust (or LLVM-C) provide for free. That cost dominates
the narrow benefits for anything beyond a tiny kernel or a reference module.

## 5. Where WAT earns a keep in baseAgent (bounded recommendation)

- **Not** as the general authoring language for the template models (§2 no speed win, §3 memory-safety
  loss, §4 maintainability disqualifier).
- **Plausibly**, in three narrow roles: (a) a tiny, dependency-light **reference/conformance artifact**
  buildable even when heavy toolchains are OOB (§4.2); (b) a hand-tuned **hot micro-kernel** behind a
  capability, *only if* profiling ever shows in-guest compute — not the boundary — dominates a
  specific model (contradicted so far by the bench, §2.1); (c) a **canonical semantic reference** for
  the metalanguage line of doc 04 (§4.3). All three are `[AWAITS-EMPIRICAL]` / design-optional, not
  load-bearing.

## 6. Sources

**In-repo primary evidence (measured / on-disk):** `wasm/bench/README.md` (×12 boundary tax;
2.45/2.49 ns/iter compute), `wasm/boundary-evidence.md` (confinement/mediation; import-surface reading;
T6/host-as-TCB), `wasm/README.md` (Route-W; operator-OOB build ceiling), `wit/baseagent-abm.wit`
(interface spine), `wasm/scripts/build-*.sh` (the `jco transpile` → conformance harness path, located
via the code index).

**In-repo design context:** docs `04` (Wasm as portable metalanguage/facilitator), `08` (source-language
ports), `16` (Route-W), `17` (compile-to-Wasm assessment).

**External (rated via `@research-analyst`; keyed in `references/bibliography.bib` by `@reference-manager`; final ratification required before a compiled deliverable):**
- `[WasmSpecTextFormat]` WebAssembly Community Group spec (3.0 draft) — Text Format + Vector Types
  (`v128`). S-expression rendering of the module's abstract syntax; W3C Recommendation snapshot is 2.0.
  *(Rated by `@research-analyst`: primary/normative by content; the `github.io` domain is the CG
  editor's draft, not a curated-allowlist hit — cite as CG spec, current draft.)*
  <https://webassembly.github.io/spec/core/text/index.html>
- `[WABT]` WebAssembly Binary Toolkit — `wat2wasm` is a full-fidelity assembler ("1:1 round-trips with
  no changes to instructions"), no optimization. *(Rated primary/docs; claim SUPPORTED.)*
  <https://github.com/WebAssembly/wabt>
- `[Binaryen]` Binaryen — `wasm-opt` wasm→wasm optimizer (wasm-specific / minification-grade passes).
  *(Rated primary/docs; the LLVM comparison in §1 is this note's inference, not sourced to the README.)*
  <https://github.com/WebAssembly/binaryen>
- `[WasmSIMD]` WebAssembly fixed-width 128-bit SIMD proposal repo — **archived 2021-12-22**; the feature
  is since standardized into the core spec (cite `[WasmSpecTextFormat]` for the normative `v128` type;
  this repo for historical provenance only). *(Rated primary/docs; claim PARTIALLY supported —
  "Phase 4"/"v128" are not on the archived repo page.)* <https://github.com/WebAssembly/simd>
- Reused, already keyed in `references/bibliography.bib`: `WasmCanonicalABI`, `WASIDesignPrinciples`,
  `WasmComponentModelWIT`, `WasmComponentLanguageSupport`.

---

*End of research note. A WAT-specific extension of doc 17, grounded in the project's measured Route-W
evidence and cited tooling/spec sources routed through the researchteam research + retrieval surfaces.
Authors no language, engine, port, or reference implementation; edits no Phase-0 contract; runs no
build or benchmark.*
