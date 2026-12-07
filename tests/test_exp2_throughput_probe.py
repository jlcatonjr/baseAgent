"""X27's throughput probe as X32 designs it (EP4), offline: the rules (clean, any resume, the retest, the stop when the
first stage fails twice, the level, the bound), retries by cause, the in-flight profile and the distributions on
synthetic journals (a fake clock), and, in a child process (importing the driver binds the production layer), the plan,
the duration hold through the driver's run_blocks with whole blocks at level / 4, the retest, a provider stop, the
allowance, the served-provider halt, an interrupted try, the probe scope and the --live refusals, with scripted
backends. No model call, no network, no key."""
import hashlib
import json
import pathlib
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from experiments.exp2 import throughput_probe as TP  # noqa: E402


# ---------------------------------------------------------------------------------------------- synthetic journals
def journal(calls, start=0.0, period=0):
    """Records for one run: `calls` is a list of decisions, each a list of (seconds, outcome, wait_before) attempts on a
    fake clock; outcome is 'ok', a provider error ('provider'), a 429 ('429') or another error ('other')."""
    t, rid, out = start, 0, [{"j": "session", "kind": "start", "wall": start}]
    errs = {"provider": {"kind": "backend-unavailable", "detail": "BackendError"},
            "429": {"kind": "exception", "detail": "BackendError", "cause": "HTTP 429: API error 429"},
            "other": {"kind": "invalid-usage", "detail": "x"}}
    for oid, atts in enumerate(calls, 1):
        for secs, outcome, wait in atts:
            t += wait
            rid += 1
            out.append({"j": "req", "rid": rid, "oid": oid, "wall": t, "ctx": {"p": period}})
            t += secs
            rec = {"j": "recv", "rid": rid, "oid": oid, "latency_ms": round(secs * 1000)}
            rec.update({"reply": "60", "meta": {"prompt_tokens": 100, "completion_tokens": 3}} if outcome == "ok"
                       else {"err": errs[outcome]})
            out.append(rec)
    return out


def stage(n_ok, n_retried, cause="provider", extra=(), secs=1.0, **kw):
    calls = [[(secs, "ok", 0)] for _ in range(n_ok - n_retried)] + \
            [[(secs, cause, 0), (secs, "ok", 2.0)] for _ in range(n_retried)]
    return TP.analyze(8, [("LC-0", journal(calls))] + list(extra), {"LC-0": "none", "LC-0-M": "medium"}, 3, **kw)


def test_clean_is_fewer_than_one_percent_provider_retries():
    exactly = stage(99, 1)                                          # 100 attempts, 1 provider retry: exactly 1%
    assert (exactly["attempts"], exactly["retries_by_cause"]["provider"]) == (100, 1) and exactly["clean"] is False
    assert stage(200, 1)["clean"] is True                             # 0.5%
    assert stage(99, 1, cause="429")["clean"] is False                # a 429 is a provider retry
    other = stage(99, 5, cause="other")                               # 5% retried, none provider-caused
    assert other["retries_by_cause"]["other"] == 5 and other["clean"] is True


def test_a_run_that_needed_any_resume_is_not_clean():
    resumed = journal([[(1.0, "ok", 0)]] * 50) + [{"j": "session", "kind": "resume", "wall": 99.0}]
    st = stage(500, 0, extra=[("LC-0-M", resumed)])
    assert st["runs_resumed"] == 1 and st["clean"] is False
    assert stage(500, 0, extra=[("LC-0-M", journal([[(1.0, "ok", 0)]] * 50))])["clean"] is True


def test_a_run_stopped_by_the_provider_is_not_clean():
    stopped = journal([[(1.0, "ok", 0)]] * 5 + [[(1.0, "provider", 0), (1.0, "provider", 1), (1.0, "429", 2)]])
    st = stage(2000, 0, extra=[("LC-0-M", stopped)])
    assert st["runs_stopped_provider"] == 1 and st["stopped_runs"] == ["LC-0-M"] and st["clean"] is False
    # an unfinished last decision that is not three provider errors is not a provider stop (the stage's end cut it)
    cut = journal([[(1.0, "ok", 0)]] * 5 + [[(1.0, "provider", 0)]])
    assert stage(2000, 0, extra=[("LC-0-M", cut)])["runs_stopped_provider"] == 0
    assert TP.is_clean(dict(stage(200, 0), halted="served by x")) is False
    assert TP.is_clean(dict(stage(200, 0), attempts=0)) is False


