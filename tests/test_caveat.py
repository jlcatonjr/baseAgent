"""Track D caveat-policy logic-tier invariants — attenuation-as-data, validated in-session.

Tests the site-side enforcement contract: caveats are data, evaluation is fail-closed over a pinned
finite vocabulary (unknown op ⇒ deny), attenuation is monotonic, and delegated tokens revoke at call
time. Does NOT test a Datalog engine / Biscuit token / G2 termination — those are operator-OOB (see
caveat.py's ceiling); this is the enforcement logic every layer runs, mirroring test_augment.py.
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from baseagent import Endowment
from augment.manager import AskError, CapabilityManager
from augment.caveat import (
    Caveat, CaveatSet, NO_CAVEATS, PINNED_VOCABULARY,
    max_prompt_len, prompt_prefix, deny_substring, expires_after_tick, max_calls,
)


class EchoBackend:
    def answer(self, prompt: str) -> str:
        return f"echo:{prompt}"


def test_pinned_vocabulary_is_finite_and_known():
    # The decidability guard: the fragment is a fixed, enumerable set.
    assert set(PINNED_VOCABULARY) == {
        "max_prompt_len", "prompt_prefix", "deny_substring", "expires_after_tick", "max_calls"
    }


def test_conjunction_all_must_pass():
    cs = CaveatSet(max_prompt_len(20), prompt_prefix("ask:"))
    assert cs.evaluate({"prompt": "ask: hello"}).ok
    assert not cs.evaluate({"prompt": "hello"}).ok           # missing prefix
    assert not cs.evaluate({"prompt": "ask: " + "x" * 50}).ok  # too long


def test_unknown_op_is_denied_not_ignored():
    cs = CaveatSet(Caveat("sql_injection_please", 1))
    d = cs.evaluate({"prompt": "x"})
    assert not d.ok and d.reason.startswith("unknown-caveat-op:")


def test_malformed_caveat_fails_closed():
    cs = CaveatSet(Caveat("max_prompt_len", "not-an-int"))
    d = cs.evaluate({"prompt": "x"})
    assert not d.ok and d.reason.startswith("caveat-error:")


def test_attenuation_is_monotonic_narrowing():
    base = CaveatSet(max_prompt_len(100))
    narrower = base.attenuate(deny_substring("secret"))
    assert len(narrower) == len(base) + 1
    # the base still allows what the narrower now forbids
    assert base.evaluate({"prompt": "the secret"}).ok
    assert not narrower.evaluate({"prompt": "the secret"}).ok


def test_manager_enforces_caveats_before_backend():
    m = CapabilityManager(EchoBackend())
    h = m.grant("a", caveats=CaveatSet(prompt_prefix("ask:")))
    assert h.ask("ask: ok").is_ok
    r = h.ask("nope")
    assert not r.is_ok and r.error.kind == AskError.REFUSED
    assert m.calls_by("a") == 1  # the denied call never reached the backend


def test_expires_after_tick_uses_the_model_clock():
    m = CapabilityManager(EchoBackend())
    h = m.grant("a", caveats=CaveatSet(expires_after_tick(5)))
    m.set_tick(5)
    assert h.ask("x").is_ok
    m.set_tick(6)                      # capability has expired
    assert not h.ask("x").is_ok


def test_handle_attenuate_yields_strictly_narrower_delegate():
    m = CapabilityManager(EchoBackend())
    broad = m.grant("a")
    narrow = broad.attenuate(deny_substring("password"))
    assert broad.ask("give me the password").is_ok      # broad handle unaffected
    assert not narrow.ask("give me the password").is_ok  # delegated narrow handle forbids it
    # you cannot widen: attenuate only appends
    assert len(narrow._caveats) > len(broad._caveats)


def test_delegated_token_revocation_is_call_time():
    m = CapabilityManager(EchoBackend())
    h = m.grant("a", token_id="tok-1")
    assert h.ask("x").is_ok
    m.revoke_token("tok-1")
    r = h.ask("x")
    assert not r.is_ok and r.error.kind == AskError.REFUSED


def test_max_calls_caveat_reads_call_accounting():
    m = CapabilityManager(EchoBackend())
    h = m.grant("a", caveats=CaveatSet(max_calls(2)))
    assert h.ask("1").is_ok   # calls=0 < 2
    assert h.ask("2").is_ok   # calls=1 < 2
    assert not h.ask("3").is_ok  # calls=2, not < 2 -> denied
