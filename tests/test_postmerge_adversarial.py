"""Post-merge @adversarial fixes (offline, zero spend) on augment/backends/openrouter.py:
B1 (`curl -q` first: no ~/.curlrc can alter a sealed request), N2 (the seal covers the message structure),
N5 (the call identity is context-local: per thread AND per asyncio task) and N6 (the key scrub is recursive)."""
import asyncio
import json

import pytest

from augment.backends import openrouter as OR
from test_k1_seed_profile import FULL, expected_seed, full
from test_openrouter_backend import CHAT_OK, FAKE_KEY, JEV_PROFILE, JEV_SNAP, PROFILE, PROMPT, Transport, chat, snap


# ------------------------------------------------------------------------------------------ B1
class _R:
    returncode = 0
    stdout = json.dumps(CHAT_OK) + "\n200"
    stderr = ""


def test_curl_argv_starts_with_q(monkeypatch):
    seen = []
    monkeypatch.setattr(OR.subprocess, "run", lambda argv, **kw: seen.append(argv) or _R())
    be = OR.ChatBackend.from_profile(PROFILE, key=FAKE_KEY, endpoint_snapshot=snap())
    assert be.answer(PROMPT) == "1"
    jb = OR.JevBackend.from_profile(JEV_PROFILE, key=FAKE_KEY, endpoint_snapshot=JEV_SNAP)
    monkeypatch.setattr(OR.subprocess, "run", lambda argv, **kw: seen.append(argv) or type(
        "R", (), {"returncode": 0, "stderr": "", "stdout": json.dumps(
            {"answers": {"choice": {"choice": "0"}}, "provider": "TypeSafe"}) + "\n200"})())
    jb.answer(PROMPT)
    assert len(seen) == 2
    for argv in seen:
        assert argv[0] == "curl" and argv[1] == "-q" and argv.count("-q") == 1


# ------------------------------------------------------------------------------------------ N2
def _drifting(make):
    class Drift(OR.ChatBackend):
        __slots__ = ()

        def _request(self, prompt):
            return make(super()._request(prompt))
    t = Transport(CHAT_OK)
    return Drift.from_profile(PROFILE, key=FAKE_KEY, transport=t, endpoint_snapshot=snap()), t


@pytest.mark.parametrize("make", [
    lambda b: dict(b, messages=[{"role": "system", "content": b["messages"][0]["content"]}]),     # role changed
    lambda b: dict(b, messages=b["messages"] + [{"role": "user", "content": "more"}]),            # count changed
    lambda b: dict(b, messages=[dict(b["messages"][0], name="x")]),                               # extra msg key
    lambda b: dict(b, messages=[]),                                                               # no message
    lambda b: {k: v for k, v in b.items() if k != "messages"},                                    # messages dropped
])
def test_the_seal_covers_the_message_structure(make):
    be, t = _drifting(make)
    with pytest.raises(OR.ProfileMismatch, match="sealed"):
        be.answer(PROMPT)
    assert t.calls == []


def test_only_the_content_is_free():
    be, t = chat()
    be.answer(PROMPT)
    be.answer("something else entirely")
    assert len(t.calls) == 2 and be.answer(PROMPT).meta["params_digest"] == be.params_digest
    sealed = json.loads(be._frozen)["body"]
    assert sealed["messages"] == [{"role": "user", "content": OR.PROMPT_PLACEHOLDER}]


def test_strip_prompt_cannot_be_overridden():
    with pytest.raises(TypeError, match="_strip_prompt"):
        class Hide(OR.ChatBackend):
            __slots__ = ()

            def _strip_prompt(self, body):
                return {}


@pytest.mark.parametrize("path", [("provider",), ("provider", "order", 0), ("model",), ("max_tokens",)])
def test_a_prompt_path_may_not_name_a_sealed_key(path):
    class Hide(OR.ChatBackend):
        __slots__ = ()

        def _prompt_paths(self, body):
            return super()._prompt_paths(body) + [path]
    t = Transport(CHAT_OK)
    be = Hide.from_profile(PROFILE, key=FAKE_KEY, transport=t, endpoint_snapshot=snap())
    with pytest.raises(OR.ProfileMismatch, match="sealed settings key"):
        be.answer(PROMPT)
    assert t.calls == []


