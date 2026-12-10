"""K3 regression tests (offline, zero spend): Kevin's red-team round 6–7 findings closed at the source in
augment/backends/openrouter.py — F1 prices, F2 invalid usage, F3 Jev replies outside the criteria, F4 deep copy.

Each finding has a test that fails at `harness-a12-v1` and passes now; well-formed replies keep a `meta` that is
byte-identical to the tag's (checked against the tag's own module, loaded from git) plus exactly the two K1
digests `params_digest` and `context_digest`, and, for a chat reply, the harness-a12-v3 fields: `finish_reason` and
`native_finish_reason` when reported, and `reasoning_present` always (a Jev reply carries none of them)."""
import copy
import importlib.util
import json
import subprocess
import sys

import pytest

from augment.backends import openrouter as OR
from baseagent.production.decider import invalid_response
from test_openrouter_backend import (CHAT_OK, FAKE_KEY, JEV_OK, JEV_PROFILE, JEV_SNAP, PROFILE, PROMPT,
                                           Transport, chat, snap)

ECHOED = "sk-or-v1-ECHOED-SECRET-abcdef0123456789"


def jev(reply=JEV_OK, profile=JEV_PROFILE):
    t = Transport(reply)
    return OR.JevBackend.from_profile(profile, key=FAKE_KEY, transport=t, endpoint_snapshot=JEV_SNAP), t


def priced(**pricing):
    return snap(pricing=pricing)


# ------------------------------------------------------------------------------------------ F1 prices
def test_valid_prices_read_as_before():
    s = priced(prompt="0.00000002", completion="0.00000004", discount=0)
    assert OR.endpoint_prices(s, "deepinfra/fp8") == pytest.approx((0.02, 0.04))
    assert OR.endpoint_tariff(s, "deepinfra/fp8") == pytest.approx({"prompt": 2e-8, "completion": 4e-8, "discount": 0})


@pytest.mark.parametrize("pricing", [
    {"completion": "0.00000004"},                                  # prompt absent (was read as 0)
    {"prompt": "0.00000002"},                                      # completion absent
    {"prompt": "-0.00000002", "completion": "0.00000004"},         # negative string
    {"prompt": -2e-8, "completion": 4e-8},                         # negative number
    {"prompt": "nan", "completion": "0.00000004"},
    {"prompt": "inf", "completion": "0.00000004"},
    {"prompt": float("inf"), "completion": 4e-8},
    {"prompt": "free", "completion": "0.00000004"},
    {"prompt": True, "completion": "0.00000004"},
    {"prompt": "0.00000002", "completion": "0.00000004", "web_search": "-1"},   # every component is checked
])
def test_invalid_prices_fail_closed(pricing):
    with pytest.raises(OR.ProfileMismatch):
        OR.endpoint_prices(snap(pricing=pricing), "deepinfra/fp8")


def test_no_pricing_fails_closed():
    with pytest.raises(OR.ProfileMismatch):
        OR.endpoint_tariff(snap(), "deepinfra/fp8")


def test_real_snapshots_all_have_valid_tariffs():
    for slug, pin in (("meta-llama/llama-3.1-8b-instruct", "deepinfra/fp8"), ("typesafe/jev-1.13", "typesafe"),
                      ("mistralai/mistral-nemo", "deepinfra/fp8"), ("openai/gpt-5-nano", "openai/flex"),
                      ("openai/gpt-5-nano", "openai"), ("anthropic/claude-haiku-4.5", "anthropic")):
        t = OR.endpoint_tariff(OR.load_snapshot(slug), pin)
        assert t["prompt"] >= 0 and t["completion"] >= 0


# ------------------------------------------------------------------------------------------ F2 invalid usage
def _chat_meta(usage):
    be, _ = chat(reply=dict(CHAT_OK, usage=usage))
    return be.answer(PROMPT).meta


