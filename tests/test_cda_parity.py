"""P4 §5 smoke: draw-level parity of `models.cda` (kevin_cda) with Kevin Vallier's `ac_sim.Run`, one seed per cell.

OPT-IN (slow; shells out to git and two subprocesses): set `BASEAGENT_CDA_PARITY=1` to run it. Otherwise it is
skipped with a visible reason, and it is also skipped visibly when git or harness commit 7cc1600 is unavailable.
The full check and its committed evidence: `experiments/harness/cda_parity_check.py`,
`experiments/harness/evidence/cda_parity_2026-09-29.json`.
"""
from __future__ import annotations

import json
import os
import pathlib
import shutil
import subprocess
import sys

import pytest

REPO = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

OPT_IN = "BASEAGENT_CDA_PARITY"


def _unavailable_reason() -> str | None:
    if os.environ.get(OPT_IN) != "1":
        return f"slow opt-in parity smoke test: set {OPT_IN}=1 to run it"
    if shutil.which("git") is None:
        return "git is not available"
    probe = subprocess.run(["git", "-C", str(REPO), "cat-file", "-e", "7cc1600^{commit}"], capture_output=True)
    if probe.returncode != 0:
        return "harness commit 7cc1600 is not in this checkout (needed for Kevin's pinned harness)"
    return None


_REASON = _unavailable_reason()


@pytest.mark.skipif(_REASON is not None, reason=_REASON or "")
def test_draw_level_parity_smoke(tmp_path):
    from experiments.harness import cda_parity_check as P
    probe = subprocess.run(["git", "-C", str(tmp_path), "rev-parse"], capture_output=True)
    if probe.returncode == 0:
        pytest.skip("tmp_path is inside a git repository; Kevin's pin check would not be in fixture mode")
    rc = P.main(["--seeds", "1", "--first", "100001", "--worlds", "symmetric,lopsided",
                 "--scratch", str(tmp_path / "parity"), "--out", str(tmp_path / "report.json")])
    rep = json.loads((tmp_path / "report.json").read_text())
    assert rep["kevin_fixture_mode"] is True
    assert rep["kevin_violations_total"] == 0
    for arm, r in rep["draw_level"].items():
        assert r["identical"] == r["runs"], (arm, r["first_diff"])
    assert rc == 0
