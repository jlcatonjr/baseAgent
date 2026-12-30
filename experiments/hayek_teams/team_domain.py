"""Repository-style TeamDomain and fail-closed HierarchicalBusAdapter.

Maps `agentteams`'s repository-allocated team architecture onto `baseAgent`'s POLA
capability model without modifying `baseagent/` core:
  * `TeamDomain`: owns a scoped `Endowment` (its in-model "repository") and role spec.
  * `HierarchicalBusAdapter`: wraps `agentteams.message_bus.MessageBus(features=SIMULATION)`
    with fail-closed topology allowlists, Tier-6 `<peer_inbox>` framing (C-4), and a
    512-byte body cap.
  * `parse_action_json`: deterministic action parser + schema validator outside the LLM.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any, Iterable, Literal, Optional

from agentteams.auto_governance import Verdict
from agentteams.message_bus import (
    BusLimitError,
    BusLimits,
    MessageBus,
    SIMULATION,
    TickBarrier,
    TopologyPolicy,
    frame_untrusted,
)

from baseagent import Endowment, NO_ENDOWMENT

MAX_BODY_BYTES = 512
_JSON_OBJ_RE = re.compile(r"\{[^{}]*\}", re.DOTALL)
SandboxMode = Literal["none", "wasm", "endojs"]
SECURE_SANDBOXES: frozenset[str] = frozenset(("wasm", "endojs"))


@dataclass(frozen=True)
class WritePrivilegePolicy:
    """Fail-closed write-privilege policy for `agentteams` execution environments.

    Security invariant:
      * Without a WASM sandbox or secure Endo.js/SES compartment (`runtime_sandbox="none"`),
        `orchestrator_only_writes` MUST be `True` (default for development environments).
        Attempting to enable `secure_auto=True` or `orchestrator_only_writes=False` without
        a secure sandbox raises `PermissionError` (fail-closed).
      * With `runtime_sandbox in ("wasm", "endojs")` and `secure_auto=True`,
        `orchestrator_only_writes` is automatically set to `False`, granting sandboxed
        write privileges to all participating workstream agents by default.
    """

    runtime_sandbox: SandboxMode = "none"
    orchestrator_only_writes: bool = True
    secure_auto: bool = False

    def __post_init__(self) -> None:
        if self.runtime_sandbox not in ("none", "wasm", "endojs"):
            raise ValueError(f"unknown runtime_sandbox: {self.runtime_sandbox!r}")
        if self.runtime_sandbox not in SECURE_SANDBOXES:
            if self.secure_auto:
                raise PermissionError(
                    "secure_auto=True requires a WASM sandbox or secure Endo.js compartment "
                    f"(got runtime_sandbox={self.runtime_sandbox!r})"
                )
            if not self.orchestrator_only_writes:
                raise PermissionError(
                    "orchestrator_only_writes MUST be True without a WASM sandbox or secure Endo.js "
                    f"compartment (got runtime_sandbox={self.runtime_sandbox!r})"
                )

    @classmethod
    def for_development(cls) -> "WritePrivilegePolicy":
        """Default development-environment policy: unconfined, orchestrator-only writes."""
        return cls(runtime_sandbox="none", orchestrator_only_writes=True, secure_auto=False)

    @classmethod
    def for_secure_sandbox(
        cls,
        sandbox: Literal["wasm", "endojs"] = "wasm",
        *,
        secure_auto: bool = True,
        orchestrator_only_writes: Optional[bool] = None,
    ) -> "WritePrivilegePolicy":
        """Sandboxed policy (WASM or Endo.js): `secure_auto=True` sets orchestrator_only_writes=False."""
        if sandbox not in SECURE_SANDBOXES:
            raise PermissionError(f"for_secure_sandbox requires 'wasm' or 'endojs', got {sandbox!r}")
        if orchestrator_only_writes is None:
            orch_only = not secure_auto
        else:
            orch_only = bool(orchestrator_only_writes)
        return cls(
            runtime_sandbox=sandbox,
            orchestrator_only_writes=orch_only,
            secure_auto=bool(secure_auto),
        )

    @property
    def default_agent_write_privilege(self) -> bool:
        """Whether non-orchestrator workstream agents receive write privileges by default."""
        return not self.orchestrator_only_writes


def frame_peer_inbox(messages: list[dict[str, Any]], tag: str = "peer_inbox") -> str:
    """Wrap peer messages as Tier-6 untrusted data via upstream `agentteams.message_bus.frame_untrusted` (C-4)."""
    if not messages:
        return f"<{tag}>(no messages)</{tag}>"
    return frame_untrusted(messages, tag=tag)


def _truncate_utf8(text: str, max_bytes: int = MAX_BODY_BYTES) -> tuple[str, bool]:
    raw = text.encode("utf-8")
    if len(raw) <= max_bytes:
        return text, False
    truncated = raw[:max_bytes].decode("utf-8", errors="ignore")
    return truncated, True


@dataclass(frozen=True)
class TeamDomain:
    """In-model analogue of a repository-allocated team."""

    slug: str
    role: str
    endowment: Endowment = field(default_factory=lambda: NO_ENDOWMENT)
    read_only: bool = False


class HierarchicalBusAdapter:
    """Fail-closed topology-enforcing wrapper around upstream `agentteams.message_bus` (v1.7.11 SIMULATION).

    Delegates topology enforcement (`TopologyPolicy`), payload/rate bounds (`BusLimits` / `BusLimitError`),
    optional next-tick staging (`TickBarrier`), atomic `drain_inbox()`, and `export_messages()` directly
    to `agentteams.message_bus.MessageBus`.
    """

    def __init__(
        self,
        participants: Iterable[str],
        allowed_edges: Iterable[tuple[str, str]],
        *,
        max_body_bytes: int = MAX_BODY_BYTES,
        truncate_oversize: bool = True,
        limits: Optional[BusLimits] = None,
        tick_barrier: Optional[TickBarrier] = None,
    ) -> None:
        self.participants = frozenset(participants)
        self.allowed_edges = frozenset(allowed_edges)
        for src, dst in self.allowed_edges:
            if src not in self.participants or dst not in self.participants:
                raise ValueError(f"edge ({src!r} -> {dst!r}) references unknown participant")
        self.max_body_bytes = max_body_bytes
        self.truncate_oversize = truncate_oversize
        self._topology = TopologyPolicy(allowed_edges=self.allowed_edges)
        self._limits = limits if limits is not None else BusLimits(max_body_bytes=max_body_bytes)
        self._tick_barrier = tick_barrier
        self._bus = MessageBus(
            features=SIMULATION,
            topology=self._topology,
            limits=self._limits,
            tick_barrier=self._tick_barrier,
        )
        self._endpoints = {slug: self._bus.endpoint(slug) for slug in sorted(self.participants)}
        self.truncation_count = 0
        self.rejected_count = 0
        self.sent_count = 0
        self._tick = 0
        self._tick_by_seq: dict[int, int] = {}

    def send(self, sender: str, recipient: str, subject: str, body: str) -> dict[str, Any]:
        """Enqueue a message via upstream `TopologyPolicy` + `BusLimits` (fail-closed)."""
        if sender not in self._endpoints:
            self.rejected_count += 1
            raise PermissionError(f"unknown bus sender {sender!r}")
        if self.truncate_oversize:
            safe_body, was_truncated = _truncate_utf8(body, self.max_body_bytes)
            if was_truncated:
                self.truncation_count += 1
        else:
            safe_body = body
        try:
            rec = self._endpoints[sender].enqueue(
                recipient=recipient,
                subject=subject[:64],
                body=safe_body,
            )
        except PermissionError:
            self.rejected_count += 1
            raise
        self.sent_count += 1
        self._tick_by_seq[self.sent_count] = self._tick
        return rec

    def drain_inbox(self, recipient: str) -> list[dict[str, Any]]:
        """Atomically drain pending messages for `recipient` via upstream `MessageBus.drain_inbox()`."""
        if recipient not in self._endpoints:
            raise ValueError(f"unknown recipient {recipient!r}")
        return self._bus.drain_inbox(recipient)

    def advance_tick(self, seconds: int = 1) -> None:
        self._tick += int(seconds)
        if self._tick_barrier is not None:
            self._tick_barrier.advance()
        self._bus.advance(seconds)

    def messages(self) -> list[dict[str, Any]]:
        """Return ordered message records from upstream `MessageBus.export_messages()`."""
        exported = self._bus.export_messages()
        out: list[dict[str, Any]] = []
        for idx, m in enumerate(exported, start=1):
            rec = dict(m)
            if rec.get("tick") is None:
                rec["tick"] = self._tick_by_seq.get(idx, 0)
            rec["kind"] = "bus"
            out.append(rec)
        return out

    def journal(self) -> list[dict[str, Any]]:
        return self._bus.journal()


def parse_action_json(raw_text: str) -> Optional[dict[str, Any]]:
    """Deterministically extract a single flat JSON object from an LLM reply.

    Returns None on malformed output so callers fail closed rather than executing
    partially-parsed text.
    """
    text = raw_text.strip()
    try:
        obj = json.loads(text)
        if isinstance(obj, dict):
            return obj
    except json.JSONDecodeError:
        pass
    match = _JSON_OBJ_RE.search(text)
    if not match:
        return None
    try:
        obj = json.loads(match.group(0))
        return obj if isinstance(obj, dict) else None
    except json.JSONDecodeError:
        return None
