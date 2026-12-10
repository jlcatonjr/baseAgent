"""Offline tests (injected transport, zero spend) for augment/backends/openrouter.py (A12 items 1, 3–5)."""
import copy
import json

import pytest

from augment.backends import openrouter as OR
from augment.manager import AskError, CapabilityManager

FAKE_KEY = "sk-or-v1-FAKE-TEST-KEY-0123456789"
LLAMA = "meta-llama/llama-3.1-8b-instruct"
PROFILE = {"provider": "deepinfra/fp8", "slug": LLAMA, "temperature": 1.0, "max_tokens": 8}
JEV_PROFILE = {"provider": "typesafe", "slug": "typesafe/jev-1.13", "temperature": None, "max_tokens": None,
               "jev_instruction": "Choose the option that maximizes your earnings."}
PROMPT = "You are a buyer.\n\nYour options.\n0: bid 10, you earn 90\n1: bid 15, you earn 85\n2: bid 20, you earn 80\n\nReply with ONLY the number of your choice."


def snap(**ep_over):
    ep = {"tag": "deepinfra/fp8", "provider_name": "DeepInfra", "max_completion_tokens": 16384,
          "supported_parameters": ["max_tokens", "temperature", "top_p", "seed"]}
    ep.update(ep_over)
    other = {"tag": "groq", "provider_name": "Groq", "max_completion_tokens": 1000,
             "supported_parameters": ["max_tokens", "temperature"]}
    return {"fetched_at": "2026-09-29T00:00:00Z", "response": {"data": {"id": LLAMA, "endpoints": [ep, other]}}}


JEV_SNAP = {"fetched_at": "2026-09-29T00:00:00Z", "response": {"data": {"id": "typesafe/jev-1.13", "endpoints": [
    {"tag": "typesafe", "provider_name": "TypeSafe", "supported_parameters": []}]}}}

CHAT_OK = {"id": "gen-123", "model": "meta-llama/llama-3.1-8b-instruct", "system_fingerprint": "fp_x",
           "choices": [{"message": {"role": "assistant", "content": "1"}, "finish_reason": "stop"}],
           "usage": {"prompt_tokens": 120, "completion_tokens": 1, "cost": 2.44e-06,
                     "completion_tokens_details": {"reasoning_tokens": 0}},
           "openrouter_metadata": {"requested": LLAMA, "summary": "available=1, selected=DeepInfra", "attempt": 1,
                                   "attempts": [{"provider": "DeepInfra", "model": LLAMA, "status": 200}]}}

JEV_OK = {"id": "dec-9", "model": "typesafe/jev-1.13-20260917", "provider": "TypeSafe",
          "answers": {"choice": {"type": "choice", "choice": "2", "probabilities": {"0": 0.1, "1": 0.2, "2": 0.7},
                                 "confidence": 0.7}},
          "usage": {"input_tokens": 300, "output_tokens": 0, "cost": 1.26e-05}}


class Transport:
    def __init__(self, reply, status=200):
        self.reply = reply
        self.status = status
        self.calls = []

    def __call__(self, url, body, headers, key, timeout):
        self.calls.append({"url": url, "body": json.loads(body), "headers": dict(headers), "key": key,
                           "nbytes": len(body)})
        if isinstance(self.reply, Exception):
            raise self.reply
        out = self.reply if isinstance(self.reply, (bytes, str)) else json.dumps(self.reply)
        return self.status, out.encode() if isinstance(out, str) else out


def chat(profile=PROFILE, reply=CHAT_OK, snapshot=None, **kw):
    t = Transport(reply, **kw)
    be = OR.ChatBackend.from_profile(profile, key=FAKE_KEY, transport=t,
                                     endpoint_snapshot=snapshot if snapshot is not None else snap())
    return be, t


# ------------------------------------------------------------------------------------------ request body
def test_chat_request_pins_the_provider_with_fallbacks_off_and_asks_for_metadata():
    be, t = chat()
    be.answer(PROMPT)
    c = t.calls[0]
    assert c["url"] == OR.CHAT_URL
    assert c["body"]["provider"] == {"order": ["deepinfra/fp8"], "allow_fallbacks": False, "require_parameters": True}
    assert c["body"]["model"] == LLAMA and c["body"]["max_tokens"] == 8 and c["body"]["temperature"] == 1.0
    assert c["body"]["messages"] == [{"role": "user", "content": PROMPT}]
    assert c["headers"] == {"X-OpenRouter-Metadata": "enabled"}
    assert "usage" not in c["body"]                      # usage.include is deprecated; usage is always returned
    assert "reasoning" not in c["body"]


