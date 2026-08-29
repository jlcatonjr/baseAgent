#!/usr/bin/env bash
# END-TO-END composition (run IN the Linux VM): build the wasmtime component-host, then run it INSIDE
# the Layer-C gates (network-namespace deny + cgroup MemoryMax). Needs wit/ + component.wasm alongside.
# Pass the sudo password as SUDO_PW=... in the environment so build-essential installs non-interactively.
set -e
cd "$(dirname "$0")"

if ! command -v cc >/dev/null 2>&1; then
  echo "[setup] installing build-essential (C toolchain) via sudo -S"
  echo "${SUDO_PW:-}" | sudo -S apt-get update -qq >/dev/null 2>&1 || true
  echo "${SUDO_PW:-}" | sudo -S DEBIAN_FRONTEND=noninteractive apt-get install -y build-essential curl >/dev/null 2>&1 || true
fi
command -v cc >/dev/null 2>&1 || { echo "  !! no C toolchain (cc) — build-essential install failed (check SUDO_PW)"; exit 3; }

if ! command -v cargo >/dev/null 2>&1 && [ ! -x "$HOME/.cargo/bin/cargo" ]; then
  echo "[setup] installing rustup"
  curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh -s -- -y >/dev/null
fi
source "$HOME/.cargo/env" 2>/dev/null || export PATH="$HOME/.cargo/bin:$PATH"

echo "[build] cargo build --release (first build compiles wasmtime, ~10-15 min)"
cargo build --release 2>&1 | tail -3
BIN=target/release/component-host

echo; echo "[A] baseline — real component under wasmtime (host OS):"
./$BIN

echo; echo "[B] INSIDE Layer-C — network-namespace (no egress) + cgroup MemoryMax=512M:"
systemd-run --user --scope -p MemoryMax=512M -q -- unshare -rn ./$BIN \
  && echo "  => the wasmtime agent ran network-isolated AND memory-capped (runtime boundary + OS sandbox composed)"
