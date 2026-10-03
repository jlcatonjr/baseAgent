"""Offline tests of experiments/harness/a12_live_preflight.py's spend cap, price fail-closed, fixed ledger, key
parsing and handling, negative-call settlement and dry run (no call, no real key)."""
import json

import pytest

from experiments.harness import a12_live_preflight as P


def test_ledger_refuses_before_a_call_that_would_exceed_the_cap(tmp_path):
    L = P.Ledger(tmp_path / "l.jsonl", cap=0.40)
    r1 = L.reserve(0.30, "a")
    L.settle(r1, 0.10)                                       # settled at the reported cost
    r2 = L.reserve(0.25, "b")                                # unsettled: counts at its reservation
    assert L.committed() == pytest.approx(0.35)
    with pytest.raises(SystemExit, match="exceed"):
        L.reserve(0.06, "c")
    assert P.Ledger(tmp_path / "l.jsonl", cap=0.40).committed() == pytest.approx(0.35)   # cumulative across processes
    assert L.reserve_of(r2) == 0.25 and L.reserve_of("nope") == 0.0


def test_the_ledger_path_is_fixed_and_not_overridable():
    assert P.DEFAULT_LEDGER == P.REPO / "tmp" / "a12-preflight" / "ledger.jsonl"
    with pytest.raises(SystemExit):
        P.main(["--ledger", "/tmp/fresh.jsonl"])             # the option no longer exists: argparse refuses


@pytest.mark.parametrize("snap_price,kevin,need_completion", [
    ((0.0, 0.04), None, True),          # zero prompt price
    ((0.02, 0.0), None, True),          # zero completion price for a completion-billed chat model
    ((0.0, 0.0), None, False),          # zero prompt price for input-billed Jev
])
def test_missing_or_zero_price_fails_closed(monkeypatch, snap_price, kevin, need_completion):
    monkeypatch.setattr(P.OR, "load_snapshot", lambda slug: {})
    monkeypatch.setattr(P.OR, "endpoint_prices", lambda *a: snap_price)
    monkeypatch.setattr(P, "_kevin_prices", lambda slug: kevin)
    with pytest.raises(P.PriceMissing, match="refusing to reserve"):
        P.prices("x/y", "p", need_completion=need_completion)


def test_unpriced_snapshot_fails_closed(monkeypatch):
    def boom(*a):
        raise P.OR.ProfileMismatch("no snapshot")
    monkeypatch.setattr(P.OR, "load_snapshot", boom)
    with pytest.raises(P.PriceMissing):
        P.prices("x/y", "p")


def test_real_prices_are_positive():
    chat = P.prices(P.LLAMA, P.PIN)
    jev = P.prices(P.JEV, "typesafe", need_completion=False)
    assert chat["prompt_usd_per_mtok"] > 0 and chat["completion_usd_per_mtok"] > 0 and jev["prompt_usd_per_mtok"] > 0


def test_negative_call_settles_at_reservation_without_reported_cost():
    assert P.negative_settlement({}, 0.0007) == 0.0007
    assert P.negative_settlement({"cost": True}, 0.0007) == 0.0007
    assert P.negative_settlement({"cost": 0.0}, 0.0007) == 0.0
    assert P.negative_settlement({"cost": 1e-5}, 0.0007) == 1e-5


def test_key_check_is_explicit_not_an_assert():
    P.ensure_no_key("clean text", "sk-secret")
    with pytest.raises(SystemExit) as ei:
        P.ensure_no_key("oops sk-secret", "sk-secret")
    assert "sk-secret" not in str(ei.value)


def test_env_key_parsing_variants(tmp_path):
    for line in ("OPENROUTER_API_KEY=sk-a", 'export OPENROUTER_API_KEY="sk-a"', "OPENROUTER_API_KEY='sk-a'",
                 "openrouter_API_KEY='sk-a'"):
        (tmp_path / ".env").write_text("OTHER=1\n" + line + "\n")
        assert P.read_env_key(tmp_path / ".env") == "sk-a"
    # K10 step 4 refused the lower-case spelling; the operator reversed that on 2 Oct 2026 (the .env spelling is
    # baseAgent's simulation key, distinct from Goose's). Any other spelling is still refused.
    for body in ("OTHER=1\n", "OTHER=1\nOpenRouter_API_KEY='sk-a'\n"):
        (tmp_path / ".env").write_text(body)
        with pytest.raises(SystemExit) as ei:
            P.read_env_key(tmp_path / ".env")
        assert "sk-" not in str(ei.value)


def test_dry_run_reads_no_key_and_makes_no_call(tmp_path, monkeypatch, capsys):
    def boom(*a, **k):
        raise AssertionError("dry run touched the key or the network")
    monkeypatch.setattr(P, "read_env_key", boom)
    monkeypatch.setattr(P.OR, "curl_transport", boom)
    monkeypatch.setattr(P, "DEFAULT_LEDGER", tmp_path / "l.jsonl")
    assert P.main([]) == 0
    out = capsys.readouterr().out
    assert "dry run" in out and "worst-case reservation" in out


def test_worst_case_is_far_below_the_cap():
    chat = P.prices(P.LLAMA, P.PIN)
    body = P._chat_body(P.kevin_prompts(1, "B")[0], P.PIN)
    assert json.loads(body)["provider"]["order"] == [P.PIN]
    assert P._reserve_chat(len(body), chat, 8) < 0.001
