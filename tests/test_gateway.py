"""Tests for serve/gateway.py — the app-tier `RequestGateway` (authN/Z + per-tenant routing).

The gateway is a REFERENCE, NOT A BOUNDARY: authN against a fake identity provider, structural
per-tenant routing over an in-process `MultiTenantHost`, and fail-closed per-tenant rate limits. These
tests assert the deny-by-default pipeline (unknown identity / unauthorized tenant / over-rate → refused,
never served) and that a permitted request reaches exactly the right tenant — routing, NOT isolation.
A bypass-honesty test mirrors test_serve.py: in-process, routing is not confinement.
"""
import gc

import pytest

from augment.manager import AskError
from serve import AppTierHost, MultiTenantHost, PersistentCapabilityManager
from serve.gateway import (Principal, StaticAuthenticator, TableAuthorizationPolicy,
                           TenantRateLimiter, RequestGateway)


class EchoBackend:
    def __init__(self):
        self.calls = []

    def answer(self, prompt):
        self.calls.append(prompt)
        return f"echo:{prompt}"


# Credentials are built at RUNTIME — no secret-shaped literal is ever committed.
def _token(seed: str) -> str:
    return "cred-" + seed + "-" + "x" * 8


def _wire(tenants=("A", "B")):
    """A MultiTenantHost with one AppTierHost per tenant, each with a granted agent 'a'. Returns
    (mt_host, {tenant: backend})."""
    mt = MultiTenantHost()
    backends = {}
    for t in tenants:
        be = EchoBackend()
        host = AppTierHost(be, tenant=t)
        host.grant("a")
        mt.register(t, host)
        backends[t] = be
    return mt, backends


# -- happy path: authenticated + authorized → routes to the right tenant ---------------------------
def test_authorized_request_routes_to_named_tenant():
    mt, backends = _wire()
    authn = StaticAuthenticator()
    cred_a = _token("alice")
    authn.register(cred_a, Principal("alice"))
    policy = TableAuthorizationPolicy()
    policy.grant("alice", "A", "a")
    gw = RequestGateway(mt, authn, policy)

    r = gw.handle(cred_a, "A", "a", "hi")
    assert r.is_ok and r.value == "echo:hi"
    # routed to A's backend only; B untouched (no cross-tenant leakage)
    assert backends["A"].calls == ["hi"]
    assert backends["B"].calls == []


# -- authN: unknown identity refused, host never called --------------------------------------------
def test_unknown_identity_refused():
    mt, backends = _wire()
    authn = StaticAuthenticator()
    authn.register(_token("alice"), Principal("alice"))
    policy = TableAuthorizationPolicy()
    policy.grant("alice", "A", "a")
    gw = RequestGateway(mt, authn, policy)

    r = gw.handle(_token("mallory"), "A", "a", "hi")   # never registered
    assert not r.is_ok and r.error.kind == AskError.REFUSED
    assert backends["A"].calls == []                    # fail-closed before the host
    assert gw.denials[-1].stage == "authn"


def test_empty_credential_refused():
    mt, _ = _wire()
    authn = StaticAuthenticator()
    policy = TableAuthorizationPolicy()
    gw = RequestGateway(mt, authn, policy)
    for bad in (None, ""):
        r = gw.handle(bad, "A", "a", "hi")
        assert not r.is_ok and r.error.kind == AskError.REFUSED


# -- authZ: authenticated but unauthorized tenant/agent refused (default-deny) ---------------------
def test_authenticated_but_unauthorized_tenant_refused():
    mt, backends = _wire()
    authn = StaticAuthenticator()
    cred_a = _token("alice")
    authn.register(cred_a, Principal("alice"))
    policy = TableAuthorizationPolicy()
    policy.grant("alice", "A", "a")                     # alice may reach A, NOT B
    gw = RequestGateway(mt, authn, policy)

    r = gw.handle(cred_a, "B", "a", "hi")               # authenticated, but not authorized for B
    assert not r.is_ok and r.error.kind == AskError.REFUSED
    assert backends["B"].calls == []                    # fail-closed: B never served
    assert gw.denials[-1].stage == "authz"


def test_unauthorized_agent_within_authorized_tenant_refused():
    mt, backends = _wire()
    authn = StaticAuthenticator()
    cred_a = _token("alice")
    authn.register(cred_a, Principal("alice"))
    policy = TableAuthorizationPolicy()
    policy.grant("alice", "A", "a")                     # only agent 'a'
    gw = RequestGateway(mt, authn, policy)

    r = gw.handle(cred_a, "A", "b", "hi")               # agent 'b' not granted to alice
    assert not r.is_ok and r.error.kind == AskError.REFUSED
    assert gw.denials[-1].stage == "authz"


