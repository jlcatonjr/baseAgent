# BUILD.md — componentize the SES-hardened Endo.js agent + answer SES-in-wasm (§F3)

**Status:** OPERATOR-OOB. The build (`npm`/`jco`/`componentize-js`/`wasm-tools`) is blocked in-session
(probed 2026-08-28). What is validated in-session, under `node`:

- `node wasm/endojs/run-conformance.mjs` — the **real** framework-backed guest PASSES the Phase-0
  conformance harness (liveness + mediation + confinement). 7/7 PASS.
- `node wasm/endojs/deny-probe.mjs` — the three escape attempts are BLOCKED **under node + SES**
  (and LEAK on the plain-node baseline, proving the probes are real).

Neither node result proves the same **inside StarlingMonkey** — that is the whole point of §F3, and
it is the operator's in-wasm `deny-probe` run below. **A refutation is a valid, valuable result.**

---

## 0. Pinned toolchain

Pin exactly (record the resolved versions in `development/G-validation-evidence.md`). The toolchain
pins are installed by `wasm/scripts/00-install-toolchain.sh` (the authority); `ses` is pinned by this
directory's `package.json` + committed `package-lock.json`:

| Tool | Version (pin) | Role |
|---|---|---|
| Node.js | ≥ 20 LTS | host runtime for jco/transpiled bundle |
| `@bytecodealliance/jco` | `1.36.1` (verified build: `1.32.1`; see `build-endojs.sh`) | `jco componentize --bundle` / `jco transpile` |
| `@bytecodealliance/componentize-js` | `0.23.0` (jco 1.36.1 declares `^0.23.0`) | JS → wasm Component (StarlingMonkey); resource-import support |
| `@bytecodealliance/preview2-shim` | `0.27.1` | componentize-js's runtime WASI dependency |
| `ses` | `1.15.0` exact, locked (sha512 integrity) in `package-lock.json` | `lockdown()` / `harden()` (bundled into the component) |
| `wasm-tools` | `1.220.0` | `wasm-tools validate` (world-binding check) |

```bash
bash wasm/scripts/00-install-toolchain.sh --check        # read-only: installed vs pinned
(cd wasm/endojs && npm ci --ignore-scripts)              # lockfile-exact ses; build-endojs.sh does this
```

Never pass `--aot` / enable AOT to `jco componentize`: the AOT path downloads and extracts a weval
binary at build time (under the pre-2026-10-26 pins, through `decompress` and its path-traversal
advisories; see `wasm/scripts/README.md`), and `build-endojs.sh` refuses it (@security C2).

> `entry.mjs` does `import "ses"` — componentize-js **bundles** ses into the component, so `lockdown()`
> runs inside StarlingMonkey at instantiation. If the bundler cannot resolve the bare specifier, point
> it at `ses`'s ESM entry (`node_modules/ses/dist/ses.mjs`).

---

## 1. Build the component (binds `world augmented-agent`)

`entry.mjs` imports `baseagent:abm/{locale,rng,market,model-access}` and exports `step`, so it binds
the augmented world from `../../wit/baseagent-abm.wit`.

```bash
# from repo root. TMPDIR=/tmp: componentize-js snapshots its os.tmpdir() work-dir path into the component, and
# the macOS default (/var/folders/...) is machine-specific (lib.sh componentize_js_tmpdir; build-endojs.sh does this).
TMPDIR=/tmp jco componentize wasm/endojs/entry.mjs \
    --wit wit/baseagent-abm.wit \
    --world-name augmented-agent \
    --out wasm/wasm-artifacts/endojs-augmented.component.wasm
```

If componentize-js rejects a WIT accessor shape (e.g. a `resource` return that does not lower for a
JS guest), **STOP and SendMessage `main`** (Phase-0 owner) before diverging — the host+harness are
main-owned and shared with the Rust/C guests. Do not edit `wit/` or `wasm/host/` locally.

### 1a. World-binding check (Level 2 — this, not node, checks the binding)

```bash
wasm-tools validate wasm/wasm-artifacts/endojs-augmented.component.wasm
wasm-tools component wit wasm/wasm-artifacts/endojs-augmented.component.wasm   # eyeball: imports 4, exports step
```

