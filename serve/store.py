"""serve/store.py — durable persistence for the Capability-Manager (roadmap item 4).

APPLICATION-TIER — but this module's guarantee (durability) is the one that is *genuinely real* at the
app tier: it does not depend on the runtime boundary. It closes a fail-open residual the readiness
report §4 names — "revocation/budget state is in-memory; a restart forgets who was revoked." With a
`PersistentCapabilityManager`, a revoked agent stays revoked and a spent budget stays spent across a
process restart.

NOT-A-BOUNDARY caveat (applies to the *authority* being persisted, not the durability): the manager
this wraps is still "discipline, not a runtime boundary" (its own docstring) — reflection can reach
`handle._manager._backend` in-process. Persisting revocation state does not change that; it only makes
the app-tier decisions survive a restart. Enforcement against an adversarial agent still needs Layers
A/B/C (wasmtime/OS — ABSENT).
"""
from __future__ import annotations

import json
import sqlite3
import time
from typing import Optional

from augment.caveat import CaveatSet, NO_CAVEATS
from augment.manager import Ask, CapabilityManager, ModelAccess, ModelBackend


class PersistentPolicyStore:
    """A durable SQLite store for the manager's policy state + an append-only audit ledger.

    Keys are stringified (`str(agent_id)`), so agent/tenant/token ids must be stable strings or ints —
    a reasonable constraint for a served deployment. Tables:
      revoked_agents(tenant, agent_id)      revoked_tokens(tenant, token_id)
      budgets(tenant, agent_id, remaining)  audit(ts, tenant, agent_id, event, detail)

    The shared LLM gateway (`serve/llm_gateway.py`) also keeps its durable counters in `budgets`, under the tenant
    `__gateway__` (a name no session may take): `session:<name>` is a session's remaining calls, `run_calls` the
    calls made across all sessions (against the run call cap) and `spend_microusd` the spend so far (against the
    global ceiling). Its per-session managers use the session's name as their tenant.
    """

    def __init__(self, path: str = ":memory:", *, check_same_thread: bool = True) -> None:
        # `check_same_thread=False` lets a threaded server (serve/llm_gateway.py) share one connection; the caller
        # then serializes every call itself (the gateway wraps the store in a lock).
        self._db = sqlite3.connect(path, check_same_thread=check_same_thread)
        self._db.execute("PRAGMA journal_mode=WAL")
        self._db.executescript(
            """
            CREATE TABLE IF NOT EXISTS revoked_agents (tenant TEXT, agent_id TEXT, PRIMARY KEY (tenant, agent_id));
            CREATE TABLE IF NOT EXISTS revoked_tokens (tenant TEXT, token_id TEXT, PRIMARY KEY (tenant, token_id));
            CREATE TABLE IF NOT EXISTS budgets (tenant TEXT, agent_id TEXT, remaining INTEGER, PRIMARY KEY (tenant, agent_id));
            CREATE TABLE IF NOT EXISTS audit (ts REAL, tenant TEXT, agent_id TEXT, event TEXT, detail TEXT);
            """
        )
        self._db.commit()

    # -- revocation (durable) ----------------------------------------------------------------------
    def add_revoked(self, tenant: str, agent_id: object) -> None:
        self._db.execute("INSERT OR IGNORE INTO revoked_agents VALUES (?,?)", (tenant, str(agent_id)))
        self._db.commit()

    def add_revoked_token(self, tenant: str, token_id: object) -> None:
        self._db.execute("INSERT OR IGNORE INTO revoked_tokens VALUES (?,?)", (tenant, str(token_id)))
        self._db.commit()

    def revoked_agents(self, tenant: str) -> set:
        return {r[0] for r in self._db.execute("SELECT agent_id FROM revoked_agents WHERE tenant=?", (tenant,))}

    def revoked_tokens(self, tenant: str) -> set:
        return {r[0] for r in self._db.execute("SELECT token_id FROM revoked_tokens WHERE tenant=?", (tenant,))}

    # -- budgets (durable) -------------------------------------------------------------------------
    def set_budget(self, tenant: str, agent_id: object, remaining: int) -> None:
        self._db.execute(
            "INSERT INTO budgets VALUES (?,?,?) ON CONFLICT(tenant, agent_id) DO UPDATE SET remaining=excluded.remaining",
            (tenant, str(agent_id), int(remaining)),
        )
        self._db.commit()

    def budgets(self, tenant: str) -> dict:
        return {r[0]: r[1] for r in self._db.execute("SELECT agent_id, remaining FROM budgets WHERE tenant=?", (tenant,))}

    # -- audit ledger (append-only) ----------------------------------------------------------------
    def append_audit(self, tenant: str, agent_id: object, event: str, detail: dict, *, ts: float) -> None:
        self._db.execute("INSERT INTO audit VALUES (?,?,?,?,?)", (ts, tenant, str(agent_id), event, json.dumps(detail, sort_keys=True)))
        self._db.commit()

    def audit_events(self, tenant: Optional[str] = None) -> list:
        if tenant is None:
            rows = self._db.execute("SELECT ts, tenant, agent_id, event, detail FROM audit ORDER BY ts")
        else:
            rows = self._db.execute("SELECT ts, tenant, agent_id, event, detail FROM audit WHERE tenant=? ORDER BY ts", (tenant,))
        return [{"ts": r[0], "tenant": r[1], "agent_id": r[2], "event": r[3], "detail": json.loads(r[4])} for r in rows]

    def close(self) -> None:
        self._db.close()


