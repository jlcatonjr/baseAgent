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

    __slots__ = ("is_ok", "value", "error", "meta")

    def __init__(self, is_ok: bool, value: str | None, error: AskError | None) -> None:
        self.is_ok = is_ok
        self.value = value
        self.error = error
        # `meta` (A12 item 2): OPTIONAL, JSON-plain information ABOUT the call (tokens, latency, the served
        # provider and model version, a decisions model's distribution). It is data, confers no authority,
        # and is not part of the WIT `result<string, ask-error>` contract. `None` unless a backend returned
        # a `Reply` (see `_ask` step 5); every pre-existing path leaves it `None`.
        self.meta = None

    @classmethod
    def ok(cls, value: str, meta: "dict | None" = None) -> "Ask":
        a = cls(True, value, None)
        a.meta = meta
        return a

    @classmethod
    def err(cls, error: AskError) -> "Ask":
        return cls(False, None, error)

    def unwrap_or(self, default: str) -> str:
        return self.value if self.is_ok else default


class Reply(str):
    """A backend's completion text carrying call metadata (A12 item 2). A `str` subclass, so every consumer
    that treats a reply as text keeps working; the manager unwraps it at the success site into a plain `str`
    value plus a fresh JSON-plain `Ask.meta` dict. Backends that return a plain `str` are unaffected."""

    __slots__ = ("meta",)

    def __new__(cls, text: str, meta: "dict | None" = None) -> "Reply":
        obj = super().__new__(cls, text)
        obj.meta = meta
        return obj


class MetaError(TypeError):
    """A `Reply.meta` that is not JSON-plain (str, int, finite float, bool, None, list, str-keyed dict)."""


def json_plain(obj: object, _depth: int = 0) -> object:
    """A fresh deep copy of `obj` restricted to JSON-plain values; anything else raises `MetaError`.
    The copy shares nothing with the backend's object, so a backend cannot mutate a recorded receipt."""
    if _depth > 32:
        raise MetaError("meta nested too deeply")
    if obj is None or isinstance(obj, bool) or type(obj) is int or type(obj) is str:
        return obj
    if type(obj) is float:
        if obj != obj or obj in (float("inf"), float("-inf")):
            raise MetaError("meta holds a non-finite float")
        return obj
    if type(obj) in (list, tuple):
        return [json_plain(v, _depth + 1) for v in obj]
    if type(obj) is dict:
        out = {}
        for k, v in obj.items():
            if type(k) is not str:
                raise MetaError("meta keys must be str")
            out[k] = json_plain(v, _depth + 1)
        return out
    raise MetaError(f"meta holds a non-JSON-plain {type(obj).__name__}")


class ModelBackend(Protocol):
    """The real completion engine (an LLM, a Goose harness, a stub). The manager is its SOLE holder;
    it is never handed to an agent. May raise to simulate an unavailable backend.

    A backend MAY additionally accept a keyword-only `sampling` dict (an egress_safe llm_params recipe:
    temperature/top_p/…) which the manager forwards ONLY when an agent's handle carries one. Backends
    that ignore it stay byte-identical; the manager never passes `sampling` unless it is truthy, so a
    legacy `answer(prompt)` signature keeps working on every pre-existing path."""

    def answer(self, prompt: str, *, sampling: object = None) -> str: ...


