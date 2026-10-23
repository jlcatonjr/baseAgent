#!/usr/bin/env bash
# build-rust.sh — build + validate + conformance-test the Rust augmented-agent component (Route-W).
# Mirrors wasm/rust/BUILD.md. Run after 00-install-toolchain.sh.
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
need cargo-component; need wasm-tools; need jco; need node

cd "$WASM_DIR/rust"
log "confirm the WIT copy has not drifted from the frozen contract"
diff <(tail -n +12 wit/baseagent-abm.wit) "$REPO_ROOT/wit/baseagent-abm.wit" \
  && ok "WIT copy matches frozen contract" || die "WIT copy drifted — re-sync from $REPO_ROOT/wit/baseagent-abm.wit"

mkdir -p "$ART"
log "cargo component build (wasip2 primary, wasip1 fallback)"
if cargo component build --release --target wasm32-wasip2; then
  src="target/wasm32-wasip2/release/rust_augmented_agent.wasm"
else
  warn "wasip2 build failed; trying wasip1 + adapter"
  cargo component build --release --target wasm32-wasip1
  src="target/wasm32-wasip1/release/rust_augmented_agent.wasm"
fi
cp "$src" "$ART/rust-augmented.component.wasm"; ok "component -> $ART/rust-augmented.component.wasm"

log "GATE (Level-2): world-binding via wasm-tools (NOT node)"
wasm-tools validate --features component-model "$ART/rust-augmented.component.wasm" && ok "world-binding valid"
wasm-tools component wit "$ART/rust-augmented.component.wasm" | sed -n '1,40p'

log "transpile for node, then run the frozen conformance harness on the artifact"
rm -rf "$ART/rust-augmented-transpiled"   # no stale cores from an earlier build are hashed into the record
jco transpile "$ART/rust-augmented.component.wasm" --instantiation async -o "$ART/rust-augmented-transpiled"
node "$WASM_DIR/harness/run-component.mjs" "$ART/rust-augmented-transpiled"

# Provenance record (2026-10-23): in this build's own transpiled dir, so no record claims another build's files in the
# shared drop-zone; root artifacts via BI_EXTRA_WASM. Checked by wasm/scripts/check-artifacts-fresh.mjs.
BI_TOOLCHAIN="$(cargo component --version 2>/dev/null); $(rustc --version); $(wasm-tools --version); jco $(jco --version); wasm/rust/Cargo.lock (gitignored) sha256 $( [ -f "$WASM_DIR/rust/Cargo.lock" ] && shasum -a 256 "$WASM_DIR/rust/Cargo.lock" | cut -d' ' -f1 || echo absent)" \
BI_WASM_CMD="cargo component build --release (target from the build: $src); jco transpile --instantiation async" \
BI_SOURCES="wasm/rust/src/lib.rs wasm/rust/Cargo.toml wasm/rust/wit/baseagent-abm.wit wit/baseagent-abm.wit wasm/scripts/build-rust.sh wasm/scripts/lib.sh" \
BI_EXTRA_WASM="$ART/rust-augmented.component.wasm" \
  write_build_info rust-augmented "$ART/rust-augmented-transpiled"
