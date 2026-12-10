"""The confirmatory runner and the per-cell machinery (E2-12, E2-5; @security e2-12-confirmatory-runner-design-2026-11-23,
CONDITIONAL PASS, conditions 1-11; @abm-methodology-expert B1-B2, M3, m2; @adversarial A1-A6), offline: scripted
backends, temporary ledgers and journals, a temporary git origin, no key, no network. The driver binds the production
layer, so the checks run in a child process (tests/exp2_confirmatory_child.py), with stdin not a terminal."""
import json
import os
import pathlib
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]


def _child(**extra):
    env = dict(os.environ, EXP2_FRAMEWORK="checkout", **extra)
    p = subprocess.run([sys.executable, str(ROOT / "tests/exp2_confirmatory_child.py"), str(ROOT)],
                       capture_output=True, text=True, cwd=ROOT, timeout=1800, stdin=subprocess.DEVNULL, env=env)
    assert p.returncode == 0, p.stderr[-3000:]
    out = json.loads(p.stdout.strip().splitlines()[-1])
    errors = {k: v for k, v in out.items() if isinstance(v, str) and v.startswith("ERROR")}
    assert not errors, errors
    return out


@pytest.fixture(scope="module")
def B():
    """D5-19's checks, in a child of their own."""
    return _child(EXP2_CONF_CHILD_ONLY="breach_retry")


@pytest.fixture(scope="module")
def R():
    env = dict(os.environ, EXP2_FRAMEWORK="checkout", EXP2_CONF_CHILD_SKIP="breach_retry")
    p = subprocess.run([sys.executable, str(ROOT / "tests/exp2_confirmatory_child.py"), str(ROOT)],
                       capture_output=True, text=True, cwd=ROOT, timeout=1800, stdin=subprocess.DEVNULL, env=env)
    assert p.returncode == 0, p.stderr[-3000:]
    out = json.loads(p.stdout.strip().splitlines()[-1])
    errors = {k: v for k, v in out.items() if isinstance(v, str) and v.startswith("ERROR")}
    assert not errors, errors
    return out


def test_two_hashes_shape_for_f_and_plan_for_b10(R):
    """@adversarial A1: B10 fills the harness block, which moves plan_sha256 and never shape_sha256."""
    p = R["plan"]
    assert p["harness_moves_plan_not_shape"] is True and p["reproducible"] is True
    assert p["binding_keys"] == ["code_sha256", "commit", "config_sha256", "shape_sha256", "spend_cap_usd_per_run",
                                 "wheel_sha256"]
    for k in ("setting_moves_shape", "blocks_move_shape", "gate_source_moves_shape"):
        assert p[k] is True, k


def test_the_plan_records_what_a_replication_needs(R):
    """@abm-methodology-expert M3."""
    p = R["plan"]
    assert p["shape_keys"] == ["families", "gate_sources", "periods", "retries", "rule_arms", "schedules",
                               "stopping_rules", "trader_budget", "world"]
    assert p["gate_sources"] == ["openrouter.py", "registration_spec", "snapshot", "spend.py"]


def test_a_plan_is_ready_only_with_caps_that_cover_each_setting(R):
    """@abm-methodology-expert B2: a per-setting cap at least its worst-case run and within the approval's."""
    p = R["plan"]
    assert p["draft_not_ready"] is True and p["approval_cap_unset"] is True
    # the counts (D5-17, D5-18): the configuration's own plan is ready, its drain at 48/12 within the 96 h limit
    assert p["frozen_ready"] is True and 88.4 < p["frozen_drain_hours"] < 88.5
    assert "below its worst-case run" in p["cap_below_worst_run"][0]
    assert "above spend_cap_usd_per_run" in p["cap_above_approval"][0]
    assert p["ready"] is True and p["plan_total"] is True


