"""serve/egress.py — outbound mediation of the one sanctioned model endpoint (roadmap item 3).

⚠ READ THIS BEFORE BELIEVING THIS BOUNDS ANYTHING. An in-process Python `MediatedBackend` is **not a
network egress boundary**. Doc 03 §6.2: the real deny-network is Seatbelt/kernel-level; a proxy only
*re-allows* one endpoint. This filter bounds T6 (the LLM-endpoint exfiltration residual, doc 03 §5.1)
**ONLY** when Layer C (`deny network*`, ABSENT here) and Layer B (no ambient import) already force the
agent's *sole* path to the model to be through this object. Against the doc-03 adversary running
in-process, this bounds NOTHING: the agent need not call this — it can open its own HTTP client, or
reach `handle._manager._backend` by the reflection `tests/test_augment.py` demonstrates, and egress
freely. At the app tier this is **defense-in-depth for cooperative code, not a T6 bound**. T6 is
⛔ bounded-never-closed; nothing here changes that. `tests/test_serve.py` includes a bypass test that
egresses *without* going through this filter, on purpose.

What it does provide (for cooperative flow, and as the app-tier half of a real egress proxy): an
allow-list of one backend, an outbound DLP scan (refuse prompts carrying secrets), a size cap, and a
token-bucket rate limit. All fail closed (a block raises `EgressBlocked`, which the manager turns into
a fail-closed `backend-unavailable`).
"""
from __future__ import annotations

import re
import time

from augment.manager import ModelBackend


class EgressBlocked(Exception):
    """Raised by `MediatedBackend` when an outbound call is refused (DLP / size / rate). The manager's
    `_ask` catches any backend exception and fails closed, so a block never reaches agent logic as data
    it could act on."""


def default_dlp_patterns() -> list:
    """A starter outbound-DLP set: obvious secret shapes. A real deployment tunes this + adds the
    OWASP-LLM outbound screening (doc 03 §5.1). Deliberately conservative — this is illustrative."""
    return [
        re.compile(r"AKIA[0-9A-Z]{16}"),                         # AWS access key id
        re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),       # PEM private key
        re.compile(r"sk-[A-Za-z0-9]{20,}"),                       # OpenAI-style secret key
        re.compile(r"ghp_[A-Za-z0-9]{36}"),                       # GitHub PAT
        re.compile(r"xox[baprs]-[A-Za-z0-9-]{10,}"),              # Slack token
    ]


class _TokenBucket:
    def __init__(self, capacity: int, refill_per_sec: float, clock=time.monotonic) -> None:
        self.capacity = capacity
        self.tokens = float(capacity)
        self.refill = refill_per_sec
        self.clock = clock
        self.last = clock()

    def take(self) -> bool:
        now = self.clock()
        self.tokens = min(self.capacity, self.tokens + (now - self.last) * self.refill)
        self.last = now
        if self.tokens >= 1.0:
            self.tokens -= 1.0
            return True
        return False


class MediatedBackend:
    """Wraps a `ModelBackend`, applying app-tier outbound controls before delegating. It IS the backend
    the manager holds, so — for a *cooperative* agent whose only model path is the manager — every
    `ask` is scanned/limited here. See the module header for why this is not a boundary against an
    adversarial agent.
    """

    def __init__(self, backend: ModelBackend, *, dlp_patterns=None, max_prompt_bytes: int = 8192,
                 rate_capacity: int = 60, rate_per_sec: float = 1.0, clock=time.monotonic) -> None:
        self._backend = backend
        self._dlp = default_dlp_patterns() if dlp_patterns is None else list(dlp_patterns)
        self._max_bytes = max_prompt_bytes
        self._bucket = _TokenBucket(rate_capacity, rate_per_sec, clock)
        self.blocked = 0  # app-tier observability (cooperative-path only)

    def answer(self, prompt: str) -> str:
        # size cap
        if len(prompt.encode("utf-8")) > self._max_bytes:
            self.blocked += 1
            raise EgressBlocked(f"prompt exceeds {self._max_bytes} bytes")
        # outbound DLP — refuse a prompt carrying an obvious secret
        for pat in self._dlp:
            if pat.search(prompt):
                self.blocked += 1
                raise EgressBlocked(f"outbound DLP: {pat.pattern[:24]}")
        # rate limit
        if not self._bucket.take():
            self.blocked += 1
            raise EgressBlocked("rate limit exceeded")
        return self._backend.answer(prompt)