def test_temperature_none_is_omitted_and_zero_is_sent():
    be, t = chat(dict(PROFILE, temperature=None))
    be.answer(PROMPT)
    assert "temperature" not in t.calls[0]["body"]
    be, t = chat(dict(PROFILE, temperature=0.0))
    be.answer(PROMPT)
    assert t.calls[0]["body"]["temperature"] == 0.0


def test_reasoning_is_sent_when_given_and_supported():
    s = snap(supported_parameters=["max_tokens", "temperature", "reasoning", "include_reasoning"])
    be, t = chat(dict(PROFILE, reasoning={"effort": "none"}), snapshot=s)
    be.answer(PROMPT)
    assert t.calls[0]["body"]["reasoning"] == {"effort": "none"}


# ------------------------------------------------------------------------------------------ profile checks
@pytest.mark.parametrize("profile,snapshot,why", [
    (dict(PROFILE, repetition_penalty=1.1), None, "unknown profile key"),   # top_p is a profile key since K1
    (dict(PROFILE, provider="together"), None, "does not serve"),
    (PROFILE, snap(supported_parameters=["max_tokens"]), "temperature"),
    (dict(PROFILE, max_tokens=20000), None, "max_completion_tokens"),
    (dict(PROFILE, max_tokens=0), None, "positive int"),
    (dict(PROFILE, temperature=True), None, "temperature"),
    (dict(PROFILE, reasoning={"effort": "none"}), None, "reasoning"),
    (dict(PROFILE, reasoning={"effort": "none"}),
     snap(supported_parameters=["max_tokens", "temperature", "reasoning"], reasoning={"mandatory": True}),
     "requires reasoning"),
    (dict(PROFILE, reasoning={"colour": "x"}), None, "reasoning"),
    ({k: v for k, v in PROFILE.items() if k != "provider"}, None, "provider"),
    (dict(PROFILE, slug="other/model"), None, "snapshot is for"),
])
def test_profile_mismatch_is_raised_before_any_call(profile, snapshot, why):
    t = Transport(CHAT_OK)
    with pytest.raises(OR.ProfileMismatch, match=why):
        OR.ChatBackend.from_profile(profile, key=FAKE_KEY, transport=t,
                                    endpoint_snapshot=snapshot if snapshot is not None else snap())
    assert t.calls == []


def test_missing_snapshot_fails_closed(tmp_path):
    with pytest.raises(OR.ProfileMismatch, match="no frozen endpoint snapshot"):
        OR.load_snapshot("nobody/nothing", tmp_path)


def test_frozen_snapshots_on_disk_accept_the_live_profiles():
    be = OR.ChatBackend.from_profile(dict(PROFILE, temperature=0.0), key=FAKE_KEY, transport=Transport(CHAT_OK))
    eff = be.check_profile()
    assert eff["request"]["provider"]["order"] == ["deepinfra/fp8"] and eff["snapshot_fetched_at"]
    assert len(eff["module_sha256"]) == 64
    OR.JevBackend.from_profile(JEV_PROFILE, key=FAKE_KEY, transport=Transport(JEV_OK))
    with pytest.raises(OR.ProfileMismatch, match="does not serve"):
        OR.ChatBackend.from_profile(dict(PROFILE, provider="together"), key=FAKE_KEY, transport=Transport(CHAT_OK))


def test_effective_settings_match_the_sent_request_and_hold_no_key():
    be, t = chat()
    be.answer(PROMPT)
    eff = be.effective_settings()
    sent = {k: v for k, v in t.calls[0]["body"].items() if k != "messages"}
    assert eff["request"] == sent
    assert FAKE_KEY not in json.dumps(eff)


def test_handle_sampling_is_refused_and_never_reaches_the_transport():
    be, t = chat()
    cap = CapabilityManager(be).grant("a", sampling={"temperature": 0.2})
    r = cap.ask(PROMPT)
    assert not r.is_ok and r.error.kind == AskError.BACKEND_UNAVAILABLE and t.calls == []


