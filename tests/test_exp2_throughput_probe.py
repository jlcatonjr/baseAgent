"""X27's throughput probe (EP4), offline: the rules (clean, repeat, level, bound), retries by cause, the in-flight
profile and the distributions on synthetic journals (a fake clock), and, in a child process (importing the driver binds
the production layer), the plan, the stepping with its repeat, the wave, a stopped run, the served-provider halt,
resume, the probe scope and the --live refusals through the real driver with scripted backends. No model call, no
network, no key."""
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


def stage(n_ok, n_retried, cause="provider", outcomes=None, secs=1.0):
    calls = [[(secs, "ok", 0)] for _ in range(n_ok - n_retried)] + \
            [[(secs, cause, 0), (secs, "ok", 2.0)] for _ in range(n_retried)]
    out = outcomes if outcomes is not None else {0: {"outcome": "finished"}}
    return TP.analyze(8, [(0, "LC-0", journal(calls))], out, {"LC-0": "none"})


def test_clean_is_fewer_than_one_percent_provider_retries():
    exactly = stage(99, 1)                                          # 100 attempts, 1 provider retry: exactly 1%
    assert (exactly["attempts"], exactly["retries_by_cause"]["provider"]) == (100, 1) and exactly["clean"] is False
    assert stage(200, 1)["clean"] is True                             # 0.5%
    assert stage(99, 1, cause="429")["clean"] is False                # a 429 is a provider retry
    other = stage(99, 5, cause="other")                               # 5% retried, none provider-caused
    assert other["retries_by_cause"]["other"] == 5 and other["clean"] is True


def test_a_stopped_or_halted_or_unfinished_run_is_never_clean():
    st = stage(500, 0, outcomes={0: {"outcome": "finished"}, 1: {"outcome": "stopped-provider", "cause": "x"}})
    st.update(runs_planned=2)
    assert st["runs_stopped_provider"] == 1 and TP.is_clean(st) is False
    assert st["stops"] == [{"run": 1, "outcome": "stopped-provider", "cause": "x"}]
    ok = dict(st, runs_stopped_provider=0, runs_finished=2)
    assert TP.is_clean(ok) is True
    # the rule's own clause: a provider stop is unclean even when every run was counted finished (e.g. resumed)
    assert TP.is_clean(dict(ok, runs_stopped_provider=1)) is False
    assert TP.is_clean(dict(ok, runs_halted=1)) is False
    assert TP.is_clean(dict(ok, runs_finished=1)) is False
    assert TP.is_clean(dict(ok, attempts=0)) is False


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
    st = TP.analyze(8, [(0, "LC-0-M", recs)], {0: {"outcome": "finished"}}, {"LC-0-M": "medium"})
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


def test_the_repeat_rule():
    stages = [8, 16, 24]
    assert TP.next_try([], stages) == (8, 1)
    r = [rec(8, 1, True)]
    assert TP.next_try(r, stages) == (16, 1)
    r.append(rec(16, 1, False))
    assert TP.next_try(r, stages) == (16, 2)                           # the first unclean stage is repeated once
    r.append(rec(16, 2, True))
    assert TP.next_try(r, stages) == (24, 1) and TP.highest_clean(r, stages) == 16
    r.append(rec(24, 1, False))
    assert TP.next_try(r, stages) is None                              # no second repeat
    assert TP.highest_clean(r, stages) == 16
    bad = [rec(8, 1, True), rec(16, 1, False), rec(16, 2, False)]
    assert TP.next_try(bad, stages) is None and TP.highest_clean(bad, stages) == 8
    assert TP.highest_clean([rec(8, 1, False), rec(8, 2, False)], stages) is None
    assert TP.highest_clean([rec(8, 1, False), rec(8, 2, True), rec(16, 1, True), rec(24, 1, True)], stages) == 24
    assert TP.next_try([rec(8, 1, True), rec(16, 1, True), rec(24, 1, True)], stages) is None


