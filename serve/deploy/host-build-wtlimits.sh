#!/usr/bin/env bash
# serve/deploy/host-build-wtlimits.sh — RUN ON THE MAC. Builds the wt-limits Rust/wasmtime program on
# the VM and captures the WT resource-limit gates (fuel runaway trapped + StoreLimits memory-bomb
# contained) ON TARGET. Re-applies the VM DNS fix, installs rustup if needed, scp's the wt-limits crate,
# and runs `cargo run --release`. Reads VM creds from .env. Closes nothing — T6/host-TCB stay permanent.
set -uo pipefail
cd "$(dirname "$0")/../.."
[ -f .env ] || { echo "no .env at repo root"; exit 2; }
set -a; . ./.env; set +a
: "${testLinux_USERNAME:?}"; : "${testLinux_PASSWORD:?}"
SSH="sshpass -p $testLinux_PASSWORD ssh -p 2222 -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o ServerAliveInterval=30"
SCP="sshpass -p $testLinux_PASSWORD scp -P 2222 -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null"

echo "=== [mac] tar the wt-limits crate ==="
tar -C serve/deploy -cf /tmp/wt-limits.tar wt-limits && echo "  packed serve/deploy/wt-limits -> /tmp/wt-limits.tar"
$SCP /tmp/wt-limits.tar "$testLinux_USERNAME"@127.0.0.1:/tmp/ && echo "  copied to VM:/tmp/"

echo "=== [vm] ensure DNS, install rustup (if needed), build + run wt-limits ==="
$SSH "$testLinux_USERNAME"@127.0.0.1 "SUDO_PW='$testLinux_PASSWORD' bash -s" <<'REMOTE'
set -uo pipefail
# 1) make sure DNS resolves (the fix is not persistent) so cargo can reach crates.io
getent hosts static.crates.io >/dev/null 2>&1 || {
  echo "$SUDO_PW" | sudo -S bash -c 'printf "nameserver 10.0.2.3\nnameserver 1.1.1.1\nnameserver 8.8.8.8\n" > /etc/resolv.conf' 2>/dev/null
  echo "  (re-applied DNS fix)"
}
# 2) rust toolchain
if ! command -v cargo >/dev/null 2>&1; then
  echo "-- installing rustup (this takes ~1-2 min) --"
  curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh -s -- -y --profile minimal >/dev/null 2>&1 || { echo "rustup install FAILED"; exit 2; }
fi
. "$HOME/.cargo/env" 2>/dev/null || export PATH="$HOME/.cargo/bin:$PATH"
echo "  cargo: $(cargo --version 2>&1) | rustc: $(rustc --version 2>&1)"
# 3) build + run wt-limits (cargo fetches wasmtime 48 + deps; ~3-8 min on first build)
cd /tmp && rm -rf wt-limits && tar xf wt-limits.tar && cd wt-limits
echo "-- cargo run --release (first build fetches + compiles wasmtime 48; please wait) --"
CARGO_HOME="$HOME/.cargo" cargo run --release 2>&1 | tail -20
echo ""
echo "=== end wt-limits run ==="
REMOTE
