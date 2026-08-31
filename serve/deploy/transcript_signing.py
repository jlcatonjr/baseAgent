"""serve/deploy/transcript_signing.py — tamper-evident on-target transcript signing (P1.1).

Makes the acceptance-battery evidence root tamper-evident. The problem: a gate goes "green" today by
trusting a committed plaintext transcript checked by a substring marker — anyone who can edit the repo
can forge a green. The fix is an **asymmetric** signature whose PRIVATE key lives only in operator
custody (on the target, never in the repo or CI) and whose PUBLIC key is committed for in-repo
verification.

HONEST LIMITS — read before relying on this:
  * A valid signature proves the transcript is an **authentic, unaltered capture of a past on-target run
    signed by the custody key** — it does **NOT** re-verify that the property holds now (that needs a
    fresh on-target run). **Signing ≠ re-verification.**
  * This is deliberately **not GV1**: GV1 is HMAC (symmetric), so an in-repo verifier would need the
    secret key, re-opening the exact forgeability this closes. Here: sign with the custody **private**
    key (OOB), verify with the committed **public** key (in-repo, Ed25519).
  * The signed payload commits the **transcript SHA-256 + the C-5 clearance id + a nonce**, so a
    signature binds one capture to one recorded clearance (pass `expected_clearance_id` to enforce it).
  * `verify_*` is **fail-closed**: any failure (altered transcript, bad signature, wrong key, missing
    sidecar, clearance mismatch) returns False / contributes no probe. It never raises into a pass.
"""
from __future__ import annotations

import base64
import hashlib
import json
from pathlib import Path

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
from cryptography.hazmat.primitives.serialization import (
    Encoding, PublicFormat, load_pem_public_key,
)

#: A transcript `foo.txt` is accompanied by its detached sidecar `foo.txt.sig.json`.
SIDECAR_SUFFIX = ".sig.json"


def _canonical_payload(sha256_hex: str, clearance_id: str, nonce: str) -> bytes:
    """The exact bytes the signature is computed over — canonical (sorted keys, no whitespace) so signer
    and verifier agree byte-for-byte."""
    return json.dumps(
        {"sha256": sha256_hex, "clearance_id": clearance_id, "nonce": nonce},
        sort_keys=True, separators=(",", ":"),
    ).encode("utf-8")


def sign_transcript(transcript: bytes, private_key: Ed25519PrivateKey, *,
                    clearance_id: str, nonce: str) -> dict:
    """OPERATOR / ON-TARGET ONLY — the private key is custody/OOB and must NEVER be committed or enter
    CI. Returns the sidecar dict to write next to the transcript as `<name>.sig.json`."""
    sha = hashlib.sha256(transcript).hexdigest()
    sig = private_key.sign(_canonical_payload(sha, clearance_id, nonce))
    return {"alg": "ed25519", "sha256": sha, "clearance_id": clearance_id, "nonce": nonce,
            "sig": base64.b64encode(sig).decode("ascii")}


def verify_transcript(transcript: bytes, sidecar: dict, public_key: Ed25519PublicKey, *,
                      expected_clearance_id: str | None = None) -> bool:
    """True iff `sidecar` is a valid Ed25519 signature by `public_key` over THIS transcript's hash +
    clearance id + nonce. Fail-closed: False on any mismatch; never raises into a pass."""
    try:
        if sidecar.get("alg") != "ed25519":
            return False
        if sidecar.get("sha256") != hashlib.sha256(transcript).hexdigest():
            return False  # transcript altered since signing
        cid, nonce = sidecar.get("clearance_id"), sidecar.get("nonce")
        if not (isinstance(cid, str) and cid and isinstance(nonce, str) and nonce):
            return False
        if expected_clearance_id is not None and cid != expected_clearance_id:
            return False
        public_key.verify(base64.b64decode(sidecar["sig"]), _canonical_payload(sidecar["sha256"], cid, nonce))
        return True
    except (InvalidSignature, KeyError, ValueError, TypeError):
        return False


def verify_transcript_file(transcript_path, public_key: Ed25519PublicKey, *,
                           expected_clearance_id: str | None = None) -> bool:
    """Verify a transcript file against its `<path>.sig.json` sidecar. A missing transcript or a missing
    sidecar → False (fail-closed: an UNSIGNED transcript is untrusted)."""
    tp = Path(transcript_path)
    sp = Path(str(transcript_path) + SIDECAR_SUFFIX)
    if not (tp.exists() and sp.exists()):
        return False
    try:
        sidecar = json.loads(sp.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    return verify_transcript(tp.read_bytes(), sidecar, public_key, expected_clearance_id=expected_clearance_id)


def load_public_key(pem_path) -> Ed25519PublicKey:
    """Load the committed Ed25519 public key (PEM). Raises if it is absent or not Ed25519."""
    key = load_pem_public_key(Path(pem_path).read_bytes())
    if not isinstance(key, Ed25519PublicKey):
        raise ValueError("committed key is not an Ed25519 public key")
    return key


def public_key_pem(public_key: Ed25519PublicKey) -> bytes:
    """Serialize a public key to committable PEM (SubjectPublicKeyInfo)."""
    return public_key.public_bytes(Encoding.PEM, PublicFormat.SubjectPublicKeyInfo)
