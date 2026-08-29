"""Guard (a) gates (GV1): the upstream signing gate fails OPEN when references/ is absent; the GV1
sentinel fails CLOSED for a governed workspace. No secret literal is committed."""
import json
import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from enforce_signing_guard import (  # noqa: E402
    GOVERNED_MARKER, SigningGovernanceError, assert_signing_enforcement,
)


def _switch(root: Path, enforce: bool = True) -> None:
    ref = root / "references"
    ref.mkdir(exist_ok=True)
    (ref / "agent-privilege.json").write_text(
        json.dumps({"enforce_decision_signing": enforce}), encoding="utf-8")


def test_agentteams_enforce_fails_open_on_absent_references(tmp_path):
    """Pin the exact fail-open the sentinel compensates for: with no references/ dir, the REAL
    agentteams gate returns False (enforcement silently off)."""
    dl = pytest.importorskip("agentteams.cli.decision_log")
    assert dl._enforce_decision_signing(tmp_path) is False


def test_sentinel_fails_closed_when_governed_but_switch_absent(tmp_path):
    (tmp_path / GOVERNED_MARKER).write_text("governed\n", encoding="utf-8")  # workspace asserts governed
    with pytest.raises(SigningGovernanceError):
        assert_signing_enforcement(tmp_path)                                 # absent switch -> RAISE


def test_sentinel_reads_switch_value_when_present(tmp_path):
    (tmp_path / GOVERNED_MARKER).write_text("governed\n", encoding="utf-8")
    _switch(tmp_path, enforce=True)
    assert assert_signing_enforcement(tmp_path) is True
    _switch(tmp_path, enforce=False)
    assert assert_signing_enforcement(tmp_path) is False


def test_genuinely_ungoverned_returns_off(tmp_path):
    """The one legitimate legacy case: no marker, no switch -> OFF preserved (not a raise)."""
    assert assert_signing_enforcement(tmp_path) is False
