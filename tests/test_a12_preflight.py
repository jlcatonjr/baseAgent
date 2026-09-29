"""Offline tests of experiments/harness/a12_live_preflight.py's spend cap, key parsing and dry run (no call, no
real key)."""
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
    assert P.ledger_reserve_of(L, r2) == 0.25


def test_env_key_parsing_variants(tmp_path):
    for line in ("OPENROUTER_API_KEY=sk-a", 'export OPENROUTER_API_KEY="sk-a"', "openrouter_API_KEY='sk-a'"):
        (tmp_path / ".env").write_text("OTHER=1\n" + line + "\n")
        assert P.read_env_key(tmp_path / ".env") == "sk-a"
    (tmp_path / ".env").write_text("OTHER=1\n")
    with pytest.raises(SystemExit) as ei:
        P.read_env_key(tmp_path / ".env")
    assert "sk-" not in str(ei.value)


def test_dry_run_reads_no_key_and_makes_no_call(tmp_path, monkeypatch, capsys):
    def boom(*a, **k):
        raise AssertionError("dry run touched the key or the network")
    monkeypatch.setattr(P, "read_env_key", boom)
    monkeypatch.setattr(P.OR, "curl_transport", boom)
    assert P.main(["--ledger", str(tmp_path / "l.jsonl")]) == 0
    out = capsys.readouterr().out
    assert "dry run" in out and "worst-case reservation" in out


def test_worst_case_is_far_below_the_cap():
    chat = P.prices(P.LLAMA, P.PIN)
    body = P._chat_body(P.kevin_prompts(1, "B")[0], P.PIN)
    assert json.loads(body)["provider"]["order"] == [P.PIN]
    assert P._reserve_chat(len(body), chat, 8) < 0.001
