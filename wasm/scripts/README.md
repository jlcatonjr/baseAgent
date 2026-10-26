# wasm/scripts/ — clear the hard gate yourself

The WASM build is operator-OOB: the authoring sandbox has **no** wasm builders (no `cargo`/`rustc`/
`cargo-component`, no clang `wasm32` target, no `wasm-tools`/`wit-bindgen`/`jco`), and installing them
needs network + `$HOME` writes the sandbox blocks. These scripts are the **turnkey way you run those
blocked steps on your own machine** and finish the Route-W integration.

## Order

```bash
bash wasm/scripts/00-install-toolchain.sh          # install the toolchain (idempotent)
bash wasm/scripts/00-install-toolchain.sh --check  # or just verify what's present

bash wasm/scripts/run-all.sh                        # build all four guests + conformance + summary
# — or individually —
bash wasm/scripts/build-rust.sh
bash wasm/scripts/build-ccpp.sh                     # C
bash wasm/scripts/build-cxx.sh                      # C++
bash wasm/scripts/build-endojs.sh
```

## After a merge: are the built artifacts still current?

The artifacts are gitignored and built here, so nothing else notices when a merge changes their sources. Every
build records its commit and source paths in `BUILD-INFO.json`, in its own directory (a `*-transpiled/` directory for
the builds whose components sit in the shared drop-zone root, which their record lists by `BI_EXTRA_WASM`).
`build-rust.sh`, `build-ccpp.sh`, `build-cxx.sh`, `build-python.sh`, `build-julia-component.sh` and
`wasm/probes/inguest/build-probes.sh` record since 2026-10-23: artifacts they built before then are reported
UNTRACKED until rebuilt. The manually built `endojs-probe` stays UNTRACKED.
The check reads the drop-zone only: `build-julia-wasmgc.sh`'s fallback guest (`wasm/julia/guest.wasm`) sits outside it
and is not checked. `check-artifacts-fresh.mjs` compares those with the tree.
It only reads (git runs with `--no-optional-locks`, so it never takes a checkout's index lock), and it builds nothing.

```bash
node wasm/scripts/check-artifacts-fresh.mjs                    # this checkout's artifacts vs its working tree
node wasm/scripts/check-artifacts-fresh.mjs --ref origin/main  # ... vs a commit instead
node wasm/scripts/check-artifacts-fresh.mjs --artifacts /path/to/other/checkout/wasm/wasm-artifacts   # read another drop-zone
```

It prints each record's state (FRESH, STALE, DIRTY-BUILD, UNKNOWN-COMMIT, UNVERIFIABLE, IMPORT-GAP, DEPENDENT-STALE),
the artifacts no record claims (UNTRACKED), and the script that rebuilds each one that is not FRESH; it exits 1 unless
every record is FRESH and nothing is untracked. FRESH means no *recorded* source changed: a build's list does not
cover its toolchain, and the checker adds the inputs found missing from some lists (`wasm/endojs/package.json`,
`wasm/rust-inguest/Cargo.lock`) and checks that the Endo.js builds' imports stay inside their lists. Its output is a
snapshot of one tree, so run it again at the moment of a merge. Rebuild `inguest-wasmtime` last, after the in-guest
builds and `wasm/probes/inguest/build-probes.sh`. Tests: `tests/test_wasm_artifacts_fresh.py`.

## What each does

| Script | Clears | Produces / proves |
|---|---|---|
| `00-install-toolchain.sh` | the toolchain-absence gate | (requires a pre-installed rustup) `wasm32` targets + exact-pinned `cargo-component`, `wasm-tools`, `wit-bindgen`, `jco` + `componentize-js` (user npm prefix, `--ignore-scripts`, audited), the SHA-256-verified WASI reactor adapter and `wasi-sdk`; `--check` is read-only and network-free |
| `build-rust.sh` | the Rust build gate | `.component.wasm` → `wasm-tools validate` (world-binding) → `jco transpile` → **conformance harness** on the artifact |
| `build-ccpp.sh` | the C build gate | `wit-bindgen c` → wasi-sdk core module → component → validate → harness, **plus the containment probe** |
| `build-cxx.sh` | the C++ build gate | `wit-bindgen c` bindings + a C++17 guest (clang++) → wasi-sdk core module → component → validate → transpile → harness |
| `build-endojs.sh` | the componentize gate | in-session gates first, then `jco componentize` (SES in StarlingMonkey) → validate → harness; points you at the **in-wasm SES deny-probe** (§F3) |
| `run-all.sh` | all of the above | one summary table |

The conformance step reuses the **same** main-owned host + checks that already pass in-session against
the mock and the real Endo.js guest (`wasm/harness/`), so a real Rust/C/Endo component is held to the
identical bar: liveness + mediation + backend-unreachable-from-imports.

## Config (override if you didn't use defaults)

```bash
export WASI_SDK="$HOME/.local/wasi-sdk"                                        # default (lib.sh)
export ADAPTER="$HOME/.local/share/wasm/wasi_snapshot_preview1.reactor.wasm"  # default (lib.sh)
export NPM_PREFIX="$HOME/.local"                                               # jco/componentize-js prefix
```

## Honest notes

- **Versions are pinned as a set** (audit O4); the toolchain co-evolves and mixing eras is the usual
  cause of "accessor doesn't bind" / "validate rejects". Re-pin together if you bump one.
- **`jco` transpile shape:** the harness targets the `--instantiation` form (so `host.mjs` supplies the
  four imports). If a bundle exports `step` directly, re-transpile with `--instantiation async` — the
  scripts already pass that flag; the note is for manual runs.
- **npm audit gate (`NPM_AUDIT_ACCEPT`).** Before installing jco/componentize-js/preview2-shim, the
  installer resolves the exact pinned tree into a temp lockfile and runs `npm audit`; a critical finding
  stops the install. The current pins (jco 1.36.1 / componentize-js 0.23.0 / preview2-shim 0.27.1,
  `--before=2026-10-12`; bumped 2026-10-26) audit clean, so **no acceptance is needed**: leave
  `NPM_AUDIT_ACCEPT` unset. History: the 2026-09-29 pins (jco 1.34.0 / componentize-js 0.22.0) pulled
  `decompress` (via componentize-js → `@bytecodealliance/weval` 0.4.x) with three advisories:
  **GHSA-mp2f-45pm-3cg9** (critical), **GHSA-h39j-r5qq-r9mm**, **GHSA-jwp9-9v96-94mx** (archive path
  traversal / arbitrary write). `@security` accepted these (2026-09-29, conditional pass) because weval
  downloads and extracts its binary only for AOT componentize (`--aot`), which these builds never use and
  `build-endojs.sh` refuses, via `NPM_AUDIT_ACCEPT=GHSA-mp2f-45pm-3cg9`. A fourth advisory on the same
  chain, **GHSA-hrh2-vp3x-79xf** (critical, 2026-09-29), fell outside that acceptance and blocked the
  install; componentize-js 0.23.0 moves to weval 0.5.x, which no longer depends on `decompress`. The
  acceptance code is kept, fail-closed, and must not be widened. It is **narrowed in code**
  (`npm-audit-accept.mjs`, tested by `tests/test_npm_audit_accept.py`): it passes only if every critical
  finding is one of exactly those three advisories on the decompress ← weval chain; any other critical
  finding, or decompress required by anything besides weval, still fails closed.
- **No sudo, no /opt.** Everything installs under `$HOME` (`~/.cargo`, `~/.local`). The installer
  verifies hard-coded SHA-256 digests for the wasi-sdk tarball and the reactor adapter and fails
  closed on a mismatch or an unsupported OS/arch (install manually and set `WASI_SDK`).
- **SES-in-wasm (§F3) stays open** until you run the Endo.js deny-probe *inside* the component and
  record the verdict in `Projects/CapabilityArchitecture/development/G-validation-evidence.md`. A
  refutation is a valid result.
