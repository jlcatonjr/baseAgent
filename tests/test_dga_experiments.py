"""Smoke + determinism tests for the DGA experiment harness (experiments/dga_experiments.py).

These run the harness at TINY scale (not the reported profiles): they assert it executes end-to-end,
produces the expected structure, and is deterministic — NOT that any experiment's scientific signature
appears (that needs the moderate/long profiles). The test path never imports matplotlib.
"""
from __future__ import annotations

import sys
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from experiments import dga_experiments as X

TINY = {"n": 40, "steps": 8, "seeds": [1, 2]}


def test_all_experiments_run_and_are_shaped():
    for fn in X.EXPERIMENTS:
        res = fn(TINY)
        assert res["id"].startswith("E")
        assert "rq" in res and "config" in res and "signature_observed" in res
        assert isinstance(res["signature_observed"], str) and res["signature_observed"]


def test_experiments_are_deterministic():
    # Each experiment, run twice on the same tiny profile, must produce identical results.
    for fn in X.EXPERIMENTS:
        a = fn(TINY)
        b = fn(TINY)
        assert a.get("per_seed") == b.get("per_seed"), res_id(a)
        assert a.get("per_ablation") == b.get("per_ablation"), res_id(a)
        assert a["signature_observed"] == b["signature_observed"], res_id(a)


def res_id(r):
    return r.get("id")


def test_e4_has_two_arms_and_reports_mean_r():
    # E4 must run a Basic arm (where r is heritable) so mean_r self-regulation is even observable.
    res = X.e4_search_dynamics(TINY)
    assert set(res["per_seed"]) == {"optimizer", "basic"}
    for s in TINY["seeds"]:
        assert "r_t0" in res["per_seed"]["basic"][s] and "r_tN" in res["per_seed"]["basic"][s]
        assert "theta_t0" in res["per_seed"]["optimizer"][s]


def test_e7_reports_population_and_births_per_arm():
    # The ablation distance conflates shape with N, so every arm must expose ref/abl pop + births.
    res = X.e7_ablation(TINY)
    assert "noise_floor" in res
    for name, arm in res["per_ablation"].items():
        for s in TINY["seeds"]:
            row = arm["per_seed"][s]
            assert {"distance", "ref_pop", "abl_pop", "ref_births", "abl_births"} <= set(row)


def test_run_all_writes_artifacts(tmp_path, monkeypatch):
    # run_all at the built-in quick profile writes 7 JSON + a SUMMARY.md; redirect output to tmp.
    monkeypatch.setattr(X, "RESULTS_DIR", tmp_path)
    results = X.run_all("quick", figures=False)
    assert len(results) == len(X.EXPERIMENTS)
    assert (tmp_path / "SUMMARY.md").exists()
    for r in results:
        assert (tmp_path / f"{r['id']}.json").exists()


def test_matplotlib_not_required():
    # The harness module must import and expose its API without matplotlib being imported as a
    # side effect (figures are behind a guarded, opt-in path).
    assert hasattr(X, "run_all") and hasattr(X, "distribution_distance")
    assert "matplotlib" not in sys.modules
