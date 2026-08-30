"""Hermetic tests for scripts/check_signing_governance.py — guard (a) invoked (GV1).

Each case builds a throwaway workspace root (marker +/- references/agent-privilege.json) and asserts
the check's exit code. Covers all four outcomes, including BOTH fail-closed cases the adversarial
audit flagged (switch-false and switch-absent) plus the ungoverned-legacy path.
"""
from __future__ import annotations

import importlib.util
import os
from pathlib import Path

_SPEC = importlib.util.spec_from_file_location(
    "check_signing_governance",
    os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                 "scripts", "check_signing_governance.py"),
)
csg = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(csg)  # type: ignore[union-attr]


def _mk(root: Path, *, governed: bool, switch) -> Path:
    """Create a workspace: optional marker; switch=True/False writes the JSON, None omits it."""
    if governed:
        (root / "signing-governed.marker").write_text("governed\n", encoding="utf-8")
    if switch is not None:
        ref = root / "references"
        ref.mkdir(exist_ok=True)
        (ref / "agent-privilege.json").write_text(
            '{"enforce_decision_signing": %s}\n' % ("true" if switch else "false"),
            encoding="utf-8",
        )
    return root


def test_governed_and_enforcing_passes(tmp_path):
    root = _mk(tmp_path, governed=True, switch=True)
    assert csg.check(root) == 0


def test_governed_switch_false_fails_closed(tmp_path):
    # A governed repo whose switch reads FALSE has silently stopped enforcing — must be non-zero.
    root = _mk(tmp_path, governed=True, switch=False)
    assert csg.check(root) == 4


def test_governed_switch_absent_fails_closed(tmp_path):
    # The exact fail-open guard (a) exists to catch: governed but references/ gone.
    root = _mk(tmp_path, governed=True, switch=None)
    assert csg.check(root) == 3


def test_ungoverned_legacy_off_passes(tmp_path):
    # No marker, no switch: the one legitimate legacy-OFF case.
    root = _mk(tmp_path, governed=False, switch=None)
    assert csg.check(root) == 0


def test_repo_itself_is_governed_and_enforcing():
    # The live repo must be governed AND enforcing (marker present + enforce_decision_signing:true).
    repo = Path(__file__).resolve().parent.parent
    assert csg.check(repo) == 0