---

## 2. Conformance on the built component (Level 2)

`node`/V8 has no Component Model, so transpile first, then run the SAME Phase-0 harness against the
transpiled bundle (swap `makeGuest` for the transpiled component's `step`, wiring `host/host.mjs`'s
`imports` to the component's imports):

```bash
jco transpile wasm/wasm-artifacts/endojs-augmented.component.wasm \
    -o wasm/wasm-artifacts/endojs-augmented.transpiled
# then adapt wasm/endojs/run-conformance.mjs to import the transpiled step as the guestFactory.
node wasm/endojs/run-conformance.mjs
```

Expect the same 7/7 PASS as the in-session node run. A divergence here is a real finding (the WIT
lowering changed behaviour) — record it.

---

## 3. THE §F3 ANSWER — run `deny-probe` IN-WASM

This is the load-bearing deliverable. Build a **probe component** that runs the three escape attempts
*inside* StarlingMonkey and reports whether SES held, then run it and capture the verdict.

1. `wasm/endojs/probe-entry.mjs` is **authored** (2026-08-30). It does `import "ses"; lockdown(...)`,
   then runs the three probe bodies from `deny-probe.mjs` **directly, EVAL-FREE, in the component's own
   post-lockdown realm** (StarlingMonkey's Wizer pre-init forbids runtime eval / dynamic import, and may
   not expose `Compartment` — so no nested Compartment; a PASS means "component-realm deny-side shown"):
   - (a) `typeof process` / `typeof fetch` → expect `undefined`;
   - (b) `Object.prototype.__x__ = 1` → expect a throw (frozen intrinsic);
   - (c) BFS the imports surface for the backend → expect unreachable.
   It exports `step()` returning the OBJECT `{P1,P2,P3}` (`true == DENY == blocked`), **not** a bare
   boolean — a bare boolean would be indistinguishable from `entry.mjs`'s aliveness `step()` and the
   deny-probe harness would mis-score it as an all-DENY PASS. The `tests/test_probe_entry_shape.py`
   static guard enforces this.
2. Build + run via the runner (it detects the toolchain and delegates the verdict to `deny_probe.mjs`):

```bash
bash serve/deploy/denyprobe/run-denyprobe.sh --out serve/deploy/denyprobe/denyprobe-verdict.json
```

Or run the componentize/transpile steps by hand, then invoke the harness:

```bash
# TMPDIR=/tmp keeps the machine temp dir out of the component (see the build recipe above / build-endojs.sh)
TMPDIR=/tmp jco componentize wasm/endojs/probe-entry.mjs --wit wit/baseagent-abm.wit \
    --world-name augmented-agent --out wasm/wasm-artifacts/endojs-probe.component.wasm
jco transpile wasm/wasm-artifacts/endojs-probe.component.wasm -o wasm/wasm-artifacts/endojs-probe.transpiled
node serve/deploy/denyprobe/deny_probe.mjs \
    --component wasm/wasm-artifacts/endojs-probe.transpiled/endojs-probe.component.js \
    --out serve/deploy/denyprobe/denyprobe-verdict.json
```

### 3a. Record the verdict (append to `development/G-validation-evidence.md`)

Append a dated block with the resolved tool versions, the full probe transcript path, and ONE verdict:

- **HOLDS** — all three blocked in-wasm → SES's `lockdown()`/`harden()` boundary is real inside
  StarlingMonkey. The Endo.js anchor is a genuine confined-tier (Track C/D) option in wasm.
- **DOES NOT HOLD / PARTIAL** — an escape leaked (e.g. `lockdown` is a no-op, intrinsics stay mutable,
  or `Compartment` is unavailable) → **refutation**. Redirect the Endo.js anchor to browser/Node SES
  and route Route-W confinement via a different-language guest. This is a valid, valuable answer.
- **UNSUPPORTED** — StarlingMonkey forbids the primitives SES needs (runtime eval with no precompiled
  path, missing intrinsic-freezing) → "SES-in-wasm not yet supported"; feeds the anchor decision.

> Reminder: `node`-passing (this repo's in-session result) is NOT evidence for any of the three. Only
> the in-wasm transcript answers §F3.
