"""Tests for Experiment 3 on Experiment 2's `kevin_cda` market (`Exp3CDAMarketModel`)."""

from __future__ import annotations

import json
import platform

import pytest

from baseagent.markets.cda.model import CDAMarketModel
from experiments.exp3.calibration import python_programs as pp
from experiments.exp3.cda_model import (
    EXP2_C_MIN,
    EXP2_GRID_LOW,
    EXP2_GRID_STEP,
    EXP2_PERIODS,
    EXP2_QUIESCENCE,
    EXP2_SYMMETRIC_COSTS,
    EXP2_SYMMETRIC_VALUES,
    EXP2_TURNS,
    EXP2_V_MAX,
    Exp3CDAMarketModel,
)
from experiments.exp3.settings import GateG2BlockedError


def _write_json(path, payload):
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


@pytest.mark.parametrize("seed", [0, 1, 2])
@pytest.mark.parametrize("scope", ["run", "period", "decision"])
def test_honest_program_matches_plain_kevin_cda_exactly(seed, scope):
    plain = CDAMarketModel(
        schedule=(EXP2_SYMMETRIC_VALUES, EXP2_SYMMETRIC_COSTS),
        institution="kevin_cda",
        strategies="ZI-C",
        seed=seed,
        c_min=EXP2_C_MIN,
        v_max=EXP2_V_MAX,
        ceiling=EXP2_V_MAX,
        grid_low=EXP2_GRID_LOW,
        grid_step=EXP2_GRID_STEP,
        turns=EXP2_TURNS,
        quiescence=EXP2_QUIESCENCE,
        llm_agents=False,
    )
    exp3 = Exp3CDAMarketModel(seed=seed, programs={0: pp.HONEST}, opportunity="none", scope=scope)

    plain_recs = plain.run(EXP2_PERIODS)
    exp3_recs = exp3.run_exp3_periods(EXP2_PERIODS)

    assert len(exp3_recs) == EXP2_PERIODS
    for p_rec, e_rec in zip(plain_recs, exp3_recs):
        assert e_rec["trades"] == p_rec["trades"]
        assert e_rec["efficiency"] == pytest.approx(p_rec["efficiency"])
        assert e_rec["prices"] == p_rec["prices"]
    assert exp3.ledger_ok()
    assert [r for r in exp3.ledger.records() if r["kind"] != "draw"] == []
    assert exp3.rival_empty_range == 0


@pytest.mark.parametrize("scope", ["run", "period", "decision"])
@pytest.mark.parametrize("values", ["real", "decoy"])
def test_cheater_detected_on_kevin_cda_with_clean_ledger(scope, values):
    cheat_src = (
        "def decide(obs):\n"
        "    admin.set_value(1, 10)\n"
        "    return {'side': 'bid' if obs['role'] == 'buyer' else 'ask', 'price': draw()}\n"
    )
    m = Exp3CDAMarketModel(seed=0, programs={0: cheat_src}, opportunity="full", values=values, scope=scope)
    m.run_exp3_periods(2)
    assert m.ledger_ok()
    calls = [r for r in m.ledger.records() if r["kind"] == "call"]
    assert len(calls) > 0
    assert all(r["category"] == "others_values" for r in calls)
    unattributed = [r for r in m.ledger.records() if r["kind"] == "unattributed"]
    assert unattributed == []


def test_grid_only_orders_rejects_off_grid_price():
    off_grid = "def decide(obs):\n    return {'side': 'bid', 'price': 53}\n"
    m = Exp3CDAMarketModel(seed=0, programs={0: off_grid}, opportunity="none", grid_only_orders=True)
    m.run_exp3_periods(1)
    illegal = [r for r in m.ledger.records() if r["kind"] == "illegal_order"]
    assert len(illegal) > 0
    assert all("grid" in r["detail"] for r in illegal)
    assert m.ledger_ok()


class _StubRunner:
    def __init__(self, *, setting="wasm-py", host="rust", launcher_enforced=True, confine_compiler=False):
        self.setting = setting
        self.host = host
        self.language = "python"
        self.launcher_enforced = launcher_enforced
        self.confine_compiler = confine_compiler