# -- the attenuated capability an augmented agent actually holds ------------------------------------
class ModelAccess(Capability):
    """The `ask-the-model` capability (WIT `resource model`): an unforgeable, attenuated handle.

    It exposes exactly one method — `ask(prompt) -> Ask` — and holds NO reference to the backend and
    NO authority over any other agent. It is bound to its owner's `agent_id`, so it cannot be used to
    act on another agent's behalf (confused-deputy safety). It is the ONLY new thing an augmented
    agent's endowment gains over a plain agent's (doc 01 §4)."""

    __slots__ = ("_manager", "_agent_id", "_caveats", "_token_id", "_sampling")

    def __init__(self, manager: "CapabilityManager", agent_id: object,
                 caveats: CaveatSet = NO_CAVEATS, token_id: object = None,
                 sampling: object = None) -> None:
        self._manager = manager
        self._agent_id = agent_id
        self._caveats = caveats
        self._token_id = token_id
        # `_sampling`: an OPTIONAL, immutable per-agent sampling profile (e.g. the GA-evolved
        # `llm_params.to_call_kwargs` genome — temperature/top_p/…). It is INERT DATA the handle carries
        # to the backend; it confers no authority and cannot widen the grant (the backend still only ever
        # runs behind the same verify-before-trust checks). `None` ⇒ the pre-existing call is made
        # byte-identically (parity firewall). The allowlist guarantee lives upstream in `llm_params`
        # (egress_safe fields only); the manager treats it as opaque and never inspects it.
        self._sampling = sampling

    def ask(self, prompt: str) -> Ask:
        # Every call re-enters the manager — the sole mediation path. The handle decides nothing.
        return self._manager._ask(self._agent_id, prompt, self._caveats, self._token_id, self._sampling)

    def ask_tool(self, prompt: str, tools: object, tool_exec: object) -> Ask:
        """Like `ask`, but offers the LLM `tools` it MAY elect to call; accepted calls run through
        `tool_exec` (the caller's name-validating, own-state-only executor). Same single mediation path
        (`_ask` verify-before-trust); the handle decides nothing. A backend without function-calling
        support simply errors and the call fails closed like any other."""
        return self._manager._ask(self._agent_id, prompt, self._caveats, self._token_id,
                                  self._sampling, tools=tools, tool_exec=tool_exec)

    def attenuate(self, *more: Caveat) -> "ModelAccess":
        """Delegation-by-attenuation (macaroon/Biscuit lineage): return a STRICTLY NARROWER handle —
        same agent + token + sampling, caveats = this handle's plus `more`. Monotonic: you can only add
        restrictions, never lift them, so handing this on can never widen authority."""
        return ModelAccess(self._manager, self._agent_id,
                           self._caveats.attenuate(*more), self._token_id, self._sampling)

    def delegate_child(self, child_id: object, *, budget: int, token_id: object = None,
                       more_caveats: "tuple[Caveat, ...]" = ()) -> "ModelAccess":
        """Hand a conserved slice of THIS handle's authority down to a NEW agent id (birth-time
        inheritance). The child cap carries this handle's caveats (optionally attenuated further by
        `more_caveats`, monotonic) and the same sampling profile; its budget is carved out of THIS
        agent's remaining budget by the manager (parent-debited — the population's aggregate authority is
        conserved). `token_id` gives the child its own revocation handle. The manager (TCB) performs the
        debit + mint + audit; this handle only NAMES what it already holds — it cannot widen or self-mint."""
        caveats = self._caveats.attenuate(*more_caveats) if more_caveats else self._caveats
        return self._manager.delegate(self._agent_id, child_id, budget=budget,
                                      caveats=caveats, token_id=token_id, sampling=self._sampling)


