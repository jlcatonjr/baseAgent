"""v0.1-lite: the check runners' JSON contract, schema conformance, verdict_for, the version single source and the
packaging (request docs/specs/baseagent-api.request.md §6, gates 2 and 4).

Every runner is run in-process under `blocked`, a fixture that makes any socket connection or subprocess raise, so a
runner without `--live` provably reaches neither. `--live` is never run here.
"""
from __future__ import annotations

import copy
import json
import os
import pathlib
import re
import shutil
import socket
import subprocess
import sys
import zipfile

import pytest

import baseagent
from baseagent import _version
from baseagent.checks import _report, _schema
from baseagent.checks import drift as drift_runner
from baseagent.checks import manifest as manifest_runner
from baseagent.checks import trace as trace_runner
from baseagent.checks._report import CheckFinding, verdict_for
from baseagent.checks._repo import read_policy_pin
from baseagent.errors import BaseAgentError, CheckInputError, SchemaError

REPO = pathlib.Path(__file__).resolve().parents[1]
MANIFEST = REPO / "experiments" / "harness" / "llm_uniformity.json"
PIN_FILE = REPO / "experiments" / "harness" / "uniformity_policy_pin.py"
SAMPLE_TRACES = [REPO / "zi_traders.trace.json", REPO / "sugarscape.trace.json",
                 REPO / "viz" / "samples" / "python-schelling.trace.json",
                 REPO / "viz" / "samples" / "endojs-schelling.trace.json",
                 REPO / "viz" / "samples" / "c-zi.trace.json",
                 REPO / "viz" / "samples" / "julia-axtell.trace.json"]


class Blocked(AssertionError):
    pass


@pytest.fixture
def blocked(monkeypatch):
    """Any network connection or subprocess raises (gate 4)."""
    def refuse(*_a, **_k):
        raise Blocked("network or subprocess attempted")

    monkeypatch.setattr(socket.socket, "connect", refuse)
    monkeypatch.setattr(socket.socket, "connect_ex", refuse)
    monkeypatch.setattr(socket, "create_connection", refuse)
    monkeypatch.setattr(socket, "getaddrinfo", refuse)
    for name in ("run", "Popen", "call", "check_call", "check_output", "getoutput", "getstatusoutput"):
        monkeypatch.setattr(subprocess, name, refuse)
    monkeypatch.setattr(os, "system", refuse)
    monkeypatch.setattr(os, "popen", refuse)
    for name in ("execv", "execve", "execvp", "execvpe", "fork", "posix_spawn", "posix_spawnp"):
        if hasattr(os, name):
            monkeypatch.setattr(os, name, refuse)
    yield


def run_main(mod, argv, capsys):
    """(exit code, parsed stdout document, stderr) for an in-process runner call."""
    try:
        code = mod.main(argv)
    except SystemExit as exc:          # argparse usage errors
        code = exc.code
    out, err = capsys.readouterr()
    return code, out, err


def one_report(out: str) -> dict:
    """stdout must be exactly one JSON document, a valid check report."""
    doc = json.loads(out)              # raises on anything but one JSON document
    assert list(_schema.iter_errors(doc, _schema.load_schema("check-report"))) == []
    return doc


# ------------------------------------------------------------------------------------------ verdict_for
def test_verdict_for():
    f = lambda s: CheckFinding("c", s, "m")   # noqa: E731
    assert verdict_for([]) == "PASS"
    assert verdict_for([f("low")]) == "CONDITIONAL_PASS"
    assert verdict_for([f("medium"), f("low")]) == "CONDITIONAL_PASS"
    assert verdict_for([f("low"), f("high")]) == "HALT"
    assert verdict_for(iter([f("high")])) == "HALT"
    with pytest.raises(ValueError):
        f("critical")
    assert _report.exit_code_for("PASS") == 0 and _report.exit_code_for("HALT") == 1
    assert _report.exit_code_for("CONDITIONAL_PASS") == 3


