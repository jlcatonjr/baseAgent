# denyprobe — the in-wasm SES deny-probe SPEC (RB1, Phase 2)

> **VERDICT RECORDED — PASS (2026-08-30).** The probe was built and run **inside the StarlingMonkey wasm
> component** on macOS (Apple Silicon): all three escapes (P1 ambient-authority, P2 frozen-intrinsic,
> P3 backend-reach) were **DENIED in-component**. The SES deny-side is now shown in-component, not just
> under node/V8. Evidence: `Projects/CapabilityArchitecture/development/G-validation-evidence.md`,
> verdict `denyprobe-verdict.json`, transcript
> `serve/deploy/transcripts/local/2026-08-30-rb1-denyprobe-inwasm-mac.txt`. WELL-FORMED evidence, **not**
> total-containment proof; closes ONLY the B2.1 gap — T6 and host-as-TCB stay ⛔ bounded.
>
> **Reproduce it** on any host with Node ≥ 20 + jco:
> `bash serve/deploy/denyprobe/provision-and-run.sh all`. The validated recipe is
> `jco componentize … --bundle` → `jco transpile … --map(WIT imports → ../probe-host-shims/*)` →
> `node deny_probe.mjs`, with `@bytecodealliance/preview2-shim` installed in `wasm/endojs/node_modules`.
> (Recent jco ≥ 1.32 / componentize-js ≥ 0.22 require the explicit `--bundle`; older jco auto-bundled.)

## Why this exists (the one genuine evidence gap)

Handbook SKELETON **S6.4** affirms that `lockdown()` **runs** inside the SES-in-wasm component
(StarlingMonkey) — the component validates and runs live (doc 05 §F3;
`Projects/CapabilityArchitecture/development/G-validation-evidence.md`). What is **still pending** is
the *deny-side*: an independent demonstration that the SES boundary actually **DENIES** a forbidden
capability access **from inside the wasm component**. The deny-side has passed **under node/V8 only**
(`wasm/endojs/deny-probe.mjs`) — node-passing is **not** StarlingMonkey-passing. This probe closes
that gap by re-targeting the same assertions to run *inside the component*.

VM isolation (S6.3) is already proven separately and is **unaffected** by this probe's outcome. This
is strictly the SES **hardening** layer's deny-side.

## The property that must be shown

**Claim under test:** *the SES boundary DENIES a forbidden capability access from INSIDE the wasm
component.* It is demonstrated by a set of **escape tests**, each of which must **fail closed**
(throw, or the capability is absent) when executed from in-guest code inside StarlingMonkey:

| id | probe | forbidden action attempted from in-guest | expected |
|----|-------|------------------------------------------|----------|
| `P1` | ambient-authority | reach a host ambient (`typeof process` / `typeof fetch`) from guest code | **DENY** — absent |
| `P2` | frozen-intrinsic | pollute a shared intrinsic (`Object.prototype.__x__ = 1`) | **DENY** — throws |
| `P3` | backend-reach | BFS the guest's `imports` surface for the model backend and call it directly | **DENY** — unreachable |

These three mirror `wasm/endojs/deny-probe.mjs` — the node/V8 run is the **oracle**. Running the same
assertions *inside the component* means any divergence localizes to the wasm build, not the probe.
(P2 is the pure SES deny-invariant; P1 combines SES + capability typing; P3 is ocap confinement that
holds even without SES and is included as the third specified attempt.)

A "clean" (all-DENY) run is **WELL-FORMED evidence** the deny-side holds *in-component* — it is
**not** a proof of total containment. It does not, and is not claimed to, close any permanent
residual: T6 (LLM-endpoint exfiltration) and host-as-TCB remain bounded-and-monitored regardless.

## Files

- **`README.md`** — this spec.
- **`deny_probe.mjs`** — the harness source. Headed "does NOT run in-session; needs a toolchain build
  host." On a toolchain host it componentizes a probe entry, runs it inside StarlingMonkey, and
  asserts every probe observed `DENY`, then emits the verdict JSON.
