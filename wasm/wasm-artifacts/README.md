# wasm-artifacts/ — operator-built WASM drop-zone (main-owned Phase-0 layout)

The wasm *build* is operator-OOB (no builders in-session). Each guest's `BUILD.md` emits its artifacts
here, and the node conformance harness (`../harness/`) reads them. Nothing in this directory is built
in-session, and it is gitignored apart from this file: it holds only what an operator has built. Most builds also
write a `BUILD-INFO.json` (commit, sources, sha256); `node wasm/scripts/check-artifacts-fresh.mjs` reports whether
each is still built from today's sources (`wasm/scripts/README.md`).

## Naming (frozen)

| Artifact | Level | Produced by | Consumed by |
|---|---|---|---|
| `<lang>-augmented.core.wasm` | Level-1 (core module) | operator `BUILD.md` | `node` harness (in-session) |
| `<lang>-augmented.component.wasm` | Level-2 (component) | operator `BUILD.md` | `wasm-tools validate` (world-binding) |
| `<lang>-augmented-transpiled/` | Level-2 (jco bundle) | operator `jco transpile` | `node` harness |

where `<lang>` ∈ `{rust, ccpp, cxx, endojs, python, julia-dga}`; the in-guest model components sit under `inguest/<lang>/`,
and the whole port models compiled to wasm under `cmd/<lang>/`. See `../README.md` for the two-level validation model.