def test_errors_hierarchy():
    assert issubclass(SchemaError, BaseAgentError) and issubclass(CheckInputError, BaseAgentError)
    for cls in (BaseAgentError, SchemaError, CheckInputError):
        assert cls.__doc__
    for cls in (SchemaError, CheckInputError):
        assert "FATAL" in cls.__doc__


# ------------------------------------------------------------------------------------------ version
def test_version_single_source():
    assert _version.__version__ == "1.4.4"
    assert baseagent.__version__ is _version.__version__
    text = (REPO / "pyproject.toml").read_text()
    assert re.search(r'^dynamic\s*=\s*\["version"\]', text, re.M)
    assert re.search(r'^version\s*=\s*\{attr\s*=\s*"baseagent\._version\.__version__"\}', text, re.M)
    assert not re.search(r'^version\s*=\s*"', text, re.M)          # no second, static version
    init = (REPO / "baseagent" / "__init__.py").read_text()
    assert "from ._version import __version__" in init and "0.0.1" not in init


# ------------------------------------------------------------------------------------------ manifest runner
def test_manifest_pass(blocked, capsys):
    code, out, err = run_main(manifest_runner, [], capsys)
    doc = one_report(out)
    assert code == 0 and doc["verdict"] == "PASS" and doc["kind"] == "manifest", doc["findings"]
    assert doc["details"]["pin"] == read_policy_pin(PIN_FILE)
    assert doc["details"]["entries"] >= 1 and err.strip()


def test_manifest_wrong_pin_halts(blocked, capsys):
    code, out, _ = run_main(manifest_runner, [str(MANIFEST), "--pin", "0" * 64], capsys)
    doc = one_report(out)
    assert code == 1 and doc["verdict"] == "HALT"
    assert any(f["code"] == "manifest-rule" and "policy pin" in f["message"] for f in doc["findings"])


def test_manifest_schema_violation_halts(blocked, capsys, tmp_path):
    m = json.loads(MANIFEST.read_text())
    m["models"][0]["surprise"] = 1
    p = tmp_path / "m.json"
    p.write_text(json.dumps(m))
    code, out, _ = run_main(manifest_runner, [str(p)], capsys)
    doc = one_report(out)
    assert code == 1 and any(f["code"] == "schema" for f in doc["findings"])


def test_manifest_unreadable_is_an_error(blocked, capsys, tmp_path):
    code, out, _ = run_main(manifest_runner, [str(tmp_path / "absent.json")], capsys)
    doc = one_report(out)
    assert code == 1 and doc["findings"][0]["code"] == "CheckInputError"


def test_manifest_without_checkout_needs_pin(blocked, capsys, monkeypatch):
    monkeypatch.setattr(manifest_runner, "find_repo", lambda *a, **k: None)
    code, out, _ = run_main(manifest_runner, [str(MANIFEST)], capsys)
    doc = one_report(out)
    assert code == 1 and any(f["code"] == "pin-missing" for f in doc["findings"])
    code, out, _ = run_main(manifest_runner, [], capsys)       # no PATH and no checkout
    assert code == 1 and one_report(out)["findings"][0]["code"] == "CheckInputError"
    code, out, _ = run_main(manifest_runner, [str(MANIFEST), "--pin", read_policy_pin(PIN_FILE)], capsys)
    assert code == 0 and one_report(out)["details"]["pin_source"] == "--pin"


def test_a_bundle_in_the_current_directory_cannot_supply_its_own_pin(blocked, capsys, monkeypatch, tmp_path):
    """Installed (the package root is not a checkout), a directory holding its own pin file, an empty `baseagent/`
    and a manifest gets no pin from it: only the checkout of the running package is trusted (post-review fix)."""
    from baseagent.checks import _repo
    bundle = tmp_path / "bundle"
    (bundle / "baseagent").mkdir(parents=True)
    (bundle / "experiments" / "harness").mkdir(parents=True)
    shutil.copy(PIN_FILE, bundle / "experiments" / "harness" / PIN_FILE.name)
    shutil.copy(MANIFEST, bundle / "experiments" / "harness" / MANIFEST.name)
    (bundle / "experiments" / "harness" / "check_snapshot_drift.py").write_text("raise SystemExit('ran')\n")
    monkeypatch.setattr(_repo, "_package_root", lambda: tmp_path / "site-packages")
    monkeypatch.chdir(bundle)
    code, out, _ = run_main(manifest_runner, ["experiments/harness/llm_uniformity.json"], capsys)
    doc = one_report(out)
    assert code == 1 and doc["details"]["pin_source"] is None
    assert any(f["code"] == "pin-missing" for f in doc["findings"])
    code, out, _ = run_main(drift_runner, ["--manifest", "experiments/harness/llm_uniformity.json", "--live"], capsys)
    assert code == 1 and one_report(out)["findings"][0]["code"] == "live-unavailable"


