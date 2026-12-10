"""serve/deploy/egress_proxy.py — reference forward-proxy handler over EgressGuard (OP1 / A1).

⚠ REFERENCE, NOT A NETWORK BOUNDARY. This is the single choke point a real forward proxy would run: it
runs `EgressGuard` (allow-list one endpoint + DLP + rate + size) on every outbound request and forwards
only allowed calls. It becomes a *boundary* only when the OS layer (Layer C: a network namespace /
nftables `deny network*` except this proxy — see `egress-netns-wiring.sh`, operator-OOB) forces the
agent's SOLE egress through it. In-process an agent bypasses it exactly as `serve/`'s reflection bypass
shows. It **bounds T6, never closes it** (an adversary still encodes data into legitimate prompts).

The proxy forwards **nothing by default**: with no `forwarder` injected, an allowed call raises
`NotConfigured`, so the reference never makes a network call. A real deployment injects a forwarder that
signs and sends the request to the one allow-listed endpoint (and only that endpoint).
"""
from __future__ import annotations

from serve.deploy.egress_reference import EgressGuard
from serve.egress import EgressBlocked


class NotConfigured(Exception):
    """Raised when an allowed call has no forwarder to send it — the reference proxy forwards nothing by
    default, on purpose (it makes no real network call in-session)."""


class EgressProxy:
    """One outbound choke point. `handle(endpoint, payload)` checks the request with `EgressGuard` and,
    if allowed, forwards it via the injected `forwarder(endpoint, payload)`; a blocked request raises
    `EgressBlocked` (fail-closed) and is never forwarded. Counters are app-tier observability only."""

    def __init__(self, allowed_endpoint: str, *, forwarder=None, **guard_kwargs) -> None:
        self._guard = EgressGuard(allowed_endpoint, **guard_kwargs)
        self._forwarder = forwarder
        self.allowed = 0
        self.denied = 0

    def handle(self, endpoint: str, payload: str):
        try:
            self._guard.check(endpoint, payload)   # raises EgressBlocked on endpoint/DLP/size/rate
        except EgressBlocked:
            self.denied += 1
            raise
        self.allowed += 1
        if self._forwarder is None:
            raise NotConfigured("no forwarder configured; the reference proxy forwards nothing")
        return self._forwarder(endpoint, payload)
