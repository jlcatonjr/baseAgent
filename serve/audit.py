"""serve/audit.py — structured audit events → the durable ledger + JSON-lines export (roadmap item 4/G).

APPLICATION-TIER observability. Real, in that the records are durable (via `PersistentPolicyStore`), but
it observes only what flows through this host — an agent that bypasses the host (module headers passim)
generates no record. It is a truthful log of the app-tier decisions, not proof the agent did nothing
else. Metrics/tracing to an external system remain OOB (report §4 G).
"""
from __future__ import annotations

import json
import time

from serve.store import PersistentPolicyStore


class AuditSink:
    """Append structured events to the store's audit ledger and export them as JSON lines.

    Events are dicts with an `event` name; `grant`, `revoke`, and `ask` are the built-ins the host
    emits. `export_jsonl()` yields the ledger for shipping to a log system (the shipping itself is OOB).
    """

    def __init__(self, store: PersistentPolicyStore, *, tenant: str = "default", clock=time.time) -> None:
        self._store = store
        self._tenant = tenant
        self._clock = clock

    def record(self, agent_id: object, event: str, **detail) -> None:
        self._store.append_audit(self._tenant, agent_id, event, detail, ts=self._clock())

    def events(self) -> list:
        return self._store.audit_events(self._tenant)

    def export_jsonl(self) -> str:
        return "\n".join(json.dumps(e, sort_keys=True) for e in self.events())
