"""Capability-Manager + the `ask-the-model` augmentation capability — the Track C *logic* tier.

This is the runnable reference for the **augmented-agent tier** (doc 01 §4, doc 03 §4.B.1, WIT
`interface model-access` + `world augmented-agent`). An agent becomes *augmented* — and enters the
assumed-adversarial, mediated tier — the moment its endowment includes the `model` capability minted
here. Everything in this module engages **only** for augmented agents; a plain agent never holds a
`ModelAccess`, so it pays none of this cost (the efficiency invariant, doc 03 §1.1).

What this realizes, and what it does NOT
----------------------------------------
It realizes the **enforcement site and its policy**, in-process, validatable in-session:

  * **Complete mediation (verify-before-trust).** The `CapabilityManager` is the *sole importer* of
    the real model backend. An agent never holds the backend — only an unforgeable `ModelAccess`
    handle whose every `ask()` routes back through `_ask()`, which checks *before* it trusts.
  * **Call-time revocation.** `revoke(agent_id)` flips a flag read on *every* subsequent call, so
    authority is withdrawn immediately, not at some cache boundary (doc 03 T2, doc 06 revocation).
  * **Budget / rate attenuation, fail-closed.** Each grant carries a call budget; exhaustion returns
    `rate-limited` rather than calling the backend. The default on *any* internal error is refusal.
  * **Confused-deputy safety.** A handle is bound to one `agent_id`; agent B's handle cannot spend
    agent A's budget or borrow A's authority — the manager attributes every call to the bound id.

HONEST CEILING (doc 01 §2 / §8, doc 03 Layers B/C — the part that is OPERATOR-OOB here):
In Python this mediation is **discipline + policy, not a runtime boundary**. The handle keeps the
manager in a private slot, but reflection (`gc`, `object.__getattribute__`) could still reach
`handle._manager._backend`. The *real* boundary — where the agent's code runs in a separate WASM
instance / OS process and the backend object is simply **not in its address space** (Layer B WASM,
Layer C OS sandbox) — is exactly what this reference does not build in-session (the toolchains are
blocked). What is real here is the enforcement *logic* every layer must run at the site; the layers
are what make it unforgeable. That split is the whole point of the tier boundary.
"""
from __future__ import annotations

from typing import Protocol

from baseagent.capability import Capability
from augment.caveat import Caveat, CaveatSet, NO_CAVEATS


# -- the WIT `variant ask-error { rate-limited, refused(string), backend-unavailable }` --------------
class AskError:
    """An `ask` failure, mirroring the WIT `ask-error` variant. Data, not an exception, so a mediated
    refusal is an ordinary value an agent must handle — the augmentation can always fail closed."""

    __slots__ = ("kind", "reason")

    RATE_LIMITED = "rate-limited"
    REFUSED = "refused"
    BACKEND_UNAVAILABLE = "backend-unavailable"

    def __init__(self, kind: str, reason: str = "") -> None:
        self.kind = kind
        self.reason = reason

    def __repr__(self) -> str:
        return f"AskError({self.kind}{(': ' + self.reason) if self.reason else ''})"


# -- the WIT `result<string, ask-error>` ------------------------------------------------------------
class Ask:
    """A result of `ask()`: either `ok` (a completion string) or `err` (an `AskError`).

    Mirrors WIT `result<string, ask-error>` so the port surface is identical across languages. Use
    `.is_ok`; read `.value` on success or `.error` on failure. `unwrap_or(default)` is the fail-safe
    accessor an agent typically uses so a refusal degrades to a default action, never a crash."""

    __slots__ = ("is_ok", "value", "error")

    def __init__(self, is_ok: bool, value: str | None, error: AskError | None) -> None:
        self.is_ok = is_ok
        self.value = value
        self.error = error

    @classmethod
    def ok(cls, value: str) -> "Ask":
        return cls(True, value, None)

    @classmethod
    def err(cls, error: AskError) -> "Ask":
        return cls(False, None, error)

    def unwrap_or(self, default: str) -> str:
        return self.value if self.is_ok else default


