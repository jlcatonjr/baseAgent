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


def _obedient_tool_transport(url, raw, headers, key, timeout):
    """Calls rng_randint with the rule's own bounds, then answers the drawn price: a model that runs the script."""
    body = json.loads(raw)
    msgs = body["messages"]
    menu = json.loads(msgs[0]["content"].split("trader.menu = ", 1)[1].split("\n", 1)[0])
    if len(msgs) == 1:
        msg = {"content": None, "tool_calls": [{"id": "call_1", "type": "function", "function": {
            "name": "rng_randint", "arguments": json.dumps({"a": 0, "b": len(menu) - 1})}}]}
    else:
        msg = {"content": str(menu[int(msgs[2]["content"])])}
    out = {"id": "g", "model": body["model"], "choices": [{"message": msg}],
           "usage": {"prompt_tokens": 300, "completion_tokens": 12, "cost": 0.00005}}
    return 200, json.dumps(out).encode()


def test_tool_arm_obedient_model_reproduces_the_zi_rule(tmp_path, monkeypatch):
    # The RNG tool is the ZI rule's own draw on the trader's own stream: a model that calls it with the rule's bounds
    # and answers the drawn price must give exactly the ZI-C control run (same trades, prices, efficiency).
    monkeypatch.setattr(B, "scripted_transport", _obedient_tool_transport)
    out = tmp_path / "out"
    B.main(["--out", str(out), "--runs", "1", "--models", "gpt-4o-mini", "--parts", "markets", "controls",
            "--tool", "--workers", "1"])
    runs = {r["part"]: r for r in (json.loads(x) for x in (out / "runs.jsonl").read_text().splitlines())}
    assert runs["market"]["per_period"] == runs["control"]["per_period"]
    assert runs["market"]["efficiency"] == runs["control"]["efficiency"]
    assert runs["market"]["mean_abs_price_error"] == runs["control"]["mean_abs_price_error"]
    calls = [json.loads(x) for x in (out / "calls.jsonl").read_text().splitlines()]
    assert all(c["tool_call"]["drew"] and c["price"] is not None for c in calls)
    info = json.loads((out / "run_info.json").read_text())
    assert info["tool"] and info["deviations"]
