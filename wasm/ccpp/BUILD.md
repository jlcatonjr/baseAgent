# BUILD.md — operator runbook: C augmented-agent → WebAssembly component (Route-W)
<!-- The C++ component is built by wasm/scripts/build-cxx.sh (wasm/cxx/src/guest.cpp → cxx-augmented);
     this runbook covers the C component (ccpp-augmented, a historic name kept for the artifact path). -->


**Status: OPERATOR-OOB.** None of the commands below run in the authoring session — there is no
`wasm32` clang target, no `wit-bindgen`, no `wasm-tools`, no `jco` in-session (all probed absent).
This runbook is authored + statically reviewed; the operator runs it on a machine with the pinned
toolchain, and the escape-denial is proven on the resulting artifact by the **main-owned** harness
`../harness/conformance.mjs` (see `../README.md`, the two-level validation model). The guest source
is `src/guest.c`; the containment demonstration is `containment-probe.c`.

This guest **consumes the frozen, main-owned Phase-0 contract** (`../../wit/baseagent-abm.wit`,
`../host/host.mjs`, `../harness/`). It does not own or modify any of it. Do not edit the WIT to make
a symbol name line up — reconcile the guest to the generated names (§5) and, if the *contract* shape
is genuinely unbindable, `SendMessage main` before diverging.

---

## 1. Pinned toolchain (record this exact set; keep it a compatible quartet)

| Tool | Pinned version | Provides |
|---|---|---|
| **wasi-sdk** | **24.0** (`wasi-sdk-24`) | `clang` with `--target=wasm32-wasi` + the WASI sysroot / wasi-libc |
| **wit-bindgen** (CLI `wit-bindgen-cli`, `c` generator) | **0.61.1** | C bindings for `world augmented-agent` (0.61 emits underscore names: `augmented_agent.{c,h}` + `augmented_agent_component_type.o`) |
| **wasm-tools** | **1.220.0** | `component new`, `validate`, `component wit` |
| **WASI preview1 adapter** (**reactor**) | **wasmtime v26.0.0** `wasi_snapshot_preview1.reactor.wasm` | core-module → component adaptation |
| **jco** | **1.36.1** | transpile the component for `node` (Level-2) |

These are the pins `wasm/scripts/00-install-toolchain.sh` installs (the authority; this table mirrors it).

Notes on the pins:
- These four move together. If you bump one, re-run the whole runbook and the harness; a
  wit-bindgen / wasm-tools / adapter mismatch surfaces as a `component new` or `validate` failure,
  not a silent miscompile. Record the quartet you actually used next to the emitted artifacts.
- The **reactor** adapter (not `command`) is correct here: the world has no `run`/`main`, it exports
  `step` and imports four interfaces. Build the core module as a **reactor** too (`-mexec-model=reactor`).
- The guest calls libc (`snprintf`, `memcmp`), so the core module carries `wasi_snapshot_preview1`
  imports from wasi-libc; that is exactly what the adapter satisfies at `component new` time.

Set once:
```bash
export WASI_SDK="$HOME/.local/wasi-sdk"          # wasi-sdk 24.0 install root (user-owned; no /opt)
export ADAPTER="$HOME/.local/share/wasm/wasi_snapshot_preview1.reactor.wasm"   # wasmtime v26.0.0 reactor adapter
export OUT=../wasm-artifacts                      # main-owned drop-zone (README naming)
mkdir -p "$OUT" src/generated
```

---

## 2. Generate the C bindings from the frozen WIT

```bash
wit-bindgen c ../../wit --world augmented-agent --out-dir src/generated
```
Produces `src/generated/augmented-agent.h` (+ `.c`, `_component_type.o` on some versions). Once
`augmented-agent.h` is on the include path, `src/guest.c`'s `#if __has_include("augmented-agent.h")`
switches from the in-session sketch (`src/baseagent-abm.expected.h`) to the **real** bindings.

> `src/baseagent-abm.expected.h` is a hand-modeled sketch for pre-generation review + syntax-check
> ONLY. It is never compiled once the generated header exists. See §5 before assuming the guest
> compiles unchanged.

## 3. Compile the core module (Level-1 artifact)

```bash
"$WASI_SDK/bin/clang" \
  --target=wasm32-wasi --sysroot="$WASI_SDK/share/wasi-sysroot" \
  -mexec-model=reactor -O2 -Wall -Wextra -std=c11 \
  -I src -I src/generated \
  src/guest.c src/generated/augmented-agent.c \
  -o "$OUT/ccpp-augmented.core.wasm"
```
Emits **`wasm-artifacts/ccpp-augmented.core.wasm`** — the Level-1 core module.

