# SES-lockdown-in-a-component prototype

**What it is designed to settle (when an operator runs it — nothing has run yet):** whether SES
`lockdown()` / `harden()` actually run **inside** a `componentize-js` (StarlingMonkey) WebAssembly
component. This is `05-ses-wasm-composition-investigation.md` **§4 prototype target 1**, intended to
produce evidence for **F2 (PARTIAL — lockdown taming StarlingMonkey's added host builtins)** and
**F3 / UNVERIFIED-1 (StarlingMonkey/componentize-js runtime `eval` stance)**.

> **Honest scope of the two routes (adversarial review, 2026-08-27).** Route A exercises the
> **eval-available** branch. Route B **does not truly exercise the no-eval path**: the flags it uses
> (`--disable http,random,clocks,stdio`) remove host *features*, not `eval` (componentize-js's actual
> eval toggle is version-specific and not confirmed here). A *faithful* no-eval test would bundle any
> evaluated submodule ahead-of-time via `@endo/bundle-source` → `__syncModuleFunctor__` so no runtime
> `eval` is called — this harness **sketches** that route but does not fully wire it. So this
> prototype can settle: (i) do `lockdown()`/`harden()` run and freeze intrinsics in-component, and
> (ii) the eval-*available* branch. The eval-*forbidden* precompiled route remains a **further
> operator step**, not settled here.

## Scope / guardrail

This is a **concept probe of a MECHANISM**, not a language and not a baseAgent reference
implementation (guardrail HARD STOP). The JS module is a throwaway ~60-line program whose only job
is to call `lockdown()`, `harden()` a sample object, and probe a `Compartment`, then report a
single boolean so the SES-in-component behavior is *observable*. The WIT world (`run: func() ->
bool`, `@0.0.1`) is an **illustrative sketch**, not a committed contract.

## Why this is run OPERATOR OUT-OF-BAND (not by the agent session)

macOS Seatbelt operating-team confinement is LIVE in the agent session
(`docs/runbooks/os-enforced-confinement-macos.md`), so installing `node`/`npm`/`jco`/
`componentize-js` (out-of-root writes to `$HOME`) is **kernel-denied in-session**. The prototype is
*permitted* by the guardrail but *tooling-blocked* in-session → the **operator runs it in an
unconfined scratch env** and drops the transcript into `tmp/prototypes/`.

## Prerequisites (unconfined shell)

- `node` + `npm` — https://nodejs.org
- `jco` — `npm i -g @bytecodealliance/jco` (bundles `componentize-js`; provides `jco componentize` and `jco run`)
- optional alternative host: `wasmtime` — https://wasmtime.dev
- the `ses` npm package is installed locally by `run.sh` (`npm install`) and bundled INTO the component

## Run

```bash
./run.sh | tee ../../../tmp/prototypes/ses-lockdown-component.$(date -u +%Y%m%dT%H%M%SZ).txt
```

## The two packaging routes (both documented; `run.sh` exercises both)

SES separates *hardening* from *code loading*. `lockdown()` and `harden()` **do not require runtime
`eval`** — only `Compartment.prototype.evaluate` does. That split is what makes SES-in-a-component
feasible **whether or not** the packaged engine permits eval (05 §F3).

- **Route A — EVAL path (default `componentize-js`).** The JS source runs as-is on StarlingMonkey.
  - If StarlingMonkey/componentize-js permits runtime eval → the `Compartment.evaluate('1+1')`
    probe prints `works: true`. SES is viable **and** you may use `Compartment.evaluate` directly.
  - If it forbids eval → the Compartment probe prints `unavailable`, but `lockdown()`/`harden()`
    **still succeed**. That is the signal to load submodules via Route B, not a failure.
- **Route B — NO-EVAL precompiled path (05 §F3).** SES runs eval-restricted engines via
  `__syncModuleFunctor__`, "used instead of the evaluation of the `__syncModuleProgram__` string
  ... in environments where eval is not available" (`Ses`, VERIFIED). Concretely: any submodule the
  Compartment would evaluate is bundled **ahead of time** (`@endo/bundle-source` / `importBundle`)
  so no runtime `eval` is ever called. `lockdown()`/`harden()` are byte-identical on this route;
  only *how additional code is loaded* changes. **Caveat:** `run.sh`'s Route B packages the module
  with some host *features* disabled — it does **not** actually turn `eval` off (see the honest-scope
  note above), so it does not exercise the AOT-bundled functor path. Treating Route B as a real
  no-eval test requires wiring `@endo/bundle-source` first — a further operator step, not done here.

**Why document both:** the operator's original worry was "the wasm runtime may forbid `eval`, so
Compartment breaks." The answer (05 §F3) is that this concern is **real but not a blocker** — Route
B exists. This prototype makes the actual eval stance observable (Route A's probe) *and*
demonstrates the fallback (Route B), so the [UNVERIFIED-1] eval-stance residual is settled either
way.

## Expected result (PASS)

Verdict line (Route A, eval available example):

```
[ses-lockdown] lockdown() returned normally
[ses-lockdown] intrinsics frozen (Object/Object.proto/Function.proto/Array.proto): true
[ses-lockdown] harden() froze sample transitively: true | tamper rejected: true
[ses-lockdown] Compartment.evaluate (EVAL path) works: true
[ses-lockdown] VERDICT (lockdownOk && intrinsicsFrozen && hardenOk): true | Compartment/eval available: true
```

Or (eval restricted — STILL a PASS):

```
[ses-lockdown] Compartment.evaluate (EVAL path) unavailable: eval is not available => use the NO-EVAL precompiled route
[ses-lockdown] VERDICT (lockdownOk && intrinsicsFrozen && hardenOk): true | Compartment/eval available: false
```

## PASS / FAIL criteria

- **PASS** = `lockdown()` returned without throwing **AND** the core intrinsics
  (`Object`, `Object.prototype`, `Function.prototype`, `Array.prototype`) are frozen **AND**
  `harden()` froze the sample object transitively (and tamper was rejected). This means **SES is
  viable in-component** — it tames StarlingMonkey's engine, including its added host builtins
  (settles F2 PARTIAL positively). Eval availability does **not** gate PASS.
- **eval sub-result** (settles UNVERIFIED-1, informational): the `Compartment.evaluate` probe
  records whether runtime eval is available. Either outcome is fine for PASS — it only selects the
  packaging route (A vs B).
- **FAIL** = `lockdown()` threw, or intrinsics were not frozen after lockdown, or `harden()` did
  not freeze the sample. That would mean SES does **not** tame this specific StarlingMonkey build —
  do **not** rely on in-component SES there; report the engine/version (settles F2 PARTIAL
  negatively).

## Files

- `wit/ses-lockdown.wit` — the illustrative WIT world (`run: func() -> bool`).
- `src/ses-lockdown.js` — the throwaway module: `lockdown()` + `harden()` + Compartment probe.
- `package.json` — pins `ses` (bundled in) and the OOB tooling (`jco`, `componentize-js`).
- `run.sh` — the operator-OOB harness: componentize (Route A + Route B) and run under a wasm host.

## Honest ceiling

A PASS confines/hardens code **inside the JS component**; it is **defense-in-depth for the JS
anchor**, not the cross-language enforcement site. A sibling C/Rust component does **not** inherit
SES's membranes — it relies on the WIT-boundary Capability-Manager (05 §F5; see the sibling
prototype `../capability-manager-attenuation/`). This prototype also does not, and cannot, prove
non-fabrication of anything below the boundary: the wasm host still runs with full OS authority
(Layer C remains required, 04 §5.2).
