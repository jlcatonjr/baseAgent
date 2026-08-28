#!/usr/bin/env bash
# 00-install-toolchain.sh — clear the HARD GATE: install every WASM toolchain the authoring sandbox
# blocked, so the Route-W builds can run. Idempotent (skips what's already present). Run it yourself:
#
#   bash wasm/scripts/00-install-toolchain.sh          # install what's missing
#   bash wasm/scripts/00-install-toolchain.sh --check  # only verify + print versions, install nothing
#
# Installs: rustup + wasm32 targets + cargo-component, wasm-tools, the WASI reactor adapter,
# jco + componentize-js (npm global), and wasi-sdk (for the C/C++ guest). Pinned to the versions the
# three BUILD.md runbooks name (co-evolving set — keep them pinned together; audit O4).
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"

CARGO_COMPONENT_VER=0.13.2
WASM_TOOLS_VER=1.220.0
JCO_VER=1.4.0
COMPONENTIZE_JS_VER=0.10.0
WASI_SDK_VER=24          # wasi-sdk-24  -> dirs use 24.0
WASMTIME_ADAPTER_VER=v26.0.0
WASI_SDK_ROOT="${WASI_SDK:-/opt/wasi-sdk}"
ADAPTER_PATH="${ADAPTER:-/opt/wasm/wasi_snapshot_preview1.reactor.wasm}"

CHECK_ONLY=0; [ "${1:-}" = "--check" ] && CHECK_ONLY=1

verify() {
  log "toolchain versions"
  ver rustc rustc --version
  ver cargo cargo --version
  ver cargo-component cargo-component --version
  ver wasm-tools wasm-tools --version
  ver wit-bindgen wit-bindgen --version
  ver node node --version
  ver jco jco --version
  ver npm npm --version
  printf '  %-16s %s\n' "wasi-sdk" "$( [ -x "$WASI_SDK_ROOT/bin/clang" ] && "$WASI_SDK_ROOT/bin/clang" --version | head -1 || echo "ABSENT ($WASI_SDK_ROOT)")"
  printf '  %-16s %s\n' "wasi-adapter" "$( [ -f "$ADAPTER_PATH" ] && echo "$ADAPTER_PATH" || echo "ABSENT ($ADAPTER_PATH)")"
}

if [ "$CHECK_ONLY" = 1 ]; then verify; exit 0; fi

OS="$(os_id)"; ARCH="$(arch_id)"
log "installing for $OS/$ARCH (this modifies your machine; Ctrl-C to abort)"

# --- Rust + cargo-component + wasm-tools + targets --------------------------------------------------
if ! have rustc; then
  log "installing rustup (Rust toolchain)"
  curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh -s -- -y
  # shellcheck disable=SC1091
  source "$HOME/.cargo/env"
else ok "rust present"; fi
have cargo || { [ -f "$HOME/.cargo/env" ] && source "$HOME/.cargo/env"; }

log "rustup wasm targets (wasip2 primary, wasip1 fallback)"
rustup target add wasm32-wasip2 wasm32-wasip1 2>/dev/null || warn "add the wasm32 targets manually if this rustup lacks them"

have cargo-component || { log "cargo install cargo-component@$CARGO_COMPONENT_VER"; cargo install cargo-component --version "$CARGO_COMPONENT_VER" --locked; }
have wasm-tools     || { log "cargo install wasm-tools@$WASM_TOOLS_VER";           cargo install wasm-tools --version "$WASM_TOOLS_VER" --locked; }
have wit-bindgen    || { log "cargo install wit-bindgen-cli (C guest bindings)";    cargo install wit-bindgen-cli --locked; }

# --- node tools: jco + componentize-js -------------------------------------------------------------
need node
if ! have jco; then
  log "npm -g jco@$JCO_VER + componentize-js@$COMPONENTIZE_JS_VER"
  npm install -g "@bytecodealliance/jco@$JCO_VER" "@bytecodealliance/componentize-js@$COMPONENTIZE_JS_VER"
else ok "jco present"; fi

# --- WASI reactor adapter (for the wasip1 + C/C++ component-new path) -------------------------------
if [ ! -f "$ADAPTER_PATH" ]; then
  log "downloading WASI reactor adapter ($WASMTIME_ADAPTER_VER)"
  sudo mkdir -p "$(dirname "$ADAPTER_PATH")" 2>/dev/null || mkdir -p "$(dirname "$ADAPTER_PATH")"
  url="https://github.com/bytecodealliance/wasmtime/releases/download/$WASMTIME_ADAPTER_VER/wasi_snapshot_preview1.reactor.wasm"
  curl -sSL "$url" -o "$ADAPTER_PATH" || warn "adapter download failed — fetch $url manually to $ADAPTER_PATH"
else ok "wasi adapter present"; fi

# --- wasi-sdk (C/C++ guest) ------------------------------------------------------------------------
if [ ! -x "$WASI_SDK_ROOT/bin/clang" ]; then
  case "$OS" in
    darwin) sdk_asset="wasi-sdk-${WASI_SDK_VER}.0-${ARCH}-macos.tar.gz" ;;
    linux)  sdk_asset="wasi-sdk-${WASI_SDK_VER}.0-${ARCH}-linux.tar.gz" ;;
    *) die "unsupported OS '$OS' for auto wasi-sdk install — see https://github.com/WebAssembly/wasi-sdk/releases" ;;
  esac
  url="https://github.com/WebAssembly/wasi-sdk/releases/download/wasi-sdk-${WASI_SDK_VER}/${sdk_asset}"
  log "downloading wasi-sdk: $url"
  tmp="$(mktemp -d)"
  if curl -sSL "$url" -o "$tmp/sdk.tar.gz"; then
    sudo mkdir -p "$WASI_SDK_ROOT" 2>/dev/null || mkdir -p "$WASI_SDK_ROOT"
    tar -xzf "$tmp/sdk.tar.gz" -C "$tmp"
    src="$(find "$tmp" -maxdepth 1 -type d -name 'wasi-sdk-*' | head -1)"
    { sudo cp -R "$src"/. "$WASI_SDK_ROOT"/ 2>/dev/null || cp -R "$src"/. "$WASI_SDK_ROOT"/; }
    ok "wasi-sdk -> $WASI_SDK_ROOT"
  else
    warn "wasi-sdk asset name may differ for this release/arch — install manually from the releases page and set WASI_SDK=$WASI_SDK_ROOT"
  fi
  rm -rf "$tmp"
else ok "wasi-sdk present"; fi

echo; verify
echo
ok "toolchain ready. Next: bash wasm/scripts/run-all.sh   (or build-{rust,ccpp,endojs}.sh individually)"
echo "   export WASI_SDK=$WASI_SDK_ROOT ADAPTER=$ADAPTER_PATH   # if you used non-default paths"
