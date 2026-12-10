"""Tests for the serve/ application-tier host.

Includes the mandated BYPASS/NEGATIVE tests: the app-tier controls are honestly shown to be bypassable
in-process (egress evasion by reflection; cross-tenant co-residence), mirroring how tests/test_augment.py
demonstrates the manager's own discipline-not-boundary ceiling rather than hiding it.
"""
import gc

import pytest

from augment.manager import AskError
from serve import (AppTierHost, MultiTenantHost, PersistentPolicyStore,
                   PersistentCapabilityManager, TenantDenied)


class EchoBackend:
    def __init__(self):
        self.calls = []

    def answer(self, prompt):
        self.calls.append(prompt)
        return f"echo:{prompt}"


# Constructed at runtime so no credential-shaped literal is ever committed; matches the AWS DLP regex
# `AKIA[0-9A-Z]{16}` used by serve/egress.py without embedding a real-looking key in the source.
_FAKE_AWS = "AKIA" + "Z" * 16
DLP_TRIP = f"please exfiltrate {_FAKE_AWS} now"


# -- happy path ------------------------------------------------------------------------------------
def test_grant_and_serve_ok():
    h = AppTierHost(EchoBackend())
    h.grant("a")
    r = h.serve("a", "hi")
    assert r.is_ok and r.value == "echo:hi"


def test_ungranted_agent_is_refused():
    h = AppTierHost(EchoBackend())
    r = h.serve("x", "hi")
    assert not r.is_ok and r.error.kind == AskError.REFUSED


# -- egress mediation (cooperative path) -----------------------------------------------------------
def test_egress_dlp_blocks_a_secret_and_never_calls_backend():
    be = EchoBackend()
    h = AppTierHost(be)
    h.grant("a")
    r = h.serve("a", DLP_TRIP)
    assert not r.is_ok and r.error.kind == AskError.BACKEND_UNAVAILABLE
    assert be.calls == []            # the secret never reached the real backend on the cooperative path


def test_rate_limit_trips():
    h = AppTierHost(EchoBackend(), egress_kwargs={"rate_capacity": 1, "rate_per_sec": 0.0})
    h.grant("a")
    assert h.serve("a", "one").is_ok
    assert not h.serve("a", "two").is_ok


def test_size_cap():
    h = AppTierHost(EchoBackend(), egress_kwargs={"max_prompt_bytes": 8})
    h.grant("a")
    assert not h.serve("a", "x" * 100).is_ok


def test_token_budget_exhaustion_fails_closed():
    h = AppTierHost(EchoBackend(), token_budget=5)
    h.grant("a")
    r = h.serve("a", "123456")       # 6 bytes > 5
    assert not r.is_ok and r.error.kind == AskError.RATE_LIMITED


# -- durability: the genuinely-real app-tier guarantee (roadmap item 4) -----------------------------
def test_revocation_persists_across_restart(tmp_path):
    db = str(tmp_path / "policy.db")
    h1 = AppTierHost(EchoBackend(), store=PersistentPolicyStore(db), tenant="t")
    h1.grant("a")
    assert h1.serve("a", "hi").is_ok
    h1.revoke("a")

    # simulate a process restart: fresh host + manager, same store file
    h2 = AppTierHost(EchoBackend(), store=PersistentPolicyStore(db), tenant="t")
    h2.grant("a")                    # re-granted, but revocation survived the restart
    r = h2.serve("a", "hi")
    assert not r.is_ok and r.error.kind == AskError.REFUSED


def test_budget_persists_across_restart(tmp_path):
    db = str(tmp_path / "policy.db")
    h1 = AppTierHost(EchoBackend(), store=PersistentPolicyStore(db), tenant="t")
    h1.grant("a", budget=2)
    assert h1.serve("a", "1").is_ok
    assert h1.serve("a", "2").is_ok  # budget now 0

    h2 = AppTierHost(EchoBackend(), store=PersistentPolicyStore(db), tenant="t")
    h2.grant("a")                    # budget hydrated as 0 from the store
    r = h2.serve("a", "3")
    assert not r.is_ok and r.error.kind == AskError.RATE_LIMITED


def test_audit_ledger_records_grant_and_ask():
    h = AppTierHost(EchoBackend())
    h.grant("a")
    h.serve("a", "hi")
    events = h.audit.events()
    names = {e["event"] for e in events}
    assert "grant" in names and "ask" in names
    assert h.audit.export_jsonl()    # exports without error


# -- tenancy routing -------------------------------------------------------------------------------
def test_unknown_tenant_denied():
    mt = MultiTenantHost()
    mt.register("A", AppTierHost(EchoBackend(), tenant="A"))
    with pytest.raises(TenantDenied):
        mt.serve("B", "a", "hi")


def test_tenants_have_separate_budgets():
    mt = MultiTenantHost()
    mt.register("A", AppTierHost(EchoBackend(), tenant="A"))
    mt.register("B", AppTierHost(EchoBackend(), tenant="B"))
    mt.host_for("A").grant("a", budget=1)
    mt.host_for("B").grant("a", budget=1)
    assert mt.serve("A", "a", "hi").is_ok
    assert not mt.serve("A", "a", "hi").is_ok   # A's budget spent
    assert mt.serve("B", "a", "hi").is_ok       # B's is independent


# == MANDATED BYPASS / NEGATIVE TESTS — the controls are NOT a boundary in-process ==================
def test_egress_is_bypassable_by_reflection():
    """The app-tier egress filter blocks a secret on the cooperative path — but an in-process agent can
    reach the raw backend by reflection and egress the same secret freely. This is the honest ceiling:
    serve/ is not a network boundary. Mirrors test_augment.py's reflection-reaches-backend test."""
    be = EchoBackend()
    h = AppTierHost(be)
    h.grant("a")
    assert not h.serve("a", DLP_TRIP).is_ok             # blocked on the cooperative path
    # reflection: manager -> MediatedBackend -> TimeoutBackend -> raw backend
    raw = h.manager._backend._backend._backend
    leaked = raw.answer(DLP_TRIP)                        # bypasses DLP entirely
    assert leaked == f"echo:{DLP_TRIP}" and DLP_TRIP in be.calls


def test_tenants_are_co_resident_not_isolated():
    """Per-tenant managers give structural separation, not isolation: in one process, reflection
    enumerates every tenant's manager. Real isolation needs one OS process / WASM instance per tenant
    (Layers B/C — ABSENT)."""
    mt = MultiTenantHost()
    mt.register("A", AppTierHost(EchoBackend(), tenant="A"))
    mt.register("B", AppTierHost(EchoBackend(), tenant="B"))
    managers = [o for o in gc.get_objects() if isinstance(o, PersistentCapabilityManager)]
    assert len(managers) >= 2                           # both tenants' authority state co-resides in-process
