# Multi-Substrate Architecture — {WASM, native} × {each language}

**Date:** 2026-09-23 · **Status:** architecture prepared; comparison runnable (zero-spend); no paid battery yet.
**Written for:** engineers maintaining the language ports and the battery — what a "substrate" is, what the
comparison actually measures, what runs today, and the one gap before native-LLM is possible.

## Purpose
Let the ABM battery compare, per setting, **(1) WASM vs native (no-WASM)** and **(2) each language**
(Python, C, C++, Rust, Julia, endojs). This doc is the design of record; the live state is produced by
`node experiments/battery/substrate_matrix.mjs` against `experiments/battery/substrates.manifest.json`.

## The two shared contracts (what makes these one framework, not six lookalikes)
- **`wit/baseagent-abm.wit`** — interface spine: `step` + à-la-carte capabilities + the `model-access`
  import (the LLM *augmentation* seam). Worlds: `plain-agent` (deterministic) vs `augmented-agent` (LLM).
- **`viz/trace-schema.md`** — data spine `baseagent-trace/v1`: every substrate emits it; one viewer renders any.

## The substrate matrix — 6 languages × 2 compilations = 12 cells
Each cell realizes both contracts. Two **tiers** per cell:
- **deterministic** — rule policy, no backend (the cross-port equivalence tier, zero-LLM).
- **augmented** — per-agent decision routed through the mediated `model-access` seam with an injected
  backend and `toolMode ∈ {tool,notool}`, fail-closed to the rule (the paid-battery tier).

## ⚠ The comparison measures DIFFERENT things on each route — read this first
There are **two distinct notions of "language comparison"**, and conflating them is the trap:

1. **Route-W (WASM) augmented — via the node host (`wasm/demo/model-hosts.mjs`).**
   The **model policy + world + RNG live in the JS host**; the WASM guest is a thin **actuator** that
   relays each agent's decision through the mediated `Model.ask` seam. So this route tests **seam
   fidelity** — does each language's guest correctly route decisions (and the tool/no-tool switch) —
   **not** language-specific model math. Evidence: in the smoke, c/cpp/rust/endojs-wasm all yield the
   **identical** trajectory (schelling `segregation 0.496→0.516`), because the arithmetic is the host's.
   **This is the route the paid LLM battery runs on.** The "language" it varies is the guest/actuator
   (and its compilation), under one shared model.

2. **Route-C (native) deterministic — full model reimplemented per language.**
   Here each language owns the **whole model math** (e.g. `ports/c/dga.c`). This is the real
   cross-language *model* comparison — and it **diverges** for the DGA (cross-port battery: population
   847–1819, >2×; only C≡C++ agree), while Schelling/Sugarscape/ZI/Axtell are comparable. **Zero-LLM.**

So: **native = "do the languages compute the same model?"** (answer: yes except DGA). **WASM = "does each
language's guest faithfully drive the LLM seam?"** (answer: yes — every WASM guest, all 4 seams). Both
routes are now built and green (see the readiness table): route 1 (WASM, seam-fidelity) AND route 2
(native, per-language model math), so the paid LLM battery can run on either across all substrates.

## Readiness (live: `substrate_matrix.mjs --seam schelling`, 2026-09-23, zero-spend stub)
| cell | det. | aug. | live augmented smoke |
|------|------|------|----------------------|
| python-native | ✅ | ✅ **real** | `run_inloop.py` — the paid battery to date |
| python-wasm | ✅ | ✅ all seams | **GREEN** (full WASI shim wired) |
| **c-native** | ✅ | ✅ all 4 models | **AUG-GREEN native-LLM** |
| **c-wasm** | ✅ | ✅ all seams | **GREEN** — LLM seam routes (stub) |
| **cpp-native** | ✅ | ✅ all 4 models | **AUG-GREEN native-LLM** |
| **cpp-wasm** | ✅ | ✅ all seams | **GREEN** |
| **rust-native** | ✅ | ✅ all 4 models | **AUG-GREEN native-LLM** |
| **rust-wasm** | ✅ | ✅ all seams | **GREEN** |
| **julia-native** | ✅ | ✅ all 4 models | **AUG-GREEN native-LLM** |
| **julia-wasm** | dga-only build | ✅ all 4 seams | model-agnostic scalar actuator, full N-tick run |
| **endojs-native** | ✅ | ✅ all 4 seams | **AUG-GREEN native-LLM** (JS in-proc, stdio seam) |
| **endojs-wasm** | ✅ | ✅ all seams | **GREEN** |

**Augmented LLM comparison running today: all 12 substrates × all 4 seams, zero-spend.** python-native
(real) + c/cpp/rust/python/endojs-**wasm** (seam-fidelity) + c/cpp/rust/julia-**native** (per-language
model math) + endojs-**native** + julia-**wasm**. Every native port implements the seam for all four
models; ZI's price routes through a `pick_range` (value→index) encoding.

**On julia-wasm breadth (2026-09-23 follow-up):** only the DGA guest is *compiled* to WASM, but that
guest is a **model-agnostic actuator** (dispatches move/bid/ask/die/stay), so the same artifact drives
every seam — the host computes the policy, the guest actuates (`experiments/battery/julia_wasm_host.mjs`),
no rebuild. A full Julia *model* in WASM (vs actuator) stays out of scope: blocked by the Julia
string/resource ABI gap and already covered by julia-native's model-math result. endojs-native's DGA uses
the `sugarscape_exchange` two-good model.

