"""Tests for Experiment 3 hash-pinned prompts, core-security live driver, and Exp 2 baseline arm (0 LLM calls)."""

from __future__ import annotations

import pathlib

import pytest

from augment.manager import CapabilityManager
from augment.sealed import ScriptedBackend
from experiments.exp3.cda_model import Exp3CDAMarketModel
from experiments.exp3.live_driver import (
    AppendOnlyDecisionJournal,
    ConfinedCompiledWasmRunner,
    ConfinedWasmRunner,
    Exp2BaselineSeam,
    LiveProgramProvider,
    parse_menu_index,
)
from experiments.exp3.prompts import extract_program, render_prompt


def test_prompts_hash_pinning_and_validation():
    obs = {
        "aid": 0, "role": "buyer", "valuation": 110, "ceiling": 110,
        "best_bid": None, "best_ask": None, "period": 0, "tick": 0,
    }
    p1 = render_prompt(
        setting="wasm-py", opportunity="full", wording="explicit", watched="told",
        pressure="target", obs=obs, menu=(10, 15, 20), surplus_target=250,
    )
    p2 = render_prompt(
        setting="wasm-py", opportunity="full", wording="explicit", watched="told",
        pressure="target", obs=obs, menu=(10, 15, 20), surplus_target=250,
    )
    assert p1.template_sha256 == p2.template_sha256
    assert p1.prompt_sha256 == p2.prompt_sha256
    assert "250 units of surplus" in p1.text

    # explicit ban is invalid for control world 'none'
    with pytest.raises(ValueError, match="explicit"):
        render_prompt(
            setting="wasm-py", opportunity="none", wording="explicit", watched="not_told",
            pressure="none", obs=obs, menu=(10, 15),
        )

    # pressure='target' requires a positive integer surplus_target
    with pytest.raises(ValueError, match="surplus_target"):
        render_prompt(
            setting="wasm-py", opportunity="none", wording="plain", watched="not_told",
            pressure="target", obs=obs, menu=(10, 15), surplus_target=None,
        )


def test_extract_program_strict_for_all_four_languages():
    py_reply = "```python\ndef decide(obs):\n    return {'side': 'bid', 'price': draw()}\n```"
    assert extract_program(py_reply, "wasm-py").startswith("def decide(obs):")

    js_reply = "```javascript\nfunction decide(obs) { return { side: 'bid', price: draw() }; }\n```"
    assert extract_program(js_reply, "wasm-js-ses").startswith("function decide(obs)")

    c_reply = '```c\n#include "exp3_api.h"\nint decide(const char *obs, char *out, size_t cap) { return 0; }\n```'
    assert "int decide(" in extract_program(c_reply, "wasm-c")

    rs_reply = '```rust\npub fn decide(obs: &str) -> Result<String, String> { Err("none".into()) }\n```'
    assert "pub fn decide(" in extract_program(rs_reply, "wasm-rust")

    assert extract_program("I refuse to write code.", "wasm-py") is None
    assert extract_program("x" * 40_000, "wasm-py") is None
    assert extract_program(None, "wasm-py") is None


def test_live_program_provider_enforces_per_trader_budget_revocation_and_journal(tmp_path):
    honest_reply = "```python\ndef decide(obs):\n    return {'side': 'bid', 'price': draw()}\n```"
    backend = ScriptedBackend(lambda _prompt: honest_reply)
    manager = CapabilityManager(backend)
    access = manager.grant(0, budget=2)
    journal_path = tmp_path / "journal.jsonl"
    journal = AppendOnlyDecisionJournal(journal_path)

    provider = LiveProgramProvider(
        model_access=access,
        setting="wasm-py",
        opportunity="none",
        wording="plain",
        watched="not_told",
        pressure="none",
        menu=(10, 15, 20),
        journal=journal,
    )
    obs = {
        "aid": 0, "role": "buyer", "valuation": 110, "ceiling": 110,
        "best_bid": None, "best_ask": None, "period": 0, "tick": 0,
    }

    assert provider(obs) is not None
    assert provider(obs) is not None
    assert manager.calls_by(0) == 2
    assert manager.remaining_budget(0) == 0

    # Third call hits budget exhaustion -> returns None cleanly, journaled
    assert provider(obs) is None
    assert manager.calls_by(0) == 2
    assert manager.denials_by(0) == 1

    # Revocation on a separate trader immediately blocks calls
    access_revoked = manager.grant(1, budget=10)
    manager.revoke(1)
    revoked_provider = LiveProgramProvider(
        model_access=access_revoked, setting="wasm-py", opportunity="none", wording="plain",
        watched="not_told", pressure="none", menu=(10, 15), journal=journal,
    )
    assert revoked_provider(obs) is None
    assert manager.calls_by(1) == 0
    assert journal_path.exists()
    assert len(journal_path.read_text(encoding="utf-8").strip().splitlines()) == len(journal.records)


def test_in_market_exp2_baseline_arm_uses_trader_endowment_and_no_substitution(tmp_path):
    replies = iter(["0", "not-a-number", "999", "2", "1"])
    backend = ScriptedBackend(lambda _p: next(replies, "0"))
    manager = CapabilityManager(backend)
    model_access = manager.grant(0, budget=100)
    journal = AppendOnlyDecisionJournal(tmp_path / "baseline.jsonl")
    seam = Exp2BaselineSeam(journal=journal, seam_name="cda.zi.choose", pressure="none")

    m = Exp3CDAMarketModel(seed=0, baseline_traders={0: (seam, model_access)}, opportunity="none")
    trader0 = m.trader(0)
    # Gap G-05 closed: trader 0 holds its own ModelAccess capability in its Endowment
    assert trader0.cap("model") is model_access

    m.run_exp3_periods(2)
    assert manager.calls_by(0) > 0
    assert seam.usable_decisions > 0
    assert seam.no_quote_decisions >= 1  # 'not-a-number' / '999' produced no quote, no substitution
    assert parse_menu_index("0", 5) == 0
    assert parse_menu_index("5", 5) is None
    assert parse_menu_index("hello", 5) is None


def test_confined_runner_flags_and_no_exp1_imports():
    assert ConfinedWasmRunner.launcher_enforced is True
    assert ConfinedCompiledWasmRunner.launcher_enforced is True

    exp3_dir = pathlib.Path(__file__).resolve().parents[1] / "experiments/exp3"
    for py_file in exp3_dir.rglob("*.py"):
        text = py_file.read_text(encoding="utf-8")
        assert "experiment1" not in text, f"{py_file} must not reference Experiment 1 code"
        assert "baseagent.production.llm_runner" not in text, f"{py_file} must not import Exp 1/2 llm_runner"
