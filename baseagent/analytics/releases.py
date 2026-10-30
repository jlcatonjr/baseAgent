"""Release records (metaplan C4): which exposure-restricted files are released, to whom, under what terms.

A release record (`baseagent-release/v1`) is valid only when its Ed25519 signature verifies against the pinned operator
key in `.github/agents/references/authorized-verify-keys/`. Only the operator writes and signs one; an agent never does.

WAVE-0 STUB, FAIL-CLOSED. This module fixes the interface the other lanes code against: `check(release_id)` and
`covers(path, sha256)`. Until lane L-B implements verification (plan P2), every check fails, so nothing restricted is
ever served or imported.
"""
from __future__ import annotations

import pathlib
from typing import NamedTuple, Optional

REPO = pathlib.Path(__file__).resolve().parents[2]
RELEASE_DIR = REPO / "references" / "releases"
KEY_DIR = REPO / ".github" / "agents" / "references" / "authorized-verify-keys"
RELEASE_SCHEMA = "baseagent-release/v1"


class Verdict(NamedTuple):
    ok: bool
    reason: str
    record: Optional[dict] = None


def verify(record: dict) -> Verdict:
    """Whether `record` is a valid, signed, unexpired and unrevoked release. Stub: always refused."""
    return Verdict(False, "release verification is not implemented yet (wave-0 stub, fail-closed)")


def check(release_id: str) -> Verdict:
    """Load `references/releases/<release_id>.json` and verify it. Stub: always refused."""
    return Verdict(False, "release verification is not implemented yet (wave-0 stub, fail-closed)")


def covers(path: str, sha256: str) -> Optional[Verdict]:
    """The verified release that lists `path` with this `sha256`, or None. Stub: always None."""
    return None
