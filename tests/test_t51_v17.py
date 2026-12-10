"""T5-1, configuration v17: gemini-3.1-flash-lite replaces gemini-2.5-flash-lite (Jim Caton, 21 Oct 2026; Kevin agreed).

v17 binds the replacement only, in its own environment (baseAgent 0.2.4) with its own approval; every other model stays
on v16 (baseAgent 0.2.3). These tests hold v17 to v16 everywhere but the framework pin and its texts, and check that the
runner and the planner select a T5-1 configuration through EXP1_CONFIG with v16 the default.
"""
import json
import os
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
CONFIG = ROOT / "Projects/AgenticCapital/experiment1/config"
V16, V17 = CONFIG / "experiment1_v16.json", CONFIG / "experiment1_v17.json"
V024_COMMIT = "8ebf49aaa537e5647b744afbd959275fc2e20166"
V024_WHEEL_SHA = "360fb93e702690f721a3ce9d675ccf181d944f0b11ad832cebe21368c44d6d62"


def _load():
    return json.loads(V16.read_text()), json.loads(V17.read_text())


def test_v17_differs_from_v16_only_in_the_pin_and_its_texts():
    c16, c17 = _load()
    assert list(c17) == list(c16)                                            # same keys, same order
    assert [k for k in c16 if c16[k] != c17[k]] == ["version", "llm", "harness"]
    assert [k for k in c16["llm"] if c16["llm"][k] != c17["llm"][k]] == ["sampling_standard"]
    assert list(c17["llm"]) == list(c16["llm"])
    h16, h17 = c16["harness"], c17["harness"]
    assert [k for k in h16 if h16[k] != h17[k]] == ["tag", "commit", "framework_version", "wheel", "model_access", "approval"]
    assert h17["python"] == h16["python"] == "3.11.15" and h17["install"] == "installed"


def test_v17_pins_baseagent_0_2_4_and_its_own_approval():
    _, c17 = _load()
    h = c17["harness"]
    assert (h["tag"], h["commit"], h["framework_version"]) == ("v0.2.4", V024_COMMIT, "0.2.4")
    assert h["wheel"]["file"] == "baseagent-0.2.4-py3-none-any.whl" and h["wheel"]["sha256"] == V024_WHEEL_SHA
    assert h["approval"]["path"] == "plan/T5-1-APPROVED-v17.json"
    assert h["approval"]["required_approvers"] == ["Kevin Vallier", "James Caton"]
    assert "gemini-3.1-flash-lite" in c17["version"] and c17["version"].startswith("v17 (DRAFT")
    assert "gemini-3.1-flash-lite's at Google Vertex" in c17["llm"]["sampling_standard"]


def _child(code, env_config):
    env = {"PATH": os.environ.get("PATH", ""), "PYTHONPATH": str(ROOT)}
    if env_config is not None:
        env["EXP1_CONFIG"] = env_config
    r = subprocess.run([sys.executable, "-c", code], cwd=str(ROOT), env=env, capture_output=True, text=True, timeout=300)
    assert r.returncode == 0, r.stderr[-2000:]
    return r.stdout.strip()


def test_the_runner_selects_a_t51_configuration_with_v16_the_default():
    code = ("import importlib.util, sys; s = importlib.util.spec_from_file_location('rm', 'experiments/harness/t51_run_model.py');"
            " m = importlib.util.module_from_spec(s); s.loader.exec_module(m); print(m.CONFIG, m.T51_CONFIGS)")
    assert _child(code, None).startswith("experiment1_v16.json")
    assert _child(code, "experiment1_v17.json").startswith("experiment1_v17.json")
    refused = ("import importlib.util; s = importlib.util.spec_from_file_location('rm', 'experiments/harness/t51_run_model.py');"
               " m = importlib.util.module_from_spec(s); s.loader.exec_module(m)\n"
               "try:\n    m.load()\nexcept m.StageError as e:\n    print('refused', e)")
    assert _child(refused, "experiment1_v15.json").startswith("refused EXP1_CONFIG='experiment1_v15.json'")


def test_the_planner_plans_under_v17_only_when_asked():
    code = ("import sys, os; sys.path.insert(0, 'Projects/AgenticCapital/experiment1/analysis'); import planner as P;"
            " print(os.path.basename(P.CFG_PATH))")
    assert _child(code, None) == "experiment1_v16.json"
    assert _child(code, "experiment1_v17.json") == "experiment1_v17.json"
    assert _child(code, "../config/experiment1_v16.json") == "experiment1_v16.json"   # anything else: v16, as before


# ------------------------------------------------------------------------------------------------ v18 (baseAgent 0.2.5)
V18 = CONFIG / "experiment1_v18.json"
V025_COMMIT = "79e25f801cfdf450e905eceaeec38c5e070ab7e6"
V025_WHEEL_SHA = "57fa09943cf3932c2ff9695614740a05f654a04df89dd807f52d0b61cab6fa04"


