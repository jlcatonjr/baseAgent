# Report — Execution modes in the baseAgent viewer: native · live · wasm

> **Update (native-live).** The former **trace** tier is now **native**: the native implementations
> (Python / C / C++ / Rust / Julia) run **LIVE** as real OS processes via a local backend
> (`viz/live-server.mjs`) instead of replaying pre-recorded traces, so per-implementation **speed**
> can be compared. All three tiers now run the model live; they differ by confinement layer —
> **native** = Layer C (unsandboxed OS process, "insecure"), **live** = Layer A (SES, in-browser),
> **wasm** = Layer B (wasm sandbox, in-browser). Each native binary/script gains a `--stream` mode
> that emits one NDJSON frame per tick (`baseagent-stream/v1`) tagged with its own compute time
> (`dt_us` → the viewer's ticks/sec readout); the backend relays these over Server-Sent Events, and
> the viewer's `liveNativeEngine` renders them at the process's native pace. To use it:
> `node viz/live-server.mjs`, then open `http://localhost:8777/viz/`. Sections below still describe the
> layered model; read "trace" as the frozen-replay ancestor of today's live "native" tier.

**Purpose.** Organize the three ways the baseAgent viewer (`viz/index.html`) can drive a model —
**native** (was trace), **live**, and **wasm** — and the effect of any *combination* of them, worked
**from the core outward**. This report is both (a) the accuracy-audited explanation and (b) the design spec and
copy source for the "Execution modes" tab. Every claim is grounded in the actual engine code in
`viz/index.html` and the framework's confinement vocabulary (`Projects/CapabilityArchitecture/03`,
`08`; `ports/README.md`).

---

## 1. What the three modes ARE (grounded in the code)

The viewer's `MATRIX[model][language]` resolves each model/language pair to one **engine**, and every
engine is exactly one of these three kinds:

| Mode | Engine in `viz/index.html` | One-sentence identity |
|---|---|---|
| **trace** | `traceReplayEngine(...)` | Replays a **pre-recorded** `baseagent-trace/v1` document — the model already ran offline as a **native process** (Python / C / C++ / Rust / Julia); the viewer only reads back its frames / series / events. **No model compute happens in the browser.** |
| **live** | `schellingEngine` / `sugarscapeEngine` / `ziEngine` / `axtellEngine` / `dgaEngine` (Endo.js) | The model computes each `step()` **now, in the browser's own JS engine, in JavaScript**, under SES `lockdown()`/`harden()` — the **Layer-A managed-object-capability runtime boundary**. Parameters can change live. Distinct from the `endojs-wasm` column below, which runs the same guest JS *inside* a wasm-hosted engine. |
| **wasm** | `wasmEngine(...)` / `juliaWasmEngine(...)` over `createWorld(...)` | The agent's `step()` decision runs **now, inside an operator-built, jco-transpiled `augmented-agent` wasm COMPONENT** — a **C, C++, Rust, Endo.js (JS-in-wasm), or Julia (scalar-ABI)** guest — in the **Layer-B wasm sandbox**, while a JS host owns the model policy and **mediates every capability call**. One mode, several substrates (AOT-compiled vs JS-interpreted-in-wasm vs scalar-ABI component with a WasmGC fallback). Requires the built `.wasm` artifacts. |

These are not arbitrary categories — they are the three engine constructors that exist in the app.
"trace" is *replay of a past run*; "live" and "wasm" are *live computation*, differing in **where the
code runs and what confines it**.

---

## 2. The layered model — from the CORE outward

Everything the three modes share or differ on sits on one stack. Reading it **core → outward** is the
right way to explain any single mode or any combination, because the inner layers are where they are
the SAME and the outer layers are where they diverge.

### L0 — Core: the model (IDENTICAL across all three modes)
The language-neutral base agent — a plain object with `step()` and its POLA capability endowment,
specified once in `wit/baseagent-abm.wit` (the `plain-agent` / `augmented-agent` worlds). Schelling's
rule, Sugarscape's metabolism, ZI's budget constraint, Axtell's best-response — **the model semantics
are the same whether they were executed as a native trace, run live in JS, or run in a wasm
component.** This identity is the whole point of the framework: *one model, many executions.* At L0
the three modes are indistinguishable.

### L1 — Execution: who runs `step()`, where, and when
This is the first layer where they differ.
- **trace:** `step()` **already ran**, elsewhere, in a native process, at record time. The viewer runs
  *nothing* — it advances a cursor over recorded frames.
- **live:** `step()` runs **now**, in the browser's own JS engine, one activation at a time (through the
  Endo.js/SES realm) — distinct from the `endojs-wasm` column, which runs the same guest JS *inside* a
  wasm-hosted engine.
