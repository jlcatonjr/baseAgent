"""F4 format repairs (report 06, Projects/VisualizationAndTrace/06-analytics-applications-for-baseagent.md §6.1).

* A trace the CDA market writes passes the framework's own trace check (before 2026-10-30 it failed with HALT,
  "unknown property 'metadata'").
* `baseagent-stream/v1` has a schema and a check, and the Python reference's streams pass it.
"""
from __future__ import annotations

import json
import pathlib
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from baseagent.checks import _schema  # noqa: E402
from baseagent.checks import stream as stream_runner  # noqa: E402
from baseagent.checks import trace as trace_runner  # noqa: E402
from baseagent.markets.cda.model import CDAMarketModel  # noqa: E402


def _report(capsys) -> dict:
    return json.loads(capsys.readouterr().out)


@pytest.mark.parametrize("institution", ["harness", "kevin_cda", "call"])
def test_cda_trace_passes_the_trace_check(institution, tmp_path, capsys):
    m = CDAMarketModel(institution=institution, strategies="ZI-C", seed=3)   # the band defaults to the schedule
    m.run(2)
    path = m.trace().write(str(tmp_path / "cda.trace.json"))
    assert trace_runner.run(path) == 0
    rep = _report(capsys)
    assert rep["verdict"] == "PASS", rep["findings"]
    assert "metadata" in json.loads(pathlib.Path(path).read_text())


def test_trace_metadata_must_be_an_object(tmp_path, capsys):
    p = tmp_path / "bad.trace.json"
    p.write_text(json.dumps({"schema": "baseagent-trace/v1", "model": "m", "metadata": [1, 2]}))
    assert trace_runner.run(str(p)) == 1
    assert _report(capsys)["findings"][0]["location"] == "/metadata"


def _stream(model: str, steps: int = 3) -> str:
    return subprocess.run([sys.executable, str(ROOT / "viz" / "stream_model.py"), model, "--stream", "--steps",
                           str(steps)], cwd=ROOT, capture_output=True, text=True, timeout=120, check=True).stdout


@pytest.mark.parametrize("model", ["schelling", "sugarscape", "zi", "axtell", "dga"])
def test_python_reference_streams_pass(model, tmp_path, capsys):
    p = tmp_path / f"{model}.ndjson"
    p.write_text(_stream(model))
    assert stream_runner.run(str(p)) == 0
    rep = _report(capsys)
    assert rep["verdict"] == "PASS", rep["findings"]
    assert rep["details"]["frames"] >= 3


@pytest.fixture(scope="module")
def zi_lines() -> list:
    return [line for line in _stream("zi").splitlines() if line.strip()]


@pytest.mark.parametrize("mutate, code, verdict", [
    (lambda ls: ls[:-1], "truncated", "CONDITIONAL_PASS"),            # cut off before done
    (lambda ls: ls[1:], "order", "HALT"),                             # no meta line
    (lambda ls: ls + [ls[0]], "order", "HALT"),                       # meta after done
    (lambda ls: ls[:1] + [ls[2], ls[1]] + ls[3:], "frame-order", "CONDITIONAL_PASS"),
    (lambda ls: ls[:1] + [ls[1].replace('"dt_us"', '"dtus"')] + ls[2:], "schema", "HALT"),
    (lambda ls: ls[:1] + [ls[1].replace('"t":', '"t":NaN,"x":', 1)] + ls[2:], "non-finite", "HALT"),
    (lambda ls: ls[:1] + ["{not json"] + ls[1:], "not-json", "HALT"),
])
def test_stream_check_catches(zi_lines, mutate, code, verdict, tmp_path, capsys):
    p = tmp_path / "m.ndjson"
    p.write_text("\n".join(mutate(list(zi_lines))) + "\n")
    stream_runner.run(str(p))
    rep = _report(capsys)
    assert rep["verdict"] == verdict
    assert code in [f["code"] for f in rep["findings"]]


def test_stream_schema_is_shipped_and_supported():
    assert "stream" in _schema.SCHEMAS
    _schema.load_schema("stream")      # raises SchemaError on any keyword the stdlib validator does not implement


def test_stream_schema_agrees_with_jsonschema(zi_lines):
    jsonschema = pytest.importorskip("jsonschema")
    schema = _schema.load_schema("stream")
    validator = jsonschema.Draft202012Validator(schema)
    bad = json.loads(zi_lines[1])
    del bad["dt_us"]
    for obj in [json.loads(x) for x in zi_lines] + [bad, {"kind": "other"}]:
        assert (not list(_schema.iter_errors(obj, schema))) == validator.is_valid(obj)