def test_default_deny_with_no_grants():
    mt, _ = _wire()
    authn = StaticAuthenticator()
    cred_a = _token("alice")
    authn.register(cred_a, Principal("alice"))
    policy = TableAuthorizationPolicy()                 # no grants at all
    gw = RequestGateway(mt, authn, policy)
    r = gw.handle(cred_a, "A", "a", "hi")
    assert not r.is_ok and r.error.kind == AskError.REFUSED


# -- rate limit: per-tenant, fail-closed -----------------------------------------------------------
def test_rate_limit_trips_fail_closed_and_is_per_tenant():
    mt, backends = _wire()
    authn = StaticAuthenticator()
    cred_a = _token("alice")
    authn.register(cred_a, Principal("alice"))
    policy = TableAuthorizationPolicy()
    policy.grant("alice", "A", "a")
    policy.grant("alice", "B", "a")
    # capacity 1, no refill → the second call to a given tenant is denied
    limiter = TenantRateLimiter(capacity=1, refill_per_sec=0.0)
    gw = RequestGateway(mt, authn, policy, limiter)

    assert gw.handle(cred_a, "A", "a", "one").is_ok
    r = gw.handle(cred_a, "A", "a", "two")              # A's bucket exhausted
    assert not r.is_ok and r.error.kind == AskError.RATE_LIMITED
    assert gw.denials[-1].stage == "rate-limit"
    assert backends["A"].calls == ["one"]               # the denied call never reached A's host

    # a DIFFERENT tenant is unaffected — per-tenant buckets
    assert gw.handle(cred_a, "B", "a", "hi").is_ok
    assert backends["B"].calls == ["hi"]


# -- unknown route: fail-closed (not a fallthrough) ------------------------------------------------
def test_unknown_tenant_route_fails_closed():
    mt, _ = _wire(tenants=("A",))
    authn = StaticAuthenticator()
    cred_a = _token("alice")
    authn.register(cred_a, Principal("alice"))
    policy = TableAuthorizationPolicy()
    policy.grant("alice", "Z", "a")                     # authorized for Z, but Z has no registered host
    gw = RequestGateway(mt, authn, policy)
    r = gw.handle(cred_a, "Z", "a", "hi")
    assert not r.is_ok and r.error.kind == AskError.REFUSED
    assert gw.denials[-1].stage == "route"


# -- no cross-tenant leakage: alice for A cannot reach B's host through the gateway ----------------
def test_no_cross_tenant_leakage_through_gateway():
    mt, backends = _wire()
    authn = StaticAuthenticator()
    cred_a, cred_b = _token("alice"), _token("bob")
    authn.register(cred_a, Principal("alice"))
    authn.register(cred_b, Principal("bob"))
    policy = TableAuthorizationPolicy()
    policy.grant("alice", "A", "a")
    policy.grant("bob", "B", "a")
    gw = RequestGateway(mt, authn, policy)

    assert gw.handle(cred_a, "A", "a", "from-alice").is_ok
    assert gw.handle(cred_b, "B", "a", "from-bob").is_ok
    # each landed only in its own tenant's backend
    assert backends["A"].calls == ["from-alice"]
    assert backends["B"].calls == ["from-bob"]
    # alice cannot reach B, bob cannot reach A (default-deny)
    assert not gw.handle(cred_a, "B", "a", "x").is_ok
    assert not gw.handle(cred_b, "A", "a", "y").is_ok
    assert backends["A"].calls == ["from-alice"]
    assert backends["B"].calls == ["from-bob"]


# == BYPASS HONESTY — the gateway ROUTES; it does NOT isolate =======================================
def test_gateway_is_in_process_routing_not_isolation():
    """The gateway denies an unauthorized caller on the cooperative path — but it is in-process, so a
    reflection bypass reaches every tenant's backend without ever calling handle(). Routing is not
    confinement; real per-tenant isolation needs Layers B/C (wasmtime/OS — ABSENT). Mirrors
    test_serve.py's co-residence/reflection ceiling tests."""
    mt, backends = _wire()
    authn = StaticAuthenticator()
    policy = TableAuthorizationPolicy()                 # deny-all policy
    gw = RequestGateway(mt, authn, policy)
    assert not gw.handle(_token("alice"), "B", "a", "x").is_ok   # gateway denies

    # reflection: enumerate co-resident managers and reach B's raw backend directly, no gateway involved
    managers = [o for o in gc.get_objects() if isinstance(o, PersistentCapabilityManager)]
    assert len(managers) >= 2
    raw_b = mt.host_for("B").manager._backend._backend._backend
    leaked = raw_b.answer("bypass")
    assert leaked == "echo:bypass" and "bypass" in backends["B"].calls