def test_pattern_end_anchor_is_strict():
    schema = _schema.load_schema("llm-uniformity-manifest")
    m = json.loads(MANIFEST.read_text())
    m["models"][0]["params_digest"] += "\n"           # Python's `$` alone would accept this
    assert any("does not match" in msg for _, msg in _schema.iter_errors(m, schema))


@pytest.mark.parametrize("argv", [["--pin", "xyz"], ["--nope"], ["a", "b"]])
def test_manifest_usage_error(blocked, capsys, argv):
    code, out, err = run_main(manifest_runner, argv, capsys)
    assert code == 2 and out == "" and "usage" in err


def test_read_policy_pin_is_ast_only(tmp_path):
    assert re.fullmatch(r"[0-9a-f]{64}", read_policy_pin(PIN_FILE))
    p = tmp_path / "pin.py"
    p.write_text("import os\nAPPROVED_POLICY_SHA256 = os.environ['X']\n")      # not a literal: refused, not run
    with pytest.raises(CheckInputError):
        read_policy_pin(p)
    p.write_text(f"APPROVED_POLICY_SHA256 = '{'a' * 64}'\nAPPROVED_POLICY_SHA256 = '{'b' * 64}'\n")
    with pytest.raises(CheckInputError):
        read_policy_pin(p)
    p.write_text("raise SystemExit('executed')\nAPPROVED_POLICY_SHA256 = '" + "c" * 64 + "'\n")
    assert read_policy_pin(p) == "c" * 64                                  # parsed, never executed


# ------------------------------------------------------------------------------------------ trace runner
def test_trace_pass(blocked, capsys):
    code, out, err = run_main(trace_runner, [str(REPO / "zi_traders.trace.json")], capsys)
    doc = one_report(out)
    assert code == 0 and doc["verdict"] == "PASS" and doc["kind"] == "trace" and err.strip()


def test_trace_standalone_series_with_frames_pass(blocked, capsys, tmp_path):
    """The emitter (baseagent/trace.py to_dict) merges standalone series of any length into framed traces."""
    p = tmp_path / "t.trace.json"
    p.write_text(json.dumps({"schema": "baseagent-trace/v1", "model": "m", "frames": [{"t": 0}, {"t": 1}],
                             "series": {"x": [1, 2, 3]}}))
    code, out, _ = run_main(trace_runner, [str(p)], capsys)
    doc = one_report(out)
    assert code == 0 and doc["verdict"] == "PASS" and doc["details"]["standalone_series"] == ["x"]


def test_trace_emitter_output_passes(blocked, capsys, tmp_path):
    from baseagent.trace import Trace
    tr = Trace("m", seed=1, grid=(3, 3), cell_kind="categorical", legend={0: ("e", "#000"), 1: ("a", "#111")})
    for t in (0, 2):
        tr.frame(t, cells=[(0, 0, 1), (2, 2, 0)], scalars={"s": 0.5}, agents=[(1, 1)])
    tr.series("per_tick", [1, 2, 3])
    tr.event(1, "trade", price=1.0)
    p = pathlib.Path(tr.write(str(tmp_path / "e.trace.json")))
    code, out, _ = run_main(trace_runner, [str(p)], capsys)
    assert code == 0 and one_report(out)["verdict"] == "PASS"