def test_kevin_examples_are_named_not_dropped_silently():
    m = _chat_meta({"prompt_tokens": 1.5, "completion_tokens": 1, "cost": "0.01"})
    assert m["usage_invalid"] == ["cost", "prompt_tokens"]
    assert "prompt_tokens" not in m and "cost" not in m and m["completion_tokens"] == 1


@pytest.mark.parametrize("cost", [float("nan"), float("inf"), -1e-6])
def test_non_finite_or_negative_cost_is_invalid_not_stored(cost):
    m = _chat_meta({"prompt_tokens": 10, "completion_tokens": 1, "cost": cost})
    assert m["usage_invalid"] == ["cost"] and "cost" not in m


def test_negative_bool_and_nested_token_counts_are_invalid():
    m = _chat_meta({"prompt_tokens": -1, "completion_tokens": True,
                    "completion_tokens_details": {"reasoning_tokens": "3"}})
    assert m["usage_invalid"] == ["completion_tokens", "prompt_tokens", "reasoning_tokens"]


def test_absent_or_null_usage_is_missing_not_invalid():
    for usage in ({}, {"prompt_tokens": None, "cost": None}):
        m = _chat_meta(usage)
        assert "usage_invalid" not in m and "cost" not in m and "prompt_tokens" not in m
    be, _ = chat(reply={k: v for k, v in CHAT_OK.items() if k != "usage"})
    assert "usage_invalid" not in be.answer(PROMPT).meta


def test_non_dict_usage_is_invalid():
    assert _chat_meta("lots")["usage_invalid"] == ["usage"]


def test_jev_invalid_usage_uses_meta_field_names():
    r = dict(JEV_OK, usage={"input_tokens": 3.0, "output_tokens": 0, "cost": "x"})
    m = jev(reply=r)[0].answer(PROMPT).meta
    assert m["usage_invalid"] == ["cost", "prompt_tokens"] and m["completion_tokens"] == 0


# ------------------------------------------------------------------------------------------ F3 Jev replies
def _jev_answer(**choice_over):
    r = copy.deepcopy(JEV_OK)
    r["answers"]["choice"].update(choice_over)
    return jev(reply=r)[0].answer(PROMPT)


def _nowhere(reply, value):
    assert value not in str(reply) and value not in json.dumps(reply.meta)


def test_echoed_key_in_the_distribution_is_dropped():
    rep = _jev_answer(probabilities={"0": 0.1, ECHOED: 0.9})
    assert rep.meta["reply_invalid"] == ["distribution"] and "distribution" not in rep.meta
    assert str(rep) == "2"                              # the choice itself is valid
    _nowhere(rep, ECHOED)


def test_choice_outside_the_criteria_gives_an_empty_unusable_reply():
    rep = _jev_answer(choice=ECHOED)
    assert str(rep) == "" and rep.meta["draw"] == "" and rep.meta["reply_invalid"] == ["choice"]
    _nowhere(rep, ECHOED)


def test_choice_outside_the_criteria_is_not_an_infrastructure_error():
    rep = _jev_answer(choice="7")                       # the prompt offers 0..2
    assert str(rep) == "" and "choice" in rep.meta["reply_invalid"]


@pytest.mark.parametrize("probs", [{"0": float("nan")}, {"0": 1.5}, {"0": -0.1}, {"0": True},
                                   [0.1, 0.2, 0.7], {"0": "0.5"}])
def test_invalid_probabilities_are_marked(probs):
    rep = _jev_answer(probabilities=probs)
    assert rep.meta["reply_invalid"] == ["distribution"] and "distribution" not in rep.meta


def test_invalid_confidence_is_marked():
    rep = _jev_answer(confidence=float("inf"))
    assert rep.meta["reply_invalid"] == ["confidence"] and "confidence" not in rep.meta


def test_integer_choice_matching_an_option_is_accepted():
    rep = _jev_answer(choice=1)
    assert str(rep) == "1" and "reply_invalid" not in rep.meta


