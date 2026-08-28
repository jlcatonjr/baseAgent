# W-endojs — Endo.js/SES componentization + SES-in-wasm validation

**Packages the SES-hardened Endo.js agent as a WebAssembly component (`componentize-js` /
StarlingMonkey) binding the same frozen `world augmented-agent`, and — the real prize — ANSWERS the
open question of doc 05 §F3: does SES's `lockdown()`/`harden()` boundary actually hold inside a wasm
component runtime (StarlingMonkey), or only in a browser/Node JS engine? A refutation is a valid,
valuable result.**

- **Parent:** `16-wasm-baseline-metaplan.md` · **Realizes:** `05` §F2/F3, `08` (Endo.js anchor),
  Track C/E. · **Consumes:** `ports/endojs/` (the SES-hardened framework), the host + harness.
- **Status:** DEVELOPMENT PLAN. In-session: SES runs under `node` (validated — `viz/vendor/ses.umd.js`
  + the live viewer); the *componentize* build (`jco`/StarlingMonkey) is operator-OOB (npm/jco
  blocked, probed 2026-08-28).

## 1. Scope
- A **componentize entry** (`wasm/endojs/`) that wraps `ports/endojs/` + `harden.mjs` so the produced
  component's `step` export runs the SES-hardened agent, importing `locale`/`rng`/`market`/
  `model-access` from the host.
- The **SES-in-wasm validation harness**: a deny-probe that, from *inside* the component, attempts to
  (a) reach an ambient global, (b) mutate a frozen intrinsic, (c) reach the `model-access` backend
  directly — each MUST fail if SES holds inside StarlingMonkey. The result (holds / does-not-hold)
  is the deliverable.
- A build runbook (`jco componentize` / componentize-js + StarlingMonkey).

## 2. Deliverables
| Artifact | What | Validated |
|---|---|---|
| `wasm/endojs/entry.mjs` | componentize entry: `lockdown()` then export `step` over the SES agent | in-session (runs under `node` unhardened + hardened; SES-active asserted) |
| `wasm/endojs/deny-probe.mjs` | the three ambient-authority denial attempts | in-session (under node lockdown); **in-wasm result is operator's** |
| `wasm/endojs/BUILD.md` | `jco componentize` / componentize-js + StarlingMonkey runbook | operator runs |
| `development/G-validation-evidence.md` (append) | the SES-in-wasm verdict + transcript path | operator captures |

## 3. Dependencies & coordination
- **Phase 0 gate (blocking):** the main-owned `wasm/wit/` + `wasm/host/` + `wasm/harness/` exist and
  signatures are ratified. STOP if not.
- **Consumes the Phase-0 host + harness** (audit B2 — not "W-rust's"). The JS guest's imports must be
  satisfied by the SAME Phase-0 host as the Rust/C guests — a cross-language conformance point. NB
  the guest is JS *inside a wasm component*; it still imports from the host across the component
  boundary, it does not share the host's realm. Report to `main` if a JS-lowered WIT accessor needs a
  host shape the others don't.
- **Parallel, not gating** — this is anchor-validation; it does not block W-rust/W-ccpp.

## 4. Decision gates (step 0)
1. Operator go (this metaplan) — held.
2. Phase-0 contract frozen — else STOP.
3. SES-in-wasm is UNVERIFIED (doc 05 §F3) — this plan's success = a *definite answer*, not
   necessarily a passing one. A refutation redirects the Endo.js anchor to browser/Node SES + a
   Route-W-via-a-different-language story, and is recorded as such.

## 5. Honest ceilings
- **Componentize build is operator-OOB** (jco/npm blocked). In-session we validate the SES boundary
  under `node` (already done) + the deny-probe logic; the *in-wasm* boundary is the operator's run.
- SES-under-node passing does NOT imply SES-under-StarlingMonkey passing — that gap is the whole
  point of this plan. Do not let the node result stand in for the wasm result.
- If StarlingMonkey lacks a needed intrinsic-freezing primitive, the honest outcome is "SES-in-wasm
  not yet supported," feeding the Endo.js-anchor decision.

## 6. Steps → `development/W-endojs-componentize.steps.csv`.
