#!/usr/bin/env bash
# END-TO-END composition (run IN the Linux VM): build the wasmtime component-host, then run it INSIDE
# the Layer-C gates (network-namespace deny + cgroup MemoryMax). Needs wit/ + component.wasm alongside.
set -e
cd "$(dirname "$0")"
if ! command -v cargo >/dev/null 2>&1; then
  echo "[setup] installing rustup (one-time, ~2 min) + build-essential"
  sudo apt-get update -qq && sudo apt-get install -y -qq build-essential curl || true
  curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh -s -- -y >/dev/null
fi
source "$HOME/.cargo/env" 2>/dev/null || export PATH="$HOME/.cargo/bin:$PATH"
echo "[build] cargo build --release (first build compiles wasmtime, ~10-15 min)"
cargo build --release 2>&1 | tail -2
BIN="target/release/component-host"
echo; echo "[A] baseline — real component under wasmtime (host OS):"
./$BIN
echo; echo "[B] INSIDE Layer-C — network-namespace (no egress) + cgroup MemoryMax=512M:"
systemd-run --user --scope -p MemoryMax=512M -q -- unshare -rn ./$BIN \
  && echo "  => the wasmtime agent ran network-isolated AND memory-capped (runtime boundary + OS sandbox composed)"