# ------------------------------------------------------------------------------------------ meta
def test_chat_meta_through_the_manager():
    be, _ = chat()
    r = CapabilityManager(be).grant("t1").ask(PROMPT)
    assert r.is_ok and r.value == "1" and type(r.value) is str
    m = r.meta
    assert m["provider"] == "DeepInfra" and m["provider_requested"] == "deepinfra/fp8"
    assert m["model"] == LLAMA and m["system_fingerprint"] == "fp_x"
    assert (m["prompt_tokens"], m["completion_tokens"], m["reasoning_tokens"]) == (120, 1, 0)
    assert m["cost"] == pytest.approx(2.44e-06) and m["generation_id"] == "gen-123"
    assert "latency_ms" not in m and m["request_bytes"] > len(PROMPT)
    assert json.loads(json.dumps(m)) == m
    assert FAKE_KEY not in json.dumps(m) and "Authorization" not in json.dumps(m)


def test_unreported_accounting_is_omitted_not_none():
    d = copy.deepcopy(CHAT_OK)
    d["usage"] = {}
    del d["openrouter_metadata"]
    del d["system_fingerprint"]
    be, _ = chat(reply=d)
    m = be.answer(PROMPT).meta
    for k in ("cost", "prompt_tokens", "completion_tokens", "reasoning_tokens", "system_fingerprint"):
        assert k not in m
    assert m["provider"] is None                       # unknown served provider is explicit (drift check halts)


# ------------------------------------------------------------------------------------------ meta (v3 reasoning contract)
def _meta_with(choice_over=None, msg_over=None):
    d = copy.deepcopy(CHAT_OK)
    d["choices"][0].update(choice_over or {})
    d["choices"][0]["message"].update(msg_over or {})
    return chat(reply=d)[0].answer(PROMPT).meta


def test_finish_reasons_are_recorded_as_strings():
    m = _meta_with({"finish_reason": "length", "native_finish_reason": "MAX_TOKENS"})
    assert m["finish_reason"] == "length" and m["native_finish_reason"] == "MAX_TOKENS"
    assert chat()[0].answer(PROMPT).meta["finish_reason"] == "stop"


@pytest.mark.parametrize("val", [None, 3, ["stop"], {"a": 1}, True])
def test_finish_reasons_absent_or_non_string_are_omitted_not_none(val):
    m = _meta_with({"finish_reason": val, "native_finish_reason": val})
    assert "finish_reason" not in m and "native_finish_reason" not in m
    d = copy.deepcopy(CHAT_OK)
    del d["choices"][0]["finish_reason"]
    m = chat(reply=d)[0].answer(PROMPT).meta
    assert "finish_reason" not in m and "native_finish_reason" not in m


def test_reasoning_present_is_always_written_and_false_for_a_plain_reply():
    m = chat()[0].answer(PROMPT).meta
    assert m["reasoning_present"] is False
    d = copy.deepcopy(CHAT_OK)
    d["usage"] = {}
    del d["choices"][0]["finish_reason"]
    m = chat(reply=d)[0].answer(PROMPT).meta                       # even with nothing else reported
    assert m["reasoning_present"] is False
    r = CapabilityManager(chat()[0]).grant("t1").ask(PROMPT)       # and it survives the manager's JSON copy
    assert r.meta["reasoning_present"] is False