def test_the_bound_is_the_maximum_over_clean_tries_at_or_below_the_level_and_the_wave():
    r = [rec(8, 1, True, 3.0, 50), rec(16, 1, False, 99.0), rec(16, 2, True, 7.0, 60), rec(24, 1, True, 50.0)]
    wave = {"seconds_per_call": {"none": {"n": 500, "max": 6.0}}}
    b = TP.propose_bounds(r, 16, wave)["none"]
    assert (b["steps_max"], b["steps_n"], b["steps_at"]) == (7.0, 110, {"workers": 16, "attempt": 2})
    assert (b["wave_max"], b["wave_n"], b["proposed"]) == (6.0, 500, 7.0)
    assert TP.propose_bounds(r, 16, {"seconds_per_call": {"none": {"n": 5, "max": 8.5}}})["none"]["proposed"] == 8.5
    assert TP.propose_bounds(r, None, None) == {}


def test_the_wave_level_may_be_lowered_never_raised():
    assert TP.wave_level({"validation": {"level": "auto"}}, 24) == 24
    assert TP.wave_level({"validation": {"level": 16}}, 24) == 16
    with pytest.raises(SystemExit, match="never raised"):
        TP.wave_level({"validation": {"level": 32}}, 24)
    assert TP.wave_level({"validation": {"level": 16}}, None) is None


# ---------------------------------------------------------------------------------------------- through the driver
@pytest.fixture(scope="module")
def R():
    p = subprocess.run([sys.executable, str(ROOT / "tests/exp2_probe_child.py"), str(ROOT)], capture_output=True,
                       text=True, cwd=ROOT, timeout=1800, stdin=subprocess.DEVNULL)
    assert p.returncode == 0, p.stderr[-3000:]
    return json.loads(p.stdout.strip().splitlines()[-1])


def test_the_default_plan(R):
    p = R["plan"]
    assert p["stages"] == [8, 16, 24, 32, 48] and p["runs"] == [16, 32, 48, 64, 96]   # 2 x workers, refilled
    assert p["bif"] == [1, 2, 2, 3, 4]
    assert len(p["cells"]) == 12 and p["triples"] == [["medium", "none", "none"]] * 4  # 2 off to 1 medium, as a block
    assert p["wave"] == {"level": "auto", "priced_level": 48, "periods": 5, "calls_per_run": 3000}
    assert p["wave_runs"] == 48 and p["wave_blocks"] == [1001, 1048]
    assert 0 < p["worst"] <= p["ceiling"] == p["plan_ceiling"] and all(x > 0 for x in p["parts"])
    assert p["seeds_disjoint"] is True
    assert p["lowered_same_steps"] and p["lowered_other_plan"] and p["lowered_cheaper"]
    assert "from 1 to 48" in p["over_max_workers"] and "from 1 to 48" in p["level_over_max"]
    assert "rising" in p["falling"] and "LX-9" in p["unknown_cell"]
    assert "_paid_pilot.py" in p["gate_sources"] and "config" in p["gate_sources"]
    assert p["probe_sha256"] == hashlib.sha256((ROOT / "experiments/exp2/throughput_probe.py").read_bytes()).hexdigest()
    assert p["args"]["level"] == "auto"


def test_stepping_repeats_the_first_unclean_stage_once_then_runs_the_wave(R):
    s = R["stepping"]
    assert s["tries"] == [[1, 1, True], [2, 1, False], [2, 2, True], [3, 1, False]]
    assert s["level"] == 2 and s["wave_level"] == 2
    assert s["wave_runs"] == s["wave_finished"] == 2 and s["wave_periods"] == ["0", "1", "2", "3", "4"]
    assert s["wave_tokens_periods"] == ["0", "1", "2", "3", "4"]
    c = s["stage2_try1"]
    assert c["provider"] > 0.01 * s["stage2_try1_attempts"] and c["provider"] == c["retries"] and c["other"] == 0
    assert s["stage1_runs"] == 2 and s["stage3_runs"] == 6                # 2 x workers
    f = s["stage3_inflight"]                                           # calls: the scripted backend answers in 1 ms
    assert 1 < f["peak"] <= 3 and f["mean"] > 0 and 0 <= f["share_at_hold"] <= 1
    g = s["stage3_runs_inflight"]                                      # runs: the pool holds 3 until the drain
    assert g["peak"] == 3 and g["mean"] > 2 and g["share_at_hold"] > 0.5
    assert s["stage3_window"] == [True, True]
    for setting in ("none", "medium"):
        b = s["bounds"][setting]
        assert b["steps_n"] > 0 and b["wave_n"] > 0
        assert b["proposed"] == max(b["steps_max"], b["wave_max"])
        assert b["steps_at"]["workers"] <= 2
    assert s["reserved_every_request"] is True and s["ledger_dir"] == "exp2-probe"
    assert s["waits"] > 0
    assert s["rerun_asks"] == 0 and s["rerun_same_level"] is True
    assert s["lowered"] == [1, 1]                                      # the stepping reused; the wave at 1
    assert "never raised" in s["raised"]


