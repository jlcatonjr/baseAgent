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

WASM_TOOLS_VER=1.220.0
WIT_BINDGEN_VER=0.61.1    # standalone CLI for the C guest — the version wasm/ccpp/guest.c is
                         # reconciled to + validated against (built a valid component in-session).
# jco + componentize-js: install CURRENT, not the old 1.4.0/0.10.0. componentize-js 0.10 fails to
# generate import wrappers for RESOURCE-based WIT interfaces (our capabilities) — the endojs
# componentize gate. Current versions (jco ≥ 1.11 / componentize-js ≥ 0.18) support resource imports.
# cargo-component is NOT pinned to an old version: 0.13.2 (the first guess) asks for the retired
# `wasm32-wasi` target and FAILS on a 2025+ rustc (which only has wasm32-wasip1/wasip2). We install
# the current cargo-component, which knows the new target names. A too-old one installed earlier is
# force-upgraded below.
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

# cargo-component: install current; force-upgrade a too-old 0.13.x (incompatible with rustc ≥ 1.82,
# it requests the retired wasm32-wasi target).
if ! have cargo-component; then
  log "cargo install cargo-component (current)"; cargo install cargo-component --locked
elif cargo-component --version 2>/dev/null | grep -qE " 0\.1[0-3]\."; then
  warn "cargo-component $(cargo-component --version) is too old for a modern rustc — force-upgrading"
  cargo install cargo-component --locked --force
else ok "cargo-component present ($(cargo-component --version))"; fi
have wasm-tools     || { log "cargo install wasm-tools@$WASM_TOOLS_VER";           cargo install wasm-tools --version "$WASM_TOOLS_VER" --locked; }
# version-aware: the C guest needs wit-bindgen-cli == $WIT_BINDGEN_VER exactly (not just "present").
if ! have wit-bindgen || ! wit-bindgen --version 2>/dev/null | grep -q " $WIT_BINDGEN_VER$"; then
  log "cargo install wit-bindgen-cli@$WIT_BINDGEN_VER (C guest bindings; --force to re-pin)"
  cargo install wit-bindgen-cli --version "$WIT_BINDGEN_VER" --locked --force
else ok "wit-bindgen $WIT_BINDGEN_VER present"; fi

# --- node tools: jco + componentize-js -------------------------------------------------------------
need node
# Preflight: a prior `sudo` run can leave ROOT-OWNED files in TWO npm locations — the cache
# (~/.npm/_cacache) and the global install dir (`npm root -g`, e.g. .../@bytecodealliance) — either of
# which makes a later non-sudo `npm install -g` fail with EACCES. Detect BOTH and print the exact fix.
poisoned=""
[ -d "$HOME/.npm/_cacache" ] && find "$HOME/.npm/_cacache" -user 0 -print -quit 2>/dev/null | grep -q . && poisoned="$HOME/.npm"
NPM_G="$(npm root -g 2>/dev/null)"
if [ -n "$NPM_G" ] && find "$NPM_G/@bytecodealliance" -user 0 -print -quit 2>/dev/null | grep -q .; then
  poisoned="$poisoned${poisoned:+ }$NPM_G/@bytecodealliance"
fi
if [ -n "$poisoned" ]; then
  die "root-owned files from an earlier sudo run will make npm fail with EACCES.
   Hand them back to you, then re-run this script WITHOUT sudo:
     sudo chown -R $(id -u):$(id -g) $poisoned"
fi
# Install/upgrade to CURRENT jco + componentize-js. Force-upgrade an old jco (< 1.11) — 1.4/0.10 can't
# componentize resource-based WIT (the endojs gate). Does not affect the validated Rust/C flow, which
# uses `jco transpile` + world-binding via wasm-tools.
jco_ver="$(jco --version 2>/dev/null || echo 0.0.0)"
jco_maj="$(echo "$jco_ver" | cut -d. -f1)"; jco_min="$(echo "$jco_ver" | cut -d. -f2)"
if ! have jco || [ "${jco_maj:-0}" -lt 1 ] || { [ "${jco_maj:-0}" -eq 1 ] && [ "${jco_min:-0}" -lt 11 ]; }; then
  log "npm -g jco + componentize-js + preview2-shim (current; resource-import support)"
  # preview2-shim is componentize-js's runtime WASI dep; installing jco + componentize-js as separate
  # top-level globals leaves it uninstalled -> "Cannot find package @bytecodealliance/preview2-shim".
  # Install all three together so they co-locate and resolve each other.
  npm install -g "@bytecodealliance/jco@latest" "@bytecodealliance/componentize-js@latest" "@bytecodealliance/preview2-shim@latest"
else ok "jco present ($jco_ver)"; fi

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