@pytest.mark.parametrize("msg_over, expected", [
    ({"reasoning": "Let me think about the bids."}, True),
    ({"reasoning": ""}, False),
    ({"reasoning": None}, False),
    ({"reasoning": []}, False),
    ({"reasoning": {}}, False),
    ({"reasoning": 7}, True),                                      # fail-closed: a malformed value counts as present
    ({"reasoning": 0}, True),
    ({"reasoning": False}, True),
    ({"reasoning": {"text": "t"}}, True),
    ({"reasoning": ["t"]}, True),
    ({"reasoning_content": "Let me think."}, True),               # the alternative field name
    ({"reasoning_content": ""}, False),
    ({"reasoning_content": None}, False),
    ({"reasoning_content": 1}, True),
    # 0.2.5: an opaque signature alone, with reasoning_tokens reported as 0 (CHAT_OK reports 0), is not reasoning
    ({"reasoning_details": [{"type": "reasoning.encrypted", "data": "xyz"}]}, False),
    ({"reasoning_details": []}, False),
    ({"reasoning_details": None}, False),
    ({"reasoning_details": {}}, False),
    ({"reasoning_details": {"type": "reasoning.text"}}, True),     # non-empty of any type
    ({"reasoning_details": "opaque"}, True),
    ({"reasoning": "", "reasoning_details": [{"type": "reasoning.text", "text": "t"}]}, True),
    ({"content": "<think>hmm</think>1"}, True),
    ({"content": "<THINK>\nhmm"}, True),                          # case-insensitive, unclosed tag
    ({"content": "think 1"}, False),
    ({"content": None}, False),
    ({"content": [{"type": "text", "text": "1"}]}, False),
    ({"content": [{"type": "text", "text": "1"}, {"type": "reasoning", "text": "t"}]}, True),
    ({"content": [{"type": "Thinking", "thinking": "t"}]}, True),
    ({"content": [{"type": "redacted_thinking", "data": "x"}]}, True),
    ({"content": [{"type": "text", "text": "<think>t"}]}, True),
    ({"content": ["1", 2, None]}, False),
])
def test_reasoning_present_variants(msg_over, expected):
    m = _meta_with(msg_over=msg_over)
    assert m["reasoning_present"] is expected
    assert "reasoning" not in m and "reasoning_details" not in m   # the raw fields are never stored


SIG = {"type": "reasoning.encrypted", "data": "opaque", "format": "google-gemini-v1", "index": 0, "id": "r1"}


def _meta_rt(msg_over, reasoning_tokens="absent"):
    """CHAT_OK with the message fields replaced and reasoning_tokens set ("absent": not reported at all)."""
    d = copy.deepcopy(CHAT_OK)
    d["choices"][0]["message"].update(msg_over)
    if reasoning_tokens == "absent":
        del d["usage"]["completion_tokens_details"]
    else:
        d["usage"]["completion_tokens_details"] = {"reasoning_tokens": reasoning_tokens}
    return chat(reply=d)[0].answer(PROMPT).meta


def test_v025_a_signature_alone_with_zero_reasoning_tokens_is_not_reasoning():
    """Gemini 3.x at Google Vertex returns a thought signature (reasoning.encrypted) with reasoning off and 0
    reasoning tokens (Experiment 1's halt of 21 Oct 2026). That alone is not reasoning; it is recorded."""
    m = _meta_rt({"reasoning_details": [SIG]}, 0)
    assert m["reasoning_present"] is False and m["reasoning_signature_only"] is True and m["reasoning_tokens"] == 0
    m = _meta_rt({"reasoning_details": [SIG, dict(SIG, index=1)], "reasoning": None, "reasoning_content": ""}, 0)
    assert m["reasoning_present"] is False and m["reasoning_signature_only"] is True
    m = chat()[0].answer(PROMPT).meta                                 # a plain reply: the key is absent
    assert m["reasoning_present"] is False and "reasoning_signature_only" not in m


@pytest.mark.parametrize("msg_over, rt", [
    ({"reasoning_details": [SIG]}, "absent"),                         # the count is not reported
    ({"reasoning_details": [SIG]}, 3),                                # it reasoned
    ({"reasoning_details": [SIG]}, True),                             # a bool is not a count
    ({"reasoning_details": [SIG]}, -1),                               # an invalid count is dropped, so unreported
    ({"reasoning_details": [SIG]}, "0"),                              # a string is not a count
    ({"reasoning_details": [dict(SIG, text="t")]}, 0),                # readable text beside the signature
    ({"reasoning_details": [dict(SIG, summary="s")]}, 0),             # a summary is reasoning content
    ({"reasoning_details": [dict(SIG, text="")]}, 0),                 # any text key at all
    ({"reasoning_details": [dict(SIG, content="c")]}, 0),             # any key outside the allowlist
    ({"reasoning_details": [dict(SIG, thinking="t")]}, 0),
    ({"reasoning_details": [dict(SIG, signature="s")]}, 0),
    ({"reasoning_details": [SIG, {"type": "reasoning.text", "text": "t"}]}, 0),
    ({"reasoning_details": [SIG, {"type": "reasoning.summary", "summary": "s"}]}, 0),
    ({"reasoning_details": [SIG, "opaque"]}, 0),                      # a non-dict entry
    ({"reasoning_details": [{"type": "reasoning.text", "text": "t"}]}, 0),
    ({"reasoning_details": {"type": "reasoning.encrypted"}}, 0),      # not a list
    ({"reasoning_details": "opaque"}, 0),
    ({"reasoning_details": [SIG], "reasoning": "Let me think."}, 0),  # reasoning text beside it
    ({"reasoning_details": [SIG], "reasoning_content": "t"}, 0),
    ({"reasoning_details": [SIG], "content": "<think>x</think>7"}, 0),
    ({"reasoning_details": [SIG], "content": [{"type": "text", "text": "7"}]}, 0),   # list content: no exemption
])
def test_v025_everything_else_still_counts_as_reasoning(msg_over, rt):
    m = _meta_rt(msg_over, rt)
    assert "reasoning_signature_only" not in m
    assert m["reasoning_present"] is True


