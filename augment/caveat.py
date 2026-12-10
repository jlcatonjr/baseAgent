"""Caveat-policy layer (Track D) — attenuation as portable DATA, checked fail-closed at the site.

This is the runnable *logic* of baseAgent's third axis (doc 04 §3.5, docs 06/07/13): authority is
narrowed by appending **caveats** — small typed predicates carried as data alongside a capability —
which the Capability-Manager evaluates on every call. It is the macaroon / Biscuit lineage: you
attenuate a handle by *adding* caveats (monotonic — never removing), and delegation can only narrow.

What this realizes, and — emphatically — what it does NOT
--------------------------------------------------------
Realized here, validatable in-session:

  * **Caveats are data, not code.** A `Caveat` is `(op, args)`; a `CaveatSet` is an immutable
    conjunction. Evaluation is a fixed dispatch over a **pinned, finite vocabulary** — the decidable
    fragment. This is the enforcement *contract* every layer must run.
  * **Attenuation is monotonic.** `CaveatSet.attenuate(*more)` returns a strictly larger set (⇒
    strictly narrower authority). There is no operation that removes a caveat.
  * **Fail-closed, unknown-op-reject.** ALL caveats must pass; any failure denies. An op outside the
    pinned vocabulary is denied, not ignored — that rejection is the decidability guard (nothing
    outside the fragment is ever evaluated, doc 13 §6.1).
  * **Call-time revocation** by token id (a revocation set read on every call, doc 06).

NOT realized here (operator-OOB, the honest ceiling — docs 07 §8 / 13):
  * **This authors NO Datalog engine and NO policy language.** It is a pinned finite check-set, not
    a general evaluator. The real system pins a *decidable fragment of Datalog* inside the existing
    `biscuit-auth` evaluator (author none) — that dependency is a network install the sandbox blocks.
  * **G2 (termination) is NOT discharged here.** This vocabulary is trivially terminating *because*
    it is finite and rule-free; that is not the same as the termination proof over the pinned Datalog
    fragment *with rules/recursion* (doc 13 §6.1), which is the actual, still-open G2 obligation.
  * The value-invention / head-binding hinge (doc 07 §8 G3–G7) lives in the Datalog fragment, not
    in this finite set — so it is untouched here.

In short: this is the *site-side enforcement of caveats-as-data*, exactly analogous to how
`manager.py` is the site-side enforcement of mediation — real and tested — while the portable
Biscuit token, its Datalog fragment, and the termination proof remain the gated Track-D build.
"""
from __future__ import annotations

from typing import Callable


class CaveatDenied(Exception):
    """Not raised into agent code — used internally so evaluation can short-circuit; the manager
    turns a denial into a fail-closed `AskError`, never an exception the agent sees."""


class Decision:
    """The result of evaluating a caveat set: `ok`, or denied with a reason. Data, fail-closed."""

    __slots__ = ("ok", "reason")

    def __init__(self, ok: bool, reason: str = "") -> None:
        self.ok = ok
        self.reason = reason

    @classmethod
    def allow(cls) -> "Decision":
        """An allowing decision."""
        return cls(True, "")

    @classmethod
    def deny(cls, reason: str) -> "Decision":
        """A denying decision with `reason`."""
        return cls(False, reason)

    def __repr__(self) -> str:
        return "Decision(allow)" if self.ok else f"Decision(deny: {self.reason})"


class Caveat:
    """A single attenuation predicate, carried as data: an `op` name + its `args`. Inert on its own;
    meaning comes only from the pinned vocabulary in `_CHECKS`. An unknown `op` is denied on sight."""

    __slots__ = ("op", "args")

    def __init__(self, op: str, *args: object) -> None:
        self.op = op
        self.args = args

    def __repr__(self) -> str:
        return f"Caveat({self.op}{list(self.args)})"


