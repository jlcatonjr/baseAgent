#!/usr/bin/env bash
# END-TO-END composition (run IN the Linux VM): build the wasmtime component-host, then run it INSIDE
# the Layer-C gates (network-namespace deny + cgroup MemoryMax). Needs wit/ + component.wasm alongside.
# Pass the sudo password as SUDO_PW=... in the environment so build-essential installs non-interactively.
set -e
cd "$(dirname "$0")"
rm -rf wit deps   # remove any stale wit/ dir left by earlier (path-based) runs — WIT is now inlined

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

echo "  bindgen mode in shipped source: $(grep -oE 'inline:|path: *"wit"' src/main.rs | head -1)"
# The VM clock is ~7 days behind, so source files land with future mtimes and cargo's fingerprint
# cache can reuse a STALE compile of a previous source. Force a rebuild of just our crate (wasmtime
# deps stay cached), so the shipped source is always what's built.
cargo clean -p linux-e2e 2>/dev/null || true
echo "[build] cargo build --release (wasmtime cached after first run; our crate ~1-2 min)"
cargo build --release 2>&1 | tee /tmp/build.log | tail -6
BIN=target/release/component-host
if [ ! -x "$BIN" ]; then
  echo "  !! BUILD FAILED — full diagnostics:"
  echo "  rustc: $(rustc --version 2>/dev/null)"
  echo "  wasmtime resolved: $(grep -A1 'name = "wasmtime"' Cargo.lock 2>/dev/null | grep version | head -1)"
  echo "  --- errors ---"
  grep -nE "^error|-->|cannot find|expected|not (found|referenced)|no such|unresolved" /tmp/build.log | head -30
  echo "  --- bindgen block actually compiled (src/main.rs lines 5-12) ---"; sed -n '5,12p' src/main.rs
  echo "  --- stale wit/ present? ---"; ls -la wit 2>/dev/null || echo "  (no wit/ dir — good)"
  exit 4
fi

echo; echo "[A] baseline — real component under wasmtime (host OS):"
./$BIN

echo; echo "[B] INSIDE Layer-C — network-namespace (no egress) + cgroup MemoryMax=512M:"
systemd-run --user --scope -p MemoryMax=512M -q -- unshare -rn ./$BIN \
  && echo "  => the wasmtime agent ran network-isolated AND memory-capped (runtime boundary + OS sandbox composed)"