def test_missing_choice_is_still_an_infrastructure_error_and_names_no_value():
    r = copy.deepcopy(JEV_OK)
    del r["answers"]["choice"]["choice"]
    with pytest.raises(OR.BackendError) as e:
        jev(reply=r)[0].answer(PROMPT)
    assert ECHOED not in str(e.value)


# ------------------------------------------------------------------------------------------ F4 deep copy
def test_nested_profile_values_are_not_shared_with_the_caller():
    prof = dict(PROFILE, reasoning={"effort": "low"})
    be = OR.ChatBackend.from_profile(prof, key=FAKE_KEY, transport=Transport(CHAT_OK),
                                     endpoint_snapshot=snap(supported_parameters=["max_tokens", "temperature",
                                                                                  "reasoning"]))
    before = be.build_request(PROMPT)
    prof["reasoning"]["effort"] = "high"
    assert be.profile["reasoning"] == {"effort": "low"}          # was shared at the tag (shallow copy)
    assert be.build_request(PROMPT) == before
    got = be.profile
    got["reasoning"]["effort"] = "high"                            # the accessor hands out a copy too
    assert be.profile["reasoning"] == {"effort": "low"}


def test_non_json_profile_values_fail_closed():
    with pytest.raises(OR.ProfileMismatch):
        OR.ChatBackend.from_profile(dict(PROFILE, temperature=float("nan")), key=FAKE_KEY,
                                    transport=Transport(CHAT_OK), endpoint_snapshot=snap())


# ------------------------------------------------------------------------------------------ byte-identity vs the tag
def _tag_module(tag="harness-a12-v1"):
    try:
        src = subprocess.run(["git", "show", f"{tag}:augment/backends/openrouter.py"], check=True,
                             capture_output=True, text=True).stdout
    except (subprocess.CalledProcessError, FileNotFoundError):
        pytest.skip(f"tag {tag} not available in this checkout")
    spec = importlib.util.spec_from_loader("openrouter_at_tag", loader=None)
    mod = importlib.util.module_from_spec(spec)
    mod.__file__ = OR.__file__                                     # the tag module hashes its own file at import
    exec(compile(src, "openrouter_at_tag.py", "exec"), mod.__dict__)
    return mod


def _meta(mod, cls, profile, snapshot, reply):
    be = getattr(mod, cls).from_profile(profile, key=FAKE_KEY, transport=Transport(reply), endpoint_snapshot=snapshot)
    r = be.answer(PROMPT)
    return str(r), dict(r.meta), be


_WELL_FORMED = [
    ("ChatBackend", PROFILE, snap(), CHAT_OK),
    ("ChatBackend", PROFILE, snap(), {k: v for k, v in CHAT_OK.items() if k not in ("usage", "system_fingerprint")}),
    ("JevBackend", JEV_PROFILE, JEV_SNAP, JEV_OK),
    ("JevBackend", JEV_PROFILE, JEV_SNAP, dict(JEV_OK, usage={})),
]
_V3 = ("finish_reason", "native_finish_reason", "reasoning_present")


def _check_v3_fields(cls, ours, reply):
    """The v3 chat fields, by key AND by value: `finish_reason` is the fixture's own, `reasoning_present` is False
    (none of the well-formed fixtures carries reasoning); a Jev reply carries none of them."""
    added = [k for k in ours if k in _V3]
    if cls == "ChatBackend":
        assert added == ["finish_reason", "reasoning_present"]
        assert ours["finish_reason"] == reply["choices"][0]["finish_reason"]
        assert ours["reasoning_present"] is False
    else:
        assert added == []


