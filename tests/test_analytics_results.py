"""baseagent.analytics.results: the registry of results roots, discovery, recorded experiments and the read-only server."""
from __future__ import annotations

import http.client
import json
import os
import pathlib
import sys
import threading

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from baseagent.analytics import OutputDir, results  # noqa: E402
from baseagent.analytics.batch import run_batch  # noqa: E402
from baseagent.checks import _schema  # noqa: E402
from models.analytics_specs import SCHELLING  # noqa: E402

SMALL = {"steps": 4, "levels": ["model"], "seeds": {"base": 1, "replications": 2},
         "params": {"base": {"width": 8, "height": 8}, "factorial": {"threshold": [0.3, 0.6]}}}


@pytest.fixture
def registry(tmp_path, monkeypatch):
    p = tmp_path / "reg" / "roots.json"
    monkeypatch.setenv("BASEAGENT_RESULTS_REGISTRY", str(p))
    return p


def test_registry_add_select_remove(registry, tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    a.mkdir(), b.mkdir()
    ra = results.add_root(str(a), "first")
    rb = results.add_root(str(b))
    reg = results.load_registry()
    assert reg["selected"] == ra["id"] and [r["label"] for r in reg["roots"]] == ["first", "b"]
    with pytest.raises(results.ResultsError, match="already registered"):
        results.add_root(str(a))
    with pytest.raises(results.ResultsError, match="taken"):
        results.add_root(str(tmp_path), "first")
    with pytest.raises(results.ResultsError, match="not a folder"):
        results.add_root(str(tmp_path / "missing"))
    assert results.select_root("b")["id"] == rb["id"] and results.load_registry()["selected"] == rb["id"]
    results.remove_root(rb["id"])
    reg = results.load_registry()
    assert reg["selected"] == ra["id"] and len(reg["roots"]) == 1 and b.is_dir()      # files untouched
    with pytest.raises(results.ResultsError, match="no registered"):
        results.select_root("b")


def test_a_malformed_registry_is_refused(registry):
    registry.parent.mkdir(parents=True)
    registry.write_text('{"roots": []}')
    with pytest.raises(results.ResultsError, match="not a baseagent-results-roots/v1"):
        results.load_registry()


def test_record_lays_out_an_experiment_and_discovery_finds_every_kind(registry, tmp_path):
    root = tmp_path / "root"
    root.mkdir()
    s = results.record(str(root), name="Threshold Sweep!", spec_target="models.analytics_specs:SCHELLING", design=SMALL,
                       question="Q?", tags=("t1",), notes="n")
    exp = root / s["rel"]
    assert s["rel"].startswith("experiments/") and s["rel"].endswith("-threshold-sweep") and s["status"] == "finished"
    doc = json.loads((exp / "experiment.json").read_text())
    assert not list(_schema.iter_errors(doc, _schema.load_schema("experiment")))
    assert doc["name"] == "Threshold Sweep!" and doc["spec"]["model"] == "schelling"
    run_batch(SCHELLING, SMALL, OutputDir(root / "old" / "batch"))                       # a plain batch folder
    (root / "experiments" / "20200101-000000-cut").mkdir()
    (root / "experiments" / "20200101-000000-cut" / "experiment.json").write_text(json.dumps({"name": "cut"}))
    deep = root / "a" / "b" / "c" / "d" / "e"
    run_batch(SCHELLING, {**SMALL, "params": {"base": {"width": 8, "height": 8}}}, OutputDir(deep))   # too deep
    os.symlink(root / "old", root / "linked")                                           # never followed
    found = {e["rel"]: e for e in results.discover(str(root))}
    assert set(found) == {s["rel"], "old/batch", "experiments/20200101-000000-cut"}
    assert found["old/batch"]["recorded"] is False and found["old/batch"]["runs"] == 4
    assert found["experiments/20200101-000000-cut"]["status"].startswith("incomplete")
    assert sum(found[s["rel"]]["counts"].values()) == 4 and found[s["rel"]]["question"] == "Q?"


def test_record_refuses_a_root_that_is_not_a_plain_folder(tmp_path):
    os.symlink(tmp_path, tmp_path / "link")
    with pytest.raises(results.ResultsError, match="not a plain folder"):
        results.record(str(tmp_path / "link"), name="x", spec_target="models.analytics_specs:SCHELLING", design=SMALL)
    root, elsewhere = tmp_path / "root", tmp_path / "elsewhere"
    root.mkdir(), elsewhere.mkdir()
    os.symlink(elsewhere, root / "experiments")
    with pytest.raises(results.ResultsError, match="experiments is not a plain folder"):
        results.record(str(root), name="x", spec_target="models.analytics_specs:SCHELLING", design=SMALL)
    assert not any(elsewhere.iterdir())


def test_read_confined_refuses_links_fifos_and_hidden_names(tmp_path):
    (tmp_path / "a").mkdir()
    (tmp_path / "a" / "f.json").write_text("{}")
    (tmp_path / "secret.json").write_text("x")
    os.symlink(tmp_path / "secret.json", tmp_path / "a" / "l.json")
    os.symlink(tmp_path, tmp_path / "a" / "dir")
    os.mkfifo(tmp_path / "a" / "p.json")
    assert results.read_confined(tmp_path, "a/f.json") == b"{}"
    for bad in ["a/l.json", "a/dir/secret.json", "a/p.json", ".a/f.json", "a/.f.json", "a/../secret.json"]:
        assert results.read_confined(tmp_path, bad) is None, bad


def test_confined_file():
    base = ROOT / "analytics"
    assert results.confined_file(base, "index.html") is not None
    for bad in ["../README.md", "a/../index.html", "/etc/passwd", "lib//ui.js", "lib/", ".", ""]:
        assert results.confined_file(base, bad) is None, bad


# -- the server ------------------------------------------------------------------------------------------------------
@pytest.fixture
def server(registry, tmp_path):
    root = tmp_path / "root"
    root.mkdir()
    s = results.record(str(root), name="exp", spec_target="models.analytics_specs:SCHELLING", design=SMALL)
    (root / "secret.json").write_text("{}")                                              # outside any experiment
    (root / s["rel"] / "notes.txt").write_text("x")                                      # not .json/.csv
    outside = tmp_path / "outside.json"
    outside.write_text('{"leak": true}')
    os.symlink(outside, root / s["rel"] / "runs" / "r1" / "link.json")                   # a planted link
    rid = results.add_root(str(root), "r")["id"]
    holder = {}
    t = threading.Thread(target=results.serve, kwargs={"port": 0, "ready": lambda h: holder.update(h=h)}, daemon=True)
    t.start()
    for _ in range(100):
        if "h" in holder:
            break
        threading.Event().wait(0.02)
    port = holder["h"].server_address[1]
    yield {"port": port, "rid": rid, "rel": s["rel"]}
    holder["h"].shutdown()


def _get(port, path, host=None, method="GET"):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    c.request(method, path, headers={"Host": host or f"127.0.0.1:{port}"})
    r = c.getresponse()
    return r.status, r.read(), dict(r.getheaders())


def test_server_lists_roots_and_experiments_and_serves_results_files(server):
    p, rid, rel = server["port"], server["rid"], server["rel"]
    code, body, headers = _get(p, "/api/roots")
    assert code == 200 and json.loads(body)["roots"][0]["id"] == rid
    assert "default-src 'self'" in headers["Content-Security-Policy"] and headers["X-Content-Type-Options"] == "nosniff"
    code, body, _ = _get(p, f"/api/experiments?root={rid}")
    assert code == 200 and [e["rel"] for e in json.loads(body)["experiments"]] == [rel]
    code, body, _ = _get(p, f"/api/file/{rid}/{rel}/manifest.json")
    assert code == 200 and json.loads(body)["schema"] == "baseagent-manifest/v1"
    assert _get(p, f"/api/file/{rid}/{rel}/runs/r1/model.table.csv")[0] == 200
    assert _get(p, "/results/")[0] == 200 and _get(p, "/lib/load.js")[0] == 200


@pytest.mark.parametrize("path, code", [
    ("/api/file/{rid}/secret.json", 403),                     # not inside a discovered experiment
    ("/api/file/{rid}/{rel}/notes.txt", 403),                 # not .json or .csv
    ("/api/file/{rid}/{rel}/runs/r1/link.json", 404),         # a symbolic link is never followed
    ("/api/file/{rid}/{rel}/link.json", 403),                 # not one of the experiment's own files
    ("/api/file/{rid}/{rel}/../../secret.json", 403),
    ("/api/file/{rid}/{rel}/runs/../../../secret.json", 404),   # passes the own-files check, then fails confinement
    ("/api/file/{rid}/{rel}/runs/r1/missing.json", 404),
    ("/api/file/nosuchroot/x.json", 404),
    ("/api/experiments?root=nosuch", 404),
    ("/api/whatever", 404),
    ("/../README.md", 404),
    ("/make_fixtures.py", 404),                               # only page file types are served from analytics/
    ("/api/file/{rid}/{rel}/runs/.hidden/x.json", 404),       # no hidden names
])
def test_server_refuses(server, path, code):
    got, body, _ = _get(server["port"], path.format(rid=server["rid"], rel=server["rel"]))
    assert got == code
    assert b"leak" not in body


def test_server_checks_the_host_header_and_is_read_only(server):
    assert _get(server["port"], "/api/roots", host="attacker.example")[0] == 403
    c = http.client.HTTPConnection("127.0.0.1", server["port"], timeout=10)
    c.request("GET", "/api/roots", headers={"Host": f"127.0.0.1:{server['port']}", "Sec-Fetch-Site": "cross-site"})
    assert c.getresponse().status == 403
    for m in ("POST", "PUT", "DELETE"):
        assert _get(server["port"], "/api/roots", method=m)[0] == 405


def test_server_reads_the_registry_on_each_request(server, tmp_path):
    other = tmp_path / "other"
    other.mkdir()
    results.add_root(str(other), "later")
    roots = json.loads(_get(server["port"], "/api/roots")[1])["roots"]
    assert [r["label"] for r in roots] == ["r", "later"]


def test_cli_roots_and_list(registry, tmp_path, capsys):
    root = tmp_path / "root"
    root.mkdir()
    assert results.main(["roots", "add", str(root), "--label", "main"]) == 0
    assert results.main(["roots", "list"]) == 0
    assert "* " in capsys.readouterr().out
    assert results.main(["list"]) == 0
    assert results.main(["roots", "select", "nosuch"]) == 1


def test_experiment1_data_is_never_registered_recorded_or_listed(registry, tmp_path):
    e1 = tmp_path / "Projects" / "AgenticCapital" / "experiment1" / "results"
    e1.mkdir(parents=True)
    with pytest.raises(results.ResultsError, match="exposure-restricted"):
        results.add_root(str(e1))
    with pytest.raises(results.ResultsError, match="exposure-restricted"):
        results.record(str(e1), name="x", spec_target="models.analytics_specs:SCHELLING", design=SMALL)
    run_batch(SCHELLING, {**SMALL, "params": {"base": {"width": 8, "height": 8}}}, OutputDir(e1 / "batch"))
    run_batch(SCHELLING, {**SMALL, "params": {"base": {"width": 8, "height": 8}}}, OutputDir(tmp_path / "Projects" / "ok"))
    assert [e["rel"] for e in results.discover(str(tmp_path / "Projects"))] == ["ok"]   # an ancestor root skips it


def test_record_refuses_an_empty_name_and_keeps_study_fields(tmp_path):
    with pytest.raises(results.ResultsError, match="needs a name"):
        results.record(str(tmp_path), name="  ", spec_target="models.analytics_specs:SCHELLING", design=SMALL)
    s = results.record(str(tmp_path), name="rerun", spec_target="models.analytics_specs:SCHELLING", design=SMALL,
                       study="thresholds", supersedes="20200101-000000-first")
    doc = json.loads((tmp_path / s["rel"] / "experiment.json").read_text())
    assert doc["study"] == "thresholds" and s["supersedes"] == "20200101-000000-first"
    assert not list(_schema.iter_errors(doc, _schema.load_schema("experiment")))


def test_server_serves_only_an_experiments_own_files(server, tmp_path):
    root = pathlib.Path(json.loads(_get(server["port"], "/api/roots")[1])["roots"][0]["path"])
    (root / server["rel"] / "extra.json").write_text("{}")             # inside the folder, but not the experiment's
    code, _, _ = _get(server["port"], f"/api/file/{server['rid']}/{server['rel']}/extra.json")
    assert code == 403
    assert _get(server["port"], f"/api/file/{server['rid']}/{server['rel']}/experiment.json")[0] == 200


def test_runs_table_is_served_and_imported_experiment1_data_is_withheld_without_a_release(registry, tmp_path):
    """W0 (metaplan C2, C4): a runs.jsonl.gz is an experiment's own file; an experiment imported from Experiment 1 is
    served only while its release verifies, and the wave-0 release interface verifies nothing."""
    import gzip
    root = tmp_path / "root"
    for name, adapter in (("plain", None), ("imported", "exp1")):
        d = root / name
        (d / "runs").mkdir(parents=True)
        man = {"schema": "baseagent-manifest/v1", "model": "m", "runs": [], "configs": [],
               "runs_table": {"path": "runs.jsonl.gz", "sha256": "0" * 64, "bytes": 0, "rows": 3}}
        if adapter:
            man["source"] = {"adapter": adapter}
            man["release"] = {"id": "r1", "publication": "collaborators only"}
        (d / "manifest.json").write_text(json.dumps(man))
        (d / "runs.jsonl.gz").write_bytes(gzip.compress(b"{}\n"))
    rid = results.add_root(str(root), "r")["id"]
    found = {e["rel"]: e for e in results.discover(str(root))}
    assert found["imported"]["source_adapter"] == "exp1" and found["imported"]["release"]["id"] == "r1"
    assert found["plain"]["runs"] == 3
    holder = {}
    t = threading.Thread(target=results.serve, kwargs={"port": 0, "ready": lambda h: holder.update(h=h)}, daemon=True)
    t.start()
    for _ in range(100):
        if "h" in holder:
            break
        threading.Event().wait(0.02)
    port = holder["h"].server_address[1]
    try:
        code, body, headers = _get(port, f"/api/file/{rid}/plain/runs.jsonl.gz")
        assert code == 200 and headers["Content-Type"] == "application/gzip"
        code, body, _ = _get(port, f"/api/file/{rid}/imported/manifest.json")
        assert code == 403 and b"withheld" in body
    finally:
        holder["h"].shutdown()


def test_the_wave0_release_interface_refuses_everything():
    from baseagent.analytics import releases
    assert not releases.check("anything").ok and releases.covers("x", "0" * 64) is None
    assert not releases.verify({"schema": "baseagent-release/v1"}).ok
