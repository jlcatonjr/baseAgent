"""Tests for the supply-chain pin verifier (SC1 reference, NOT attestation infra).

These exercise the fail-closed verifier and the UNSIGNED attestation-record shape. They
detect a CHANGED pinned artifact; they do NOT prove provenance. Real signing/attestation
is operator-OOB and NOT tested here.

Digests are built at runtime (never committed as literals) so the tests carry no
credential-shaped or real-hash values.
"""
import hashlib
import json
import os

import pytest

import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from scripts.supply_chain_pins import (  # noqa: E402
    AttestationRecord,
    ManifestSchemaError,
    PinEntry,
    PinManifest,
    PinVerificationError,
    load_manifest,
    verify_pins,
)


# --- helpers ----------------------------------------------------------------


def _digest(payload: bytes) -> str:
    """Build a real sha256 hex digest at runtime (no committed hash literals)."""
    return hashlib.sha256(payload).hexdigest()


def _artifact_bytes(key: str) -> bytes:
    return f"artifact-content::{key}".encode("utf-8")


def _manifest(entries: list[dict]) -> PinManifest:
    return PinManifest.from_dict({"schema_version": 1, "pins": entries})


def _entry(name: str, kind: str, payload: bytes) -> dict:
    return {
        "name": name,
        "kind": kind,
        "version": "1.0.0",
        "sha256": _digest(payload),
        "source": "test-fixture",
    }


def _good_manifest() -> PinManifest:
    return _manifest(
        [
            _entry("wasmtime", "runtime", _artifact_bytes("runtime:wasmtime")),
            _entry("cargo", "toolchain", _artifact_bytes("toolchain:cargo")),
            _entry("model-backend", "backend", _artifact_bytes("backend:model-backend")),
        ]
    )


def _matching_resolver(entry: PinEntry) -> bytes:
    return _artifact_bytes(entry.key)


# --- verify_pins: PASS ------------------------------------------------------


def test_verify_passes_on_matching_digests():
    manifest = _good_manifest()
    record = verify_pins(manifest, _matching_resolver)
    assert record.verdict == "verified"
    assert len(record.verified) == len(manifest.entries)


def test_verify_accepts_precomputed_hex_digest_from_resolver():
    manifest = _good_manifest()

    def hex_resolver(entry: PinEntry) -> str:
        return _digest(_artifact_bytes(entry.key))

    record = verify_pins(manifest, hex_resolver)
    assert record.verdict == "verified"


# --- verify_pins: FAIL-CLOSED -----------------------------------------------


def test_verify_raises_on_digest_mismatch():
    manifest = _good_manifest()

    def tampered(entry: PinEntry) -> bytes:
        return _artifact_bytes(entry.key) + b"-TAMPERED"

    with pytest.raises(PinVerificationError, match="digest mismatch"):
        verify_pins(manifest, tampered)


def test_verify_raises_on_missing_artifact():
    manifest = _good_manifest()

    def missing(entry: PinEntry):
        return None

    with pytest.raises(PinVerificationError, match="missing artifact|no artifact"):
        verify_pins(manifest, missing)


def test_verify_raises_when_resolver_errors():
    manifest = _good_manifest()

    def broken(entry: PinEntry) -> bytes:
        raise OSError("cannot read artifact")

    with pytest.raises(PinVerificationError, match="could not produce"):
        verify_pins(manifest, broken)


def test_verify_raises_on_unpinned_but_present_dependency():
    manifest = _good_manifest()
    present = list(manifest.keys()) + ["toolchain:rogue-linker"]
    with pytest.raises(PinVerificationError, match="unpinned-but-present"):
        verify_pins(manifest, _matching_resolver, present_keys=present)


def test_verify_raises_on_non_digest_string_from_resolver():
    manifest = _good_manifest()

    def bad_string(entry: PinEntry) -> str:
        return "not-a-hex-digest"

    with pytest.raises(PinVerificationError, match="not a 64-char hex digest"):
        verify_pins(manifest, bad_string)


# --- manifest schema: FAIL-CLOSED -------------------------------------------


def test_manifest_rejects_missing_required_field():
    with pytest.raises(ManifestSchemaError, match="missing required field"):
        PinEntry.from_dict({"name": "x", "kind": "runtime", "version": "1", "sha256": "0" * 64})


def test_manifest_rejects_invalid_kind():
    with pytest.raises(ManifestSchemaError, match="invalid kind"):
        _entry_dict = {
            "name": "x",
            "kind": "not-a-kind",
            "version": "1",
            "sha256": "0" * 64,
            "source": "s",
        }
        PinEntry.from_dict(_entry_dict)


def test_manifest_rejects_non_hex_sha256():
    with pytest.raises(ManifestSchemaError, match="hex digest"):
        PinEntry.from_dict(
            {"name": "x", "kind": "runtime", "version": "1", "sha256": "zz", "source": "s"}
        )


def test_manifest_rejects_empty_pins():
    with pytest.raises(ManifestSchemaError, match="non-empty 'pins'"):
        PinManifest.from_dict({"schema_version": 1, "pins": []})


def test_manifest_rejects_duplicate_keys():
    e = _entry("wasmtime", "runtime", _artifact_bytes("runtime:wasmtime"))
    with pytest.raises(ManifestSchemaError, match="duplicate"):
        _manifest([e, dict(e)])


# --- attestation record shape: round-trips, UNSIGNED ------------------------


def test_attestation_record_shape_round_trips():
    manifest = _good_manifest()
    record = verify_pins(manifest, _matching_resolver)

    as_json = record.to_json()
    restored = AttestationRecord.from_dict(json.loads(as_json))

    assert restored.verdict == record.verdict
    assert restored.schema_version == record.schema_version
    assert restored.created_at == record.created_at
    assert list(restored.verified) == list(record.verified)


def test_attestation_record_is_unsigned():
    record = verify_pins(_good_manifest(), _matching_resolver)
    assert record.signed is False
    assert "UNSIGNED" in record.signing_note
    assert "operator-OOB" in record.signing_note or "OOB" in record.signing_note


# --- example manifest ships obviously-fake placeholder digests --------------


def test_example_manifest_loads_and_holds_placeholder_digests():
    path = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        "docs",
        "supply-chain-pins.example.json",
    )
    manifest = load_manifest(path)
    assert len(manifest.entries) >= 3
    # Every example digest is an obviously-fake single-character repeat — NOT a real hash.
    for entry in manifest.entries:
        assert len(set(entry.sha256)) == 1, f"{entry.key} should carry a placeholder digest"
