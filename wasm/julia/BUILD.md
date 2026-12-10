# BUILD.md — reproduce the Julia→wasm feasibility spike (Route J1)

**Status: run in-session 2026-09-06.** §1–§5 reproduce the numeric-kernel result; **§6 builds Route
J1b — a running Julia AGENT in wasm (WasmGC under a JS host, live+mediated+confined (6 earned checks + GK5 by construction)).** Neither is
a Component-Model / Route-W component (see FEASIBILITY §7: both Julia→wasm compilers fail the component
route in-session). J1b is a **separate Julia-WasmGC track**, not a framework spoke.

## 0. Toolchain (all absent from the base sandbox — operator/OOB)

| Tool | Version (in-session) | Notes |
|---|---|---|
| Julia | 1.10.5 (macaarch64) | installed from the official tarball; `brew install julia` fails (sandbox denies `/opt/homebrew` writes) |
| WebAssemblyCompiler.jl | @ General (MqjfR), Julia-1.10.5 | precompile method-overwrite bug — run with `JULIA_PKG_PRECOMPILE_AUTO=0` |
| Binaryen_jll | pulled by WAC | the wasm backend |
| wasm-tools | 1.220.0 | `component embed` / `component new` / `validate` (already in the repo toolchain) |

## 1. Install Julia (tarball; no root, no brew)

```bash
curl -sSL -o julia.tar.gz \
  https://julialang-s3.julialang.org/bin/mac/aarch64/1.10/julia-1.10.5-macaarch64.tar.gz
tar xzf julia.tar.gz          # -> julia-1.10.5/bin/julia
```

## 2. Install WebAssemblyCompiler.jl — SANDBOX TLS/GIT WORKAROUND

The filtering proxy's TLS interception breaks Julia's `Pkg` cert validation
(`pkg.julialang.org` → *Invalid certificate chain*), and the libgit2 clone fallback **segfaults**. On
an unfiltered network none of this is needed; inside the sandbox, use the system `git` and skip TLS
verification. **Scope, stated honestly:** `JULIA_SSL_NO_VERIFY_HOSTS="**"` and `GIT_SSL_NO_VERIFY=true`
disable cert verification **globally (all hosts)** for this install, not only the package hosts — a
real security relaxation, acceptable here only because the intercepting proxy is the operator's own and
this runs against a scratch depot. Prefer scoping to specific hosts, or installing on an unfiltered
network, when you can:

```bash
export JULIA_DEPOT_PATH="$PWD/julia-depot"      # avoid ~/.julia (not sandbox-writable)
export JULIA_PKG_USE_CLI_GIT=true               # dodge the libgit2 segfault
export JULIA_SSL_NO_VERIFY_HOSTS="**"           # Downloads.jl: skip verify for the MITM proxy
export GIT_SSL_NO_VERIFY=true                   # system git: same
julia-1.10.5/bin/julia --startup-file=no -e 'using Pkg; Pkg.add("WebAssemblyCompiler")'
```

## 3. Compile the numeric kernel(s) to core wasm

```bash
export JULIA_DEPOT_PATH="$PWD/julia-depot" JULIA_PKG_PRECOMPILE_AUTO=0
julia-1.10.5/bin/julia --startup-file=no -e '
  using WebAssemblyCompiler
  include("kernel.jl")
  compile((bench, Int);    filepath="bench.wasm", optimize=true)
  compile((poly,  Float64); filepath="poly.wasm",  optimize=true)'
wasm-tools validate bench.wasm && echo "core wasm valid"
```

The `KeyError` you get if you try `compile((s->length(s), String))` is the ceiling, not a bug — see
FEASIBILITY §2–§3.

## 4. Hand-build the component (the "wit-bindgen-for-Julia by hand" step — J4)

WebAssemblyCompiler has no Component-Model support, so author the world (`numeric.wit`) and lift the
core export yourself:

```bash
wasm-tools component embed numeric.wit --world numeric bench.wasm -o embedded.wasm
wasm-tools component new  embedded.wasm -o julia-numeric.component.wasm
wasm-tools validate --features component-model julia-numeric.component.wasm   # -> valid
wasm-tools component wit  julia-numeric.component.wasm                        # -> export f: func(n: s64) -> f64
```

