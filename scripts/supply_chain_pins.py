#!/usr/bin/env python3
"""supply_chain_pins.py — SUPPLY-CHAIN INTEGRITY REFERENCE, NOT ATTESTATION INFRA.

This is integrity *discipline* at the build/deploy edge — a hash-pin manifest plus a
fail-closed verifier that detects when a *pinned* artifact has *changed* against its
recorded digest. It is deliberately NOT a cryptographic trust root:

  * It detects a changed pinned artifact. It does NOT prove provenance or authenticity.
  * It emits an attestation-record *shape* (a dataclass) that is UNSIGNED. Real signing
    and attestation — key custody, sigstore/cosign, in-toto/SLSA, a transparency log —
    is operator-OUT-OF-BAND and NOT provided here.
  * A clean `verify_pins` run means the pinned artifacts match the recorded digests. It
    is NOT proof that any artifact was built by whom it claims, and it does NOT close
    supply-chain risk.

`verify_pins(manifest, resolver)` is fail-closed: any digest mismatch, any missing pin,
any artifact the resolver cannot produce, or any structurally invalid entry RAISES.
There is no pass-by-default path.

Stdlib only.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from typing import Callable, Iterable, Mapping, Sequence

# ---------------------------------------------------------------------------
# Errors
# ---------------------------------------------------------------------------


class PinError(Exception):
    """Base class for all fail-closed supply-chain-pin failures."""


class ManifestSchemaError(PinError):
    """A manifest or entry is structurally invalid."""


class PinVerificationError(PinError):
    """A pinned artifact could not be verified (mismatch or unresolvable)."""


# ---------------------------------------------------------------------------
# Manifest model
# ---------------------------------------------------------------------------

VALID_KINDS = frozenset({"runtime", "toolchain", "backend"})
_REQUIRED_ENTRY_FIELDS = ("name", "kind", "version", "sha256", "source")
# sha256 hex digests are 64 lowercase hex chars.
_SHA256_LEN = 64
_HEX_DIGITS = frozenset("0123456789abcdef")


@dataclass(frozen=True)
class PinEntry:
    """One hash-pinned artifact: what it is and the digest it must hash to.

    `sha256` is a *content digest*, not a credential — no secret is stored here.
    """

    name: str
    kind: str
    version: str
    sha256: str
    source: str

    def __post_init__(self) -> None:
        for f in _REQUIRED_ENTRY_FIELDS:
            val = getattr(self, f)
            if not isinstance(val, str) or not val.strip():
                raise ManifestSchemaError(
                    f"pin entry field {f!r} must be a non-empty string; got {val!r}"
                )
        if self.kind not in VALID_KINDS:
            raise ManifestSchemaError(
                f"pin entry {self.name!r} has invalid kind {self.kind!r}; "
                f"expected one of {sorted(VALID_KINDS)}"
            )
        digest = self.sha256.lower()
        if len(digest) != _SHA256_LEN or any(c not in _HEX_DIGITS for c in digest):
            raise ManifestSchemaError(
                f"pin entry {self.name!r} sha256 is not a 64-char hex digest: {self.sha256!r}"
            )

    @classmethod
    def from_dict(cls, data: Mapping[str, object]) -> "PinEntry":
        if not isinstance(data, Mapping):
            raise ManifestSchemaError(f"pin entry must be an object; got {type(data).__name__}")
        missing = [f for f in _REQUIRED_ENTRY_FIELDS if f not in data]
        if missing:
            raise ManifestSchemaError(f"pin entry missing required field(s): {missing}")
        return cls(
            name=str(data["name"]),
            kind=str(data["kind"]),
            version=str(data["version"]),
            sha256=str(data["sha256"]),
            source=str(data["source"]),
        )

    @property
    def key(self) -> str:
        """Stable identity used to detect unpinned-but-present dependencies."""
        return f"{self.kind}:{self.name}"


@dataclass(frozen=True)
class PinManifest:
    """A collection of pin entries. Duplicate keys are rejected fail-closed."""

    entries: tuple[PinEntry, ...]
    schema_version: int = 1

    def __post_init__(self) -> None:
        seen: set[str] = set()
        for e in self.entries:
            if e.key in seen:
                raise ManifestSchemaError(f"duplicate pin entry for {e.key!r}")
            seen.add(e.key)

    @classmethod
    def from_dict(cls, data: Mapping[str, object]) -> "PinManifest":
        if not isinstance(data, Mapping):
            raise ManifestSchemaError(f"manifest must be an object; got {type(data).__name__}")
        raw_entries = data.get("pins")
        if not isinstance(raw_entries, list) or not raw_entries:
            raise ManifestSchemaError("manifest must contain a non-empty 'pins' array")
        entries = tuple(PinEntry.from_dict(e) for e in raw_entries)
        schema_version = data.get("schema_version", 1)
        try:
            schema_version = int(schema_version)
        except (TypeError, ValueError) as exc:
            raise ManifestSchemaError(f"schema_version must be an int: {exc}") from exc
        return cls(entries=entries, schema_version=schema_version)

    def keys(self) -> frozenset[str]:
        return frozenset(e.key for e in self.entries)


def load_manifest(path: str) -> PinManifest:
    """Load and structurally validate a pin manifest from a JSON file. Fail-closed."""
    with open(path, "r", encoding="utf-8") as fh:
        try:
            data = json.load(fh)
        except json.JSONDecodeError as exc:
            raise ManifestSchemaError(f"manifest {path!r} is not valid JSON: {exc}") from exc
    return PinManifest.from_dict(data)


# ---------------------------------------------------------------------------
# Verification (fail-closed)
# ---------------------------------------------------------------------------

# A resolver maps a PinEntry to the bytes (or a precomputed 64-char hex digest) of the
# on-disk / declared artifact. On-target it reads real artifacts; tests supply fixtures.
Resolver = Callable[[PinEntry], "bytes | bytearray | str"]


def _digest_of(entry: PinEntry, produced: "bytes | bytearray | str") -> str:
    """Return the sha256 hex digest of a resolver's output.

    Accepts raw bytes (hashed here) or an already-computed 64-char hex digest string.
    Anything else is a fail-closed error.
    """
    if isinstance(produced, (bytes, bytearray)):
        return hashlib.sha256(bytes(produced)).hexdigest()
    if isinstance(produced, str):
        candidate = produced.strip().lower()
        if len(candidate) == _SHA256_LEN and all(c in _HEX_DIGITS for c in candidate):
            return candidate
        raise PinVerificationError(
            f"resolver for {entry.key!r} returned a string that is not a 64-char hex digest"
        )
    raise PinVerificationError(
        f"resolver for {entry.key!r} returned unsupported type {type(produced).__name__}"
    )


def verify_pins(
    manifest: PinManifest,
    resolver: Resolver,
    *,
    present_keys: Iterable[str] | None = None,
) -> "AttestationRecord":
    """Verify every pin against `resolver`. FAIL-CLOSED: RAISES on any problem.

    * digest mismatch                     -> PinVerificationError
    * resolver returns None / raises       -> PinVerificationError
    * resolver returns a non-digest value  -> PinVerificationError
    * `present_keys` names a dependency    -> PinVerificationError
      with no matching pin (unpinned-but-present)

    Returns an UNSIGNED AttestationRecord on success. A returned record is a
    *description of what was checked*, NOT a cryptographic attestation.
    """
    verified: list[dict[str, str]] = []
    for entry in manifest.entries:
        try:
            produced = resolver(entry)
        except Exception as exc:  # fail-closed: a resolver that errors is a failure
            raise PinVerificationError(
                f"resolver could not produce artifact for {entry.key!r}: {exc}"
            ) from exc
        if produced is None:
            raise PinVerificationError(
                f"resolver produced no artifact for {entry.key!r} (missing artifact)"
            )
        actual = _digest_of(entry, produced)
        if actual != entry.sha256.lower():
            raise PinVerificationError(
                f"digest mismatch for {entry.key!r}: "
                f"pinned {entry.sha256.lower()} != actual {actual}"
            )
        verified.append({"key": entry.key, "version": entry.version, "sha256": actual})

    if present_keys is not None:
        pinned = manifest.keys()
        unpinned = sorted(k for k in present_keys if k not in pinned)
        if unpinned:
            raise PinVerificationError(
                f"unpinned-but-present dependenc(ies) detected (no pin): {unpinned}"
            )

    return AttestationRecord.build(manifest=manifest, verified=verified)


# ---------------------------------------------------------------------------
# Attestation-record SHAPE — UNSIGNED. Real signing/attestation is operator-OOB.
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class AttestationRecord:
    """The SHAPE of an attestation record — UNSIGNED, a reference only.

    This records *what was verified, when, and against which digests*. It carries NO
    signature, NO key reference, and NO transparency-log inclusion proof. `signed` is
    permanently False in this reference: producing a real signed attestation requires
    operator-OOB signing infrastructure and key custody. Do NOT treat a serialized
    AttestationRecord as proof of provenance.
    """

    verdict: str  # "verified" — the only value this reference emits (verify_pins raises otherwise)
    schema_version: int
    verified: tuple[Mapping[str, str], ...]
    created_at: str
    signed: bool = False
    signing_note: str = (
        "UNSIGNED reference record. Real signing/attestation (keys, custody, "
        "transparency log) is operator-OOB. Not proof of provenance."
    )

    @classmethod
    def build(
        cls,
        *,
        manifest: PinManifest,
        verified: Sequence[Mapping[str, str]],
    ) -> "AttestationRecord":
        return cls(
            verdict="verified",
            schema_version=manifest.schema_version,
            verified=tuple(dict(v) for v in verified),
            created_at=datetime.now(timezone.utc).isoformat(),
        )

    def to_dict(self) -> dict[str, object]:
        d = asdict(self)
        d["verified"] = [dict(v) for v in self.verified]
        return d

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), indent=2, sort_keys=True)

    @classmethod
    def from_dict(cls, data: Mapping[str, object]) -> "AttestationRecord":
        if not isinstance(data, Mapping):
            raise ManifestSchemaError(f"attestation record must be an object; got {type(data).__name__}")
        return cls(
            verdict=str(data["verdict"]),
            schema_version=int(data["schema_version"]),
            verified=tuple(dict(v) for v in data.get("verified", [])),
            created_at=str(data["created_at"]),
            signed=bool(data.get("signed", False)),
            signing_note=str(data.get("signing_note", "")),
        )


# ---------------------------------------------------------------------------
# CLI (reference/manual use only)
# ---------------------------------------------------------------------------


def _cli(argv: Sequence[str] | None = None) -> int:
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", help="path to a pin manifest JSON file")
    parser.add_argument(
        "--schema-only",
        action="store_true",
        help="load + structurally validate the manifest only (no artifact resolution)",
    )
    args = parser.parse_args(argv)
    try:
        manifest = load_manifest(args.manifest)
    except PinError as exc:
        print(f"FAIL: {exc}")
        return 1
    if args.schema_only:
        print(f"OK: manifest valid; {len(manifest.entries)} pin(s). (schema-only; no artifacts resolved)")
        return 0
    print(
        "This is a reference verifier. Supply a resolver programmatically via verify_pins(); "
        "the CLI validates manifest shape only. Real signing/attestation is operator-OOB."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(_cli())
