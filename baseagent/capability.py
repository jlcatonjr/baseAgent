"""Capability & endowment model — the POLA heart of baseAgent.

An agent is an object-capability holder: it receives, at construction, an **Endowment** — the set of
capabilities the model chose to grant it — and it can reach *only* what that endowment names. There
is no global registry, no ambient `model` back-reference; authority is exactly the closure of the
endowment (doc 01 §2, §3).

HONEST CEILING (doc 01 §2, made concrete here): in Python this POLA is **discipline + trust, not a
runtime boundary**. A hostile or buggy agent could reach past its endowment via reflection
(`gc`, `__closure__`, module globals). The framework does *not* claim to catch that — plain agents
are trusted (modeler-authored) code, which is exactly why the *augmented* (untrusted LLM) tier gets
the real runtime boundary (Layers A/B/C, docs 03/05), and plain agents do not. See tests for the
demonstrated non-guarantee.
"""
from __future__ import annotations


class CapabilityError(RuntimeError):
    """Raised when an agent reaches for a capability it was not endowed with."""


class Capability:
    """Marker base for an authority-bearing handle.

    Holding a Capability grants exactly the authority its methods expose and nothing more. Passing a
    Capability to another holder is the delegation mechanism (confused-deputy-safe: you hand the
    handle, not the underlying object). Subclasses expose narrow, attenuated authority (e.g. a
    neighbourhood view, a move request, an RNG stream, a market handle).
    """

    __slots__ = ()


class Augmentation(Capability):
    """Marker base for an augmentation capability (since 1.1): authority whose holder is treated as possibly
    adversarial, such as `augment.ModelAccess`. An `Endowment` that holds one refuses a `LocaleView` that returns
    neighbour objects (one minted without `expose`), because those objects would carry their capabilities to it."""

    __slots__ = ()


class Endowment:
    """The immutable set of capabilities an agent is granted at construction (its 'world').

    POLA: `get` on an un-endowed name raises rather than silently returning None, so a capability an
    agent was not granted is unreachable *by name*, not merely 'denied'. `augmented` implements the
    augmentation seam (doc 01 §4): it returns a NEW endowment with additional capabilities (e.g. an
    LLM capability) — a monotonic grant that never mutates the original and never removes or replaces
    authority (an existing name is refused). `replaced` is the explicit swap of capabilities already
    held (e.g. an attenuated handle for a broader one); it can narrow or widen, so it is the authority
    root's deliberate act, never a side effect of a grant.
    """

    __slots__ = ("_caps",)

    def __init__(self, **caps: object) -> None:
        # Copy so the caller cannot mutate our grant after the fact.
        self._caps = dict(caps)
        if any(isinstance(c, Augmentation) for c in self._caps.values()):
            from .space import LocaleView      # deferred: space imports this module
            raw = sorted(n for n, c in self._caps.items() if isinstance(c, LocaleView) and c.expose is None)
            if raw:
                raise ValueError(f"an endowment holding an augmentation cannot hold a LocaleView that returns "
                                 f"neighbour objects ({', '.join(map(repr, raw))}); mint it with expose=(...)")

    def get(self, name: str) -> object:
        """The capability granted under `name`; raises `CapabilityError`, naming the granted ones, when there is
        none."""
        try:
            return self._caps[name]
        except KeyError:
            raise CapabilityError(
                f"agent is not endowed with capability {name!r} "
                f"(has: {', '.join(sorted(self._caps)) or 'none'})"
            ) from None

    def has(self, name: str) -> bool:
        """Whether a capability is granted under `name`."""
        return name in self._caps

    def names(self) -> tuple[str, ...]:
        """The granted capability names, sorted."""
        return tuple(sorted(self._caps))

    def augmented(self, **more: object) -> "Endowment":
        """Return a new endowment = this one plus `more` (the augmentation grant). Never mutates.

        Raises `ValueError` if `more` names a capability this endowment already holds: a grant only adds
        (since 1.1; before, the new capability silently replaced the old). To swap one, use `replaced`."""
        clash = sorted(set(more) & set(self._caps))
        if clash:
            raise ValueError(f"augmented() only adds capabilities; already endowed with {', '.join(map(repr, clash))} "
                             f"(use replaced() to swap a capability)")
        merged = dict(self._caps)
        merged.update(more)
        return Endowment(**merged)

    def replaced(self, **swap: object) -> "Endowment":
        """Return a new endowment with each named capability swapped for the one given. Never mutates.

        Every name must already be held (raises `ValueError` otherwise): a swap, never a grant. The new
        capability may be narrower (an attenuated handle) or broader, so this is the authority root's
        explicit decision. Since 1.1."""
        missing = sorted(set(swap) - set(self._caps))
        if missing:
            raise ValueError(f"replaced() only swaps capabilities already held; not endowed with "
                             f"{', '.join(map(repr, missing))} (use augmented() to add)")
        merged = dict(self._caps)
        merged.update(swap)
        return Endowment(**merged)

    def __repr__(self) -> str:
        return f"Endowment({', '.join(self.names())})"


#: A shared empty endowment for plain agents that need no granted capabilities.
NO_ENDOWMENT = Endowment()