def test_sugarscape_sample_passes(blocked, capsys):
    code, out, _ = run_main(trace_runner, [str(REPO / "sugarscape.trace.json")], capsys)
    doc = one_report(out)
    assert code == 0 and doc["verdict"] == "PASS", doc["findings"]


def test_trace_conditional_pass(blocked, capsys, tmp_path):
    p = tmp_path / "t.trace.json"
    p.write_text(json.dumps({"schema": "baseagent-trace/v1", "model": "m", "cell_kind": "categorical",
                             "legend": {"1": {"label": "a", "color": "#000"}},
                             "frames": [{"t": 0, "cells": [[0, 0, 2]]}]}))
    code, out, _ = run_main(trace_runner, [str(p)], capsys)
    doc = one_report(out)
    assert code == 3 and doc["verdict"] == "CONDITIONAL_PASS"
    assert [(f["code"], f["severity"]) for f in doc["findings"]] == [("legend-key", "medium")]


@pytest.mark.parametrize("doc,code,severity", [
    ({"schema": "baseagent-trace/v1", "model": "m", "frames": [{"t": 1}, {"t": 1}]}, "frame-order", "low"),
    ({"schema": "baseagent-trace/v1", "model": "m", "grid": {"width": 2, "height": 2},
      "frames": [{"t": 0, "agents": [[2, 0]]}]}, "grid-bounds", "low"),
    ({"schema": "baseagent-trace/v1", "model": "m", "cell_kind": "categorical",
      "legend": {"1": {"label": "a", "color": "#000"}}, "frames": [{"t": 0, "cells": [[0, 0, 2]]}]}, "legend-key",
     "medium"),
])
def test_trace_invariants(blocked, capsys, tmp_path, doc, code, severity):
    """frame-order and grid-bounds are inferred (the doc does not state them): LOW. legend-key is stated: MEDIUM."""
    p = tmp_path / "t.trace.json"
    p.write_text(json.dumps(doc))
    rc, out, _ = run_main(trace_runner, [str(p)], capsys)
    findings = one_report(out)["findings"]
    assert rc == 3 and [(f["code"], f["severity"]) for f in findings] == [(code, severity)]


@pytest.mark.parametrize("text,code", [
    ('{"schema": "baseagent-trace/v1"}', "schema"),                                     # no model
    ('{"schema": "baseagent-trace/v2", "model": "m"}', "schema"),
    ('{"schema": "baseagent-trace/v1", "model": "m", "series": {"x": [NaN]}}', "non-finite"),
    ('not json', "CheckInputError"),
])
def test_trace_halt(blocked, capsys, tmp_path, text, code):
    p = tmp_path / "t.trace.json"
    p.write_text(text)
    rc, out, _ = run_main(trace_runner, [str(p)], capsys)
    doc = one_report(out)
    assert rc == 1 and doc["verdict"] == "HALT" and doc["findings"][0]["code"] == code


def test_trace_usage_error(blocked, capsys):
    code, out, err = run_main(trace_runner, [], capsys)
    assert code == 2 and out == "" and "usage" in err


# ------------------------------------------------------------------------------------------ drift runner
def test_drift_offline_pass(blocked, capsys):
    code, out, err = run_main(drift_runner, [], capsys)
    doc = one_report(out)
    assert code == 0 and doc["verdict"] == "PASS" and doc["details"]["live"] is False, doc["findings"]
    m = json.loads(MANIFEST.read_text())
    assert doc["details"]["roster"] == drift_runner.roster(m)
    assert "typesafe/jev-1.13" in doc["details"]["roster"]                 # declared-outside conditions count
    assert err.strip()


def test_drift_roster_matches_the_harness_rule():
    sys.path.insert(0, str(REPO))
    try:
        from experiments.harness import check_snapshot_drift as harness_drift
    finally:
        sys.path.remove(str(REPO))
    assert drift_runner.roster(json.loads(MANIFEST.read_text())) == harness_drift._roster_slugs()