def test_a_rederived_bound_past_the_drains_limit_refuses_the_frozen_plan(R):
    """The methodology review of #547, finding 4 (the PI accepted the rule, D5-18): if a re-derived bound pushes the
    worst-case drain past drain_deadline_hours at B = 12, the confirmatory plan is refused until B drops to the largest
    value whose drain fits (here medium at 44 s: 101.2 h at B = 12, 95.9 h at B = 11, within 96 h)."""
    p = R["plan"]
    ready, hours, why = p["rederived_over"]
    assert ready is False and hours == 101.2 and "the drain's time limit 96 h is shorter than its worst case 101.2 h" in why[0]
    assert p["rederived_b11"] == [True, 95.9]                         # JSON: a list


def test_cells_settings_profiles_and_families(R):
    c = R["cells"]
    assert c["none_profile_byte_identical"] is True               # X23 @security condition 7
    assert c["low_profile"] is True and c["pilot_settings_from_config"] is True
    assert "unknown cell 'LX-9'" in c["unknown_cell"] and "not a row of the settings table" in c["unknown_setting"]
    assert c["no_key_profile_has_no_reasoning"] is True            # X23 @security finding 5
    assert "may not use the no-key setting" in c["registered_cell_refuses_no_key"]
    assert c["families"] == ["diagnostic (X7)", "diagnostic (X8)", "primary", "secondary (X16, X23)"]
    assert c["secondary_arms"] == ["LC-0-M", "LC-R-M", "LU-0-M", "LU-R-M", "obedient:LC-0-M", "obedient:LC-R-M",
                                   "obedient:LU-0-M", "obedient:LU-R-M", "placebo:LC-0-M", "placebo:LC-R-M",
                                   "placebo:LU-0-M", "placebo:LU-R-M"]


def test_a_secondary_failure_never_removes_a_primary_block(R):
    """@abm-methodology-expert B1, @adversarial A2: completeness per family."""
    c = R["cells"]
    assert c["primary_excludes_secondary"] is True
    assert c["primary_complete_despite_secondary"] is True and c["secondary_incomplete"] is True
    assert c["all_incomplete"] is True


def test_the_ledger_gate_reserves_per_cell_arms_one_permit_and_stops(R):
    g = R["gate"]
    assert g["reserved"] and g["keys"] and g["low_reserves_more"]
    assert "no reservation armed" in g["second_consume"]           # @security condition 3: one permit
    assert "only a ready plan" in g["not_ready_refused"]
    assert g["cost_above_reservation"].startswith("Halted: cost-above-reservation")   # condition 4
    assert g["cap_returns_none"] is True and g["after_cap_no_call"].startswith("Halted: the runner is stopped: cap")
    assert g["served_other"].startswith("Halted: served") and "'Azure'" in g["served_other"]


def test_the_approval_must_name_the_plan_and_its_security_row(R):
    """@security conditions 1 and 8."""
    v = R["verify"]
    assert v["ok"] is True and v["row_checked"] is True
    assert "does not name this plan's plan_sha256" in v["no_plan_sha"]
    assert "does not name this plan's plan_sha256" in v["other_plan"]
    assert "names no security_row" in v["no_row"]
    assert "recomputed now differs" in v["scope_differs"]
    assert "the plan is not ready" in v["not_ready"]
    assert "malformed confirmatory scope" in v["malformed"]
    assert any(k in v["draft"] for k in ("paid runs need the interpreter", "no approval artifact",
                                         "does not match", "origin/main", "a checkout is refused"))
    assert "needs a terminal" in v["no_terminal"]


def test_the_security_row_rule_on_origin_main(R):
    s = R["security_row"]
    assert s["pass"] == "no refusal" and s["conditional_verified"] == "no refusal"
    assert "no @security row 'T9'" in s["wrong_row"]
    assert "no @security row 'T1'" in s["conditional_unverified"]
    assert "a HALT on EXP2" in s["halt"]
    assert "a HALT on EXP2" in s["halt_by_name_any_case"] and "a HALT on EXP2" in s["halt_by_plan_sha"]
    assert "no @security row" in s["item_exact"]                  # EXP20 is not EXP2