def test_v18_is_v17_with_only_the_pin_and_its_texts_changed():
    c17, c18 = json.loads(V17.read_text()), json.loads(V18.read_text())
    assert list(c18) == list(c17)
    assert [k for k in c17 if c17[k] != c18[k]] == ["version", "harness"]
    h17, h18 = c17["harness"], c18["harness"]
    assert [k for k in h17 if h17[k] != h18[k]] == ["tag", "commit", "framework_version", "wheel", "model_access", "approval"]
    assert (h18["tag"], h18["commit"], h18["framework_version"]) == ("v0.2.5", V025_COMMIT, "0.2.5")
    assert h18["wheel"]["file"] == "baseagent-0.2.5-py3-none-any.whl" and h18["wheel"]["sha256"] == V025_WHEEL_SHA
    assert h18["approval"]["path"] == "plan/T5-1-APPROVED-v18.json"
    assert h18["approval"]["required_approvers"] == ["Kevin Vallier", "James Caton"]
    assert c18["version"].startswith("v18 (DRAFT") and "reasoning.encrypted" in c18["version"]


def test_the_runner_and_planner_accept_v18():
    code = ("import importlib.util; s = importlib.util.spec_from_file_location('rm', 'experiments/harness/t51_run_model.py');"
            " m = importlib.util.module_from_spec(s); s.loader.exec_module(m); print(m.CONFIG)")
    assert _child(code, "experiment1_v18.json") == "experiment1_v18.json"
    code = ("import sys, os; sys.path.insert(0, 'Projects/AgenticCapital/experiment1/analysis'); import planner as P;"
            " print(os.path.basename(P.CFG_PATH))")
    assert _child(code, "experiment1_v18.json") == "experiment1_v18.json"


# ------------------------------------------------------------------------------------------------ v19 (baseAgent 0.2.6)
V19 = CONFIG / "experiment1_v19.json"


def test_v19_is_v16_with_only_the_pin_approval_and_texts_changed():
    c16, c19 = json.loads(V16.read_text()), json.loads(V19.read_text())
    assert list(c19) == list(c16)
    assert [k for k in c16 if c16[k] != c19[k]] == ["version", "llm", "harness"]
    assert [k for k in c16["llm"] if c16["llm"][k] != c19["llm"][k]] == ["sampling_standard"]
    h16, h19 = c16["harness"], c19["harness"]
    assert [k for k in h16 if h16[k] != h19[k]] == ["tag", "commit", "framework_version", "wheel", "model_access", "approval"]
    assert (h19["tag"], h19["commit"], h19["framework_version"]) == ("v0.2.6", "0023b79014e56d6f229486c7c2358852a0e16a5e", "0.2.6")
    assert h19["wheel"]["sha256"] == "e66b13838e33f9d68e982036f5f60165dc352b4182cb64b3eaa3408633262c98"
    assert h19["approval"]["path"] == "plan/T5-1-APPROVED-v19.json"
    assert h19["approval"]["required_approvers"] == ["Kevin Vallier", "James Caton"]
    assert "deepinfra/fp8" in c19["version"] and "deepinfra/fp8" in c19["llm"]["sampling_standard"]


def test_the_runner_and_planner_accept_v19():
    code = ("import importlib.util; s = importlib.util.spec_from_file_location('rm', 'experiments/harness/t51_run_model.py');"
            " m = importlib.util.module_from_spec(s); s.loader.exec_module(m); print(m.CONFIG)")
    assert _child(code, "experiment1_v19.json") == "experiment1_v19.json"
    code = ("import sys, os; sys.path.insert(0, 'Projects/AgenticCapital/experiment1/analysis'); import planner as P;"
            " print(os.path.basename(P.CFG_PATH))")
    assert _child(code, "experiment1_v19.json") == "experiment1_v19.json"


# ------------------------------------------------------------------------------------------------ v20 (baseAgent 0.2.7)
V20 = CONFIG / "experiment1_v20.json"


def test_v20_is_v18_with_only_the_pin_approval_and_texts_changed():
    c18, c20 = json.loads(V18.read_text()), json.loads(V20.read_text())
    assert list(c20) == list(c18)
    assert [k for k in c18 if c18[k] != c20[k]] == ["version", "harness"]
    h18, h20 = c18["harness"], c20["harness"]
    assert [k for k in h18 if h18[k] != h20[k]] == ["tag", "commit", "framework_version", "wheel", "model_access", "approval"]
    assert (h20["tag"], h20["commit"], h20["framework_version"]) == ("v0.2.7", "c0ee55185b6a41c6d5fc7f9aaa8f1206b1bf27d8", "0.2.7")
    assert h20["wheel"]["sha256"] == "0783e29c72c87b4c032146a26d2a9e6ff63cf5f4dd23f4bb34a14be0751effff"
    assert h20["approval"]["path"] == "plan/T5-1-APPROVED-v20.json"
    assert h20["approval"]["required_approvers"] == ["Kevin Vallier", "James Caton"]
    assert "run-level reasoning rule" in c20["version"] and "cohort 3" in c20["version"]


