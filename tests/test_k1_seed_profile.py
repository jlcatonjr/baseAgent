"""K1 (K6-D3c, R15) tests, offline and zero spend: the sampling profile keys of augment/backends/openrouter.py and the
call-identity seed (`seed_policy: {"rule": "call-identity-v1"}`, `bind_run`, `call_identity`)."""
import hashlib
import json
import threading

import pytest

from augment.backends import openrouter as OR
from test_openrouter_backend import CHAT_OK, FAKE_KEY, LLAMA, PROFILE, PROMPT, Transport, chat, snap

SUP = ["max_tokens", "temperature", "top_p", "frequency_penalty", "presence_penalty", "top_k", "min_p", "seed"]
FULL = dict(PROFILE, top_p=1, frequency_penalty=0, presence_penalty=0, top_k=0, min_p=0,
            seed_policy={"rule": "call-identity-v1"})


def full(profile=FULL, **kw):
    return chat(profile, snapshot=snap(supported_parameters=SUP), **kw)


def expected_seed(run_seed, agent, period, n):
    b = json.dumps([run_seed, agent, period, n], sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
    return int.from_bytes(hashlib.sha256(b).digest()[:4], "big")


# ------------------------------------------------------------------------------------------ profile keys
def test_sampling_keys_are_sent_only_when_not_none():
    be, t = full(dict(PROFILE, top_p=0.9, frequency_penalty=0, presence_penalty=None, top_k=0, min_p=None))
    be.answer(PROMPT)
    b = t.calls[0]["body"]
    assert b["top_p"] == 0.9 and b["frequency_penalty"] == 0 and b["top_k"] == 0
    assert "presence_penalty" not in b and "min_p" not in b and "seed" not in b


@pytest.mark.parametrize("key,val", [("top_p", 0.9), ("frequency_penalty", 0), ("presence_penalty", 0),
                                     ("top_k", 0), ("min_p", 0)])
def test_a_key_the_endpoint_does_not_support_is_refused(key, val):
    with pytest.raises(OR.ProfileMismatch, match=f"does not accept {key}"):
        chat(dict(PROFILE, **{key: val}), snapshot=snap(supported_parameters=["max_tokens", "temperature"]))


def test_seed_policy_needs_endpoint_seed_support():
    with pytest.raises(OR.ProfileMismatch, match="does not accept seed"):
        chat(dict(PROFILE, seed_policy={"rule": "call-identity-v1"}),
             snapshot=snap(supported_parameters=["max_tokens", "temperature"]))


@pytest.mark.parametrize("over", [{"top_p": 1.5}, {"top_p": True}, {"frequency_penalty": 3}, {"presence_penalty": -2.5},
                                  {"top_k": -1}, {"top_k": 1.5}, {"min_p": 2}, {"seed_policy": {"rule": "h32-v1"}},
                                  {"seed_policy": {"rule": "call-identity-v1", "x": 1}}, {"seed_policy": "on"}])
def test_invalid_sampling_values_fail_closed(over):
    with pytest.raises(OR.ProfileMismatch):
        full(dict(PROFILE, **over))


def test_temperature_none_with_top_p_is_allowed():
    """Anthropic-style: the endpoint refuses temperature AND top_p together, so a manifest entry sends top_p only
    and records temperature as provider-fixed. The backend just has to allow it (no provider special case)."""
    be, t = full(dict(PROFILE, temperature=None, top_p=1))
    be.answer(PROMPT)
    b = t.calls[0]["body"]
    assert "temperature" not in b and b["top_p"] == 1


def test_profile_without_new_keys_keeps_its_digest_formula():
    be, t = chat()
    be.answer(PROMPT)
    c = t.calls[0]
    body = dict(c["body"], messages=[{"role": "user", "content": OR.PROMPT_PLACEHOLDER}])
    want = hashlib.sha256(json.dumps({"url": c["url"], "body": body, "headers": c["headers"]}, sort_keys=True,
                                     separators=(",", ":")).encode()).hexdigest()
    assert be.params_digest == want and "seed" not in c["body"]


# ------------------------------------------------------------------------------------------ R15 seed
def test_seed_is_derived_from_the_call_identity_and_recorded_in_meta():
    be, t = full()
    be.bind_run(20260930)
    with be.call_identity("buyer-3", 4, 17):
        r = be.answer(PROMPT)
    s = expected_seed(20260930, "buyer-3", 4, 17)
    assert t.calls[0]["body"]["seed"] == s == OR.call_seed(20260930, "buyer-3", 4, 17)
    assert r.meta["seed"] == s
    assert r.meta["call_identity"] == {"agent_id": "buyer-3", "period": 4, "call_number": 17}
    assert 0 <= s < 2 ** 32


def test_seed_is_deterministic_and_distinct_across_identities():
    a, ta = full()
    b, tb = full()
    a.bind_run(7)
    b.bind_run(7)
    for be in (a, b):
        for n in range(3):
            with be.call_identity(1, 0, n):
                be.answer(PROMPT)
    sa = [c["body"]["seed"] for c in ta.calls]
    assert sa == [c["body"]["seed"] for c in tb.calls] and len(set(sa)) == 3
    c, tc = full()
    c.bind_run(8)
    with c.call_identity(1, 0, 0):
        c.answer(PROMPT)
    assert tc.calls[0]["body"]["seed"] != sa[0]                      # the run seed matters


def test_resumed_run_gives_the_same_seed_for_the_same_identity():
    first, t1 = full()
    first.bind_run("run-A")
    with first.call_identity("a1", 3, 41):
        first.answer(PROMPT)
    resumed, t2 = full()                                             # a fresh process/backend after a crash
    resumed.bind_run("run-A")
    resumed.bind_run("run-A")                                        # rebinding the same seed is a no-op
    with resumed.call_identity("a1", 3, 41):                         # call number rebuilt from the journal
        resumed.answer(PROMPT)
    assert t1.calls[0]["body"]["seed"] == t2.calls[0]["body"]["seed"]
    assert first.params_digest == resumed.params_digest


def test_unbound_identity_or_run_refuses_before_the_transport():
    be, t = full()
    with pytest.raises(OR.ProfileMismatch, match="no run seed / call identity"):
        be.answer(PROMPT)                                            # nothing bound
    be.bind_run(1)
    with pytest.raises(OR.ProfileMismatch, match="call identity"):
        be.answer(PROMPT)                                            # run bound, identity not
    with pytest.raises(OR.ProfileMismatch):
        be.build_request(PROMPT)
    other, t2 = full()
    with other.call_identity("a", 0, 0):
        with pytest.raises(OR.ProfileMismatch):
            other.answer(PROMPT)                                     # identity bound, run not
    assert t.calls == [] and t2.calls == []


def test_rebinding_a_different_run_seed_is_refused():
    be, _ = full()
    be.bind_run(1)
    with pytest.raises(OR.ProfileMismatch, match="different run seed"):
        be.bind_run(2)
    for bad in (True, None, "", 1.5):
        with pytest.raises(OR.ProfileMismatch):
            full()[0].bind_run(bad)


@pytest.mark.parametrize("ident", [("", 0, 0), (True, 0, 0), ("a", -1, 0), ("a", 0, 1.0), ("a", True, 0)])
def test_invalid_call_identity_is_refused(ident):
    be, _ = full()
    with pytest.raises(OR.ProfileMismatch):
        with be.call_identity(*ident):
            pass


class TamperedSeed(OR.ChatBackend):
    __slots__ = ()

    def _post(self, body):
        body = dict(body, seed=(body.get("seed", 0) + 1) % 2 ** 32)
        return super()._post(body)


def test_a_tampered_seed_is_refused_before_the_transport():
    t = Transport(CHAT_OK)
    be = TamperedSeed.from_profile(FULL, key=FAKE_KEY, transport=t, endpoint_snapshot=snap(supported_parameters=SUP))
    be.bind_run(1)
    with be.call_identity("a", 0, 0):
        with pytest.raises(OR.ProfileMismatch, match="seed"):
            be.answer(PROMPT)
    assert t.calls == []


def test_a_seed_sent_without_a_seed_policy_breaks_the_seal():
    class Extra(OR.ChatBackend):
        __slots__ = ()

        def _request(self, prompt):
            return dict(super()._request(prompt), seed=5)
    t = Transport(CHAT_OK)
    be = Extra.from_profile(PROFILE, key=FAKE_KEY, transport=t, endpoint_snapshot=snap())
    with pytest.raises(OR.ProfileMismatch, match="sealed"):
        be.answer(PROMPT)
    assert t.calls == []


def test_the_seal_covers_the_rule_not_the_value():
    be, _ = full()
    frozen = json.loads(be._frozen)
    assert frozen["seed_policy"] == {"rule": "call-identity-v1"} and "seed" not in frozen["body"]
    plain, _ = full(dict(FULL, seed_policy=None))
    assert plain.params_digest != be.params_digest                  # the rule is in params_digest
    be.bind_run(99)
    eff = be.effective_settings()
    assert eff["run_seed"] == 99 and eff["seed_policy"] == {"rule": "call-identity-v1"}
    assert eff["params_digest"] == be.params_digest                  # run_seed is NOT in the digest


def test_call_identity_is_thread_local():
    be, t = full()
    be.bind_run(5)
    results, errors = {}, []
    barrier = threading.Barrier(4)

    def worker(agent):
        try:
            with be.call_identity(agent, 1, 2):
                barrier.wait()                                       # all identities bound at once
                results[agent] = be.answer(PROMPT).meta["seed"]
        except Exception as exc:                                     # noqa: BLE001
            errors.append(exc)

    ths = [threading.Thread(target=worker, args=(f"agent-{i}",)) for i in range(4)]
    for th in ths:
        th.start()
    for th in ths:
        th.join()
    assert not errors
    assert results == {f"agent-{i}": expected_seed(5, f"agent-{i}", 1, 2) for i in range(4)}
    with pytest.raises(OR.ProfileMismatch):                          # the main thread never had an identity
        be.answer(PROMPT)


def test_nested_identity_restores_the_outer_one():
    be, t = full()
    be.bind_run(1)
    with be.call_identity("a", 0, 0):
        with be.call_identity("a", 0, 1):
            be.answer(PROMPT)
        be.answer(PROMPT)
    assert [c["body"]["seed"] for c in t.calls] == [expected_seed(1, "a", 0, 1), expected_seed(1, "a", 0, 0)]


def test_meta_is_unchanged_without_a_seed_policy():
    be, _ = chat()
    be.bind_run(3)                                                   # binding alone changes nothing sent
    with be.call_identity("a", 0, 0):
        r = be.answer(PROMPT)
    assert "seed" not in r.meta and "call_identity" not in r.meta
    assert set(r.meta) == {"provider", "provider_requested", "model", "system_fingerprint", "prompt_tokens",
                           "completion_tokens", "reasoning_tokens", "cost", "request_bytes", "generation_id",
                           "params_digest", "context_digest", "finish_reason", "reasoning_present"}


def test_build_request_matches_the_sent_body_with_a_seed():
    be, t = full()
    be.bind_run(2)
    with be.call_identity("x", 9, 9):
        want = be.build_request(PROMPT)
        be.answer(PROMPT)
    assert t.calls[0]["body"] == want


def test_llama_real_snapshot_accepts_the_full_standard_profile():
    be = OR.ChatBackend.from_profile(dict(FULL, max_tokens=8), key=None, transport=lambda *a: (0, b""))
    assert be.effective_settings()["request"]["top_k"] == 0 and be.profile["slug"] == LLAMA


# ------------------------------------------------------------------------------------------ the int31 seed rule
INT31 = dict(FULL, seed_policy={"rule": "call-identity-v1-int31"})


def test_call_seed_v1_is_byte_identical_to_the_pre_int31_formula():
    """`call-identity-v1` is unchanged by the int31 rule: the default and the explicit rule give the old value, which
    can be >= 2**31 (the P3 probe's gemini seeds, run seed 20261002, identity (model, 0, n))."""
    for n, want in ((0, 3700680798), (1, 4232715356)):
        got = OR.call_seed(20261002, "gemini-2.5-flash-lite", 0, n)
        assert got == OR.call_seed(20261002, "gemini-2.5-flash-lite", 0, n, rule="call-identity-v1")
        assert got == want == expected_seed(20261002, "gemini-2.5-flash-lite", 0, n) and got >= 2 ** 31


def test_call_seed_int31_masks_the_top_bit_of_v1():
    for ident in [(20261002, "gemini-2.5-flash-lite", 0, n) for n in range(4)] + \
                 [(r, f"agent-{r}", r % 7, 3 * r) for r in range(200)] + [("run-é ", "käufer-\U0001F600", 0, 0)]:
        v1 = OR.call_seed(*ident)
        s = OR.call_seed(*ident, rule="call-identity-v1-int31")
        assert s == v1 & 0x7FFFFFFF and 0 <= s < 2 ** 31
    assert OR.call_seed(20261002, "gemini-2.5-flash-lite", 0, 0, rule="call-identity-v1-int31") == 1553197150


@pytest.mark.parametrize("rule", ["h32-v1", "call-identity-v2", "", None, "CALL-IDENTITY-V1"])
def test_call_seed_refuses_an_unknown_rule(rule):
    with pytest.raises(ValueError, match="unknown seed rule"):
        OR.call_seed(1, "a", 0, 0, rule=rule)


def test_the_int31_rule_is_a_declared_seed_rule():
    assert OR.SEED_RULES == {"call-identity-v1", "call-identity-v1-int31"}


def test_an_int31_profile_validates_and_sends_seeds_below_2_31():
    be, t = full(INT31)
    be.bind_run(20261002)
    for n in range(4):
        with be.call_identity("gemini-2.5-flash-lite", 0, n):
            r = be.answer(PROMPT)
        want = OR.call_seed(20261002, "gemini-2.5-flash-lite", 0, n, rule="call-identity-v1-int31")
        assert t.calls[-1]["body"]["seed"] == r.meta["seed"] == want < 2 ** 31
        assert want == OR.call_seed(20261002, "gemini-2.5-flash-lite", 0, n) & 0x7FFFFFFF


def test_the_int31_rule_is_sealed_and_moves_params_digest():
    be, _ = full(INT31)
    v1, _ = full()
    assert json.loads(be._frozen)["seed_policy"] == {"rule": "call-identity-v1-int31"}
    assert be.params_digest != v1.params_digest and be.context_digest == v1.context_digest


def test_an_int31_profile_refuses_a_v1_seed_before_the_transport():
    """The recomputation uses the profile's rule: an unmasked (v1) seed on an int31 profile is a tampered seed."""
    class V1Seed(OR.ChatBackend):
        __slots__ = ()

        def _post(self, body):
            ident = self._bound_identity()
            return super()._post(dict(body, seed=OR.call_seed(self._run_seed, *ident)))
    t = Transport(CHAT_OK)
    be = V1Seed.from_profile(INT31, key=FAKE_KEY, transport=t, endpoint_snapshot=snap(supported_parameters=SUP))
    be.bind_run(20261002)
    with be.call_identity("gemini-2.5-flash-lite", 0, 0):           # v1 seed 3700680798 != int31 seed 1553197150
        with pytest.raises(OR.ProfileMismatch, match="seed"):
            be.answer(PROMPT)
    assert t.calls == []
