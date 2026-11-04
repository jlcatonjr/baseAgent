"""models.analytics_specs:DGA: the DGA's analytics spec declares its transactions clock, and only reads the model."""
from __future__ import annotations

import json
import os
import pathlib
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from baseagent.analytics import OutputDir  # noqa: E402
from baseagent.analytics.batch import run_batch  # noqa: E402
from models.analytics_specs import DGA, DGA_REPORTERS, _dga_model_facet  # noqa: E402
from models.sugarscape import SugarscapeModel  # noqa: E402

BASE = {"n": 40}
DESIGN = {"steps": 8, "every": 1, "levels": ["model"], "seeds": {"base": 1, "replications": 2}, "params": {"base": BASE}}


def _table(out: pathlib.Path, run: str = "r1") -> dict:
    return json.loads((out / "runs" / run / "model.table.json").read_text())


def _column(tab: dict, name: str) -> list:
    i = [c["name"] for c in tab["columns"]].index(name)
    return [r[i] for r in tab["rows"]]


@pytest.mark.parametrize("name", ["llm_agents", "llm_budget", "llm_provider", "llm_model", "backend", "decisions", "operator_controller",
                                  "param_controller", "mutation_controller", "directed_mutation", "policy", "policy_controller",
                                  "breeds", "landscape", "nope"])
def test_only_listed_parameters(name):
    with pytest.raises(ValueError, match="unknown DGA parameters"):
        DGA.factory({**BASE, name: 1}, 1)


@pytest.mark.parametrize("value", [True, "60", None, [60]])
def test_parameters_are_numbers(value):
    with pytest.raises(ValueError, match="parameters are numbers"):
        DGA.factory({"n": value}, 1)


def test_rule_decisions_only():
    m = DGA.factory(BASE, 1)
    assert m._decisions == "rule"   # noqa: SLF001


def test_exchanges_is_the_only_cumulative_reporter(tmp_path):
    manifest = run_batch(DGA, DESIGN, OutputDir(tmp_path / "x"))
    declared = [r for r in manifest["declaration"]["reporters"] if r.get("cumulative")]
    assert [r["name"] for r in declared] == ["exchanges"]
    assert manifest["counts"]["completed"] == 2


def test_the_table_is_the_models_own_series_and_the_run_is_unchanged(tmp_path):
    run_batch(DGA, DESIGN, OutputDir(tmp_path / "x"))
    tab = _table(tmp_path / "x")
    direct = SugarscapeModel(seed=1, exchange=True, reproduction=True, herding=True, decisions="rule", **BASE)
    direct.run(DESIGN["steps"])   # Model.run records before the first step too, so the series line up from t = 0
    for name, *_ in DGA_REPORTERS:
        assert _column(tab, name) == [None if v != v else v for v in direct.data(name)]   # NaN reads as null
    assert _column(tab, "exchanges")[0] == 0 and sum(_column(tab, "exchanges")) > 0
    assert _column(tab, "population")[0] == BASE["n"]


def test_every_reporter_is_a_collected_series():
    m = DGA.factory(BASE, 1)
    assert {name for name, *_ in DGA_REPORTERS} <= set(m._collectors)   # noqa: SLF001


def test_the_trace_carries_the_same_values(tmp_path):
    run_batch(DGA, {**DESIGN, "seeds": {"base": 1, "replications": 1}}, OutputDir(tmp_path / "x"))
    tab = _table(tmp_path / "x")
    frames = json.loads(next((tmp_path / "x").rglob("*trace.json")).read_text())["frames"]
    assert [f["t"] for f in frames] == _column(tab, "t")
    assert [f["scalars"].get("exchanges") for f in frames] == _column(tab, "exchanges")


def test_a_tick_with_no_trades_reads_as_null_not_nan():
    m = DGA.factory(BASE, 1)   # before the first step no unit has traded, and the model records NaN
    assert _dga_model_facet(m)["average_price"] is None


def test_a_run_that_goes_extinct_keeps_recording():
    m = DGA.factory(BASE, 1)
    m.step()
    m.agents.clear()
    m.step()
    facet = _dga_model_facet(m)
    assert facet["population"] == 0 and facet["exchanges"] == 0


def test_byte_identical_across_hash_seeds(tmp_path):
    code = ("import sys, pathlib; sys.path.insert(0, sys.argv[2]);"
            "from tests.test_analytics_dga_spec import DESIGN, DGA, OutputDir, run_batch;"
            "run_batch(DGA, DESIGN, OutputDir(pathlib.Path(sys.argv[1])))")
    tables = []
    for seed in ("1", "2"):
        out = tmp_path / seed
        env = {**os.environ, "PYTHONHASHSEED": seed, "BASEAGENT_FIXED_TIME": "2026-10-30T00:00:00Z"}
        subprocess.run([sys.executable, "-c", code, str(out), str(ROOT)], check=True, env=env, cwd=ROOT)
        tables.append((out / "runs" / "r1" / "model.table.json").read_bytes())
    assert tables[0] == tables[1]