def test_drift_offline_halts_on_a_missing_snapshot(blocked, capsys, tmp_path):
    m = json.loads(MANIFEST.read_text())
    m["coverage"]["declared_outside"].append({"slug": "nobody/none"})
    p = tmp_path / "m.json"
    p.write_text(json.dumps(m))
    code, out, _ = run_main(drift_runner, ["--manifest", str(p)], capsys)
    findings = one_report(out)["findings"]
    assert code == 1 and [(f["code"], f["location"]) for f in findings] == [("snapshot", "nobody__none.endpoints.json")]


def _harness_roster(manifest: dict, tmp_path) -> list:
    sys.path.insert(0, str(REPO))
    try:
        from experiments.harness import check_snapshot_drift as harness_drift
    finally:
        sys.path.remove(str(REPO))
    p = tmp_path / "roster.json"
    p.write_text(json.dumps(manifest))
    return harness_drift._roster_slugs(p)


def test_drift_roster_drops_empty_slugs_like_the_harness(tmp_path):
    m = {"models": [{"slug": "a/b"}, {"slug": ""}, {"model": "x"}, "junk"],
         "coverage": {"declared_outside": [{"slug": ""}, {"slug": "c/d"}, {"backend": "jev"}, 7]}}
    assert drift_runner.roster(m) == _harness_roster(m, tmp_path) == ["a/b", "c/d"]
    m2 = {"models": [], "coverage": "not-an-object"}
    assert drift_runner.roster(m2) == _harness_roster(m2, tmp_path) == []


def test_drift_live_exit_code_contract():
    """Without any network: the pure exit rule `--live` uses. Drift found -> 3 even when the verdict is HALT."""
    blocking = CheckFinding("drift-blocking", "high", "x")
    advisory = CheckFinding("drift-advisory", "low", "x")
    unchecked = CheckFinding("unchecked", "high", "x")
    assert verdict_for([blocking]) == "HALT" and drift_runner.live_exit_code([blocking], True) == 3
    assert verdict_for([advisory]) == "CONDITIONAL_PASS" and drift_runner.live_exit_code([advisory], False) == 3
    assert drift_runner.live_exit_code([blocking, unchecked], True) == 1
    assert drift_runner.live_exit_code([], False) is None            # -> the verdict's own code (PASS -> 0)
    assert "verdict` field, not the exit code, decides" in (REPO / "STABILITY.md").read_text()


def test_blocked_fixture_really_blocks(blocked):
    with pytest.raises(Blocked):
        subprocess.run(["true"])
    with pytest.raises(Blocked):
        socket.create_connection(("127.0.0.1", 9))
    with pytest.raises(Blocked):
        os.system("true")


def test_drift_live_refuses_outside_a_checkout(blocked, capsys, monkeypatch):
    monkeypatch.setattr(drift_runner, "find_repo", lambda *a, **k: None)
    code, out, _ = run_main(drift_runner, ["--manifest", str(MANIFEST), "--live"], capsys)
    doc = one_report(out)
    assert code == 1 and doc["findings"][0]["code"] == "live-unavailable"


def test_drift_usage_error(blocked, capsys):
    code, out, err = run_main(drift_runner, ["--bogus"], capsys)
    assert code == 2 and out == "" and "usage" in err


def test_runners_as_modules_one_json_document_on_stdout():
    """`python -m` end to end: stdout is one JSON document, the notes are on stderr (gate 2)."""
    for argv, want in ((["baseagent.checks.manifest"], 0), (["baseagent.checks.drift"], 0),
                       (["baseagent.checks.trace", str(REPO / "sugarscape.trace.json")], 0),
                       (["baseagent.checks.trace"], 2)):
        r = subprocess.run([sys.executable, "-m", *argv], cwd=REPO, capture_output=True, text=True, timeout=120,
                           env={k: v for k, v in os.environ.items() if not k.endswith("_API_KEY")})
        assert r.returncode == want, (argv, r.stderr)
        if want != 2:
            one_report(r.stdout)
            assert "[baseagent.checks]" in r.stderr and "[baseagent.checks]" not in r.stdout


