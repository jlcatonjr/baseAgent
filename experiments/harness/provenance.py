"""experiments/harness/provenance.py — G1: the provenance registry.

The single place that knows, for each (ABM, provenance-tier), HOW to construct a runnable model with
the right per-model kwargs + injected backend, and — honestly — WHICH (abm,tier) pairs have a model
seam yet. A tier with no seam raises `UnavailableTier` (never silently mis-constructs). This is the
generalization the taxonomy Axis 2 asks for: one call attaches any provenance tier to any ABM.

Tiers: P0 rule baseline; P2 per-agent LLM index-picker; P3 slow param meta-controller (S3);
P4 operator-rate controller (S10); P5 directed-mutation (S1); P6 evolved policy (S2); P7 full Goose
harness (future). P3 is a *general* per-agent tier, but the only S3 seam BUILT today is the two-good
DGA `param_controller`, so a single-good SUG P3 (per-agent movement meta-controller, taxonomy SUG-W2)
is a FUTURE seam, not a dropped one. Per the post-audit C2 resolution, **P4/P5/P6 are DGA-only** (they
require the two-good exchange GA: `exchange=True, reproduction=True, decisions="rule"`); single-good SUG
therefore has P0/P2 available today.

Models are imported LAZILY so importing this module is cheap and a plain run never pulls an unused
model. Layering: experiments/harness → models/augment → baseagent (never upward).
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Optional

ABMS = ("SCH", "SUG", "ZI", "AX", "DGA")

# The (abm, tier) pairs that have a real model seam TODAY (runnable). Everything else raises. This is
# the machine-checkable truth the registry.csv `status=built` rows must be a subset of (see the G1 test).
AVAILABLE: dict[str, frozenset] = {
    "SCH": frozenset({"P0", "P2"}),
    "SUG": frozenset({"P0", "P2"}),
    "ZI":  frozenset({"P0", "P2"}),
    "AX":  frozenset({"P0", "P2"}),
    "DGA": frozenset({"P0", "P3", "P4", "P5", "P6"}),
}


class UnavailableTier(NotImplementedError):
    """Raised for an (abm, tier) whose model seam does not exist yet (registry status=build)."""


@dataclass
class ModelHandle:
    """A constructed model + the per-model run cadence and H4 accounting, uniform across ABMs."""

    model: object
    abm: str
    tier: str
    _run: Callable[[int], None]
    _decided: Callable[[], int]
    _assert_ran: Optional[Callable[[], None]] = None

    def run(self, steps: int) -> "ModelHandle":
        self._run(steps)
        return self

    def decided(self) -> int:
        """Number of augmented (LLM/controller) decisions taken — the RAN/H4 signal."""
        return self._decided()

    def assert_ran(self) -> None:
        """H4: raise if a configured tier produced zero decisions (silent fallback)."""
        if self._assert_ran is not None:
            self._assert_ran()


def _need_backend(abm: str, tier: str, backend) -> None:
    if backend is None:
        raise ValueError(f"({abm},{tier}) is an augmented tier — inject a backend (stub or goose)")


def _h4(handle_decided: Callable[[], int], abm: str, tier: str) -> Callable[[], None]:
    """A generic H4 asserter for tiers whose model lacks a dedicated assert method."""
    def _assert() -> None:
        if handle_decided() == 0:
            raise AssertionError(
                f"no {abm} {tier} decisions occurred though the tier is configured — it silently fell "
                f"back to the deterministic rule (check the injected backend). See adversarial H4."
            )
    return _assert


# -- per-ABM builders -----------------------------------------------------------------------------
def _build_sch(tier, seed, backend, budget, **cfg) -> ModelHandle:
    from models.schelling import SchellingModel
    if tier == "P0":
        m = SchellingModel(seed=seed, **cfg)
        return ModelHandle(m, "SCH", tier, lambda n: m.run(n), lambda: 0)
    if tier == "P2":
        _need_backend("SCH", tier, backend)
        m = SchellingModel(seed=seed, llm_agents=True, backend=backend, llm_budget=budget, **cfg)
        return ModelHandle(m, "SCH", tier, lambda n: m.run(n),
                           lambda: m.llm_decisions, m.assert_llm_ran)
    raise UnavailableTier(f"(SCH,{tier}) has no model seam yet (registry status=build)")


def _build_sug(tier, seed, backend, budget, **cfg) -> ModelHandle:
    from models.sugarscape import SugarscapeModel
    if tier == "P0":
        m = SugarscapeModel(seed=seed, **cfg)
        return ModelHandle(m, "SUG", tier, lambda n: m.run(n), lambda: 0)
    if tier == "P2":
        _need_backend("SUG", tier, backend)
        m = SugarscapeModel(seed=seed, llm_agents=True, backend=backend, llm_budget=budget, **cfg)
        return ModelHandle(m, "SUG", tier, lambda n: m.run(n),
                           lambda: getattr(m, "llm_decisions", 0), m.assert_llm_ran)
    raise UnavailableTier(f"(SUG,{tier}) has no model seam yet (registry status=build); a single-good "
                          f"SUG P3 per-agent meta-controller is a FUTURE seam, and P4/P5/P6 are DGA-only "
                          f"(two-good exchange GA)")


def _build_zi(tier, seed, backend, budget, **cfg) -> ModelHandle:
    from models.zi_traders import ZIMarketModel
    if tier == "P0":
        m = ZIMarketModel(seed=seed, **cfg)
        return ModelHandle(m, "ZI", tier, lambda n: [m.run_period() for _ in range(n)], lambda: 0)
    if tier == "P2":
        _need_backend("ZI", tier, backend)
        m = ZIMarketModel(seed=seed, llm_agents=True, backend=backend, llm_budget=budget, **cfg)
        return ModelHandle(m, "ZI", tier, lambda n: [m.run_period() for _ in range(n)],
                           lambda: m.llm_decisions, m.assert_llm_ran)
    raise UnavailableTier(f"(ZI,{tier}) has no model seam yet (registry status=build)")


def _build_ax(tier, seed, backend, budget, **cfg) -> ModelHandle:
    from models.axtell_firms import AxtellModel, ModelParams
    # Experiments use a tractable population unless the caller overrides n_max via cfg.
    n_max = int(cfg.pop("n_max", 200))
    params = ModelParams(n_max=n_max)
    if tier == "P0":
        m = AxtellModel(seed=seed, params=params, **cfg)
        return ModelHandle(m, "AX", tier, lambda n: [m.run_period() for _ in range(n)], lambda: 0)
    if tier == "P2":
        _need_backend("AX", tier, backend)
        m = AxtellModel(seed=seed, params=params, llm_agents=True, backend=backend,
                        llm_budget=budget, **cfg)
        return ModelHandle(m, "AX", tier, lambda n: [m.run_period() for _ in range(n)],
                           lambda: m.llm_decisions, m.assert_llm_ran)
    raise UnavailableTier(f"(AX,{tier}) has no model seam yet (registry status=build)")


def _build_dga(tier, seed, backend, budget, **cfg) -> ModelHandle:
    """The two-good Sugarscape-as-distributed-GA. All tiers here require the exchange GA co-kwargs
    (C2): exchange=True, reproduction=True, decisions='rule'. P0 is the rule GA baseline; P3–P6 add a
    model-level LLM controller that composes with the GA."""
    from models.sugarscape import SugarscapeModel
    base = dict(seed=seed, exchange=True, reproduction=True, decisions="rule", **cfg)
    if tier == "P0":
        m = SugarscapeModel(**base)
        return ModelHandle(m, "DGA", tier, lambda n: m.run(n), lambda: 0)
    if tier == "P3":
        _need_backend("DGA", tier, backend)
        m = SugarscapeModel(param_controller=backend, param_controller_budget=budget, **base)
        d = lambda: getattr(m, "param_controller_decisions", 0)  # noqa: E731
        return ModelHandle(m, "DGA", tier, lambda n: m.run(n), d, _h4(d, "DGA", tier))
    if tier == "P4":
        _need_backend("DGA", tier, backend)
        period = int(cfg.pop("controller_period", 10)) if "controller_period" in cfg else 10
        m = SugarscapeModel(operator_controller=backend, controller_period=period,
                            llm_budget=budget, **base)
        d = lambda: getattr(m, "controller_decisions", 0)  # noqa: E731
        return ModelHandle(m, "DGA", tier, lambda n: m.run(n), d, _h4(d, "DGA", tier))
    if tier == "P5":
        _need_backend("DGA", tier, backend)
        m = SugarscapeModel(directed_mutation="llm", mutation_controller=backend,
                            mutation_budget=budget, **base)
        d = lambda: getattr(m, "directed_mut_decisions", 0)  # noqa: E731
        return ModelHandle(m, "DGA", tier, lambda n: m.run(n), d, _h4(d, "DGA", tier))
    if tier == "P6":
        _need_backend("DGA", tier, backend)
        m = SugarscapeModel(policy=True, policy_controller=backend, policy_budget=budget, **base)
        d = lambda: getattr(m, "policy_proposal_decisions", 0)  # noqa: E731
        return ModelHandle(m, "DGA", tier, lambda n: m.run(n), d, _h4(d, "DGA", tier))
    raise UnavailableTier(f"(DGA,{tier}) has no model seam yet (registry status=build)")


_BUILDERS = {"SCH": _build_sch, "SUG": _build_sug, "ZI": _build_zi, "AX": _build_ax, "DGA": _build_dga}


def build(abm: str, tier: str, *, seed: int = 0, backend=None, budget=None, **cfg) -> ModelHandle:
    """Construct ABM `abm` at provenance tier `tier`. Raises `UnavailableTier` when the seam is absent,
    `ValueError` for an unknown abm or a missing backend on an augmented tier."""
    if abm not in _BUILDERS:
        raise ValueError(f"unknown abm {abm!r} (known: {', '.join(ABMS)})")
    return _BUILDERS[abm](tier, seed, backend, budget, **cfg)


def is_available(abm: str, tier: str) -> bool:
    return tier in AVAILABLE.get(abm, frozenset())
