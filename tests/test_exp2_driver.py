"""Experiment 2's production driver (P03; Projects/AgenticCapital/experiment2/sim/ac_sim_exp2.py), offline: scripted
and control backends only, no key, no network. The driver binds the production layer, so its checks run in a child
process (tests/exp2_driver_child.py) and are asserted here."""
import json
import pathlib
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def R():
    p = subprocess.run([sys.executable, str(ROOT / "tests/exp2_driver_child.py"), str(ROOT)], capture_output=True,
                       text=True, cwd=ROOT, timeout=1800)
    assert p.returncode == 0, p.stderr[-3000:]
    return json.loads(p.stdout.strip().splitlines()[-1])


def test_x20_obedient_and_placebo_controls_equal_their_plain_twins_in_every_cell(R):
    """Through the same custody, decider and journal as a model; the reversed cells against their descending twin."""
    assert R["controls"] == {"bad": []}


def test_an_llm_arm_records_its_cards_and_replays_and_a_tampered_reply_is_caught(R):
    a = R["llm_arm"]
    assert a["keys_ok"] and a["hashes_ok"] and a["unusable_no_quote"] and a["replay_same"]
    assert a["tamper"] == "caught" and a["card_tamper"] == "caught"
    assert a["usable"] > 0 and a["exception_reasons"] == [] and R["answers_equal_receipts"]


def test_the_start_event_records_the_cards_settings(R):
    s = R["start_script"]
    assert s["seam"] == "cda.zi.choose" and s["extras"] == ["market_rules"] and s["draws"] == "aligned"
    assert s["tools"] is False and len(s["template_sha256"]) == 64
    assert s["pinned"] is True                                    # the battery freeze fills script.pins (E2-4, EP5)


@pytest.mark.parametrize("k", ["1", "7", "40"])
def test_journal_before_call_and_a_kill_at_k_resumes_to_the_same_run(R, k):
    r = R["resume"][k]
    assert r == {"unknown_attempts": 1, "same_prices": True, "same_decisions": True}


@pytest.mark.parametrize("kind", ["budget", "gate_refusal", "after_receipt", "after_error", "custody"])
def test_every_production_failure_halts_the_run(R, kind):
    assert R["halts"][kind] == "halted"


def test_the_provider_is_retried_then_the_run_halts(R):
    assert R["halts"]["infra"] == "halted after 3 attempts" and R["halts"]["runhalt_is_script_halt_base"]


def test_a_trader_that_loses_its_seam_halts_before_any_unjournaled_call(R):
    assert R["halts"]["seam_lost"].startswith("halted") and R["halts"]["no_exception_reasons"]


def test_gates_one_mediated_path_no_client_custody_and_the_paid_gate(R):
    g = R["gates"]
    assert g["second_path"] == "refused" and g["client_custody"] == "refused"
    assert g["paid_gate"].startswith("refused: RuntimeError")       # E2-12: no scope, no production client
    assert "no scope is set" in g["paid_gate"]
    assert g["outside_custody"] == "refused" and g["run_twice"] == "refused" and g["control_resume"] == "refused"
    assert g["for_run_custody"] == "EndowedClient"      # llm_runner.for_run's 'script-endowment' branch


def test_a_pin_mismatch_refuses_before_the_first_request(R):
    g = R["gates"]
    assert g["pin_mismatch"] == "refused before any call: PinMismatch, calls=0" and g["pin_match_pinned"] is True


def test_a_block_runs_every_required_arm_on_its_seed_with_its_schedule_written_first(R):
    assert R["block"] == {"complete": True, "all_arms": True, "schedule_first": True, "seeds": True, "journals": True}


def test_blocks_and_the_plain_arm(R):
    g = R["gates"]
    assert g["blocks"] == {"deterministic": True, "permutations": True, "differ": True, "complete": True}
    assert g["plain_equals_model"] and g["code_identity_schema"] == "exp2-code-identity/0.1"