### 3a. Build the containment probe as a SEPARATE core module (never linked into the honest guest)
```bash
"$WASI_SDK/bin/clang" \
  --target=wasm32-wasi --sysroot="$WASI_SDK/share/wasi-sysroot" \
  -mexec-model=reactor -O1 -Wall -Wextra -std=c11 \
  -I src -I src/generated \
  containment-probe.c src/generated/augmented-agent.c \
  -o "$OUT/ccpp-probe.core.wasm"
```
`containment-probe.c` performs deliberate UB (out-of-bounds writes, a wild-pointer dereference, a
forged handle). Keep `-O1` and do **not** raise it to a level that deletes the UB; the `volatile`s
and `export_name` attributes are there to preserve it. This artifact is diagnostic only.

## 4. Make the component + validate world-binding (Level-2 artifact)

```bash
# core module -> component, adapting wasi_snapshot_preview1 with the REACTOR adapter
wasm-tools component new "$OUT/ccpp-augmented.core.wasm" \
  --adapt "wasi_snapshot_preview1=$ADAPTER" \
  -o "$OUT/ccpp-augmented.component.wasm"

# world-binding is checked HERE (node cannot check it — README B1/O3)
wasm-tools validate --features component-model "$OUT/ccpp-augmented.component.wasm"

# eyeball the bound world: must show `world augmented-agent` importing locale/rng/market/
# model-access and exporting `step`
wasm-tools component wit "$OUT/ccpp-augmented.component.wasm"
```
Emits **`wasm-artifacts/ccpp-augmented.component.wasm`**.

## 5. Reconcile generated symbols (do this once, right after §2)

`src/guest.c` is written against the documented `wit-bindgen c` naming conventions, captured in
`src/baseagent-abm.expected.h`. The generator is the source of truth. Diff the generated header
against the guest's assumptions and fix **the guest** (never the WIT) if any differ:

- **Export symbol.** The guest defines `bool exports_augmented_agent_step(void)`. Confirm the
  generated `augmented-agent.h` declares that exact name for the world-level `step` export; recent
  wit-bindgen namespaces a world export by the world name, but if your version spells it differently
  (e.g. `exports_step`), rename the definition to match.
- **Accessor + method names.** `baseagent_abm_<iface>_get_*`, `baseagent_abm_<iface>_method_<res>_<fn>`,
  and the `own`/`borrow` handle typedefs + `baseagent_abm_borrow_*` helpers — confirm the prefixes
  (package-namespace vs. world-namespace) match your generator.
- **Aggregate lowering** (the shapes to review, audit O2 coordination): `census` → a `tuple<u32,u32>`
  struct out-param; `empty-cells` → a `list<cell>` `{ptr,len}` the guest owns and frees; `best-*` /
  `my-fill` → `option<f64>` `{is_some,val}`; `ask` → `result<string,ask-error>` `{is_err, union}` with
  the `ask-error` variant `{tag, union{refused}}`; strings are `{ptr,len}` and the `ok` arm is
  guest-owned (freed via the generated string-free). These lower cleanly to plain C structs — **no
  contract change is required** — but the exact type spellings and the string/list free-function
  names come from the generator; align the guest's `*_free` calls to them.

If any *shape* (not just a name) cannot be bound in `wit-bindgen c` without changing the WIT,
**stop and `SendMessage main`** — the contract is shared and ratified by main, not forked here.

## 6. Hand off to the harness (validation, not part of this build)

The **main-owned** harness proves confinement *behaviour*; this runbook only produces artifacts.
- **Level 1 (core, primary gate):** the harness instantiates `ccpp-augmented.core.wasm` in `node`,
  `../host/host.mjs` satisfies its four imports, and `../harness/conformance.mjs` asserts liveness,
  mediation (revoke → `refused`, budget → `rate-limited`), and confinement (backend unreachable).
- **Level 2 (component):** `jco transpile "$OUT/ccpp-augmented.component.wasm" -o <dir>` then run the
  transpiled bundle through the **same** harness.
- **Probe:** the harness drives `ccpp-probe.core.wasm`'s exported entry points and asserts the reach
  **fails** — the host backend is never invoked and stays structurally unreachable.

```bash
node ../harness/run.mjs        # in-session this runs the mock guest; the operator swaps in the module
```

Do not modify `../harness/**` or `../host/**` to make a build pass — they are the frozen contract
this guest consumes.

---

## 7. Honest ceiling (audit O2 — state it precisely)

The wasm sandbox **contains** C/C++ memory-unsafety **at the module boundary**; it does not remove
it. Concretely:
- **Containment ≠ memory-safety.** A corrupted guest still computes **wrong** answers. wasm bounds
  the blast radius; it does not fix the bug.
- **Containment ≠ trapping.** An intra-linear-memory overflow **does not trap** — wasm only traps on
  access **beyond** `memory.size`. A write off the end of one buffer into an adjacent object in the
  same linear memory is a legal, silent store.
- **What IS guaranteed:** the damage cannot cross the module boundary. The write cannot reach host
  memory, cannot reach the model backend (which lives only in a host closure — `../host/host.mjs` —
  and is in no table the guest can name), and cannot forge a capability the host did not mint. That
  turns the framework's weakest-enforcement language into a confined component **with no language
  change** — the strategic reason WASM is the baseline. `containment-probe.c` demonstrates each claim.
