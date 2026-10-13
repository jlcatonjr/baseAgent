# `cda_v15` — the v15 market in Rust, native and as one Wasm module (T4-5, T4-2)

Experiment 1's continuous double auction (`docs/specs/cda-v15.spec.md`, v15), written to reproduce the Python reference
`baseagent.markets.cda` event for event. The crate also provides the batch program of `conformance/PROTOCOL.md`. It uses
std only and **no external crates**, so it builds with `--offline`. SHA-1, SHA-256 and SHA-512 are implemented in
`src/sha.rs`.

| Module | What it is |
|---|---|
| `src/mt.rs` | CPython's `random.Random`: MT19937, `init_by_array`, version-2 seeding (SHA-512 for string seeds), `getrandbits`, `random`, `_randbelow`, `randint`, `choice`, `shuffle`. Integers up to 128 bits. |
| `src/v15.rs` | The market: 3 worlds, 7 control arms (ZI-C, ZI-U, TAKE, ZIP, ZIP-posted, ZIP-tuned, GD), grid 5 or 1, `Q` none or an integer, the event stream (§8) and both hashes. |
| `src/json.rs` | The canonical encoding: sorted keys, `,`/`:`, `ensure_ascii`, and floats as Python `repr`. Rust's shortest round-trip digits (`{:e}`) are re-laid out as plain decimal for exponents −4 to 15 and as `1e-05` or `1.5e+16` otherwise. `-0.0` is kept. It also has `float.hex` and a small parser for the vector file. |
| `src/vectors.rs` | The checker for `docs/specs/rng/rng-vectors.json`. |
| `src/main.rs` | The `cda_v15` binary. |

## Build and run (from the repository root)

```bash
cargo build --release --offline --manifest-path ports/rust/cda_v15/Cargo.toml                       # native
cargo build --release --offline --target wasm32-wasip1 --manifest-path ports/rust/cda_v15/Cargo.toml # Wasm

ports/rust/cda_v15/target/release/cda_v15 --rng-vectors docs/specs/rng/rng-vectors.json
wasmtime run --dir=. ports/rust/cda_v15/target/wasm32-wasip1/release/cda_v15.wasm --rng-vectors docs/specs/rng/rng-vectors.json
ports/rust/cda_v15/target/release/cda_v15 --stream lopsided GD 5 100001 5    # one canonical stream (code null)

python3 experiments/harness/cda_v15_port_conformance.py --port rust --build   # all 44,000 runs + 132 streams
python3 experiments/harness/cda_v15_port_conformance.py --port wasm --build
```

With no arguments the binary speaks `conformance/PROTOCOL.md` on stdin and stdout. Both builds are registered in
`conformance/ports.json` as `rust` and `wasm`.

**The Wasm build** is a WASI preview-1 *command module* (`wasm32-wasip1`), built from the same source and run with
`wasmtime run <file>.wasm`, which reads jobs on stdin. It is about 240 KB. Its only authority is stdin, stdout and
stderr. It gets no filesystem unless `--dir` is passed, and it needs none for the protocol; only the `--rng-vectors`
check needs `--dir`. It is a core module, not a Component-Model component: that was the simplest form that runs
offline. Wrapping it as a `wasm32-wasip2` component would change nothing in the market code.

## Conformance achieved (2026-10-13; reports in `experiments/harness/evidence/`)

| Build | RNG vectors | Draw level (§10.2), 44,000 control runs | Replay (§10.1), 132 saved streams | Highest level |
|---|---|---|---|---|
| native (`rust`) | 14 cases / 448 ops + 3 patterns / 102 steps, 0 failures | 0 mismatches | 0 mismatches | **2, draw level** |
| Wasm (`wasm`, wasmtime 36) | the same, 0 failures | 0 mismatches | 0 mismatches | **2, draw level** |

Reports: `cda_v15_port_rust_2026-10-13.json` and `cda_v15_port_wasm_2026-10-13.json`.

**Scope.** Framework baseAgent 0.2. Specification v15, checked against Experiment 1's configuration v15. The port
covers control arms only (decision D9). For the rule-based arms, replay is the same as regeneration. The LLM seam (§9)
and LLM-arm replay are not implemented.

## Arithmetic

Every float is IEEE-754 binary64, computed in the order the Python reference writes it. Rust does not contract
`a*b + c` into a fused multiply-add, and the build uses no fast-math. ZIP's `up` and `down` draw `r1` then `r2` from
the trader's own substream, as Python evaluates `x*(1+cr*r1) + ca*r2` left to right.
