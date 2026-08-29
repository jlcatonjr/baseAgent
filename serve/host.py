"""serve/host.py — `AppTierHost`, the reference wiring of the application tier (roadmap item 1, harness).

⚠ APP-TIER HOST, NOT A PRODUCTION HOST. It is named `AppTierHost` deliberately: it does NOT provide the
runtime unforgeability the word "production" would assert. It composes the app-tier controls (durable
store, egress mediation, backend timeout, token budget, audit) around the frozen Capability-Manager and
exposes a `serve(agent_id, prompt)` entry point. Every control is bypassable in-process (see each
module's header). It becomes a real boundary ONLY when hosted behind Layers A/B/C — see `BOUNDARY_NOTE`.

Readiness report §7 verdict (repeated because it governs this file): "Do not deploy the reference
implementation as-is as your safety boundary against untrusted agents."
"""
from __future__ import annotations

import time

from augment.caveat import CaveatSet, NO_CAVEATS
from augment.manager import Ask, AskError, ModelBackend
from serve.audit import AuditSink
from serve.egress import MediatedBackend
from serve.limits import TimeoutBackend, TokenBudget
from serve.store import PersistentCapabilityManager, PersistentPolicyStore


#: Where the app tier ends and the (operator-OOB) runtime boundary must begin.
BOUNDARY_NOTE = """\
BOUNDARY MARKER — everything in serve/ runs in the SAME address space as the agent, so it is app-tier
discipline, not enforcement. To make it a real boundary, the operator must run each agent's code in its
own WASM instance (Layer B, wasmtime — ABSENT in-session) under an OS sandbox with `deny network*`
(Layer C), so that (a) the backend object is not in the agent's address space, and (b) the agent's only
egress is through the MediatedBackend/proxy. Until then, the controls here bound cooperative code only.
Referenced now but still operator-OOB to ENFORCE: a secrets broker (`serve/secrets.py`, OP2 — resolves a
backend credential host-side; the real Vault/systemd-creds provider and address-space exclusion of the
secret stay OOB) and the egress proxy as the sole egress (`serve/deploy/egress_proxy.py` +
`egress-netns-wiring.sh`, OP1 — the reference handler + inert wiring; nftables/netns in force stays OOB).
Still not provided here at all (operator-OOB build-out, report §4/§5): the WASM/OS runtime boundary, a
request gateway (authN/Z), external telemetry/tracing, and closing the fail-open residuals
(enforce_decision_signing rename; PreToolUse gate). T6 (LLM-endpoint exfiltration) remains
bounded-never-closed regardless.\
"""


class AppTierHost:
    """Composes the app-tier controls around one tenant's Capability-Manager.

    Pipeline per served call: token-budget charge → the agent's `ModelAccess.ask` → complete mediation
    in the (persistent) manager → egress-mediated, timeout-bounded backend. Grants are minted here and
    kept per `agent_id` (the host stands in for the confined agent that would hold the handle). All
    outcomes are recorded to the durable audit ledger.
    """

    def __init__(self, backend: ModelBackend, *, store: PersistentPolicyStore | None = None,
                 tenant: str = "default", default_budget: int | None = None,
                 token_budget: int | None = None, timeout_s: float = 30.0,
                 egress_kwargs: dict | None = None, secrets: tuple | None = None,
                 secrets_auth=None, clock=time.time) -> None:
        self.store = store if store is not None else PersistentPolicyStore(":memory:")
        # Optional secrets broker (OP2 reference): inject the backend credential INNERMOST — closest to
        # the real backend, downstream of the egress DLP scan — so the broker never DLP-blocks its own
        # auth. When `secrets` is None the pipeline is byte-identical to before (back-compat: the
        # reflection-bypass test's manager._backend._backend._backend still reaches the raw backend).
        # NOT A BOUNDARY: the secret is resolved into this process; see serve/secrets.py.
        if secrets is not None:
            from serve.secrets import BrokeredBackend
            broker, secret_id = secrets
            backend = BrokeredBackend(backend, broker, secret_id, auth=secrets_auth)
        # backend pipeline: timeout innermost (wraps the real backend), egress outermost (scan first)
        wrapped = MediatedBackend(TimeoutBackend(backend, timeout_s=timeout_s), **(egress_kwargs or {}))
        self.egress = wrapped
        self.manager = PersistentCapabilityManager(wrapped, self.store, tenant=tenant,
                                                    default_budget=default_budget, clock=clock)
        self.audit = AuditSink(self.store, tenant=tenant, clock=clock)
        self._tokens = TokenBudget(token_budget) if token_budget is not None else None
        self._handles: dict = {}
        self._tenant = tenant

    def grant(self, agent_id: object, *, budget=None, caveats: CaveatSet = NO_CAVEATS, token_id=None):
        handle = self.manager.grant(agent_id, budget=budget, caveats=caveats, token_id=token_id)
        self._handles[agent_id] = handle
        self.audit.record(agent_id, "grant", budget=budget, token_id=str(token_id) if token_id else None)
        return handle

    def revoke(self, agent_id: object) -> None:
        self.manager.revoke(agent_id)
        self.audit.record(agent_id, "revoke")

    def set_tick(self, tick: int) -> None:
        self.manager.set_tick(tick)

    def serve(self, agent_id: object, prompt: str) -> Ask:
        """The host entry point: mediate one `ask` for `agent_id`. Fail-closed on unknown agent, over
        token-budget, or any downstream refusal."""
        handle = self._handles.get(agent_id)
        if handle is None:
            self.audit.record(agent_id, "denied", why="not-granted")
            return Ask.err(AskError(AskError.REFUSED, "agent not granted a model capability"))
        if self._tokens is not None and not self._tokens.charge(agent_id, prompt):
            self.audit.record(agent_id, "denied", why="token-budget")
            return Ask.err(AskError(AskError.RATE_LIMITED, "token budget exhausted"))
        # the manager records the ask outcome to the ledger itself (PersistentCapabilityManager._ask)
        return handle.ask(prompt)
