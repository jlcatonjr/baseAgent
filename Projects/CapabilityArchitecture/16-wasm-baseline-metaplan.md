# 16 — WASM-Baseline Metaplan: Route-W as the framework's default confinement path

**Makes WebAssembly the *baseline* confinement route for baseAgent's augmented (LLM) tier, and
demotes Route-C (native + OS sandbox) to a fallback earned only after the Rust and C Route-W
baselines are rigorously developed (operator directive 2026-08-28). Coordinates three Route-W
integration plans — Rust, Endo.js, C/C++ — plus the shared host + conformance harness they all bind.**

- **Component:** Capability Architecture / `16-wasm-baseline-metaplan.md`
- **Date:** 2026-08-28
- **Parents:** `15-development-metaplan.md` (Track C augmented tier, Track E ports), `08` (Route-W vs
  Route-C), `04`/`05` (WIT + Component Model), `01` (augmentation seam).
- **Status:** DEVELOPMENT METAPLAN. **Route-W baseline VALIDATED (2026-08-28).** Phase 0 (contract
  freeze) done; Phase 1 guests built; **Rust and C are green end-to-end** on the operator's toolchain
  — build → `wasm-tools validate` (world-binding) → live conformance on the real component (calls the
  4 caps via the Canonical ABI, `ask()` mediated, backend unreachable). Evidence:
  `development/G-validation-evidence.md`. Per the operator directive, **Route-C is now unblocked as a
  future option**, earned by these baselines. **§F3 AFFIRMED — SES-in-wasm works:** the SES-hardened
  Endo.js agent componentizes into a StarlingMonkey wasm component, world-binding-validates, and runs
  live (mediated, confined); `lockdown()` runs inside Wizer without trapping. So **all three canonical
  augmented-agent components — C, Rust, Endo.js/SES — are validated** (fixes: versioned import
  specifier + lazy guest construction; `development/G-validation-evidence.md`). **CAPSTONE (2026-08-28):**
  `wasm/demo/schelling-wasm.mjs` drives the real C **and** Rust augmented-agent components as a full
  Schelling model — 720 agents, each decision executed by the confined wasm component, every `ask`
  mediated by the host, reproducing segregation (C 0.50→0.86, Rust 0.50→0.92) and emitting a
  `baseagent-trace/v1` the D3 viewer renders. The wasm *build* steps remain operator-run; the C
  component was additionally built + validated + run in-session, and both components run the capstone
  in-session.

---

## 0. The toolchain reality (drives every "in-session vs operator" split) — audit-corrected

Probed in-session 2026-08-28. **Every WASM *builder* is absent** — no `rustc`/`cargo`/
`cargo-component`, no clang `wasm32` target, no `wasm-tools`/`wasmtime`/`wit-bindgen`/`jco`. `node`
has a WASM runtime, **but a critical correction (audit B1): `node`/V8 runs *core* wasm modules only —
it has NO Component Model support**, so a `*.component.wasm` cannot be loaded directly; it must first
be `jco transpile`-d to a JS+core-wasm bundle, and `jco` is absent. This forces a **two-level
validation model** — the spine of the plan:

- **BUILD** (source → wasm): **operator-OOB** (no builders). Each plan ships a turnkey runbook.
- **Level-1 node gate — CORE module, real in-session gate.** The guest is *also* buildable as a
  **core** wasm module (imports = plain functions). The operator builds that core `.wasm`; `node`
  instantiates it in-session, the JS host satisfies its imports, and the harness asserts the runtime
  **behaviour**: imports are called, and the guest **cannot reach the backend or any un-imported
  memory/authority** (the confinement boundary). This is a genuine in-session gate on an
  operator-produced core module.
- **Level-2 component conformance — Component Model + WIT, operator-OOB build, node-runnable *after
  transpile*.** The operator builds the `.component.wasm`, runs `wasm-tools validate` (which is what
  actually checks **world-binding** — NOT node, audit O3) and `jco transpile` → a JS bundle; `node`
  then runs that bundle through the *same* harness for runtime behaviour. World-binding is a
  build-time check; `node` validates behaviour, never world-binding.
- **AUTHOR / STATIC-CHECK** (WIT well-formedness, guest/host source, the harness against a mock core
  module): **validatable now**.

So "implementation" = author the integration + the shared host + harness + runbooks, validate
everything short of the build, and leave **two operator gates**: the Level-1 core-module node gate
(real confinement behaviour) and the Level-2 component conformance (world-binding via `wasm-tools`,
behaviour via `node` on the transpiled bundle).

## 1. The convergence this metaplan exploits

Route-W unifies two things we already built:

- **The WIT spine** (`wit/baseagent-abm.wit`, `world augmented-agent`) becomes *real* Canonical-ABI
  bindings — the guest's capabilities are the component's **imports**, wired at link time before the
  guest constructor runs. **Audit B4 correction:** as written the imported interfaces declare
  resource *types* + methods but no way to *acquire* a handle — a Phase-0 blocker. The freeze MUST
  add, per capability, a host-provided accessor (e.g. `locale: interface { resource view {…};
  get-view: func() -> view; }`, and likewise `get-stream`/`get-handle`/`get-model`), so the host
  mints each agent's scoped handle. Without this no guest instantiates.
