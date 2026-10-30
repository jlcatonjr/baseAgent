"""P9: the conformance adapter (baseagent/analytics/adapters/conformance.py) -> baseagent-conformance/v1."""
from __future__ import annotations

import hashlib
import json
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from baseagent.analytics.adapters import conformance as conf  # noqa: E402
from baseagent.checks import _schema  # noqa: E402

EVIDENCE = ROOT / "experiments" / "harness" / "evidence"
PORTS = sorted(EVIDENCE.glob("cda_v15_port_*.json"))


def test_the_summary_is_schema_valid_and_lists_every_port():
    s = conf.summarise()
    assert not list(_schema.iter_errors(s, _schema.load_schema("conformance")))
    assert len(s["ports"]) == len(PORTS) >= 7
    assert {p["port"] for p in s["ports"]} >= {"c", "cpp", "endojs", "julia", "python-ref", "rust", "wasm"}


def test_verdicts_and_counts_are_carried_verbatim_with_each_source_hash():
    s = conf.summarise()
    by_path = {p["source"]["path"]: p for p in s["ports"]}
    for f in PORTS:
        raw = f.read_bytes()
        src = json.loads(raw)
        entry = by_path[f"experiments/harness/evidence/{f.name}"]
        assert entry["source"]["sha256"] == hashlib.sha256(raw).hexdigest()
        for k in ("port", "verdict", "commit", "date", "draw_level", "replay", "rng_check", "errors"):
            assert entry[k] == src[k], k


@pytest.mark.parametrize("bad", [
    "README.md",
    "experiments/harness/evidence/cda_v15_conformance_2026-10-12.json",   # in the folder, but not a port file
    "experiments/harness/evidence/cda_parity_2026-09-29.json",
    "experiments/harness/evidence/../evidence/cda_v15_port_c.json",
    "/etc/passwd",
])
def test_any_other_path_is_refused(bad):
    with pytest.raises(conf.AdapterRefused, match="refused"):
        conf.summarise([ROOT / bad if not bad.startswith("/") else bad])


def test_a_port_file_elsewhere_is_refused(tmp_path):
    copy = tmp_path / PORTS[0].name
    copy.write_bytes(PORTS[0].read_bytes())
    with pytest.raises(conf.AdapterRefused, match="not in experiments/harness/evidence"):
        conf.summarise([copy])


def test_only_the_seven_cleared_files_are_pinned_and_they_match():
    assert sorted(conf.PINNED) == sorted(f.name for f in PORTS if f.name.endswith("_2026-10-13.json"))
    assert len(conf.PINNED) == 7
    for f in PORTS:
        if f.name in conf.PINNED:
            assert hashlib.sha256(f.read_bytes()).hexdigest() == conf.PINNED[f.name], f.name


def test_an_uncleared_port_file_is_refused(tmp_path):
    d = tmp_path.joinpath(*conf.EVIDENCE_DIR)
    d.mkdir(parents=True)
    (d / "cda_v15_port_x_2026-10-13.json").write_text(json.dumps({"schema": "other/v1", "port": "x", "verdict": "PASS"}))
    with pytest.raises(conf.AdapterRefused, match="not one of the 7 evidence files cleared"):
        conf.summarise([d / "cda_v15_port_x_2026-10-13.json"], repo=tmp_path)
    for name in conf.PINNED:                      # an uncleared file beside the cleared ones is not read by default
        (d / name).write_bytes((EVIDENCE / name).read_bytes())
    assert len(conf.summarise(repo=tmp_path)["ports"]) == 7


def test_an_edited_cleared_file_is_refused(tmp_path):
    d = tmp_path.joinpath(*conf.EVIDENCE_DIR)
    d.mkdir(parents=True)
    name = sorted(conf.PINNED)[0]
    doc = json.loads((EVIDENCE / name).read_bytes())
    doc["verdict"] = "PASS (edited)"
    (d / name).write_text(json.dumps(doc))
    with pytest.raises(conf.AdapterRefused, match="does not match its pinned sha256"):
        conf.summarise([d / name], repo=tmp_path)


def test_a_summary_off_the_schema_is_not_written(tmp_path):
    s = conf.summarise()
    del s["ports"][0]["verdict"]
    with pytest.raises(conf.AdapterRefused, match="conformance.schema.json"):
        conf.write(s, tmp_path / "bad.json")
    assert not (tmp_path / "bad.json").exists()


def test_a_symbolic_link_is_refused(tmp_path):
    d = tmp_path.joinpath(*conf.EVIDENCE_DIR)
    d.mkdir(parents=True)
    (d / PORTS[0].name).symlink_to(PORTS[0])
    with pytest.raises(conf.AdapterRefused, match="symbolic link"):
        conf.summarise([d / PORTS[0].name], repo=tmp_path)


def test_the_cli_writes_create_only_and_refuses_other_paths(tmp_path, capsys):
    out = tmp_path / "c.json"
    assert conf.main(["--out", str(out)]) == 0
    assert json.loads(out.read_text())["schema"] == "baseagent-conformance/v1"
    assert conf.main(["--out", str(out)]) == 1                      # exists: not overwritten
    assert conf.main(["--out", str(tmp_path / "d.json"), str(ROOT / "README.md")]) == 1
    assert not (tmp_path / "d.json").exists()
    assert "refused" in capsys.readouterr().err


def test_the_fixture_is_what_the_adapter_writes():
    fx = json.loads((ROOT / "analytics" / "fixtures" / "conformance.json").read_text())
    assert fx == conf.summarise()
