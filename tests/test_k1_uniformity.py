"""K1 tests (offline, zero spend): X1 deep freeze, X2 the two digests and the per-call seal, X3 the header
allowlist (augment/backends/openrouter.py), and X8 the expected-service checker (augment/backends/uniformity.py)."""
import copy
import hashlib
import json

import pytest

from augment.backends import openrouter as OR
from augment.backends import uniformity as U
from test_openrouter_backend import (CHAT_OK, FAKE_KEY, JEV_OK, JEV_PROFILE, JEV_SNAP, LLAMA, PROFILE, PROMPT,
                                     Transport, chat, snap)


def jev(reply=JEV_OK, profile=JEV_PROFILE, snapshot=JEV_SNAP):
    t = Transport(reply)
    return OR.JevBackend.from_profile(profile, key=FAKE_KEY, transport=t, endpoint_snapshot=snapshot), t


def canon(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()


# ------------------------------------------------------------------------------------------ X1 deep freeze
def test_snapshot_is_a_deep_copy_not_shared_with_the_caller():
    s = snap()
    be, _ = chat(snapshot=s)
    before = (be.params_digest, be.context_digest)
    s["response"]["data"]["endpoints"][0]["quantization"] = "fp4"
    s["response"]["data"]["endpoints"][0]["max_completion_tokens"] = 1
    be.check_profile()                                            # still checks against the frozen copy
    assert (be.params_digest, be.context_digest) == before


def test_non_json_snapshot_fails_closed():
    s = snap(max_completion_tokens=float("inf"))
    with pytest.raises(OR.ProfileMismatch, match="JSON-plain"):
        chat(snapshot=s)


def test_effective_settings_returns_fresh_copies():
    be, _ = chat()
    a = be.effective_settings()
    a["request"]["provider"]["order"].append("groq")
    a["headers"]["X-OpenRouter-Metadata"] = "x"
    b = be.effective_settings()
    assert b["request"]["provider"]["order"] == ["deepinfra/fp8"] and b["headers"] == {"X-OpenRouter-Metadata": "enabled"}


# ------------------------------------------------------------------------------------------ X2 digests
def test_params_digest_is_the_canonical_hash_of_what_is_sent_minus_the_prompt():
    be, t = chat()
    be.answer(PROMPT)
    c = t.calls[0]
    body = copy.deepcopy(c["body"])
    body["messages"][0]["content"] = OR.PROMPT_PLACEHOLDER          # N2: only the content is replaced; roles sealed
    want = hashlib.sha256(canon({"url": c["url"], "body": body, "headers": c["headers"]})).hexdigest()
    assert be.params_digest == want == be.effective_settings()["params_digest"]


def test_jev_params_digest_seals_state_and_criteria_as_placeholders():
    be, t = jev()
    be.answer(PROMPT)
    b = copy.deepcopy(t.calls[0]["body"])
    b["state"] = b["questions"]["choice"]["criteria"] = OR.PROMPT_PLACEHOLDER
    want = hashlib.sha256(canon({"url": OR.DECISIONS_URL, "body": b, "headers": {}})).hexdigest()
    assert be.params_digest == want


def test_context_digest_binds_snapshot_endpoint_quantization_and_module():
    be, _ = chat(snapshot=snap(quantization="fp8"))
    s = be._snapshot
    want = hashlib.sha256(canon({"snapshot_sha256": hashlib.sha256(canon(s)).hexdigest(),
                                 "endpoint_tags": ["deepinfra/fp8"], "quantizations": ["fp8"],
                                 "module_sha256": OR._MODULE_SHA256})).hexdigest()
    assert be.context_digest == want


def test_digests_move_only_with_what_they_cover():
    a, _ = chat()
    b, _ = chat(dict(PROFILE, temperature=0.5))                  # a sent setting changes: params only
    c, _ = chat(snapshot=snap(quantization="fp4"))               # the endpoint changes: context only
    d, _ = chat()
    assert (a.params_digest, a.context_digest) == (d.params_digest, d.context_digest)   # deterministic
    assert b.params_digest != a.params_digest and b.context_digest == a.context_digest
    assert c.params_digest == a.params_digest and c.context_digest != a.context_digest
    j, _ = jev()
    assert j.params_digest != a.params_digest


def test_every_reply_meta_carries_both_digests_and_they_are_constant():
    be, _ = chat()
    m1, m2 = be.answer(PROMPT).meta, be.answer(PROMPT + "\n").meta
    assert m1["params_digest"] == m2["params_digest"] == be.params_digest
    assert m1["context_digest"] == m2["context_digest"] == be.context_digest
    assert jev()[0].answer(PROMPT).meta["params_digest"]


def test_the_seal_refuses_a_tampered_body_before_the_transport():
    be, t = chat()
    be._settings["temperature"] = 0.2                            # drift after construction
    with pytest.raises(OR.ProfileMismatch, match="sealed"):
        be.answer(PROMPT)
    assert t.calls == []


def test_the_seal_refuses_an_extra_body_field_before_the_transport():
    class Seeded(OR.ChatBackend):
        def _request(self, prompt):
            b = super()._request(prompt)
            b["seed"] = 7                                        # a per-call field the seal does not cover
            return b
    be = Seeded.from_profile(PROFILE, key=FAKE_KEY, transport=(t := Transport(CHAT_OK)), endpoint_snapshot=snap())
    with pytest.raises(OR.ProfileMismatch):
        be.answer(PROMPT)
    assert t.calls == []


def test_the_seal_refuses_a_changed_header_value_or_url():
    be, t = chat()
    orig = OR.METADATA_HEADER["X-OpenRouter-Metadata"]
    OR.METADATA_HEADER["X-OpenRouter-Metadata"] = "disabled"
    try:
        with pytest.raises(OR.ProfileMismatch):
            be.answer(PROMPT)
    finally:
        OR.METADATA_HEADER["X-OpenRouter-Metadata"] = orig
    assert t.calls == []

    class Moved(OR.ChatBackend):
        pass
    mv = Moved.from_profile(PROFILE, key=FAKE_KEY, transport=(t2 := Transport(CHAT_OK)), endpoint_snapshot=snap())
    Moved.URL = "https://example.invalid/v1/chat/completions"
    with pytest.raises(OR.ProfileMismatch):
        mv.answer(PROMPT)
    assert t2.calls == []


# ------------------------------------------------------------------------------------------ X3 header allowlist
class WithAuth(OR.ChatBackend):
    def _headers(self):
        return {**super()._headers(), "Authorization": f"Bearer {FAKE_KEY}"}


def test_a_subclass_adding_authorization_fails_closed_and_never_echoes_the_key():
    t = Transport(CHAT_OK)
    with pytest.raises(OR.ProfileMismatch) as e:
        WithAuth.from_profile(PROFILE, key=FAKE_KEY, transport=t, endpoint_snapshot=snap())
    assert FAKE_KEY not in str(e.value) and "Bearer" not in str(e.value) and t.calls == []


def test_a_header_added_after_construction_is_refused_by_post():
    class Late(OR.ChatBackend):
        armed = False

        def _headers(self):
            h = super()._headers()
            if Late.armed:
                h["Authorization"] = f"Bearer {FAKE_KEY}"
            return h
    be = Late.from_profile(PROFILE, key=FAKE_KEY, transport=(t := Transport(CHAT_OK)), endpoint_snapshot=snap())
    Late.armed = True
    with pytest.raises(OR.ProfileMismatch) as e:
        be.answer(PROMPT)
    assert t.calls == [] and FAKE_KEY not in str(e.value)
    eff = be.effective_settings()                                # filtered even while the subclass misbehaves
    assert "Authorization" not in eff["headers"] and FAKE_KEY not in json.dumps(eff)


def test_neither_digest_nor_effective_settings_nor_meta_contains_the_key():
    for be, _ in (chat(), jev()):
        blob = json.dumps(be.effective_settings()) + be.params_digest + be.context_digest
        blob += json.dumps(be.answer(PROMPT).meta)
        assert FAKE_KEY not in blob and "Authorization" not in blob
        assert set(be.effective_settings()["headers"]) <= OR.ALLOWED_HEADERS


def test_allowlist_is_exactly_the_metadata_header():
    assert OR.ALLOWED_HEADERS == frozenset({"X-OpenRouter-Metadata"})


# ------------------------------------------------------------------------------------------ X8 uniformity
EXP = {"provider_names": ["DeepInfra"], "slug": LLAMA}


def test_expected_service_from_profile_and_snapshot():
    assert U.expected_service(PROFILE, snap()) == EXP
    assert U.expected_service(JEV_PROFILE, JEV_SNAP) == {"provider_names": ["TypeSafe"], "slug": "typesafe/jev-1.13"}
    assert U.expected_service(dict(PROFILE, provider=["deepinfra/fp8", "groq"]), snap())["provider_names"] == \
        ["DeepInfra", "Groq"]
    real = U.expected_service({"provider": "openai/flex", "slug": "openai/gpt-5-nano"},
                              OR.load_snapshot("openai/gpt-5-nano"))
    assert real == {"provider_names": ["OpenAI"], "slug": "openai/gpt-5-nano"}


@pytest.mark.parametrize("profile,snapshot", [
    (dict(PROFILE, provider="together"), snap()),                 # pin not served
    (dict(PROFILE, slug="other/model"), snap()),                  # snapshot for another model
    ({"provider": "deepinfra/fp8"}, snap()),                      # no slug
    (dict(PROFILE, provider=[]), snap()),
    (PROFILE, snap(provider_name=None)),                          # no provider_name
])
def test_expected_service_fails_closed(profile, snapshot):
    with pytest.raises(OR.ProfileMismatch):
        U.expected_service(profile, snapshot)


def test_receipt_match_including_dated_suffix():
    v = U.check_receipt({"provider": "DeepInfra", "model": LLAMA}, EXP, require_report=True)
    assert v["ok"] and v["provider"] == v["model"] == "match" and v["missing"] == v["mismatch"] == []
    v = U.check_receipt({"provider": "DeepInfra", "model": LLAMA + "-20260917"}, EXP, require_report=True)
    assert v["ok"] and v["model"] == "match"


@pytest.mark.parametrize("model", [LLAMA + "-2026091", LLAMA + "-20261345", LLAMA + "-x20260917", LLAMA + "x",
                                   "meta-llama/llama-3.1-70b-instruct", LLAMA + "-20260917-20260918"])
def test_receipt_model_mismatch(model):
    v = U.check_receipt({"provider": "DeepInfra", "model": model}, EXP, require_report=False)
    assert not v["ok"] and v["mismatch"] == ["model"]
    assert model not in json.dumps(v)                             # a served string is never echoed


def test_receipt_provider_mismatch_is_decisive_without_require_report():
    v = U.check_receipt({"provider": "Groq", "model": LLAMA}, EXP, require_report=False)
    assert not v["ok"] and v["provider"] == "mismatch"


def test_missing_report_counted_decisive_only_when_required():
    for meta in ({}, {"provider": None, "model": LLAMA}, {"provider": "", "model": None}, None):
        loose = U.check_receipt(meta, EXP, require_report=False)
        strict = U.check_receipt(meta, EXP, require_report=True)
        assert loose["ok"] and not strict["ok"]
        assert loose["counts"]["missing_report"] == len(loose["missing"]) >= 1


def test_system_fingerprint_change_is_advisory_only():
    m = {"provider": "DeepInfra", "model": LLAMA, "system_fingerprint": "fp_b"}
    v = U.check_receipt(m, EXP, require_report=True, prior_fingerprint="fp_a")
    assert v["ok"] and v["advisory"] == ["system_fingerprint_changed"] and v["counts"]["fingerprint_change"] == 1
    assert v["system_fingerprint"] == "fp_b"                       # the caller's next prior
    same = U.check_receipt(m, EXP, require_report=True, prior_fingerprint="fp_b")
    first = U.check_receipt(m, EXP, require_report=True)
    assert same["advisory"] == first["advisory"] == [] and first["counts"]["fingerprint_change"] == 0


def test_receipt_against_real_backend_meta():
    be, _ = chat()
    v = U.check_receipt(be.answer(PROMPT).meta, U.expected_service(PROFILE, snap()), require_report=True)
    assert v["ok"]
    j, _ = jev()
    v = U.check_receipt(j.answer(PROMPT).meta, U.expected_service(JEV_PROFILE, JEV_SNAP), require_report=True)
    assert v["ok"]                                                # "typesafe/jev-1.13-20260917"


def test_check_receipt_refuses_a_malformed_expectation():
    with pytest.raises(OR.ProfileMismatch):
        U.check_receipt({}, {"slug": LLAMA, "provider_names": []}, require_report=False)


def test_a_code_only_change_moves_context_digest_but_not_params_digest(monkeypatch):
    a, _ = chat()
    monkeypatch.setattr(OR, "_MODULE_SHA256", "0" * 64)
    b, _ = chat()
    assert a.params_digest == b.params_digest and a.context_digest != b.context_digest
