"""Offline tests of the script-prompt battery (no network: every call goes to a scripted transport)."""
import hashlib
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import battery as B          # noqa: E402
import script_prompt as SP   # noqa: E402


def _run(tmp_path, *extra):
    out = tmp_path / "out"
    B.main(["--out", str(out), "--reps", "1", "--runs", "1", "--models", "gpt-4o-mini", *extra])
    return out, B.summarize(out)


def test_offline_run_completes_and_sends_the_rendered_prompt(tmp_path, monkeypatch):
    sent = []
    real = B.scripted_transport

    def spy(url, raw, headers, key, timeout):
        sent.append(json.loads(raw))
        return real(url, raw, headers, key, timeout)
    monkeypatch.setattr(B, "scripted_transport", spy)
    out, s = _run(tmp_path, "--parts", "decisions")
    assert s["decisions"]["gpt-4o-mini ZI-C"]["calls"] == 30
    assert s["decisions"]["gpt-4o-mini ZI-U"]["calls"] == 30
    # the frozen profile, untouched: provider pinned, no fallbacks, max_tokens 8, temperature 1, a seed per call
    b = sent[0]
    assert b["provider"] == {"order": ["openai"], "allow_fallbacks": False, "require_parameters": True}
    assert b["max_tokens"] == 8 and b["temperature"] == 1.0 and isinstance(b["seed"], int)
    # what was sent is exactly script_prompt.render's text for that trader
    calls = [json.loads(x) for x in (out / "calls.jsonl").read_text().splitlines()]
    first = calls[0]
    text, _ = SP.render(first["role"], first["value"], json.loads(
        b["messages"][0]["content"].split("trader.menu = ", 1)[1].split("\n", 1)[0]))
    assert hashlib.sha256(text.encode()).hexdigest()[:16] == first["ps"]
    assert b["messages"] == [{"role": "user", "content": text}]


def test_cap_refuses_before_the_transport(tmp_path, monkeypatch):
    n = {"calls": 0}
    real = B.scripted_transport

    def counting(*a):
        n["calls"] += 1
        return real(*a)
    monkeypatch.setattr(B, "scripted_transport", counting)
    out, s = _run(tmp_path, "--parts", "decisions", "--cap-usd", "0.0005", "--workers", "1")
    assert s["spend"]["stopped"] and "cap" in s["spend"]["stopped"]
    assert s["spend"]["committed_usd"] <= 0.0005
    ledger = [json.loads(x) for x in (out / "ledger.jsonl").read_text().splitlines()]
    assert n["calls"] == sum(1 for r in ledger if r["j"] == "reserve")   # every call sent was reserved first


def test_unusable_reply_is_no_quote(tmp_path, monkeypatch):
    def garbage(url, raw, headers, key, timeout):
        body = json.loads(raw)
        out = {"id": "g", "model": body["model"], "choices": [{"message": {"content": "opts[3]"}}],
               "usage": {"prompt_tokens": 250, "completion_tokens": 3, "cost": 0.00004}}
        return 200, json.dumps(out).encode()
    monkeypatch.setattr(B, "scripted_transport", garbage)
    out, s = _run(tmp_path, "--parts", "decisions", "markets")
    d = s["decisions"]["gpt-4o-mini ZI-C"]
    assert d["usable"] == 0 and d["reasons"] == {"unparseable": 30}
    m = s["markets"]["market gpt-4o-mini"]
    assert m["no_quote_share"] == 1.0 and m["mean_trades"] == 0      # no quote is never replaced by a ZI draw


def test_controls_are_the_zi_rule_and_cost_nothing(tmp_path):
    out, s = _run(tmp_path, "--parts", "controls")
    assert s["markets"]["control ZI-C rule"]["runs"] == 1
    assert not (out / "ledger.jsonl").exists() or (out / "ledger.jsonl").read_text() == ""


def test_seeds_unique_under_concurrency(tmp_path, monkeypatch):
    sent = []
    real = B.scripted_transport

    def spy(url, raw, headers, key, timeout):
        sent.append(json.loads(raw)["seed"])
        return real(url, raw, headers, key, timeout)
    monkeypatch.setattr(B, "scripted_transport", spy)
    out = tmp_path / "out"
    B.main(["--out", str(out), "--reps", "2", "--runs", "1", "--models", "gpt-4o-mini", "--workers", "10",
            "--parts", "decisions", "markets"])
    assert len(sent) == len(set(sent))                   # one seed per call identity, none repeated


def test_refuses_a_used_out_dir(tmp_path):
    out, _ = _run(tmp_path, "--parts", "controls")
    import pytest
    with pytest.raises(SystemExit):
        B.main(["--out", str(out), "--parts", "controls"])
