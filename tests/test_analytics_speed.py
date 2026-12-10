"""Within-period speed: baseagent/analytics/speed.py (turn paths from a v15 event stream; the baseagent-turn-paths/v2
format, v1 still read; the checks that attach a path to its run) and the Experiment 1 importers' --turn-paths (adapters/exp1.py,
adapters/exp1_t51.py). Everything here is synthetic: the fixtures' invented shapes and streams built in the tests.
Nothing reads Experiment 1's files. Release verification is stubbed with monkeypatch where a test needs a release."""
from __future__ import annotations

import gzip
import json
import pathlib
import shutil
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from baseagent.analytics import releases, speed  # noqa: E402
from baseagent.analytics.adapters import exp1, exp1_t51  # noqa: E402
from baseagent.checks import runs as runs_check  # noqa: E402

SHAPES = ROOT / "analytics" / "fixtures" / "exp1-shapes"
TP_CONTROLS = SHAPES / "turn_paths_v99.json"
TP_T51 = SHAPES / "t51" / "turn_paths_synthetic-model.json"


def _runs(exp_dir: pathlib.Path) -> list:
    return [json.loads(x) for x in gzip.decompress((exp_dir / "runs.jsonl.gz").read_bytes()).decode().splitlines() if x]


def _release(monkeypatch, rid="test-release"):
    monkeypatch.setattr(releases, "covers", lambda path, sha: releases.Verdict(True, "test", {"id": rid, "publication": "test terms"}))
    monkeypatch.setattr(releases, "check", lambda r: releases.Verdict(r == rid, "test", {"id": rid}))


@pytest.fixture
def root(tmp_path):
    r = tmp_path / "root"
    r.mkdir()
    return r


# -- paths from an event stream -------------------------------------------------------------------------------------
VALUES, COSTS = [10, 8, 6], [1, 3, 5]           # buyers 0-2, sellers 3-5


def _stream(periods, stop="turn_limit"):
    """A minimal v15-shaped stream: each period a list of (turn0, buyer, seller) trades and the turns it used."""
    ev = [{"k": "start"}]
    for p, (trades, used) in enumerate(periods):
        ev.append({"k": "pstart", "p": p})
        for t, b, s in trades:
            ev.append({"k": "opp", "o": "stand", "t": t})
            ev.append({"k": "opp", "o": "trade", "t": t, "tr": {"buyer": b, "seller": s}})
        ev.append({"k": "pend", "ticks": used, "stop": stop, "trades": len(trades)})
    ev.append({"k": "end"})
    return ev


def test_paths_accumulate_gains_by_turn_and_hold_after_the_stop():
    ps = speed.paths_from_events(_stream([([(0, 0, 3), (2, 1, 4)], 4), ([], 2)]), VALUES, COSTS, turns=5)
    assert ps[0] == {"gains": [9, 9, 14, 14, 14], "stop_turn": 4,     # 10-1 at turn 1, 8-3 at turn 3
                     "stop": "turn_limit", "trades": [[1, 0, 3], [3, 1, 4]]}
    assert ps[1] == {"gains": [0, 0, 0, 0, 0], "stop_turn": 2, "stop": "turn_limit", "trades": []}


def test_two_trades_in_one_turn_are_both_recorded_and_match_the_gains():
    ps = speed.paths_from_events(_stream([([(1, 0, 3), (1, 1, 4)], 2)], stop="capacity"), VALUES, COSTS, turns=3)
    assert ps[0]["trades"] == [[2, 0, 3], [2, 1, 4]] and ps[0]["gains"] == [0, 14, 14] and ps[0]["stop"] == "capacity"
    assert speed.trades_match_gains(ps[0], VALUES, COSTS)
    assert not speed.trades_match_gains(dict(ps[0], trades=[[2, 0, 3]]), VALUES, COSTS)