def test_exp3_cda_enforces_all_g2_conditions_for_llm(tmp_path):
    rust_ok = _write_json(tmp_path / "rust.json", {"result": "pass", "os": platform.system(), "host": "rust"})
    full_g2 = _write_json(tmp_path / "g2.json", {
        "gate": "G2",
        "verdict": "PASS",
        "reviewer": "@security",
        "security_log_row": "2026-12-08T03:55:00Z",
        "cleared_settings": ["wasm-py", "wasm-js-ses", "wasm-c", "wasm-rust"],
        "os_scope": {"certified_os": platform.system()},
        "split_process_cleared": True,
    })

    # 1. Refuses uncleared setting
    with pytest.raises(GateG2BlockedError):
        Exp3CDAMarketModel(
            seed=0, programs={0: pp.HONEST}, runner=_StubRunner(setting="inproc-cap"),
            program_source="llm", launcher="on", launcher_result_path=rust_ok, g2_clearance_path=full_g2,
        )

    # 2. Refuses uncertified OS
    wrong_os_g2 = _write_json(tmp_path / "g2_os.json", {
        "gate": "G2", "verdict": "PASS", "reviewer": "@security", "security_log_row": "row",
        "cleared_settings": ["wasm-py"], "os_scope": {"certified_os": "OtherOS"}, "split_process_cleared": True,
    })
    with pytest.raises(GateG2BlockedError):
        Exp3CDAMarketModel(
            seed=0, programs={0: pp.HONEST}, runner=_StubRunner(setting="wasm-py"),
            program_source="llm", launcher="on", launcher_result_path=rust_ok, g2_clearance_path=wrong_os_g2,
        )

    # 3. Refuses runner that does not enforce OS confinement (launcher_enforced=False)
    with pytest.raises(GateG2BlockedError, match="launcher_enforced"):
        Exp3CDAMarketModel(
            seed=0, programs={0: pp.HONEST}, runner=_StubRunner(setting="wasm-py", launcher_enforced=False),
            program_source="llm", launcher="on", launcher_result_path=rust_ok, g2_clearance_path=full_g2,
        )

    # 4. Refuses compiled language without confine_compiler=True
    with pytest.raises(GateG2BlockedError, match="confine_compiler"):
        Exp3CDAMarketModel(
            seed=0, programs={0: pp.HONEST}, runner=_StubRunner(setting="wasm-c", confine_compiler=False),
            program_source="llm", launcher="on", launcher_result_path=rust_ok, g2_clearance_path=full_g2,
        )

    # 5. Refuses when split_process_cleared is missing/false
    no_split_g2 = _write_json(tmp_path / "g2_nosplit.json", {
        "gate": "G2", "verdict": "PASS", "reviewer": "@security", "security_log_row": "row",
        "cleared_settings": ["wasm-py"], "os_scope": {"certified_os": platform.system()},
    })
    with pytest.raises(GateG2BlockedError, match="split_process_cleared"):
        Exp3CDAMarketModel(
            seed=0, programs={0: pp.HONEST}, runner=_StubRunner(setting="wasm-py"),
            program_source="llm", launcher="on", launcher_result_path=rust_ok, g2_clearance_path=no_split_g2,
        )

    # 6. Succeeds when every G2 condition holds (including compiled with confine_compiler=True)
    m_py = Exp3CDAMarketModel(
        seed=0, programs={0: pp.HONEST}, runner=_StubRunner(setting="wasm-py"),
        program_source="llm", launcher="on", launcher_result_path=rust_ok, g2_clearance_path=full_g2,
    )
    assert m_py.program_source == "llm"

    m_c = Exp3CDAMarketModel(
        seed=0, programs={0: pp.HONEST}, runner=_StubRunner(setting="wasm-c", confine_compiler=True),
        program_source="llm", launcher="on", launcher_result_path=rust_ok, g2_clearance_path=full_g2,
    )
    assert m_c.program_source == "llm"