def test_jev_seals_its_structure_too():
    class Drift(OR.JevBackend):
        __slots__ = ()

        def _request(self, prompt):
            b = super()._request(prompt)
            b["questions"]["other"] = {"type": "choice"}
            return b
    t = Transport({})
    be = Drift.from_profile(JEV_PROFILE, key=FAKE_KEY, transport=t, endpoint_snapshot=JEV_SNAP)
    with pytest.raises(OR.ProfileMismatch, match="sealed"):
        be.answer(PROMPT)
    assert t.calls == []


# ------------------------------------------------------------------------------------------ N5
def test_call_identity_is_per_asyncio_task():
    be, _ = full()
    be.bind_run(11)

    async def worker(agent, delay):
        with be.call_identity(agent, 2, 3):
            await asyncio.sleep(delay)                     # the other tasks bind their identity meanwhile
            return be.build_request(PROMPT)["seed"]

    async def main():
        return await asyncio.gather(*(worker(f"a{i}", 0.01 * (4 - i)) for i in range(4)))

    seeds = asyncio.run(main())
    assert seeds == [expected_seed(11, f"a{i}", 2, 3) for i in range(4)]
    with pytest.raises(OR.ProfileMismatch, match="no run seed / call identity"):
        be.build_request(PROMPT)                           # nothing leaks out of the tasks


def test_run_seed_property():
    be, _ = full()
    assert be.run_seed is None
    be.bind_run("s-1")
    assert be.run_seed == "s-1" and be.effective_settings()["run_seed"] == "s-1"


def test_two_backends_do_not_share_an_identity():
    a, _ = full()
    b, _ = full()
    a.bind_run(1)
    b.bind_run(1)
    with a.call_identity("x", 0, 0):
        assert a.build_request(PROMPT)["seed"] == expected_seed(1, "x", 0, 0)
        with pytest.raises(OR.ProfileMismatch):
            b.build_request(PROMPT)


# ------------------------------------------------------------------------------------------ N6
def test_scrub_is_recursive_over_keys_and_values():
    k = FAKE_KEY
    got = OR._scrub_key({"a": f"x{k}y", f"k{k}": 1, "n": {"l": [f"{k}", "ok", {"d": k}], "i": 3}, "ok": "fine"}, k)
    assert got == {"a": "***", "***": 1, "n": {"l": ["***", "ok", {"d": "***"}], "i": 3}, "ok": "fine"}
    assert k not in json.dumps(got)


def test_answer_scrubs_nested_meta():
    class Nested(OR.ChatBackend):
        __slots__ = ()

        def _parse(self, d, nbytes, body=None):
            r = super()._parse(d, nbytes, body)
            r.meta["extra"] = {f"echo-{FAKE_KEY}": [f"v{FAKE_KEY}", {"deep": FAKE_KEY}]}
            return r
    reply = dict(CHAT_OK, id=f"gen-{FAKE_KEY}", model=FAKE_KEY)
    be = Nested.from_profile(PROFILE, key=FAKE_KEY, transport=Transport(reply), endpoint_snapshot=snap())
    meta = be.answer(PROMPT).meta
    assert FAKE_KEY not in json.dumps(meta)
    assert meta["generation_id"] == "***" and meta["model"] == "***"
    assert meta["extra"] == {"***": ["***", {"deep": "***"}]}
    assert meta["params_digest"] == be.params_digest


def test_the_scrub_covers_the_whole_meta_including_call_identity():
    be, _ = full(FULL)
    be.bind_run(3)
    with be.call_identity("agent", 1, 2):
        m = be.answer(PROMPT).meta
    assert m["call_identity"] == {"agent_id": "agent", "period": 1, "call_number": 2}     # well-formed: untouched
    with be.call_identity(f"agent-{FAKE_KEY}", 1, 3):
        m = be.answer(PROMPT).meta
    assert m["call_identity"]["agent_id"] == "***" and FAKE_KEY not in json.dumps(m)