def test_retries_by_cause_and_the_backoff_wait():
    recs = journal([[(1.0, "provider", 0), (1.0, "429", 2.0), (1.0, "ok", 4.0)], [(1.0, "other", 0), (1.0, "ok", 0.5)]])
    c = TP.retry_causes(TP.attempts(recs))
    assert (c["attempts"], c["retries"], c["provider"], c["http_429"], c["other"]) == (5, 3, 2, 1, 1)
    assert (c["reask_after_unusable"], c["unknown"]) == (0, 0)
    assert c["backoff_wait_s"] == pytest.approx(6.5)
    ask = [{"j": "req", "rid": 1, "oid": 1, "wall": 0.0}, {"j": "recv", "rid": 1, "oid": 1, "latency_ms": 10,
                                                           "reply": "x"},
           {"j": "req", "rid": 2, "oid": 1, "wall": 1.0}, {"j": "req", "rid": 3, "oid": 1, "wall": 2.0}]
    c2 = TP.retry_causes(TP.attempts(ask))
    assert (c2["reask_after_unusable"], c2["unknown"]) == (1, 1)


def test_seconds_include_retries_and_waits_and_skip_a_split_session():
    secs = TP.call_seconds(TP.attempts(journal([[(1.0, "provider", 0), (1.0, "ok", 2.0)]], period=3)))
    assert secs == [(3, 4.0, 100, 3)]
    recs = journal([[(1.0, "provider", 0)]]) + [{"j": "session", "kind": "resume", "wall": 50.0},
                                                {"j": "req", "rid": 2, "oid": 1, "wall": 50.0, "ctx": {"p": 0}},
                                                {"j": "recv", "rid": 2, "oid": 1, "latency_ms": 1000, "reply": "60"}]
    assert TP.call_seconds(TP.attempts(recs)) == []


def test_distributions_by_period():
    recs = journal([[(s, "ok", 0)] for s in [1.0] * 98 + [5.0, 30.0]], period=2)
    st = TP.analyze(8, [("LC-0-M", recs)], {"LC-0-M": "medium"}, 3)
    v = st["seconds_per_call"]["medium"]
    assert (v["n"], v["p50"], v["p95"], v["p99"], v["max"]) == (100, 1.0, 1.0, 5.0, 30.0)
    assert v["by_period"]["2"]["max"] == 30.0
    assert st["tokens"]["medium"]["2"]["prompt"]["n"] == 100 and st["tokens"]["medium"]["2"]["completion"]["max"] == 3


def test_the_inflight_profile():
    p = TP.inflight([(0, 10), (0, 10)], 2)
    assert (p["mean"], p["share_at_hold"], p["peak"]) == (2.0, 1.0, 2)
    p = TP.inflight([(0, 10), (0, 20)], 2)                            # 2 for 10 s, then 1 for 10 s
    assert (p["mean"], p["share_at_hold"], p["window_s"]) == (1.5, 0.5, 20)
    assert TP.inflight([(0, None)], 2)["mean"] is None


def rec(w, k, clean, mx=None, n=10, setting="none"):
    return {"workers": w, "try": k, "clean": clean,
            "seconds_per_call": {setting: {"n": n, "max": mx if mx is not None else float(w)}}}


