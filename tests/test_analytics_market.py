"""The CDA analytics spec and the CDA measure dictionary (metaplan P6 and P8, lane L-E).

The spec (`models.analytics_specs:CDA`) drives `CDAMarketModel` (institution "kevin_cda") one period per step through
its public API and its `recorder`; the dictionary (`baseagent/analytics/dictionaries/cda-measures.json`) was written
from the specifications only. These tests read no Experiment 1 result: the measure names come from the synthetic
shapes generator, and the only Experiment 1 files opened are its specification documents, to check that each cited
line exists.
"""
from __future__ import annotations

import json
import pathlib
import re
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from baseagent.analytics import Collector, OutputDir  # noqa: E402
from baseagent.analytics import batch  # noqa: E402
from baseagent.checks import _schema  # noqa: E402
from baseagent.checks import runs as runs_check  # noqa: E402
from baseagent.checks import trace as trace_check  # noqa: E402
from baseagent.markets.cda.model import CDAMarketModel  # noqa: E402
from baseagent.markets.cda.v15 import WORLDS  # noqa: E402
from models.analytics_specs import CDA, CDA_DICTIONARY, CDAPeriods, ce_band, cda_reference  # noqa: E402

from analytics.fixtures_gen import shapes  # noqa: E402

exp1_shapes = shapes()   # synthetic key names only

DICT = json.loads(CDA_DICTIONARY.read_text(encoding="utf-8"))
SOURCE = re.compile(r"^[A-Za-z0-9_./-]+\.md:[1-9][0-9]*(-[1-9][0-9]*)?$")   # a line, or a range of lines
UNDEFINED = "undefined in spec"


# -- P8: the measure dictionary ------------------------------------------------------------------------------------
def test_dictionary_validates_against_the_measures_schema():
    assert list(_schema.iter_errors(DICT, _schema.load_schema("measures"))) == []
    assert DICT["schema"] == "baseagent-measures/v1"


def test_dictionary_has_the_39_run_measures_and_13_period_fields():
    run = [m["name"] for m in DICT["measures"] if m["level"] == "run"]
    per = [m["name"] for m in DICT["measures"] if m["level"] == "period"]
    assert run == exp1_shapes.MEASURES and len(run) == 39
    assert per == exp1_shapes.PERIOD_FIELDS and len(per) == 13


def test_every_source_is_a_spec_line_or_undefined():
    for m in DICT["measures"]:
        assert m["source"] == UNDEFINED or SOURCE.match(m["source"]), m
        assert (m["definition"] == UNDEFINED) == (m["source"] == UNDEFINED), m
        if m["source"] != UNDEFINED:
            path, span = m["source"].rsplit(":", 1)
            assert path.startswith(("docs/specs/", "Projects/AgenticCapital/experiment1/spec/")), m   # specs only
            lines = (ROOT / path).read_text(encoding="utf-8").splitlines()
            lo, _, hi = span.partition("-")
            lo, hi = int(lo), int(hi or lo)
            assert lo <= hi <= len(lines) and all(lines[i - 1].strip() for i in range(lo, hi + 1)), m
            assert m["definition"].strip() and len(m["definition"]) < 400, m


# -- P6: the CDA spec ---------------------------------------------------------------------------------------------
def test_one_step_is_one_period():
    drv = CDA.factory({"strategy": "ZI-C"}, 3)
    assert isinstance(drv, CDAPeriods) and drv.ticks == 0
    drv.step()
    assert drv.ticks == 1 and drv.market.period == 0 and len(drv.market.period_records) == 1
    drv.step()
    assert drv.ticks == 2 and drv.market.period == 1


@pytest.mark.parametrize("seed", [1, 7, 2026])
@pytest.mark.parametrize("strategy", ["ZI-C", "ZI-U", "TAKE", "ZIP", "GD"])
def test_collecting_does_not_change_the_market(strategy, seed):
    """The driver with its recorder gives the same periods as the model run plainly (no recorder): every plain
    strategy, three seeds, `period_records` compared whole."""
    c = Collector(CDA.declaration, levels=("model",))
    drv = CDA.factory({"strategy": strategy}, seed)
    c.drive(drv, 3)
    plain = CDAMarketModel(WORLDS["symmetric"], institution="kevin_cda", strategies=strategy, seed=seed, grid_low=10,
                           initial_wealth=100)
    assert drv.market.period_records == plain.run(3)
    rows = c.tables["model"].rows
    assert [r[0] for r in rows] == [0, 1, 2, 3]
    cols = [x["name"] for x in c.tables["model"].columns]
    assert [r[cols.index("trades")] for r in rows[1:]] == [p["trades"] for p in plain.period_records]


def test_the_time_key_takes_the_declarations_time_unit():
    """A9: a period model's key column `t` is in periods, not ticks."""
    c = Collector(CDA.declaration, levels=("model",))
    t = c.tables["model"].columns[0]
    assert (t["name"], t["unit"], t["role"]) == ("t", "period", "key") and t["description"].startswith("period")


