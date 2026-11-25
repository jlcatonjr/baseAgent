"""X27's throughput probe (EP4), offline: the clean rule and the bound on synthetic journals (a fake clock), the
approval gate with a fake origin/main, and, in a child process (importing the driver binds the production layer),
stage stepping, a stopped run, the served-provider halt, resume and the --live refusals through the real driver with
scripted backends. No model call, no network, no key."""
import json
import pathlib
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from experiments.exp2 import throughput_probe as TP  # noqa: E402


# ---------------------------------------------------------------------------------------------- synthetic journals
def journal(calls, start=0.0, session=True):
    """Records for one run: `calls` is a list of opportunities, each a list of (seconds, ok, wait_before) attempts,
    timed on a fake clock."""
    t, rid, out = start, 0, ([{"j": "session", "kind": "start", "wall": start}] if session else [])
    for oid, atts in enumerate(calls, 1):
        for secs, ok, wait in atts:
            t += wait
            rid += 1
            out.append({"j": "req", "rid": rid, "oid": oid, "wall": t})
            t += secs
            rec = {"j": "recv", "rid": rid, "oid": oid, "latency_ms": round(secs * 1000)}
            rec.update({"reply": "60"} if ok else {"err": {"kind": "backend-unavailable", "detail": "BackendError"}})
            out.append(rec)
    return out


def stage(n_ok, n_retried, outcomes=None, secs=1.0):
    calls = [[(secs, True, 0)] for _ in range(n_ok - n_retried)] + \
            [[(secs, False, 0), (secs, True, 2.0)] for _ in range(n_retried)]
    recs = journal(calls)
    out = outcomes if outcomes is not None else {0: {"outcome": "finished"}}
    return TP.analyze_stage(8, [(0, "LC-0", recs)], out, {"LC-0": "none"})


def test_clean_is_fewer_than_one_percent_retried():
    # 100 attempts, 1 retried: exactly 1% is NOT clean ("fewer than 1%")
    exactly = stage(99, 1)
    assert (exactly["attempts"], exactly["retries"]) == (100, 1) and exactly["clean"] is False
    under = stage(200, 1)                                              # 201 attempts, 1 retried: 0.5%
    assert under["retries"] == 1 and under["clean"] is True
    assert stage(99, 0)["clean"] is True


def test_a_stopped_run_is_never_clean():
    st = stage(500, 0, outcomes={0: {"outcome": "finished"}, 1: {"outcome": "stopped-provider"}})
    st["runs_planned"] = 2
    assert st["runs_stopped_provider"] == 1 and TP.is_clean(st) is False
    st2 = dict(st, runs_stopped_provider=0, runs_finished=2)
    assert TP.is_clean(st2) is True                                    # the same stage without the stop is clean
    # the rule's own clause: a provider stop is unclean even when every run was counted finished (e.g. resumed)
    assert TP.is_clean(dict(st2, runs_stopped_provider=1)) is False
    assert TP.is_clean(dict(st2, runs_halted=1)) is False
    assert TP.is_clean(dict(st2, runs_finished=1)) is False           # an unfinished run: incomplete evidence
    assert TP.is_clean(dict(st2, attempts=0, retries=0)) is False


def test_seconds_include_retries_and_waits():
    # one opportunity: a 1 s failure, a 2 s backoff wait, a 1 s success = 4 s
    assert TP.call_seconds(journal([[(1.0, False, 0), (1.0, True, 2.0)]])) == [4.0]
    # an opportunity split by a process stop (a resume session) is left out
    recs = journal([[(1.0, False, 0)]]) + [{"j": "session", "kind": "resume", "wall": 50.0},
                                           {"j": "req", "rid": 2, "oid": 1, "wall": 50.0},
                                           {"j": "recv", "rid": 2, "oid": 1, "latency_ms": 1000, "reply": "60"}]
    assert TP.call_seconds(recs) == []


def test_the_bound_is_the_maximum_not_a_percentile():
    secs = [1.0] * 98 + [5.0, 30.0]                                    # p95 = 1, p50 = 1, max = 30
    recs = journal([[(s, True, 0)] for s in secs])
    st = TP.analyze_stage(8, [(0, "LC-0-M", recs)], {0: {"outcome": "finished"}}, {"LC-0-M": "medium"})
    v = st["seconds_per_call"]["medium"]
    assert (v["n"], v["max"], v["p95"], v["p50"]) == (100, 30.0, 1.0, 1.0)
    st["blocks_in_flight"] = 1
    assert TP.conclude([st])["proposed_seconds_per_call_bound"] == {"medium": 30.0}