def test_every_failing_stage_is_retested_once():
    stages = [8, 16, 24]
    assert TP.next_try([], stages) == (8, 1)
    r = [rec(8, 1, False)]
    assert TP.next_try(r, stages) == (8, 2)                            # the first stage's retest
    r.append(rec(8, 2, True))
    assert TP.next_try(r, stages) == (16, 1)
    r.append(rec(16, 1, False))
    assert TP.next_try(r, stages) == (16, 2)                           # a later failing stage gets its retest too
    r.append(rec(16, 2, True))
    assert TP.next_try(r, stages) == (24, 1) and TP.highest_clean(r, stages) == 16
    r.append(rec(24, 1, False))
    assert TP.next_try(r, stages) == (24, 2)
    r.append(rec(24, 2, False))
    assert TP.next_try(r, stages) is None and TP.highest_clean(r, stages) == 16
    assert TP.next_try([rec(8, 1, True), rec(16, 1, True), rec(24, 1, True)], stages) is None


def test_the_first_stage_failing_twice_means_no_clean_level_and_a_stop():
    r = [rec(8, 1, False), rec(8, 2, False)]
    assert TP.next_try(r, [8, 16]) is None and TP.highest_clean(r, [8, 16]) is None


def test_the_bound_is_the_maximum_over_clean_tries_at_or_below_the_level_and_over_every_try_beside_it():
    r = [rec(8, 1, True, 3.0, 50), rec(16, 1, False, 99.0), rec(16, 2, True, 7.0, 60), rec(24, 1, True, 50.0),
         dict(rec(8, 1, True, 40.0, 5), inconclusive=True)]
    b = TP.propose_bounds(r, 16)["none"]
    assert (b["proposed"], b["clean_only"]["n"], b["clean_only"]["at"]["workers"]) == (7.0, 110, 16)
    assert b["clean_only"]["at"]["attempt"] == 2 and b["label"] == TP.BOUND_LABEL
    assert (b["all_tries"]["max"], b["all_tries"]["n"]) == (99.0, 125)   # every try at or below 16, clean or not
    assert TP.propose_bounds(r, 24)["none"]["proposed"] == 50.0
    assert TP.propose_bounds(r, None) == {}
    assert TP.BOUND_LABEL == "provisional (early periods: medium period 1, reasoning-off about period 2)"


def test_the_run_level_bound_is_the_rule_of_three():
    r = [dict(rec(8, 1, True), decisions_by_setting={"none": 3000, "medium": 300}, stopped_by_setting={}),
         dict(rec(16, 1, False), decisions_by_setting={"none": 9999}, stopped_by_setting={"none": 4})]
    b = TP.run_level_bound(r, 16, 3000)
    assert b["none"]["decisions"] == 3000 and b["none"]["per_decision_upper"] == pytest.approx(0.001)
    assert b["none"]["full_runs_stopped_upper"] == pytest.approx(1 - (1 - 0.001) ** 3000)
    assert b["medium"]["per_decision_upper"] == pytest.approx(0.01)
    assert TP.run_level_bound(r, None, 3000) == {}


def test_inconclusive_is_an_allowance_end_before_nine_tenths_of_the_hold():
    st = lambda by, held: {"ended_by": by, "held_s": held}            # noqa: E731
    assert TP.is_inconclusive(st(TP.STAGE_ALLOWANCE, 1079.9), 1200) is True
    assert TP.is_inconclusive(st(TP.STAGE_ALLOWANCE, 1080.0), 1200) is False   # 0.9 x the hold is conclusive
    assert TP.is_inconclusive(st(TP.STAGE_TIME, 10.0), 1200) is False


def test_the_hold_is_measured_to_the_stop_not_to_the_end_of_the_drain():
    """An allowance stop at 1000 s whose drain (calls in flight, non-LLM arms) runs to 1100 s held 1000 s: early,
    so inconclusive; measured to the drain's end it would wrongly look conclusive (1100 > 0.9 x 1200)."""
    st = TP.analyze(8, [], {}, 3, started=0.0, stopped_at=1000.0, ended=1100.0, ended_by=TP.STAGE_ALLOWANCE)
    assert (st["held_s"], st["drain_s"]) == (1000.0, 100.0)
    assert TP.is_inconclusive(st, 1200) is True
    no_stop = TP.analyze(8, [], {}, 3, started=0.0, ended=50.0, ended_by="blocks")
    assert (no_stop["held_s"], no_stop["drain_s"]) == (50.0, None)


