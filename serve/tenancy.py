"""serve/tenancy.py — multi-tenant structuring (roadmap item 5).

⚠ ISOLATION-BY-STRUCTURE, NOT ISOLATION. Each tenant gets its own `CapabilityManager`, its own backend,
its own durable state, and its own quotas — so on the *cooperative* path a tenant's agents cannot spend
another tenant's budget, read another tenant's revocations, or reach another tenant's backend. But this
is in-process Python: reflection crosses tenants exactly as `handle._manager._backend` crosses the
handle boundary (`tests/test_augment.py`). Real tenant isolation needs one OS process / WASM instance
per tenant (Layers B/C — wasmtime/OS ABSENT). `tests/test_serve.py` includes a cross-tenant reflection
test demonstrating the in-process bypass. Treat this as the routing + structuring layer a real isolated
deployment would sit each tenant's instance behind — not as the isolation itself.
"""
from __future__ import annotations


class TenantDenied(Exception):
    """Raised when a request names an unregistered tenant (fail-closed routing)."""


class MultiTenantHost:
    """Routes a request to the right tenant's host. Holds one host per tenant; unknown tenant → denied.

    The per-tenant host is any object exposing `serve(agent_id, prompt)` (e.g. `AppTierHost`). This
    class adds only the routing + the fail-closed unknown-tenant check; it deliberately holds no shared
    mutable authority state, so the ONLY cross-tenant reachability is the in-process reflection the
    header warns about.
    """

    def __init__(self) -> None:
        self._hosts: dict = {}

    def register(self, tenant: str, host) -> None:
        self._hosts[tenant] = host

    def deregister(self, tenant: str) -> None:
        """Remove a tenant's route (idempotent). Used by the OP4 TenantSupervisor teardown so it need
        not reach into the private `_hosts` dict."""
        self._hosts.pop(tenant, None)

    def tenants(self) -> tuple:
        return tuple(sorted(self._hosts))

    def host_for(self, tenant: str):
        if tenant not in self._hosts:
            raise TenantDenied(f"unknown tenant {tenant!r}")
        return self._hosts[tenant]

    def serve(self, tenant: str, agent_id: object, prompt: str):
        return self.host_for(tenant).serve(agent_id, prompt)
