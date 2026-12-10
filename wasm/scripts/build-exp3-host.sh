#!/usr/bin/env bash
# wasm/scripts/build-exp3-host.sh — build Experiment 3's Rust host (wasm/exp3/host-rust) and record it.
#
# Builds only from the committed lock file, offline (S-10 exception row 2026-12-02T19:27:34Z, condition 2), after
# checking the lock's sha256. Writes wasm/exp3/artifacts/HOST-BUILD-INFO.json: the toolchain, the sha256 of every
# host source (the list experiments/exp3/wasm_runner.py host_manifest() checks) and of the binary.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
HOST="$ROOT/wasm/exp3/host-rust"
LOCK_SHA=41dea601b80573a1ed4d3827fef40b77d214d6d7e74798216d8c8c36cb8e11df
got="$(shasum -a 256 "$HOST/Cargo.lock" | cut -d' ' -f1)"
[ "$got" = "$LOCK_SHA" ] || { echo "Cargo.lock sha256 $got is not the reviewed $LOCK_SHA; a new @security review is needed" >&2; exit 1; }
( cd "$HOST" && cargo build --release --locked --offline )
mkdir -p "$ROOT/wasm/exp3/artifacts"
( cd "$ROOT" && RUSTC_VER="$(rustc --version)" CARGO_VER="$(cargo --version)" python3 -I - <<'PY'
import hashlib, json, os, pathlib
root = pathlib.Path.cwd()
files = ["wasm/exp3/host-rust/Cargo.toml", "wasm/exp3/host-rust/Cargo.lock", "wasm/exp3/host-rust/src/main.rs",
         "wasm/scripts/build-exp3-host.sh"]
sha = lambda p: hashlib.sha256((root / p).read_bytes()).hexdigest()
info = {"rustc": os.environ["RUSTC_VER"], "cargo": os.environ["CARGO_VER"], "sources": {f: sha(f) for f in files},
        "binary": sha("wasm/exp3/host-rust/target/release/exp3-host")}
(root / "wasm/exp3/artifacts/HOST-BUILD-INFO.json").write_text(json.dumps(info, indent=1) + "\n")
print("host build record written")
PY
)
