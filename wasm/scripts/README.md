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

## What each does

| Script | Clears | Produces / proves |
|---|---|---|
| `00-install-toolchain.sh` | the toolchain-absence gate | rustup + `wasm32` targets + `cargo-component`, `wasm-tools`, `wit-bindgen`, `jco` + `componentize-js`, the WASI reactor adapter, and `wasi-sdk` |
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
export WASI_SDK=/opt/wasi-sdk
export ADAPTER=/opt/wasm/wasi_snapshot_preview1.reactor.wasm
```

## Honest notes

- **Versions are pinned as a set** (audit O4); the toolchain co-evolves and mixing eras is the usual
  cause of "accessor doesn't bind" / "validate rejects". Re-pin together if you bump one.
- **`jco` transpile shape:** the harness targets the `--instantiation` form (so `host.mjs` supplies the
  four imports). If a bundle exports `step` directly, re-transpile with `--instantiation async` — the
  scripts already pass that flag; the note is for manual runs.
- **`wasi-sdk` asset naming** varies by release/arch; if the download 404s, grab it from the releases
  page and set `WASI_SDK`. The script warns rather than failing silently.
- **SES-in-wasm (§F3) stays open** until you run the Endo.js deny-probe *inside* the component and
  record the verdict in `Projects/CapabilityArchitecture/development/G-validation-evidence.md`. A
  refutation is a valid result.
