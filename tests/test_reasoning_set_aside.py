"""0.2.7: the run-level reasoning rule (Experiment 1; Kevin Vallier as PI, 22 Oct 2026).

A reply in a MARKET RUN that reports reasoning stops that run only: its journal is set aside as 'reasoning' (kept, with
a set_aside record), the case is counted in REASONING_SET_ASIDE.jsonl with its cohort, cell, phase and seed, and a
fresh run is made on the SAME seed. The model directory halts only when a cell's set-asides exceed 5% of its planned
runs. A standalone call (a screen, a diagnostic record) still halts the directory. Tested offline with the real 0.2
driver and a scripted fixture client in a cohort marked under the reasoning contract.
"""
import glob
import importlib
import json
import os
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
SIM = ROOT / "Projects/AgenticCapital/experiment1/sim"
PROFILE = {"provider": "scripted", "slug": "test-backend", "temperature": 1.0, "max_tokens": 8}
CLEAN = {"provider": "Scripted", "model": "test-backend", "cost": 1e-07, "reasoning_present": False,
         "reasoning_tokens": 0}
CELL, PHASE, SEED = "LS-B", "pilot", 400001


@pytest.fixture(scope="module")
def S():
    """The real 0.2 driver, bound to FRESH copies of the production modules for this module only: copies another test
    module imported against a stand-in simulation are set aside first and restored afterwards (as
    tests/test_reasoning_breach.py does), so this module never meets them and they never meet this one's."""
    import experiments.agenticcapital_production as PKG
    prefix = PKG.__name__ + "."
    saved_bind = PKG._SCIENCE
    saved_mods = {n: sys.modules.pop(n) for n in [n for n in sys.modules if n.startswith(prefix)]}
    saved_attrs = {a: m for a, m in vars(PKG).items()               # submodule attributes, even ones no longer in
                   if getattr(m, "__name__", "").startswith(prefix)}  # sys.modules (an earlier module dropped them)
    for a in saved_attrs:
        delattr(PKG, a)
    PKG._SCIENCE = None
    sys.path.insert(0, str(SIM))
    try:
        yield importlib.import_module("ac_sim02")
    finally:
        sys.modules.pop("ac_sim02", None)
        sys.path.remove(str(SIM))
        for n in [n for n in sys.modules if n.startswith(prefix)]:
            m = sys.modules.pop(n)
            short = n[len(prefix):]
            if "." not in short and getattr(PKG, short, None) is m:
                delattr(PKG, short)
        sys.modules.update(saved_mods)
        for a, m in saved_attrs.items():
            setattr(PKG, a, m)
        PKG._SCIENCE = saved_bind


@pytest.fixture(scope="module")
def R(S):
    from experiments.agenticcapital_production import llm_runner
    return llm_runner


@pytest.fixture(scope="module")
def DC(S):
    from experiments.agenticcapital_production import decider
    return decider


class Factory:
    """A fixture client factory (no `production` attribute) in endowment custody (the 0.2 driver's, T2-5): every reply is
    '0' with clean meta, except the calls whose number (across this factory's clients) is in `reasoning_at`, which report
    reasoning tokens."""
    def __init__(self, DC, reasoning_at=(), tokens=2):
        self.DC, self.reasoning_at, self.tokens, self.n = DC, set(reasoning_at), tokens, 0

    def __call__(self):
        from augment.backends.reply import Reply
        outer = self

        class Backend:
            def answer(self, prompt, *, sampling=None):
                outer.n += 1
                meta = dict(CLEAN)
                if outer.n in outer.reasoning_at:
                    meta.update(reasoning_tokens=outer.tokens, reasoning_present=True)
                return Reply("0", meta)
        client, _manager = self.DC.endowment_custody(Backend(), PROFILE, budget=10 ** 6)
        return client


def coordinator(R, DC, tmp_path):
    return R.Coordinator(str(tmp_path / "model"), PROFILE, fixture_contract=DC.HARNESS_CONTRACT)


