"""Helper for scripts/operator/sign-release.sh (OPERATOR-ONLY): show a draft release record, or sign it.

    python -I sign_release.py summary RECORD                  print the record's terms and payload hash (no key)
    python -I sign_release.py sign RECORD PUBKEY_PEM PAYLOAD_SHA256 < key
                                                              sign RECORD in place with the private key on stdin

Run only by sign-release.sh, which checks this file's sha256 and runs a private copy with `-I` (no repository code is
imported in the process that holds the key). The key arrives on stdin, piped from the macOS Keychain; it is never
taken from argv or the environment and never printed. stdin may hold the PEM itself, the PEM base64-encoded (the
recommended Keychain form: one line), the hex the `security` tool prints for multi-line data, or a 32-byte raw seed in
hex. Before the key is read, the record's payload sha256 must equal PAYLOAD_SHA256, the hash the summary step printed
and the operator reviewed (sign-release.sh passes it), so a record edited between the summary and the signature is
refused. Before signing, the key's public half must equal PUBKEY_PEM (the pinned operator key); after signing, the
signature is verified against PUBKEY_PEM before the record is replaced (atomically). The signature covers the canonical
JSON of the record without `signature`, the same bytes baseagent.analytics.releases.canonical() produces.
"""
from __future__ import annotations

import base64
import binascii
import hashlib
import json
import os
import pathlib
import re
import stat
import sys
import tempfile

KEY_ID = "jim-operator-2026-10"


def canonical(record: dict) -> bytes:
    body = {k: v for k, v in record.items() if k != "signature"}
    return json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def die(msg: str) -> "None":
    print(f"STOP: {msg}", file=sys.stderr)
    raise SystemExit(1)


def load_record(path: pathlib.Path) -> dict:
    try:
        st = os.lstat(path)
    except OSError:
        die(f"{path} not found")
    if not stat.S_ISREG(st.st_mode):
        die(f"{path} is not a regular file (links are refused)")
    try:
        rec = json.loads(path.read_text(encoding="utf-8"))
    except ValueError:
        die(f"{path} is not JSON")
    if not isinstance(rec, dict):
        die("the record is not a JSON object")
    rid = rec.get("id")
    if not isinstance(rid, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}", rid) or ".." in rid:
        die("the record's id is not a plain name")
    if rid.upper() == "TEMPLATE" or rid.lower().startswith("test"):
        die(f"{rid!r} is a template or test id; it is never signed")
    if path.name != f"{rid}.json":
        die(f"the file must be named {rid}.json")
    if any(k.startswith("_") for k in rec):
        die("remove the template's _about/_fields keys before signing")
    if "signature" in rec:
        die("the record is already signed; edit a fresh copy (signing again would hide what changed)")
    return rec


def summary(path: pathlib.Path) -> None:
    rec = load_record(path)
    print(f"release id   {rec['id']}")
    for r in rec.get("released_by") or []:
        print(f"released by  {r.get('name')}  date={r.get('date')}  channel={r.get('channel')}")
    print(f"recorded by  {rec.get('recorded_by')}")
    print(f"recipients   {', '.join(map(str, rec.get('recipients') or []))}")
    print(f"publication  {rec.get('publication')}")
    print(f"expires      {rec.get('expires')}   revoked={rec.get('revoked')}")
    print(f"files        {len(rec.get('files') or [])} listed (paths and hashes only)")
    for f in rec.get("files") or []:
        print(f"             {f.get('sha256')}  {f.get('path')}")
    print(f"excluded     {rec.get('excluded', ['*journal*'])}")
    print(f"payload      sha256 {hashlib.sha256(canonical(rec)).hexdigest()}")


def _private_key(raw: bytes):
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    text = raw.strip()
    candidates = [text]
    if re.fullmatch(rb"[0-9a-fA-F]+", text or b"x") and len(text) % 2 == 0:
        candidates.append(binascii.unhexlify(text))
    try:
        candidates.append(base64.b64decode(text, validate=True))
    except (binascii.Error, ValueError):
        pass
    for c in candidates:
        if c.lstrip().startswith(b"-----BEGIN"):
            key = serialization.load_pem_private_key(c.strip() + b"\n", password=None)
            if not isinstance(key, Ed25519PrivateKey):
                die("the Keychain key is not an Ed25519 private key")
            return key
        if len(c) == 32 and c is not text:
            return Ed25519PrivateKey.from_private_bytes(c)
    die("the Keychain item holds no readable Ed25519 private key (PEM, base64 PEM, hex PEM or 32-byte hex seed)")


def sign(path: pathlib.Path, pub_path: pathlib.Path, expected: str) -> None:
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
    if not re.fullmatch(r"[0-9a-f]{64}", expected):
        die("PAYLOAD_SHA256 is not a sha256 (64 lower-case hex digits)")
    rec = load_record(path)
    if hashlib.sha256(canonical(rec)).hexdigest() != expected:
        die("the record's payload is not the one the summary showed (it changed after review); nothing was signed")
    pinned = serialization.load_pem_public_key(pub_path.read_bytes())
    if not isinstance(pinned, Ed25519PublicKey):
        die("the pinned public key is not Ed25519")
    raw = sys.stdin.buffer.read()
    if not raw.strip():
        die("no key on stdin (the Keychain read returned nothing)")
    key = _private_key(raw)
    del raw
    enc, fmt = serialization.Encoding.Raw, serialization.PublicFormat.Raw
    if key.public_key().public_bytes(enc, fmt) != pinned.public_bytes(enc, fmt):
        die(f"the Keychain key is not the private half of the pinned {KEY_ID} key")
    print("key check OK: the Keychain key matches the pinned public key")
    payload = canonical(rec)
    sig = key.sign(payload)
    del key
    pinned.verify(sig, payload)   # raises on a mismatch
    rec["signature"] = {"scheme": "ed25519", "key_id": KEY_ID, "sig": sig.hex()}
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=f".{path.stem}.", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(rec, fh, indent=1, ensure_ascii=False)
            fh.write("\n")
        os.replace(tmp, path)
    except BaseException:
        pathlib.Path(tmp).unlink(missing_ok=True)
        raise
    print(f"signed {rec['id']} with {KEY_ID}; payload sha256 {hashlib.sha256(payload).hexdigest()}")


def main(argv: list) -> int:
    if len(argv) == 2 and argv[0] == "summary":
        summary(pathlib.Path(argv[1]))
    elif len(argv) == 4 and argv[0] == "sign":
        sign(pathlib.Path(argv[1]), pathlib.Path(argv[2]), argv[3])
    else:
        print(__doc__, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
