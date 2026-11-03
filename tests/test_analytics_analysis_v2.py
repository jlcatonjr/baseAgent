"""Tests for the ANALYSIS.json -> baseagent-analysis/v2 (DRAFT) adapter (metaplan lane L-C, plan P3).

Every input here is SYNTHETIC: the exp1-shapes fixture (`analytics/fixtures_gen/exp1_shapes.py`, invented values in
the key shape of Experiment 1's ANALYSIS.json) or a copy of it. No Experiment 1 file is read.
"""
from __future__ import annotations

import copy
import hashlib
import json
import pathlib
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from baseagent.analytics.adapters import _gate  # noqa: E402
from baseagent.analytics.adapters import exp1_analysis as ad  # noqa: E402
from baseagent.checks import _schema  # noqa: E402

SRC = ROOT / "analytics" / "fixtures" / "exp1-shapes" / "t51" / "synthetic-model" / "ANALYSIS.json"
V2 = ROOT / "analytics" / "fixtures" / "example.analysis.v2.json"


def _shapes():
    from analytics.fixtures_gen import shapes
    return shapes()


@pytest.fixture(scope="module")
def src() -> dict:
    return json.loads(SRC.read_text())


@pytest.fixture(scope="module")
def doc() -> dict:
    return ad.convert_file(SRC)


def _convert(obj: dict) -> dict:
    return ad.convert(obj, source_path="synthetic", sha256="0" * 64, synthetic=True)


def test_round_trip_validates_against_the_schema(doc):
    assert doc["schema"] == "baseagent-analysis/v2"
    assert list(_schema.iter_errors(doc, _schema.load_schema("analysis"))) == []
    jsonschema = pytest.importorskip("jsonschema")
    jsonschema.Draft202012Validator(_schema.load_schema("analysis")).validate(doc)


def test_one_comparison_per_contrast_and_nothing_lost(src, doc):
    assert [c["id"] for c in doc["comparisons"]] == [k for k in ad.CONTRAST_IDS if k in src["contrasts"]]
    assert doc["details"] == {k: v for k, v in src.items() if k != "contrasts"}
    for c in doc["comparisons"]:
        s = src["contrasts"][c["id"]]
        moved = {iv["kind"]: [iv["lo"], iv["hi"]] for iv in c["intervals"]}
        back = {**c["details"], **moved}
        back.pop(ad.N_NOTE, None)
        if "diff" in s:
            back["diff"] = c["estimate"]
        if c["n"] is not None:
            back[c["details"][ad.N_NOTE]] = c["n"]
        if "classification" in s:
            back["classification"] = c["verdict"]
        assert back == s, c["id"]


def test_intervals_keep_their_kind_and_a_null_level(src, doc):
    for c in doc["comparisons"]:
        s = src["contrasts"][c["id"]]
        assert [iv["kind"] for iv in c["intervals"]] == [k for k in s if k in ad.INTERVAL_KEYS]
        for iv in c["intervals"]:
            assert iv["level"] is None and iv["method"] is None
            assert [iv["lo"], iv["hi"]] == s[iv["kind"]]
        if "level" in s:
            assert c["details"]["level"] == s["level"]      # the contrast's single level stays in details


def test_verdict_estimate_and_n_are_the_files_own(src, doc):
    for c in doc["comparisons"]:
        s = src["contrasts"][c["id"]]
        assert c["verdict"] == s.get("classification")
        assert c["estimate"] == s.get("diff")
        if "n_llm" in s:
            assert (c["n"], c["details"][ad.N_NOTE]) == (s["n_llm"], "n_llm")
        elif "runs" in s:
            assert (c["n"], c["details"][ad.N_NOTE]) == (s["runs"], "runs")
        else:
            assert c["n"] is None and ad.N_NOTE not in c["details"]


def test_qualifiers_from_collapse_sensitivity(src, doc):
    by = {c["id"]: c for c in doc["comparisons"]}
    for cid, block in src["collapse_sensitivity"].items():
        assert by[cid]["qualifiers"] == [f"collapse sensitivity: {k} = {v if isinstance(v, str) else json.dumps(v)}"
                                         for k, v in block.items()]
    assert "collapse sensitivity: sensitive = no" in by["C1"]["qualifiers"]
    assert all(not c["qualifiers"] for c in doc["comparisons"] if c["id"] not in src["collapse_sensitivity"])


@pytest.mark.parametrize("where", ["top", "contrast", "collapse"])
def test_an_unknown_key_halts_naming_it(src, where):
    bad = copy.deepcopy(src)
    if where == "top":
        bad["surprise_block"] = 1
    elif where == "contrast":
        bad["contrasts"]["C2"]["surprise_block"] = 1
    else:
        bad["collapse_sensitivity"]["C1"]["surprise_block"] = 1
    with pytest.raises(ad.AdapterRefused, match="unknown key 'surprise_block'"):
        _convert(bad)


def test_an_unknown_contrast_halts(src):
    bad = copy.deepcopy(src)
    bad["contrasts"]["C9"] = bad["contrasts"]["C1"]
    with pytest.raises(ad.AdapterRefused, match="unknown key 'C9' in contrasts"):
        _convert(bad)


def test_a_malformed_interval_halts(src):
    bad = copy.deepcopy(src)
    bad["contrasts"]["C1"]["directional_interval"] = [0.1]
    with pytest.raises(ad.AdapterRefused, match="C1.directional_interval"):
        _convert(bad)


def test_the_allowlist_covers_the_synthetic_key_set():
    import random
    a = _shapes()._analysis(random.Random(0))
    assert set(a) <= ad.TOP_KEYS
    assert set().union(*(set(c) for c in a["contrasts"].values())) <= ad.CONTRAST_KEYS
    assert set().union(*(set(c) for c in a["collapse_sensitivity"].values())) <= ad.COLLAPSE_KEYS