# -- the pinned, finite, decidable vocabulary ------------------------------------------------------
# Each check is (facts, args) -> bool. `facts` is the per-call context the manager supplies:
#   { "tick": int, "prompt": str, "agent_id": object, "calls": int }
# Adding an op here widens the pinned fragment DELIBERATELY; anything not here is rejected.
def _c_max_prompt_len(facts: dict, args) -> bool:
    return len(facts.get("prompt", "")) <= int(args[0])


def _c_prompt_prefix(facts: dict, args) -> bool:
    return facts.get("prompt", "").startswith(str(args[0]))


def _c_deny_substring(facts: dict, args) -> bool:
    return str(args[0]) not in facts.get("prompt", "")


def _c_expires_after_tick(facts: dict, args) -> bool:
    return int(facts.get("tick", 0)) <= int(args[0])


def _c_max_calls(facts: dict, args) -> bool:
    return int(facts.get("calls", 0)) < int(args[0])


_CHECKS: dict[str, Callable[[dict, tuple], bool]] = {
    "max_prompt_len": _c_max_prompt_len,
    "prompt_prefix": _c_prompt_prefix,
    "deny_substring": _c_deny_substring,
    "expires_after_tick": _c_expires_after_tick,
    "max_calls": _c_max_calls,
}


# -- ergonomic constructors (the "policy" a model writes; still just data) --------------------------
def max_prompt_len(n: int) -> Caveat:
    """A caveat that admits a call only while the prompt is at most `n` characters long."""
    return Caveat("max_prompt_len", n)


def prompt_prefix(s: str) -> Caveat:
    """A caveat that admits a call only when the prompt starts with `s`."""
    return Caveat("prompt_prefix", s)


def deny_substring(s: str) -> Caveat:
    """A caveat that refuses a call whose prompt contains `s`."""
    return Caveat("deny_substring", s)


def expires_after_tick(t: int) -> Caveat:
    """A caveat that admits a call only up to and including model tick `t` (the tick the manager was last told,
    `CapabilityManager.set_tick`)."""
    return Caveat("expires_after_tick", t)


def max_calls(n: int) -> Caveat:
    """A caveat that admits a call only while the agent has made fewer than `n` calls."""
    return Caveat("max_calls", n)


class CaveatSet:
    """An immutable conjunction of caveats. Attenuation appends; there is no removal (monotonic)."""

    __slots__ = ("_caveats",)

    def __init__(self, *caveats: Caveat) -> None:
        self._caveats = tuple(caveats)

    def attenuate(self, *more: Caveat) -> "CaveatSet":
        """Return a strictly narrower set = this one plus `more`. Never mutates, never removes."""
        return CaveatSet(*self._caveats, *more)

    def caveats(self) -> tuple[Caveat, ...]:
        """The caveats of this set, in the order they were added."""
        return self._caveats

    def evaluate(self, facts: dict) -> Decision:
        """ALL caveats must pass. Unknown op ⇒ deny (decidability guard). Any check raising ⇒ deny
        (fail-closed — a malformed caveat never silently passes)."""
        for cav in self._caveats:
            check = _CHECKS.get(cav.op)
            if check is None:
                return Decision.deny(f"unknown-caveat-op:{cav.op}")  # outside the pinned fragment
            try:
                if not check(facts, cav.args):
                    return Decision.deny(f"caveat-failed:{cav.op}{list(cav.args)}")
            except Exception as exc:  # malformed args, wrong types — fail closed
                return Decision.deny(f"caveat-error:{cav.op}:{type(exc).__name__}")
        return Decision.allow()

    def __len__(self) -> int:
        return len(self._caveats)

    def __repr__(self) -> str:
        return f"CaveatSet({', '.join(repr(c) for c in self._caveats)})"


#: An empty caveat set — unattenuated authority (subject still to the manager's other checks).
NO_CAVEATS = CaveatSet()

#: The names in the pinned vocabulary — exported so a port/test can assert the fragment is finite.
PINNED_VOCABULARY = tuple(sorted(_CHECKS))