- **wasm:** `step()`'s **decision** runs **now**, inside the jco-transpiled component — **as compiled
  WebAssembly for the AOT C/C++/Rust guests; for the Endo.js column the guest JS is *interpreted* inside
  a wasm-compiled JS engine (StarlingMonkey)**, and the Julia column is a scalar-ABI component (or its
  Route-J1b WasmGC fallback). The surrounding model policy (grid, market, params) runs in the JS host
  that drives it.

### L2 — Confinement / trust: what stops the agent from reaching past its endowment
This is the layer that most distinguishes **live** from **wasm**, and that **trace** relocates in time.
- **trace:** **no view-time boundary** — nothing is confined while you watch, because nothing is
  computing. The confinement that mattered was the **native language's trust model at record time**
  (Route-C: discipline + the OS / compiler, per that port's honest ceiling). A trace is *data*; it
  carries no live authority.
- **live:** **Layer A — SES.** `lockdown()` freezes the realm's intrinsics and `harden()` makes each
  capability a transitively-frozen, tamper-proof ocap. A genuine in-process **runtime** boundary (the
  header's "SES: active" badge). Strongest in-process ocap discipline; still one process, one language.
- **wasm:** **Layer B — the wasm sandbox.** The guest can never *reference* the model backend — it is
  in no import — so mediation holds for every column. But the stronger claim "the import surface itself
  closes **all** egress" is true **only for the C/C++ components** (they import no `wasi:*`). Per
  `wasm/boundary-evidence.md`'s import-surface table, **Rust** additionally imports
  `wasi:filesystem/*`, `wasi:io`, `wasi:cli/*`, `wasi:clocks`, and **Endo.js (JS-in-wasm)** imports
  those **plus `wasi:http/outgoing-handler` (network!)** and `wasi:random`. For Rust and Endo.js the
  egress is closed **in-session only because the host wires inert/throwing WASI stubs** (`wasi-stub.mjs`),
  or, in production, an **operator WASI policy (Layer C)** — *not* by the import surface. Use the C
  component for a clean import-surface boundary claim; state the WASI contingency for the others.
  **Runtime caveat:** the in-session gate is **node/V8** (the component runs as jco-transpiled JS over a
  core-wasm module; the **browser render is operator-run**), so what is demonstrated in-session is
  **behaviour-validated** confinement (the guest reaches the world only through the host-wired imports),
  and the engine-enforced part is the **core module's linear-memory boundary**. The **structural**
  component-boundary unforgeability that makes Layer B "Route-W proper" is **shown under wasmtime 48 for
  the real C component** (`wasm/boundary-evidence.md`); the other columns (C++/Rust/Endo.js/Julia)
  **inherit that ceiling but have not themselves been run under wasmtime**. Language-agnostic on the
  guest side either way.
- **wasm — the Julia and Endo.js substrates (honest differences within the one mode):** the
  **julia-wasm** column is a genuine Layer-B component (Route W, `wasm/julia/FEASIBILITY.md` §7) with one
  honest difference — its WIT world is **scalar-decomposed** (opcode + int args as `s32`, prices as
  `f64`) where C/C++/Rust use the **string/resource** world; hand-rolling the string/resource Canonical
  ABI in Julia is the remaining gap, and it **executes in Node** (§7.3), never wasmtime. **Fallback:** if
  only the Route-J1b **WasmGC** guest is built, julia-wasm degrades to it — a WasmGC guest under a
  **trusted JS host** (sandbox + host shim), *not* the WIT-component/wasmtime tier. The **endojs-wasm**
  column uses the **full string/resource ABI** like C/C++/Rust, but the guest is **JS interpreted by a
  wasm-compiled engine** (interpret-in-wasm, not compiled-to-wasm); it was rebuilt + **node-validated
  2026-09-08** (browser render operator-run), and the SES-in-wasm **§F3** question (running the
  deny-probe *inside* the component) remains open.

### L3 — Data contract: `baseagent-trace/v1` (the shared outer layer)
All three meet at one data schema (`viz/trace-schema.md`).
- **live** and **wasm** **RECORD** into it as they run (the viewer's `record()` accumulates frames /
  series / events; "download trace" emits a `baseagent-trace/v1` file).
- **trace** **REPLAYS** from it.
- Because the schema is the same, **the one D3 template renders all three identically** — and a live
  run and a recorded trace of the *same* L0 model are directly comparable. **`trace` = any run frozen
  into the shared schema.** Two facts to keep distinct: (a) the trace *fixtures the viewer ships*
  (`viz/samples/<lang>-<model>.trace.json`) are frozen **native** runs (Python/C/C++/Rust/Julia), not
  recordings of the in-browser live/wasm engines; (b) the recording *mechanism* is nonetheless general
  — a live or wasm run can be **downloaded as a `baseagent-trace/v1` file** (`record()` →
  `downloadTrace`) and then replayed by the trace engine. So `(live | wasm) → trace` is a real path;
  the shipped traces just happen to be native. This is the compositional hinge between the modes.

### L4 — Interaction / what you see
- **trace:** deterministic **playback** — scrub, replay; exactly reproducible; you inspect *what
  happened*, computed elsewhere, at the fidelity the trace captured.
- **live:** **interactive** — change a parameter (e.g. Schelling tolerance) and watch the trajectory
  respond; you can then download the trace you just generated.
- **wasm:** **interactive + sandboxed** — the live Route-W demonstration: real computation whose agent
  logic reaches the world only through the host-mediated capability imports (behaviour-validated under
  node/V8 in-session — browser render operator-run; the structural component-boundary guarantee is
  shown under wasmtime for the C component and inherited-as-ceiling by the others); needs the built
  artifacts to instantiate.

---

## 3. Mode × layer matrix (the tab's data model)

For each layer, the cell states how that mode behaves. The tab renders the selected mode column(s)
top-to-bottom (L0→L4).

| Layer (core→out) | trace | live | wasm |
|---|---|---|---|
| **L0 Core** (the model) | identical | identical | identical |
| **L1 Execution** | already ran (native, offline) | runs now, in JS (V8/SES) | runs now, in a wasm component (AOT WebAssembly for C/C++/Rust; JS *interpreted* in-wasm for Endo.js; scalar-ABI/WasmGC for Julia) |
| **L2 Confinement** | none at view; native Route-C at record | Layer A (SES `harden`/`lockdown`; degrades to discipline-only if SES fails to lock) | Layer B (mediated imports — backend unreachable for all; import surface closes egress for C/C++ only, Rust/Endo.js WASI closed by host stub / Layer C; **behaviour-validated under node/V8**, browser operator-run; structural boundary shown under wasmtime for the C component, inherited by the rest) |
| **L3 Data** | *replays* `baseagent-trace/v1` (shipped fixtures are native runs) | *records* `baseagent-trace/v1` (downloadable) | *records* `baseagent-trace/v1` (downloadable) |
| **L4 Interaction** | playback (reproducible) | interactive (live params) | interactive + sandboxed (behaviour-validated under node/V8; structural boundary under wasmtime for the C component) |

---

## 4. Combinations — what selecting more than one reveals (core → outward)

The user can select **one, or any combination**, of the three. There are seven non-empty selections.
A combination is not "run all engines at once"; it is a **comparison across the layers**, and the
teaching in each case is read from the core outward. Three composition rules do the work:

1. **The core is shared (L0).** Any combination starts here: *the model is the same.* Everything a
   combination surfaces is a difference at L1 and beyond — never at the core.
2. **trace is the DATA layer that composes with live/wasm (L3).** trace is orthogonal to live/wasm:
   live and wasm *produce* traces; trace *consumes* them. Selecting trace **with** live or wasm is the
   record↔replay relationship, not a rival execution.
3. **live vs wasm differ only at L1–L2.** Both compute live; they diverge in *where* the code runs and
   *which confinement layer* holds it (A vs B).

Per selection, worked core-outward:

- **trace only** — One model, executed *elsewhere*, watched as data. Core identical; nothing computes
  here (L1); no view-time boundary (L2); pure replay of the shared schema (L3–L4). Use it to compare
  languages: a Python trace and a Rust trace of the same model render in the same panel because L0 and
  L3 are shared.
- **live only** — One model, executing *here* in JS, inside the SES Layer-A boundary. Core identical;
  compute is now (L1); confinement is a real runtime boundary (L2); it records a trace as it goes
  (L3); you can steer it (L4).
- **wasm only** — One model, executing *here* with the agent decision in a Layer-B wasm component.
  Same live compute as "live," but the confinement is the wasm-sandbox boundary (L2 — behaviour-
  validated under node/V8 in-session, browser render operator-run; structural boundary shown under
  wasmtime for the C component, inherited-as-ceiling by the rest), and it needs the built artifacts
  (L1). One mode, several substrates: AOT C/C++/Rust, the **Endo.js JS-in-wasm** component (full
  string/resource ABI; guest JS interpreted by a wasm-compiled engine; imports WASI incl. network,
  closed by host stub / Layer C), and the **Julia scalar-ABI** component (falling back to a Route-J1b
  WasmGC guest if only that is built). The framework's Route-W demonstration.
- **trace + live** — The record↔replay pair: the *same* L0 model, once frozen from an offline native
  run and once running live in JS. Everything inner (L0) is identical; only L1 (past-native vs
  now-JS) and L2 (record-time Route-C vs live Layer-A) differ; L3 is literally the bridge (the live
  run can emit exactly the kind of trace the other replays).
- **trace + wasm** — Same pairing, with the live side confined by Layer B instead of Layer A: a
  recorded native run vs a live *sandboxed-component* run of one core model (any wasm substrate — an
  AOT C/C++/Rust component, the Endo.js JS-in-wasm component, or the Julia scalar-ABI component / its
  Route-J1b WasmGC fallback).
- **live + wasm** — The purest confinement comparison: identical live compute of one core model, held
  by **Layer A (SES, in-process)** vs **Layer B (the wasm sandbox — structural under wasmtime,
  behaviour-validated here)**. L0/L1 are essentially the same (compute now); the entire lesson is at L2
  — two different, real boundaries around the same behavior.
- **trace + live + wasm** — The full picture: **one core model (L0), three executions (L1), placed on
  the confinement spectrum from data-only → Layer A → Layer B (L2), all meeting at one data contract
  (L3)**. This is the framework's thesis in one screen — portability and confinement are properties of
  the *boundary and the data schema*, not of any one language or run.

---

## 5. Tab specification (what the implementation must build)

A new **"Execution modes"** tab, additive to the existing viewer.

**UI.**
- A **tab bar** at the top with two tabs: **Viewer** (the current canvas/charts, unchanged) and
  **Execution modes** (new). Switching tabs shows/hides the two panels; the viewer keeps its state.
- In the new panel:
  1. **Three toggle chips** — `trace` · `live` · `wasm` — each independently on/off (checkboxes or
     toggle buttons). Any of the 7 non-empty selections is allowed; the all-off state prompts "select
     at least one."
  2. A **core→outward explanation** that updates on every toggle change. It renders the five layers in
     order **L0 → L4**; for each layer it shows the layer's name + what-it-is, then a row per selected
     mode with that mode's cell text (§3), so the reader literally walks from the core outward.
  3. A **synthesis line** for the current combination, taken from §4 (the per-selection paragraph).
  4. A compact **mode × layer matrix** (the §3 table) with the selected mode column(s) highlighted, so
     the comparison is visible at a glance.

**Rendering algorithm (compositional, so all 7 combinations are coherent by construction).**
```
modes  = selected of [trace, live, wasm]           // order fixed: trace, live, wasm
for layer in [L0, L1, L2, L3, L4]:                 // CORE first, then outward
    print layer.title + layer.whatItIs
    for m in modes: print "  " + m + ": " + CELL[layer][m]
print synthesis(modes)                              // from §4
render matrix, highlighting the columns in `modes`
```
`CELL[layer][mode]` is exactly the §3 matrix; `synthesis(modes)` is the matching §4 bullet.

**Copy source.** All strings come verbatim (or tightly paraphrased) from §2/§3/§4 of this report, so
the tab and the report cannot drift. No engine, schema, or Phase-0 change — the tab is UI + copy only.
*(Re-synced 2026-09-08 for the Endo.js JS-in-wasm and Julia scalar-ABI wasm columns — §2/§3/§4 above
and the honesty constraints below now match the tab's CELL/SYNTH.)*

**Honesty constraints (must hold in the copy).**
- trace ⇒ "no model compute in the browser"; its boundary was the **native Route-C** at record time,
  not a view-time boundary.
- wasm ⇒ needs the **built artifacts**; its confinement is **Layer B** — mediated capability imports,
  **behaviour-validated under node/V8 in-session (browser render operator-run)**, with the structural
  component-boundary guarantee **shown under wasmtime 48 for the C component** and inherited-as-ceiling
  by the others (not itself run under wasmtime). Not SES. The **import surface** closes egress only for
  C/C++; Rust and endojs-wasm import WASI (endojs even `wasi:http` — network), closed by host inert
  stubs / operator WASI policy (Layer C), per `wasm/boundary-evidence.md`.
- endojs-wasm ⇒ **JS-in-wasm**: the guest JS is *interpreted* by a wasm-compiled StarlingMonkey engine
  (not compiled-to-wasm like the AOT columns), over the same string/resource WIT world; node-validated
  2026-09-08, browser render operator-run; the SES-in-wasm **§F3** question (deny-probe *inside* the
  component) is still open — do not claim `lockdown()`/`harden()` guarantees hold inside StarlingMonkey.
- julia-wasm ⇒ a genuine Route-W Layer-B component whose honest gap is a **scalar** (not string/resource)
  Canonical ABI; **degrades to a Route-J1b WasmGC guest** (sandbox + host shim, *not* the
  WIT-component/wasmtime tier) if only that is built; executes in Node, never wasmtime.
- live ⇒ **Layer A** SES; degrades to discipline-only if SES fails to lock (as the header badge says).
  §F3 taints only endojs-*wasm* (SES inside StarlingMonkey), not this pure-JS live path.
- The three share **L0 (core)** and **L3 (the data contract)** — state that explicitly; it is the
  reason combinations are meaningful.
