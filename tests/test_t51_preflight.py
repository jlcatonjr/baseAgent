"""experiments/harness/t51_preflight.py (T5-1 operator preflight): every check passes on matching facts and fails on
each mismatch. Fakes only: no installed wheel, no driver import, no network, no key, no scipy; nothing under results/
is read (only the configuration files)."""
import ast
import importlib.util
import json
import pathlib

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
EXP = ROOT / "Projects/AgenticCapital/experiment1"
V15, V16 = EXP / "config/experiment1_v15.json", EXP / "config/experiment1_v16.json"
SCRIPT = ROOT / "experiments/harness/t51_preflight.py"
SIM_CODE = "5" * 64


def _load():
    spec = importlib.util.spec_from_file_location("t51_preflight", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


P = _load()
CFG16 = json.loads(V16.read_text())
H = CFG16["harness"]


def _facts(**kw):
    f = dict(python=H["python"], executable="/x/.venv-exp1/bin/python", isolated=True, config_name=V16.name,
             config_path=str(V16), config_sha256=P.sha256_file(V16),
             direct_url={"url": "file:///w/" + H["wheel"]["file"],
                         "archive_info": {"hash": "sha256=" + H["wheel"]["sha256"],
                                          "hashes": {"sha256": H["wheel"]["sha256"]}}},
             driver_error=None, framework_source="installed", driver_config_path=str(V16), harness_head=H["commit"],
             framework_version=H["framework_version"], baseagent_file="/x/site-packages/baseagent/__init__.py",
             simulation_code=SIM_CODE, approval_path=str(EXP / H["approval"]["path"]), approval=None,
             analysis_lock=P.locked_versions(), analysis_deps=dict(P.locked_versions()))
    f.update(kw)
    return f


def _approval(**kw):
    rec = dict(item="T5-1", config_sha256=P.sha256_file(V16), framework_commit=H["commit"],
               wheel_sha256=H["wheel"]["sha256"], simulation_code=SIM_CODE, date="2026-10-20",
               approvers=[{"name": n, "date": "2026-10-20"} for n in H["approval"]["required_approvers"]])
    rec.update(kw)
    return rec


def _failed(res):
    return [n for s, n, _ in res if s == "FAIL"]


def test_matching_facts_pass_and_the_absent_artifact_is_reported():
    res = P.checks(CFG16, _facts())
    assert _failed(res) == []
    assert ("INFO", "simulation_code", SIM_CODE) in res
    assert any(s == "INFO" and n == "approval artifact" and "absent" in d for s, n, d in res)


def test_the_absent_artifact_fails_when_required():
    assert _failed(P.checks(CFG16, _facts(), require_approval=True)) == ["approval artifact"]


@pytest.mark.parametrize("kw, name", [
    (dict(python="3.12.7"), "interpreter"),
    (dict(framework_source="checkout"), "framework source installed"),
    (dict(harness_head=None), "harness_head == declared commit"),
    (dict(harness_head="d" * 40), "harness_head == declared commit"),
    (dict(framework_version="0.2.0"), "framework version"),
    (dict(driver_config_path=str(V15)), "driver reads this configuration"),
    (dict(direct_url={"archive_info": {"hashes": {"sha256": "0" * 64}}}), "wheel hash (direct_url.json)"),
    (dict(direct_url={"url": "file:///src", "dir_info": {"editable": True}}), "wheel hash (direct_url.json)"),
    (dict(direct_url={"url": "file:///src", "dir_info": {}}), "wheel hash (direct_url.json)"),
    (dict(direct_url=None), "wheel hash (direct_url.json)"),
    (dict(driver_error="RuntimeError: installed framework commit differs"), "driver import (sim/ac_sim02.py)"),
])
def test_each_mismatch_fails(kw, name):
    assert name in _failed(P.checks(CFG16, _facts(**kw)))


def test_v15_declares_no_pin_and_fails():
    cfg = json.loads(V15.read_text())
    assert "configuration declares the pin" in _failed(P.checks(cfg, _facts(config_name=V15.name)))


def test_expected_values_are_compared():
    assert _failed(P.checks(CFG16, _facts(), expect_simulation_code=SIM_CODE,
                            expect_config_sha256=P.sha256_file(V16))) == []
    bad = _failed(P.checks(CFG16, _facts(), expect_simulation_code="6" * 64, expect_config_sha256="7" * 64))
    assert bad == ["simulation_code == expected", "config_sha256 == expected"]


def test_a_matching_artifact_passes_and_each_mismatch_fails():
    assert _failed(P.checks(CFG16, _facts(approval=_approval()), require_approval=True)) == []
    for k, v in dict(item="T5-2", config_sha256="1" * 64, framework_commit="2" * 40, wheel_sha256="3" * 64,
                     simulation_code="4" * 64).items():
        assert _failed(P.checks(CFG16, _facts(approval=_approval(**{k: v})))) == [f"approval {k}"]
    short = _approval(approvers=[{"name": "James Caton", "date": "2026-10-20"}])
    assert _failed(P.checks(CFG16, _facts(approval=short))) == ["approval approvers"]
    assert _failed(P.checks(CFG16, _facts(approval="unreadable: bad JSON"))) == ["approval artifact"]
    # a driver that failed to compose has no simulation_code: the artifact cannot match
    assert "approval simulation_code" in _failed(P.checks(CFG16, _facts(approval=_approval(), simulation_code=None,
                                                                         driver_error="RuntimeError: x")))


def test_an_approval_path_outside_the_experiment_fails():
    assert "approval artifact" in _failed(P.checks(CFG16, _facts(approval_path=str(ROOT / "T5-1-APPROVED.json"))))


def test_non_isolated_mode_is_a_warning_only():
    res = P.checks(CFG16, _facts(isolated=False))
    assert _failed(res) == [] and any(s == "WARN" for s, _, _ in res)


def test_main_exit_status_and_report(monkeypatch, capsys):
    for k in ("EXP1_CONFIG", "EXP1_FRAMEWORK"):         # main() sets their defaults: register them with monkeypatch
        monkeypatch.setenv(k, "")                       # so teardown restores the prior state (absent included)
        monkeypatch.delenv(k)
    monkeypatch.setattr(P, "gather", lambda name: (CFG16, _facts()))
    assert P.main([]) == 0
    assert "PREFLIGHT PASSED" in capsys.readouterr().out
    monkeypatch.setattr(P, "gather", lambda name: (CFG16, _facts(python="3.14.6")))
    assert P.main(["--json"]) == 1
    rep = json.loads(capsys.readouterr().out)
    assert rep["passed"] is False and [c["check"] for c in rep["checks"] if c["status"] == "FAIL"] == ["interpreter"]


def test_no_installed_distribution_gives_none():
    assert P.installed_direct_url("baseagent-no-such-distribution-t51") is None


def test_the_script_imports_no_network_or_model_module_and_reads_no_key():
    src = SCRIPT.read_text()
    mods = set()
    for n in ast.walk(ast.parse(src)):
        if isinstance(n, ast.Import):
            mods |= {a.name.split(".")[0] for a in n.names}
        elif isinstance(n, ast.ImportFrom):
            mods.add((n.module or "").split(".")[0])
    assert mods <= {"argparse", "hashlib", "json", "os", "platform", "re", "sys", "importlib", "ac_sim02", "baseagent"}
    for word in ("socket", "urllib", "requests", "http", "llm_runner", "API_KEY", "'.env'", "dotenv", "results"):
        assert word not in src.replace("reads nothing under\nresults/", "").replace("results/.", ""), word


def test_printed_paths_hide_the_home_directory(monkeypatch):
    """@security follow-up (Rule S-8): the report shows the home directory as `~`."""
    import os
    monkeypatch.setenv("HOME", "/home/someone")
    assert P.shown("/home/someone/.venv-exp1/bin/python") == "~/.venv-exp1/bin/python"
    assert P.shown("/home/someoneelse/x") == "/home/someoneelse/x"
    assert P.shown("/opt/py/bin/python") == "/opt/py/bin/python"


def test_every_reported_detail_hides_the_home_directory(monkeypatch):
    """@security (close-out review): driver_config_path, driver_error and the approval path are redacted too."""
    monkeypatch.setenv("HOME", "/home/someone")
    leaky = "/home/someone/repo/Projects/AgenticCapital/experiment1/config/experiment1_v16.json"
    for facts in (_facts(driver_config_path=leaky),
                  _facts(driver_error="ImportError: no module at '/home/someone/site/baseagent'"),
                  _facts(approval_path="/home/someone/elsewhere/T5-1-APPROVED.json")):
        for _, _, detail in P.checks(CFG16, facts):
            assert "/home/someone" not in str(detail), detail


def test_the_analysis_lock_pins_numpy_and_scipy():
    """Amendment item 11: the hash-locked analysis requirements (Rule S-10, 2026-10-13)."""
    lock = P.locked_versions()
    assert lock == {"numpy": "2.4.6", "scipy": "1.17.1"}
    text = (EXP / "requirements-exp1-analysis.txt").read_text()
    assert text.count("--hash=sha256:") == 4


def test_analysis_dependencies_must_equal_the_lock():
    for deps in ({"numpy": "1.26.4", "scipy": "1.17.1"}, {"numpy": "2.4.6", "scipy": None}):
        failed = _failed(P.checks(CFG16, _facts(analysis_deps=deps)))
        assert failed and all(n.endswith("== the analysis lock") for n in failed), failed