def test_a_reasoning_reply_sets_the_run_aside_and_reruns_the_same_seed(R, DC, tmp_path):
    out = tmp_path / "model"
    f = Factory(DC, reasoning_at={3})
    with coordinator(R, DC, tmp_path) as co:
        assert co.reasoning_check() is True
        co.planned = {(CELL, PHASE): 40}
        st = co.run_task(PROFILE, CELL, PHASE, SEED, f, periods=1, fixture=True)
        assert st == dict(status="complete", cell=CELL, seed=SEED)
        assert not co.halted()
    rows = R.reasoning_set_asides(str(out))
    assert len(rows) == 1
    row = rows[0]
    assert (row["cohort"], row["cell"], row["phase"], row["seed"]) == (1, CELL, PHASE, SEED)
    assert "reasoning breach" in row["reason"] and row["journal"].endswith(".journal.jsonl.reasoning-1")
    kept = out / row["journal"]
    recs = [json.loads(x) for x in kept.read_text().splitlines()]
    assert [r for r in recs if r.get("j") == "set_aside"][0]["why"] == "reasoning"   # the set-aside run is kept
    assert not any(r.get("k") == "end" for r in recs)                                # and never finished
    results = glob.glob(str(out / "*.result.json"))
    assert len(results) == 1                                                         # the rerun, on the same seed
    rec = json.loads(pathlib.Path(results[0]).read_text())
    assert rec["manifest"]["seed"] == SEED and not rec["violations"]
    with R.Coordinator(str(out), PROFILE) as co:                                     # reopening: resolved, not halted
        assert not co.halted()


def test_a_marker_left_by_a_stopped_process_is_resolved_on_the_next_attempt(R, DC, tmp_path):
    """The set_aside record is written before the stop; a process that ends before the move leaves the journal in
    place. The next attempt sets it aside, counts it once, and reruns the seed."""
    out = tmp_path / "model"
    with coordinator(R, DC, tmp_path) as co:
        co.planned = {(CELL, PHASE): 40}
        orig = co._set_aside_for_reasoning
        co._set_aside_for_reasoning = lambda *a, **k: (_ for _ in ()).throw(KeyboardInterrupt())   # die before the move
        with pytest.raises(KeyboardInterrupt):
            co.run_task(PROFILE, CELL, PHASE, SEED, Factory(DC, reasoning_at={2}), periods=1, fixture=True)
        co._set_aside_for_reasoning = orig
    assert R.reasoning_set_asides(str(out)) == []
    left = glob.glob(str(out / "*.journal.jsonl"))
    assert len(left) == 1
    with R.Coordinator(str(out), PROFILE) as co:
        assert not co.halted()                                                       # the marker resolves the breach
        co.planned = {(CELL, PHASE): 40}
        st = co.run_task(PROFILE, CELL, PHASE, SEED, Factory(DC), periods=1, fixture=True)
        assert st["status"] == "complete"
    assert len(R.reasoning_set_asides(str(out))) == 1


def test_set_asides_above_five_percent_of_a_cells_planned_runs_halt_the_model(R, DC, tmp_path):
    out = tmp_path / "model"
    with coordinator(R, DC, tmp_path) as co:
        co.planned = {(CELL, PHASE): 20}                                             # 5% of 20 = 1: the second halts
        st = co.run_task(PROFILE, CELL, PHASE, SEED, Factory(DC, reasoning_at={2}), periods=1, fixture=True)
        assert st["status"] == "complete" and not co.halted()
        with pytest.raises(R.ReasoningBreach, match=r"reasoning set-asides in LS-B \(pilot\): 2 of 20 planned runs"):
            co.run_task(PROFILE, CELL, PHASE, SEED + 1, Factory(DC, reasoning_at={2}), periods=1, fixture=True)
        assert co.halted() and co.state["halt"]["kind"] == "reasoning-breach"
    assert len(R.reasoning_set_asides(str(out))) == 2


def test_without_a_planned_size_a_set_aside_halts(R, DC, tmp_path):
    with coordinator(R, DC, tmp_path) as co:                                          # run_task outside run(): fail closed
        with pytest.raises(R.ReasoningBreach, match="no planned size is known"):
            co.run_task(PROFILE, CELL, PHASE, SEED, Factory(DC, reasoning_at={2}), periods=1, fixture=True)


