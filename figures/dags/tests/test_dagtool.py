"""Tests for dagtool's validator (python3 -m pytest figures/dags/tests or python3 figures/dags/tests/test_dagtool.py).
Each test breaks a small, valid spec in one way and asserts the validator names the break (fail-closed)."""
import copy
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import dagtool as D  # noqa: E402

BASE = {"schema": "baseagent-dag/v1", "id": "T", "title": "t", "level": "architecture", "question": "q",
        "clusters": [{"id": "hi", "label": "hi"}, {"id": "lo", "label": "lo"}], "layer_order": ["hi", "lo"],
        "nodes": [{"id": "a", "label": "a", "kind": "module", "cluster": "hi",
                   "evidence": [{"path": "baseagent/model.py", "lines": "44", "expect": "class Model"}]},
                  {"id": "b", "label": "b", "kind": "module", "cluster": "lo",
                   "evidence": [{"path": "baseagent/agent.py", "lines": "15", "expect": "class Agent"}]}],
        "edges": [{"from": "a", "to": "b", "rel": "imports", "evidence": [{"path": "baseagent/model.py", "lines": "13", "expect": "from .agent import Agent"}]}]}


def errs(spec):
    return D.validate(spec)["errors"]


def test_valid():
    assert errs(BASE) == []


def test_cycle_named():
    s = copy.deepcopy(BASE)
    s["layer_order"] = None
    s["edges"].append({"from": "b", "to": "a", "rel": "imports", "evidence": [{"path": "baseagent/agent.py", "lines": "12", "expect": "from .capability import"}]})
    assert any(e.startswith("cycle: ") and "a" in e and "b" in e for e in errs(s))


def test_dangling_edge():
    s = copy.deepcopy(BASE)
    s["edges"].append({"from": "a", "to": "zzz", "rel": "imports", "evidence": [{"path": "baseagent/agent.py"}]})
    assert any("endpoint not a node" in e for e in errs(s))


def test_unknown_relation_and_kind():
    s = copy.deepcopy(BASE)
    s["edges"][0]["rel"] = "likes"
    s["nodes"][0]["kind"] = "blob"
    e = errs(s)
    assert any("unknown relation" in x for x in e) and any("unknown kind" in x for x in e)


def test_evidence_drift_detected():
    s = copy.deepcopy(BASE)
    s["nodes"][0]["evidence"][0]["lines"] = "41"
    assert any("does not contain 'class Model'" in e for e in errs(s))


def test_missing_file_and_bad_range():
    s = copy.deepcopy(BASE)
    s["nodes"][0]["evidence"] = [{"path": "no/such/file.py"}]
    s["nodes"][1]["evidence"] = [{"path": "baseagent/agent.py", "lines": "99999"}]
    e = errs(s)
    assert any("not found" in x for x in e) and any("outside" in x for x in e)


def test_curated_requires_evidence():
    s = copy.deepcopy(BASE)
    s["edges"][0]["evidence"] = []
    assert any("no evidence" in e for e in errs(s))


def test_layering_upward_edge():
    s = copy.deepcopy(BASE)
    s["edges"][0].update({"from": "b", "to": "a"})
    assert any("points upward" in e for e in errs(s))


def test_duplicate_and_self_loop():
    s = copy.deepcopy(BASE)
    s["edges"].append(copy.deepcopy(s["edges"][0]))
    s["edges"].append({"from": "a", "to": "a", "rel": "calls", "evidence": [{"path": "baseagent/agent.py"}]})
    e = errs(s)
    assert any("duplicate edge" in x for x in e) and any("self-loop" in x for x in e)


def test_curated_evidence_strictness():
    s = copy.deepcopy(BASE)
    s["nodes"][0]["evidence"] = [{"path": "baseagent/model.py", "expect": "class Model"}]            # no lines
    s["nodes"][1]["evidence"] = [{"path": "baseagent/model.py", "lines": "10-60", "expect": "class Model"}]  # span too long
    s["edges"][0]["evidence"] = [{"path": "baseagent/", "expect": "x"}]                                # a directory
    e = errs(s)
    assert any("must give lines" in x for x in e) and any("spans more than" in x for x in e) and any("not the directory" in x for x in e)


def test_short_expect_rejected():
    s = copy.deepcopy(BASE)
    s["nodes"][0]["evidence"][0]["expect"] = "Model"
    assert any("at least 6 characters" in e for e in errs(s))


def test_exempt_edge_is_not_a_cycle_or_layering_error():
    s = copy.deepcopy(BASE)
    s["edges"].append({"from": "b", "to": "a", "rel": "violates", "evidence": [{"path": "baseagent/agent.py", "lines": "12", "expect": "from .capability import"}]})
    r = D.validate(s)
    assert r["errors"] == [] and r["disclosed_exceptions"] == 1


def test_dot_is_deterministic():
    assert D.to_dot(BASE) == D.to_dot(copy.deepcopy(BASE))


if __name__ == "__main__":
    fails = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            try:
                fn(); print("PASS", name)
            except AssertionError as ex:
                fails += 1; print("FAIL", name, ex)
    sys.exit(1 if fails else 0)


def test_evidence_at_a_revision():
    import subprocess
    import pytest
    if subprocess.run(["git", "rev-parse", "-q", "--verify", "v0.1.0^{commit}"], capture_output=True).returncode:
        pytest.skip("tag v0.1.0 not present (public repository history starts at v1.4.0)")
    errs = []
    D.check_evidence({"path": "baseagent/model.py", "rev": "v0.1.0", "lines": "49", "expect": "random.Random(seed)"},
                     "n", errs)
    assert errs == [], errs
    D.check_evidence({"path": "baseagent/model.py", "rev": "v0.1.0", "lines": "49", "expect": "not on that line"},
                     "n", errs)
    assert errs and "does not contain" in errs[0]
    errs = []
    D.check_evidence({"path": "no/such/file.py", "rev": "v0.1.0"}, "n", errs)
    assert errs and "at v0.1.0" in errs[0]


def test_option_like_revisions_are_refused():
    for rev in ("--output=x", "-p", "v0.1.0 --x", "..", ""):
        errs = []
        D.check_evidence({"path": "baseagent/model.py", "rev": rev, "lines": "1"}, "n", errs)
        assert errs, rev