# -- the enforcement site ---------------------------------------------------------------------------
class CapabilityManager:
    """The sole importer of the model backend and the single site every `ask` is mediated at.

    The model (authority root) creates ONE manager, hands it the backend, and `grant(agent_id, ...)`s
    a `ModelAccess` into each augmented agent's endowment. The manager holds all policy state
    (revocation set + per-agent budget + call accounting); the handles hold none."""

    __slots__ = ("_backend", "_default_budget", "_revoked", "_budget", "_calls", "_denied",
                 "_denied_kind", "_revoked_tokens", "_tick", "_derivations")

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
        self._derivations: list = []     # birth-time delegation audit trail (parent->child budget carve)

    # -- clock (model sets it each step; time-based caveats read it) --------------------------------
    def set_tick(self, tick: int) -> None:
        self._tick = int(tick)

    # -- granting (the augmentation seam) ----------------------------------------------------------
    def grant(self, agent_id: object, *, budget: int | None = None,
              caveats: CaveatSet = NO_CAVEATS, token_id: object = None,
              sampling: object = None) -> ModelAccess:
        """Mint the `model` capability for one agent, optionally with a call budget, an attenuation
        `caveats` set (Track D), a `token_id` for call-time revocation, and an inert per-agent
        `sampling` profile (the GA-evolved llm_params recipe; see `ModelAccess._sampling`). This is what
        an augmented agent's `endowment.augmented(model=...)` receives; the agent can `.attenuate(...)`
        it further before delegating (never wider). `sampling=None` is the parity default."""
        b = budget if budget is not None else self._default_budget
        if b is not None:
            self._budget[agent_id] = b
        return ModelAccess(self, agent_id, caveats, token_id, sampling)

    def delegate(self, parent_id: object, child_id: object, *, budget: int,
                 caveats: CaveatSet = NO_CAVEATS, token_id: object = None,
                 sampling: object = None) -> ModelAccess:
        """Parent-DEBITED capability delegation (birth-time hand-down). Carve `budget` calls out of the
        parent's REMAINING budget and mint a child cap of that size — so the aggregate authority across a
        reproducing population is bounded by the initial grant (a birth SPLITS authority, it never expands
        it). This is what dissolves the @security HALT on "runtime agents minting NEW LLM-trade
        privileges through breeding": nothing new is minted, existing authority is divided.

        Fail-closed (@security gap 1): an UNBUDGETED (unlimited) parent cannot delegate — conservation is
        vacuous without a finite pool. `budget` is clamped to what the parent actually holds (a parent
        cannot give more than it has); an exhausted parent yields a 0-budget child whose every call
        fail-closes to the rule. The child inherits the caller-supplied `caveats` (the parent handle's own,
        attenuated — monotonic) and its own `token_id` for independent revocation. Every derivation is
        recorded in the manager's runtime audit trail (@security gap 3 — NOT the governance decisions log).

        The MANAGER (TCB) performs the debit + mint + record; the agent never self-grants (Invariant I)."""
        if parent_id not in self._budget:
            raise ValueError(
                f"cannot delegate from an unbudgeted (unlimited) parent {parent_id!r} — capability "
                "inheritance requires a FINITE parent budget so the aggregate stays conserved "
                "(fail-closed; @security gap 1)."
            )
        if budget is None or int(budget) < 0:
            raise ValueError(f"delegate needs a non-negative finite budget (got {budget!r}).")
        k = min(int(budget), self._budget[parent_id])       # a parent cannot give more than it holds
        self._budget[parent_id] -= k                        # parent-debited transfer (conservation)
        child = self.grant(child_id, budget=k, caveats=caveats, token_id=token_id, sampling=sampling)
        self._derivations.append({                          # runtime audit trail (gap 3)
            "parent": parent_id, "child": child_id, "budget": k, "token_id": token_id,
            "tick": self._tick,
        })
        return child

    def derivations(self) -> "list[dict]":
        """The birth-time delegation audit trail (parent→child, budget carved, token, tick). Model-side
        observability; a read-only copy so callers cannot mutate the manager's record."""
        return [dict(d) for d in self._derivations]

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
             caveats: CaveatSet = NO_CAVEATS, token_id: object = None,
             sampling: object = None, tools: object = None, tool_exec: object = None) -> Ask:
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
        # 4. now trust the backend (attributed to this agent_id). The per-agent `sampling` profile
        # reaches the provider ONLY here — after revocation, budget, and caveat checks have all passed
        # (verify-before-trust; @security S-1 cond a). A FRESH per-call copy is handed down so no shared
        # or persistent recipe can be mutated across calls (S-1 cond b). `sampling` falsy ⇒ the call is
        # byte-identical to the pre-S-1 path (parity firewall); a backend that does not accept the kwarg
        # never sees it.
        try:
            if tools is not None:
                # LLM-elected tool use: the backend offers `tools` and may call one; `tool_exec` (the
                # caller's mediated, name-validating, own-state-only executor) runs any accepted call.
                # Gated by the SAME verify-before-trust above; tool execution never bypasses this path.
                value, _tool_called = self._backend.answer_with_tools(
                    prompt, tools=tools, tool_exec=tool_exec,
                    sampling=(dict(sampling) if sampling else None))
            elif sampling:
                value = self._backend.answer(prompt, sampling=dict(sampling))
            else:
                value = self._backend.answer(prompt)
            # A12 item 2: ONLY a `Reply` is unwrapped (into a plain str + a fresh JSON-plain meta dict);
            # every other value passes through unchanged. Non-plain meta fails closed like a broken backend.
            meta = None
            if isinstance(value, Reply):
                meta = json_plain(value.meta) if value.meta is not None else None
                if meta is not None and type(meta) is not dict:
                    raise MetaError("meta must be a dict")
                value = str.__str__(value)
        except Exception as exc:  # fail closed — a broken backend never leaks into agent logic
            self._deny(agent_id, AskError.BACKEND_UNAVAILABLE)  # BILLED — reached the provider, then failed
            return Ask.err(AskError(AskError.BACKEND_UNAVAILABLE, type(exc).__name__))
        # 5. account for the successful call
        if agent_id in self._budget:
            self._budget[agent_id] -= 1
        self._calls[agent_id] = self._calls.get(agent_id, 0) + 1
        return Ask.ok(value, meta=meta)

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