def test_run_records_the_planned_runs_per_cell_and_phase(R, DC, tmp_path):
    with coordinator(R, DC, tmp_path) as co:
        tasks = [(CELL, PHASE, SEED + i) for i in range(3)] + [("LT-B", PHASE, SEED)]
        co.run(PROFILE, tasks, Factory(DC), workers=1, periods=1, fixture=True)
        assert co.planned == {(CELL, PHASE): 3, ("LT-B", PHASE): 1}


def test_a_standalone_call_still_halts(R, DC, tmp_path):
    from experiments.agenticcapital_production import calllog as CL
    with coordinator(R, DC, tmp_path) as co:
        log = CL.CallLog(str(tmp_path / "model" / "SCREEN.c1.calllog.jsonl"), {"kind": "reliability screen",
                                                                            "model": PROFILE}, gate=co)
        import hashlib

        class Scripted:                                   # a standalone client outside the mediation layer
            def ask(self, aid, oid, ps, text):
                return DC._Ok("0", dict(CLEAN, reasoning_tokens=2, reasoning_present=True))
        text = "0: a\n1: b\n"
        with pytest.raises(R.ReasoningBreach):
            log.ask(Scripted(), "item-0", hashlib.sha256(text.encode()).hexdigest(), text)
        log.close()
        assert co.halted()
    assert R.reasoning_set_asides(str(tmp_path / "model")) == []


def test_a_stop_between_the_ledger_row_and_the_move_counts_the_case_once(R, DC, tmp_path, monkeypatch):
    """The ledger row is written first, under the name the move will give; a process that stops before the move leaves
    the journal and the row, and the next attempt moves the journal without writing a second row."""
    out = tmp_path / "model"
    with coordinator(R, DC, tmp_path) as co:
        co.planned = {(CELL, PHASE): 40}
        real = R.os.replace

        def die_on_reasoning_move(src, dst):
            if ".reasoning-" in str(dst):
                raise KeyboardInterrupt()
            return real(src, dst)
        monkeypatch.setattr(R.os, "replace", die_on_reasoning_move)
        with pytest.raises(KeyboardInterrupt):
            co.run_task(PROFILE, CELL, PHASE, SEED, Factory(DC, reasoning_at={2}), periods=1, fixture=True)
        monkeypatch.setattr(R.os, "replace", real)
    rows = R.reasoning_set_asides(str(out))
    assert len(rows) == 1 and not (out / rows[0]["journal"]).exists()             # counted, not yet moved
    with R.Coordinator(str(out), PROFILE) as co:
        co.planned = {(CELL, PHASE): 40}
        assert co.run_task(PROFILE, CELL, PHASE, SEED, Factory(DC), periods=1, fixture=True)["status"] == "complete"
    rows = R.reasoning_set_asides(str(out))
    assert len(rows) == 1 and (out / rows[0]["journal"]).exists()                 # moved now, still one row


def test_run_refuses_a_task_list_with_a_repeated_seed(R, DC, tmp_path):
    with coordinator(R, DC, tmp_path) as co:
        with pytest.raises(R.IdentityConflict, match="more than once"):
            co.run(PROFILE, [(CELL, PHASE, SEED), (CELL, PHASE, SEED)], Factory(DC), workers=1, periods=1, fixture=True)


def test_a_new_cohort_moves_the_set_aside_journals_with_the_cohort(R, DC, tmp_path):
    out = tmp_path / "model"
    with coordinator(R, DC, tmp_path) as co:
        co.planned = {(CELL, PHASE): 40}
        co.run_task(PROFILE, CELL, PHASE, SEED, Factory(DC, reasoning_at={2}), periods=1, fixture=True)
        aside = R.reasoning_set_asides(str(out))[0]["journal"]
        assert (out / aside).exists()
        co.new_cohort("test: the next cohort")
        assert not (out / aside).exists() and (out / "cohort1" / aside).exists()
        assert not [p for p in R._current_record_files(str(out)) if ".reasoning-" in p]