def test_confirmatory_run_end_to_end(R):
    r = R["run"]
    assert r["scope_cleared"] is True and r["summary_saved"] is True and r["ledger_rows"] is True
    assert r["complete"] == {"diagnostic (X7)": [1], "diagnostic (X8)": [1], "primary": [1],
                             "secondary (X16, X23)": [1]}
    assert r["skips_existing"] is True                            # every block's folder is written once
    assert r["key_never_written"] is True                         # @security condition 10
    assert r["breach_stopped"].startswith("a second breach")      # D3: the first drained, the second full-stopped
    assert r["breaches"] == 2 and r["halt_records"] == 2 and r["block2_status"] == "abandoned"
    assert "the ledger" in r["missing_ledger"] and "is missing" in r["missing_ledger"]   # condition 4


def test_a_cut_off_low_reply_is_unusable(R):
    """@abm-methodology-expert m2."""
    assert R["cutoff"]["usable"] == 0 and R["cutoff"]["unusable"] > 0


def test_the_armed_transport(R):
    t = R["transport"]
    assert "no reservation armed" in t["unarmed"] and t["wrapped"] is True and t["still_production"] is True
    assert "arms only the real transport" in t["scripted_permit"]


def test_the_entry_point_reads_no_key_on_a_dry_run_and_refuses_live_without_a_terminal(R):
    c = R["cli"]
    assert c["dry_rc"] == 0 and c["dry_prints"] is True
    assert "needs a terminal" in c["no_terminal"] and c["gate_not_called"] is True


def test_a_resume_without_a_gate_is_refused(R):
    """@security, e2-12 code review, mitigation 3."""
    r = R["resume"]
    assert "behind a ledger gate" in r["in_scope_no_gate"]
    assert "only through pilot_run" in r["out_of_scope"]


def test_a_breach_drains_no_new_block_opens_and_the_open_blocks_finish(R):
    """X19 as amended (the PI, 24 Nov), X26; @security D1-D2: concurrent, 4 workers and 2 blocks in flight."""
    d = R["drain"]
    assert d["breaches"] == 1 and d["state"] == "halted" and d["stopped"].startswith("drained after reasoning breach")
    assert d["block6_folder"] is False and "6" not in d["statuses"]            # no block opens while draining
    assert set(d["statuses"].values()) == {"closed"}                         # the open blocks finished
    breached = [f for f, blocks in d["complete"].items() if len(blocks) == 1]
    assert len(breached) == 1                                                # only the breached cell's family lost a block
    assert all(len(blocks) == 2 for f, blocks in d["complete"].items() if f not in breached)


def test_concurrent_runs_are_the_sequential_runs(R):
    c = R["concurrency"]
    assert c["same_runs"] is True and c["same_schedules"] is True and c["same_status"] is True


def test_the_verdict_is_per_thread_and_fails_closed(R):
    c = R["concurrency"]
    assert c["verdicts"] == {"LC-0": True, "LC-0-M": False} and c["unset_fails_closed"] is True


def test_the_gate_state_machine(R):
    """@security D2, D5, S2: no block opens while draining; a breached run is refused, its peers proceed; the drain's
    deadline and a cap hit during a drain are full stops."""
    c = R["concurrency"]
    assert c["no_block_while_draining"] is True and c["peer_proceeds"] is True
    assert c["breached_run_refused"].startswith("ReasoningBreach")
    assert c["deadline_full_stop"].startswith("Halted") and c["deadline_state"] == "halted"
    assert c["cap_during_drain"] is True


def test_concurrency_bounds_and_the_backoff(R):
    """@security S7, S8: bounds refused; the backoff waits before a retry of a transport failure, caps Retry-After,
    ignores malformed settings, never waits after a breach, and does nothing without llm.retry_backoff."""
    c = R["concurrency"]
    assert "from 1 to 48" in c["bounds"] and "from 1 to 4" in c["bounds"]
    assert c["delays"] == [2.0, 4.0, 8.0] and c["no_wait_for_breach"] == 0.0
    assert c["retry_after_capped"] == 120.0 and c["malformed"] == 0.0
    assert c["waits_with"] == [2.0] and c["waits_without"] == []


