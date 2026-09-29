#!/usr/bin/env bash
# wasm/scripts/lib.sh — shared helpers for the gate-clearing scripts. Source, don't execute.
set -euo pipefail

# repo root = two levels up from this file (wasm/scripts/ -> repo)
REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
WASM_DIR="$REPO_ROOT/wasm"
ART="$WASM_DIR/wasm-artifacts"

# rustup installs cargo-component / wasm-tools / wit-bindgen into ~/.cargo/bin, which it adds to your
# shell PROFILE — but a non-login shell running these scripts won't have sourced that. Put it on PATH
# here so every build script finds the tools regardless of how the shell was started. (This was the
# cause of the first run's "cargo ABSENT" + instant rust/ccpp failure.)
[ -f "$HOME/.cargo/env" ] && . "$HOME/.cargo/env"
case ":$PATH:" in *":$HOME/.cargo/bin:"*) ;; *) [ -d "$HOME/.cargo/bin" ] && PATH="$HOME/.cargo/bin:$PATH";; esac
# The npm tools (jco, componentize-js) are installed into a USER-OWNED prefix, never a system one
# (00-install-toolchain.sh: `npm install -g --prefix "$NPM_PREFIX"`); put its bin dir on PATH too.
: "${NPM_PREFIX:=$HOME/.local}"
case ":$PATH:" in *":$NPM_PREFIX/bin:"*) ;; *) [ -d "$NPM_PREFIX/bin" ] && PATH="$NPM_PREFIX/bin:$PATH";; esac
export PATH NPM_PREFIX

# Single source of truth for the user-owned toolchain paths (no /opt, no sudo). Every build-*.sh and
# the installer read these; override by exporting WASI_SDK / ADAPTER before running a script.
: "${WASI_SDK:=$HOME/.local/wasi-sdk}"                                           # wasi-sdk 24.0 root
: "${ADAPTER:=$HOME/.local/share/wasm/wasi_snapshot_preview1.reactor.wasm}"      # wasmtime v26.0.0 reactor adapter
export WASI_SDK ADAPTER

c_reset=$'\033[0m'; c_ok=$'\033[32m'; c_warn=$'\033[33m'; c_err=$'\033[31m'; c_dim=$'\033[2m'
log()  { printf '%s==>%s %s\n' "$c_dim" "$c_reset" "$*"; }
ok()   { printf '%s  ok%s %s\n' "$c_ok" "$c_reset" "$*"; }
warn() { printf '%swarn%s %s\n' "$c_warn" "$c_reset" "$*"; }
die()  { printf '%s err%s %s\n' "$c_err" "$c_reset" "$*" >&2; exit 1; }

have() { command -v "$1" >/dev/null 2>&1; }
need() { have "$1" || die "missing '$1' — run wasm/scripts/00-install-toolchain.sh first"; }

# print "name version" if present, else "name ABSENT"
ver() {
  local bin="$1"; shift
  if have "$bin"; then printf '  %-16s %s\n' "$bin" "$("$@" 2>&1 | head -1)"; else printf '  %-16s %sABSENT%s\n' "$bin" "$c_warn" "$c_reset"; fi
}

os_id()   { uname -s | tr '[:upper:]' '[:lower:]'; }     # darwin | linux
arch_id() { case "$(uname -m)" in arm64|aarch64) echo arm64;; x86_64|amd64) echo x86_64;; *) uname -m;; esac; }
