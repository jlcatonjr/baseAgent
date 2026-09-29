"""P4 §5 smoke: draw-level parity of `models.cda` (kevin_cda) with Kevin Vallier's `ac_sim.Run`, one seed per cell.

Runs `experiments/harness/cda_parity_check.py` (Kevin's side in a subprocess in a scratch copy outside git, in
fixture mode; ours in another subprocess). The full check (hundreds of seeds, plus the statistical comparison
with `controls_v8.json`) is run by hand; this guards against drift.
"""
from __future__ import annotations

import pathlib
import shutil
import subprocess
import sys

import pytest

REPO = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))


def _available() -> bool:
    if shutil.which("git") is None:
        return False
    return subprocess.run(["git", "-C", str(REPO), "cat-file", "-e", "7cc1600^{commit}"],
                          capture_output=True).returncode == 0


@pytest.mark.skipif(not _available(), reason="needs git and harness commit 7cc1600 in this checkout")
def test_draw_level_parity_smoke(tmp_path):
    from experiments.harness import cda_parity_check as P
    probe = subprocess.run(["git", "-C", str(tmp_path), "rev-parse"], capture_output=True)
    if probe.returncode == 0:
        pytest.skip("tmp_path is inside a git repository; Kevin's pin check would not be in fixture mode")
    rc = P.main(["--seeds", "1", "--first", "100001", "--worlds", "symmetric,lopsided",
                 "--scratch", str(tmp_path / "parity"), "--out", str(tmp_path / "report.json")])
    import json
    rep = json.loads((tmp_path / "report.json").read_text())
    assert rep["kevin_fixture_mode"] is True
    for arm, r in rep["draw_level"].items():
        assert r["identical"] == r["runs"], (arm, r["first_diff"])
    assert rc == 0
