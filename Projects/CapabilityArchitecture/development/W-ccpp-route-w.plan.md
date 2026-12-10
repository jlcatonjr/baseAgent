# W-ccpp — C/C++ augmented-agent as a WASM component (Route-W via wasi-sdk)

**Compiles the C/C++ agent to a WebAssembly component with `wasi-sdk` + `wit-bindgen` (C), binding the
same frozen `world augmented-agent`. The payoff: the wasm sandbox CONTAINS the memory-unsafety that
makes C/C++ the framework's weakest-enforcement languages — a buffer overflow cannot escape linear
memory or reach the host — so the same C/C++ source becomes a confined component with no language
change. This is the strategic reason WASM is the baseline (operator directive).**

- **Parent:** `16-wasm-baseline-metaplan.md` · **Realizes:** `08` §4.3 (C/C++ memory-unsafe → wasm
  containment), Track C. · **Consumes:** `ports/c/` model logic; the host + harness W-rust publishes.
- **Status:** DEVELOPMENT PLAN. Authoring + `clang --target=wasm32` *nonexistent in-session* (probed:
  no wasm32 target), so BUILD is operator-OOB via `wasi-sdk`; source + WIT + harness validate now.

## 1. Scope
- A C **guest** (`wasm/ccpp/`) binding `world augmented-agent` via `wit-bindgen c`: an exported
  `step` and imported `locale`/`rng`/`market`/`model-access`, wrapping the `ports/c/` model logic.
- A `wasi-sdk` build (the operator's clang *with* a wasm32 target + WASI sysroot) producing a core
  module, then `wasm-tools component new` (with the WASI adapter) → a component.
- The explicit **memory-safety containment argument** made concrete (audit O2 — stated precisely): a
  deliberate corruption probe showing the write **cannot escape linear memory to reach the host or
  any un-imported resource**. Note carefully: an *intra*-linear-memory overflow does NOT trap (wasm
  only traps on access *beyond* `memory.size`); the guarantee is *containment* (the blast radius is
  the guest's own linear memory), NOT that the overflow is caught. The probe therefore targets host
  reachability, not an in-bounds write — the thing Route-C's OS boundary gates only at OS-resource
  granularity.

## 2. Deliverables
| Artifact | What | Validated |
|---|---|---|
| `wasm/ccpp/src/guest.c` | `wit-bindgen c` guest: exports `step`, calls imported caps, wraps ports/c logic | in-session (source review) |
| `wasm/ccpp/BUILD.md` | `wasi-sdk` clang → core module → `wasm-tools component new` runbook | operator runs |
| `wasm/ccpp/containment-probe.c` | a corruption probe that attempts to reach HOST memory / an un-imported resource | operator builds; node harness asserts the reach FAILS (containment) |
| `wasm-artifacts/ccpp-augmented.core.wasm` (+ component) | Level-1 core module + Level-2 component | operator builds; node runs core (in-session) / transpiled bundle |

## 3. Dependencies & coordination
- **Phase 0 gate (blocking):** the main-owned `wasm/wit/` + `wasm/host/` + `wasm/harness/` exist and
  signatures are ratified. STOP if not. W-ccpp **consumes the Phase-0 host+harness** (audit B2 — not
  "W-rust's host"; no guest owns the host).
- If a WIT `resource`/accessor shape lowers awkwardly in `wit-bindgen c` (e.g. `option`/`result`),
  `SendMessage` `main` (Phase-0 owner) + the other implementers before diverging — the contract is
  shared and changes are ratified by main, not forked.
- **Consumes** `ports/c/` (behavior) and the Phase-0 host (which mirrors `augment/manager.py`
  mediation).

## 4. Decision gates (step 0)
1. Operator go (this metaplan) — held.
2. Phase-0 contract frozen — else STOP.
3. Route-W is preferred for C/C++ per the operator directive; Route-C for a C hot loop is **out of
   scope here** and deferred behind this plan + W-rust.

## 5. Honest ceilings
- **Not built in-session** (no wasm32 clang target; `wasi-sdk` is the operator's). Source + the
  containment-probe *design* validate now; the *escape-denial* (probe fails to reach host/un-imported
  authority) is proven on the operator's core module via node (Level 1).
- The wasm sandbox contains memory-unsafety **at the module boundary** — it does NOT make the C code
  memory-safe internally and does NOT trap in-bounds overflows; a corrupted guest can still produce
  wrong answers, it just cannot escape linear memory. State this precisely (containment ≠ safety, and
  containment ≠ trapping; audit O2).
- `wit-bindgen c` + WASI-adapter versions must be pinned in the runbook.

## 6. Steps → `development/W-ccpp-route-w.steps.csv`.
