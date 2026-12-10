#!/usr/bin/env bash
# serve/deploy/sign-all-transcripts.sh — sign every captured on-target transcript (P1.1 / O1 exec).
#
# RUN ON TARGET, UNDER A RECORDED C-5 CLEARANCE, WITH THE CUSTODY KEY. For each `*.txt` in the transcript
# dir that has no `.sig.json` sidecar yet, calls the signing CLI (which keeps the key off argv, uses a
# CSPRNG nonce, and is fail-closed). Already-signed transcripts are skipped. Then verify with
# verify-signed-battery.sh.
#
#   CLEARANCE_ID=<recorded C-5 id> [KEY_FILE=~/.config/baseagent/transcript-signing.ed25519.pem] \
#     bash serve/deploy/sign-all-transcripts.sh
set -euo pipefail

KEY="${KEY_FILE:-${HOME}/.config/baseagent/transcript-signing.ed25519.pem}"
DIR="${TRANSCRIPT_DIR:-serve/deploy/transcripts}"
: "${CLEARANCE_ID:?fail-closed: set CLEARANCE_ID to the recorded C-5 clearance id}"

[ -f "$KEY" ] || { echo "fail-closed: custody key not found at $KEY (set KEY_FILE)" >&2; exit 1; }
[ -d "$DIR" ] || { echo "fail-closed: transcript dir not found: $DIR" >&2; exit 1; }

shopt -s nullglob
signed=0 skipped=0
for t in "$DIR"/*.txt; do
  if [ -e "$t.sig.json" ]; then
    echo "skip (already signed): $t"; skipped=$((skipped + 1)); continue
  fi
  python3 -m serve.deploy.sign_transcript --transcript "$t" --key-file "$KEY" --clearance-id "$CLEARANCE_ID"
  signed=$((signed + 1))
done

echo
echo "signed $signed, skipped $skipped (already signed)."
echo "verify: bash serve/deploy/verify-signed-battery.sh"
