"""baseagent.analytics.adapters.exp1: importing Experiment 1's control records and T51 results (metaplan P1, lane L-A).

SYNTHETIC data only: analytics/fixtures/exp1-shapes/ (exp1_shapes.py, key names only, invented values) and records
built on the fly from it. Nothing here reads Experiment 1's files. Release verification is stubbed with monkeypatch
where a test needs a release to verify, except `test_the_real_release_check_covers_both_adapters`, which signs a
record with a THROWAWAY key (KEY_DIR, RELEASE_DIR and PINNED_KEYS monkeypatched, as tests/test_analytics_release.py
does). No real release record or key is written or used.
"""
from __future__ import annotations

import gzip
import hashlib
import json
import pathlib
import shutil
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from baseagent.analytics import releases, results  # noqa: E402
from analytics.fixtures_gen import shapes as _shared_shapes  # noqa: E402
from baseagent.analytics.adapters import _gate, exp1, exp1_analysis, exp1_t51  # noqa: E402
from baseagent.checks import _schema  # noqa: E402
from baseagent.checks import runs as runs_check  # noqa: E402

SHAPES = ROOT / "analytics" / "fixtures" / "exp1-shapes"
CONTROLS = SHAPES / "controls_v99.json"
T51 = SHAPES / "t51" / "synthetic-model"
T51_V11 = SHAPES / "t51" / "synthetic-model-v11"   # the writer's full shape (2026-11-12)


shapes = _shared_shapes()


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
    made = exp1_t51.import_t51(T51, root)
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
    with pytest.raises(exp1.AdapterRefused, match="no verified release covers"):
        exp1.import_controls(d / "controls_v99.json", root)            # the W0 stub verifies nothing
    with pytest.raises(exp1.AdapterRefused, match="no verified release covers"):
        exp1_t51.import_t51(d / "t51" / "synthetic-model", root)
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
    with pytest.raises(exp1.AdapterRefused, match="does not verify"):
        exp1.import_controls(d / "controls_v99.json", root, release="other-release")


def test_release_refusals(tmp_path, root, monkeypatch):
    d = _copy_shapes(tmp_path)
    _release(monkeypatch, ok=False)
    with pytest.raises(exp1.AdapterRefused, match="no verified release"):
        exp1.import_controls(d / "controls_v99.json", root)
    _release(monkeypatch, per_file=lambda p: "a" if p.endswith("runs.jsonl.gz") else "b")
    with pytest.raises(exp1.AdapterRefused, match="different releases"):
        exp1.import_controls(d / "controls_v99.json", root)
    with pytest.raises(exp1.AdapterRefused, match="carry no release"):
        exp1.import_controls(CONTROLS, root, release="test-release")
    assert not (root / "experiments").exists()


def test_a_root_inside_a_git_tree_must_be_gitignored(tmp_path):
    repo = tmp_path / "repo"
    (repo / "kept").mkdir(parents=True)
    (repo / "ignored").mkdir()
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    (repo / ".gitignore").write_text("ignored/\n")
    with pytest.raises(exp1.AdapterRefused, match="not gitignored"):
        exp1.import_controls(CONTROLS, repo / "kept")
    assert exp1.import_controls(CONTROLS, repo / "ignored")["runs"] == 100
    # this repository's own tree: a folder that is not ignored is refused, analytics/fixtures/ is allowed
    assert exp1.check_root(ROOT / "analytics" / "fixtures", synthetic=True) == (ROOT / "analytics" / "fixtures").resolve()
    with pytest.raises(exp1.AdapterRefused, match="synthetic sources only"):     # S3: released data never goes there
        exp1.check_root(ROOT / "analytics" / "fixtures", synthetic=False)
    with pytest.raises(exp1.AdapterRefused, match="not gitignored"):
        exp1.check_root(ROOT / "baseagent", synthetic=True)


def test_never_written_inside_experiment1(tmp_path):
    r = tmp_path / "Projects" / "AgenticCapital" / "experiment1" / "out"
    r.mkdir(parents=True)
    with pytest.raises(exp1.AdapterRefused, match="experiment1"):
        exp1.import_controls(CONTROLS, r)
    assert not any(r.iterdir())


