"""G2 runner (experiments/harness/runner.py): a within-model spec runs across seeds, reaches RAN,
reports INCONCLUSIVE-by-design (WHY pending, no informed control), writes a result file, and is
per-seed deterministic on the stub. Boundary specs are refused. Zero-spend stub only.
"""
import dataclasses
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

import pytest

from experiments.harness.runner import run_spec
from experiments.harness.spec import get_spec


class Stub:
    _b = re.compile(r"between (-?\d+) and (-?\d+)")

    def answer(self, prompt: str) -> str:
        m = self._b.search(prompt)
        return m.group(1) if m else "0"


def _small(spec_id, abm_cfg, steps=6, seeds=(1, 2, 3, 4)):
    return dataclasses.replace(get_spec(spec_id), seeds=seeds, steps=steps, cfg=abm_cfg)


def test_within_model_spec_runs_and_is_inconclusive_by_design(tmp_path):
    spec = _small("SUG-W1", dict(n=70, width=22, height=22))
    r = run_spec(spec, Stub, out_dir=tmp_path)
    assert r["ran"] is True
    assert r["decided"] > 0                              # H4: the tier actually decided
    assert r["why_pending"] is True
    assert "INCONCLUSIVE" in r["verdict"] or r["verdict"].startswith("FAIL-no-change")
    assert (tmp_path / "SUG-W1.json").exists()


def test_runner_is_per_seed_deterministic_on_stub():
    spec = _small("SUG-W1", dict(n=70, width=22, height=22))
    a = run_spec(spec, Stub, write=False)
    b = run_spec(spec, Stub, write=False)
    assert a["treatment_values"] == b["treatment_values"]
    assert a["baseline_values"] == b["baseline_values"]


def test_schelling_cell_runs():
    spec = _small("SCH-W1", dict(width=18, height=18))
    r = run_spec(spec, Stub, write=False)
    assert r["ran"] and r["decided"] > 0


def test_boundary_spec_is_refused_by_run_spec():
    with pytest.raises(ValueError):
        run_spec(get_spec("ZI-B2"), Stub, write=False)     # L5 boundary → boundary harness, not run_spec
