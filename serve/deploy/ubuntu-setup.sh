#!/usr/bin/env bash
# serve/deploy/ubuntu-setup.sh — RUN ON YOUR LOCAL UBUNTU MACHINE. Does Parts A+B of the handoff plan:
# (A) verify the reference (test suite), (B) install the toolchain, run every on-target gate runner on
# THIS machine, capture transcripts, and print the acceptance battery from your own evidence. Part C (the
# production build-out) is manual + decision-gated — see serve/deploy/HANDOFF-ubuntu.md.
# Idempotent; safe to re-run. Needs sudo (for apt) + internet. Closes nothing — T6/host-TCB stay permanent.
set -uo pipefail
cd "$(dirname "$0")/../.."          # repo root
echo "=== baseAgent Ubuntu setup — $(uname -srm) | $(python3 -V 2>&1) ==="

echo ""; echo "== Part A: verify the reference implementation =="
python3 -m pytest tests/ -q || { echo "!! tests failed — stop and investigate before deploying"; exit 1; }
echo "  (233 passed with agentteams installed; 229 passed + 4 skipped without it — both are fine)"

echo ""; echo "== Part B.1: install the toolchain the security tiers need =="
if ! command -v bwrap >/dev/null 2>&1 || ! command -v gcc >/dev/null 2>&1; then
  echo "-- apt: bubblewrap + build-essential + curl (sudo) --"
  sudo apt-get update -qq && sudo apt-get install -y bubblewrap build-essential curl
fi
if ! command -v cargo >/dev/null 2>&1; then
  echo "-- rustup (minimal) --"
  curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh -s -- -y --profile minimal
fi
. "$HOME/.cargo/env" 2>/dev/null || export PATH="$HOME/.cargo/bin:$PATH"
if ! command -v wasmtime >/dev/null 2>&1; then
  echo "-- wasmtime standalone CLI --"
  curl https://wasmtime.dev/install.sh -sSf | bash
fi
export PATH="$HOME/.wasmtime/bin:$PATH"
echo "  cargo: $(cargo --version 2>&1 | head -1) | wasmtime: $(wasmtime --version 2>&1 | head -1)"
# the SV runner locates the wasmtime CLI under /tmp — place a copy there
WT_BIN="$(command -v wasmtime || echo "$HOME/.wasmtime/bin/wasmtime")"
mkdir -p /tmp/wtcli && cp -f "$WT_BIN" /tmp/wtcli/wasmtime 2>/dev/null || true

echo ""; echo "== Part B.2: run each on-target gate on THIS machine, capture transcripts =="
T="serve/deploy/transcripts/local"; mkdir -p "$T"
run() { echo "-- $1 --"; bash "$2" 2>&1 | tee "$T/$3" | tail -3; }
run "Layer-C (netns/bwrap/cgroup)"      serve/deploy/vm-ontarget-layerc.sh   2026-08-29-layerc-ontarget.txt
run "Egress (deny/sole-egress/controls)" serve/deploy/vm-ontarget-egress.sh   2026-08-29-egress-ontarget.txt
run "WT-fuel (wasmtime CLI)"            serve/deploy/vm-ontarget-wasmtime.sh 2026-08-29-wt-fuel-ontarget.txt
echo "-- WT-memory (wt-limits: cargo build + run, ~3 min first time) --"
( cd serve/deploy/wt-limits && cargo run --release ) 2>&1 | tee "$T/2026-08-29-wt-memory-ontarget.txt" | tail -4
run "SV per-tenant isolation"           serve/deploy/vm-ontarget-sv.sh       2026-08-29-sv-ontarget.txt
run "SC verify-pins"                    serve/deploy/vm-ontarget-sc.sh       2026-08-29-sc-ontarget.txt

echo ""; echo "== acceptance battery — from YOUR machine's captured transcripts =="
python3 - "$T" <<'PY'
import sys
from serve.deploy.acceptance_battery import battery_with_recorded_transcripts
b = battery_with_recorded_transcripts(sys.argv[1])
verdicts = b.run()
print(f"green: {b.green_count()}/{len(b.gates)}  (captured on THIS Linux machine)")
for v in verdicts:
    print(f"  [{v.verdict:9}] {v.gate_id}")
print("\npending gates are NOT capability gaps: TEL needs a real OTel/SIEM sink; EG-G4 is the W8")
print("address-space exclusion (operator-OOB). T6 and host-as-TCB stay permanent. See HANDOFF-ubuntu.md Part C.")
PY
echo ""; echo "=== Parts A+B done. Next: serve/deploy/HANDOFF-ubuntu.md Part C (the production build-out). ==="
