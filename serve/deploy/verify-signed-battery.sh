#!/usr/bin/env bash
# serve/deploy/verify-signed-battery.sh — render the SIGNED acceptance battery (P1.1).
#
# Safe to run anywhere with the repo + the committed public key. A gate greens ONLY when its transcript
# carries a valid Ed25519 signature verified against the committed public key (a forged marker or an
# unsigned/tampered transcript does NOT green). With no committed key / no signed transcripts it prints
# 0 green — the honest state. T6 + host-as-TCB stay bounded, never closed.
set -euo pipefail

python3 - <<'PY'
from serve.deploy.acceptance_battery import battery_with_signed_transcripts, PUBLIC_KEY_PATH
import os
b = battery_with_signed_transcripts()
print(b.render())
print(f"\nsigned green: {b.green_count()}/{len(b.gates)}"
      f"   (public key {'present' if os.path.exists(PUBLIC_KEY_PATH) else 'ABSENT — commit it first'}: {PUBLIC_KEY_PATH})")
PY
