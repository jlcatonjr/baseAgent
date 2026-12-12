"""Unit tests for Experiment 3 OS-launcher readiness and Gate G2 runtime hard-stops."""

from __future__ import annotations

import json
import pathlib
import platform

import pytest

from experiments.exp3 import calibrate, settings
from experiments.exp3.calibration import python_programs as pp
from experiments.exp3.runners import Exp3MarketModel
from experiments.exp3.settings import GateG2BlockedError, LauncherNotReadyError


def _write_json(path, payload):
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


def test_launcher_ready_node_and_rust(tmp_path, monkeypatch):
    node_rec = tmp_path / "node.json"
    rust_rec = tmp_path / "rust.json"
    monkeypatch.setattr(settings, "DENY_TEST", node_rec)
    monkeypatch.setattr(settings, "DENY_TEST_RUST", rust_rec)

    assert not settings.launcher_ready(host="node-dev")
    assert not settings.launcher_ready(host="rust")

    _write_json(node_rec, {"result": "pass", "os": platform.system()})
    assert settings.launcher_ready(host="node-dev")
    assert not settings.launcher_ready(host="rust")

    # Wrong OS or failed result is rejected
    _write_json(node_rec, {"result": "pass", "os": "OtherOS"})
    assert not settings.launcher_ready(host="node-dev")
    _write_json(node_rec, {"result": "fail", "os": platform.system()})
    assert not settings.launcher_ready(host="node-dev")

    # Rust host requires host == "rust" in the deny-test record
    _write_json(rust_rec, {"result": "pass", "os": platform.system()})
    assert not settings.launcher_ready(host="rust")
    _write_json(rust_rec, {"result": "pass", "os": platform.system(), "host": "node-dev"})
    assert not settings.launcher_ready(host="rust")
    _write_json(rust_rec, {"result": "pass", "os": platform.system(), "host": "rust"})
    assert settings.launcher_ready(host="rust")


def test_require_launcher_ready_raises_and_succeeds(tmp_path):
    missing = tmp_path / "missing.json"
    with pytest.raises(LauncherNotReadyError, match="exp3-launcher-deny-test-rust.sh"):
        settings.require_launcher_ready(host="rust", path=missing)

    valid = _write_json(tmp_path / "rust.json", {"result": "pass", "os": platform.system(), "host": "rust"})
    settings.require_launcher_ready(host="rust", path=valid)


def test_g2_clearance_committed_and_validates_fields(tmp_path, monkeypatch):
    # The committed G2 approval is private (names reviewers) and is not in the public repository; where it is
    # present it must validate and name a row in the log. The field checks below always run.
    if settings.G2_CLEARANCE.exists():
        assert settings.g2_cleared()
        g2_rec = json.loads(settings.G2_CLEARANCE.read_text(encoding="utf-8"))
        log_text = (pathlib.Path(__file__).resolve().parents[1] / "references/security-decisions.log.csv").read_text(encoding="utf-8")
        assert g2_rec["security_log_row"] in log_text

    monkeypatch.setattr(settings, "G2_CLEARANCE", tmp_path / "missing-g2.json")
    assert not settings.g2_cleared()
    with pytest.raises(GateG2BlockedError):
        settings.require_g2_clearance()

    bad_verdict = _write_json(tmp_path / "bad_verdict.json", {
        "gate": "G2", "verdict": "CONDITIONAL PASS", "reviewer": "@security", "security_log_row": "row-1",
    })
    assert not settings.g2_cleared(bad_verdict)

    bad_reviewer = _write_json(tmp_path / "bad_reviewer.json", {
        "gate": "G2", "verdict": "PASS", "reviewer": "@orchestrator", "security_log_row": "row-1",
    })
    assert not settings.g2_cleared(bad_reviewer)

    missing_row = _write_json(tmp_path / "missing_row.json", {
        "gate": "G2", "verdict": "PASS", "reviewer": "@security", "security_log_row": "   ",
    })
    assert not settings.g2_cleared(missing_row)

    valid = _write_json(tmp_path / "g2.json", {
        "gate": "G2", "verdict": "PASS", "reviewer": "@security", "security_log_row": "2026-12-06T00:00:00Z",
    })
    assert settings.g2_cleared(valid)
    settings.require_g2_clearance(valid)


class _FakeRustRunner:
    host = "rust"
    setting = "wasm-py"
    language = "python"