def test_a_losing_trade_makes_the_path_fall():
    ps = speed.paths_from_events(_stream([([(0, 0, 3), (1, 2, 4)], 2)]), [10, 8, 1], COSTS, turns=3)
    assert ps[0]["gains"] == [9, 7, 7]                                 # buyer value 1, seller cost 3: -2


@pytest.mark.parametrize("periods, turns, match", [
    ([([(5, 0, 3)], 5)], 5, "outside 0..4"),
    ([([(0, 3, 0)], 2)], 5, "not a buyer and a seller"),
    ([([(3, 0, 3)], 2)], 5, "after the period's last turn"),
    ([([], 9)], 5, "outside 1..5"),
    ([([(0, 0, 3), (1, 0, 4)], 3)], 5, "trades twice"),
])
def test_a_malformed_stream_is_refused(periods, turns, match):
    with pytest.raises(speed.PathError, match=match):
        speed.paths_from_events(_stream(periods), VALUES, COSTS, turns=turns)


def test_a_trade_count_that_differs_from_the_drivers_is_refused():
    ev = _stream([([(0, 0, 3)], 2)])
    next(e for e in ev if e["k"] == "pend")["trades"] = 2
    with pytest.raises(speed.PathError, match="trade count"):
        speed.paths_from_events(ev, VALUES, COSTS, turns=5)


def test_trades_out_of_turn_order_are_refused():
    with pytest.raises(speed.PathError, match="out of turn order"):
        speed.paths_from_events(_stream([([(2, 0, 3), (1, 1, 4)], 3)]), VALUES, COSTS, turns=5)


def test_a_period_without_a_known_stop_cause_is_refused():
    with pytest.raises(speed.PathError, match="stop"):
        speed.paths_from_events(_stream([([], 2)], stop="other"), VALUES, COSTS, turns=5)


def test_a_stream_cut_inside_a_period_is_refused():
    ev = _stream([([(0, 0, 3)], 2)])[:-2]
    with pytest.raises(speed.PathError, match="ends inside a period"):
        speed.paths_from_events(ev, VALUES, COSTS, turns=5)


# -- the format and the attach checks -------------------------------------------------------------------------------
def _doc(**over):
    d = {"schema": speed.SCHEMA_V1, "kind": "controls", "turns": 3, "config_sha256": "2" * 64,
         "runs": [{"key": "k1", "trace_sha": "a" * 64, "max_gains": 10, "periods": [{"gains": [2, 5, 5], "stop_turn": 2}]}]}
    d.update(over)
    return d


def _doc2(**over):
    d = {"schema": speed.SCHEMA, "kind": "controls", "turns": 3, "config_sha256": "2" * 64,
         "runs": [{"key": "k1", "trace_sha": "a" * 64, "max_gains": 10, "n_buyers": 2, "n_sellers": 2,
                   "periods": [{"gains": [2, 5, 5], "stop_turn": 2, "stop": "quiet", "trades": [[1, 0, 2], [2, 1, 3]]}]}]}
    d.update(over)
    return d


def test_validate_accepts_v1_and_v2():
    assert speed.validate(_doc()) and speed.validate(_doc2())
    empty = _doc2()
    empty["runs"][0]["periods"][0].update(gains=[0, 0, 0], trades=[])
    assert speed.validate(empty)
    extra = _doc()                                   # a v1 document is read as v1: extra fields are not checked
    extra["runs"][0]["periods"][0]["trades"] = "anything"
    assert speed.validate(extra)


def _as_v2(tp: dict) -> dict:
    """A v1 fixture rewritten as v2 (counts and stop causes added; no trades, which the importers do not read)."""
    d = json.loads(json.dumps(tp))
    d["schema"] = speed.SCHEMA
    for r in d["runs"]:
        r.update(n_buyers=1, n_sellers=1)
        for p in r["periods"]:
            p.update(stop="turn_limit", trades=[])
    return d