def test_a_stop_hidden_behind_the_stage_end_is_a_halt():
    class G:
        reasons, breaches = {}, []
    g = G()
    assert TP.hidden_halt(g, [("LC-0", [{"j": "req"}])]) is None
    assert "served by" in TP.hidden_halt(g, [("LC-0", [{"j": "halt", "kind": "served", "reason": "served by Azure"}])])
    g.reasons = {"b1/LC-0": "cost above its reservation"}
    assert "cost above" in TP.hidden_halt(g, [])
    g.reasons, g.breaches = {}, ["reasoning breach"]
    assert "reasoning breach" in TP.hidden_halt(g, [])


def test_level_to_blocks_in_flight():
    assert [TP.blocks_in_flight(w) for w in (8, 16, 24, 32, 48)] == [2, 4, 6, 8, 12]
    with pytest.raises(ValueError, match="multiple of 4"):
        TP.blocks_in_flight(10)


# ---------------------------------------------------------------------------------------------- through the driver
@pytest.fixture(scope="module")
def R():
    p = subprocess.run([sys.executable, str(ROOT / "tests/exp2_probe_child.py"), str(ROOT)], capture_output=True,
                       text=True, cwd=ROOT, timeout=1800, stdin=subprocess.DEVNULL)
    assert p.returncode == 0, p.stderr[-3000:]
    return json.loads(p.stdout.strip().splitlines()[-1])


