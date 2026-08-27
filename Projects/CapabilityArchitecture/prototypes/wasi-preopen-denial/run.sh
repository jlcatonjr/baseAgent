#!/usr/bin/env bash
# OPERATOR OUT-OF-BAND run harness for the WASI preopen proof-of-denial prototype.
#
# Run this in an UNCONFINED scratch shell: the macOS Seatbelt operating-team confinement in the
# agent session denies the rustup/wasmtime installs and $HOME writes this needs. This script is
# NOT meant to run inside the confined Claude Code Bash tool.
#
# It builds a throwaway WASI guest, preopens EXACTLY ONE directory, runs the guest under wasmtime,
# and prints which writes the runtime allowed. Guardrail: concept-denial mechanism only — no
# metalanguage or baseAgent reference implementation is built.
set -euo pipefail

here="$(cd "$(dirname "$0")" && pwd)"

# --- prerequisites (install unconfined if missing) --------------------------------------------
#   rustup + cargo : https://rustup.rs
#   wasm target    : rustup target add wasm32-wasip1
#   wasmtime       : https://wasmtime.dev  (curl https://wasmtime.dev/install.sh -sSf | bash)
command -v cargo    >/dev/null || { echo "cargo not found — install rustup (https://rustup.rs)"; exit 2; }
command -v wasmtime >/dev/null || { echo "wasmtime not found — https://wasmtime.dev"; exit 2; }

rustup target add wasm32-wasip1
( cd "$here/guest" && cargo build --release --target wasm32-wasip1 )

# --- prepare exactly ONE preopened directory --------------------------------------------------
# Nothing outside ./sandbox is nameable by the guest. We deliberately do NOT create ./outside;
# even if it existed on the host, it is not preopened, so the guest cannot reach it.
rm -rf "$here/sandbox" && mkdir -p "$here/sandbox"

echo "== Running guest under wasmtime with a SINGLE preopen (host ./sandbox -> guest /sandbox) =="
# --dir HOST::GUEST grants the guest ONLY this directory. No other preopen, no ambient fs.
wasmtime run \
  --dir "$here/sandbox::/sandbox" \
  "$here/guest/target/wasm32-wasip1/release/guest.wasm"

echo
echo "PASS iff: [in-preopen] ALLOWED and [out-preopen] DENIED."
echo "If [out-preopen] printed WROTE/ESCAPE, the boundary did NOT hold on this engine/version — report it."
