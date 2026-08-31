#!/usr/bin/env bash
# serve/deploy/gen-signing-key.sh — generate the Ed25519 transcript-signing keypair (P1.1 / O1).
#
# RUN ONCE, IN CUSTODY, ON A TRUSTED HOST. Writes the PRIVATE key to a 0600 file OUTSIDE the repo
# (custody) and the PUBLIC key to the committed path for in-repo verification. The private key is NEVER
# committed and NEVER printed. Refuses to overwrite an existing private key (fail-closed).
#
#   bash serve/deploy/gen-signing-key.sh [PRIVATE_KEY_PATH]
#   # default PRIVATE_KEY_PATH: ~/.config/baseagent/transcript-signing.ed25519.pem
#
# After running: commit the PUBLIC key; keep the PRIVATE key in custody (ideally import it into the
# macOS Keychain / an HSM / systemd-creds and delete the on-disk file).
set -euo pipefail

PRIV="${1:-${HOME}/.config/baseagent/transcript-signing.ed25519.pem}"
PUB="serve/deploy/keys/transcript-signing.ed25519.pub"

if [ -e "$PRIV" ]; then
  echo "fail-closed: refusing to overwrite an existing private key at $PRIV" >&2
  exit 1
fi
mkdir -p "$(dirname "$PRIV")" "$(dirname "$PUB")"

python3 - "$PRIV" "$PUB" <<'PY'
import sys
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
priv_path, pub_path = sys.argv[1], sys.argv[2]
sk = Ed25519PrivateKey.generate()
with open(priv_path, "wb") as f:
    f.write(sk.private_bytes(serialization.Encoding.PEM,
                             serialization.PrivateFormat.PKCS8,
                             serialization.NoEncryption()))
with open(pub_path, "wb") as f:
    f.write(sk.public_key().public_bytes(serialization.Encoding.PEM,
                                         serialization.PublicFormat.SubjectPublicKeyInfo))
PY

chmod 600 "$PRIV"
echo "private key (CUSTODY — do NOT commit; chmod 600): $PRIV"
echo "public  key (COMMIT this):                        $PUB"
echo
echo "next:"
echo "  git add $PUB && git commit -m 'chore: commit transcript-signing public key (P1.1)'"
echo "  keep $PRIV in custody (import into Keychain/HSM and delete the file if possible)"
