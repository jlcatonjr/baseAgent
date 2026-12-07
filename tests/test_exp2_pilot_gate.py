"""The planning pilot's gate (X15; @security exp2-planning-pilot-gate-2026-11-20, CONDITIONAL PASS, C1-C8), offline:
scripted backends, a temporary ledger, no key, no network. The driver binds the production layer, so the checks run in
a child process (tests/exp2_pilot_child.py), with stdin not a terminal, and are asserted here."""
import json
import pathlib
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
REQUIRE_PAID_EXP2_SHA = "f85000a8472e2f893dd64466030499c9c89dd914c6545817630d517ab2fe2fc9"   # dev/main, 2026-11-20


@pytest.fixture(scope="module")
def R():
    p = subprocess.run([sys.executable, str(ROOT / "tests/exp2_pilot_child.py"), str(ROOT)], capture_output=True,
                       text=True, cwd=ROOT, timeout=1800, stdin=subprocess.DEVNULL)
    assert p.returncode == 0, p.stderr[-3000:]
    return json.loads(p.stdout.strip().splitlines()[-1])


def test_c1_the_scope_selects_the_check_and_the_confirmatory_gate_is_unchanged(R):
    d = R["dispatch"]
    assert d["order"] == ["pilot", "confirmatory"]             # each scope selects its own check (E2-12)
    assert "no scope is set" in d["outside_scopes"]            # @security E2-12 condition 1: no scope, no client
    assert d["paid_source_sha"] == REQUIRE_PAID_EXP2_SHA       # require_paid_exp2 is not edited
    # C8: the confirmatory gate still refuses in a checkout/CI environment once v1.3.0 harness is populated
    assert any(k in d["confirmatory_refuses_draft"] for k in ("paid runs need the interpreter", "no approval artifact",
                                                              "does not match", "origin/main", "a checkout is refused"))


def test_c3_c4_the_pilot_check_refuses_in_order(R):
    c = R["pilot_check"]
    assert "malformed pilot scope" in c["malformed"]
    assert "code identity, recomputed now" in c["code"]
    assert "pilot seed namespace" in c["namespace"]
    assert "needs a terminal" in c["no_terminal"]
    assert "plan recomputed now differs" in c["plan_differs"]
    assert "no approval file" in c["no_approval"] and "X15-planning-pilot.json" in c["no_approval"]


def test_the_plan_covers_the_files_that_enforce_the_gate(R):
    """@security's mitigation 1: _paid_pilot.py, K2's formula and the price snapshot are in the plan's hash."""
    c = R["pilot_check"]
    assert c["gate_sources_recorded"] == ["_cause.py", "_live_spend.py", "_paid_pilot.py", "config", "k2_preflight.py",
                                            "openrouter.py", "snapshot", "spend.py"]
    assert c["gate_file_changed_hash"] is True and "plan recomputed now differs" in c["gate_file_changed"]


def test_c7_only_planned_pilot_blocks_on_their_pilot_seeds(R):
    s = R["seeds"]
    assert s["planned_block_ok"] == "no refusal"
    for k in ("unplanned_block", "wrong_seed", "confirmatory_label"):
        assert "only its planned blocks" in s[k], k
    assert "only through pilot_run" in s["pilot_label_production_client"]
    assert "only through pilot_run" in s["confirmatory_label_production_client"]       # E2-12 condition 2
    assert "only through pilot_run" in s["no_namespace_production_client"]
    assert "behind a ledger gate" in s["production_client_without_ledger_gate"]
    assert s["pilot_label_fixture_client"] == "no refusal"
    assert "refuses planning-pilot runs" in s["confirmatory_analysis_refuses_pilot"]
    assert "may not replace a run's own fields" in R["run_extra_clash"]