# ------------------------------------------------------------------------------------------ schemas
def test_schemas_are_valid_draft_2020_12():
    jsonschema = pytest.importorskip("jsonschema")
    for name in _schema.SCHEMAS:
        s = _schema.load_schema(name)
        assert s["$schema"] == "https://json-schema.org/draft/2020-12/schema"
        jsonschema.Draft202012Validator.check_schema(s)


def _agree(instance, schema):
    jsonschema = pytest.importorskip("jsonschema")
    ours = list(_schema.iter_errors(instance, schema))
    theirs = list(jsonschema.Draft202012Validator(schema).iter_errors(instance))
    assert bool(ours) == bool(theirs), (ours, [e.message for e in theirs])
    return not ours


def test_committed_manifest_conforms():
    assert _agree(json.loads(MANIFEST.read_text()), _schema.load_schema("llm-uniformity-manifest"))


@pytest.mark.parametrize("path", SAMPLE_TRACES, ids=lambda p: p.name)
def test_sample_traces_conform(path):
    assert _agree(json.loads(path.read_text()), _schema.load_schema("trace"))


def test_every_viz_sample_conforms_to_the_trace_schema():
    schema = _schema.load_schema("trace")
    for p in sorted((REPO / "viz" / "samples").glob("*.trace.json")):
        assert list(_schema.iter_errors(json.loads(p.read_text()), schema)) == [], p.name


def test_runner_outputs_conform(blocked, capsys):
    jsonschema = pytest.importorskip("jsonschema")
    schema = _schema.load_schema("check-report")
    for mod, argv in ((manifest_runner, []), (drift_runner, []), (trace_runner, [str(REPO / "sugarscape.trace.json")]),
                      (manifest_runner, ["--pin", "1" * 64])):
        _, out, _ = run_main(mod, argv, capsys)
        jsonschema.Draft202012Validator(schema).validate(json.loads(out))


def _mutations():
    m = json.loads(MANIFEST.read_text())
    out = []
    for path, value in ((("schema",), "x"), (("models", 0, "backend"), "goose"), (("models", 0, "params_digest"), "a"),
                        (("standard", "conditions", "core", "top_p"), "unknown"), (("precision", "open_weights"), ""),
                        (("models", 0, "snapshot", "file"), "../x.json"), (("allowed_exceptions", "date"), "today"),
                        (("models",), []), (("standard", "conditions", "core", "nonsense"), 1)):
        mm = copy.deepcopy(m)
        target = mm
        for k in path[:-1]:
            target = target[k]
        target[path[-1]] = value
        out.append(mm)
    for key in ("standard", "models", "precision"):
        mm = copy.deepcopy(m)
        del mm[key]
        out.append(mm)
    return out


@pytest.mark.parametrize("bad", _mutations())
def test_manifest_schema_rejects_mutations_like_jsonschema(bad):
    assert not _agree(bad, _schema.load_schema("llm-uniformity-manifest"))


@pytest.mark.parametrize("bad", [
    {"schema": "baseagent-trace/v1", "model": ""},
    {"schema": "baseagent-trace/v1", "model": "m", "extra": 1},
    {"schema": "baseagent-trace/v1", "model": "m", "frames": [{"t": 0, "cells": [[0, 0]]}]},
    {"schema": "baseagent-trace/v1", "model": "m", "frames": [{"t": 0, "agents": [[0, 0, 1]]}]},
    {"schema": "baseagent-trace/v1", "model": "m", "frames": [{"t": "0"}]},
    {"schema": "baseagent-trace/v1", "model": "m", "cell_kind": "vector"},
    {"schema": "baseagent-trace/v1", "model": "m", "series": {"x": ["1"]}},
    {"schema": "baseagent-trace/v1", "model": "m", "events": [{"t": 0}]},
    {"schema": "baseagent-trace/v1", "model": "m", "seed": True},
])
def test_trace_schema_rejects_like_jsonschema(bad):
    assert not _agree(bad, _schema.load_schema("trace"))


KNOWN = _schema._ANNOTATIONS | _schema._ASSERTIONS


