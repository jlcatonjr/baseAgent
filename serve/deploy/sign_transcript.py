#!/usr/bin/env python3
"""serve/deploy/sign_transcript.py — OPERATOR CLI to sign a captured on-target transcript (P1.1).

⛔ RUN ON TARGET, IN CUSTODY. Produces the `<transcript>.sig.json` sidecar the acceptance battery
verifies (`serve/deploy/transcript_signing.py`). The Ed25519 PRIVATE key is custody material:

  * Pass it as a **FILE PATH** (`--key-file`) — NEVER as key material on the command line. argv is
    world-readable via `ps` and lands in shell history; a path is not the secret. An env fallback
    (`--key-env`, default `BASEAGENT_TRANSCRIPT_SIGNING_KEY`) is read once and never logged.
  * The key is NEVER printed; only the sidecar path + sha256 are emitted.
  * The nonce is CSPRNG (`secrets.token_hex`); the clearance-id must be non-empty.

Fail-closed: a missing/empty/invalid key, a missing transcript, an empty clearance-id, or an existing
sidecar (without `--force`) exits nonzero and writes **no** sidecar. Reuses
`transcript_signing.sign_transcript` — no crypto is reimplemented here.

Run from the repo root:  python -m serve.deploy.sign_transcript --transcript T.txt \
    --key-file /run/keys/transcript-signing.pem --clearance-id C5-2026-08-29-layerc
The matching PUBLIC key is committed to `serve/deploy/keys/` for in-repo verification.
"""
from __future__ import annotations

import argparse
import json
import os
import secrets
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import load_pem_private_key

from serve.deploy.transcript_signing import SIDECAR_SUFFIX, sign_transcript

KEY_ENV_DEFAULT = "BASEAGENT_TRANSCRIPT_SIGNING_KEY"


class SigningError(SystemExit):
    """Fail-closed exit: prints the reason to stderr, exits nonzero, writes no sidecar."""


def _load_private_key(key_file: str | None, key_env: str) -> Ed25519PrivateKey:
    """Load the Ed25519 private key from a FILE PATH (preferred) or, as a documented fallback, from an
    env var read once. Never accepts key material on argv. Fail-closed on any problem."""
    pem: bytes | None = None
    if key_file:
        try:
            pem = Path(key_file).read_bytes()
        except OSError:
            raise SigningError(f"fail-closed: cannot read --key-file {key_file!r}; wrote nothing")
    else:
        val = os.environ.get(key_env)
        if val:
            pem = val.encode("utf-8") if isinstance(val, str) else val
    if not pem:
        raise SigningError(f"fail-closed: no private key (use --key-file PATH or ${key_env}); wrote nothing")
    try:
        key = load_pem_private_key(pem, password=None)
    except Exception:  # never echo the key or the underlying error detail
        raise SigningError("fail-closed: private key did not load as an unencrypted PEM; wrote nothing")
    if not isinstance(key, Ed25519PrivateKey):
        raise SigningError("fail-closed: key is not an Ed25519 private key; wrote nothing")
    return key


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Sign an on-target transcript (P1.1). Key never in argv.")
    ap.add_argument("--transcript", required=True, help="path to the captured transcript to sign")
    ap.add_argument("--clearance-id", required=True, help="the recorded C-5 clearance id this capture is bound to")
    ap.add_argument("--key-file", help="path to the Ed25519 PRIVATE key PEM (custody). Preferred over --key-env.")
    ap.add_argument("--key-env", default=KEY_ENV_DEFAULT, help="env var holding the PEM (fallback; read once, never logged)")
    ap.add_argument("--nonce", help="override the CSPRNG nonce (TESTING ONLY)")
    ap.add_argument("--force", action="store_true", help="overwrite an existing sidecar")
    a = ap.parse_args(argv)

    if not a.clearance_id.strip():
        raise SigningError("fail-closed: --clearance-id must be non-empty; wrote nothing")
    if any(ch in a.clearance_id for ch in "<>"):
        raise SigningError(
            f"fail-closed: --clearance-id {a.clearance_id!r} looks like an unfilled placeholder "
            "(contains '<' or '>'); pass the REAL recorded C-5 clearance id; wrote nothing")
    tp = Path(a.transcript)
    if not tp.exists():
        raise SigningError(f"fail-closed: transcript {a.transcript!r} not found; wrote nothing")
    sp = Path(str(tp) + SIDECAR_SUFFIX)
    if sp.exists() and not a.force:
        raise SigningError(f"fail-closed: sidecar {sp} already exists (use --force to overwrite); wrote nothing")

    key = _load_private_key(a.key_file, a.key_env)
    nonce = a.nonce if a.nonce else secrets.token_hex(16)  # CSPRNG binding/replay nonce
    sidecar = sign_transcript(tp.read_bytes(), key, clearance_id=a.clearance_id.strip(), nonce=nonce)
    sp.write_text(json.dumps(sidecar, sort_keys=True, indent=2), encoding="utf-8")
    print(f"wrote {sp}  sha256={sidecar['sha256']}  clearance_id={a.clearance_id.strip()}")  # never the key
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