@pytest.mark.parametrize("params", [{"llm_agents": True}, {"llm_agents": 1, "strategy": "ZI-C"}, {"backend": "x"},
                                    {"llm_budget": 5}, {"llm_access": "external"}])
def test_llm_parameters_are_refused(params):
    with pytest.raises(ValueError, match="LLM parameters refused"):
        CDA.factory(params, 0)


@pytest.mark.parametrize("params", [{"strategy": "LLM-A"}, {"strategy": "ZIP-tuned"}, {"world": "flat"}, {"turns2": 3}])
def test_other_parameters_are_checked(params):
    with pytest.raises(ValueError):
        CDA.factory(params, 0)


def test_declaration_is_a_period_market_with_dictionary_reporters():
    d = CDA.declaration
    assert d.portrayal["kind"] == "market" and d.portrayal["time_unit"] == "period"
    assert d.stop is None and not d.augmented
    per = {m["name"]: m for m in DICT["measures"] if m["level"] == "period"}
    for r in d.reporters:
        assert r.name in per and r.unit == per[r.name]["unit"], r
        if per[r.name]["source"] != UNDEFINED:
            assert per[r.name]["source"] in r.description


@pytest.mark.parametrize("world", sorted(WORLDS))
def test_reference_comes_from_the_model(world):
    drv = CDA.factory({"world": world}, 0)
    ref = cda_reference(drv)
    md = drv.market.metadata()
    assert (ref["ce_price"], ref["ce_quantity"]) == (md["ce_price"], md["ce_quantity"])
    lo, hi = ref["price_band"]
    assert (lo + hi) / 2 == md["ce_price"] and (lo, hi) == ce_band(drv.market.values, drv.market.costs)


def test_batch_traces_and_records_pass_their_checks(tmp_path, capsys):
    design = {"steps": 2, "levels": ["model"], "seeds": {"base": 1, "replications": 2},
              "params": {"factorial": {"strategy": ["ZI-C", "GD"]}}}
    m = batch.run_batch(CDA, design, OutputDir(tmp_path / "b"))
    assert m["counts"] == {"completed": 4, "censored": 0, "failed": 0}
    assert m["declaration"]["portrayal"]["kind"] == "market"
    assert runs_check.run(str(tmp_path / "b")) == 0
    assert json.loads(capsys.readouterr().out)["verdict"] == "PASS"
    for r in m["runs"]:
        p = tmp_path / "b" / r["files"]["trace"]["path"]
        assert trace_check.run(str(p)) == 0
        assert json.loads(capsys.readouterr().out)["verdict"] == "PASS"
        tr = json.loads(p.read_text())
        kinds = {e["kind"] for e in tr["events"]}
        assert kinds == {"quote", "trade", "book"}
        assert [f["t"] for f in tr["frames"]] == [0, 1, 2]
        assert tr["metadata"]["reference"]["ce_price"] == tr["metadata"]["ce_price"]
        assert sum(e["kind"] == "book" for e in tr["events"]) == 2                     # one book per period
        q = next(e for e in tr["events"] if e["kind"] == "quote")
        assert {"price", "side", "who", "bid", "ask", "outcome", "turn", "seq"} <= set(q)
        trades = [e for e in tr["events"] if e["kind"] == "trade"]
        assert len(trades) == sum(f["scalars"]["trades"] for f in tr["frames"][1:])


def test_the_committed_market_fixture_passes_its_checks(capsys):
    root = ROOT / "analytics" / "fixtures" / "cda-market"
    assert runs_check.run(str(root)) == 0
    assert json.loads(capsys.readouterr().out)["verdict"] == "PASS"
    man = json.loads((root / "manifest.json").read_text())
    assert {r["params"]["strategy"] for r in man["runs"]} <= {"ZI-C", "ZI-U", "TAKE", "ZIP", "GD"}
    for r in man["runs"]:
        assert r["time_unit"] == "period" and r["reference"]["ce_price"] == 60.0     # the v15 symmetric world
        assert trace_check.run(str(root / r["files"]["trace"]["path"])) == 0
        capsys.readouterr()


def test_the_market_model_module_is_unchanged_by_this_lane():
    """The analytics work reads `baseagent/markets/**` through its public API only (metaplan rule): this branch makes
    no change there since it left main. Skipped where origin/main is not available (e.g. a shallow CI clone)."""
    mb = subprocess.run(["git", "merge-base", "HEAD", "origin/main"], cwd=ROOT, capture_output=True, text=True)
    if mb.returncode != 0:
        pytest.skip("origin/main is not available here")
    base = mb.stdout.strip()
    diff = subprocess.run(["git", "diff", "--name-only", base, "--", "baseagent/markets/"], cwd=ROOT,
                          capture_output=True, text=True)
    assert diff.returncode == 0 and diff.stdout.strip() == ""