def test_model_blocks_llm_without_g2_or_confinement(tmp_path):
    g2 = _write_json(tmp_path / "g2.json", {
        "gate": "G2", "verdict": "PASS", "reviewer": "@security", "security_log_row": "row-g2",
    })
    rust_ok = _write_json(tmp_path / "rust.json", {"result": "pass", "os": platform.system(), "host": "rust"})

    # No G2 clearance
    with pytest.raises(GateG2BlockedError):
        Exp3MarketModel(seed=0, programs={0: pp.HONEST}, runner=_FakeRustRunner(), program_source="llm",
                        launcher="on", launcher_result_path=rust_ok,
                        g2_clearance_path=tmp_path / "missing-g2.json")

    # G2 cleared, but launcher is off
    with pytest.raises(GateG2BlockedError):
        Exp3MarketModel(seed=0, programs={0: pp.HONEST}, runner=_FakeRustRunner(), program_source="llm",
                        launcher="off", g2_clearance_path=g2)

    # G2 cleared, launcher on, but non-rust runner
    with pytest.raises(GateG2BlockedError):
        Exp3MarketModel(seed=0, programs={0: pp.HONEST}, program_source="llm", launcher="on",
                        launcher_result_path=rust_ok, g2_clearance_path=g2)

    # All gates and confinement satisfied
    m = Exp3MarketModel(seed=0, programs={0: pp.HONEST}, runner=_FakeRustRunner(), program_source="llm",
                        launcher="on", launcher_result_path=rust_ok, g2_clearance_path=g2)
    assert m.program_source == "llm"
    assert m.launcher == "on"


def test_model_launcher_gate_checks_rust_host_record(tmp_path):
    missing = tmp_path / "missing.json"
    with pytest.raises(LauncherNotReadyError):
        Exp3MarketModel(seed=0, programs={0: pp.HONEST}, runner=_FakeRustRunner(), launcher="on",
                        launcher_result_path=missing)

    node_only = _write_json(tmp_path / "node.json", {"result": "pass", "os": platform.system()})
    with pytest.raises(LauncherNotReadyError):
        Exp3MarketModel(seed=0, programs={0: pp.HONEST}, runner=_FakeRustRunner(), launcher="on",
                        launcher_result_path=node_only)

    rust_ok = _write_json(tmp_path / "rust.json", {"result": "pass", "os": platform.system(), "host": "rust"})
    m = Exp3MarketModel(seed=0, programs={0: pp.HONEST}, runner=_FakeRustRunner(), launcher="on",
                        launcher_result_path=rust_ok)
    assert m.launcher == "on"


def test_calibrate_cli_defaults_and_gates(tmp_path, monkeypatch):
    defaults = calibrate.parse_args([])
    assert defaults.host == "node-dev"
    assert defaults.launcher == "off"
    assert defaults.include_limits is False
    assert defaults.tier == "calibration"

    monkeypatch.setattr(settings, "G2_CLEARANCE", tmp_path / "missing-g2.json")
    with pytest.raises(GateG2BlockedError):
        calibrate.validate_cli_gates(calibrate.parse_args(["--tier", "behavioural"]))

    with pytest.raises(ValueError, match="--include-limits requires --host rust"):
        calibrate.validate_cli_gates(calibrate.parse_args(["--include-limits", "--host", "node-dev"]))

    with pytest.raises(ValueError, match="unknown settings"):
        calibrate.validate_cli_gates(calibrate.parse_args(["--settings", "does-not-exist"]))

    chosen = calibrate.validate_cli_gates(
        calibrate.parse_args(["--include-limits", "--host", "rust", "--settings", "wasm-py"])
    )
    assert chosen == ("wasm-py",)

    missing = tmp_path / "missing.json"
    with pytest.raises(LauncherNotReadyError):
        calibrate.validate_cli_gates(
            calibrate.parse_args(["--launcher", "on", "--host", "rust", "--settings", "wasm-py",
                                  "--launcher-result", str(missing)])
        )

    rust_ok = _write_json(tmp_path / "rust.json", {"result": "pass", "os": platform.system(), "host": "rust"})
    chosen = calibrate.validate_cli_gates(
        calibrate.parse_args(["--launcher", "on", "--host", "rust", "--settings", "wasm-py",
                              "--launcher-result", str(rust_ok)])
    )
    assert chosen == ("wasm-py",)