def test_a_run_stopped_by_the_provider_makes_its_stage_unclean_on_both_tries(R):
    s = R["stopped_run"]
    assert s["tries"] == [[1, 1, True], [2, 1, False], [2, 2, False]] and s["level"] == 1
    assert s["stopped"] == [0, 4, 4] and set(s["causes"]) == {"stopped-provider"} and not s["halted"]


def test_another_served_provider_halts_the_probe(R):
    s = R["served"]
    assert "served by 'Azure'" in s["halted"] and s["tries"] == [1, 2] and s["level"] is None and s["wave"] is None
    assert s["halt_record"] is True and s["halt_file"] is True and "not resumed" in s["rerun"]


def test_resume_skips_the_calls_already_recorded(R):
    r = R["resume"]
    assert r["first"] == "crash" and r["no_halt_file"] is True
    assert r["asked_second"] == r["new_successes"]                     # no recorded call asked again
    assert r["resumed_runs"] >= 1 and r["tries"] == [[1, True], [2, True]] and r["wave"] == 1


def test_live_refuses_without_a_terminal_and_without_the_approval(R):
    g = R["live_gates"]
    assert "--live needs a terminal" in g["non_terminal"]              # the runner's own check, before the scope's
    assert "throughput probe needs a terminal" in g["scope_terminal"]  # require_probe_exp2's, stdin not a terminal
    assert g["dry_run"] == 0
    assert "no approval file" in R["probe_check"]["via_main"] and "X27-probe.json" in R["probe_check"]["via_main"]


# ---------------------------------------------------------------------------------------------- the probe scope
# Recorded at origin/dev/main 9213f7c8 before the probe scope, with the code identity pinned: the probe scope must
# leave the pilot's and the confirmatory runner's plans unchanged apart from the code identity.
PILOT_PINNED = "a3575d81b1fb3f25c990fdf865906a2895620f204c32f25f0a58c69dab128699"
CONF_SHAPE = "00e74af646bb91fd0dadf794b9f7fb5249159750d29e6fc813fd53bfcb9281c6"
CONF_PINNED = "9dae06f3b19d1507e7415354a8f54ce9f0ef169210db91de356a9d8930164e69"


def test_the_probe_constants(R):
    c = R["constants"]
    assert (c["item"], c["approval"]) == ("X27", "Projects/AgenticCapital/experiment2/approvals/X27-probe.json")
    assert c["namespaces"] == ["confirmatory", "pilot", "probe"]
    assert c["plan_blocks"] == [1, 2, 3, 4, 1001] and c["seeds_probe"] is True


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
    assert lp["tries"] == [1, 2] and lp["clean"] == [True, True] and lp["wave_level"] == 1
    assert lp["scope_while_building"] is True and lp["scope_cleared"] is True


def test_the_pilot_and_confirmatory_plans_are_unchanged_apart_from_the_code_identity(R):
    o = R["other_paths"]
    assert (o["pilot_pinned"], o["conf_shape"], o["conf_pinned"]) == (PILOT_PINNED, CONF_SHAPE, CONF_PINNED)
    assert o["pilot_gate_keys"] == ["pilot_reserve", "pilot_ledger", "the pilot's approved cap"]
