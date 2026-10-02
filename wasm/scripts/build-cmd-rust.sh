#!/usr/bin/env bash
# build-cmd-rust.sh — P0-CMD-RUST (plan tmp/by-week/2026-W40/wasm-in-guest-models.plan.md, wave 0/1).
#
# Compiles the UNCHANGED Rust port bins (ports/rust/src/bin/{schelling,sugarscape,zi_traders,dga}.rs +
# src/*.rs) to wasm32-wasip1 COMMAND modules that speak the port's existing stdio ASK protocol, so
# experiments/battery/compare_cmd_native.mjs can drive the native and the WebAssembly leg of the same
# source. Output: wasm/wasm-artifacts/cmd/rust/<seam>.wasm (seam = schelling | sugarscape | zi | dga),
# plus SHA256SUMS and BUILD-INFO.json in the same directory (lib.sh write_build_info).
#
# With REBUILD_NATIVE=1 it also rebuilds the NATIVE release bins (ports/rust/target/release/) from the
# same sources (default off), so both legs come from one tree.
#
# The crate has zero dependencies (ports/rust/Cargo.toml), so `--offline` is exact: no network.
# Profile: [profile.release] opt-level = 3 for both targets (Cargo.toml). rustc does not contract
# floating-point mul+add on either target, so no FMA asymmetry is introduced by the build. rustc does not
# invoke wasm-opt; the PATH is filtered anyway (lib.sh wasm_opt_free_path) for uniformity with C/C++.
#
# Confinement (W1): NONE claimed by this artifact. A command module's authority is its WASI import
# surface plus whatever the runner grants; under node:wasi (not a sandbox) that is stdio + args only
# when run with no preopens.
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
need cargo
need node

CRATE="$REPO_ROOT/ports/rust"
OUT="$ART/cmd/rust"
mkdir -p "$OUT"
cd "$CRATE"

TOOLCHAIN="$(rustc --version) / $(cargo --version)"
log "toolchain: $TOOLCHAIN"
rustup target list --installed 2>/dev/null | grep -qx wasm32-wasip1 || die "rust target wasm32-wasip1 not installed (operator: rustup target add wasm32-wasip1)"
CLEAN_PATH="$(wasm_opt_free_path)"

BINS=(schelling sugarscape zi_traders dga)
BIN_ARGS=(); for b in "${BINS[@]}"; do BIN_ARGS+=(--bin "$b"); done

log "wasm32-wasip1 command modules"
( repro_rustflags_export && PATH="$CLEAN_PATH" cargo build --release --offline --target wasm32-wasip1 "${BIN_ARGS[@]}" )   # lib.sh path hygiene; wasm leg only

# seam:bin pairs (the seam names follow NATIVE_AUGMENTED in native_augmented_host.mjs)
for pair in schelling:schelling sugarscape:sugarscape zi:zi_traders dga:dga; do
  seam="${pair%%:*}"; bin="${pair##*:}"
  cp "target/wasm32-wasip1/release/$bin.wasm" "$OUT/$seam.wasm"
  ok "$OUT/$seam.wasm"
done

NATIVE_BINS=""
if rebuild_native_enabled; then
  log "native release bins (same sources) -> ports/rust/target/release/"
  PATH="$CLEAN_PATH" cargo build --release --offline "${BIN_ARGS[@]}"
  for b in "${BINS[@]}"; do NATIVE_BINS="$NATIVE_BINS ports/rust/target/release/$b"; done
  ok "native bins rebuilt"
fi

BI_TOOLCHAIN="$TOOLCHAIN" \
BI_WASM_CMD="cargo build --release --offline --target wasm32-wasip1 ${BIN_ARGS[*]} with $REPRO_RUSTFLAGS_DOC" \
BI_NATIVE_CMD="cargo build --release --offline ${BIN_ARGS[*]}" \
BI_SOURCES="ports/rust/src ports/rust/Cargo.toml wasm/scripts/build-cmd-rust.sh wasm/scripts/lib.sh" BI_NATIVE_BINS="$NATIVE_BINS" \
  write_build_info rust "$OUT"
