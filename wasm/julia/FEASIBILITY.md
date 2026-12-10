# FEASIBILITY — Julia in the WASM framework (Route-W), grounded empirical result

- **Date:** 2026-09-06 (2026-W36) · **Plan:** `tmp/by-week/2026-W36/julia-wasm-route-w-research`.
- **What this is:** the empirical Julia→wasm toolchain transcript that doc 09
  (`Projects/CapabilityArchitecture/09-julia-port-investigation.md`) **declined to run** (it was
  design-only under its guardrail). Per audit F7, that transcript — not a re-derived decision — is
  the deliverable. doc 09's *decision* (Route-C-only) already stands as the safe floor; this spike
  **reproduces its §2.3 restricted-subset boundary empirically** and, per audit F9 / gate GJ-mech,
  is explicit that §2.4's *performance* mechanism was **not** measured (§3) — it does not claim a
  §2.4 result it did not produce.

## 0. Verdict (one line)

> **LATEST (2026-09-08, §7.3/§7.4 — supersedes everything below, including the 2026-09-06 verdict): a
> genuine Julia Component-Model COMPONENT is now BUILT and viz-integrated (Route W).** Julia 1.12.7
> ships LLVM 18, matching wasi-clang-18, so Julia IR → linear-memory wasm32 → `wasm-tools component new`
> → a real WIT component that `jco` transpiles and runs, ABI round-tripping every actuator branch. The
> honest boundary (§7.4): its WIT world is SCALAR-decomposed (opcode+int args as s32, prices as f64),
> where C/C++/Rust use the string/resource world — the string/resource Canonical ABI in Julia (no
> wit-bindgen backend exists) is the remaining gap. This FLIPS the earlier "component route UNAVAILABLE"
> finding, which was true only for the older Julia 1.10.5/LLVM-16 toolchains. The Route-J1b WasmGC guest
> (a WasmGC guest under a JS host; 6 earned checks + GK5) remains as the fallback. Read §7.3 first;
> §0–§7.2 are the earlier reasoning it corrects.**

**A Julia NUMERIC KERNEL compiles to a valid wasm component today. A Julia AUGMENTED-AGENT guest is
NOT foreclosed at the language layer — the barrier is narrower than the first pass claimed, and is an
ABI-glue engineering problem, not a language impossibility.** Empirically (§2, §2a): the agent's
byte-level logic — action-char dispatch, integer parsing, building a reply — compiles fine over
`Vector{UInt8}`, and WebAssemblyCompiler can also **emit host-import declarations** (a `@jscall`
produces a real `(import "js" …)` in the module; the call was compiled, not executed at runtime). The
Julia **`String` TYPE** is the compile barrier (it is a GC-managed object), **not** byte handling. What is genuinely
missing is the **Component-Model ABI glue**: WAC emits flat `("js", fn)` numeric-ABI imports and its
own byte-array memory model, whereas the frozen `augmented-agent` world needs resource-typed imports
(`get-model()->model`, `model.ask(string)->result<string,ask-error>`) and Canonical-ABI
string/variant marshalling (`cabi_realloc`). Bridging the two is a hand-built wit-bindgen-for-Julia
shim — **substantial and unproven, but well-characterized**, not upstream-of-us impossible.

> **Correction (2026-09-06, after the byte-string probe).** The first pass of this report said a Julia
> agent guest was foreclosed because "strings don't compile" and "no development by us changes that."
> That over-claimed: only the `String` *type* fails; byte-level logic and host-import calls compile.
> The honest blocker is the missing Component-Model ABI shim (§4, Route J1-full / J1-core+JS-host).

On doc 09: its §2.3 restricted-subset boundary is real for the `String` *type* but is **narrower than
"no agent logic"** — byte-level agent logic is inside the subset. Its §2.4 task-stack/JIT performance
argument is **not refuted and not measured here** (we ran no working Route-W agent to benchmark).

## 1. Toolchain reality in this environment (GJ1 install probe)