def test_served_provider_falls_back_to_selected_endpoint_and_summary():
    d = copy.deepcopy(CHAT_OK)
    d["openrouter_metadata"] = {"endpoints": {"available": [{"provider": "Groq", "selected": False},
                                                            {"provider": "DeepInfra", "selected": True}]}}
    assert chat(reply=d)[0].answer(PROMPT).meta["provider"] == "DeepInfra"
    d["openrouter_metadata"] = {"summary": "available=2, selected=Novita"}
    assert chat(reply=d)[0].answer(PROMPT).meta["provider"] == "Novita"


def test_null_content_becomes_empty_reply():
    d = copy.deepcopy(CHAT_OK)
    d["choices"][0]["message"]["content"] = None
    assert chat(reply=d)[0].answer(PROMPT) == ""


# ------------------------------------------------------------------------------------------ errors and the key
@pytest.mark.parametrize("reply,status", [
    ({"error": {"code": 404, "message": "No allowed providers are available for the selected model."}}, 404),
    ({"error": {"code": 401, "message": f"bad key {FAKE_KEY}"}}, 401),
    ("<html>gateway</html>", 502),
    ({"choices": []}, 200),
    (TimeoutError(f"timed out Bearer {FAKE_KEY}"), 200),
])
def test_errors_map_to_backend_unavailable_and_never_carry_the_key(reply, status):
    be, _ = chat(reply=reply, status=status)
    with pytest.raises(OR.BackendError) as ei:
        be.answer(PROMPT)
    assert FAKE_KEY not in str(ei.value)
    r = CapabilityManager(be).grant("a").ask(PROMPT)
    assert not r.is_ok and r.error.kind == AskError.BACKEND_UNAVAILABLE and FAKE_KEY not in repr(r.error)


def test_key_absent_from_repr_and_str_and_env_fallback(monkeypatch):
    be, t = chat()
    assert FAKE_KEY not in repr(be) and FAKE_KEY not in str(be)
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-env-key")
    be2 = OR.ChatBackend.from_profile(PROFILE, transport=t, endpoint_snapshot=snap())
    be2.answer(PROMPT)
    assert t.calls[-1]["key"] == "sk-env-key" and "sk-env-key" not in repr(be2)


def test_default_transport_without_a_key_refuses_before_spawning(monkeypatch):
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    be = OR.ChatBackend.from_profile(PROFILE, endpoint_snapshot=snap())
    with pytest.raises(OR.BackendError, match="no OpenRouter key"):
        be.answer(PROMPT)


def test_curl_transport_keeps_the_key_off_argv(monkeypatch):
    seen = {}

    class R:
        returncode = 0
        stdout = json.dumps(CHAT_OK) + "\n200"
        stderr = ""

    def fake_run(argv, input=None, capture_output=None, text=None):
        seen["argv"], seen["input"] = argv, input
        return R()
    monkeypatch.setattr(OR.subprocess, "run", fake_run)
    be = OR.ChatBackend.from_profile(PROFILE, key=FAKE_KEY, endpoint_snapshot=snap())
    assert be.answer(PROMPT) == "1"
    assert all(FAKE_KEY not in a for a in seen["argv"]) and FAKE_KEY in seen["input"]
    assert "X-OpenRouter-Metadata: enabled" in seen["argv"] and "--config" in seen["argv"]