@pytest.mark.parametrize("cls,profile,snapshot,reply", _WELL_FORMED)
def test_well_formed_replies_keep_the_tag_meta_byte_identical(cls, profile, snapshot, reply):
    """K1 (K6-D3b, always on): `meta` is the tag's meta, byte-identical and in the same order, PLUS exactly
    `params_digest` and `context_digest` appended at the end. v3: a chat reply also carries exactly the v3 fields
    (`finish_reason` when reported, `reasoning_present` always); a Jev reply carries none of them."""
    tag = _tag_module()
    text, ours, be = _meta(OR, cls, profile, snapshot, reply)
    tag_text, theirs, _ = _meta(tag, cls, profile, snapshot, reply)
    assert text == tag_text
    _check_v3_fields(cls, ours, reply)
    ours_v1 = {k: v for k, v in ours.items() if k not in _V3}
    assert list(ours_v1) == list(theirs) + ["params_digest", "context_digest"]
    assert ours["params_digest"] == be.params_digest and ours["context_digest"] == be.context_digest
    stripped = {k: v for k, v in ours_v1.items() if k not in ("params_digest", "context_digest")}
    assert json.dumps(stripped, sort_keys=False) == json.dumps(theirs, sort_keys=False)


@pytest.mark.parametrize("cls,profile,snapshot,reply", _WELL_FORMED)
def test_well_formed_replies_are_the_v2_tag_meta_plus_exactly_the_v3_fields(cls, profile, snapshot, reply):
    """v3 against the immediate predecessor `harness-a12-v2` (c748d41): with the v3 fields removed, `meta` is the v2
    tag's meta byte-identical, in the same order, digests included (the tag module is loaded with this module's
    `__file__`, so it hashes the same source and computes the same `context_digest`)."""
    tag = _tag_module("harness-a12-v2")
    text, ours, _ = _meta(OR, cls, profile, snapshot, reply)
    tag_text, theirs, _ = _meta(tag, cls, profile, snapshot, reply)
    assert text == tag_text
    _check_v3_fields(cls, ours, reply)
    stripped = {k: v for k, v in ours.items() if k not in _V3}
    assert json.dumps(stripped, sort_keys=False) == json.dumps(theirs, sort_keys=False)


# ------------------------------------------------------------------------------------------ 0.2.8 long-prompt tiers
# Jim Caton, 3 Nov 2026: a pricing `overrides` tier list is checked for well-formedness, every call is priced at the
# base rate, and any call whose prompt could reach the lowest tier's threshold is refused (fail-closed).
BASE = {"prompt": "0.0000001", "completion": "0.0000005"}
TIER = {"min_prompt_tokens": 272000, "prompt": "0.0000002", "completion": "0.00000075", "input_cache_read": "0.00000002"}


def tiered(*tiers, floor=None):
    t = list(tiers) or [dict(TIER, min_prompt_tokens=floor) if floor is not None else TIER]
    return snap(pricing=dict(BASE, overrides=t))


def test_a_well_formed_tier_list_is_not_a_priced_component():
    s = tiered(TIER, dict(TIER, min_prompt_tokens=128000))
    assert OR.endpoint_tariff(s, "deepinfra/fp8") == pytest.approx({"prompt": 1e-7, "completion": 5e-7})
    assert OR.endpoint_prices(s, "deepinfra/fp8") == pytest.approx((0.1, 0.5))
    assert OR.endpoint_tier_floor(s, "deepinfra/fp8") == 128000                       # the LOWEST threshold


def test_no_tiers_no_floor():
    assert OR.endpoint_tier_floor(priced(**BASE), "deepinfra/fp8") is None
    assert OR.endpoint_tier_floor(snap(), "deepinfra/fp8") is None                     # no pricing at all
    for slug, pin in (("meta-llama/llama-3.1-8b-instruct", "deepinfra/fp8"), ("openai/gpt-4.1-mini", "openai")):
        assert OR.endpoint_tier_floor(OR.load_snapshot(slug), pin) is None


def test_the_luna_snapshot_validates_with_its_272k_floor():
    s = OR.load_snapshot("openai/gpt-6-luna")
    assert OR.endpoint_prices(s, "openai") == pytest.approx((0.1, 0.5))               # the base rate, $/M
    assert OR.endpoint_tier_floor(s, "openai") == 272000