def test_controls_import_reads_a_v2_file_as_it_reads_v1(root, tmp_path, monkeypatch):
    _release(monkeypatch)
    v2 = tmp_path / "turn_paths_v99.json"
    v2.write_text(json.dumps(_as_v2(json.loads(TP_CONTROLS.read_text()))))
    out = exp1.import_controls(SHAPES / "controls_v99.json", root, turn_paths=v2)
    runs = [r for r in _runs(root / out["experiment"]) if "turn_paths" in r]
    assert len(runs) == 30


@pytest.mark.parametrize("change, match", [
    (lambda d: d["runs"][0].pop("n_buyers"), "n_buyers"),
    (lambda d: d["runs"][0]["periods"][0].update(stop="halt"), "stop must be"),
    (lambda d: d["runs"][0]["periods"][0].update(trades=[[3, 0, 2]]), "non-decreasing within 1..2"),
    (lambda d: d["runs"][0]["periods"][0].update(trades=[[2, 0, 2], [1, 1, 3]]), "non-decreasing"),
    (lambda d: d["runs"][0]["periods"][0].update(trades=[[1, 2, 0]]), "does not name a buyer and a seller"),
    (lambda d: d["runs"][0]["periods"][0].update(trades=[[1, 0, 2], [2, 0, 3]]), "trades twice"),
    (lambda d: d["runs"][0]["periods"][0].update(trades=[[1, 0, True]]), "integers"),
])
def test_validate_refuses_a_malformed_v2_document(change, match):
    d = _doc2()
    change(d)
    with pytest.raises(speed.PathError, match=match):
        speed.validate(d)


@pytest.mark.parametrize("change, match", [
    (lambda d: d.update(schema="x"), "not a baseagent-turn-paths document"),
    (lambda d: d.update(kind="other"), "kind must be"),
    (lambda d: d["runs"].append(dict(d["runs"][0])), "appears twice"),
    (lambda d: d["runs"][0].update(trace_sha="nothex"), "trace_sha"),
    (lambda d: d["runs"][0].update(max_gains=0), "max_gains"),
    (lambda d: d["runs"][0]["periods"][0].update(gains=[1, 2]), "gains must be 3 numbers"),
    (lambda d: d["runs"][0]["periods"][0].update(gains=[2, 5, 6]), "change after the stop turn"),
    (lambda d: d["runs"][0]["periods"][0].update(stop_turn=4), "stop_turn"),
])
def test_validate_refuses_a_malformed_document(change, match):
    d = _doc()
    change(d)
    with pytest.raises(speed.PathError, match=match):
        speed.validate(d)


def test_attach_checks_the_trace_the_efficiency_the_count_and_the_stop():
    e = speed.validate(_doc())["runs"][0]
    assert speed.attach(e, trace_sha="a" * 64, effs=[0.5], turns=3, stops=[2]) == {
        "turns": 3, "max_gains": 10, "gains": [[2, 5, 5]], "stop_turn": [2]}
    with pytest.raises(speed.PathError, match="trace_sha differs"):
        speed.attach(e, trace_sha="b" * 64, effs=[0.5], turns=3)
    with pytest.raises(speed.PathError, match="recorded efficiency"):
        speed.attach(e, trace_sha="a" * 64, effs=[0.6], turns=3)
    with pytest.raises(speed.PathError, match="1 paths for 2 recorded periods"):
        speed.attach(e, trace_sha="a" * 64, effs=[0.5, 0.5], turns=3)
    with pytest.raises(speed.PathError, match="stops at turn 2, the run records 3"):
        speed.attach(e, trace_sha="a" * 64, effs=[0.5], turns=3, stops=[3])
    with pytest.raises(speed.PathError, match="no period efficiency"):
        speed.attach(e, trace_sha="a" * 64, effs=[None], turns=3)


