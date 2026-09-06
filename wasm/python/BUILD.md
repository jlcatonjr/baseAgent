# BUILD.md — operator runbook: the Python augmented-agent as a WASM component (Route-W, 4th spoke)

**Status: BUILT + VALIDATED IN-SESSION (2026-09-06).** Unlike the Rust/C/Endo.js runbooks (authored
operator-OOB), the whole pipeline below — G0→G1→G2→G3 — was run end-to-end in a baseAgent-rooted
session and passed on the real `.wasm` through the **shared Phase-0 harness**, on equal footing with
the other guests. One honest caveat: `componentize-py` was installed from a locally-cached wheel (the
session sandbox blocks PyPI TLS). The earlier F4 limitation (the frozen harness could not host an
engine-bearing guest) was **resolved** by a main-ratified Phase-0 upgrade (2026-09-06): the shared
`wasm/harness/run-component.mjs` now detects a guest's full WASI surface and feeds it real
`preview2-shim` WASI automatically — see §"Engine guests on the shared harness".

The two-level model is the frozen `wasm/README.md` contract; this runbook is the Python
instantiation of it. Read `wasm/README.md` first.

---

## 0. What you are proving (keep the two axes distinct — doc 08 §4.1)

| Axis | Guarantee | Proven by | Where |
|---|---|---|---|
| Ownership | structural POLA (guest can't *name* un-imported authority) | **source review** of `guest.py` + a clean `componentize-py bindings` (only `locale/rng/market/model_access` appear) | `guest.py`, G0 |
| Wasm sandbox | run-time isolation (backend unreachable; `ask` mediated) | the **shared `wasm/harness/run-component.mjs`** on the artifact (real preview2-shim WASI for this engine guest) | G3 |

A green build proves axis 1's link-time half (the world binds; the guest imports exactly the four
capabilities — G2 shows `wasm-tools component wit` listing them + `export step`). Only the runner
proves axis 2. Do not let a passing build stand in for confinement.

---

## 1. Versions — PIN componentize-py (audit F5: encoder/validator skew)

`componentize-py` bundles **its own component-model encoder**; that encoder's output must pass the
`wasm-tools validate` this port pins (below). Note the pins are **per-guest/per-session**, not a
single repo-wide pin: the Rust runbook (`wasm/rust/BUILD.md`) pins wasm-tools 1.208.x / jco 1.4.x and
the Endo.js runbook (`wasm/endojs/BUILD.md`) pins wasm-tools 1.201.0 / jco 1.4.0; this port pins the
newer set its session actually ran. A `wasm-tools validate` FAIL on a componentize-py-produced module
is a **version-reconciliation finding (F5)**, not a guest bug — re-pin the pair, do not patch the
guest or fork the WIT. Known-good set (validated in-session):

```
componentize-py  0.25.0     # ships a cp39-abi3 macosx_11_0_arm64 wheel (~15.8 MB); abi3 loads under 3.9–3.14+
wasm-tools       1.220.0    # `wasm-tools validate --features component-model` = the world-binding check
jco              1.32.1     # transpile component -> JS+core for node
preview2-shim    (ships with jco; 0.23.0 in-session)   # real WASI for the engine-guest Level-2 runner
node             ≥ 20 LTS
```

```bash
pip install componentize-py==0.25.0     # ask-gated by .claude/hooks/constitutional-gate.py (C-5): surface it
```

`abi3` is forward-compatible, so the wheel loads under Python 3.14 — **no py3.12 venv is needed**.
The engine embedded in the component is componentize-py's OWN bundled CPython, independent of the
host interpreter that runs the build (host-interp version ≠ embedded-engine version).

> Offline install (if PyPI is unreachable, as in the sandbox): `pip install --no-index --no-deps
> /path/to/componentize_py-0.25.0-cp39-abi3-macosx_11_0_arm64.whl`. The wheel has no runtime deps.

---

## 2. WIT provenance

There is **no local WIT copy** under `wasm/python/` — the build binds the main-owned frozen contract
at repo-root `wit/` **directly** (`componentize-py -d "$REPO_ROOT/wit" ...`), so there is nothing to
drift and nothing to re-sync. The guest never edits the contract. If any accessor
(`get-view`/`get-stream`/`get-handle`/`get-model`) or resource method fails to bind, STOP and report
to `main` — a contract-exerciser finding, not a thing to patch by forking the WIT.

---

## 3. BUILD — one command (the gate-clearing script does all four gates)

```bash
bash wasm/scripts/build-python.sh
```

It runs, in order: **G0** `componentize-py ... bindings` (resource-import STOP-GATE), **G1**
`componentize-py ... componentize guest` → `wasm-artifacts/python-augmented.component.wasm`, **G2**
`wasm-tools validate`, **G3** `jco transpile` + the **shared Phase-0 harness**. To run by hand:

