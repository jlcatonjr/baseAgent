#!/usr/bin/env bash
# serve/deploy/verify-signed-battery.sh — render the SIGNED acceptance battery (P1.1).
#
# Safe to run anywhere with the repo + the committed public key. A gate greens ONLY when its transcript
# carries a valid Ed25519 signature verified against the committed public key (a forged marker or an
# unsigned/tampered transcript does NOT green). With no committed key / no signed transcripts it prints
# 0 green — the honest state. T6 + host-as-TCB stay bounded, never closed.
set -euo pipefail

# Optional: set CLEARANCE_ID to REQUIRE each sidecar be bound to that recorded C-5 clearance — a green
# then means "validly signed AND bound to clearance X" (sidecars bound to any other id go not-green).
python3 - <<'PY'
import os
from serve.deploy.acceptance_battery import battery_with_signed_transcripts, PUBLIC_KEY_PATH
cid = os.environ.get("CLEARANCE_ID") or None
b = battery_with_signed_transcripts(expected_clearance_id=cid)
print(b.render())
print(f"\nsigned green: {b.green_count()}/{len(b.gates)}"
      f"   (public key {'present' if os.path.exists(PUBLIC_KEY_PATH) else 'ABSENT — commit it first'}: {PUBLIC_KEY_PATH};"
      f" clearance binding: {cid if cid else 'OFF — set CLEARANCE_ID to enforce'})")
PY
