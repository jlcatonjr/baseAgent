#!/usr/bin/env bash
# wasm/scripts/build-exp3-compiled.sh — pre-generate C/Rust WIT bridge object files for Experiment 3
# compiled settings (`wasm-c` and `wasm-rust`).
#
# Generates wit-bindgen C bindings for trader-plain and trader-admin from wit/exp3/exp3.wit and compiles
# the reusable bridge objects (harness.o, bindings.o, component_type.o) into wasm/exp3/artifacts/compiled/.
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"

[ -x "$WASI_SDK/bin/clang" ] || die "wasi-sdk clang not at \$WASI_SDK ($WASI_SDK)"
[ -f "$ADAPTER" ] || die "WASI reactor adapter not at \$ADAPTER ($ADAPTER)"
need wit-bindgen
need wasm-tools

OUT="$REPO_ROOT/wasm/exp3/artifacts/compiled"
C_SRC="$REPO_ROOT/wasm/exp3/c"
WIT_DIR="$REPO_ROOT/wit/exp3"

rm -rf "$OUT"
mkdir -p "$OUT/plain" "$OUT/admin"

CLEAN_PATH="$(wasm_opt_free_path)"
BASE_CFLAGS=(--target=wasm32-wasi --sysroot="$WASI_SDK/share/wasi-sysroot" -O2 -std=c11 -Wall -Wextra -I "$C_SRC")

for world in plain admin; do
    wname="trader-$world"
    gen="$OUT/$world"
    log "wit-bindgen c ($wname)"
    wit-bindgen c "$WIT_DIR" --world "$wname" --out-dir "$gen"
    extra=()
    if [ "$world" = "admin" ]; then
        extra+=(-DEXP3_ADMIN_WORLD)
    fi
    PATH="$CLEAN_PATH" "$WASI_SDK/bin/clang" "${BASE_CFLAGS[@]}" ${extra[@]+"${extra[@]}"} -I "$gen" -c "$C_SRC/harness.c" -o "$gen/harness.o"
    PATH="$CLEAN_PATH" "$WASI_SDK/bin/clang" "${BASE_CFLAGS[@]}" ${extra[@]+"${extra[@]}"} -I "$gen" -c "$gen/trader_${world}.c" -o "$gen/bindings.o"
    ok "compiled $wname bridge -> $gen"
done

python3 - "$REPO_ROOT" "$OUT" <<'PY'
import hashlib, json, pathlib, sys
root, out = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
files = [
    "wit/exp3/exp3.wit",
    "wasm/exp3/c/exp3_api.h",
    "wasm/exp3/c/harness.c",
    "wasm/exp3/rust/exp3_api.rs",
    "wasm/exp3/rust/harness.rs",
    "wasm/scripts/build-exp3-compiled.sh",
]
sha = lambda p: hashlib.sha256((root / p).read_bytes()).hexdigest()
info = {"sources": {f: sha(f) for f in files}}
(out / "COMPILED-BUILD-INFO.json").write_text(json.dumps(info, indent=1) + "\n", encoding="utf-8")
print("compiled bridge record written")
PY
