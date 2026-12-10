"""T0-3: the replay oracle's fail-closed parts (no experiment code runs here)."""
import importlib.util
import os

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
spec = importlib.util.spec_from_file_location("oracle", os.path.join(ROOT, "experiments/harness/exp1_replay_oracle.py"))
O = importlib.util.module_from_spec(spec)
spec.loader.exec_module(O)


@pytest.mark.parametrize("rel", ["results/pilot_v15/x.jsonl.gz", "results/final/controls_final_runs.jsonl.gz",
                                 "results/screens_20261006_v5/s.json", "results/events_v15/../pilot_x.jsonl.gz",
                                 "results/llm_runs.jsonl.gz", "results/events_v15/x.json", "results/controls_v14_runs.jsonl.gz"])
def test_inputs_outside_the_allowlist_are_refused(rel):
    with pytest.raises(O.Refused):
        O._allowed(os.path.join(O.E1, rel))


@pytest.mark.parametrize("rel", ["results/controls_v15_runs.jsonl.gz", "results/events_v15/symmetric_GD_Q5_g5_1.jsonl.gz"])
def test_allowlisted_inputs_pass(rel):
    assert O._allowed(os.path.join(O.E1, rel))


def test_the_substitution_changes_only_the_code_field():
    ev = [{"k": "start", "code": {"a": 1}, "seed": 3}, {"k": "trade", "p": 101}]
    assert O.substituted_sha(ev, {"a": 1}) == O.canon_sha(ev)
    assert O.substituted_sha(ev, {"a": 2}) != O.canon_sha(ev)
    assert ev[0]["code"] == {"a": 1}                       # the input is not mutated
    other = [dict(ev[0], code={"b": 9}), ev[1]]
    assert O.substituted_sha(other, {"a": 1}) == O.canon_sha(ev)


def test_the_canonical_encoder_matches_ac_sim():
    assert O._ENC.encode({"b": 1.0, "a": [1, "é"]}) == '{"a":[1,"\\u00e9"],"b":1.0}'


@pytest.mark.parametrize("sub", ["", "tmp/oracle", "."])
def test_a_workdir_in_the_repository_is_refused(sub):
    with pytest.raises(O.Refused):
        O.build_reference(os.path.join(ROOT, sub), {"harness_commit": "0" * 40})
