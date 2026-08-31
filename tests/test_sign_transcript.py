"""P1.1 operator signing CLI (serve/deploy/sign_transcript.py).

Proves the CLI produces a sidecar the committed public key verifies, is fail-closed on every bad input,
never prints key material, and uses a CSPRNG nonce. Uses throwaway keys — no key material is committed.
"""
import json

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from serve.deploy.sign_transcript import KEY_ENV_DEFAULT, main
from serve.deploy.transcript_signing import SIDECAR_SUFFIX, verify_transcript_file

TRANSCRIPT = b"ON-TARGET LAYERC GATES GREEN\n... captured evidence ...\n"
CID = "C5-2026-08-29-layerc"


def _keypair_file(tmp_path):
    sk = Ed25519PrivateKey.generate()
    kf = tmp_path / "priv.pem"
    kf.write_bytes(sk.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                    serialization.NoEncryption()))
    return sk, kf, sk.public_key()


def _transcript(tmp_path):
    tp = tmp_path / "t.txt"; tp.write_bytes(TRANSCRIPT); return tp


def _sidecar(tmp_path):
    return tmp_path / ("t.txt" + SIDECAR_SUFFIX)


def test_signs_and_verifies(tmp_path):
    _, kf, pk = _keypair_file(tmp_path)
    tp = _transcript(tmp_path)
    assert main(["--transcript", str(tp), "--key-file", str(kf), "--clearance-id", CID]) == 0
    assert _sidecar(tmp_path).exists()
    assert verify_transcript_file(tp, pk, expected_clearance_id=CID) is True


def test_key_from_env_fallback(tmp_path, monkeypatch):
    _, kf, pk = _keypair_file(tmp_path)
    monkeypatch.setenv(KEY_ENV_DEFAULT, kf.read_text())
    tp = _transcript(tmp_path)
    assert main(["--transcript", str(tp), "--clearance-id", CID]) == 0
    assert verify_transcript_file(tp, pk) is True


def test_empty_clearance_fails_closed(tmp_path):
    _, kf, _ = _keypair_file(tmp_path); tp = _transcript(tmp_path)
    with pytest.raises(SystemExit):
        main(["--transcript", str(tp), "--key-file", str(kf), "--clearance-id", "   "])
    assert not _sidecar(tmp_path).exists()


def test_placeholder_clearance_id_fails_closed(tmp_path):
    """A clearance-id with angle brackets is an unfilled copy-paste placeholder — reject it, write nothing
    (prevents binding the evidence to a bogus '<your recorded C-5 id>')."""
    _, kf, _ = _keypair_file(tmp_path); tp = _transcript(tmp_path)
    with pytest.raises(SystemExit):
        main(["--transcript", str(tp), "--key-file", str(kf), "--clearance-id", "<your recorded C-5 id>"])
    assert not _sidecar(tmp_path).exists()


def test_missing_transcript_fails_closed(tmp_path):
    _, kf, _ = _keypair_file(tmp_path)
    with pytest.raises(SystemExit):
        main(["--transcript", str(tmp_path / "nope.txt"), "--key-file", str(kf), "--clearance-id", CID])


def test_missing_key_fails_closed(tmp_path):
    tp = _transcript(tmp_path)
    with pytest.raises(SystemExit):
        main(["--transcript", str(tp), "--key-file", str(tmp_path / "nokey.pem"), "--clearance-id", CID])
    assert not _sidecar(tmp_path).exists()


def test_non_ed25519_key_fails_closed(tmp_path):
    kf = tmp_path / "rsa.pem"
    kf.write_bytes(rsa.generate_private_key(public_exponent=65537, key_size=2048).private_bytes(
        serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
    tp = _transcript(tmp_path)
    with pytest.raises(SystemExit):
        main(["--transcript", str(tp), "--key-file", str(kf), "--clearance-id", CID])
    assert not _sidecar(tmp_path).exists()


def test_refuses_overwrite_without_force(tmp_path):
    _, kf, _ = _keypair_file(tmp_path); tp = _transcript(tmp_path)
    assert main(["--transcript", str(tp), "--key-file", str(kf), "--clearance-id", CID]) == 0
    with pytest.raises(SystemExit):
        main(["--transcript", str(tp), "--key-file", str(kf), "--clearance-id", CID])
    assert main(["--transcript", str(tp), "--key-file", str(kf), "--clearance-id", CID, "--force"]) == 0


def test_nonce_is_random_and_key_never_printed(tmp_path, capsys):
    _, kf, _ = _keypair_file(tmp_path); tp = _transcript(tmp_path)
    main(["--transcript", str(tp), "--key-file", str(kf), "--clearance-id", CID])
    n1 = json.loads(_sidecar(tmp_path).read_text())["nonce"]
    main(["--transcript", str(tp), "--key-file", str(kf), "--clearance-id", CID, "--force"])
    n2 = json.loads(_sidecar(tmp_path).read_text())["nonce"]
    assert n1 != n2 and len(n1) >= 16          # CSPRNG nonce, differs per run
    out = capsys.readouterr().out
    assert "PRIVATE KEY" not in out and kf.read_text() not in out   # key material never printed