| Step | Result |
|---|---|
| Julia install | ✅ **Julia 1.10.5** installed from the official macaarch64 tarball into a scratch dir. `brew install julia` **failed** (sandbox denies writes to `/opt/homebrew`); the tarball path works. |
| Network to Julia hosts | ✅ `julialang-s3`, `install.julialang.org`, GitHub releases return HTTP 200 through the proxy. |
| `Pkg.add` (registry + WebAssemblyCompiler + Binaryen_jll) | ⚠️ **only with a workaround.** The filtering proxy's TLS interception makes `pkg.julialang.org` fail cert validation (`Invalid certificate chain` — same root cause as pip/PyPI), and the libgit2 clone fallback **segfaulted**. It succeeds with `JULIA_PKG_USE_CLI_GIT=true` + `JULIA_SSL_NO_VERIFY_HOSTS="**"` + `GIT_SSL_NO_VERIFY=true`. **Note the scope honestly: `"**"` and `GIT_SSL_NO_VERIFY` disable cert verification GLOBALLY (all hosts) for that install invocation, not just the package hosts** — acceptable only because the intercepting proxy is the operator's own and this is a scratch depot, but it is a real, disclosed security relaxation. 24 deps precompiled; `Binaryen_jll` (the wasm backend) installed. |
| `WebAssemblyCompiler` precompile | ⚠️ **precompile ERROR** on Julia 1.10.5 (`Method overwriting is not permitted during Module precompilation`, `javascript-interop.jl:47/50`). Non-fatal: it **works at runtime** with `JULIA_PKG_PRECOMPILE_AUTO=0`. `NodeCall` (a run-wasm-from-Julia dep) also fails to precompile — irrelevant to compilation. |

**Install-layer finding:** the Julia wasm toolchain is *not* cleanly installable in this sandbox
(operator-OOB for a clean install), but it *was* coerced into working in-session, which is what let
the compile probes below run. A production run needs an operator install (Julia + Pkg on an
unfiltered network) or the documented workaround.

## 2. What compiles, what does not (GJ1 + GJ-mech probes)

WebAssemblyCompiler.jl (Julia 1.10.5), `compile((f, ArgType); optimize=true)`:

| Kernel | Compiles? | Evidence |
|---|---|---|
| `poly(x) = x*x + 2x + 1.0` (Float64) | ✅ | valid core wasm; `.wat` below |
| `bench(n::Int)` — the ABM `y N` hot-loop | ✅ | 142 B core module, `wasm-tools validate` clean |
| `f(x) = sum([x, 2x, 3x])` (array alloc) | ✅ | 585 B — WAC has a bump-allocator for simple arrays |
| **`strlen(s::String) = length(s)`** | ❌ | **compile-time `KeyError: key 1 not found`** — String args unsupported |

The `poly` module (from `wasm-tools print`), a real Julia→wasm function:

```wat
(module
  (type (;0;) (func (param f64) (result f64)))
  (export "poly" (func 0))
  (func (;0;) (type 0) (param f64) (result f64)
    local.get 0  local.get 0  f64.mul       ;; x*x
    local.get 0  local.get 0  f64.add        ;; x+x  (== 2x)
    f64.add                                   ;; x*x + 2x
    f64.const 0x1p+0  f64.add))               ;; + 1.0
```

## 2a. The byte-string probe — the barrier is the `String` TYPE, not text handling

After the first pass, we tested whether the agent's text handling could route around the `String`
failure using byte buffers. It can:

| Probe | Compiles? |
|---|---|
| `parse_first_int(bytes::Vector{UInt8})` — integer parse over bytes (the action-arg parse) | ✅ |
| `action_code(bytes::Vector{UInt8})` — first-non-space byte → action code (the dispatch) | ✅ |
| `make_action(x::Int)::Vector{UInt8}` — build a byte reply | ✅ |
| `ptr_first_int(p::Ptr{UInt8}, n::Int)` — raw pointer + `unsafe_load` | ❌ (`KeyError`) |
| `length(s::String)` — the Julia String **type** | ❌ (`KeyError`) |
| `host_double(x) = @jscall("host_double", Float64, Tuple{Float64}, x)` — **call a host import** | ✅ emits `(import "js" "host_double" ...)` |

