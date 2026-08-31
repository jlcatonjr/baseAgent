"""P1.1 — tamper-evident transcript signing (serve/deploy/transcript_signing.py).

Proves the in-repo VERIFY side with a test keypair: a valid Ed25519 signature verifies; an altered
transcript, a tampered signature, the wrong key, or a clearance mismatch all fail closed; and — the
point of the fix — a forged substring marker WITHOUT a valid signature no longer produces a "green"
in the acceptance battery. (Production signing uses the operator's custody private key on target — OOB;
here we generate a throwaway keypair, so no key material is committed.)
"""
import base64
import json

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from serve.deploy.transcript_signing import (
    SIDECAR_SUFFIX, load_public_key, public_key_pem, sign_transcript,
    verify_transcript, verify_transcript_file,
)

TRANSCRIPT = b"ON-TARGET LAYERC GATES GREEN\n... captured evidence ...\n"
CID = "C5-2026-08-29-layerc"
NONCE = "nonce-deadbeef"


def _keypair():
    sk = Ed25519PrivateKey.generate()
    return sk, sk.public_key()


def test_valid_signature_verifies():
    sk, pk = _keypair()
    sc = sign_transcript(TRANSCRIPT, sk, clearance_id=CID, nonce=NONCE)
    assert verify_transcript(TRANSCRIPT, sc, pk) is True
    assert verify_transcript(TRANSCRIPT, sc, pk, expected_clearance_id=CID) is True


def test_altered_transcript_fails():
    sk, pk = _keypair()
    sc = sign_transcript(TRANSCRIPT, sk, clearance_id=CID, nonce=NONCE)
    assert verify_transcript(TRANSCRIPT + b"tampered", sc, pk) is False


def test_tampered_signature_fails():
    sk, pk = _keypair()
    sc = sign_transcript(TRANSCRIPT, sk, clearance_id=CID, nonce=NONCE)
    raw = bytearray(base64.b64decode(sc["sig"])); raw[0] ^= 0x01
    sc["sig"] = base64.b64encode(bytes(raw)).decode("ascii")
    assert verify_transcript(TRANSCRIPT, sc, pk) is False


def test_wrong_public_key_fails():
    sk, _ = _keypair()
    _, other_pk = _keypair()
    sc = sign_transcript(TRANSCRIPT, sk, clearance_id=CID, nonce=NONCE)
    assert verify_transcript(TRANSCRIPT, sc, other_pk) is False


def test_clearance_mismatch_fails():
    sk, pk = _keypair()
    sc = sign_transcript(TRANSCRIPT, sk, clearance_id=CID, nonce=NONCE)
    assert verify_transcript(TRANSCRIPT, sc, pk, expected_clearance_id="C5-other") is False


def test_missing_sidecar_is_untrusted(tmp_path):
    sk, pk = _keypair()
    tp = tmp_path / "t.txt"; tp.write_bytes(TRANSCRIPT)
    assert verify_transcript_file(tp, pk) is False  # unsigned transcript = untrusted


def test_verify_transcript_file_roundtrip(tmp_path):
    sk, pk = _keypair()
    tp = tmp_path / "t.txt"; tp.write_bytes(TRANSCRIPT)
    (tmp_path / ("t.txt" + SIDECAR_SUFFIX)).write_text(
        json.dumps(sign_transcript(TRANSCRIPT, sk, clearance_id=CID, nonce=NONCE)))
    assert verify_transcript_file(tp, pk) is True
    # PEM round-trips through the committed-key loader
    kp = tmp_path / "pub.pem"; kp.write_bytes(public_key_pem(pk))
    assert verify_transcript_file(tp, load_public_key(kp)) is True


# --- integration: the battery's green now requires a valid signature ---------
def test_signed_recorded_probes_requires_a_valid_signature(tmp_path):
    from serve.deploy.acceptance_battery import signed_recorded_probes
    sk, pk = _keypair()
    keyp = tmp_path / "pub.pem"; keyp.write_bytes(public_key_pem(pk))
    tdir = tmp_path / "transcripts"; tdir.mkdir()
    recorded = (("g.txt", "MARKER-OK", ("GATE-A",), "detail"),)

    # (1) transcript absent → no probe
    assert signed_recorded_probes(str(keyp), str(tdir), recorded=recorded) == {}
    # (2) UNSIGNED transcript with a forged marker → STILL no probe (this is the fix over recorded_probes)
    (tdir / "g.txt").write_text("MARKER-OK\nforged evidence")
    assert signed_recorded_probes(str(keyp), str(tdir), recorded=recorded) == {}
    # (3) properly signed → wires the green probe
    body = (tdir / "g.txt").read_bytes()
    (tdir / ("g.txt" + SIDECAR_SUFFIX)).write_text(
        json.dumps(sign_transcript(body, sk, clearance_id=CID, nonce=NONCE)))
    probes = signed_recorded_probes(str(keyp), str(tdir), recorded=recorded)
    assert set(probes) == {"GATE-A"} and probes["GATE-A"]().passed is True
    # (4) tamper the transcript after signing → green revoked (hash mismatch)
    (tdir / "g.txt").write_text("MARKER-OK\nTAMPERED after signing")
    assert signed_recorded_probes(str(keyp), str(tdir), recorded=recorded) == {}


def test_signed_probes_empty_without_committed_public_key(tmp_path):
    from serve.deploy.acceptance_battery import signed_recorded_probes
    # no public key at the path → verify nothing → zero green (honest: unsigned = untrusted)
    assert signed_recorded_probes(str(tmp_path / "absent.pem"), str(tmp_path)) == {}