def test_a_stopped_runner_restarts_only_after_a_recorded_ruling(R):
    """@security (1): the hashed rule says the runner halts until the PI rules."""
    d = R["drain"]
    assert "a previous invocation stopped" in d["restart_refused"] and "resume_after_stop" in d["restart_refused"]
    assert d["resumed_after_ruling"] is True


def test_stops_escapes_lost_runs_and_the_pilot(R):
    """@security (2), (5), D4."""
    s = R["stops"]
    assert s["escaped"] == "raised" and s["escape_state"] == "halted"
    assert s["escape_final"].startswith("the scheduler stopped: SystemExit")
    assert s["lost_cause"] == ["_ProviderStop"] and (s["lost_status"] == {"10": "closed"} or s["lost_status"] == {10: "closed"})
    assert s["pilot_breach"].startswith("ReasoningBreach") and s["pilot_state"] == "halted"


def test_the_drains_limit_covers_its_worst_case(R):
    """The PI (24 Nov, evening): the drain's time limit is long enough for the open blocks to finish at the worst case."""
    p = R["plan"]
    assert abs(p["drain_hours"] - (40.0 + 50 / 60)) < 1e-9          # the PI's review (1): plus the longest run
    assert "shorter than its worst case 40.8 h" in p["drain_too_short"][0]
    assert "seconds_per_call_bound is not set" in p["bound_unset"][0]


# ---------------------------------------------------------------- the PI's review of X19 (24 Nov 2026)
def test_review_1_the_drains_bound_covers_list_scheduling(R):
    """Eight equal one-hour runs on three workers take three hours; the bound is total/W + the longest."""
    r = R["review"]
    assert r["drain_8_on_3"] >= 3.0 and abs(r["drain_8_on_3"] - (8 / 3 + 1)) < 1e-9
    assert r["drain_1_on_1"] == 2.0


def test_review_2_a_real_run_passing_the_drains_limit_is_a_full_stop(R):
    """The limit fires while calls are out (each takes 0.6 s; the limit is 0.3 s): every open block is abandoned."""
    r = R["review"]
    assert r["deadline_final"] == "the drain passed its deadline"
    assert set(r["deadline_status"].values()) == {"abandoned"} and set(r["deadline_status"]) == {"21", "22"}
    assert r["deadline_block23"] is False
    assert r["stopped_at_the_limit"] is True


def test_review_3_the_pilot_cost_stop_estimate_and_restart(R):
    r = R["review"]
    assert r["pilot_cost_stop"].startswith("Halted") and "above its reservation" in r["pilot_cost_stop"]
    assert r["pilot_cost_state"] == "halted"
    assert r["pilot_status"] == {"31": "abandoned"}                    # block 32 never opened
    assert r["pilot_runs_counted"] == 0 and r["pilot_abandoned_runs"] >= 1
    assert "a previous invocation stopped" in r["pilot_restart"] and "resume_after_stop" in r["pilot_restart"]
    assert r["pilot_resumed_skips"] == [31]
    assert sum(sum(k.values()) for k in r["pilot_halts_by_cell"].values()) == 1
    assert r["pilot_summaries"] == 2
    assert r["pilot_resumed_closed"] == {"32": "closed"} and all(v == 1 for v in r["pilot_resumed_runs"].values())
    assert r["pilot_estimate_kept"] is True
    assert "a code fault" in r["fault_raised"] and r["fault_summary"] is True
    assert "a previous invocation stopped" in r["fault_restart"]


def test_review_security_1_a_corrupt_journal_never_loses_the_summary(R):
    r = R["review"]
    assert isinstance(r["corrupt_halts"], dict) and r["corrupt_halts"].get("None") == {"unreadable": 2}
    assert r["corrupt_runs"] == {"None": 1, "LU-0": 1}


def test_review_the_deadline_needs_work_in_flight(R):
    r = R["review"]
    assert r["idle_past_limit"] == "draining" and r["idle_final"].startswith("drained after")
    assert r["waiting_past_limit"] == "the drain passed its deadline"
    assert r["run_ended_past_limit"] == [True, "the drain passed its deadline"]


