"""Tests for scripts/constitutional-gate.live-dropin.py — guard (b), the hardened live-hook drop-in (GV1).

Drives the drop-in as a subprocess (its filename has dots/hyphens, so it is a script, not an importable
module) feeding a stdin payload and reading the hookSpecificOutput JSON. Verifies:
  * a crash (malformed stdin) fails CLOSED to `ask`, never `allow` (the guard-(b) property);
  * the normal verdict path still reaches stdout (a Bash Mandatory-Review trigger -> `ask`);
  * a non-triggering call is allow-by-omission (exit 0, no decision);
  * the write/deny path is preserved, tied to the INSTALLED agentteams scanner (skips if it doesn't
    rate the sample high, so the test tracks the real scanner rather than a guessed ruleset).
"""
from __future__ import annotations

import json
import os
import subprocess
import sys

import pytest

DROPIN = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "scripts", "constitutional-gate.live-dropin.py",
)


def _run(stdin_text: str):
    proc = subprocess.run(
        [sys.executable, DROPIN],
        input=stdin_text, capture_output=True, text=True,
        cwd=os.path.dirname(os.path.dirname(DROPIN)),
    )
    return proc


def _decision(proc):
    if not proc.stdout.strip():
        return None
    return json.loads(proc.stdout)["hookSpecificOutput"]["permissionDecision"]


def test_crash_fails_closed_to_ask():
    # Malformed stdin makes json.load throw inside the guarded top level -> must emit `ask`, never allow.
    proc = _run("this is not json{{{")
    assert proc.returncode == 0
    assert _decision(proc) == "ask"


def test_bash_trigger_still_asks():
    # The normal verdict path is byte-for-byte the live hook's: a sudo command is a Mandatory Review.
    proc = _run(json.dumps({"tool_name": "Bash", "tool_input": {"command": "sudo ls /"}}))
    assert proc.returncode == 0
    assert _decision(proc) == "ask"


def test_benign_call_allows_by_omission():
    proc = _run(json.dumps({"tool_name": "Read", "tool_input": {"file_path": "README.md"}}))
    assert proc.returncode == 0
    assert _decision(proc) is None  # no decision emitted == allow-by-omission


def test_never_emits_allow_on_crash_or_trigger():
    for stdin in ("garbage", json.dumps({"tool_name": "Bash", "tool_input": {"command": "sudo rm -rf x"}})):
        assert _decision(_run(stdin)) != "allow"


def test_high_severity_write_is_denied_if_scanner_flags_it():
    try:
        from agentteams.scan import scan_content
    except Exception:  # pragma: no cover - environment guard
        pytest.skip("agentteams.scan unavailable in this interpreter")
    # Construct a credential-shaped sample at RUNTIME (never a committed literal) — the canonical
    # AWS docs example key pair. Tie the assertion to the installed scanner's own verdict.
    content = "aws_access_key_id = " + "AKIA" + "IOSFODNN7" + "EXAMPLE\n" \
              + "aws_secret_access_key = " + "wJalrXUtnFEMI" + "/K7MDENG/bPxRfiCYEXAMPLEKEY\n"
    findings = scan_content(content, filename="cred.txt")
    if not any(getattr(f, "severity", None) == "high" for f in findings):
        pytest.skip("installed agentteams.scan does not rate the sample high; write-deny path not exercised")
    proc = _run(json.dumps({"tool_name": "Write", "tool_input": {"file_path": "cred.txt", "content": content}}))
    assert proc.returncode == 0
    assert _decision(proc) == "deny"