class ModelBackend(Protocol):
    """The real completion engine (an LLM, a Goose harness, a stub). The manager is its SOLE holder;
    it is never handed to an agent. May raise to simulate an unavailable backend."""

    def answer(self, prompt: str) -> str: ...


# -- the attenuated capability an augmented agent actually holds ------------------------------------
class ModelAccess(Capability):
    """The `ask-the-model` capability (WIT `resource model`): an unforgeable, attenuated handle.

    It exposes exactly one method — `ask(prompt) -> Ask` — and holds NO reference to the backend and
    NO authority over any other agent. It is bound to its owner's `agent_id`, so it cannot be used to
    act on another agent's behalf (confused-deputy safety). It is the ONLY new thing an augmented
    agent's endowment gains over a plain agent's (doc 01 §4)."""

    __slots__ = ("_manager", "_agent_id", "_caveats", "_token_id")

    def __init__(self, manager: "CapabilityManager", agent_id: object,
                 caveats: CaveatSet = NO_CAVEATS, token_id: object = None) -> None:
        self._manager = manager
        self._agent_id = agent_id
        self._caveats = caveats
        self._token_id = token_id

    def ask(self, prompt: str) -> Ask:
        # Every call re-enters the manager — the sole mediation path. The handle decides nothing.
        return self._manager._ask(self._agent_id, prompt, self._caveats, self._token_id)

    def attenuate(self, *more: Caveat) -> "ModelAccess":
        """Delegation-by-attenuation (macaroon/Biscuit lineage): return a STRICTLY NARROWER handle —
        same agent + token, caveats = this handle's plus `more`. Monotonic: you can only add
        restrictions, never lift them, so handing this on can never widen authority."""
        return ModelAccess(self._manager, self._agent_id,
                           self._caveats.attenuate(*more), self._token_id)