# -- the importers ---------------------------------------------------------------------------------------------------
def test_controls_import_attaches_the_paths_and_counts_runs_without(root):
    out = exp1.import_controls(SHAPES / "controls_v99.json", root, turn_paths=TP_CONTROLS)
    d = root / out["experiment"]
    runs = _runs(d)
    tp = json.loads(TP_CONTROLS.read_text())
    with_paths = [r for r in runs if "turn_paths" in r]
    assert len(with_paths) == len(tp["runs"]) == 30
    r = with_paths[0]
    assert r["turn_paths"]["turns"] == 60 and len(r["turn_paths"]["gains"]) == len(r["periods"]["rows"])
    for g, row in zip(r["turn_paths"]["gains"], r["periods"]["rows"]):
        assert abs(g[-1] / r["turn_paths"]["max_gains"] - row[0]) <= speed.TOLERANCE
    man = json.loads((d / "manifest.json").read_text())
    assert man["source"]["turn_paths"]["runs_with_paths"] == 30 and man["source"]["turn_paths"]["runs_without_paths"] == 70
    assert any(f["path"] == "turn_paths_v99.json" for f in man["source"]["files"])
    assert runs_check.check_dir(d)[0] == []


def test_t51_import_attaches_the_paths_of_the_confirmatory_runs(root):
    made = exp1_t51.import_t51(SHAPES / "t51" / "synthetic-model", root, turn_paths=TP_T51)
    by_phase = {m["phase"]: root / m["experiment"] for m in made}
    conf, pilot = _runs(by_phase["confirmatory"]), _runs(by_phase["pilot"])
    assert all("turn_paths" in r for r in conf) and not any("turn_paths" in r for r in pilot)
    for r in conf:
        tp = r["turn_paths"]
        assert abs(tp["gains"][0][-1] / tp["max_gains"] - r["outputs"]["eff_first"]) <= speed.TOLERANCE
    for d in by_phase.values():
        assert runs_check.check_dir(d)[0] == []


def _raise_final(doc, by):
    """Raise the first run's period 1 final gains by `by`, from its stop turn on (so the file stays well-formed)."""
    p = doc["runs"][0]["periods"][0]
    for i in range(p["stop_turn"] - 1, doc["turns"]):
        p["gains"][i] = p["gains"][i] + by


def _tampered(tmp_path, src: pathlib.Path, change) -> pathlib.Path:
    doc = json.loads(src.read_text())
    change(doc)
    p = tmp_path / src.name
    p.write_text(json.dumps(doc))
    return p


@pytest.mark.parametrize("change, match", [
    (lambda d: d["runs"][0].update(trace_sha="f" * 64), "trace_sha differs"),
    (lambda d: _raise_final(d, 1.0), "recorded efficiency"),
    (lambda d: d["runs"].append({**d["runs"][0], "key": "nowhere|ZI-C|5|g5|1"}), "name no run"),
    (lambda d: d.update(config_sha256="3" * 64), "made under configuration"),
    (lambda d: d.update(kind="t51"), "not a controls one"),
])
def test_controls_refuse_a_mismatched_turn_paths_file_and_write_nothing(tmp_path, root, monkeypatch, change, match):
    _release(monkeypatch)
    bad = _tampered(tmp_path, TP_CONTROLS, change)
    with pytest.raises(exp1.AdapterRefused, match=match):
        exp1.import_controls(SHAPES / "controls_v99.json", root, turn_paths=bad, release="test-release")
    assert not (root / "experiments").exists() or not any((root / "experiments").iterdir())


@pytest.mark.parametrize("change, match", [
    (lambda d: d["runs"].append({**d["runs"][0], "key": "LS-B_confirmatory_999999"}), "name no result file"),
    (lambda d: d["runs"][0].update(trace_sha="f" * 64), "trace_sha differs"),
])
def test_t51_refuses_a_mismatched_turn_paths_file_and_writes_nothing(tmp_path, root, monkeypatch, change, match):
    _release(monkeypatch)
    bad = _tampered(tmp_path, TP_T51, change)
    with pytest.raises(exp1.AdapterRefused, match=match):
        exp1_t51.import_t51(SHAPES / "t51" / "synthetic-model", root, turn_paths=bad, release="test-release")
    assert not (root / "experiments").exists() or not any((root / "experiments").iterdir())


