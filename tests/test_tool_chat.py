"""augment/backends/tool_chat.py: sealed tool calling (alignment branch; @security conditions C1-C5 of 2026-10-27)."""
import json

import pytest

from augment.backends import openrouter as OR
from augment.backends import tool_chat as TC

MANIFEST = json.load(open("experiments/harness/llm_uniformity.json"))
TOOL = {"type": "function", "function": {"name": "rng_randint", "description": "d", "parameters": {
    "type": "object", "properties": {"a": {"type": "integer"}, "b": {"type": "integer"}}, "required": ["a", "b"]}}}


def core(model):
    return [e for e in MANIFEST["models"] if e["model"] == model and e["condition"] == "core"][0]


def tprof(model="gpt-4o-mini", **kw):
    return dict(dict(core(model)["profile"], tools=[TOOL], tool_choice="auto", tool_max_tokens=48), **kw)


class Transport:
    def __init__(self, replies):
        self.replies, self.sent = list(replies), []

    def __call__(self, url, raw, headers, key, timeout):
        self.sent.append(json.loads(raw))
        return 200, json.dumps(self.replies.pop(0)).encode()


def chat(content=None, tool_calls=None):
    msg = {"content": content}
    if tool_calls is not None:
        msg["tool_calls"] = tool_calls
    return {"id": "g", "model": "m", "choices": [{"message": msg}], "usage": {"prompt_tokens": 9, "completion_tokens": 2}}


def call(args='{"a": 0, "b": 3}', cid="call_1", name="rng_randint"):
    return {"id": cid, "type": "function", "function": {"name": name, "arguments": args}}


@pytest.mark.parametrize("model", ["gpt-4o-mini", "gemini-3.1-flash-lite"])
def test_chatbackend_digests_unchanged_for_experiment1(model):
    # C1: openrouter.py is untouched, so Experiment 1's sealed digests still equal the uniformity manifest's
    e = core(model)
    b = OR.ChatBackend(e["profile"])
    assert b.params_digest == e["params_digest"]
    assert b.context_digest == e["context_digest"]


def test_chatbackend_still_refuses_tool_keys():
    with pytest.raises(OR.ProfileMismatch):
        OR.ChatBackend(tprof())


def test_no_seal_overrides():
    for cls in (TC._ToolBase, TC.OfferBackend, TC.FinishBackend):
        assert "_post" not in cls.__dict__ and "_strip_prompt" not in cls.__dict__


def test_tool_max_tokens_capped():
    with pytest.raises(OR.ProfileMismatch):
        TC.ToolChat(tprof(tool_max_tokens=65))


def test_two_shapes_sent_with_the_same_seed_and_canonical_arguments():
    t = Transport([chat(None, [call('{ "b" : 3 , "a" : 0 }')]), chat("25")])
    tc = TC.ToolChat(tprof(), transport=t)
    tc.bind_run(7)
    with tc.offer_backend.call_identity(4, 1, 2), tc.finish_backend.call_identity(4, 1, 2):
        r1 = tc.offer_backend.answer("PROMPT")
        c = tc.call(r1)
        args = TC.parse_int_args(c["arguments"])
        r2 = tc.finish_backend.answer(TC.ToolChat.finish_bundle("PROMPT", c["id"], args, 2))
    s1, s2 = t.sent
    assert s1["max_tokens"] == 48 and s2["max_tokens"] == 8 and s1["tools"] == s2["tools"] == [TOOL]
    want = OR.call_seed(7, 4, 1, 2, rule="call-identity-v1-int31")
    assert s1["seed"] == s2["seed"] == want                                     # recomputed for both requests
    assert s2["messages"][1]["tool_calls"][0]["function"] == {"name": "rng_randint", "arguments": '{"a":0,"b":3}'}
    assert s2["messages"][2] == {"role": "tool", "tool_call_id": "call_1", "content": "2"}
    assert str(r2) == "25"


@pytest.mark.parametrize("mutate", [
    lambda b: b["messages"].append({"role": "user", "content": "x"}),
    lambda b: b["tools"][0]["function"].update(name="other"),
    lambda b: b.update(max_tokens=200),
    lambda b: b.update(temperature=0.0),
    lambda b: b["messages"][1]["tool_calls"].append(dict(b["messages"][1]["tool_calls"][0])),
    lambda b: b["messages"][1]["tool_calls"][0]["function"].update(name="other"),
])
def test_drift_refused_before_the_transport(mutate):
    t = Transport([])
    tc = TC.ToolChat(tprof(), transport=t)
    tc.bind_run(7)
    with tc.finish_backend.call_identity(0, 0, 1):
        body = tc.finish_backend.build_request(TC.ToolChat.finish_bundle("P", "call_1", {"a": 0, "b": 1}, 0))
        mutate(body)
        with pytest.raises(OR.ProfileMismatch):
            tc.finish_backend._post(body)
    assert t.sent == []


@pytest.mark.parametrize("args", [
    '{"a": 0, "b": 3, "temperature": 2}', '{"a": 0, "a": 1, "b": 3}', '{"a": true, "b": 3}', '{"a": 0.0, "b": 3}',
    '{"a": "0", "b": 3}', '[0, 3]', 'not json', '{"a": 0}', "x" * 200, None])
def test_executor_refusals(args):
    with pytest.raises(TC.ToolCallError):
        TC.parse_int_args(args)


@pytest.mark.parametrize("calls", [
    [call(), call(cid="call_2")], [call(name="other")], [call(cid="x" * 65)], [call(cid="bad id!")]])
def test_bad_calls_refused(calls):
    tc = TC.ToolChat(tprof())
    with pytest.raises(TC.ToolCallError):
        tc.call(OR.Reply("", {"tool_calls": [{"id": c["id"], "name": c["function"]["name"],
                                              "arguments": c["function"]["arguments"]} for c in calls]}))


def test_key_scrubbed_from_meta():
    key = "sk-or-v1-SECRETSECRET"
    t = Transport([dict(chat("5"), id=key)])
    tc = TC.ToolChat(tprof(), key=key, transport=t)
    tc.bind_run(1)
    with tc.offer_backend.call_identity(0, 0, 1):
        r = tc.offer_backend.answer("P")
    assert key not in json.dumps(r.meta)


def test_key_scrubbed_from_tool_call_fields():
    key = "sk-or-v1-SECRETSECRET"
    t = Transport([chat(None, [call(args='{"a": 0, "b": 1, "k": "%s"}' % key, cid=key)])])
    tc = TC.ToolChat(tprof(), key=key, transport=t)
    tc.bind_run(1)
    with tc.offer_backend.call_identity(0, 0, 1):
        r = tc.offer_backend.answer("P")
    assert key not in json.dumps(r.meta)