def _walk_keywords(node, found, path="#"):
    """Every keyword used anywhere in a schema document (independent of the validator's own walker)."""
    if isinstance(node, dict):
        for k, v in node.items():
            if k in ("properties", "patternProperties", "$defs"):
                for name, sub in v.items():
                    _walk_keywords(sub, found, f"{path}/{k}/{name}")
            elif k in ("enum", "const", "required", "examples", "default"):
                pass                                    # values, not schemas
            else:
                found.add(k)
                _walk_keywords(v, found, f"{path}/{k}")
    elif isinstance(node, list):
        for i, v in enumerate(node):
            _walk_keywords(v, found, f"{path}/{i}")
    return found


@pytest.mark.parametrize("name", _schema.SCHEMAS)
def test_every_keyword_in_every_shipped_schema_is_supported(name):
    raw = json.loads((_schema.SCHEMA_DIR / f"{name}.schema.json").read_text())
    used = _walk_keywords(raw, set())
    assert used - KNOWN == set(), f"{name}: unsupported keyword(s) {sorted(used - KNOWN)}"
    _schema.check_supported(raw)                               # and the validator's own whole-schema walk


def test_load_schema_walks_the_whole_schema(monkeypatch, tmp_path):
    """An unsupported keyword deep in an unvisited branch still fails at load time, not only when visited."""
    bad = {"$schema": "https://json-schema.org/draft/2020-12/schema", "type": "object",
           "properties": {"rare": {"$ref": "#/$defs/x"}}, "$defs": {"x": {"dependentRequired": {}}}}
    with pytest.raises(SchemaError):
        _schema.check_supported(bad)
    assert list(_schema.iter_errors({}, {"type": "object", "properties": {"rare": {"type": "string"}}})) == []


@pytest.mark.parametrize("pattern", ["[$]", "[^/$]+", "a\\$", "(", "[a-"])
def test_pattern_rewrite_refuses_what_it_cannot_rewrite_safely(pattern):
    with pytest.raises(SchemaError):
        _schema._compile(pattern)


def test_pattern_rewrite_keeps_classes_and_anchors():
    assert _schema._search("^[^/\\s]+/[^/\\s]*$", "a/b") and not _schema._search("^[^/\\s]+/[^/\\s]*$", "a/b\n")
    assert _schema._search("^[]a]+$", "]a]") and not _schema._search("^x$", "x\n")


def test_manifest_schema_key_sets_match_the_checker():
    """The schema's property names equal uniformity_manifest.py's key sets (read only; the module is pinned)."""
    from augment.backends import uniformity_manifest as U
    s = _schema.load_schema("llm-uniformity-manifest")
    d = s["$defs"]
    pairs = {"_TOP_KEYS": s["properties"], "_STANDARD_KEYS": s["properties"]["standard"]["properties"],
             "_PRECISION_KEYS": s["properties"]["precision"]["properties"], "_ENTRY_KEYS": d["entry"]["properties"],
             "_SNAPSHOT_KEYS": d["entry"]["properties"]["snapshot"]["properties"], "_FIXED_KEYS": d["fixed"]["properties"],
             "_EXC_KEYS": d["exception"]["properties"], "_POLICY_KEYS": d["policy"]["properties"],
             "_RULE_KEYS": d["policy"]["properties"]["rules"]["items"]["properties"],
             "_BLESS_KEYS": d["blessing"]["properties"],
             "_REPORTING_KEYS": d["reasoning_reporting"]["properties"],
             "_EVIDENCE_KEYS": d["reasoning_reporting"]["properties"]["evidence"]["properties"]}
    for attr, props in pairs.items():
        assert set(props) == set(getattr(U, attr)), attr
    assert set(d["parameter"]["enum"]) == set(U.STANDARD_PARAMS)
    assert s["properties"]["schema"]["const"] == U.MANIFEST_SCHEMA