So the agent's decision/actuation logic (dispatch + parse + reply, over `Vector{UInt8}`) **is inside
the compilable subset**, and WAC **emits host-import declarations** (whether a call across such an
import actually works end-to-end was compiled, not run). The barriers are (a) the `String` type and
raw `Ptr`, and (b) — the real one — the **ABI shape**: WAC's imports are `("js", fn)` with a flat
numeric ABI, not the Component Model's resource + Canonical-ABI-string shape the frozen world needs.

## 3. Engaging doc 09 §2.3/§2.4 (gate GJ-mech) — what is reproduced vs what remains argued

doc 09 has two distinct claims. **§2.3** is the *restricted-subset* claim (only a type-stable subset,
no GC/tasks/dynamic, compiles). **§2.4** is the *performance* claim (even a working Route-W Julia would
be penalized by task-stack marshalling + JIT→AOT loss — an argument to stay Route-C *even if tooling
appears*). This spike must not conflate them, and does not:

- **§2.3 is REPRODUCED, but is NARROWER than "no agent logic."** The restricted subset is real — the
  Julia `String` type and raw `Ptr` do not lower (compile-time `KeyError`). But the agent's actual
  *logic* — dispatch + integer parse + byte reply — **does** lower when text is carried as
  `Vector{UInt8}` (§2a). So §2.3 forecloses the Julia `String` type, **not** the agent's decision
  logic. What is not expressible in Julia-wasm today is the **Component-Model interaction**: WAC emits
  flat `("js", fn)` imports, not the world's resource-typed, Canonical-ABI-string imports. The guest's
  inability to *call* `model.ask` in the CM shape — not an inability to *parse* its reply — is the
  real wall, and it is an ABI-glue gap (§4), not a subset-expressibility one.
- **§2.4 is NOT measured here — it stands unrefuted, not confirmed.** The task-stack/JIT-vs-AOT
  performance penalty was never exercised: the numeric kernel that compiled has no task stacks and no
  JIT-path to lose, and we produced no running Route-W Julia agent to benchmark. So §2.4 remains an
  argument (a strong one, and untouched by this spike), not an empirical result. GJ-mech is satisfied
  by *distinguishing* the two halves and being explicit that only §2.3 was exercised — not by claiming
  a §2.4 measurement we did not make.
- **No component/WIT/Layer-B from Julia itself.** WebAssemblyCompiler emits a bare core module with no
  Component-Model awareness; there is no `wit-bindgen` for Julia. Any component must be hand-wrapped
  (see §4). So even the numeric kernel gets its confinement from the *wrapping*, never from Julia.

**Conclusion:** §2.3's subset is real but narrow (it blocks the `String` type, not byte logic); §2.4
is untouched (unmeasured). Route-W carries a Julia *numeric subroutine* today with no new work, and a
Julia *agent* is reachable **only** by hand-building the Component-Model ABI shim WAC does not emit
(§4) — a substantial, unproven effort, but an engineering task, not a language impossibility.

## 4. The routes, scored against the evidence

