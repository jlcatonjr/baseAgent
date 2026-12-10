"""A runnable augmented-agent demonstration — the same base `Agent`, plus one mediated capability.

Shows the whole Track-C thesis end to end, in-session, with NO network and NO real LLM (a
deterministic `StubBackend` stands in for the model so the run is reproducible):

  1. A plain agent and an augmented agent are the SAME base class — the augmented one just has one
     more capability (`model`) in its endowment (doc 01 §4).
  2. Every `ask` is mediated by the `CapabilityManager` (the agent never touches the backend).
  3. Revocation is call-time and fail-closed: a revoked agent's next `ask` degrades to a default.
  4. A call budget attenuates authority: past the cap, `ask` returns `rate-limited`.
  5. Confused-deputy safety: one agent's handle cannot spend another agent's budget.

Run:  python3 augment/example.py
"""
from __future__ import annotations

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from baseagent import Agent, Endowment  # noqa: E402
from augment.manager import CapabilityManager  # noqa: E402


class StubBackend:
    """A deterministic stand-in for an LLM/Goose backend: a fixed 'policy' over a tiny prompt.

    Given a prompt encoding (same_kind, total) neighbour counts, it returns "move" when the agent is
    in the minority locally, else "stay" — a legible decision the augmented agent acts on. Real
    backends replace this; the manager mediates all of them identically."""

    def answer(self, prompt: str) -> str:
        # prompt format: "same=<int> total=<int>"
        same = total = 0
        for tok in prompt.split():
            if tok.startswith("same="):
                same = int(tok[5:])
            elif tok.startswith("total="):
                total = int(tok[6:])
        if total == 0:
            return "stay"
        return "move" if (same / total) < 0.5 else "stay"


class AugmentedMover(Agent):
    """A plain OOP agent that DELEGATES its decision to the model capability, failing safe.

    Its endowment holds an ordinary observation cap (`census`, a plain non-adversarial capability)
    AND the augmentation (`model`). It builds a prompt from what it observed, asks the model, and
    acts — but if the mediated call fails (revoked / rate-limited / backend down) it falls back to
    "stay", so a withdrawn or throttled augmentation never breaks the model (fail-closed)."""

    __slots__ = ("moves", "asks")

    def __init__(self, aid, endowment: Endowment) -> None:
        super().__init__(aid=aid, endowment=endowment)
        self.moves = 0
        self.asks = 0

    def step(self) -> None:
        same, total = self.cap("census")()          # plain capability: returns counts
        self.asks += 1
        result = self.cap("model").ask(f"same={same} total={total}")
        decision = result.unwrap_or("stay")          # fail-closed default
        if decision == "move":
            self.moves += 1


def _census(same: int, total: int):
    """A trivial plain observation capability (counts only) — stands in for a real neighbour census."""
    return lambda: (same, total)


def main() -> None:
    backend = StubBackend()
    manager = CapabilityManager(backend, default_budget=None)

    # Two augmented agents. Same base class as any plain agent; the ONLY difference is the `model`
    # capability added to the endowment via the augmentation seam.
    a = AugmentedMover("A", Endowment(census=_census(1, 4)).augmented(model=manager.grant("A")))
    b = AugmentedMover(
        "B", Endowment(census=_census(3, 4)).augmented(model=manager.grant("B", budget=2))
    )

    print("=== 1. same base class, one extra capability ===")
    print(f"  A is Agent: {isinstance(a, Agent)}; A endowment: {a.endowment.names()}")
    plain = Agent("P")  # a plain agent has no 'model' capability at all
    try:
        plain.cap("model")
    except Exception as exc:
        print(f"  plain agent has no model cap (POLA by name): {type(exc).__name__}")

    print("\n=== 2. mediated asks (agent never holds the backend) ===")
    for _ in range(3):
        a.step()
    print(f"  A asked {a.asks}x, moved {a.moves}x; manager counted {manager.calls_by('A')} calls")
    print(f"  A can reach the backend only through the manager: "
          f"handle exposes {[m for m in dir(a.cap('model')) if not m.startswith('_')]}")

    print("\n=== 3. call-time revocation, fail-closed ===")
    manager.revoke("A")
    before_moves = a.moves
    a.step()  # A is in the minority (1/4) so the model would say "move" — but it's revoked
    print(f"  after revoke, A.ask -> {a.cap('model').ask('same=1 total=4').error}; "
          f"A did not move on the revoked step: {a.moves == before_moves}")

    print("\n=== 4. budget attenuation (B capped at 2 calls) ===")
    for _ in range(4):
        b.step()
    r = b.cap("model").ask("same=3 total=4")
    print(f"  B budget started 2; successful calls: {manager.calls_by('B')}; "
          f"denied: {manager.denials_by('B')}; next ask -> {r.error}")

    print("\n=== 5. confused-deputy: B's handle cannot spend A's authority ===")
    # B's handle is bound to 'B'; there is no method on it that names another agent.
    a_calls_before = manager.calls_by("A")
    b.cap("model").ask("same=3 total=4")  # attributed to B, never A
    print(f"  A's call count unchanged by B's asks: {manager.calls_by('A') == a_calls_before}")

    print("\n=== 6. caveat attenuation as data (Track D logic) ===")
    from augment.caveat import CaveatSet, deny_substring, prompt_prefix
    c = AugmentedMover(
        "C", Endowment(census=_census(1, 4)).augmented(
            model=manager.grant("C", caveats=CaveatSet(prompt_prefix("same=")))))
    ok = c.cap("model").ask("same=1 total=4").is_ok
    # delegate a STRICTLY NARROWER handle (append a caveat; can never widen)
    delegated = c.cap("model").attenuate(deny_substring("total"))
    denied = delegated.ask("same=1 total=4")
    print(f"  C's caveated ask (prefix ok): is_ok={ok}; "
          f"delegated narrower handle denies 'total': {denied.error and denied.error.kind}")

    print("\nAll six augmentation invariants demonstrated in-session (logic tier; "
          "OS/WASM confinement + the Biscuit/Datalog policy engine are operator-OOB).")


if __name__ == "__main__":
    main()