- **A single host, authored in the host language (JS for the node harness), provides ALL FOUR
  imports** — `locale` (from the model's grid), `rng` (a seeded stream), `market` (the order book),
  and `model-access`. **Audit B3/B5 correction:** `augment/manager.py` covers only `model-access` and
  is Python ("not a runtime boundary" by its own ceiling), so it is the **mediation SEMANTICS spec**,
  not the literal host. The Phase-0 host is a JS re-implementation of that mediation plus the three
  non-adversarial providers. The wasm boundary is what makes the mediation *unforgeable*: the backend
  is simply not in the guest's world. **This confinement is verify-before-trust, PROVEN by the
  harness's denial tests — not asserted "by construction"** (audit O1; docs 05 §F5 / 08 §7).

**One host + one conformance harness serve all three languages** — a Rust, C, or Endo.js guest that
binds `world augmented-agent` is instantiated and exercised by the *same* host. That shared artifact
is **owned by Phase 0 (main)**, and all three language plans *consume* it (audit B2 — not
W-rust-produced); the three language plans are its spokes.

## 2. Strategic ordering (operator directive)

> WASM is the baseline. Route-C (native + OS sandbox) is developed **only after** Rust **and** C have
> rigorous Route-W baselines. Until then, Route-C stays a documented design, not a build.

Consequences:
1. **Rust Route-W first** (plan `W-rust`) — best tooling (`cargo-component`, `wit-bindgen`), and
   ownership (compile-time POLA) + the wasm sandbox (runtime isolation) is belt-and-suspenders. Rust
   is the reference that proves the host + harness before the weaker-enforcement languages arrive.
2. **C/C++ Route-W** (plan `W-ccpp`) — `wasi-sdk` build; the payoff is that the wasm sandbox
   **contains C/C++ memory-unsafety** (a buffer overflow cannot escape linear memory), turning the
   framework's weakest-enforcement languages into confined components with no language change.
3. **Endo.js componentization** (plan `W-endojs`) — package the SES-hardened agent as a wasm
   component (`componentize-js`/StarlingMonkey) and **validate the open SES-on-a-wasm-runtime
   question** (doc 05 §F3, currently UNVERIFIED). This is validation-of-an-anchor, run in parallel.

Route-C work does **not** appear in this metaplan; it is explicitly deferred behind Rust+C Route-W.

## 3. Dependency graph

```
Phase 0 — CONTRACT FREEZE + SHARED BUILD (main-owned, blocking):
   (a) the augmented-agent WIT world WITH resource accessors (B4 fix)
   (b) the JS host providing ALL FOUR imports (locale/rng/market/model-access; B3/B5)
   (c) the node conformance harness (Level-1 core-module gate; Level-2 transpiled-bundle gate)
   (d) the wasm-artifacts/ drop-zone layout + naming
                    │  (produced ONCE by main; all three guests consume it — B2)
        ┌───────────┼───────────────────────────┐
        ▼           ▼                           ▼
   W-rust       W-ccpp                      W-endojs
 (reference    (wasm CANNOT-ESCAPE          (validate SES-in-wasm;
  exerciser,    linear memory — O2)         parallel, anchor check)
  runs first)
        └───────────┴───────────────────────────┘
                    ▼
      Phase 2 — CROSS-LANGUAGE CONFORMANCE: the one Phase-0 host runs all produced guests through the
      one harness; asserts each binds the same world (build-time via wasm-tools) + exhibits the same
      confinement denials (node behaviour). Proves neutrality.
```

- **Phase 0 is blocking and MAIN-OWNED** — main produces the frozen WIT-with-accessors, the JS host,
  and the harness; the three implementers *ratify* the contract, then *consume* it. This removes the
  three-way host-ownership contradiction (audit B2): no language plan produces the host.
- **W-rust is the reference EXERCISER** — first to run a real guest against the Phase-0 host+harness,
  surfacing contract bugs early; it does not *own* or *publish* the host.
- **All three are parallel consumers of Phase 0** — no guest-to-guest dependency edge.
- **Phase 2 is the neutrality proof** — the payoff of a shared, main-owned host.

## 4. The three component plans (this metaplan's children)

- `development/W-rust-route-w.plan.md` — Rust augmented-agent as a wasm component (reference spoke).
- `development/W-ccpp-route-w.plan.md` — C/C++ augmented-agent as a wasm component (wasi-sdk).
- `development/W-endojs-componentize.plan.md` — Endo.js/SES componentization + SES-in-wasm validation.
- **Shared (Phase 0), MAIN-owned, not a language plan:** `wasm/` — (a) the frozen augmented-agent
  world WITH resource accessors (`wasm/wit/`), (b) the **JS host** providing all four imports
  (`wasm/host/` — `model-access` mediation re-implemented from `augment/manager.py` semantics, plus
  grid/rng/market providers), (c) the **node conformance harness** (`wasm/harness/` — Level-1
  core-module gate + Level-2 transpiled-bundle gate), (d) `wasm-artifacts/` drop-zone + naming. The
  three language plans consume all of this; none produces it.

## 5. Parallel-agent allocation (execution model)

- **Phase 0** is done first and once by `main`: freeze the WIT world **with resource accessors**,
  author the **JS host** (all four imports) and the **node harness**, and ratify with the three
  implementers. No guest work until `wasm/wit/`, `wasm/host/`, `wasm/harness/` exist and the three
  implementers have signed off on the import signatures.
- **Phase 1** allocates the three plans to three implementation agents **in parallel**, each in its
  own guest area (`wasm/rust/`, `wasm/ccpp/`, `wasm/endojs/`), all *consuming* the Phase-0
  `wasm/host/` + `wasm/harness/`. No guest produces the host; no guest-to-guest dependency.
- **Coordination protocol:** implementers `SendMessage` `main` (the Phase-0 owner) + each other on any
  contract-affecting discovery (a WIT shape that doesn't lower cleanly in their language, a
  host-import mismatch). Because the host + harness are main-owned shared artifacts, **a change to
  either is a Phase-0 change ratified by main**, not a fork. W-rust runs first and reports contract
  bugs; W-ccpp/W-endojs bind the same host and report divergences.
- **Per-plan gate:** each plan's step 0 checks the Phase-0 artifacts exist + signatures are ratified,
  and STOPS if not.

## 6. Program-level success criteria

1. Three guests (Rust, C/C++, Endo.js) each bind `world augmented-agent` from the *one* frozen
   WIT-with-accessors, authored + build-runbooked; the **operator builds** them (core module +
   component).
2. **One Phase-0 JS host** satisfies **all four** imports (locale/rng/market/model-access) for all
   three guests, mediating `ask-the-model` per `augment/manager.py` semantics.
3. Validation is **two-level** (audit B1/O3): **Level-1** — `node` runs each operator-built **core
   module** in-session and the harness asserts its capability calls route through the host and it
   **cannot** reach the backend or un-imported authority (confinement *behaviour*, proven not
   asserted). **Level-2** — **world-binding** is checked at build time by `wasm-tools validate`, and
   `node` runs the `jco`-transpiled component bundle through the same harness. `node` never validates
   world-binding or a raw `.component.wasm`.
4. Endo.js's SES-in-wasm question is **answered** (verified or refuted with a captured transcript).
5. Route-C remains unbuilt and explicitly deferred.
6. **(Scope extension, operator directive 2026-09-06.)** A **fourth guest, Python** (`wasm/python/`,
   `componentize-py`), binds the same frozen `world augmented-agent`. Unlike criterion 1's three, it
   was **built AND validated in a baseAgent session**: G0 componentize-py binds the frozen *resource*
   imports, G1 componentizes, G2 `wasm-tools validate` passes, G3 Level-2 shows live/mediated/confined
   (4/4). It edits **no** guest-facing Phase-0 contract (`wit/`, `wasm/host/`). The one wrinkle —
   componentize-py embeds CPython (full WASI 0.2.x surface, sockets/filesystem included), which the
   original WASI-light harness stub could not host — was **resolved by a main-ratified Phase-0
   upgrade** (Option A, 2026-09-06, plan `phase0-harness-engine-guest-upgrade`): the shared
   `harness/run-component.mjs` now detects a guest's WASI surface and feeds an engine guest real
   `preview2-shim` WASI (authority-stripped: no preopens, network denied), while light guests keep the
   unchanged no-op stub. Python is therefore graded by the **same shared rig, host classes, and four
   assertions** as Rust/C/Endo.js — no per-guest runner. (The WASI *backend* differs by guest, as it
   must; the harness prints which it used. The shared thing is the grading rig + confinement contract,
   not the WASI shim.)

## 7. Honest ceilings
- **The wasm build was operator-OOB for the original three guests (Rust/C/Endo.js)** — no builders in
  their authoring sessions. Every "it compiles / it runs" claim for those `.wasm` is the operator's,
  on the shipped runbook; in-session those sessions validated source + WIT + the harness (against a
  mock) + any artifact the operator dropped in. **Exception (criterion 6, 2026-09-06):** the Python
  guest *was* built and validated in a baseAgent session on the real `.wasm` (G0–G3), so its
  "compiles / runs / is confined" claim is in-session evidence, not deferred. Its Level-2 run is on
  the **shared** `harness/run-component.mjs`, which was upgraded (main-ratified, 2026-09-06) to feed
  engine guests real (authority-stripped) `preview2-shim` WASI — so no guest-local runner and no
  provisional caveat; it is graded by the same rig + confinement contract as the other guests.
- **SES-in-wasm (StarlingMonkey/componentize-js) is UNVERIFIED** (doc 05 §F3) — W-endojs may *refute*
  it; that is a valid, valuable outcome, not a failure.
- **Route-C forgeability / memory-unsafety** arguments are why we prefer Route-W; they are not
  discharged here, they are *avoided* by choosing the wasm boundary.

## 8. References
Internal: `01`, `04`, `05`, `08`, `09`, `15`, `augment/`, `wit/baseagent-abm.wit`,
`docs/operator-oob-runbook.md`. Bibliography: `references/bibliography.bib`.