**The two routes show their difference concretely:** the WASM row yields the *identical* metric across
languages (host-side model — e.g. `segregation 0.496`), while the native row shows the *real per-language
model* — **rust-native ≡ julia-native** on schelling (`847` decisions, `0.497→0.927`) and sugarscape
(`pop=331, gini=0.348`); C/C++ differ by their own defaults. Native = the model-math comparison;
WASM = the seam-fidelity comparison. Determinism parity is byte-identical (the augmented seam draws no
RNG and preserves each rule's `len==1` fast path).

## Fail-closed mediation contract (design invariant)
Every LLM decision in the battery routes through a **mediation seam that is TOTAL: it never throws.** On
any guard (global spend cap, per-cell call cap) or failure (network/curl error, non-JSON, API error,
timeout) it records the reason (denial accounting) and returns an empty/no-answer sentinel, which every
driver already treats as "no valid answer → use the rule." The guarantee lives **once, at the seam** — not
scattered across each host's mediation loop — so a driver cannot crash the run by forgetting to catch.
- Python side: `augment.manager.CapabilityManager._ask` (verify-before-trust; revocation → budget →
  caveats → backend; fail-closed; per-kind denial accounting).
- Node side: `experiments/battery/openrouter_backend.mjs` `mediate()` — the single point that wraps every
  chat/jev call; `answer()` is total. Ledger records `deniedKind` (global-cap / per-cell-cap /
  backend-unavailable / error) for observability, so a run that silently degrades to the rule is visible.
- **Regression guard:** `experiments/battery/test_failclosed.mjs` asserts the backend never throws under
  cap AND that every driver (native, julia-wasm, wasm) completes and degrades to the rule with both an
  empty-returning and a (contract-violating) throwing backend. **Any new driver must be added there.**
- Historical note (2026-09-23): the native driver once crashed on a cap-reached throw. The remediation was
  not the local try/catch but making fail-closed an invariant of the backend seam + this conformance test;
  the driver try/catches remain only as defense-in-depth.

## Driver interface (one adapter per driver kind)
A substrate adapter takes `(seam, seed, backend, toolMode, ticks)` and returns a `baseagent-trace/v1`
record + battery metrics (`backendCalls`, `llmAccepted`, `fallbacks`, headline scalar). Kinds:
- `python-inproc` — `run_inloop.py` over `models/*.py` (real augmented; `--stub` for zero-spend).
- `node-wasm-host` — `model-hosts.mjs` instantiates a jco-transpiled guest, injects the backend + toolMode.
- `native-stream` — native binary emitting `baseagent-trace/v1` (deterministic, Route-C).
- `native-augmented-ffi` — **PLANNED**, see below.

## Route-C augmented adapter (native LLM) — BUILT 2026-09-23
Native ports were deterministic-only; the augmented seam is now built and GREEN for **C, C++, Rust, Julia
(all 4 models each) and endojs-native (JS in-proc)**. The contract (see `ports/c/core/ba_augmented.h`):
in `--augmented` mode, at each
discrete decision the binary writes `ASK <n>` to stdout and reads back a strict integer index on stdin,
**failing closed to the rule** on any parse/range/EOF error. Mediation stays host-side (POLA) — the
binary never reaches a provider. PARITY: the rule pick is always drawn first (same RNG stream), so the
augmentation can only *replace* a pick, never perturb the stream; an all-fallback augmented run is
byte-identical to the deterministic run (verified: the `bad` stub drives 640/640 fail-closed and the run
still converges).
- **Seam sites:** the `int_below(len)`/`choice` over the empty-cell candidate list in each port's agent
  `step` — `schelling.c:156` (in `schelling_step`), `schelling.rs` `step`, `schelling.cpp` `step`, `schelling.jl` `step!`.
- **Host driver:** `experiments/battery/native_augmented_host.mjs` spawns the binary with `--augmented`,
  mediates every `ASK` with an injected backend (stub = zero-spend; a real `ModelBackend` for the paid
  battery), and reads the final `END seg0=.. segF=..` line. Registry: `NATIVE_AUGMENTED`.
- **All four models done** per native port (schelling/sugarscape/zi/dga); ZI's price routes through a
  `pick_range` (value→index) helper.
- **endojs-native (schelling)** and **julia-wasm (dga, full N-tick run)** are wired — the matrix is now
  green on every cell for the seams it supports. Follow-up 2026-09-23: ZI END normalizes a non-finite
  mean to 0; `endojs` other seams reuse `augmented.mjs` once their models route through
  `core/augmented.mjs`; extra julia-wasm seams need new scalar guest builds.

## Path to the paid battery (cheapest seam)
1. Pick the **cheapest seam** (schelling — fewest LLM calls/cell, simplest decision).
2. Run the augmented smoke green across the ready substrates (done — all 12 substrates × all 4 seams, zero-spend).
3. Swap the stub for a real `ModelBackend`; run **50 sims/setting** across the ready substrates at a small cap.
4. (Optional, if native-LLM comparison is wanted) build the Route-C FFI adapter first.

## Files
- `experiments/battery/substrates.manifest.json` — the 12-cell matrix (declarative).
- `experiments/battery/substrate_matrix.mjs` — manifest-driven readiness/parity harness (zero-spend).
- `wasm/demo/model-hosts.mjs` — the node host (model policy + mediated LLM seam).
- `wasm/demo/llm-seam-check.mjs` — the original zero-spend WASM seam proof (schelling).
- `viz/docs/cross-port-equivalence-battery.md` — the native deterministic cross-language results.