def test_c5_c6_the_gate_reserves_settles_caps_and_checks_who_served(R):
    g = R["gate"]
    assert g["reserved"] and g["kinds"] == ["reserve", "settle"] and g["settled_at_cost"] and g["cap_refuses"]
    assert g["served"]["pinned"] == "ok" and "served by 'Azure'" in g["served"]["other"]
    m = g["mixed"]                                             # X23 @security condition 1; E2-12 condition 9
    assert m["low_reserve_larger"] is True
    assert "unknown cell 'LX-9'" in m["unknown_cell"]
    assert "max_tokens 64 is not its setting 'medium'" in m["max_tokens_mismatch"]
    assert g["ledger_dir"] == "exp2-planning-pilot"


def test_a_pilot_block_runs_through_the_gate_and_records_the_plan(R):
    b = R["block"]
    assert b["all_arms"] and b["reserved_every_request"] and b["seed"] and b["start_seen"]
    assert b["run_info"]["namespace"] == "pilot" and b["run_info"]["draft"] is False
    assert b["run_info"]["pending_decisions"] == [] and len(b["run_info"]["plan_sha256"]) == 64


def test_x18_the_gate_checks_reasoning_off_and_stops_on_a_breach(R):
    """@security 2026-11-21T15:14:42Z, condition 2: a reasoning-off plan is under the reasoning contract."""
    r = R["reasoning"]
    assert r["check_none"] is True and r["check_low"] is False
    assert "unknown cell 'LX-9'" in r["check_unknown"]               # fail-closed: refused, never unchecked
    assert r["clean_ok"] == "no stop" and r["low_allows_reasoning"] == "no stop"
    assert "reasoning_tokens 12 > 0" in r["tokens"]
    assert "reasoning_present is True" in r["present"]
    assert "reasoning_present is not reported" in r["present_missing"]
    assert r["after_error"].startswith("ReasoningBreach") and "request 4" in r["after_error"]
    assert r["halted_refuses"].startswith("Halted") and "the runner is stopped" in r["halted_refuses"]
    assert r["other_error_passes"] == "no stop"
    assert r["low_breach_receipt_stops"].startswith("ReasoningBreach")      # fail-closed in any cell


def test_x18_probe_a_reasoning_reply_in_a_none_plan_is_a_breach(R):
    p = R["reasoning_probe"]
    assert p["stop"].startswith("ReasoningBreach"), p
    assert p["receipts"] == 1 and p["receipt_kind"] == "reasoning-breach" and p["meta_kept"]
    assert p["no_reply_applied"] and p["gate_halted"]
    assert p["clean_complete"] is True


def test_x18_a_stopped_pilot_journal_is_not_resumed(R):
    """@security 2026-11-21T22:30:00Z, mitigation 1."""
    r = R["reasoning_resume"]
    for layer in ("first", "second"):
        assert r[f"{layer}_halt_record"] is True, layer
        assert r[f"{layer}_resume"].startswith("ReasoningBreach"), (layer, r[f"{layer}_resume"])
        assert r[f"{layer}_nothing_written"] is True, layer
    assert r["first_reply_on_disk"] is False and r["second_reply_on_disk"] is True   # the gap the check closes
    assert "breaches the reasoning contract" in r["unrecorded_breach"]
    assert r["clean_resume_check"] == "no stop"
    assert r["low_resume_allows_reasoning"] == "no stop"            # the cell comes from the journal's start record
    assert "unknown cell None" in r["resume_without_cell"]


def test_pilot_run_writes_its_summary_and_clears_the_scope(R):
    r = R["pilot_run"]
    assert r == {"scope_cleared": True, "saved_equals_returned": True, "cells": True, "runs": True, "capped": False}


def test_x25_the_pilot_ceiling_is_the_operators():
    """X25 as amended (decisions.csv; the operator, 25 Nov 2026): $380, covering the PI's $363 worst case for 10 blocks
    with four reasoning-on cells at medium (every cell priced at its setting's dearest card; the plan's own per-cell
    figure is about $327). Each pilot plan's own approved cap stays the binding limit below it."""
    import ast
    src = (ROOT / "Projects/AgenticCapital/experiment2/sim/ac_sim_exp2.py").read_text()
    vals = [n.value.value for n in ast.parse(src).body if isinstance(n, ast.Assign)
            and any(getattr(t, "id", None) == "PILOT_CAP_CEILING_USD" for t in n.targets)]
    assert vals == [380.0]
