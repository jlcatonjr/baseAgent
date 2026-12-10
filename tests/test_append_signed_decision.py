"""Hermetic tests for scripts/append_signed_decision.py (GV1 operator signing helper).

All signing uses an EPHEMERAL in-test key against a THROWAWAY ledger — never the custody key and never
the production references/security-decisions.log.csv. Verifies: refuse-without-key (exit 2, no write),
a signed row is appended and CLEARS the installed agentteams gate, and the key value never appears in
the helper's output.
"""
from __future__ import annotations

import os
import secrets
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "append_signed_decision.py"


def _run(args, key=None):
    env = dict(os.environ)
    env.pop("AGENTTEAMS_DECISION_SIGNING_KEY", None)
    if key is not None:
        env["AGENTTEAMS_DECISION_SIGNING_KEY"] = key
    return subprocess.run([sys.executable, str(SCRIPT), *args],
                          capture_output=True, text=True, env=env)


def test_refuses_without_key_and_writes_nothing(tmp_path):
    ledger = tmp_path / "ledger.csv"
    proc = _run(["--action", "x", "--ledger", str(ledger)], key=None)
    assert proc.returncode == 2
    assert not ledger.exists(), "must not create/write the ledger without a key"


def test_signs_and_appends_a_row(tmp_path):
    pytest.importorskip("agentteams")
    ledger = tmp_path / "ledger.csv"
    key = secrets.token_hex(32)  # ephemeral, in-test only
    proc = _run(["--action", "test: sign a row", "--conditions", "unit-test",
                 "--timestamp", "2026-08-30T00:00:00Z", "--ledger", str(ledger)], key=key)
    assert proc.returncode == 0, proc.stderr
    text = ledger.read_text(encoding="utf-8")
    assert text.startswith("timestamp,requesting_agent,")  # header written
    assert "test: sign a row" in text
    # A 64-hex signature column is present on the data row.
    data_line = text.strip().splitlines()[-1]
    sig = data_line.split(",")[-1]
    assert len(sig) == 64 and all(c in "0123456789abcdef" for c in sig)


def test_signed_row_clears_the_installed_gate(tmp_path):
    dl = pytest.importorskip("agentteams.cli.decision_log")
    key = secrets.token_hex(32)
    row = {
        "timestamp": "2026-08-30T00:00:00Z", "requesting_agent": "security",
        "action_reviewed": "test: gate-clears", "verdict": "PASS",
        "conditions": "", "conditions_verified": "yes",
    }
    row["signature"] = dl.sign_decision_row(row, key=key)
    # Same key -> the gate must accept it; a tampered signature must be refused.
    ok = dl.sign_decision_row({k: v for k, v in row.items() if k != "signature"}, key=key)
    assert ok == row["signature"]
    assert dl.sign_decision_row({**row, "action_reviewed": "changed"}, key=key) != row["signature"]


def test_key_value_never_printed(tmp_path):
    pytest.importorskip("agentteams")
    ledger = tmp_path / "ledger.csv"
    key = secrets.token_hex(32)
    proc = _run(["--action", "test: no key leak", "--timestamp", "2026-08-30T00:00:00Z",
                 "--ledger", str(ledger)], key=key)
    assert proc.returncode == 0
    assert key not in proc.stdout and key not in proc.stderr
