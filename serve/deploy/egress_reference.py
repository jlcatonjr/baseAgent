"""serve/deploy/egress_reference.py — the egress-plane CONTROL POINT (Plan A / A1), reference.

⚠ REFERENCE / BLUEPRINT, NOT A NETWORK BOUNDARY. This is the *control logic* a real forward proxy would
run at the single sanctioned egress: allowlist ONE endpoint, DLP-scan outbound payloads, rate/size cap.
It **bounds T6, never closes it** (an adversarial agent still encodes data into legitimate prompts). And
it is only a *boundary* when the OS layer (Layer C: a network namespace / nftables `deny network*` except
this proxy) forces the agent's sole egress through it — that OS wiring is **operator-OOB** (see
`docs/production-deployment-spec.md` [C]/[D]). In-process, an agent can bypass this exactly as
`serve/`'s reflection bypass shows; this is defense-in-depth for cooperative flow + the app-tier half of
a real egress proxy. Controls per `docs/specs/t6-bounding.spec.md` (Plan B owns that spec; Plan A owns
this mechanism).
"""
from __future__ import annotations

import time

from serve.egress import EgressBlocked, _TokenBucket, default_dlp_patterns


class EgressGuard:
    """The outbound decision an egress proxy makes per request: is the endpoint the ONE allowed one, is
    the payload free of secrets (DLP), within the size cap, and under the rate limit? Any failure raises
    `EgressBlocked` (fail-closed). This is the reusable control point; the proxy that *enforces* it as the
    only network path is the operator's OS/proxy deployment.
    """

    def __init__(self, allowed_endpoint: str, *, dlp_patterns=None, max_bytes: int = 8192,
                 rate_capacity: int = 60, rate_per_sec: float = 1.0, clock=time.monotonic) -> None:
        self.allowed_endpoint = allowed_endpoint
        self._dlp = default_dlp_patterns() if dlp_patterns is None else list(dlp_patterns)
        self._max_bytes = max_bytes
        self._bucket = _TokenBucket(rate_capacity, rate_per_sec, clock)
        self.blocked = 0  # observability (cooperative path)

    def check(self, endpoint: str, payload: str) -> None:
        """Raise EgressBlocked if this outbound (endpoint, payload) violates the egress policy."""
        if endpoint != self.allowed_endpoint:
            self.blocked += 1
            raise EgressBlocked(f"endpoint not allow-listed: {endpoint!r} (only {self.allowed_endpoint!r})")
        if len(payload.encode("utf-8")) > self._max_bytes:
            self.blocked += 1
            raise EgressBlocked(f"payload exceeds {self._max_bytes} bytes")
        for pat in self._dlp:
            if pat.search(payload):
                self.blocked += 1
                raise EgressBlocked(f"outbound DLP: {pat.pattern[:24]}")
        if not self._bucket.take():
            self.blocked += 1
            raise EgressBlocked("rate limit exceeded")

    def allow(self, endpoint: str, payload: str) -> bool:
        """Convenience boolean form; True iff the outbound is permitted.

        ⚠ NOT side-effect-free: it calls `check()`, so a permitted call **consumes a rate-limit token**
        (and each call advances the bucket). Do not use `allow()` as a pure predicate or a dry-run probe
        — calling it twice costs two tokens. For a real request use `check()`/`handle()` once and act on
        the raise; `allow()` is a convenience for tests and single-shot decisions only."""
        try:
            self.check(endpoint, payload)
            return True
        except EgressBlocked:
            return False
