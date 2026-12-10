#!/usr/bin/env bash
# build-inguest-rust.sh — the Rust IN-GUEST model components (pairs rust-schelling, rust-sugarscape, rust-zi;
# plan tmp/by-week/2026-W40/wasm-inguest-rust.plan.md). World baseagent:model/model-guest (wit-model/).
#
#   bash wasm/scripts/build-inguest-rust.sh [seam ...]     # default: schelling sugarscape zi
#
# Per seam: cargo builds wasm/rust-inguest/ (path dep on ports/rust, zero registry deps, --offline) with the seam's
# feature to a wasm32-wasip1 reactor core -> inguest-common.sh inguest_component <out> <seam> rust: `wasm-tools
# component new` with the preview1 REACTOR adapter ($ADAPTER, or /opt/wasm/... as a read-only fallback) -> validate
# -> IMPORTS.<seam>.wit (`wasm-tools component wit`; W5: the surface is read off the binary) -> the import-policy
# check against the pinned rust set in wasm/allowlists/component-model-guest.json (a violation fails the build) ->
# `jco transpile --instantiation async` into transpiled/<seam>/.
# Output: wasm/wasm-artifacts/inguest/rust/{<seam>.core.wasm, <seam>.component.wasm, IMPORTS.<seam>.wit,
# transpiled/<seam>/, SHA256SUMS, BUILD-INFO.json}.
#
# Bindings: src/bindings.rs is regenerated here by the local `wit-bindgen rust` CLI (--runtime-path crate::rt), so
# the `wit-bindgen` crate is not needed. It is git-ignored (wasm/.gitignore), as is the crate's target/. The CLI is
# PINNED (WIT_BINDGEN_PIN): src/rt.rs hand-supplies the runtime items the generated code calls, so a different
# wit-bindgen version may change that runtime ABI; the build fails unless `wit-bindgen --version` reports the pin. Local tools only; no network. Confinement (W1): none claimed by the build;
# the import surface it records is the Layer 1/2 evidence, the engine (V8 / wasmtime) is Layer 3.
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
source "$(dirname "${BASH_SOURCE[0]}")/inguest-common.sh"
need cargo; need wasm-tools; need wit-bindgen; need jco; need node
rustup target list --installed 2>/dev/null | grep -qx wasm32-wasip1 || die "rust target wasm32-wasip1 not installed"

WIT_BINDGEN_PIN="0.61.1"                         # src/rt.rs depends on this version's runtime ABI (header)
WB_VER="$(wit-bindgen --version 2>/dev/null | awk '{print $2}')"
[ "$WB_VER" = "$WIT_BINDGEN_PIN" ] || die "wit-bindgen version '$WB_VER' != pinned $WIT_BINDGEN_PIN (src/rt.rs depends on its runtime ABI; re-pin deliberately here + README; do not loosen)"
ok "wit-bindgen $WB_VER (pinned)"

CRATE="$WASM_DIR/rust-inguest"
OUT="$ART/inguest/rust"
SEAMS=("$@"); [ ${#SEAMS[@]} -gt 0 ] || SEAMS=(schelling sugarscape zi)
mkdir -p "$OUT/transpiled"

AD="$ADAPTER"; [ -f "$AD" ] || AD=/opt/wasm/wasi_snapshot_preview1.reactor.wasm   # recorded in BUILD-INFO
[ -f "$AD" ] || die "no preview1 reactor adapter at \$ADAPTER ($ADAPTER) or /opt/wasm"

log "generate Rust bindings for world model-guest (wit-bindgen rust, wit-model/)"
wit-bindgen rust "$REPO_ROOT/wit-model" --world model-guest --runtime-path crate::rt --out-dir "$CRATE/src" >/dev/null
mv "$CRATE/src/model_guest.rs" "$CRATE/src/bindings.rs" && ok "src/bindings.rs"

CLEAN_PATH="$(wasm_opt_free_path)"
log "unit tests (native host target): ASK line -> typed"
( cd "$CRATE" && PATH="$CLEAN_PATH" cargo test --offline --quiet --features schelling 2>&1 | tail -3 )

for seam in "${SEAMS[@]}"; do
  case "$seam" in schelling|sugarscape|zi) ;; *) die "unknown seam '$seam' (schelling | sugarscape | zi)";; esac
  log "[$seam] cargo build --release --offline --target wasm32-wasip1 --features $seam"
  # repro_rustflags_export (lib.sh): ports/rust is a path dependency OUTSIDE this crate, so without the remap its
  # panic-location file names are recorded absolute (the checkout path). Scoped to this subshell (wasm leg only).
  ( cd "$CRATE" && repro_rustflags_export && PATH="$CLEAN_PATH" cargo build --release --offline --target wasm32-wasip1 --features "$seam" --quiet )
  cp "$CRATE/target/wasm32-wasip1/release/rust_inguest_model.wasm" "$OUT/$seam.core.wasm"
  inguest_component "$OUT" "$seam" rust
done

BI_TOOLCHAIN="$(rustc --version) / $(cargo --version); $(wit-bindgen --version); $(wasm-tools --version); jco $(jco --version); adapter $(basename "$AD") sha256 $(shasum -a 256 "$AD" | cut -c1-16)" \
BI_WASM_CMD="wit-bindgen rust wit-model --world model-guest --runtime-path crate::rt; cargo build --release --offline --target wasm32-wasip1 --features <seam> with $REPRO_RUSTFLAGS_DOC; wasm-tools component new --adapt wasi_snapshot_preview1=reactor" \
BI_NATIVE_CMD="cargo build --release --offline (ports/rust; not rebuilt here)" \
BI_SOURCES="wasm/rust-inguest/src wasm/rust-inguest/Cargo.toml ports/rust/src ports/rust/Cargo.toml wit-model/baseagent-model.wit wasm/scripts/build-inguest-rust.sh wasm/scripts/inguest-common.sh wasm/scripts/lib.sh wasm/allowlists/component-model-guest.json experiments/battery/compare_common.mjs" \
  write_build_info rust-inguest "$OUT"