> **⟶ Superseded in part by §7.1.** The "J1-agent = hand-built Canonical-ABI shim over WAC" framing
> below predates the finding that WAC emits **WasmGC with no linear memory** — so that shim is *not
> applicable to WAC output*, and StaticCompiler (linear-memory) cannot emit wasm at all in-session
> (Julia's LLVM has no wasm backend). Read §7.1 for the corrected component-route status; the routes
> below remain useful as the option map.

- **J1-numeric — Julia numeric kernel → hand-built component. ACHIEVED in-session.** `bench`/`poly` →
  core wasm → **hand-authored `numeric.wit` + `wasm-tools component embed` + `component new` → a VALID
  component exporting `f: func(n: s64) -> f64`.** The "develop the wit-binding layer ourselves"
  contribution, proven — but it binds a **numeric** world, not `augmented-agent`.
- **J1-agent — a real Julia `augmented-agent` component via a hand-built Canonical-ABI shim. NOT
  BUILT; now the well-characterized deep effort (the byte-string probe opened this).** The agent
  *logic* compiles over `Vector{UInt8}` and WAC emits host-import calls (compiled, not run) (§2a), so what remains is to
  hand-write the wit-bindgen-for-Julia **Canonical-ABI + resource shim**: (i) present the frozen
  world's resource imports (`get-view`/`get-model`, `model.ask`) to WAC as the flat `("js", fn)`
  imports it understands, threading resource handles as `i32`s; (ii) marshal `string`/`result`/
  `variant`/`list` across the Canonical ABI, bridging WAC's own byte-array memory + bump allocator to
  `cabi_realloc`; (iii) drive it as a component + the frozen harness. **Highest value, highest risk,
  unproven** — the risk is WAC's memory model vs the Canonical ABI, and resource-handle threading.
  This is the genuine "significant development" and it is now an engineering task, not a language wall.
- **J1b — Julia core module under a JS host (NO component). Cheaper, weaker guarantee.** Since WAC
  emits `("js", fn)` imports and our host is JS, wire those imports to host functions implementing the
  capability semantics and run the **core** module directly. Yields a runnable Julia agent whose logic
  is confined by the **wasm sandbox + the trusted JS host shim** — but it is **not** a WIT-bound
  component, so it does **not** get the Component Model's structural Layer-B unforgeability. Honest
  label: a wasm-sandboxed Julia agent, semantically between Route-W and Route-C.
- **J2 — Julia numeric kernel behind the C `augmented-agent` component. NOT BUILT; scoped.** The C
  guest owns the world (strings, capabilities, `step()`) and `ccall`s a Julia numeric kernel for the
  hot-loop. **"A C agent with a Julia math helper," not a Julia Route-W port** (audit F8). Remaining
  work: rebuild the C guest with a `julia_bench` import + **core-link** the two cores
  (`wasm-merge`/`wasm-ld`; risk = reconciling two independently-compiled cores' memory/tables).
- **J3 — Julia stays Route-C. doc 09's endorsed floor.** Not a wasm-component integration; still a
  confined augmented Julia agent via Layer-C / the Capability-Manager C-ABI shim.

## 5. Recommendation

> **⟶ Superseded in part by §7.** Where this section calls J1-agent "the only path to a true
> augmented-agent component," read it with §7.1: that path is **not available via WAC** (WasmGC) and
> StaticCompiler cannot emit wasm in-session — so the component route is *unavailable in-session*, and
> the built, working option today is **J1b** (§7.2), a separate Julia-WasmGC track.

1. **A Julia *agent* is NOT foreclosed at the language layer — correct the first-pass claim.** The
   agent's byte-level logic and host-import calls compile; the blocker is the Component-Model ABI
   shim — a hand-built layer of **unproven feasibility** (the WAC-memory-vs-Canonical-ABI bridge and
   resource-handle threading could yet prove impractical). What to fund depends on how much the
   *component* confinement matters:
   - **If Layer-B (WIT/component) confinement is required → J1-agent**: fund the hand-built
     Canonical-ABI/resource shim. Largest effort, unproven, but the only path to a true Julia
     `augmented-agent` component. Sequence it as a bounded spike: first prove the shim on ONE resource
     method (`model.ask` alone) before the full world.
   - **If a runnable confined Julia agent is enough → J1b**: core module + JS host shim. Much less
     effort; accept the honest caveat that confinement is sandbox + trusted-host, not component-Layer-B.
   - **If only Julia *compute* in a real component is wanted → J2**: a C agent with a Julia kernel.
2. **doc 09's Route-C recommendation (J3) remains the safe floor**, and is still correct for *untrusted*
   Julia (J1b's trusted-host assumption and J1-agent's unproven shim both carry risk doc 09 avoids).
3. **Plumbing is ready.** The shared Phase-0 harness hosts engine-bearing components (Python upgrade,
   2026-09-06), so any J1-agent/J2 component that reaches a real artifact grades Level-2 with no new
   harness work. Plumbing only (audit F3) — it does not build the ABI shim for us.

## 6. Reproduce

See `BUILD.md`. Sources: `kernel.jl` (the compilable numeric kernels + the documented String
boundary), `numeric.wit` (the hand-authored J1 world). Artifacts (`*.wasm`) are reproducible and not
committed.

---

## 7. UPDATE 2026-09-06 — component route re-probed on BOTH compilers; Route J1b BUILT + passing

The plan `julia-j1b-wasm-integration` acted on the audit of §0–§6 and produced firmer results. This
section is authoritative where it differs from the earlier reasoning.

### 7.1 The component route is UNAVAILABLE in-session (both Julia→wasm compilers fail it)
- **WebAssemblyCompiler (WAC):** `Vector{UInt8}` is `(struct (field (ref (array (mut i8)))) (field
  i32))` — a **WasmGC** heap object; every WAC module has **zero `(memory …)`**. The Component Model
  Canonical ABI lifts `string`/`list` through **linear memory** (ptr+len + `cabi_realloc`); it cannot
  lift a WasmGC reference and there is no linear memory to marshal through. So `wasm-tools component
  new`/`jco` can wrap a WAC module only for **scalar** interfaces (why the numeric kernel became a
  component but an aggregate one cannot). The earlier "hand-built Canonical-ABI shim" (§4 J1-agent) is
  therefore **not applicable to WAC output** — its bytes are GC objects, not linear-memory buffers.
- **StaticCompiler.jl** (the other candidate — linear-memory, would suit the Canonical ABI): installs,
  but Julia's bundled `libLLVM_jll` (1.10.5) **has no WebAssembly target** — `StaticTarget("wasm32-
  unknown-unknown",…)` → *"No available targets are compatible with triple wasm32-unknown-unknown."*
  So it emits no wasm at all in-session. The only conceivable component path is StaticCompiler-IR → an
  **external** wasm-capable LLVM/clang, untested and out of scope.
- **Net (SUPERSEDED by §7.3):** as of the toolchains probed *then* (Julia 1.10.5 / LLVM 16), a Julia
  Route-W component was unavailable. That was an empirical toolchain block, **not** a proof of
  impossibility — and the "one untested lead" named here (the **external-LLVM-IR path**) is exactly what
  §7.3 went on to build. Read §7.3/§7.4: the component route is now **BUILT and viz-integrated**.

### 7.2 Route J1b is BUILT and passing (a real Julia agent in wasm)
`wasm/julia/guest.jl` compiles to a **valid WasmGC module** (`guest.wasm`, ~1.8 KB) importing exactly
the six capability functions (`here_x`/`here_y`/`ask`/`move_to`/`post_bid`/`post_ask` — its entire
authority) and exporting `step` + two byte-builder helpers. `wasm/julia/run-julia.mjs` (JS host +
runner, sharing `assertions.mjs`) runs it under Node v23 and reports **6 earned behavioural checks PASS (+ GK5, a construction-guaranteed invariant)**: liveness (step→bool,
calls capabilities), mediation (`ask` reaches the host backend; **fail-closed on refusal** — empty
answer → stay), actuation (`move_to(3,5)` follows the model's byte action `"m 3 5"`, parsed in wasm),
and confinement (backend not in the import set **and** no host-handed `externref` reaches the backend,
GK4+GK5). The agent's decision logic — byte-parse + dispatch + actuate — runs **in the wasm sandbox**.

**Honest ceiling (unchanged, stated again):** J1b is **not** a Component-Model component — no WIT
world, no Canonical ABI, no Layer-B. Confinement is the wasm sandbox + the trusted JS host shim
(authority = the imports). Under Node the component guests are themselves only *behaviourally*
validated, so J1b's runtime trust model is comparable to their Node runs; the durable difference is a
missing *ceiling* (they can in principle reach native-runtime Layer-B; J1b never can). It is a
**separate Julia-WasmGC track**, not a Route-W spoke.

**Documented deviations:** the `y N` benchmark uses a Float64-accumulate loop, not the other guests'
u32 bit-mix (WAC rejects the u32 mix — `trunc_int` unsupported); `optimize=false` (an `optimize=true`
Binaryen `LocalCSE` assertion); install used a globally-disabled TLS verify (§1). Reproduce: `BUILD.md`.

### 7.3 UPDATE 2026-09-08 — the external-LLVM path WORKS: a genuine Julia Component-Model component is BUILT
The §7.1 "one untested lead" is no longer untested. **Julia 1.12.7 ships LLVM 18.1.7, which matches
wasi-sdk clang-18** — so Julia-emitted LLVM IR compiles to **linear-memory wasm32** through an external
wasm-capable LLVM, and a real WIT component follows. The full chain (all steps run in-session, Node
v23 + wasm-tools 1.220 + jco 1.32):

1. **IR:** `InteractiveUtils.code_llvm(step, (); dump_module=true)` emits the module for `step`.
2. **Retarget:** rewrite `target datalayout` to clang's exact wasm32 string (the arm64 64-bit-pointer
   datalayout is wrong for wasm32; clang overrides the triple with a warning but not the datalayout).
3. **Imports:** each host capability is declared with `Base.llvmcall` carrying
   `"wasm-import-module"="$root"` + `"wasm-import-name"="<kebab>"` attributes — **NOT `ccall`**, which
   emits `jlplt_*_got` PLT/GOT stubs unusable as wasm imports. These surface as the *exact*
   Canonical-ABI import names the WIT world declares (verified: `$root."ask-code"` etc.).
4. **Export:** inject `"wasm-export-name"="step"` onto the step function's attribute group (the
   `@ccallable step()=step()` form self-recurses into `@llvm.trap`; a distinct impl name + this
   attribute is the clean fix).
5. **Lower:** `wasi-clang --target=wasm32-wasi -nostdlib -mexec-model=reactor --no-entry` → a
   linear-memory core with 8 `$root` scalar imports and a `step` export.
6. **Component:** `wasm-tools component embed <world.wit> && component new` → a component whose
   `wasm-tools component wit` derivation **matches the authored world**; `wasm-tools validate
   --features component-model` passes.
7. **Run:** `jco transpile --instantiation async` → the component **executes in Node**, ABI
   round-tripping every actuator branch (move/bid/ask/die/stay) correctly.

**Verdict flip:** a Julia Route-W *component* is **feasible and built**, superseding §7.1's
"unavailable" (which was true only for the older Julia 1.10.5/LLVM-16 toolchains). Artifacts:
`wasm/julia/component/guest.jl` (source), `wasm/julia/component/dga-agent.wit` (world),
`wasm/scripts/build-julia-component.sh` (operator build), `wasm/julia/component/run-component.mjs`
(fidelity gate). All produced wasm is git-ignored, like every wasm artifact.

### 7.4 Honest boundary — the world is SCALAR-decomposed (not string/resource)
The C/C++/Rust `augmented-agent` components bind the full `baseagent-abm` world with **resources**
(View/Model/Market handles) and **strings** (`model.ask()` returns a policy string). The Julia
component instead binds a **scalar** world: opcode + integer args as `s32`, prices as `f64`. This is a
real distinction, not a hidden one — hand-rolling the string/resource Canonical ABI (cabi_realloc,
string lift/lower, resource handle tables) in Julia **without a wit-bindgen Julia backend (which does
not exist)** is the remaining gap. The scalar world is the faithful subset the confined **actuator**
needs: the host computes the policy once per step and serves its parsed parts through the `ask-code`/
`ask-arg1`/`ask-arg2` getters, exactly as the byte-string J1b guest parses the same policy in-wasm.
The confinement contract (guest names only host-minted WIT imports; host owns model + market/GA) is
identical to the other columns; only the ABI shape differs. The viz `julia-wasm` column loads this
genuine component first and falls back to the J1b WasmGC guest if only that is built.