def test_the_highest_clean_level_is_the_last_clean_stage_before_the_first_unclean():
    mk = lambda w, c: {"workers": w, "clean": c, "blocks_in_flight": 1,   # noqa: E731
                       "seconds_per_call": {"none": {"max": float(w)}}}
    c = TP.conclude([mk(8, True), mk(16, True), mk(24, False), mk(32, True)])
    assert c["highest_clean_workers"] == 16 and c["proposed_seconds_per_call_bound"] == {"none": 16.0}
    assert TP.conclude([mk(8, False)])["highest_clean_workers"] is None


def test_429s_are_counted_where_the_receipt_names_them():
    recs = [{"j": "recv", "err": {"kind": "exception", "cause": "HTTP 429: API error 429: rate limited"}},
            {"j": "recv", "err": {"kind": "rate-limited", "detail": ""}},
            {"j": "recv", "err": {"kind": "backend-unavailable", "detail": "BackendError"}},
            {"j": "recv", "err": {"kind": "reasoning-breach", "detail": "x"}}]
    c = TP.attempt_counts(recs)
    assert (c["http_429"], c["transport_errors"], c["other_errors"]) == (2, 1, 1)


# ---------------------------------------------------------------------------------------------- the approval gate
PLAN = {"plan_sha256": "ab" * 32, "total_worst_case_usd": 100.0}


def _approval(**over):
    a = dict(item="X27", go=dict(by="operator", date="2026-11-26", channel="session"),
             d26=dict(by="PI", date="2026-11-26", channel="email"), spend_cap_usd=150,
             plan_sha256=PLAN["plan_sha256"], security_row="2026-11-26T00:00:00Z")
    a.update(over)
    return json.dumps(a).encode()


def _log(item="X27", verdict="PASS"):
    return ("timestamp,requesting_agent,action_reviewed,verdict,conditions,conditions_verified\n"
            f'2026-11-26T00:00:00Z,security,"{item} throughput probe, live, plan {PLAN["plan_sha256"]}",'
            f"{verdict},none,yes\n").encode()


def _git(approval_bytes, log):
    def show(ref):
        if ref.endswith("X27-probe.json"):
            return approval_bytes
        if ref.endswith("security-decisions.log.csv"):
            return log
        return None
    return show


def test_the_approval_gate_is_x27s_own_and_then_refuses_for_the_missing_hook(tmp_path):
    with pytest.raises(SystemExit, match="no approval file at .*X27-probe.json"):
        TP.check_approval(PLAN, git_show=_git(None, _log()), worktree_root=tmp_path)
    (tmp_path / TP.APPROVAL.parent).mkdir(parents=True)
    good = _approval()
    (tmp_path / TP.APPROVAL).write_bytes(good)
    for show, msg in ((_git(good, _log(item="X15")), "security"),     # a pilot row never opens the probe
                      (_git(good, _log(verdict="HALT")), "HALT"),
                      (_git(b"{}", _log()), "origin/main")):
        with pytest.raises(SystemExit, match=msg):
            TP.check_approval(PLAN, git_show=show, worktree_root=tmp_path)
    for over, msg in ((dict(item="X15"), "not X27"), (dict(spend_cap_usd=TP.PROBE_CAP_CEILING_USD + 1), "spend_cap"),
                      (dict(spend_cap_usd=50), "exceeds the approved cap"),
                      (dict(plan_sha256="0" * 64), "another plan")):
        bad = _approval(**over)
        (tmp_path / TP.APPROVAL).write_bytes(bad)
        with pytest.raises(SystemExit, match=msg):
            TP.check_approval(PLAN, git_show=_git(bad, _log()), worktree_root=tmp_path)
    (tmp_path / TP.APPROVAL).write_bytes(good)                       # every gate passes: still no client (no hook)
    with pytest.raises(SystemExit, match="no probe scope"):
        TP.check_approval(PLAN, git_show=_git(good, _log()), worktree_root=tmp_path)