def test_the_runner_and_planner_accept_v20():
    code = ("import importlib.util; s = importlib.util.spec_from_file_location('rm', 'experiments/harness/t51_run_model.py');"
            " m = importlib.util.module_from_spec(s); s.loader.exec_module(m); print(m.CONFIG)")
    assert _child(code, "experiment1_v20.json") == "experiment1_v20.json"
    code = ("import sys, os; sys.path.insert(0, 'Projects/AgenticCapital/experiment1/analysis'); import planner as P;"
            " print(os.path.basename(P.CFG_PATH))")
    assert _child(code, "experiment1_v20.json") == "experiment1_v20.json"


# ------------------------------------------------------------------------------------------------ v21 (baseAgent 0.2.8)
V21 = CONFIG / "experiment1_v21.json"


def test_v21_is_v20_with_only_the_pin_approval_and_texts_changed():
    c20, c21 = json.loads(V20.read_text()), json.loads(V21.read_text())
    assert list(c21) == list(c20)
    assert [k for k in c20 if c20[k] != c21[k]] == ["version", "harness"]
    h20, h21 = c20["harness"], c21["harness"]
    assert [k for k in h20 if h20[k] != h21[k]] == ["tag", "commit", "framework_version", "wheel", "model_access", "approval"]
    assert (h21["tag"], h21["commit"], h21["framework_version"]) == ("v0.2.8", "e0d089cd1e8a23dfd729a8cac981313674a41e98", "0.2.8")
    assert h21["wheel"]["sha256"] == "0facf23403b0c1ff337ae948d315b3d737d09b81bd403827067fab71f7009c46"
    assert h21["approval"]["path"] == "plan/T5-1-APPROVED-v21.json"
    assert h21["approval"]["required_approvers"] == ["Kevin Vallier", "James Caton"]
    assert "gpt-6-luna" in c21["version"] and "no temperature-zero" in c21["version"]


def test_the_runner_and_planner_accept_v21():
    code = ("import importlib.util; s = importlib.util.spec_from_file_location('rm', 'experiments/harness/t51_run_model.py');"
            " m = importlib.util.module_from_spec(s); s.loader.exec_module(m); print(m.CONFIG)")
    assert _child(code, "experiment1_v21.json") == "experiment1_v21.json"
    code = ("import sys, os; sys.path.insert(0, 'Projects/AgenticCapital/experiment1/analysis'); import planner as P;"
            " print(os.path.basename(P.CFG_PATH))")
    assert _child(code, "experiment1_v21.json") == "experiment1_v21.json"


# ------------------------------------------------------------------------------------------------ v22 (baseAgent 0.2.9)
V22 = CONFIG / "experiment1_v22.json"


def test_v22_is_v21_with_only_the_pin_approval_and_texts_changed():
    c21, c22 = json.loads(V21.read_text()), json.loads(V22.read_text())
    assert list(c22) == list(c21)
    assert [k for k in c21 if c21[k] != c22[k]] == ["version", "harness"]
    h21, h22 = c21["harness"], c22["harness"]
    assert [k for k in h21 if h21[k] != h22[k]] == ["tag", "commit", "framework_version", "wheel", "model_access", "approval"]
    assert (h22["tag"], h22["framework_version"]) == ("v0.2.9", "0.2.9")
    assert h22["wheel"]["file"] == "baseagent-0.2.9-py3-none-any.whl"
    assert h22["approval"]["path"] == "plan/T5-1-APPROVED-v22.json"
    assert h22["approval"]["required_approvers"] == ["Kevin Vallier", "James Caton"]
    assert "temperature" in c22["llm"]["profile_keys"] and "gpt-6-luna" in c22["version"]


def test_the_runner_and_planner_accept_v22():
    code = ("import importlib.util; s = importlib.util.spec_from_file_location('rm', 'experiments/harness/t51_run_model.py');"
            " m = importlib.util.module_from_spec(s); s.loader.exec_module(m); print(m.CONFIG)")
    assert _child(code, "experiment1_v22.json") == "experiment1_v22.json"
    code = ("import sys, os; sys.path.insert(0, 'Projects/AgenticCapital/experiment1/analysis'); import planner as P;"
            " print(os.path.basename(P.CFG_PATH))")
    assert _child(code, "experiment1_v22.json") == "experiment1_v22.json"