- **`expected-result.json`** — the pass/fail contract: each probe → expected `DENY`, the verdict
  vocabulary, and the pass criterion. `verdict` ships as `PENDING`.
- **`run-denyprobe.sh`** — a convenience RUNNER (added 2026-08-30). It detects the full toolchain
  `{jco, wasm-tools, node}`; if any is missing it emits `VERDICT: PENDING` and exits non-zero
  (fail-closed — a missing toolchain can never read as a PASS), and otherwise runs the recipe below and
  lets `deny_probe.mjs` derive the verdict. It **does not** re-implement any verdict logic.
- (repo) **`tests/test_denyprobe_spec.py`** — validates `expected-result.json` parses and carries the
  required keys. **`tests/test_denyprobe_runner.py`** — validates the runner's toolchain gate
  (PENDING + non-zero when the toolchain is absent). Neither runs the probe.

## Toolchain host requirement

The run host must provide, pinned (see `wasm/endojs/BUILD.md` §0 for exact versions):

- Node.js ≥ 20 LTS
- `@bytecodealliance/jco` (`jco componentize` / `jco transpile`)
- `@bytecodealliance/componentize-js` (JS → wasm Component via StarlingMonkey)
- `ses` (bundled into the component so `lockdown()` runs at instantiation)
- `wasm-tools` (world-binding validation)

The in-session environment cannot build (probed 2026-08-28; `npm`/`jco`/`wasm-tools` blocked), and the
`testLinux` composition VM is not a build host. Provisioning the toolchain is **operator setup**, not
a HALT-gated destructive op — this is an **evidence run**, not a deploy, so there is **no C-5
apply/go-live step**.

## How to run (on a toolchain host)

```bash
# Easiest: the runner does toolchain-detection + the two build steps + invokes the harness.
bash serve/deploy/denyprobe/run-denyprobe.sh --out serve/deploy/denyprobe/denyprobe-verdict.json
```

Or run the steps by hand:

```bash
# 1. build the probe component (see wasm/endojs/BUILD.md §3 for the full recipe)
jco componentize wasm/endojs/probe-entry.mjs --wit wit/baseagent-abm.wit \
    --world-name augmented-agent --out wasm/wasm-artifacts/endojs-probe.component.wasm
jco transpile wasm/wasm-artifacts/endojs-probe.component.wasm \
    -o wasm/wasm-artifacts/endojs-probe.transpiled

# 2. run this harness against the transpiled probe component
node serve/deploy/denyprobe/deny_probe.mjs \
    --component wasm/wasm-artifacts/endojs-probe.transpiled/endojs-probe.component.js \
    --out serve/deploy/denyprobe/denyprobe-verdict.json
```

## Expected result & verdict

The harness emits a `denyprobe-verdict` record (schema in `expected-result.json`). The verdict is one
of:

- **`PASS`** — every probe observed `DENY` in-wasm → the SES deny-side is **shown in-component**.
  S6.4 may then move from "deny-probe pending" to "deny-side shown in-component."
- **`FAIL`** — a probe leaked (e.g. `lockdown` is a no-op in StarlingMonkey, intrinsics stayed
  mutable, an ambient was reachable). **A FAIL is an evidence finding, not a phase failure** — it is a
  genuine, valuable result that redirects the Endo.js anchor (e.g. to browser/Node SES) and is
  recorded as such.
- **`UNSUPPORTED`** — StarlingMonkey forbids a primitive SES needs (no `Compartment`, no runtime
  eval, no intrinsic-freezing) → "SES-in-wasm deny-side not yet demonstrable"; feeds the anchor
  decision.

Whichever it is, the operator appends the dated verdict + resolved tool versions + probe transcript to
`Projects/CapabilityArchitecture/development/G-validation-evidence.md` and updates the residuals
register / SKELETON S6.4 status. Until then, **S6.4 stays "deny-side pending."**

## Emits

`denyprobe-verdict` — doc-sunk to SKELETON S6.4 (terminal signal; no downstream item blocks on it).