def test_t51_checks_every_entry_before_writing_any_experiment(tmp_path, root, monkeypatch):
    """A mismatched entry for a run of a LATER experiment (the pilot) must stop the import before the earlier one
    (confirmatory) is written (@security condition A, 2026-11-28)."""
    _release(monkeypatch)
    pilot = sorted(p.name[:-len(".result.json")] for p in (SHAPES / "t51" / "synthetic-model").glob("*_pilot_*.result.json"))[0]

    def add_bad_pilot(d):
        d["runs"].append({**d["runs"][0], "key": pilot, "trace_sha": "f" * 64})
    bad = _tampered(tmp_path, TP_T51, add_bad_pilot)
    with pytest.raises(exp1.AdapterRefused, match="trace_sha differs"):
        exp1_t51.import_t51(SHAPES / "t51" / "synthetic-model", root, turn_paths=bad, release="test-release")
    assert not (root / "experiments").exists() or not any((root / "experiments").iterdir())


def test_an_unlisted_turn_paths_file_needs_a_release(tmp_path, root):
    p = tmp_path / "turn_paths_v99.json"
    shutil.copy(TP_CONTROLS, p)
    with pytest.raises(exp1.AdapterRefused, match="no verified release covers"):
        exp1.import_controls(SHAPES / "controls_v99.json", root, turn_paths=p)


# ------------------------------------------------------------------ the operator tool's path module (pinned frameworks)
def _tool():
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "exp1_turn_paths_tool", pathlib.Path(__file__).resolve().parents[1] / "experiments/harness/exp1_turn_paths.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_the_tool_loads_the_path_module_from_a_named_file(tmp_path, monkeypatch):
    copy = tmp_path / "speed.py"
    copy.write_bytes(pathlib.Path(speed.__file__).read_bytes())
    monkeypatch.setenv("EXP1_SPEED_PY", str(copy))
    mod = _tool().load_speed()
    assert mod.SCHEMA == speed.SCHEMA and mod.__file__ == str(copy)


def test_the_tool_refuses_a_path_module_that_is_not_a_plain_file(tmp_path, monkeypatch):
    target = tmp_path / "speed.py"
    target.write_bytes(pathlib.Path(speed.__file__).read_bytes())
    link = tmp_path / "link.py"
    link.symlink_to(target)
    monkeypatch.setenv("EXP1_SPEED_PY", str(link))
    with pytest.raises(SystemExit, match="not a plain file"):
        _tool().load_speed()


def test_the_tool_refuses_a_path_module_whose_hash_differs(tmp_path, monkeypatch):
    copy = tmp_path / "speed.py"
    copy.write_bytes(pathlib.Path(speed.__file__).read_bytes())
    monkeypatch.setenv("EXP1_SPEED_PY", str(copy))
    monkeypatch.setenv("EXP1_SPEED_SHA", "0" * 64)
    with pytest.raises(SystemExit, match="differs from EXP1_SPEED_SHA"):
        _tool().load_speed()


def test_the_tool_writes_v2_entries_and_refuses_trades_that_do_not_give_the_gains(monkeypatch):
    tool = _tool()
    ev = _stream([([(0, 0, 3), (2, 1, 4)], 4)], stop="quiet")
    e = tool.entry(speed, "k", "a" * 64, ev, VALUES, COSTS, 21, 5)
    assert (e["n_buyers"], e["n_sellers"]) == (3, 3) and e["periods"][0]["stop"] == "quiet"
    doc = {"schema": speed.SCHEMA, "kind": "controls", "turns": 5, "config_sha256": "2" * 64, "runs": [e]}
    assert speed.validate(doc)
    monkeypatch.setattr(speed, "trades_match_gains", lambda p, v, c: False)
    with pytest.raises(SystemExit, match="do not reproduce its gains"):
        tool.entry(speed, "k", "a" * 64, ev, VALUES, COSTS, 21, 5)
