"""experiments/harness/t51_reasoning_set_asides.py: the report of market runs set aside for reasoning (0.2.7)."""
import importlib.util
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("t51_reasoning_set_asides",
                                               ROOT / "experiments/harness/t51_reasoning_set_asides.py")
T = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(T)


def _write(path, rows):
    path.write_text("".join(json.dumps(r) + "\n" for r in rows))


def _model_dir(tmp_path, rolled=False):
    d = tmp_path / "gemini"
    d.mkdir()
    name = "c3__LT-B__confirmatory__510014.journal.jsonl.reasoning-1"
    _write(d / T.LEDGER, [dict(cohort=3, cell="LT-B", phase="confirmatory", seed=510014, key="k", journal=name, rid=2,
                               reason="reasoning breach: reasoning_tokens 2 > 0", at="LT-B seed 510014, request 2")])
    jdir = d / "cohort3" if rolled else d
    jdir.mkdir(exist_ok=True)
    _write(jdir / name, [
        {"j": "req", "rid": 1, "oid": 0, "ps": "a" * 64, "text": "PROMPT ONE", "ctx": {"p": 1, "t": 0, "a": 3, "bk": "empty", "n": 19}},
        {"j": "recv", "rid": 1, "meta": {"reasoning_tokens": 0, "reasoning_present": False}},
        {"j": "req", "rid": 2, "oid": 1, "ps": "b" * 64, "text": "PROMPT TWO", "ctx": {"p": 1, "t": 1, "a": 5, "bk": "both", "n": 21}},
        {"j": "recv", "rid": 2, "err": {"kind": "reasoning-breach"},
         "meta": {"reasoning_tokens": 2, "completion_tokens": 3, "reasoning_present": True, "finish_reason": "stop",
                  "provider": "Google", "model": "google/gemini-3.1-flash-lite", "generation_id": "gen-x"}},
        {"j": "set_aside", "why": "reasoning", "rid": 2},
    ])
    return d


def test_the_report_counts_by_cell_and_names_the_triggering_call(tmp_path):
    rep = T.report(str(_model_dir(tmp_path)), with_prompt=True)
    assert rep["set_asides"] == 1
    assert rep["by_cohort_phase_cell"] == [dict(cohort=3, phase="confirmatory", cell="LT-B", set_asides=1)]
    t = rep["triggers"][0]
    assert (t["seed"], t["rid"], t["found"]) == (510014, 2, True)
    assert (t["period"], t["turn"], t["trader"], t["book"], t["options"]) == (1, 1, 5, "both", 21)
    assert t["prompt_sha256"] == "b" * 64 and t["prompt"] == "PROMPT TWO"
    assert (t["reasoning_tokens"], t["completion_tokens"], t["provider"]) == (2, 3, "Google")


def test_without_prompts_no_prompt_text_is_reported(tmp_path):
    t = T.report(str(_model_dir(tmp_path)))["triggers"][0]
    assert "prompt" not in t and t["prompt_sha256"] == "b" * 64


def test_a_journal_moved_with_its_cohort_is_found(tmp_path):
    assert T.report(str(_model_dir(tmp_path, rolled=True)))["triggers"][0]["found"] is True


def test_no_ledger_means_no_set_asides(tmp_path):
    (tmp_path / "m").mkdir()
    assert T.report(str(tmp_path / "m")) == dict(model_dir=str((tmp_path / "m").resolve()), set_asides=0,
                                                 by_cohort_phase_cell=[], triggers=[])