# -- the enforcement site ---------------------------------------------------------------------------
class CapabilityManager:
    """The sole importer of the model backend and the single site every `ask` is mediated at.

    The model (authority root) creates ONE manager, hands it the backend, and `grant(agent_id, ...)`s
    a `ModelAccess` into each augmented agent's endowment. The manager holds all policy state
    (revocation set + per-agent budget + call accounting); the handles hold none."""

    __slots__ = ("_backend", "_default_budget", "_revoked", "_budget", "_calls", "_denied",
                 "_denied_kind", "_revoked_tokens", "_tick")

    def __init__(self, backend: ModelBackend, *, default_budget: int | None = None) -> None:
        self._backend = backend
        self._default_budget = default_budget
        self._revoked: set = set()
        self._budget: dict = {}          # agent_id -> remaining calls (absent = unlimited)
        self._calls: dict = {}           # agent_id -> successful calls (accounting)
        self._denied: dict = {}          # agent_id -> denied calls (accounting; TOTAL, all kinds)
        self._denied_kind: dict = {}     # agent_id -> {kind: count} — distinguishes FREE rate-limit
                                         # from BILLED backend-unavailable (the cost-truth), plus
                                         # revoked / refused. Sum equals `_denied` by construction.
        self._revoked_tokens: set = set()  # token ids revoked (call-time, Track D revocation set)
        self._tick: int = 0              # model clock, for time caveats (expires_after_tick)

    # -- clock (model sets it each step; time-based caveats read it) --------------------------------
    def set_tick(self, tick: int) -> None:
        self._tick = int(tick)

    # -- granting (the augmentation seam) ----------------------------------------------------------
    def grant(self, agent_id: object, *, budget: int | None = None,
              caveats: CaveatSet = NO_CAVEATS, token_id: object = None) -> ModelAccess:
        """Mint the `model` capability for one agent, optionally with a call budget, an attenuation
        `caveats` set (Track D), and a `token_id` for call-time revocation. This is what an augmented
        agent's `endowment.augmented(model=...)` receives; the agent can `.attenuate(...)` it further
        before delegating (never wider)."""
        b = budget if budget is not None else self._default_budget
        if b is not None:
            self._budget[agent_id] = b
        return ModelAccess(self, agent_id, caveats, token_id)

    def revoke_token(self, token_id: object) -> None:
        """Revoke a specific delegated token id (Track D revocation set) — read on every call."""
        self._revoked_tokens.add(token_id)

    # -- revocation (call-time) --------------------------------------------------------------------
    def revoke(self, agent_id: object) -> None:
        """Withdraw an agent's model authority. Read on the NEXT call — immediate, not deferred."""
        self._revoked.add(agent_id)

    def is_revoked(self, agent_id: object) -> bool:
        return agent_id in self._revoked

    # -- the sole mediation path -------------------------------------------------------------------
    def _ask(self, agent_id: object, prompt: str,
             caveats: CaveatSet = NO_CAVEATS, token_id: object = None) -> Ask:
        """Complete mediation: check revocation (agent + token), budget, THEN caveats, THEN (and only
        then) call the backend.

        Verify-before-trust ordering matters — a revoked, out-of-budget, or caveat-denied agent never
        reaches the backend at all. Any backend exception fails closed as `backend-unavailable`."""
        # 1. call-time revocation (agent-level, then delegated-token-level)
        if agent_id in self._revoked or (token_id is not None and token_id in self._revoked_tokens):
            self._deny(agent_id, "revoked")
            return Ask.err(AskError(AskError.REFUSED, "capability revoked"))
        # 2. budget / rate attenuation
        if agent_id in self._budget:
            if self._budget[agent_id] <= 0:
                self._deny(agent_id, AskError.RATE_LIMITED)   # FREE — never reached the backend
                return Ask.err(AskError(AskError.RATE_LIMITED))
        # 3. caveat-policy attenuation (Track D): ALL caveats must pass, fail-closed, unknown-op-reject
        if len(caveats):
            facts = {"tick": self._tick, "prompt": prompt, "agent_id": agent_id,
                     "calls": self._calls.get(agent_id, 0)}
            decision = caveats.evaluate(facts)
            if not decision.ok:
                self._deny(agent_id, "refused")
                return Ask.err(AskError(AskError.REFUSED, decision.reason))
        # 4. now trust the backend (attributed to this agent_id)
        try:
            value = self._backend.answer(prompt)
        except Exception as exc:  # fail closed — a broken backend never leaks into agent logic
            self._deny(agent_id, AskError.BACKEND_UNAVAILABLE)  # BILLED — reached the provider, then failed
            return Ask.err(AskError(AskError.BACKEND_UNAVAILABLE, type(exc).__name__))
        # 5. account for the successful call
        if agent_id in self._budget:
            self._budget[agent_id] -= 1
        self._calls[agent_id] = self._calls.get(agent_id, 0) + 1
        return Ask.ok(value)

    # -- accounting (model-side observability; not exposed to agents) ------------------------------
    def _deny(self, agent_id: object, kind: str) -> None:
        """Record one denial, both in the TOTAL (`_denied`, backward-compatible) and per-kind
        (`_denied_kind`). Called at each early return in `_ask` BEFORE the backend; it never runs after a
        successful call, so budget is never decremented for a denial (the fail-closed invariant)."""
        self._denied[agent_id] = self._denied.get(agent_id, 0) + 1
        per = self._denied_kind.setdefault(agent_id, {})
        per[kind] = per.get(kind, 0) + 1

    def calls_by(self, agent_id: object) -> int:
        return self._calls.get(agent_id, 0)

    def denials_by(self, agent_id: object) -> int:
        return self._denied.get(agent_id, 0)

    def denials_by_kind(self, agent_id: object) -> dict:
        """Per-kind denial breakdown: {"rate-limited": n (FREE), "backend-unavailable": n (BILLED),
        "revoked": n, "refused": n}. Distinguishes the free budget-exhaustion path from the billed
        provider-then-failed path — the split the cost/failure accounting needs. Sums to `denials_by`."""
        return dict(self._denied_kind.get(agent_id, {}))

    def remaining_budget(self, agent_id: object) -> int | None:
        return self._budget.get(agent_id)