def test_stdlib_validator_fails_closed_on_unknown_keyword():
    with pytest.raises(SchemaError):
        list(_schema.iter_errors({}, {"type": "object", "dependentRequired": {}}))
    with pytest.raises(SchemaError):
        list(_schema.iter_errors({}, {"$ref": "https://example.invalid/x.json"}))


# ------------------------------------------------------------------------------------------ packaging
def test_models_and_serve_stay_unpackaged():
    assert not (REPO / "models" / "__init__.py").exists()      # PEP 420: the collaborator's import isolation
    text = (REPO / "pyproject.toml").read_text()
    assert '"Private :: Do Not Upload"' not in text
    assert re.search(r'include = \["baseagent", "baseagent\.\*", "augment", "augment\.\*"\]', text)


def test_offline_wheel_contents(tmp_path):
    pytest.importorskip("setuptools")
    src = tmp_path / "src"
    src.mkdir()
    for f in ("pyproject.toml", "setup.py", "README.md", "LICENSE", "NOTICE"):   # setup.py: T3-2's build hook
        shutil.copy(REPO / f, src / f)
    ignore = shutil.ignore_patterns("__pycache__", "*.pyc")
    for d in ("baseagent", "augment", "models", "serve", "experiments"):   # models/serve/experiments: proved excluded
        shutil.copytree(REPO / d, src / d, ignore=ignore)
    out = tmp_path / "wheel"
    r = subprocess.run([sys.executable, "-m", "pip", "wheel", str(src), "--no-deps", "--no-build-isolation",
                        "--no-index", "-w", str(out), "-q"], capture_output=True, text=True, timeout=300)
    assert r.returncode == 0, r.stderr
    (whl,) = out.glob(f"baseagent-{_version.__version__}-*.whl")
    names = zipfile.ZipFile(whl).namelist()
    for name in _schema.SCHEMAS:
        assert f"baseagent/schemas/{name}.schema.json" in names
    snaps = sorted(p.name for p in (REPO / "augment" / "backends" / "snapshots").glob("*.json"))
    assert snaps and all(f"augment/backends/snapshots/{s}" in names for s in snaps)
    tops = {n.split("/")[0] for n in names if not n.split("/")[0].endswith(".dist-info")}
    assert tops == {"baseagent", "augment"}
    # T2-8: the 0.2 surfaces are in the wheel; the old paths' alias shims and `serve` are not
    for mod in ("baseagent/_alias.py", "baseagent/markets/__init__.py", "baseagent/markets/zi_traders.py",
                "baseagent/production/__init__.py", "augment/sealed.py", "augment/gateway_client.py"):
        assert mod in names, mod
    for sub in ("capabilities", "exp1_prompt", "information", "institutions", "market", "model", "strategies", "v15"):
        assert f"baseagent/markets/cda/{sub}.py" in names, sub
    for sub in ("calllog", "conformance", "decider", "failure_labels", "identity", "journal", "llm_runner", "plans",
                "service"):
        assert f"baseagent/production/{sub}.py" in names, sub
    assert not any(n.startswith(("serve/", "models/", "experiments/")) or "/serve/" in n for n in names)
    # T3-2: byte-identical copies of the uniformity manifest and its policy pin, and the commit stamp (a placeholder here:
    # this wheel is built from a copy of the working tree, not from `git archive`)
    for rel in ("experiments/harness/llm_uniformity.json", "experiments/harness/uniformity_policy_pin.py"):
        packaged = "baseagent/production/_harness/" + rel.rpartition("/")[2]
        assert zipfile.ZipFile(whl).read(packaged) == (REPO / rel).read_bytes(), packaged
    assert zipfile.ZipFile(whl).read("baseagent/_commit_stamp.txt") == b"$Format:%H$\n"
    meta = zipfile.ZipFile(whl).read(next(n for n in names if n.endswith(".dist-info/METADATA"))).decode()
    assert f"Version: {_version.__version__}" in meta and "Classifier: Private :: Do Not Upload" not in meta
    requires = [ln for ln in meta.splitlines() if ln.startswith("Requires-Dist:")]
    assert requires and all("extra ==" in ln for ln in requires)   # no base dependency; dev extra only