def test_a_linked_root_is_refused(tmp_path, root):
    link = tmp_path / "link"
    link.symlink_to(root)
    with pytest.raises(exp1.AdapterRefused, match="not a plain folder"):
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
    with pytest.raises(exp1.AdapterRefused, match=f"unknown key.*{key}"):
        exp1.import_controls(d / "controls_v99.json", root)
    assert not (root / "experiments").exists() or not any((root / "experiments").iterdir())


def test_unknown_keys_in_a_summary_or_a_t51_result_halt(tmp_path, root, monkeypatch):
    d = _copy_shapes(tmp_path)
    _release(monkeypatch)
    s = json.loads((d / "controls_v99.json").read_text())
    s["code"]["extra_hash"] = "0" * 64
    (d / "controls_v99.json").write_text(json.dumps(s))
    with pytest.raises(exp1.AdapterRefused, match="extra_hash"):
        exp1.import_controls(d / "controls_v99.json", root)
    f = sorted((d / "t51" / "synthetic-model").glob("*.result.json"))[0]
    r = json.loads(f.read_text())
    r["call_accounting"]["retries"] = 2
    f.write_text(json.dumps(r))
    with pytest.raises(exp1.AdapterRefused, match="retries"):
        exp1_t51.import_t51(d / "t51" / "synthetic-model", root)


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
def test_events_are_found_beside_a_final_record(tmp_path, monkeypatch):
    d = tmp_path / "final"
    shutil.copytree(SHAPES, d)
    (d / "controls_v99.json").rename(d / "controls_final_v99.json")
    (d / "controls_v99_runs.jsonl.gz").rename(d / "controls_final_v99_runs.jsonl.gz")
    (d / "events_v99").rename(d / "events_final_v99")
    _release(monkeypatch)
    out = tmp_path / "out"
    out.mkdir()
    made = exp1.import_controls(d / "controls_final_v99.json", out, events=True)
    runs = [json.loads(x) for x in gzip.decompress((out / made["experiment"] / "runs.jsonl.gz").read_bytes())
            .decode().splitlines() if x]
    assert any(r["files"] for r in runs)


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


# -- wave-3 review fixes ------------------------------------------------------------------------------------------
def test_the_dictionary_is_looked_up_by_name_and_level():
    """A1: eight names are both a run-level measure and a per-period field; each reporter takes its own level's entry."""
    d = json.loads(exp1.DICTIONARY.read_text())
    by = {(m["name"], m["level"]): m for m in d["measures"]}
    reps = {r["name"]: r for r in exp1.declaration(False, exp1.PERIOD_ONLY)["reporters"]}
    for name in exp1.MEASURES:
        m = by[(name, "run")]
        assert reps[name]["unit"] == m["unit"] and reps[name].get("description") == m["definition"], name
    assert reps["eff"]["description"].startswith("Efficiency: gains over the maximum per period, averaged")
    assert reps["trades"]["unit"] == by[("trades", "run")]["unit"] != by[("trades", "period")]["unit"]
    for name in exp1.PERIOD_ONLY:
        assert reps[name]["description"].startswith(by[(name, "period")]["definition"]), name
        assert reps[name]["description"].endswith("(a per-period field: no run-level value)")


def _t51_copy(tmp_path, change) -> pathlib.Path:
    d = _copy_shapes(tmp_path) / "t51" / "synthetic-model"
    for f in sorted(d.glob("*.result.json")):
        r = json.loads(f.read_text())
        change(f.name, r)
        f.write_text(json.dumps(r))
    return d


