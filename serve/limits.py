"""serve/limits.py — app-tier resource accounting (roadmap item 2, honestly scoped).

⚠ NOT A RUNTIME BOUNDARY, and specifically NOT preemptive resource control. Real CPU/memory/wall-clock
isolation of an agent needs the runtime boundary — `wasmtime` fuel/epoch + memory limits (report §3 row
C; wasmtime ABSENT in-session). Nothing here can stop a runaway CPU-bound agent: Python cannot preempt a
synchronous in-process call, and threads cannot be killed. What this module honestly provides:

  * `TimeoutBackend` — a timeout on the *backend call* (an LLM/network round-trip), run in a worker
    thread so a hung backend fails closed instead of blocking the host. It bounds **backend latency**,
    NOT agent compute — a CPU-bound agent that never calls the backend is unaffected.
  * `TokenBudget` — a durable-friendly counter for prompt "tokens" (bytes here) per agent, so a chatty
    agent can be capped by volume as well as by call count. Accounting, bypassable in-process like the
    manager's own budget.
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, TimeoutError as _FTimeout
import contextvars
import threading

from augment.manager import ModelBackend


class BackendTimeout(Exception):
    """Raised when the wrapped backend does not answer within the deadline. The manager fails closed."""


class TimeoutBackend:
    """Wraps a `ModelBackend` and enforces a wall-clock timeout on `answer()` — for the *backend*, not
    the agent. If the backend hangs, the caller gets `BackendTimeout` (→ fail-closed) instead of a stuck
    host. Note: the worker thread may keep running after a timeout (Python can't kill it); this bounds
    the host's *wait*, not the backend's CPU. When an optional `cancel_event` is supplied (used by
    multi-call backends like `AgentTeamsRunnerBackend`), it is cleared before each call and set on
    timeout so the backend stops cooperatively before making any further paid calls.
    """

    def __init__(
        self,
        backend: ModelBackend,
        *,
        timeout_s: float = 30.0,
        max_workers: int = 4,
        cancel_event: "threading.Event | None" = None,
    ) -> None:
        if isinstance(max_workers, bool) or not isinstance(max_workers, int) or max_workers < 1:
            raise ValueError(f"max_workers must be a positive int (got {max_workers!r})")
        self._backend = backend
        self._timeout = timeout_s
        self._pool = ThreadPoolExecutor(max_workers=max_workers)
        self._cancel_event = cancel_event

    def answer(self, prompt: str) -> str:
        if self._cancel_event is not None:
            self._cancel_event.clear()
        # The worker runs in the caller's context (a copy), so context-local state such as a sealed backend's bound
        # per-call identity (seed_policy) reaches the call; without it the backend refuses (fail-closed).
        fut = self._pool.submit(contextvars.copy_context().run, self._backend.answer, prompt)
        try:
            return fut.result(timeout=self._timeout)
        except _FTimeout:
            if self._cancel_event is not None:
                self._cancel_event.set()
            raise BackendTimeout(f"backend exceeded {self._timeout}s")


class TokenBudget:
    """Per-agent volume accounting (bytes-as-tokens). `charge(agent_id, prompt)` returns False when the
    agent is over budget — the host then fails the call closed. Accounting, not a boundary."""

    __slots__ = ("_cap", "_used")

    def __init__(self, per_agent_tokens: int) -> None:
        self._cap = int(per_agent_tokens)
        self._used: dict = {}

    def charge(self, agent_id: object, prompt: str) -> bool:
        used = self._used.get(agent_id, 0) + len(prompt.encode("utf-8"))
        if used > self._cap:
            return False
        self._used[agent_id] = used
        return True

    def used(self, agent_id: object) -> int:
        return self._used.get(agent_id, 0)