def test_review_4_breaches_by_cell_over_every_invocation(R):
    d = R["drain"]
    # one breach in each invocation (the resumed one breaches again, in block 6): both counted, by cell
    assert sum(v.get("reasoning-breach", 0) for v in d["halts_by_cell"].values()) == 2
    assert d["summaries"] == 2
    assert sum(d["runs_by_cell"].values()) >= 3 * 12 - 12 and set(d["runs_by_cell"]) >= {"LU-R", "LU-0"}
    r = R["review"]
    assert r["resume_breach"].startswith("ReasoningBreach") and r["resume_breaches"] == 1
    assert r["resume_state"] == "draining"


def test_review_5_a_block_ended_before_the_stop_is_closed(R):
    assert R["review"]["timing_status"] == {"41": "closed", "42": "abandoned"}


def test_review_6_comparison_blocks_are_complete_in_every_family(R):
    d = R["drain"]
    assert d["comparison_is_pairwise"] is True and "primary | secondary (X16, X23)" in d["comparison_blocks"]


def test_review_a_block_complete_for_one_family_at_a_full_stop_counts_for_none(R):
    r = R["review"]
    assert r["fam_primary_finished"] is True
    assert r["fam_medium_unfinished"] is True
    assert r["fam_status"] == {"51": "abandoned"}
    assert all(v == [] for v in r["fam_complete"].values())


def test_review_cost_and_provider_stops_with_runs_side_by_side(R):
    r = R["review"]
    for name, cause in (("cost", "cost-above-reservation"), ("served", "served")):
        assert cause in r[f"{name}_final"], r[f"{name}_final"]
        assert set(r[f"{name}_status"].values()) == {"abandoned"}, r[f"{name}_status"]
        assert r[f"{name}_block63"] is False


# ---------------------------------------------------------------- E2-14 (the PI's D3-07, D3-09; X29, X31)
def test_e2_14_three_resumes_each_after_its_pause(R):
    e = R["e2_14"]
    assert list(e["bound"]) == [48, 12] and e["retries"] == [3, 3] and e["pauses"] == [120.0, 600.0, 1800.0]
    assert e["lost_why"] == ["_ProviderStop: the provider stopped it (3 resumes)"]
    assert e["slept"] == {"120.0": 12, "600.0": 12, "1800.0": 12}            # every LLM run of the block, three pauses each
    assert e["resumed_ok"] is True and e["resumed_slept"] == [120.0]


def test_e2_14_a_pause_ends_when_the_runner_stops(R):
    e = R["e2_14"]
    assert e["pause_cut_short_s"] < 15                                # not three 30-second pauses
    assert e["pause_stop_status"] == {"93": "abandoned"}


def test_e2_14_the_drains_bound_counts_the_pauses(R):
    assert abs(R["e2_14"]["drain_with_pauses"] - 2 * (3600 + 2520) / 3600) < 1e-9


def test_e2_14_a_fault_stops_every_block_in_flight(R):
    """D3-09: registered beside the X19 quote: a fault is a full stop, and every block in flight counts for no family."""
    e = R["e2_14"]
    assert e["fault"] == "a code fault" and e["fault_final"].startswith("error in")
    assert e["fault_status"] == {"94": "abandoned", "95": "abandoned"}
    assert all(v == [] for v in e["fault_complete"].values())


def test_e2_14_the_pilots_parallel_sets(R):
    """X29 (adopted by the PI, 25 Nov 2026): interleaved sets, one Budget and cap. With x29_adopted false every stop
    stops every set (@security 3, @agent-computation-expert); adopted, a reasoning breach stops its own set only, and
    every other full stop stops both. Both modes are tested."""
    e = R["e2_14"]
    assert e["set_blocks"] == [[101, 103], [102, 104]]
    assert "sets must be an integer from 1 to the number of blocks" in e["sets_refused"]
    assert e["sets_states_False"] == ["halted", "halted"] and e["sets_final2_False"].startswith("another set stopped")
    assert e["sets_status_False"]["101"] == "abandoned" and e["sets_status_False"]["103"] == "abandoned"
    assert e["sets_status_True"] == {"101": "abandoned", "103": "abandoned", "102": "closed", "104": "closed"}
    assert e["sets_stopped_True"] == [True, False] and e["sets_states_True"] == ["halted", "running"]
    assert e["sets_one_budget_False"] is True and e["sets_one_budget_True"] is True
    assert e["sets_no_secret_False"] is True and e["sets_no_secret_True"] is True
    assert "workers must be an integer from 1 to 48" in e["sets_over_bound"]
    assert "the pilot runs at the frozen level: workers x sets must be 16, not 8" in e["level_refused"]