def test_t51_groups_by_phase_tier_and_cohort_and_carries_the_records_own_flags(tmp_path, root, monkeypatch):
    """A2: one experiment per (phase, tier, cohort); `excluded` from the record's own fixture / harness_verified flags
    only; the manifest says what "completed" means for an imported run."""
    def change(name, r):
        if name.startswith("LS-A_confirmatory"):
            r["cohort"] = 2
    d = _t51_copy(tmp_path, change)
    _release(monkeypatch)
    made = exp1_t51.import_t51(d, root)
    assert [(m["phase"], m["tier"], m["cohort"], m["runs"]) for m in made] == [
        ("confirmatory", "confirmatory", 1, 6), ("confirmatory", "confirmatory", 2, 6), ("pilot", "pilot", 1, 12)]
    assert made[0]["experiment"] != made[1]["experiment"] and "cohort-2" in made[1]["experiment"]
    for m in made:
        man = json.loads((root / m["experiment"] / "manifest.json").read_text())
        assert man["source"]["cohort"] == m["cohort"]
        assert "a result file exists" in man["source"]["note"] and "ANALYSIS.json" in man["source"]["note"]
        assert _check(root / m["experiment"])[0] == []
        for r in _runs(root / m["experiment"]):
            src = json.loads((d / f"{r['run_id']}.result.json").read_text())
            assert r["cohort"] == src["cohort"] and r["status"] == "completed"
            if src["fixture"]:
                assert r["excluded"]["rule"] == "fixture run (the record's own flag)"
                assert "harness_verified: false" in r["excluded"]["reason"]
            elif src["harness_verified"] is False:
                assert r["excluded"] == {"rule": "harness not verified (the record's own flag)",
                                         "reason": "The result file sets harness_verified: false."}
            else:
                assert r["excluded"] is None
    kinds = {json.dumps(r["excluded"], sort_keys=True) for m in made for r in _runs(root / m["experiment"])}
    assert len(kinds) == 3                                      # the fixture covers all three cases


def test_t51_imports_the_writers_full_shape(root):
    """The v11 fixture (exp1_shapes._result_v11) carries what the writer records beyond the 2026-10-30 listing:
    `unconstrained` (top level and under `manifest`, with world and tier), every optional profile key, a budget opt-out
    and nulls in served_by. It imports as a synthetic source; each run keeps `unconstrained` and the profile in its
    source, and a null in served_by becomes "(unreported)" (the run schema takes strings)."""
    made = exp1_t51.import_t51(T51_V11, root)
    seen, profiles, unreported = set(), set(), 0
    for m in made:
        assert _check(root / m["experiment"])[0] == []
        for r in _runs(root / m["experiment"]):
            src = json.loads((T51_V11 / f"{r['run_id']}.result.json").read_text())
            assert r["source"]["unconstrained"] is src["unconstrained"] is r["run_id"].startswith("LS-A")
            assert "unconstrained" not in r["params"]          # provenance only: config ids are unchanged
            assert r["source"]["model"] == src["model"]         # one profile per folder
            seen.add(r["source"]["unconstrained"])
            profiles |= set(src["model"]) - {"slug", "provider", "temperature", "top_p", "max_tokens",
                                             "frequency_penalty", "presence_penalty", "seed_policy"}
            unreported += r["llm"]["served_by"] == [["(unreported)", "synthetic-model"],
                                                    ["synthetic-provider", "(unreported)"]]
    assert seen == {True, False}
    assert profiles == {"min_p", "top_k", "reasoning", "jev_instruction"}
    assert unreported == 2                                      # one run per cell has the nulls


def _v11_copy(tmp_path, change) -> pathlib.Path:
    d = _copy_shapes(tmp_path) / "t51" / "synthetic-model-v11"
    for f in sorted(d.glob("*.result.json")):
        r = json.loads(f.read_text())
        change(f.name, r)
        f.write_text(json.dumps(r))
    return d


@pytest.mark.parametrize("change, match", [
    (lambda name, r: r.update(unconstrained="yes"), "unconstrained: expected true or false"),
    (lambda name, r: r["model"].update(reasoning={"effort": "low", "budget": 9}), r"\.model\.reasoning: unknown key.*budget"),
])
def test_t51_refuses_a_bad_unconstrained_or_reasoning_key(tmp_path, root, monkeypatch, change, match):
    d = _v11_copy(tmp_path, change)
    _release(monkeypatch)
    with pytest.raises(exp1.AdapterRefused, match=match):
        exp1_t51.import_t51(d, root)


