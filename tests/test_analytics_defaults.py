"""baseagent.analytics.defaults: the default-results catalogue and `sync`.

SYNTHETIC data only (analytics/fixtures/exp1-shapes/). Nothing here reads Experiment 1's files: the tracked catalogue
is only parsed, never synced. Release verification is stubbed with monkeypatch, as in test_analytics_exp1_adapter.py.
"""
from __future__ import annotations

import json
import pathlib
import shutil
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from baseagent.analytics import defaults, releases, results  # noqa: E402
from baseagent.analytics.adapters import exp1  # noqa: E402

SHAPES = "analytics/fixtures/exp1-shapes"


@pytest.fixture(autouse=True)
def registry(tmp_path, monkeypatch):
    monkeypatch.setenv("BASEAGENT_RESULTS_REGISTRY", str(tmp_path / "reg.json"))


def _catalogue(tmp_path, entries) -> pathlib.Path:
    p = tmp_path / "catalogue.json"
    p.write_text(json.dumps({"schema": defaults.CATALOGUE_SCHEMA, "entries": entries}))
    return p


ENTRIES = [{"id": "syn-controls", "label": "synthetic controls", "study": "exp1-synthetic", "adapter": "exp1-controls",
            "source": f"{SHAPES}/controls_v99.json"},
           {"id": "syn-t51", "label": "synthetic T51", "study": "exp1-synthetic", "adapter": "exp1-t51",
            "source": f"{SHAPES}/t51/synthetic-model"}]


def _release(monkeypatch, rid="test-release"):
    monkeypatch.setattr(releases, "covers",
                        lambda path, sha: releases.Verdict(True, "test", {"id": rid, "publication": "test terms"}))


def test_the_tracked_catalogue_parses_and_names_tracked_sources():
    entries = defaults.load_catalogue()                   # parsed only: no source file is read
    assert entries and all(e["adapter"] in defaults.ADAPTERS for e in entries)
    assert all((ROOT / e["source"]).exists() and "journal" not in e["source"].lower() for e in entries)


def test_sync_imports_registers_and_selects_the_default_root(tmp_path):
    root = tmp_path / "defaults"
    res = defaults.sync(catalogue=_catalogue(tmp_path, ENTRIES), root=root, out=lambda *_: None)
    assert res["syn-controls"][0] == "imported" and len(res["syn-controls"][1]) == 1
    assert res["syn-t51"][0] == "imported" and res["syn-t51"][1]
    reg = results.load_registry()
    [r] = reg["roots"]
    assert r["label"] == defaults.LABEL and reg["selected"] == r["id"] and r["path"] == str(root.resolve())
    for x in res["syn-controls"][1] + res["syn-t51"][1]:
        assert (root / x / "manifest.json").is_file()


def test_a_second_sync_imports_nothing(tmp_path):
    cat, root = _catalogue(tmp_path, ENTRIES), tmp_path / "defaults"
    first = defaults.sync(catalogue=cat, root=root, out=lambda *_: None)
    n = len(list((root / "experiments").iterdir()))
    again = defaults.sync(catalogue=cat, root=root, out=lambda *_: None)
    assert {k: v[0] for k, v in again.items()} == {"syn-controls": "current", "syn-t51": "current"}
    assert again["syn-t51"][1] == first["syn-t51"][1]
    assert len(list((root / "experiments").iterdir())) == n


def test_the_selection_is_left_alone_once_registered(tmp_path):
    other = tmp_path / "mine"
    other.mkdir()
    cat, root = _catalogue(tmp_path, ENTRIES[:1]), tmp_path / "defaults"
    defaults.sync(catalogue=cat, root=root, out=lambda *_: None)
    mine = results.add_root(str(other), "mine")
    results.select_root(mine["id"])
    defaults.sync(catalogue=cat, root=root, out=lambda *_: None)
    assert results.load_registry()["selected"] == mine["id"]


def test_an_unreleased_entry_is_skipped_and_the_rest_go_on(tmp_path):
    repo = tmp_path / "repo"
    shutil.copytree(ROOT / SHAPES, repo / SHAPES)              # a copy is not a listed fixture: it needs a release
    root = tmp_path / "defaults"
    res = defaults.sync(catalogue=_catalogue(tmp_path, ENTRIES), root=root, repo=repo, out=lambda *_: None)
    assert {k: v[0] for k, v in res.items()} == {"syn-controls": "not-released", "syn-t51": "not-released"}
    assert not (root / "experiments").exists()


def test_cli_exit_codes(tmp_path):
    cat, root = _catalogue(tmp_path, ENTRIES[:1]), str(tmp_path / "defaults")
    assert defaults.main(["sync", "--catalogue", str(cat), "--root", root, "--only", "nope"]) == 2
    (tmp_path / "b").mkdir()
    broken = _catalogue(tmp_path / "b", [{"id": "gone", "adapter": "exp1-t51", "source": "no/such/folder"}])
    assert defaults.main(["sync", "--catalogue", str(broken), "--root", root]) == 1
    assert defaults.main(["sync", "--catalogue", str(cat), "--root", root]) == 0


