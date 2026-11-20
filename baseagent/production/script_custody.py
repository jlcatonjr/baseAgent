"""Experiment 2's custody adapter (P03; @security ruling `p03-exp2-interposition`, option (b)): how a script-mode trader's
card reaches the production layer's decider, and nothing more.

The run (the authority root) grants each script trader one capability, `decide`: a `ScriptDecision`, a facet sealed in
a closure and bound to that trader's id, with exactly one operation, `ask(text, card_sha256) -> raw reply`. Behind it
the run journals the request, applies custody, the budget and the coordinator's gate, and replays a recorded reply.
The facet keeps no attribute that leads back to the run, the decider, the journal, the gate or the client. (Python
discipline: a closure's cells can be introspected, as `baseagent/capability.py` states for every capability.)

* `ScriptHalt(RunHalt)` wraps EVERY exception the run's side raises (ReplayMismatch, CustodyError,
  InfrastructureInterrupt, a gate halt), so `augment.script.decide_via_seam` re-raises it and the run halts; it is
  never recorded as a no-quote. The driver unwraps it (`original`) and re-raises the original.
* `check_single_path(agents, live_client)`: before the first request, every script trader holds its `decide` seam,
  and any `model` handle it holds is exactly the custody handle the live client asks through (endowment custody keeps
  it in the trader's endowment for the per-trader budget and revocation, and asks through it only after the request is
  journaled). No other model handle is allowed. The trader's own code never calls that handle: a trader the run put on
  the seam path (`seam_required`) raises RunHalt before any call if its seam is missing.
The X20 control backends (offline; the placebo and the obedient replay) are in `script_controls.py`.
"""
from __future__ import annotations

import hashlib

from augment.script import RunHalt

from ..capability import Capability

__all__ = ["ScriptDecision", "ScriptHalt", "make_seam", "check_single_path"]


class ScriptHalt(RunHalt):
    """A production failure raised through the card path: the run halts with `original`."""

    def __init__(self, original: BaseException) -> None:
        super().__init__(f"{type(original).__name__}: {original}")
        self.original = original


class ScriptDecision(Capability):
    """One script trader's decision seam: `ask(text, card_sha256)` returns the model's raw reply for this trader's
    current opportunity. It cannot decide for another trader, read the market, post, or reach the decider's client."""

    __slots__ = ("_ask",)

    def __init__(self, ask) -> None:
        self._ask = ask

    def ask(self, text: str, card_sha256: str) -> str:
        return self._ask(text, card_sha256)


def make_seam(ask_for_aid, aid) -> ScriptDecision:
    """The facet the run grants trader `aid`. `ask_for_aid(aid, text, ps)` is the run's own method; every exception it
    raises becomes a ScriptHalt. The card's hash is checked against its text before anything is asked."""
    def ask(text, card_sha256):
        if not isinstance(text, str) or hashlib.sha256(text.encode("utf-8")).hexdigest() != card_sha256:
            raise ScriptHalt(ValueError("the card's text does not match its card_sha256"))
        try:
            return ask_for_aid(aid, text, card_sha256)
        except RunHalt:
            raise
        except Exception as exc:  # noqa: BLE001 - every production failure halts the run (fail closed)
            raise ScriptHalt(exc) from exc
    return ScriptDecision(ask)


def check_single_path(agents, live_client) -> None:
    """Every script trader holds its `decide` seam; a `model` handle, if the trader holds one, is the handle the live
    client asks through (endowment custody), never a second route to a model. Raises ValueError otherwise."""
    for a in agents:
        if not a.endowment.has("decide") or not isinstance(a.endowment.get("decide"), ScriptDecision):
            raise ValueError(f"script trader {a.aid} holds no decision seam: the run refuses to start")
        if a.endowment.has("model"):
            handle = getattr(live_client, "handle", None)
            if handle is None or handle(a.aid) is not a.endowment.get("model"):
                raise ValueError(f"script trader {a.aid} holds a model handle outside the run's custody")