def test_t51_allowlists_cover_the_result_writers_manifest_keys():
    """Drift guard: llm_runner.result_record copies MANIFEST_KEYS into the record, top level and under `manifest`.
    Read from the writer's source text (importing it binds the experiment's simulation)."""
    import ast
    import re as _re
    text = (ROOT / "baseagent" / "production" / "llm_runner.py").read_text()
    m = _re.search(r"^MANIFEST_KEYS = (\(.*?\))$", text, _re.M)
    assert m, "MANIFEST_KEYS is no longer a one-line tuple in llm_runner.py; update this guard"
    keys = set(ast.literal_eval(m.group(1)))
    assert "unconstrained" in keys and len(keys) == 11
    assert keys <= exp1_t51.RESULT_KEYS
    assert keys <= exp1_t51.RESULT_MANIFEST_KEYS


def test_t51_model_profile_allowlists_cover_every_experiment_config():
    """Drift guard: the writer accepts exactly llm.profile_keys + llm.optional_profile_keys of the experiment config
    (llm_runner, `unknown = sorted(set(frozen) - ...)`), and reasoning over llm.reasoning_values. Every config version
    is checked, so results written under an older one are covered too."""
    cfgs = sorted((ROOT / "Projects" / "AgenticCapital" / "experiment1" / "config").glob("experiment1_v*.json"))
    assert cfgs, "no experiment1 config found"
    for p in cfgs:
        llm = json.loads(p.read_text()).get("llm") or {}
        assert set(llm.get("profile_keys", ())) | set(llm.get("optional_profile_keys", ())) <= exp1_t51.LLM_MODEL_KEYS, \
            p.name
        assert set(llm.get("reasoning_values") or ()) <= exp1_t51.REASONING_KEYS, p.name


def test_controls_halt_when_no_declared_cell_key_matches_the_runs(tmp_path, root, monkeypatch):
    """A6: the summary's cell keys in another format would make the runs-per-cell check compare nothing."""
    d = _copy_shapes(tmp_path)
    s = json.loads((d / "controls_v99.json").read_text())
    s["cells"] = {k.replace("|", "/"): v for k, v in s["cells"].items()}
    (d / "controls_v99.json").write_text(json.dumps(s))
    _release(monkeypatch)
    with pytest.raises(exp1.AdapterRefused, match="none of its 4 cell keys"):
        exp1.import_controls(d / "controls_v99.json", root)
    assert not (root / "experiments").exists()


def test_a_shapes_file_not_listed_in_the_fixture_index_is_not_synthetic(tmp_path, root, monkeypatch):
    """A8: lying under exp1-shapes/ is not enough; the path and sha256 must be in analytics/fixtures/index.json."""
    idx = json.loads(_gate.INDEX.read_text())
    idx["files"] = [f for f in idx["files"] if f["path"] != "exp1-shapes/controls_v99_runs.jsonl.gz"]
    fake = tmp_path / "index.json"
    fake.write_text(json.dumps(idx))
    monkeypatch.setattr(_gate, "INDEX", fake)
    with pytest.raises(exp1.AdapterRefused, match="no verified release covers"):
        exp1.import_controls(CONTROLS, root)
    for f in idx["files"]:                                      # a listed path with another sha256 does not count
        if f["path"] == "exp1-shapes/controls_v99.json":
            f["sha256"] = "0" * 64
    fake.write_text(json.dumps(idx))
    with pytest.raises(exp1.AdapterRefused, match="no verified release covers"):
        exp1.import_controls(CONTROLS, root)
    assert not (root / "experiments").exists()