def test_the_default_plan(R):
    p = R["plan"]
    assert p["stages"] == [8, 16, 24, 32, 48] and p["bif"] == [2, 4, 6, 8, 12] and p["max_blocks_in_flight"] == 12
    assert p["listed"] == [4, 8, 12, 16, 24] and p["hold_s"] == 1200 and p["periods"] == 5
    assert p["slots"] == ["1", "1x", "2", "2x"] and p["fresh_blocks"] is True and p["n_blocks"] == 4 * 64
    assert p["cells_by_setting"] == {"none": 8, "medium": 4} and p["required_arms"] is True
    assert all(a == pytest.approx(w * p["per_worker"]) for a, w in zip(p["allowances"], p["stages"]))
    assert p["rerun_allowances"] == pytest.approx([2 * a for a in p["allowances"]])
    assert p["worst"] == pytest.approx(6 * sum(p["allowances"]))      # 2 tries x (the try + its rerun at double)
    assert p["ceiling"] == 5 * -(-p["worst"] * 1.1 // 5)                # worst case + 10%, up to $5
    assert p["worst"] <= p["ceiling"] == p["plan_ceiling"] == p["proposed"]
    assert p["seeds_disjoint"] is True
    assert "multiple of 4" in p["not_multiple"] and "from 1 to 48" in p["over_bound"] and "rising" in p["falling"]
    assert p["other_hold_other_plan"] is True
    assert "_paid_pilot.py" in p["gate_sources"] and "config" in p["gate_sources"]
    assert p["probe_sha256"] == hashlib.sha256((ROOT / "experiments/exp2/throughput_probe.py").read_bytes()).hexdigest()


def test_each_try_is_held_for_its_time_with_whole_blocks_at_level_over_4(R):
    h = R["hold"]
    assert h["tries"] == [[4, 1, True], [8, 1, True]] and h["level"] == 8 and h["bif_at_level"] == 2
    assert h["ended_by"] == [TP.STAGE_TIME, TP.STAGE_TIME]
    assert all(3.0 <= x < 4.0 for x in h["held"])                     # to the stop: the hold, plus noticing it
    assert h["held_to_the_stop"] == [True, True] and all(x >= 0 for x in h["drain"])   # the drain apart
    assert h["blocks_opened"] == [1, 2]                               # level / 4 blocks in flight
    assert h["schedules_whole"] is True                               # every arm of a block
    assert set(h["runs_by_setting"]) == {"none", "medium"} and 1 < h["runs_inflight_peak"] <= 8
    assert set(h["runs_inflight_by_setting"]) == {"none", "medium"}
    assert h["calls_inflight"]["peak"] <= 8
    assert set(h["bounds"]) == {"none", "medium"}
    # every request reserved first; a run that reserved as the stage ended stops before journaling (E2-13 @security 3)
    assert h["every_request_reserved"] is True and h["requests"] > 0
    assert h["requests"] <= h["reserves"] <= h["requests"] + 4 + 8
    assert h["reserved_within_allowance"] is True
    assert h["rerun_asks"] == 0 and h["rerun_level"] == 8
    assert h["try_blocks_disjoint"] is True and h["slots"] == ["1", "1"]   # fresh blocks for every try
    for s, b in h["run_level"].items():
        assert b["stops"] == 0 and b["per_decision_upper"] == pytest.approx(3 / b["decisions"])
        assert 0 < b["full_runs_stopped_upper"] <= 1
    assert h["bound_label"] == TP.BOUND_LABEL and "re-derived from every period" in h["refreeze"]
    assert set(h["periods_reached"]) == {"none", "medium"} and all(v >= 1 for v in h["periods_reached"].values())
    assert h["mix"]["target"] == {"none": pytest.approx(8 / 12), "medium": pytest.approx(4 / 12)}
    assert sum(h["mix"]["observed"].values()) == pytest.approx(1.0)
    for setting in ("none", "medium"):
        b = h["bounds"][setting]
        assert b["clean_only"]["n"] > 0 and b["all_tries"]["n"] >= b["clean_only"]["n"]
        assert b["proposed"] == b["clean_only"]["max"] <= b["all_tries"]["max"]


def test_a_failing_stage_is_retested_once(R):
    r = R["retest"]
    assert r["tries"] == [[4, 1, True], [8, 1, False], [8, 2, True]] and r["level"] == 8
    c = r["try1"]
    assert c["provider"] > 0.01 * r["try1_attempts"] and c["provider"] == c["retries"] and r["waits"] > 0


def test_the_probe_stops_when_the_first_stage_fails_twice(R):
    f = R["first_fails_twice"]
    assert f["tries"] == [[4, 1, False], [4, 2, False]] and f["level"] is None and f["no_clean_level"] is True
    assert f["halted"] is None


def test_a_run_the_provider_stops_is_lost_not_resumed_and_unclean(R):
    s = R["provider_stop"]
    assert s["tries"] == [[4, 1, True], [8, 1, False], [8, 2, False]] and s["level"] == 4
    assert s["stopped"][1] > 0 and s["stopped"][2] > 0 and s["resumed"] == [0, 0, 0]


def test_an_early_allowance_end_is_inconclusive_and_rerun_once_at_double(R):
    a = R["allowance"]
    assert a["slots"] == [[4, "1"], [4, "1x"], [8, "1"], [8, "1x"]]
    assert a["inconclusive"] == [True, False, True, False] and a["allowance_rerun"] == [False, True, False, True]
    assert a["ended_by"][0] == TP.STAGE_ALLOWANCE and a["reserved_within"] is True
    sa = a["stage_allowances"]
    assert a["allowances"] == pytest.approx([sa[0], 2 * sa[0], sa[1], 2 * sa[1]])
    assert a["rerun_fresh"] is True and a["level"] == 8 and a["halted"] is None   # the rerun decided
    assert a["held_to_the_stop"] == [True] * 4                        # the hold ends at the stop, not the drain


@pytest.mark.parametrize("which,end", [("hidden_time", TP.STAGE_TIME), ("hidden_allowance", TP.STAGE_ALLOWANCE)])
def test_a_served_provider_change_after_the_tries_end_is_a_halt(R, which, end):
    h = R[which]
    assert h["straggler_reached_the_end"] is True                     # the late reply came after the try's end
    assert h["ended_by"] == end and h["halt_records"] >= 1
    assert h["halted"] and "after the try's end" in h["halted"] and "Azure" in h["halted"]
    assert h["level"] is None and h["tries"] in (1, 2) and h["halt_file"] is True   # the try, or its rerun


def test_another_served_provider_halts_the_probe(R):
    s = R["served"]
    assert "served by 'Azure'" in s["halted"] and s["tries"] == [4, 8] and s["level"] is None
    assert s["halt_file"] is True and "not resumed" in s["rerun"]


def test_an_interrupted_try_is_run_again_from_its_start(R):
    i = R["interrupted"]
    assert i["first"] == "crash" and i["set_aside"] == ["stage-8-try1.interrupted-1"]
    assert i["tries"] == [[4, 1, True], [8, 1, True]] and i["recorded"] == 2 and i["no_halt_file"] is True


def test_live_refuses_without_a_terminal_and_without_the_approval(R):
    g = R["live_gates"]
    assert "--live needs a terminal" in g["non_terminal"]              # the runner's own check, before the scope's
    assert "throughput probe needs a terminal" in g["scope_terminal"]  # require_probe_exp2's, stdin not a terminal
    assert g["dry_run"] == 0
    assert "no approval file" in R["probe_check"]["via_main"] and "X27-probe.json" in R["probe_check"]["via_main"]


# ---------------------------------------------------------------------------------------------- the probe scope
def test_the_probe_constants(R):
    c = R["constants"]
    assert (c["item"], c["approval"]) == ("X27", "Projects/AgenticCapital/experiment2/approvals/X27-probe.json")
    assert c["namespaces"] == ["confirmatory", "pilot", "probe"]
    assert c["plan_blocks"] == list(range(1, 25))                     # 4 slots x 2 x (1 + 2) blocks in flight


def test_the_probe_scope_selects_its_own_check(R):
    d = R["dispatch"]
    assert "no scope is set" in d["outside"] and "throughput probe's" in d["outside"]   # @security condition 3
    assert d["order"] == ["pilot", "confirmatory", "probe"]


def test_the_scopes_are_mutually_exclusive(R):
    e = R["exclusive"]
    assert e["probe_alone"] == e["pilot_alone"] == "opened"
    for name, attr in (("pilot", "PILOT_SCOPE"), ("confirmatory", "CONFIRMATORY_SCOPE"), ("probe", "PROBE_SCOPE")):
        assert f"while {attr} is set" in e[f"probe_under_{name}"]
        assert f"while {attr} is set" in e[f"pilot_under_{name}"]
        assert e[f"{name}_kept"] is True
    assert e["cleared"] is True


def test_require_probe_exp2_refuses_in_order(R):
    c = R["probe_check"]
    assert "malformed probe scope" in c["malformed"]
    assert "code identity, recomputed now" in c["code"]
    assert "probe seed namespace" in c["namespace"]
    assert "throughput probe needs a terminal" in c["no_terminal"]
    assert "plan recomputed now differs" in c["plan_differs"]
    assert "blocks are not the recomputed plan's" in c["blocks_differ"]
    assert "no approval file" in c["no_approval"] and "X27-probe.json" in c["no_approval"]


def test_the_probe_scope_takes_x27s_approval_only(R):
    c = R["probe_check"]
    assert c["approved"] == "X27"
    assert c["driver_passes"] == {"item": "X27", "ceiling": R["constants"]["ceiling"],
                                  "approval": "Projects/AgenticCapital/experiment2/approvals/X27-probe.json"}
    assert "not X27" in c["pilot_item"]
    assert "another plan" in c["other_plan"]
    assert "spend_cap_usd" in c["over_ceiling"]
    assert "no @security row" in c["pilot_row"] and "X27" in c["pilot_row"]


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
    assert lp["tries"] == [4, 8] and lp["clean"] == [True, True]
    assert lp["scope_while_building"] is True and lp["scope_cleared"] is True


# Recorded on the base this branch sits on, before the probe scope (dev/main b0e024e5, after #512), with the code
# identity pinned: the probe scope must leave the pilot's and the confirmatory runner's plans unchanged apart from
# the code identity. CONF_SHAPE and CONF_PINNED re-recorded on #516 (the registration draft, a confirmatory gate source,
# names the probe's $570 ceiling); all three re-recorded on the PI's X29 adoption (the configuration, a gate source of
# both plans, sets llm.concurrency.x29_adopted; the registration is draft 5). CONF_SHAPE and CONF_PINNED re-recorded on
# E2-15 (the operator's pause): the confirmatory shape gains STOPPING_RULES['operator_pause'] and `pause`
# (llm.pause.exclude_from_drain_deadline, false by default); the pilot's plan is unchanged. Re-recorded again on the
# E2-15 review fixes: STOPPING_RULES['operator_pause'] now also states the reasons, pauses.jsonl, the pinned-endpoint
# check before a resume and "after at least its pause". All three re-recorded on the PI's E2-15 rulings (D5-04..D5-08,
# 28 Nov 2026), after the X10 battery (P-bc, P-d, P-a) was complete: PILOT_PINNED is a config-only move (the config, a
# gate source of the pilot's plan, gains llm.pause); CONF_SHAPE and CONF_PINNED move with the same config change, plus
# the shape's `pause` (the two new thresholds), STOPPING_RULES['operator_pause'] stating the rulings, and the
# registration draft's §9 (a confirmatory gate source). No X27 plan is involved. CONF_SHAPE and CONF_PINNED re-recorded
# on the methodology review of #544: STOPPING_RULES['operator_pause'] and the registration draft now define the split
# block, derive the drift flag from send times and pauses.jsonl, and count departures; PILOT_PINNED is unchanged.
# All three re-recorded at the battery freeze (E2-4, EP5, 28 Nov 2026; D5-11..D5-13): the configuration (a gate source
# of both plans) empties pending_decisions and fills the pins, script.python, the caps, the confirmatory level and the
# per-call bounds; the confirmatory shape also takes the caps and the registration draft (a confirmatory gate source).
# The X27 probe (plan 0d2082c1) and the X10 battery were complete before it. All three re-recorded again on the
# methodology review of #547: the configuration's concurrency note and the registration draft (§2, §7, §9, §12, §13).
# All three re-recorded at the counts (EP8, 30 Nov 2026; D5-17, D5-18): the configuration sets draft false, the drain
# limit 96 h, 12 blocks in flight and the pilot-derived medium bound. The X15 pilot (plan e118adf8) was complete first.
# All three re-recorded again for D5-19 (30 Nov 2026): the configuration gains llm.breach_policy (retry) and the
# driver's STOPPING_RULES gain 'breach_retry'.
# Re-recorded for the PI's D5-19 threshold (1 Dec 2026): llm.breach_policy halt_share and halt_min, and the rule text.
# PILOT_PINNED and CONF_PINNED re-recorded for v1.3.0 harness population (7 Dec 2026): experiment2_v0.json's
# `harness` block now carries the signed v1.3.0 tag/commit/wheel/python; CONF_SHAPE is unchanged.
PILOT_PINNED = "eaaa21ec5d9038803a723cbf9a95f63241ed30edfbf1706e57f96dfbc8486890"
# All three re-recorded for the final registration (EP6b, 1 Dec 2026): the registration (a confirmatory gate source),
# the configuration's version and settings note, and the driver's breach texts (STOPPING_RULES).
# CONF_SHAPE and CONF_PINNED re-recorded for the PI's timing correction (1 Dec 2026, #584): the registration (a
# confirmatory gate source) corrects §12 item 4's timing of D5-18 and adds a dated correction note; no setting, count
# or rule changes, and no approved plan pinned the old hash (before the PI's D26). PILOT_PINNED is unchanged.
CONF_SHAPE = "7d9d3432ef92c816cef7e5fbbc25bac6368c1e3dab892a2ebf440f1296188356"
CONF_PINNED = "f6daa56e540dcb3d5c1b90dabd0e5b67788cafbfd3f3b72dcc5bd4329cea0701"


def test_the_pilot_and_confirmatory_plans_are_unchanged_apart_from_the_code_identity(R):
    o = R["other_paths"]
    assert (o["pilot_pinned"], o["conf_shape"], o["conf_pinned"]) == (PILOT_PINNED, CONF_SHAPE, CONF_PINNED)
    assert o["pilot_gate_keys"] == ["pilot_reserve", "pilot_ledger", "the pilot's approved cap"]