@pytest.mark.parametrize("overrides", [
    [], {}, "272000", None,                                                            # not a non-empty list
    ["x"], [None],                                                                     # a tier that is not an object
    [dict(BASE)],                                                                      # no threshold
    [dict(BASE, min_prompt_tokens=0)], [dict(BASE, min_prompt_tokens=-1)],
    [dict(BASE, min_prompt_tokens=272000.0)], [dict(BASE, min_prompt_tokens="272000")],
    [dict(BASE, min_prompt_tokens=True)],
    [dict(TIER, prompt="-0.0000002")], [dict(TIER, completion="nan")], [dict(TIER, prompt=True)],
    [dict(TIER, input_cache_read={"x": 1})],                                           # every tier price is checked
    [TIER, "x"],                                                                       # every tier is checked
])
def test_a_malformed_tier_list_fails_closed(overrides):
    s = snap(pricing=dict(BASE, overrides=overrides))
    for fn in (OR.endpoint_tariff, OR.endpoint_prices, OR.endpoint_tier_floor):
        with pytest.raises(OR.ProfileMismatch):
            fn(s, "deepinfra/fp8")
    with pytest.raises(OR.ProfileMismatch):                                             # and the backend refuses it
        chat(snapshot=s)


def _tiered_chat(floor, reply=CHAT_OK):
    return chat(snapshot=tiered(floor=floor), reply=reply)


def test_a_prompt_that_could_reach_the_floor_is_refused_before_the_call():
    n = len(PROMPT.encode("utf-8")) + OR.TIER_MARGIN_TOKENS                            # the bound for PROMPT
    for floor in (n, n - 1, 1):                                                        # at and above the floor
        be, t = _tiered_chat(floor)
        with pytest.raises(OR.ProfileMismatch, match="long-prompt tier"):
            be.answer(PROMPT)
        with pytest.raises(OR.ProfileMismatch, match="long-prompt tier"):
            be.build_request(PROMPT)                                                   # the reservation path too
        assert t.calls == []
    be, t = _tiered_chat(n + 1)                                                        # just below: sent
    assert be.answer(PROMPT) == "1" and len(t.calls) == 1


def test_the_pre_call_bound_counts_utf8_bytes_not_characters():
    prompt = "é" * 100                                                                 # 100 characters, 200 bytes
    be, t = _tiered_chat(200 + OR.TIER_MARGIN_TOKENS)
    with pytest.raises(OR.ProfileMismatch):
        be.answer(prompt)
    assert t.calls == []


def test_a_reported_prompt_count_at_the_floor_is_a_breach_never_priced_at_base():
    floor = 100_000
    for pt in (floor, floor + 1):
        be, _ = _tiered_chat(floor, reply=dict(CHAT_OK, usage=dict(CHAT_OK["usage"], prompt_tokens=pt)))
        m = be.answer(PROMPT).meta
        assert "prompt_tokens" not in m and m["usage_invalid"] == ["prompt_tokens"]
        assert m["tier_breach"] == {"prompt_tokens": pt, "tier_floor": floor}
        assert invalid_response(m)                                                     # the coordinator halts
    be, _ = _tiered_chat(floor, reply=dict(CHAT_OK, usage=dict(CHAT_OK["usage"], prompt_tokens=floor - 1)))
    m = be.answer(PROMPT).meta
    assert m["prompt_tokens"] == floor - 1 and "usage_invalid" not in m and "tier_breach" not in m


def test_a_breach_keeps_other_invalid_fields():
    be, _ = _tiered_chat(10_000, reply=dict(CHAT_OK, usage=dict(CHAT_OK["usage"], prompt_tokens=20_000, cost=-1)))
    m = be.answer(PROMPT).meta
    assert m["usage_invalid"] == ["cost", "prompt_tokens"] and m["tier_breach"]["prompt_tokens"] == 20_000