def test_a_released_entry_carries_its_release(tmp_path, monkeypatch):
    repo = tmp_path / "repo"
    shutil.copytree(ROOT / SHAPES, repo / SHAPES)
    _release(monkeypatch)
    root = tmp_path / "defaults"
    res = defaults.sync(catalogue=_catalogue(tmp_path, ENTRIES[:1]), root=root, repo=repo, out=lambda *_: None)
    [x] = res["syn-controls"][1]
    man = json.loads((root / x / "manifest.json").read_text())
    assert man["release"] == {"id": "test-release", "publication": "test terms"}


def test_a_changed_source_is_imported_again_and_the_earlier_import_kept(tmp_path, monkeypatch):
    repo = tmp_path / "repo"
    shutil.copytree(ROOT / SHAPES, repo / SHAPES)
    _release(monkeypatch)
    cat, root = _catalogue(tmp_path, ENTRIES[:1]), tmp_path / "defaults"
    lines = []
    monkeypatch.setenv("BASEAGENT_FIXED_TIME", "2026-11-01T00:00:00Z")      # experiment folders are named by time
    first = defaults.sync(catalogue=cat, root=root, repo=repo, out=lambda *_: None)
    reg = repo / SHAPES / "regression_v98_v99.json"
    reg.write_text(reg.read_text() + "\n")
    monkeypatch.setenv("BASEAGENT_FIXED_TIME", "2026-11-02T00:00:00Z")
    second = defaults.sync(catalogue=cat, root=root, repo=repo, out=lines.append)
    assert second["syn-controls"][0] == "imported" and second["syn-controls"][1] != first["syn-controls"][1]
    assert any("earlier imports kept" in x for x in lines)
    assert (root / first["syn-controls"][1][0] / "manifest.json").is_file()


@pytest.mark.parametrize("bad", [
    {"id": "x", "adapter": "nope", "source": "a"},
    {"id": "x", "adapter": "exp1-t51", "source": "/abs"},
    {"id": "x", "adapter": "exp1-t51", "source": "a/../b"},
    {"id": "X Y", "adapter": "exp1-t51", "source": "a"},
    {"id": "x", "adapter": "exp1-t51", "source": "a", "extra": 1},
])
def test_a_malformed_catalogue_is_refused(tmp_path, bad):
    with pytest.raises(results.ResultsError):
        defaults.load_catalogue(_catalogue(tmp_path, [bad]))


def test_the_default_root_may_not_be_inside_experiment1(tmp_path):
    with pytest.raises(results.ResultsError, match="experiment1"):
        defaults.ensure_root(tmp_path / "AgenticCapital" / "experiment1" / "r")


def test_a_root_the_adapters_would_refuse_is_never_registered(tmp_path):
    if shutil.which("git") is None:
        pytest.skip("git not installed")
    repo = tmp_path / "repo"
    subprocess.run(["git", "init", "-q", str(repo)], check=True)   # a working tree in which the root is not ignored
    with pytest.raises(results.ResultsError, match="gitignored"):
        defaults.ensure_root(repo / "kept")
    assert results.load_registry()["roots"] == []


def test_list_reads_no_source_file(tmp_path, monkeypatch):
    def boom(*a, **k):
        raise AssertionError("a source was read")
    monkeypatch.setattr(exp1.Source, "__init__", boom)
    got = defaults.listing(catalogue=_catalogue(tmp_path, ENTRIES), root=tmp_path / "none", out=lambda *_: None)
    assert [e["id"] for e in got] == ["syn-controls", "syn-t51"]


def test_release_files_lists_exactly_what_sync_asks_the_release_about(tmp_path, monkeypatch):
    repo = tmp_path / "repo"
    shutil.copytree(ROOT / SHAPES, repo / SHAPES)
    asked = []

    def covers(path, sha):
        asked.append({"path": path, "sha256": sha})
        return releases.Verdict(True, "test", {"id": "test-release", "publication": "t"})
    monkeypatch.setattr(releases, "covers", covers)
    cat = _catalogue(tmp_path, ENTRIES)
    listed = defaults.release_files(catalogue=cat, events=True, repo=repo)
    defaults.sync(catalogue=cat, root=tmp_path / "defaults", events=True, repo=repo, out=lambda *_: None)
    key = lambda f: f["path"]  # noqa: E731
    assert sorted(listed, key=key) == sorted(asked, key=key)


def test_release_files_are_repository_relative(tmp_path):
    files = defaults.release_files(catalogue=_catalogue(tmp_path, ENTRIES), repo=ROOT)
    assert files and all(f["path"].startswith(f"{SHAPES}/") for f in files)
