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
    assert "--live needs a terminal" in g["non_terminal"]             # the runner's own check, before the scope's
    # the runner told it has a terminal: require_probe_exp2's own terminal check still refuses (stdin is not one)
    assert "throughput probe needs a terminal" in g["no_approval"]
    assert g["dry_run"] == 0
    assert "no approval file" in R["probe_check"]["via_main"] and "X27-probe.json" in R["probe_check"]["via_main"]


# ---------------------------------------------------------------------------------------------- the probe scope
# Recorded at origin/dev/main 1b991300 before the probe scope, with the code identity pinned: the probe scope must
# leave the pilot's and the confirmatory runner's plans unchanged apart from the code identity.
PILOT_PINNED = "7b4916ac5e5c53a280360c03548f711c32961dac6a3c3c98e32654b3eb05edd2"
CONF_SHAPE = "00e74af646bb91fd0dadf794b9f7fb5249159750d29e6fc813fd53bfcb9281c6"
CONF_PINNED = "04a650f9cb278a400cdc6a31240f80958f2393a76015297a27e9bdfa8ea69192"


def test_the_probe_constants_are_the_drivers(R):
    c = R["constants"]
    for k in ("item", "approval", "ceiling"):
        assert c[k][0] == c[k][1], k
    assert c["item"][0] == "X27" and c["namespaces"] == ["confirmatory", "pilot", "probe"]
    assert c["plan_blocks"] == [1, 2] and c["seeds_probe"] is True


def test_the_probe_scope_selects_its_own_check(R):
    d = R["dispatch"]
    assert "no scope is set" in d["outside"]                          # E2-12 condition 1, unchanged
    assert d["order"] == ["pilot", "confirmatory", "probe"]


def test_require_probe_exp2_refuses_in_order(R):
    c = R["probe_check"]
    assert "malformed probe scope" in c["malformed"]
    assert "code identity, recomputed now" in c["code"]
    assert "probe seed namespace" in c["namespace"]
    assert "throughput probe needs a terminal" in c["no_terminal"]
    assert "plan recomputed now differs" in c["plan_differs"]
    assert "no approval file" in c["no_approval"] and "X27-probe.json" in c["no_approval"]


def test_the_probe_scope_takes_x27s_approval_only(R):
    c = R["probe_check"]
    assert c["approved"] == "X27"
    assert c["driver_passes"] == {"item": "X27", "ceiling": 160.0,
                                  "approval": "Projects/AgenticCapital/experiment2/approvals/X27-probe.json"}
    assert "not X27" in c["pilot_item"]
    assert "another plan" in c["other_plan"]
    assert "spend_cap_usd" in c["over_ceiling"]
    assert "@security" in c["pilot_row"] or "security" in c["pilot_row"]


def test_the_probe_scope_runs_only_its_planned_blocks_on_probe_seeds(R):
    s = R["probe_seeds"]
    assert s["planned_block_ok"] == "no refusal"
    for k in ("unplanned_block", "pilot_seed", "confirmatory_seed", "pilot_label"):
        assert "the throughput probe runs only its planned blocks" in s[k], k
    assert "only through pilot_run" in s["production_outside_scope"]
    assert "behind a ledger gate" in s["production_without_gate"]
    assert "refuses planning-pilot runs" in s["confirmatory_analysis_refuses_probe"]


def test_the_live_path_builds_clients_inside_the_scope(R):
    lp = R["live_path"]
    assert lp["stages"] == [1, 2] and lp["clean"] == [True, True]
    assert lp["scope_while_building"] is True and lp["scope_cleared"] is True


def test_the_pilot_and_confirmatory_plans_are_unchanged_apart_from_the_code_identity(R):
    o = R["other_paths"]
    assert (o["pilot_pinned"], o["conf_shape"], o["conf_pinned"]) == (PILOT_PINNED, CONF_SHAPE, CONF_PINNED)
