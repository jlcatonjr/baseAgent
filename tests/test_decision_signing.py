"""GV1 sign/verify + anti-tamper gates — drive the REAL agentteams signing gate with a RUNTIME-built
key (no committed secret). Skips cleanly if agentteams is not importable in this interpreter. Mirrors
scripts/verify_decision_signing.py (the operator driver), as a repo test.
"""
from pathlib import Path

import pytest

# built at runtime — never a committed credential-shaped literal
RUNTIME_KEY = "gv1-test-signing-key-" + "Z" * 24
ACTION = "test:gv1-signing"


def _refs(root: Path, enforce: bool = True) -> None:
    ref = root / "references"
    ref.mkdir(exist_ok=True)
    ref_json = "true" if enforce else "false"
    (ref / "agent-privilege.json").write_text(
        '{"enforce_decision_signing": %s}\n' % ref_json, encoding="utf-8")
    (ref / "security-approvers.txt").write_text("security\n", encoding="utf-8")
    (ref / "security-decisions.log.csv").write_text(
        "timestamp,requesting_agent,action_reviewed,verdict,conditions,conditions_verified,signature\n",
        encoding="utf-8")


def _row(author: str = "security") -> dict:
    return {
        "timestamp": "2026-08-29T00:00:00Z",
        "requesting_agent": author,
        "action_reviewed": ACTION,
        "verdict": "PASS",
        "conditions": "",
        "conditions_verified": "yes",
    }


@pytest.fixture
def dl(monkeypatch):
    monkeypatch.setenv("AGENTTEAMS_DECISION_SIGNING_KEY", RUNTIME_KEY)
    return pytest.importorskip("agentteams.cli.decision_log")


def test_correctly_signed_roster_row_clears(dl, tmp_path):
    _refs(tmp_path)
    r = _row()
    r["signature"] = dl.sign_decision_row(r)
    dl._assert_authorizing_row_is_authentic(r, output_dir=tmp_path, signing_active=True, action=ACTION)


def test_unsigned_row_refused(dl, tmp_path):
    _refs(tmp_path)
    with pytest.raises(Exception):
        dl._assert_authorizing_row_is_authentic(_row(), output_dir=tmp_path, signing_active=True, action=ACTION)


def test_wrong_signature_refused(dl, tmp_path):
    _refs(tmp_path)
    r = _row()
    r["signature"] = "deadbeef" * 8
    with pytest.raises(Exception):
        dl._assert_authorizing_row_is_authentic(r, output_dir=tmp_path, signing_active=True, action=ACTION)


def test_non_roster_author_refused(dl, tmp_path):
    """No self-clear: a validly-signed row from a non-roster author is still refused."""
    _refs(tmp_path)
    r = _row(author="primary-producer")
    r["signature"] = dl.sign_decision_row(r)
    with pytest.raises(Exception):
        dl._assert_authorizing_row_is_authentic(r, output_dir=tmp_path, signing_active=True, action=ACTION)
