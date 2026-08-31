#!/usr/bin/env bash
# serve/deploy/vm-ontarget-tel.sh — capture the TEL-ledger-export-live gate on-target (O2).
#
# WHERE: run INSIDE the Linux VM (or any Linux host with python3 + this repo). It stands up a REAL
# separate-process socket sink on loopback, drives serve.telemetry.LedgerExporter against it, and proves
# fail-closed + at-least-once + cursor-based no-duplicate re-ship. Localhost-only — needs NO off-box
# egress, so it runs even with the egress lockdown in force. The green marker is written to the
# transcript ONLY if every phase passes (fail-closed).
#
# Honest scope: the bundled collector is a real SEPARATE process over a real socket (enough to exercise
# the live export path), NOT a central SIEM. Production points SocketLedgerSink at your real collector.
# T6 + host-as-TCB stay bounded, never closed.
set -euo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$REPO"
export PYTHONPATH="$REPO${PYTHONPATH:+:$PYTHONPATH}"

echo "=== baseAgent TEL on-target capture — $(uname -srm) ==="
python3 -m serve.deploy.tel_capture --transcript "serve/deploy/transcripts/2026-08-31-tel-ontarget.txt"
rc=$?

echo
echo "verify (unsigned, dev view):  python3 -c 'from serve.deploy.acceptance_battery import battery_with_recorded_transcripts as b; print(b().render())'"
echo "then SIGN under a recorded C-5 clearance (concrete id, no <placeholder>):"
echo "  CLEARANCE_ID=\"2026-08-30T22:37:22Z\" bash serve/deploy/sign-all-transcripts.sh   # or a NEW recorded id"
echo "then verify SIGNED:  CLEARANCE_ID=\"2026-08-30T22:37:22Z\" bash serve/deploy/verify-signed-battery.sh   # expect 12/13"
exit $rc