class PersistentCapabilityManager(CapabilityManager):
    """A `CapabilityManager` whose revocation + budget state is written through to a
    `PersistentPolicyStore` and re-hydrated on construction — so a restart preserves it. Also records
    an audit event for every `ask` outcome (into the store's ledger). Everything else — the complete-
    mediation ordering, fail-closed posture, confused-deputy binding — is inherited unchanged.

    NOT A BOUNDARY: durability of the decisions, not unforgeability of the authority (see module head).
    """

    def __init__(self, backend: ModelBackend, store: PersistentPolicyStore, *,
                 tenant: str = "default", default_budget: int | None = None,
                 clock=time.time) -> None:
        super().__init__(backend, default_budget=default_budget)
        self._store = store
        self._tenant = tenant
        self._clock = clock
        # hydrate durable state written by a previous process
        self._revoked |= store.revoked_agents(tenant)
        self._revoked_tokens |= store.revoked_tokens(tenant)
        self._budget.update(store.budgets(tenant))

    # write-through the durable decisions
    def revoke(self, agent_id: object) -> None:
        super().revoke(agent_id)
        self._store.add_revoked(self._tenant, agent_id)

    def revoke_token(self, token_id: object) -> None:
        super().revoke_token(token_id)
        self._store.add_revoked_token(self._tenant, token_id)

    def grant(self, agent_id: object, *, budget=None, caveats: CaveatSet = NO_CAVEATS, token_id=None,
              sampling: object = None) -> ModelAccess:
        # Signature mirrors CapabilityManager.grant (incl. `sampling`), so the durable tier never drops a
        # grant parameter the in-memory manager accepts.
        handle = super().grant(agent_id, budget=budget, caveats=caveats, token_id=token_id, sampling=sampling)
        if agent_id in self._budget:
            self._store.set_budget(self._tenant, agent_id, self._budget[agent_id])
        return handle

    def _ask(self, agent_id, prompt, caveats=NO_CAVEATS, token_id=None, sampling=None, tools=None,
             tool_exec=None) -> Ask:
        # Signature mirrors CapabilityManager._ask: ModelAccess.ask passes `sampling` and ask_tool passes
        # `tools`/`tool_exec`; all are forwarded unchanged so the mediation order (revocation, budget, caveats,
        # backend) stays the base class's. This override only adds write-through persistence and the audit.
        result = super()._ask(agent_id, prompt, caveats, token_id, sampling, tools, tool_exec)
        # persist any budget change and record the outcome (append-only audit)
        if agent_id in self._budget:
            self._store.set_budget(self._tenant, agent_id, self._budget[agent_id])
        detail = {"ok": result.is_ok}
        if not result.is_ok and result.error is not None:
            detail["error"] = result.error.kind
        self._store.append_audit(self._tenant, agent_id, "ask", detail, ts=self._clock())
        return result