## 5. Honest ceilings

- **This artifact is numeric only.** It exports a numeric `f`, not the `augmented-agent` world. NB:
  that is a property of *this kernel*, not a language wall — the agent's byte-level logic IS
  separately expressible over `Vector{UInt8}` (FEASIBILITY §2a). What this artifact does not contain
  (and what no Julia-wasm artifact can yet reach without a hand-built shim) is the Component-Model
  interaction.
- **Install is OOB/coerced** in this sandbox (§2). A clean operator install on an unfiltered network
  removes the TLS/git workaround.
- **Beyond-numeric routes** (FEASIBILITY §4): **J1-agent** (a full Julia `augmented-agent` component)
  needs a hand-built Canonical-ABI/resource shim — but §7.1 shows that shim is inapplicable to WAC's
  WasmGC output, so the component route is unavailable in-session; **J1b** (a JS host driving the Julia
  WasmGC module, no component) **is now BUILT — see §6**; **J2** (a C agent + Julia numeric helper)
  needs the C guest rebuilt with a `julia_bench` import + core-linking — still unbuilt.

---

## 6. Route J1b (BUILT 2026-09-06) — a Julia agent under a JS host

> **SUPERSEDED as the primary Julia wasm path by Route W (2026-09-08).** A GENUINE Julia
> Component-Model component is now built via the **external-LLVM path** (Julia 1.12.7 / LLVM 18 →
> wasi-clang-18 → `wasm-tools component new`): `wasm/julia/component/` + `bash
> wasm/scripts/build-julia-component.sh`, gated by `run-component.mjs`. See **FEASIBILITY.md §7.3/§7.4**.
> The viz `julia-wasm` column loads that component first and falls back to the Route-J1b guest below only
> if the component is not built. Route J1b remains a valid, simpler WasmGC track (documented here).

The route that runs a real Julia **agent** in wasm as a WasmGC guest. NOT a Component-Model component
(see FEASIBILITY §7.1/§7.2): a WasmGC guest driven by a JS host; confinement = wasm sandbox + trusted
host shim. (Route W above *is* a component; this is the fallback tier.)

Files: `guest.jl` (the byte-based confined actuator), `run-julia.mjs` (JS host + runner),
`assertions.mjs` (shared liveness/mediation/confinement predicates).

```bash
# 1. compile the guest to a WasmGC module (needs the Julia+WAC env from §1–§2; optimize=false)
cd wasm/julia
JULIA_DEPOT_PATH=... JULIA_PKG_PRECOMPILE_AUTO=0 julia --startup-file=no guest.jl   # -> guest.wasm (~1.8KB)
wasm-tools validate --features=gc,function-references guest.wasm                     # VALID WasmGC
# 2. run it under Node >= 22 (WasmGC); the host mediates `ask` and asserts the contract
node run-julia.mjs        # -> 6 earned behavioural checks PASS (+ GK5, a construction-guaranteed invariant): liveness + mediation(+fail-closed) + actuation + confinement(GK4/GK5)
```

The guest imports exactly six capability functions (`here_x`/`here_y`/`ask`/`move_to`/`post_bid`/
`post_ask`) and exports `step` + `alloc_bytes`/`set_byte!` (the host builds answer byte-arrays via the
latter, since JS cannot construct a WasmGC array directly). Deviations: `y N` uses a Float64 loop (WAC
rejects the u32 bit-mix); `optimize=false` (a Binaryen `LocalCSE` assertion). Artifacts git-ignored.

## Viz integration (the `julia-wasm` column, Route J1b)

`guest.wasm` is consumed by the viz app as the **`julia-wasm`** live column on the DGA (and can be added
to other models): `viz/index.html`'s `juliaWasmEngine` instantiates it via raw `WebAssembly.instantiate`
with six flat capability imports wired to the same `createWorld(kind)` host the C/C++/Rust wasm-component
columns use. Rebuild with `bash wasm/scripts/build-julia-wasmgc.sh` (or `--check` to run the J1b gate on
an existing `guest.wasm`). Honest tier: **WasmGC guest + trusted JS host, NOT a Component-Model column**
(see §7 / FEASIBILITY.md). It renders **frame-identically** to the c/cpp/rust-wasm columns (same host + seed).
