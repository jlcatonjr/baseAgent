"""serve/gateway.py — `RequestGateway`, the app-tier request front door (roadmap A3, reference).

⚠ APP-TIER GATEWAY REFERENCE, NOT A BOUNDARY. This runs in the SAME address space as the host and the
agent (see `serve/tenancy.py`'s "isolation-by-structure, not isolation" header and `serve/host.py`
`BOUNDARY_NOTE`). Its authN/Z and per-tenant rate limits bound the **cooperative** request path only —
a reflection bypass crosses this gateway exactly as it crosses the host (`tests/test_augment.py`,
`tests/test_serve.py`). It authenticates against a **fake identity provider**, not a real one, and it
**isolates no tenant**.

This is a *reference, NOT a boundary — the real network server + identity provider are operator-OOB;
real per-tenant routing rides on per-tenant-sandbox (OP4).* The gateway does STRUCTURAL routing
(principal → permitted tenant/agent → the right per-tenant host); it does not do isolation. Isolation
is one OS process / wasmtime instance per tenant (Layers B/C — ABSENT in-session), stood up by OP4's
`TenantSupervisor` + a real `InstanceProvisioner`, behind which this gateway would sit. T6
(LLM-endpoint exfiltration) and host-as-TCB are unchanged by anything here: both ⛔ bounded, never
closed.

What it DOES provide (fail-closed, default-deny, for cooperative flow + as the app-tier half of a real
gateway):
  * authN — an `Authenticator` verifies an opaque credential → `Principal`; `None`/error → denied,
    never an anonymous fallthrough.
  * authZ — an `AuthorizationPolicy` decides which tenant/agent a principal may reach; default-deny.
  * per-tenant rate limits — a token bucket per tenant; exhaustion → denied BEFORE the host is touched.
  * routing — delegates to `MultiTenantHost.serve(tenant, agent_id, prompt)` only after all checks pass.

Every denial is a fail-closed `Ask.err(...)` (never a served call) and is recorded to `self.denials`.
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Optional, Protocol, runtime_checkable

from augment.manager import Ask, AskError
from serve.egress import _TokenBucket
from serve.tenancy import MultiTenantHost, TenantDenied


# ---------------------------------------------------------------------------
# Principal — the authenticated caller identity.
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class Principal:
    """The verified identity of a caller. Produced ONLY by an `Authenticator`; a request that never
    resolves to a `Principal` is denied. In a real deployment this is minted from a verified OIDC/JWT
    claim set by an operator-OOB identity provider; here it is whatever the reference authenticator
    maps a fake credential to."""

    id: str
    #: Free-form attributes a policy may consult (roles, org, etc.). Inert data.
    attrs: tuple = ()


# ---------------------------------------------------------------------------
# authN seam — the identity provider is operator-OOB.
# ---------------------------------------------------------------------------
@runtime_checkable
class Authenticator(Protocol):
    """Verifies a caller credential → `Principal`, or `None` to deny.

    ⛔ THE REAL IdP IS OPERATOR-OOB. A production authenticator terminates TLS at a network server and
    verifies an OIDC/JWT bearer token against a key set with real key custody — none of which exists
    in-session. `authenticate` MUST return `None` (never raise-through to an anonymous grant) on any
    unverifiable credential."""

    def authenticate(self, credential: object) -> Optional[Principal]: ...


class StaticAuthenticator:
    """Reference `Authenticator`: an in-memory credential → `Principal` table. FOR TESTS/REFERENCE
    ONLY — it verifies nothing cryptographically. Credentials are registered at runtime (never
    committed as secret-shaped literals). An unknown or falsy credential → `None` (denied)."""

    def __init__(self) -> None:
        self._table: dict = {}

    def register(self, credential: object, principal: Principal) -> None:
        """Bind an opaque credential to a principal. The credential is used as an exact-match key; a
        real IdP would instead verify a signature. Empty/None credentials are refused up front so a
        blank credential can never map to an identity."""
        if not credential:
            raise ValueError("refusing to register an empty credential")
        self._table[credential] = principal

    def authenticate(self, credential: object) -> Optional[Principal]:
        if not credential:
            return None
        return self._table.get(credential)


# ---------------------------------------------------------------------------
# authZ seam — default-deny.
# ---------------------------------------------------------------------------
@runtime_checkable
class AuthorizationPolicy(Protocol):
    """Decides whether an authenticated `Principal` may reach a given (tenant, agent_id).

    Contract: **default-deny**. `permits` returns `True` ONLY for an explicitly granted triple; every
    unlisted principal/tenant/agent combination — and every cross-tenant request — is `False`."""

    def permits(self, principal: Principal, tenant: str, agent_id: object) -> bool: ...


class TableAuthorizationPolicy:
    """Reference default-deny policy: a set of explicitly-permitted (principal_id, tenant, agent_id)
    triples. Anything not granted is denied. `agent_id=None` in a grant is a tenant-wide wildcard for
    that principal (any agent within the granted tenant); it never widens across tenants."""

    def __init__(self) -> None:
        self._grants: set = set()
        self._tenant_wide: set = set()

    def grant(self, principal_id: str, tenant: str, agent_id: object = None) -> None:
        """Permit `principal_id` to reach (tenant, agent_id). With `agent_id=None`, permit any agent
        within `tenant` for this principal — still scoped to that one tenant."""
        if agent_id is None:
            self._tenant_wide.add((principal_id, tenant))
        else:
            self._grants.add((principal_id, tenant, agent_id))

    def permits(self, principal: Principal, tenant: str, agent_id: object) -> bool:
        if (principal.id, tenant) in self._tenant_wide:
            return True
        return (principal.id, tenant, agent_id) in self._grants


# ---------------------------------------------------------------------------
# Per-tenant rate limiter — fail-closed on exhaustion.
# ---------------------------------------------------------------------------
class TenantRateLimiter:
    """Per-tenant token bucket (reusing `serve.egress._TokenBucket`). Each tenant gets its own bucket,
    so one tenant exhausting its quota does NOT deny another. Fail-closed: when a tenant's bucket is
    empty, `allow(tenant)` returns `False` and the gateway denies BEFORE the host is reached.

    This is a per-process, cooperative-path limiter. A real deployment uses a distributed limiter with
    production-tuned quotas (operator-OOB)."""

    def __init__(self, capacity: int = 60, refill_per_sec: float = 1.0, clock=time.monotonic) -> None:
        self._capacity = capacity
        self._refill = refill_per_sec
        self._clock = clock
        self._buckets: dict = {}

    def allow(self, tenant: str) -> bool:
        bucket = self._buckets.get(tenant)
        if bucket is None:
            bucket = _TokenBucket(self._capacity, self._refill, self._clock)
            self._buckets[tenant] = bucket
        return bucket.take()


# ---------------------------------------------------------------------------
# Denial record — auditable, and the reason a call was NOT served.
# ---------------------------------------------------------------------------
@dataclass
class DenialRecord:
    """One fail-closed denial, appended to `RequestGateway.denials` for observability. Records why the
    request never reached the host — NOT proof of isolation, just cooperative-path accounting."""

    stage: str            # "authn" | "authz" | "rate-limit" | "route"
    reason: str
    tenant: Optional[str] = None
    principal_id: Optional[str] = None
    agent_id: object = None


# ---------------------------------------------------------------------------
# The gateway.
# ---------------------------------------------------------------------------
class RequestGateway:
    """The single app-tier entry point in front of a `MultiTenantHost`.

    Ordered, fail-closed pipeline: authN → authZ → per-tenant rate limit → route. Any step's failure
    denies (returns an `Ask.err`) and records a `DenialRecord`; the host is reached ONLY when every
    step passes. Deny-by-default: an unknown identity, an unauthorized tenant/agent, an over-rate
    tenant, or an unknown route is refused, never served.

    NOT A BOUNDARY: in-process, a reflection bypass reaches the composed hosts exactly as it reaches
    the manager's backend. This routes; it does not isolate. See the module header.
    """

    def __init__(
        self,
        mt_host: MultiTenantHost,
        authenticator: Authenticator,
        policy: AuthorizationPolicy,
        rate_limiter: Optional[TenantRateLimiter] = None,
    ) -> None:
        self._host = mt_host
        self._authn = authenticator
        self._authz = policy
        self._rate = rate_limiter if rate_limiter is not None else TenantRateLimiter()
        self.denials: list = []

    def _deny(self, stage: str, reason: str, kind: str, *, tenant=None,
              principal_id=None, agent_id=None) -> Ask:
        self.denials.append(DenialRecord(stage=stage, reason=reason, tenant=tenant,
                                         principal_id=principal_id, agent_id=agent_id))
        return Ask.err(AskError(kind, reason))

    def handle(self, credential: object, tenant: str, agent_id: object, prompt: str) -> Ask:
        """Authenticate, authorize, rate-limit, then route one request. Returns the host's `Ask` on
        success, or a fail-closed `Ask.err` on any denial — the host is never touched on denial."""
        # 1. authN — an unverifiable credential resolves to no principal → deny (never anonymous).
        principal = None
        try:
            principal = self._authn.authenticate(credential)
        except Exception as exc:  # a raising authenticator must still fail closed, not fall through
            return self._deny("authn", f"authenticator error: {exc.__class__.__name__}",
                              AskError.REFUSED, tenant=tenant, agent_id=agent_id)
        if principal is None:
            return self._deny("authn", "unknown or invalid credential",
                              AskError.REFUSED, tenant=tenant, agent_id=agent_id)

        # 2. authZ — default-deny; principal must be explicitly permitted for THIS tenant/agent.
        if not self._authz.permits(principal, tenant, agent_id):
            return self._deny("authz", "principal not authorized for tenant/agent",
                              AskError.REFUSED, tenant=tenant, principal_id=principal.id,
                              agent_id=agent_id)

        # 3. per-tenant rate limit — fail-closed on exhaustion, BEFORE the host is reached.
        if not self._rate.allow(tenant):
            return self._deny("rate-limit", "per-tenant rate limit exceeded",
                              AskError.RATE_LIMITED, tenant=tenant, principal_id=principal.id,
                              agent_id=agent_id)

        # 4. route — delegate to the tenant's host. Unknown route fails closed (TenantDenied), never a
        # fallthrough to a default tenant.
        try:
            return self._host.serve(tenant, agent_id, prompt)
        except TenantDenied as exc:
            return self._deny("route", str(exc), AskError.REFUSED, tenant=tenant,
                              principal_id=principal.id, agent_id=agent_id)
