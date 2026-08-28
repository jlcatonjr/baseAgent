"""Adversarial edge cases for the augmentation + caveat enforcement site (Track C/D quality gate).

These pin behaviours that a naive implementation would get subtly wrong — the interactions between
budget, caveats, revocation, and accounting. They complement `test_augment.py` / `test_caveat.py`
(which test each mechanism in isolation) by testing them *together*, where the ordering bugs live.
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from augment.manager import AskError, CapabilityManager
from augment.caveat import CaveatSet, deny_substring, expires_after_tick, max_calls, NO_CAVEATS


class Echo:
    def answer(self, prompt: str) -> str:
        return "ok"


def test_budget_not_spent_when_a_caveat_denies():
    """A caveat-denied call never reaches the backend, so it must not consume budget."""
    m = CapabilityManager(Echo())
    h = m.grant("a", budget=3, caveats=CaveatSet(deny_substring("x")))
    assert not h.ask("has x").is_ok
    assert m.remaining_budget("a") == 3 and m.denials_by("a") == 1


def test_revocation_takes_precedence_over_budget_exhaustion():
    """Revoked AND out of budget -> the error is `refused` (revocation is checked first)."""
    m = CapabilityManager(Echo())
    h = m.grant("b", budget=0)
    m.revoke("b")
    assert h.ask("x").error.kind == AskError.REFUSED


def test_max_calls_caveat_counts_only_successful_calls():
    """`max_calls` reads the success accounting; denied attempts must not advance the count."""
    m = CapabilityManager(Echo())
    h = m.grant("c", caveats=CaveatSet(max_calls(1)))
    assert h.ask("1").is_ok       # calls=0 < 1
    assert not h.ask("2").is_ok   # calls=1, not < 1 -> denied
    assert m.calls_by("c") == 1   # the denied attempt did not count


def test_attenuation_is_cumulative_and_order_independent():
    m = CapabilityManager(Echo())
    base = m.grant("d")
    h = base.attenuate(deny_substring("a")).attenuate(deny_substring("b"))
    assert len(h._caveats) == 2
    assert not h.ask("a").is_ok and not h.ask("b").is_ok and h.ask("c").is_ok
    # the reverse composition order forbids exactly the same prompts
    h2 = base.attenuate(deny_substring("b")).attenuate(deny_substring("a"))
    assert not h2.ask("a").is_ok and not h2.ask("b").is_ok and h2.ask("c").is_ok


def test_expires_after_tick_boundary_is_inclusive():
    m = CapabilityManager(Echo())
    h = m.grant("e", caveats=CaveatSet(expires_after_tick(5)))
    m.set_tick(5)
    assert h.ask("x").is_ok        # tick <= 5 still valid
    m.set_tick(6)
    assert not h.ask("x").is_ok    # tick 6 > 5 expired


def test_empty_caveat_set_short_circuits_to_allow():
    m = CapabilityManager(Echo())
    h = m.grant("f", caveats=NO_CAVEATS)
    assert h.ask("anything at all").is_ok


def test_shared_delegated_token_revokes_all_holders():
    """A token id is the revocation unit: revoking it stops every handle carrying it (by design)."""
    m = CapabilityManager(Echo())
    ha = m.grant("g", token_id="shared")
    hb = m.grant("h", token_id="shared")
    assert ha.ask("x").is_ok and hb.ask("x").is_ok
    m.revoke_token("shared")
    assert not ha.ask("x").is_ok and not hb.ask("x").is_ok


def test_distinct_tokens_isolate_revocation():
    """Revoking one token must not affect a handle carrying a different token."""
    m = CapabilityManager(Echo())
    ha = m.grant("i", token_id="tok-A")
    hb = m.grant("j", token_id="tok-B")
    m.revoke_token("tok-A")
    assert not ha.ask("x").is_ok
    assert hb.ask("x").is_ok