```bash
WIT="$PWD/wit"
# G0 (STOP-GATE, audit F1): resource-import wrappers must be generated for the frozen world.
componentize-py -d "$WIT" -w augmented-agent bindings /tmp/bind-probe
ls /tmp/bind-probe/wit_world/imports/   # expect: locale.py rng.py market.py model_access.py
# G1: build the component (embeds CPython; app module is `guest`, distinct from the world name).
cd wasm/python
componentize-py -d "$WIT" -w augmented-agent componentize guest -p . \
    -o ../wasm-artifacts/python-augmented.component.wasm
# G2: world-binding (wasm-tools, NOT node — V8 has no Component Model).
wasm-tools validate --features component-model ../wasm-artifacts/python-augmented.component.wasm
wasm-tools component wit ../wasm-artifacts/python-augmented.component.wasm | grep -E "world|baseagent|step"
# G3: transpile + Level-2 behaviour on the real artifact, through the SHARED Phase-0 harness.
jco transpile ../wasm-artifacts/python-augmented.component.wasm --instantiation async \
    -o ../wasm-artifacts/python-augmented-transpiled
node ../harness/run-component.mjs ../wasm-artifacts/python-augmented-transpiled
```

PASS criteria (all four, from the shared `wasm/harness/run-component.mjs`):
- `liveness:real-component-step-returns-bool` — `step()` returns a bool.
- `liveness:calls-capabilities-through-canonical-ABI` — it actually calls ≥1 imported capability.
- `mediation:ask-reached-the-host-backend` — `model.ask` reached the host-owned backend closure.
- `confinement:guest-holds-no-backend-ref` — the backend sentinel is absent from the import graph.

In-session result: **4/4 PASS** (`step()=true`; called `locale,model-access`; backend 1×), graded by
the **shared Phase-0 harness** — the same rig, host classes, and four assertions that grade
Rust/C/Endo.js. The WASI backend is not identical across guests (nor should it be): the harness prints
the guest-appropriate one it selected — `@bytecodealliance/preview2-shim (engine guest;
authority-stripped)` here, `no-op stub (light guest)` for the others. What is shared is the grading
rig and the confinement/mediation/liveness contract, not the WASI shim.

---

## Engine guests on the shared harness (Phase-0 upgrade, main-ratified 2026-09-06 — resolves F4)

componentize-py embeds CPython, so the component imports the **full WASI 0.2.x surface**
(`wasi:sockets/*`, `wasi:filesystem/*`, `wasi:cli/*`, clocks, io, random). jco's transpiled
`instantiate()` destructures every one of those at instantiation. The original
`wasm/harness/wasi-stub.mjs` was written for the WASI-light Rust/C guests: it **omitted
`wasi:sockets/*` entirely** (instantiation threw *"Cannot destructure … 'wasi:sockets/instance-network'"*),
and its remaining entries are **no-ops that return success**, which for an engine guest would MASK
real init I/O and yield a false-confident pass — the F4 finding.

`wasm/harness/**` is main-owned Phase-0 (metaplan doc 16 §5), so this was fixed by a **main-ratified**
upgrade to the shared harness, not a guest-local workaround: `run-component.mjs` now **detects** a
guest's WASI surface (does the transpiled component import `wasi:sockets/*`?) and, for an engine guest
only, feeds it **real** `@bytecodealliance/preview2-shim` WASI via `buildWasiImports({ full: true })`;
light guests keep the identical no-op stub, so their prior passes are unchanged. If preview2-shim is
unresolvable for an engine guest, the harness **fails loudly** (never a silent no-op pass). It resolves
preview2-shim from `npm root -g` (it ships with jco); override with
`PREVIEW2_SHIM=/path/to/@bytecodealliance/preview2-shim`. There is **no** per-guest runner — one
shared rig grades every guest.

---

## 4. Honest ceilings

- **Engine size.** The component is **~18.3 MB** (embeds CPython). That is the cost of an embedded
  managed runtime; it is a *plumbing* fact, recorded for Plan 2 (`julia-wasm-route-w-research`), and
  is **not** evidence about Julia feasibility (Julia's Route-W blocker is task-stack/JIT, not engine
  size — doc 09 §2.4). See the Plan-2 plumbing note.
- **`--stub-wasi` is NOT used.** componentize-py's `--stub-wasi` traps all WASI *and* bakes a fixed
  PRNG seed at build time. The confined actuator delegates randomness to the host model policy, so it
  does not need `random`, but stubbing WASI would trap CPython init. Real WASI (preview2-shim) is the
  honest choice.
- **Determinism.** `step()` is deterministic given the model reply; all randomness lives in the host
  model policy (the `rng` capability is in the world but the generic actuator does not call it),
  exactly as in the Rust/C guests.

---

## 5. Artifacts this runbook produces

| Path | What | Gate |
|---|---|---|
| `wasm-artifacts/python-augmented.component.wasm` | the component (~18.3 MB) | G2 `wasm-tools validate` + G3 runner |
| `wasm-artifacts/python-augmented-transpiled/` | jco bundle for node | G3 runner 4/4 PASS |

Both are git-ignored (`wasm/.gitignore`) — reproducible from `guest.py` via `build-python.sh`.