def test_the_gate_refuses_a_file_outside_the_fixtures(tmp_path):
    copy_ = tmp_path / "ANALYSIS.json"
    copy_.write_bytes(SRC.read_bytes())
    with pytest.raises(ad.AdapterRefused, match="refused"):
        ad.convert_file(copy_)
    # also through a path that only looks like it is inside the fixture folder
    with pytest.raises(ad.AdapterRefused, match="refused"):
        ad.convert_file(_gate.SYNTHETIC / "t51" / ".." / ".." / "example.analysis.json")
    # a file copied INTO the synthetic folder is not exempt: its path and sha256 must be listed in fixtures/index.json
    planted = _gate.SYNTHETIC / "t51" / "synthetic-model" / "planted-test.json"
    try:
        planted.write_bytes(SRC.read_bytes())
        with pytest.raises(ad.AdapterRefused, match="no verified release covers"):
            ad.convert_file(planted)
    finally:
        planted.unlink(missing_ok=True)
    out = tmp_path / "out.json"
    r = subprocess.run([sys.executable, "-m", "baseagent.analytics.adapters.exp1_analysis", str(copy_), "--out", str(out)],
                       cwd=ROOT, capture_output=True, text=True)
    assert r.returncode == 2 and "refused" in r.stderr and not out.exists()


def test_the_gate_accepts_a_verified_release_only(tmp_path, monkeypatch):
    from baseagent.analytics import releases
    p = tmp_path / "ANALYSIS.json"
    p.write_bytes(SRC.read_bytes())
    monkeypatch.setattr(releases, "covers", lambda path, sha: releases.Verdict(False, "expired"))
    with pytest.raises(ad.AdapterRefused, match="expired"):
        ad.convert_file(p)
    seen = []
    monkeypatch.setattr(releases, "covers", lambda path, sha: seen.append((path, sha)) or releases.Verdict(True, "ok", {"id": "R1"}))
    d = ad.convert_file(p)
    assert d["synthetic"] is False and d["sources"][0]["release"] == "R1"
    assert seen == [(str(p.resolve()), hashlib.sha256(p.read_bytes()).hexdigest())]   # outside a git tree: absolute
    monkeypatch.setattr(releases, "check", lambda rid: releases.Verdict(True, "ok", {"id": rid}))
    with pytest.raises(ad.AdapterRefused, match="not by --release 'R2'"):
        ad.convert_file(p, release="R2")


def test_a_source_in_the_repository_is_asked_about_by_its_repository_relative_path(monkeypatch):
    from baseagent.analytics import releases
    seen = []
    monkeypatch.setattr(releases, "covers", lambda path, sha: seen.append(path) or None)
    with pytest.raises(ad.AdapterRefused, match="refused"):
        ad.convert_file(V2)
    assert seen == ["analytics/fixtures/example.analysis.v2.json"]


def test_the_source_is_read_once(monkeypatch):
    reads = []
    orig = _gate.Source.__init__

    def spy(self, path, base):
        reads.append(pathlib.Path(path).name)
        orig(self, path, base)
    monkeypatch.setattr(_gate.Source, "__init__", spy)
    rb, rt = pathlib.Path.read_bytes, pathlib.Path.read_text

    def once(orig):
        def f(self, *a, **k):
            assert self.resolve() != SRC.resolve(), "the source was read a second time"
            return orig(self, *a, **k)
        return f
    monkeypatch.setattr(pathlib.Path, "read_bytes", once(rb))
    monkeypatch.setattr(pathlib.Path, "read_text", once(rt))
    assert ad.convert_file(SRC)["synthetic"] is True and reads == ["ANALYSIS.json"]


@pytest.mark.parametrize("where", ["repo", "experiment1"])
def test_the_out_folder_follows_the_root_rule(tmp_path, where):
    """--out: never inside an experiment1 folder; inside the repository only when gitignored (the synthetic source
    here may not be written outside analytics/fixtures/ in the repository either)."""
    if where == "repo":
        out = ROOT / "baseagent" / "analytics" / "never-written.json"
    else:
        (tmp_path / "Projects" / "AgenticCapital" / "experiment1").mkdir(parents=True)
        out = tmp_path / "Projects" / "AgenticCapital" / "experiment1" / "v2.json"
    assert ad.main([str(SRC), "--out", str(out)]) == 2 and not out.exists()


def test_a_released_source_may_not_be_written_into_the_fixtures(tmp_path, monkeypatch, capsys):
    from baseagent.analytics import releases
    p = tmp_path / "ANALYSIS.json"
    p.write_bytes(SRC.read_bytes())
    monkeypatch.setattr(releases, "covers", lambda path, sha: releases.Verdict(True, "ok", {"id": "R1"}))
    out = ROOT / "analytics" / "fixtures" / "never-written.v2.json"
    assert ad.main([str(p), "--out", str(out)]) == 2 and not out.exists()
    assert "synthetic sources only" in capsys.readouterr().err


def test_cli_writes_create_only(tmp_path):
    out = tmp_path / "v2.json"
    cmd = [sys.executable, "-m", "baseagent.analytics.adapters.exp1_analysis", str(SRC), "--out", str(out)]
    r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    assert json.loads(out.read_text())["schema"] == "baseagent-analysis/v2"
    r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
    assert r.returncode == 2


def test_the_committed_fixture_is_the_adapters_output(doc):
    fx = json.loads(V2.read_text())
    assert fx == doc
    assert fx["synthetic"] is True and "Synthetic" in fx["title"]