def test_the_real_release_check_covers_both_adapters(tmp_path, root, monkeypatch):
    """H1: the REAL `releases.covers` (signature, pinned key, coverage by repository-relative path and sha256) over a
    record signed with a throwaway key, for the controls import and for exp1_analysis. Sources sit in a temporary git
    working tree, so the paths asked about are relative to it."""
    pytest.importorskip("cryptography")
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    key = Ed25519PrivateKey.generate()
    kd, rd = tmp_path / "keys", tmp_path / "releases"
    kd.mkdir()
    rd.mkdir()
    pem = key.public_key().public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo)
    (kd / "operator-k1.pub.pem").write_bytes(pem)
    monkeypatch.setattr(releases, "KEY_DIR", kd)
    monkeypatch.setattr(releases, "RELEASE_DIR", rd)
    monkeypatch.setattr(releases, "PINNED_KEYS", {"operator-k1": hashlib.sha256(pem).hexdigest()})
    repo = tmp_path / "repo"
    repo.mkdir()
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    shutil.copytree(SHAPES, repo / "data")
    src = repo / "data"
    names = ["controls_v99.json", "controls_v99_runs.jsonl.gz", "regression_v98_v99.json",
             "t51/synthetic-model/ANALYSIS.json"]
    files = [{"path": f"data/{n}", "sha256": hashlib.sha256((src / n).read_bytes()).hexdigest()} for n in names]

    def publish(rid, listed):
        rec = {"schema": "baseagent-release/v1", "id": rid,
               "released_by": [{"name": "John", "date": "2026-10-29", "channel": "e-mail"},
                               {"name": "Kevin", "date": "2026-10-29", "channel": "meeting"}],
               "recorded_by": "operator", "recipients": ["collaborators"], "publication": "Collaborators only.",
               "expires": None, "revoked": False, "files": listed, "excluded": ["*journal*"]}
        rec["signature"] = {"scheme": "ed25519", "key_id": "operator-k1", "sig": key.sign(releases.canonical(rec)).hex()}
        (rd / f"{rid}.json").write_text(json.dumps(rec))

    publish("r1", files)
    made = exp1.import_controls(src / "controls_v99.json", root, release="r1")
    man = json.loads((root / made["experiment"] / "manifest.json").read_text())
    assert man["release"] == {"id": "r1", "publication": "Collaborators only."} and man["source"]["synthetic"] is False
    doc = exp1_analysis.convert_file(src / "t51" / "synthetic-model" / "ANALYSIS.json", release="r1")
    assert doc["synthetic"] is False and doc["sources"][0]["release"] == "r1"
    # the same bytes under a path the record does not list, or a listed path with other bytes, are not covered
    (rd / "r1.json").unlink()
    publish("r2", [dict(f, path=f["path"].replace("data/", "elsewhere/")) for f in files])
    with pytest.raises(exp1.AdapterRefused, match="no verified release covers"):
        exp1.import_controls(src / "controls_v99.json", root)
    with pytest.raises(exp1.AdapterRefused, match="no verified release covers"):
        exp1_analysis.convert_file(src / "t51" / "synthetic-model" / "ANALYSIS.json")


def test_an_import_records_its_importer(root, monkeypatch):
    """source.importer (the T51 remediation plan, R3): the package version and a sha256 over the import closure's files;
    left out while BASEAGENT_FIXED_TIME is set, so fixtures regenerate byte-identically."""
    from baseagent import __version__
    monkeypatch.delenv("BASEAGENT_FIXED_TIME", raising=False)
    [m] = [x for x in exp1_t51.import_t51(T51_V11, root)]
    for name in ("experiment.json", "manifest.json"):
        imp = json.loads((root / m["experiment"] / name).read_text())["source"]["importer"]
        assert imp["package_version"] == __version__ and len(imp["closure_sha256"]) == 64 and imp["files"] > 20
        assert len(imp["format_sha256"]) == 64 and imp["format_sha256"] != imp["closure_sha256"]
    assert exp1.importer_identity() == exp1_t51.importer_identity()          # exp1 reaches exp1_t51 (its CLI)
    monkeypatch.setenv("BASEAGENT_FIXED_TIME", "2026-10-30T00:00:00Z")
    assert exp1_t51.importer_identity() is None


def test_a_refusal_names_the_module_that_holds_the_allowlist(tmp_path, root, monkeypatch):
    d = _v11_copy(tmp_path, lambda name, r: r.update(surprise=1))
    _release(monkeypatch)
    with pytest.raises(exp1.AdapterRefused, match=r"extend it in baseagent/analytics/adapters/exp1_t51\.py"):
        exp1_t51.import_t51(d, root)
    c = _copy_shapes(tmp_path / "c")
    s = json.loads((c / "controls_v99.json").read_text())
    s["surprise"] = 1
    (c / "controls_v99.json").write_text(json.dumps(s))
    with pytest.raises(exp1.AdapterRefused, match=r"extend it in baseagent/analytics/adapters/exp1\.py"):
        exp1.import_controls(c / "controls_v99.json", root)