# ------------------------------------------------------------------------------------------ Jev
def jev(profile=JEV_PROFILE, reply=JEV_OK):
    t = Transport(reply)
    return OR.JevBackend.from_profile(profile, key=FAKE_KEY, transport=t, endpoint_snapshot=JEV_SNAP), t


def test_jev_request_sends_the_whole_prompt_and_the_frozen_instruction():
    long_prompt = PROMPT.replace("You are a buyer.", "You are a buyer. " + "x" * 5000)
    be, t = jev()
    be.answer(long_prompt)
    b = t.calls[0]["body"]
    assert t.calls[0]["url"] == OR.DECISIONS_URL and b["model"] == "typesafe/jev-1.13"
    assert b["state"] == long_prompt                       # never truncated
    q = b["questions"]["choice"]
    assert q == {"type": "choice", "instructions": JEV_PROFILE["jev_instruction"],
                 "criteria": {"0": "bid 10, you earn 90", "1": "bid 15, you earn 85", "2": "bid 20, you earn 80"}}
    assert t.calls[0]["headers"] == {}


def test_jev_effective_settings_are_exactly_what_is_sent():
    be, t = jev()
    be.answer(PROMPT)
    sent = t.calls[0]["body"]
    eff = be.effective_settings()["request"]
    assert eff == {"model": sent["model"],
                   "questions": {"choice": {k: v for k, v in sent["questions"]["choice"].items() if k != "criteria"}}}
    assert set(sent) == {"model", "state", "questions"}


def test_jev_meta_records_distribution_draw_and_input_billed_cost():
    be, _ = jev()
    r = CapabilityManager(be).grant("t").ask(PROMPT)
    assert r.is_ok and r.value == "2"
    m = r.meta
    assert m["distribution"] == {"0": 0.1, "1": 0.2, "2": 0.7} and m["draw"] == "2" and m["confidence"] == 0.7
    assert m["provider"] == "TypeSafe" and m["model"] == "typesafe/jev-1.13-20260917"
    assert m["prompt_tokens"] == 300 and m["completion_tokens"] == 0 and m["cost"] == pytest.approx(1.26e-05)
    assert m["provider_requested"] == "typesafe" and m["generation_id"] == "dec-9" and "latency_ms" not in m


@pytest.mark.parametrize("profile,why", [
    (dict(JEV_PROFILE, temperature=0.5), "temperature"),
    (dict(JEV_PROFILE, max_tokens=8), "max_tokens"),
    ({k: v for k, v in JEV_PROFILE.items() if k != "jev_instruction"}, "jev_instruction"),
    (dict(JEV_PROFILE, jev_instruction="  "), "jev_instruction"),
    (dict(JEV_PROFILE, reasoning={"effort": "none"}), "unknown profile key"),
])
def test_jev_profile_mismatch(profile, why):
    with pytest.raises(OR.ProfileMismatch, match=why):
        jev(profile)


@pytest.mark.parametrize("prompt", ["no options here", "1: a\n2: b", "0: a\n0: b", "0: a\n2: c"])
def test_jev_refuses_malformed_option_lists_before_calling(prompt):
    be, t = jev()
    with pytest.raises(OR.BackendError):
        be.answer(prompt)
    assert t.calls == []


def test_jev_missing_choice_is_an_error():
    be, _ = jev(reply={"answers": {}, "usage": {}})
    with pytest.raises(OR.BackendError):
        be.answer(PROMPT)


def test_public_helpers_and_prices():
    s = snap(pricing={"prompt": "0.00000002", "completion": "0.00000004"})
    assert OR.endpoint_prices(s, "deepinfra/fp8") == pytest.approx((0.02, 0.04))
    assert OR.pinned_endpoint(OR.snapshot_data(s), "deepinfra")["tag"] == "deepinfra/fp8"
    assert OR.scrub(f"Bearer {FAKE_KEY} and {FAKE_KEY}", FAKE_KEY).count(FAKE_KEY) == 0
    for name in ("parse_options", "served_provider", "endpoint_prices", "scrub"):
        assert name in OR.__all__