def test_the_constants_name_x27s_own_item_ledger_and_approval():
    assert (TP.ITEM, TP.LEDGER_DIR) == ("X27", "exp2-probe")
    assert str(TP.APPROVAL) == "Projects/AgenticCapital/experiment2/approvals/X27-probe.json"
    assert 0 < TP.PROBE_CAP_CEILING_USD <= 200


# ---------------------------------------------------------------------------------------------- through the driver
@pytest.fixture(scope="module")
def R():
    p = subprocess.run([sys.executable, str(ROOT / "tests/exp2_probe_child.py"), str(ROOT)], capture_output=True,
                       text=True, cwd=ROOT, timeout=1800, stdin=subprocess.DEVNULL)
    assert p.returncode == 0, p.stderr[-3000:]
    return json.loads(p.stdout.strip().splitlines()[-1])


def test_the_default_plan(R):
    p = R["plan"]
    assert p["stages"] == [8, 16, 24, 32, 48] and p["runs"] == [8, 16, 24, 32, 48]
    assert p["bif"] == [1, 2, 2, 3, 4]                                 # within max_blocks_in_flight (4)
    assert p["cells"] == ["LC-0-M", "LU-0-M", "LC-R-M", "LU-R-M", "LC-0"] and p["calls_per_run"] == 600
    assert 0 < p["worst"] <= p["ceiling"]
    assert p["seeds_disjoint"] is True
    assert "from 1 to 48" in p["over_max_workers"] and "rising" in p["falling"] and "LX-9" in p["unknown_cell"]
    assert p["other_cells_other_hash"] is True
    probe_sha = __import__("hashlib").sha256((ROOT / "experiments/exp2/throughput_probe.py").read_bytes()).hexdigest()
    assert p["probe_sha256"] == probe_sha                              # the probe module (and its ceiling) is hashed
    assert p["cap_ceiling_usd"] == p["ceiling"]                        # and the ceiling is named in the plan itself
    assert "_paid_pilot.py" in p["gate_sources"] and "config" in p["gate_sources"]


def test_stage_stepping_stops_at_the_first_unclean_stage(R):
    s = R["stepping"]
    assert s["stages"] == [1, 2, 3] and s["clean"] == [True, True, False] and s["highest"] == 2
    st3 = s["stage3"]
    assert st3["retries"] > 0.01 * st3["attempts"] and st3["runs_finished"] == st3["runs_planned"] == 3
    assert st3["transport_errors"] == st3["retries"] and st3["runs_stopped_provider"] == 0
    assert s["stage1_retries"] == 0 and s["waits"] == st3["retries"]   # every retry waited (fake clock)
    assert set(s["bound"]) == {"medium", "none"}
    assert s["reserved_every_request"] is True and s["ledger_dir"] == "exp2-probe"
    assert 1 < s["peak"] <= 3                                          # runs overlap, never more than the workers
    assert s["rerun_skips"] == 0                                       # a rerun asks nothing: every stage recorded


def test_a_run_stopped_by_the_provider_makes_its_stage_unclean(R):
    s = R["stopped_run"]
    assert s["stages"] == [1, 2] and s["stopped"] == 2 and s["clean"] is False and s["highest"] == 1
    assert not s["halted"]


def test_another_served_provider_halts_the_probe(R):
    s = R["served"]
    assert "served by 'Azure'" in s["halted"] and s["stages"] == [1, 2] and s["highest"] == 1
    assert s["halt_record"] is True and s["halt_file"] is True and "not resumed" in s["rerun"]


def test_resume_skips_the_calls_already_recorded(R):
    r = R["resume"]
    assert r["first"] == "crash" and r["no_halt_file"] is True
    assert r["asked_second"] == r["new_successes"]                     # no recorded call asked again
    assert r["resumed_runs"] >= 1 and r["stages"] == [1, 2, 3] and r["clean"] == [True, True, True]


def test_live_refuses_without_a_terminal_and_without_the_approval(R):
    g = R["live_gates"]
    assert "needs a terminal" in g["non_terminal"]
    assert "no approval file" in g["no_approval"] and "X27-probe.json" in g["no_approval"]
    assert g["dry_run"] == 0