def test_e2_14_one_cap_over_the_sets(R):
    e = R["e2_14"]
    assert e["cap_capped"] is True and e["cap_states"] == ["halted", "halted"]
    assert e["cap_committed"] <= 0.001 + 1e-12


def test_e2_14_an_interrupt_stops_every_set(R):
    """@security (1): Ctrl-C stops every set before the set pool joins; at most the calls already out complete."""
    e = R["e2_14"]
    assert e["interrupt"] == "raised" and e["interrupt_stopped"].startswith("the pilot stopped: KeyboardInterrupt")
    assert e["interrupt_extra_reserves"] <= 16                       # the two sets' workers, at most one call each
    assert e["interrupt_no_secret"] is True


def test_d5_19_a_breach_under_retry_is_a_counted_failed_attempt_not_a_stop(B):
    """D5-19 (the operator, pending the PI): under llm.breach_policy 'retry' a reasoning-off reply that carries reasoning
    is counted and retried; the runner neither drains nor halts, and every block closes."""
    b = B["breach_retry"]
    o = b["once"]
    assert o["mode"] == "retry" and o["breaches"] == [] and o["state"] == "running" and o["stopped"] == ""
    assert o["statuses"] == ["closed"] and o["block6"] is True and o["halts"] == {}
    assert sum(o["retried"].values()) == 1


def test_d5_19_retries_that_run_out_take_the_provider_stop_path(B):
    """Every reply breaches: each reasoning-off run makes 3 attempts per decision over its first and 3 resumed sessions
    (12 breach receipts), is lost, and its block leaves the families that need it; the runner does not halt."""
    a = B["breach_retry"]["always"]
    off = ["LC-0", "LC-N", "LC-R", "LC-V", "LU-0", "LU-N", "LU-R", "LU-V"]
    assert a["breaches"] == [] and a["state"] == "running" and a["stopped"] == ""
    assert a["retried"] == {c: 12 for c in off} and a["failures"] == [f"7/{c}" for c in off]
    assert a["complete"]["primary"] == [] and a["complete"]["secondary (X16, X23)"] == [7]
    assert "must be one of ('stop', 'retry')" in B["breach_retry"]["unknown_mode"]
    assert "halt_share must be a share" in B["breach_retry"]["no_threshold"]
    assert "halt_min must be a whole number" in B["breach_retry"]["bad_min"]


def test_d5_19_the_pis_threshold_stops_and_drains_a_cell_past_0_1_percent(B):
    """The PI (D5-19, 1 Dec 2026): once a cell's breaches reach 3 and exceed 0.1% of its calls, the run stops as X19 and
    X26 have it: the runner drains (no new block opens) and halts until the PI rules."""
    t = B["breach_retry"]["threshold"]
    assert t["breaches"] >= 1 and t["state"] == "halted" and t["block9"] is False
    assert "reach 3 and exceed 0.10% (D5-19)" in t["first"] and t["stopped"].startswith(("drained after", "a second breach"))


def test_d5_19_retry_never_reopens_a_halted_run_and_governs_the_confirmatory_runner_only(B):
    """@security (30 Nov 2026), conditions (b) and (c)."""
    b = B["breach_retry"]
    assert b["halted_refused"] and "a stopped run is not resumed" in b["halted_refused"]
    assert b["retried_receipt_resumes"] is True
    assert b["pilot_gate_mode"] == ["stop", "retry"]                 # JSON: a list
