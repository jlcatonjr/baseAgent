"""baseagent.analytics.adapters.exp1: importing Experiment 1's control records and T51 results (metaplan P1, lane L-A).

SYNTHETIC data only: analytics/fixtures/exp1-shapes/ (exp1_shapes.py, key names only, invented values) and records
built on the fly from it. Nothing here reads Experiment 1's files. Release verification is stubbed with monkeypatch
where a test needs a release to verify (lane L-B implements `releases`); the real stub refuses everything.
"""
from __future__ import annotations

import gzip
import hashlib
import importlib.util
import json
import pathlib
import shutil
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from baseagent.analytics import releases, results  # noqa: E402
from baseagent.analytics.adapters import exp1  # noqa: E402
from baseagent.checks import _schema  # noqa: E402
from baseagent.checks import runs as runs_check  # noqa: E402

SHAPES = ROOT / "analytics" / "fixtures" / "exp1-shapes"
CONTROLS = SHAPES / "controls_v99.json"
T51 = SHAPES / "t51" / "synthetic-model"


def _shapes_module():
    spec = importlib.util.spec_from_file_location("exp1_shapes_t", ROOT / "analytics" / "fixtures_gen" / "exp1_shapes.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


shapes = _shapes_module()


def _runs(exp_dir: pathlib.Path) -> list:
    return [json.loads(x) for x in gzip.decompress((exp_dir / "runs.jsonl.gz").read_bytes()).decode().splitlines() if x]


def _check(exp_dir: pathlib.Path) -> tuple:
    findings, details = runs_check.check_dir(exp_dir)
    return findings, details


def _release(monkeypatch, rid="test-release", ok=True, per_file=None):
    """Make `releases.covers` verify (for these tests only); `per_file(path) -> id` gives different releases."""
    calls = []

    def covers(path, sha256):
        calls.append((path, sha256))
        if not ok:
            return releases.Verdict(False, "test: not verified", None)
        return releases.Verdict(True, "test", {"id": per_file(path) if per_file else rid, "publication": "test terms"})
    monkeypatch.setattr(releases, "covers", covers)
    monkeypatch.setattr(releases, "check", lambda r: releases.Verdict(r == rid, "test", {"id": rid}))
    return calls


@pytest.fixture
def root(tmp_path):
    r = tmp_path / "root"
    r.mkdir()
    return r


def _copy_shapes(tmp_path) -> pathlib.Path:
    d = tmp_path / "src"
    shutil.copytree(SHAPES, d)
    return d


# -- allowlists ---------------------------------------------------------------------------------------------------
def test_the_allowlists_match_the_shapes():
    assert list(exp1.MEASURES) == shapes.MEASURES and len(exp1.MEASURES) == 39
    assert list(exp1.PERIOD_FIELDS) == shapes.PERIOD_FIELDS


# -- controls round trip ------------------------------------------------------------------------------------------
def test_controls_round_trip(root):
    made = exp1.import_controls(CONTROLS, root, events=True)
    d = root / made["experiment"]
    man = json.loads((d / "manifest.json").read_text())
    exp = json.loads((d / "experiment.json").read_text())
    assert not list(_schema.iter_errors(man, _schema.load_schema("manifest")))
    assert not list(_schema.iter_errors(exp, _schema.load_schema("experiment")))
    findings, details = _check(d)
    assert findings == [] and details["runs"] == 100
    src = [json.loads(x) for x in gzip.decompress((SHAPES / "controls_v99_runs.jsonl.gz").read_bytes()).decode().splitlines()]
    recs = _runs(d)
    assert man["runs"] == [] and man["runs_table"]["rows"] == len(recs) == len(src) == 100
    assert gzip.decompress((d / "runs.jsonl.gz").read_bytes()) and (d / "runs.jsonl.gz").read_bytes()[4:8] == b"\0\0\0\0"
    for s, r in zip(src, recs):
        assert r["outputs"] == s["measures"] and r["seed"] == s["seed"] and r["status"] == "completed"
        assert r["periods"]["columns"] == shapes.PERIOD_FIELDS
        assert r["periods"]["rows"] == [[p[f] for f in shapes.PERIOD_FIELDS] for p in s["periods"]]
        assert r["time_unit"] == "period" and r["code"]["identity"] == s["code_sha"]
        assert r["source"]["adapter"] == "exp1" and r["source"]["sha256"] == hashlib.sha256(
            (SHAPES / "controls_v99_runs.jsonl.gz").read_bytes()).hexdigest()
        assert r["params"]["cell"].startswith(f"{s['world']}|{s['arm']}|")
    assert len(man["configs"]) == 4 and {c["params"]["cell"] for c in man["configs"]} == {
        "symmetric|ZI-C|Q5", "symmetric|ZIP|Q5", "lopsided|ZI-C|Qnone", "lopsided|ZI-C|Qnone|g1"}
    assert man["checks"]["determinism"]["replay_mismatches"] == 0
    assert man["checks"]["regression"] == {"regression_v98_v99.json": {"compared": 100, "largest_difference": 0.0}}
    assert all(v["declared"] == v["found"] == 25 for v in man["checks"]["runs_per_cell"].values())
    assert man["release"] is None and exp["release"] is None and man["source"]["synthetic"] is True
    assert "synthetic" in exp["tags"] and exp["name"].startswith("SYNTHETIC")
    assert [x["name"] for x in man["declaration"]["reporters"]][:39] == shapes.MEASURES
    assert man["code"]["identity"] == "6" * 64 and man["code"]["commit"] == "8" * 40
    # --events: the two runs with event files have them copied and listed with their sha256
    ev = [r for r in recs if r["files"]]
    assert len(ev) == 2
    for r in ev:
        name = f"{r['params']['world']}_{r['params']['arm']}_Q{r['params']['Q']}_g{r['params']['grid_step']}_{r['seed']}.jsonl.gz"
        assert (d / r["files"]["events"]["path"]).read_bytes() == (SHAPES / "events_v99" / name).read_bytes()
    # discovery and the results summary see the runs table
    s = results.summarise(root, d)
    assert s["runs"] == 100 and s["source_adapter"] == "exp1" and s["checks"]["determinism"]


def test_controls_without_events_reads_no_event_file(root, monkeypatch):
    read = []
    orig = exp1.Source.__init__

    def spy(self, path, base):
        read.append(pathlib.Path(path).name)
        orig(self, path, base)
    monkeypatch.setattr(exp1.Source, "__init__", spy)
    made = exp1.import_controls(CONTROLS, root)
    assert not any(n.endswith(".jsonl.gz") and n.startswith(("symmetric", "lopsided")) for n in read)
    assert all(not r["files"] for r in _runs(root / made["experiment"]))


def test_the_runs_check_cli_passes_on_an_import(root):
    made = exp1.import_controls(CONTROLS, root, events=True)
    p = subprocess.run([sys.executable, "-m", "baseagent.checks.runs", str(root / made["experiment"])], cwd=ROOT,
                       capture_output=True, text=True)
    assert p.returncode == 0, p.stdout + p.stderr
    assert json.loads(p.stdout)["verdict"] == "PASS"


def test_the_runs_check_catches_a_tampered_runs_table(root):
    made = exp1.import_controls(CONTROLS, root)
    d = root / made["experiment"]
    (d / "runs.jsonl.gz").write_bytes(gzip.compress(b"{}\n"))
    findings, _ = _check(d)
    assert any(f.code == "file" for f in findings)


# -- T51 round trip -----------------------------------------------------------------------------------------------
def test_t51_round_trip(root):
    made = exp1.import_t51(T51, root)
    assert [(m["phase"], m["tier"], m["runs"]) for m in made] == [("confirmatory", "confirmatory", 12), ("pilot", "pilot", 12)]
    for m in made:
        d = root / m["experiment"]
        findings, _ = _check(d)
        assert findings == []
        man = json.loads((d / "manifest.json").read_text())
        assert man["phase"] == m["phase"] and man["declaration"]["augmented"] is True
        assert {c["params"]["cell"] for c in man["configs"]} == {"LS-A", "LS-B"}
        for r in _runs(d):
            src = json.loads((T51 / f"{r['run_id']}.result.json").read_text())
            assert r["phase"] == src["phase"] and r["tier"] == src["tier"] and r["cohort"] == src["cohort"]
            assert r["outputs"] == src["measures"] and r["augmented"] is True
            llm = r["llm"]
            assert {k: llm[k] for k in src["call_accounting"]} == src["call_accounting"]
            assert (llm["usable"], llm["no_quote"], llm["model_calls"]) == (src["usable"], src["no_quote"], src["model_calls"])
            assert llm["cost_usd"] == pytest.approx(src["cost_by_source"]["reported"]["usd"]) and llm["cost_source"] == "reported"
            assert llm["served_by"] == src["served_by"] and llm["unreported"] == src["unreported"]
            assert r["params"]["llm_model"] == "synthetic-model" and r["source"]["model"]["slug"] == "synthetic-model"


# -- gates --------------------------------------------------------------------------------------------------------
def test_a_source_outside_the_synthetic_fixtures_needs_a_release(tmp_path, root):
    d = _copy_shapes(tmp_path)
    with pytest.raises(exp1.ImportRefused, match="no verified release covers"):
        exp1.import_controls(d / "controls_v99.json", root)            # the W0 stub verifies nothing
    with pytest.raises(exp1.ImportRefused, match="no verified release covers"):
        exp1.import_t51(d / "t51" / "synthetic-model", root)
    assert not (root / "experiments").exists()


def test_a_verified_release_is_recorded_and_must_cover_every_file(tmp_path, root, monkeypatch):
    d = _copy_shapes(tmp_path)
    calls = _release(monkeypatch)
    made = exp1.import_controls(d / "controls_v99.json", root, release="test-release", events=True)
    man = json.loads((root / made["experiment"] / "manifest.json").read_text())
    assert man["release"] == {"id": "test-release", "publication": "test terms"} and man["source"]["synthetic"] is False
    names = sorted(pathlib.Path(p).name for p, _ in calls)
    assert names == sorted(["controls_v99.json", "controls_v99_runs.jsonl.gz", "regression_v98_v99.json",
                            *(p.name for p in (d / "events_v99").iterdir())])
    assert all(sha == hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest() for p, sha in calls)
    with pytest.raises(exp1.ImportRefused, match="does not verify"):
        exp1.import_controls(d / "controls_v99.json", root, release="other-release")


def test_release_refusals(tmp_path, root, monkeypatch):
    d = _copy_shapes(tmp_path)
    _release(monkeypatch, ok=False)
    with pytest.raises(exp1.ImportRefused, match="no verified release"):
        exp1.import_controls(d / "controls_v99.json", root)
    _release(monkeypatch, per_file=lambda p: "a" if p.endswith("runs.jsonl.gz") else "b")
    with pytest.raises(exp1.ImportRefused, match="different releases"):
        exp1.import_controls(d / "controls_v99.json", root)
    with pytest.raises(exp1.ImportRefused, match="carry no release"):
        exp1.import_controls(CONTROLS, root, release="test-release")
    assert not (root / "experiments").exists()


def test_a_root_inside_a_git_tree_must_be_gitignored(tmp_path):
    repo = tmp_path / "repo"
    (repo / "kept").mkdir(parents=True)
    (repo / "ignored").mkdir()
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    (repo / ".gitignore").write_text("ignored/\n")
    with pytest.raises(exp1.ImportRefused, match="not gitignored"):
        exp1.import_controls(CONTROLS, repo / "kept")
    assert exp1.import_controls(CONTROLS, repo / "ignored")["runs"] == 100
    # this repository's own tree: a folder that is not ignored is refused, analytics/fixtures/ is allowed
    assert exp1.check_root(ROOT / "analytics" / "fixtures") == (ROOT / "analytics" / "fixtures").resolve()
    with pytest.raises(exp1.ImportRefused, match="not gitignored"):
        exp1.check_root(ROOT / "baseagent")


def test_never_written_inside_experiment1(tmp_path):
    r = tmp_path / "Projects" / "AgenticCapital" / "experiment1" / "out"
    r.mkdir(parents=True)
    with pytest.raises(exp1.ImportRefused, match="experiment1"):
        exp1.import_controls(CONTROLS, r)
    assert not any(r.iterdir())


def test_a_linked_root_is_refused(tmp_path, root):
    link = tmp_path / "link"
    link.symlink_to(root)
    with pytest.raises(exp1.ImportRefused, match="not a plain folder"):
        exp1.import_controls(CONTROLS, link)


# -- unknown keys halt --------------------------------------------------------------------------------------------
def _rewrite_runs(d: pathlib.Path, change) -> None:
    p = d / "controls_v99_runs.jsonl.gz"
    lines = [json.loads(x) for x in gzip.decompress(p.read_bytes()).decode().splitlines()]
    change(lines)
    shapes.gz_lines(p, lines)


@pytest.mark.parametrize("change, key", [
    (lambda ls: ls[3].update(surprise=1), "surprise"),
    (lambda ls: ls[0]["measures"].update(new_measure=0.5), "new_measure"),
    (lambda ls: ls[7]["periods"][2].update(odd=1), "odd"),
])
def test_an_unknown_key_halts_and_writes_nothing(tmp_path, root, monkeypatch, change, key):
    d = _copy_shapes(tmp_path)
    _rewrite_runs(d, change)
    _release(monkeypatch)
    with pytest.raises(exp1.ImportRefused, match=f"unknown key.*{key}"):
        exp1.import_controls(d / "controls_v99.json", root)
    assert not (root / "experiments").exists() or not any((root / "experiments").iterdir())


def test_unknown_keys_in_a_summary_or_a_t51_result_halt(tmp_path, root, monkeypatch):
    d = _copy_shapes(tmp_path)
    _release(monkeypatch)
    s = json.loads((d / "controls_v99.json").read_text())
    s["code"]["extra_hash"] = "0" * 64
    (d / "controls_v99.json").write_text(json.dumps(s))
    with pytest.raises(exp1.ImportRefused, match="extra_hash"):
        exp1.import_controls(d / "controls_v99.json", root)
    f = sorted((d / "t51" / "synthetic-model").glob("*.result.json"))[0]
    r = json.loads(f.read_text())
    r["call_accounting"]["retries"] = 2
    f.write_text(json.dumps(r))
    with pytest.raises(exp1.ImportRefused, match="retries"):
        exp1.import_t51(d / "t51" / "synthetic-model", root)


def test_status_and_reference_are_taken_as_the_data_says(tmp_path, root, monkeypatch):
    d = _copy_shapes(tmp_path)

    def change(ls):
        ls[0].update(status="failed", reason="synthetic failure")
        ls[1].update(reference={"ce_price": 100, "ce_quantity": 7, "price_band": [90, 110]})
        ls[2]["measures"]["price"] = float("nan")
    _rewrite_runs(d, change)
    _release(monkeypatch)
    made = exp1.import_controls(d / "controls_v99.json", root)
    recs = _runs(root / made["experiment"])
    assert recs[0]["status"] == "failed" and recs[0]["reason"] == "synthetic failure"
    assert recs[1]["reference"]["ce_price"] == 100 and recs[2]["outputs"]["price"] is None
    man = json.loads((root / made["experiment"] / "manifest.json").read_text())
    assert man["counts"]["failed"] == 1 and man["source"]["nonfinite_to_null"] == 1
    assert _check(root / made["experiment"])[0] == []


# -- the CLI ------------------------------------------------------------------------------------------------------
def test_cli_imports_into_a_registered_root(tmp_path, root, monkeypatch, capsys):
    monkeypatch.setenv("BASEAGENT_RESULTS_REGISTRY", str(tmp_path / "reg.json"))
    results.add_root(str(root), "imports")
    assert exp1.main(["controls", "--source", str(CONTROLS), "--root", "imports", "--events"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["experiments"][0]["runs"] == 100
    assert exp1.main(["t51", "--source", str(T51), "--root", "imports"]) == 0
    assert len(results.discover(str(root))) == 3
    assert exp1.main(["controls", "--source", str(CONTROLS), "--root", "nowhere"]) == 1
    assert "import refused" in capsys.readouterr().err


# -- the fixtures and a 44,000-run record ---------------------------------------------------------------------------
def test_the_fixture_import_matches_the_shapes_it_names():
    base = ROOT / "analytics" / "fixtures" / "results-exp1" / "experiments"
    exps = sorted(base.iterdir())
    assert len(exps) == 3
    for d in exps:
        man = json.loads((d / "manifest.json").read_text())
        assert man["release"] is None and man["source"]["synthetic"] is True
        folder = SHAPES if man["source"]["kind"] == "controls" else SHAPES / "t51"
        for f in man["source"]["files"]:
            assert hashlib.sha256((folder / f["path"]).read_bytes()).hexdigest() == f["sha256"], f["path"]
        assert _check(d)[0] == []


def test_a_44000_run_record_imports_and_reads_back(tmp_path, root, monkeypatch):
    src = shapes.write_controls(tmp_path / "big", runs_per_cell=11000)
    _release(monkeypatch)
    made = exp1.import_controls(src, root)
    assert made["runs"] == 44000 and made["counts"]["completed"] == 44000
    d = root / made["experiment"]
    findings, details = _check(d)
    assert findings == [] and details["runs"] == 44000
    man = json.loads((d / "manifest.json").read_text())
    assert man["runs"] == [] and man["runs_table"]["rows"] == 44000 and len(man["configs"]) == 4
    assert results.summarise(root, d)["runs"] == 44000
