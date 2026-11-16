"""Sugarscape AGENT LAYER — the environment, scoped capabilities, agent breeds, and the market.

Extracted from `models/sugarscape.py` (2026-09-02) to keep each file under the hygiene tripwire. This
module holds everything the MODEL constructs but that never references the model in code: `SugarField`
(the model-owned resource grid), the scoped `SugarView`/`ResourceView` capabilities, the agent breeds
(`SugarAgent`, `LLMSugarAgent`, `TwoGoodSugarAgent`, `BasicTwoGoodAgent`, `PolicyTwoGoodAgent`), the
model-owned `Market`, and the `rule_m_choice`/`cobb_douglas_welfare` helpers. Imports flow ONE WAY:
`sugarscape_agents` → `baseagent` + `sugarscape_genetics`; `models/sugarscape.py` imports this module and
re-exports every name, so `from models.sugarscape import TwoGoodSugarAgent` (etc.) is unchanged. No
behaviour change vs the pre-extraction file (parity: the full test suite passes byte-identically).
"""
from __future__ import annotations

import math
import sys
import pathlib
from typing import Optional

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from baseagent import Agent, Capability, Endowment, Grid
from baseagent.script_mode import ScriptModeMixin
from models.sugarscape_genetics import (  # noqa: E402
    mutate_continuous, mutate_boolean, draw_mut_rate, inherit_theta, mutate_weight, score_candidate,
    POLICY_FEATURES,
)


# ----------------------------------------------------------------------------------------------
# The environment the MODEL owns (never handed to an agent): a per-cell sugar value grid.
# ----------------------------------------------------------------------------------------------
class SugarField:
    """A grid of per-good resource values with fixed per-cell capacities and a growback rule (model-owned).

    This is the resource layer that sits *under* the core `Grid` (which tracks occupancy). It is authority
    over every cell's resources, so — POLA — it is NEVER endowed to an agent; the model hands each agent a
    scoped `SugarView` / `ResourceView` instead.

    Generalized to carry MULTIPLE goods (default just ``"sugar"``) for the opt-in two-good exchange tier.
    The single-good behaviour is preserved exactly: all methods default ``good="sugar"``, and ``sugar`` /
    ``capacity`` are exposed as properties over the sugar good so existing readers (e.g. the `viz/` trace
    sampler, which reads ``field.sugar`` / ``field.capacity``) and the single-good model are untouched.
    """

    def __init__(self, width: int, height: int, growback: int = 1,
                 goods: tuple[str, ...] = ("sugar",)) -> None:
        self.width = width
        self.height = height
        self.growback = growback
        self.goods = tuple(goods)
        self.value: dict[str, dict[tuple[int, int], int]] = {g: {} for g in self.goods}
        self._cap: dict[str, dict[tuple[int, int], int]] = {g: {} for g in self.goods}

    # -- single-good compatibility surface (viz + the frozen single-good model read these) ------------
    @property
    def sugar(self) -> dict[tuple[int, int], int]:
        return self.value["sugar"]

    @property
    def capacity(self) -> dict[tuple[int, int], int]:
        return self._cap["sugar"]

    def set_capacity(self, cell: tuple[int, int], cap: int, good: str = "sugar") -> None:
        self._cap[good][cell] = cap
        # Sites begin fully grown (at capacity), the classic initial condition.
        self.value[good][cell] = cap

    def sugar_at(self, cell: tuple[int, int], good: str = "sugar") -> int:
        return self.value[good].get(cell, 0)

    def capacity_at(self, cell: tuple[int, int], good: str = "sugar") -> int:
        """The fixed per-cell CAPACITY of `good` (0 where unset). Public read complement to
        `set_capacity` — lets the model reshape the landscape without reaching into `_cap`."""
        return self._cap[good].get(cell, 0)

    def harvest(self, cell: tuple[int, int], good: str = "sugar") -> int:
        """Remove and return ALL of `good` at a cell (rule M's collection step)."""
        amount = self.value[good].get(cell, 0)
        self.value[good][cell] = 0
        return amount

    def grow(self) -> None:
        """Rule G: every site regrows each good toward its capacity by `growback`, once per tick."""
        gb = self.growback
        for good in self.goods:
            cap, val = self._cap[good], self.value[good]
            for cell, c in cap.items():
                s = val[cell]
                if s < c:
                    val[cell] = min(c, s + gb)


# ----------------------------------------------------------------------------------------------
# The scoped capability an agent IS endowed with (its entire authority over the world).
# ----------------------------------------------------------------------------------------------
class SugarView(Capability):
    """A capability minted per-agent: see sugar+occupancy within THIS agent's vision, and
    move+harvest from THIS agent's position — and nothing else (POLA, like `LocaleView`).

    Vision is read along the four principal lattice directions (von Neumann / cardinal), out to
    `vision` cells — Sugarscape's rule-M sight pattern. The view can neither query arbitrary cells
    nor touch any other agent's position; it holds references to the model's grid + field but
    exposes only attenuated, self-scoped authority over them.
    """

    __slots__ = ("_grid", "_field", "_agent", "_vision")

    def __init__(self, grid: Grid, field: SugarField, agent: object, vision: int) -> None:
        self._grid = grid
        self._field = field
        self._agent = agent
        self._vision = vision

    # -- wrap helper (public grid attributes only; no private access) --------------------------
    def _wrap(self, x: int, y: int) -> Optional[tuple[int, int]]:
        g = self._grid
        if g.torus:
            return (x % g.width, y % g.height)
        if 0 <= x < g.width and 0 <= y < g.height:
            return (x, y)
        return None

    def here(self) -> tuple[int, int]:
        return self._grid.position_of(self._agent)

    def _visible_axis_cells(self) -> list[tuple[tuple[int, int], int]]:
        """Cells along N/S/E/W out to vision, as (cell, distance) pairs (rule-M sight)."""
        cx, cy = self.here()
        out: list[tuple[tuple[int, int], int]] = []
        for d in range(1, self._vision + 1):
            for dx, dy in ((d, 0), (-d, 0), (0, d), (0, -d)):
                w = self._wrap(cx + dx, cy + dy)
                if w is not None:
                    out.append((w, d))
        return out

    def look(self) -> list[tuple[tuple[int, int], int, int]]:
        """The rule-M candidate set: the agent's own site plus every UNOCCUPIED visible site.

        Returns a list of ``(cell, sugar, distance)``. The own site (distance 0) is always a
        candidate so that "stay put" competes with moving. Occupied visible sites are excluded.
        """
        here = self.here()
        candidates: list[tuple[tuple[int, int], int, int]] = [
            (here, self._field.sugar_at(here), 0)
        ]
        for cell, dist in self._visible_axis_cells():
            if cell != here and self._grid.occupant(cell) is None:
                candidates.append((cell, self._field.sugar_at(cell), dist))
        return candidates

    def move_to(self, cell: tuple[int, int]) -> None:
        """Move to `cell`: the current site, or an unoccupied site on the N/S/E/W rays within vision (the rule-M
        candidates `look()` offers). Anything else raises `ValueError` (bounded since 1.1, ABM audit KF-01)."""
        here = self.here()
        if cell == here:                                                   # staying put: the common case
            return
        target = self._grid.cell(cell)
        if target == here:
            return
        dx, dy = self._grid.offset(here, target)                           # on a N/S/E/W ray, within vision
        if not ((dy == 0 and dx <= self._vision) or (dx == 0 and dy <= self._vision)):
            raise ValueError(f"cell {cell!r} is not within this agent's vision {self._vision}")
        self._grid.move(self._agent, target)

    def harvest(self) -> int:
        """Collect ALL sugar at the agent's current site."""
        return self._field.harvest(self.here())


# ----------------------------------------------------------------------------------------------
# The two-good scoped capability (opt-in EXCHANGE tier). Reuses SugarView's vision/wrap/move helpers;
# only `look` (reports BOTH goods) and harvest differ. Same POLA scope: this agent's own vision + site.
# ----------------------------------------------------------------------------------------------
class ResourceView(SugarView):
    """A `SugarView` that reports and harvests TWO goods (sugar + spice) within the agent's own scope.

    `look()` returns `(cell, sugar, spice, distance)` candidates (own site + unoccupied visible sites);
    `harvest_both()` collects ALL of both goods at the agent's current site. Neighbour *identity* is never
    exposed — occupancy is tested but never returned — so matching stays a model-side (Market) concern.
    """

    __slots__ = ()

    def look(self) -> list[tuple[tuple[int, int], int, int, int]]:
        here = self.here()
        candidates: list[tuple[tuple[int, int], int, int, int]] = [
            (here, self._field.sugar_at(here, "sugar"), self._field.sugar_at(here, "spice"), 0)
        ]
        for cell, dist in self._visible_axis_cells():
            if cell != here and self._grid.occupant(cell) is None:
                candidates.append((cell, self._field.sugar_at(cell, "sugar"),
                                   self._field.sugar_at(cell, "spice"), dist))
        return candidates

    def harvest_both(self) -> dict[str, int]:
        """Collect ALL sugar and spice at the agent's current site (two-good rule-M collection)."""
        h = self.here()
        return {"sugar": self._field.harvest(h, "sugar"), "spice": self._field.harvest(h, "spice")}


# ----------------------------------------------------------------------------------------------
# Movement-choice helpers (shared by the plain Rule-M pick and the LLM pick). These operate ONLY on
# the legal candidate set the model-owned SugarView produced — never on model parameters.
# ----------------------------------------------------------------------------------------------
def rule_m_choice(candidates: list[tuple[tuple[int, int], int, int]], rng: object) -> tuple[int, int]:
    """The canonical Rule-M pick: most sugar, nearest among those, RANDOM among the remaining ties.

    `rng` is consulted ONLY when there is more than one tied winner — identical to the original
    `SugarAgent.step`, so extracting it here keeps plain behavior byte-identical (same rng consumption).
    """
    max_sugar = max(sugar for _, sugar, _ in candidates)
    min_dist = min(dist for _, sugar, dist in candidates if sugar == max_sugar)
    winners = [cell for cell, sugar, dist in candidates if sugar == max_sugar and dist == min_dist]
    return winners[0] if len(winners) == 1 else rng.choice(winners)


def rule_m_optimal(candidates: list[tuple[tuple[int, int], int, int]]) -> set:
    """The Rule-M OPTIMAL cell set (most sugar, nearest among those) — RNG-FREE: it is exactly the
    `winners` of `rule_m_choice` BEFORE the random tie-break. The accuracy seam asks whether an LLM pick
    lies in this set ("did it choose optimally"), so measuring agreement never draws from the agent rng
    and cannot perturb the run's determinism."""
    max_sugar = max(sugar for _, sugar, _ in candidates)
    min_dist = min(dist for _, sugar, dist in candidates if sugar == max_sugar)
    return {cell for cell, sugar, dist in candidates if sugar == max_sugar and dist == min_dist}


# The DATA-ONLY prompt encoding + strict index parse are the SHARED, model-agnostic choice protocol
# (`augment/llm_choice.py`), so Sugarscape/Schelling/ZI-traders all request LLM choices the same way.
# Sugarscape only supplies a per-option `describe` (sugar+distance, NO model params) + the Rule-M default.


# ----------------------------------------------------------------------------------------------
# The plain agent (no LLM): state + rule-M step, acting only through its SugarView.
# ----------------------------------------------------------------------------------------------
class SugarAgent(Agent):
    """A plain Sugarscape agent: vision, metabolism, and a sugar stock. Rule M each step.

    It reaches the world only via its ``sugar`` capability (a `SugarView`). No model back-reference,
    no `SugarField`, no LLM. Death (sugar < 0) is signalled by clearing ``alive``; the model reaps.
    """

    # `uses_harness` (base slot, inherited by every subclass): the per-agent MINIMAL-HARNESS membership
    # flag. False for the whole population unless the model runs with `agentic_harness=True`; then the
    # model assigns it (init) / inherits it (reproduction) from a dedicated off-sequence substream. When
    # True the agent makes its decision via `augment.harness.minimal_decide` — the SAME rule, so the run
    # is byte-identical (placebo). Never mutated to True while the master switch is off.
    __slots__ = ("vision", "metabolism", "sugar", "alive", "uses_harness")

    #: Rule M as this class runs it: the plain path calls it, and a script card shows it and checks this binding.
    MOVE_RULE = staticmethod(rule_m_choice)

    def __init__(self, aid: object, vision: int, metabolism: int, sugar: int,
                 endowment: Endowment) -> None:
        super().__init__(aid=aid, endowment=endowment)
        self.vision = vision
        self.metabolism = metabolism
        self.sugar = sugar
        self.alive = True
        self.uses_harness = False   # model overrides after construction when agentic_harness is on

    def step(self) -> None:
        if not self.alive:
            return
        view = self.cap("sugar")

        # The candidate set (rule-M sight) is produced by the model-owned SugarView. The agent's ONLY
        # decision is which candidate to pick — delegated to `_choose`, which a subclass may override
        # (e.g. an LLM policy). Everything after — move, harvest, metabolism, death — is applied here
        # from the agent's own state, so a subclass can only ever ACT on a returned candidate; it can
        # never change one-move-per-turn, harvest-all, metabolism, or the candidate set itself.
        candidates = view.look()
        best_cell = self._choose(candidates)
        if best_cell != view.here():
            view.move_to(best_cell)

        # Harvest all sugar at the destination, then pay metabolism.
        self.sugar += view.harvest()
        self.sugar -= self.metabolism
        if self.sugar < 0:
            self.alive = False  # starved — the model removes it at end of tick

    def _choose(self, candidates: list[tuple[tuple[int, int], int, int]]) -> tuple[int, int]:
        """Plain Rule-M pick over the legal candidate set. Overridden by `LLMSugarAgent`.

        Random tie-break (the agent's seeded rng substream, consulted ONLY on ties) keeps the population
        symmetric around the peaks while staying reproducible.

        MINIMAL HARNESS (the once-per-tick, sole-rng-consumer movement seam): when `uses_harness`, the
        agent makes the SAME Rule-M decision *through* `minimal_decide` — a distinct, exercised code path
        that is byte-identical to the direct rule (the placebo/control). A future non-minimal harness
        replaces the `minimal_decide` dispatch on this branch.
        """
        rng = self.cap("rng")
        move_rule = type(self).MOVE_RULE
        return self._harnessed(lambda: move_rule(candidates, rng))

    def _harnessed(self, rule):
        """Route a once-per-tick decision through the minimal harness when this agent uses one — a
        distinct, exercised code path that is BYTE-IDENTICAL to the direct rule (the placebo). `rule` is a
        zero-arg callable closed over the agent's scoped inputs + its rng, invoked exactly once so it is
        the sole consumer of that decision's rng. Shared by every breed's `_choose` so the harness seam
        lives in one place. Plain (no-harness) agents never import `augment`."""
        if self.uses_harness:
            from augment.harness import minimal_decide   # lazy: plain (no-harness) path never imports it
            return minimal_decide(rule)
        return rule()


# ----------------------------------------------------------------------------------------------
# The LLM agent: identical to SugarAgent EXCEPT the movement choice is a mediated, validated,
# fail-closed model call over the SAME legal candidate set. It holds a `model` capability; it does
# NOT hold vision/metabolism/growback as authority, so it cannot change a movement-governing rule —
# only its choice among candidates. Any model failure degrades to the deterministic Rule-M default.
# ----------------------------------------------------------------------------------------------
class LLMSugarAgent(ScriptModeMixin, SugarAgent):
    """A Sugarscape agent whose movement CHOICE is delegated to an LLM via the mediated `model` cap.

    POLA: its only added authority is `model` (a `ModelAccess` handle). It can influence solely which
    candidate it moves to; the model still applies one-move-per-turn, harvest-all, metabolism, and death,
    from state the agent never holds. `decided_by`/`decide_reason` record whether the LLM or the
    fail-closed default decided this step (telemetry for the H4 "did the LLM actually run" detector).
    """

    __slots__ = ("decided_by", "decide_reason", "agreed", "script_options", "last_script")

    #: The methods that consult the script card; a subclass overriding one is refused script mode.
    SCRIPT_ENTRY = ("step", "_choose", "prompt_style")

    #: "prose" (default) or "script" (experimental since 1.2: seam ``sugarscape.rule_m``; the legal set is every
    #: candidate cell; an unusable reply means the agent stays at `view.here()` and still harvests and pays
    #: metabolism; agreement is scored RNG-free by `rule_m_optimal`, as in prose mode).

    def __init__(self, aid, vision, metabolism, sugar, endowment) -> None:
        super().__init__(aid=aid, vision=vision, metabolism=metabolism, sugar=sugar,
                         endowment=endowment)
        self.decided_by: Optional[str] = None
        self.decide_reason: Optional[str] = None
        self.agreed: Optional[bool] = None   # per-tick accuracy marker: LLM pick ∈ Rule-M optimal set
        self._init_script_markers()

    def _choose(self, candidates: list[tuple[tuple[int, int], int, int]]) -> tuple[int, int]:
        # Use the shared, model-agnostic choice protocol. It is mediated, validated, and fail-closed: the
        # LLM picks a candidate INDEX; anything invalid degrades to the deterministic Rule-M default, so
        # the model never crashes on an agent's LLM behaviour and the pick is always a legal candidate.
        # Lazily imported so the plain model (and `tests/test_sugarscape.py`) need not pull `augment`.
        if self.prompt_style == "script":
            from augment.script import ask_card                  # lazy: script mode only
            from models.script_seams import SUGARSCAPE
            ch = ask_card(self, SUGARSCAPE, ctx={"candidates": candidates})
            self.agreed = (ch.value in rule_m_optimal(candidates)) if ch.decided_by == "llm" else None
            return ch.value if ch.value is not None else self.cap("sugar").here()   # no decision: stay
        from augment.llm_choice import request_choice
        rng = self.cap("rng")

        def _default():
            # The Rule-M default, returned as the SAME shape as an option (a candidate tuple) so the
            # caller's `value[0]` is always the cell — on both the LLM and the fallback path.
            cell = type(self).MOVE_RULE(candidates, rng)
            return next(c for c in candidates if c[0] == cell)

        choice = request_choice(
            self.cap("model"),
            candidates,
            describe=lambda cand: f"sugar={cand[1]} distance={cand[2]}",   # DATA only — no model params
            default=_default,
        )
        self.decided_by = choice.decided_by
        self.decide_reason = choice.reason
        # Accuracy (agreement with the rule): did the LLM pick land in the RNG-free Rule-M optimal set?
        # Only scored on the LLM path; a fallback leaves it None (excluded from the accuracy denominator).
        self.agreed = (choice.value[0] in rule_m_optimal(candidates)) if choice.decided_by == "llm" else None
        return choice.value[0]   # the (cell, sugar, distance) candidate's cell


# ==============================================================================================
# OPT-IN EXCHANGE TIER (Epstein & Axtell 1996, ch. 4 "Sugar and Spice: Trade"), default OFF.
# Two goods (sugar + spice), Cobb-Douglas welfare, and a MODEL-MEDIATED bilateral market with
# geometric-mean price formation. POLA (Invariant I): an agent only ever quotes from its OWN state
# (`propose_quote`); the model-owned `Market` does all matching + atomic settlement — no agent ever
# reads or mutates another agent's holdings. Honest ceiling: in Python this is discipline, not a
# runtime boundary, exactly as for the single-good tier (module docstring).
#
# OPT-IN DISTRIBUTED-GA TIER (Stage C1), default OFF, layered on the exchange tier above. Following
# Johnson, Caton, Miljkovic & Rayamajhee, *The Market Algorithm as Distributed Genetic Algorithm*,
# the market process is read as a genetic algorithm: SELECTION is market exit (an agent that cannot
# afford both goods dies), and MUTATION is trait deviation during asexual, wealth-triggered
# reproduction. The exchange tier's `TwoGoodSugarAgent` (Cobb-Douglas / MRS) is the paper's OPTIMIZER
# breed; C1 gives it the single heritable trait the paper allows optimizers — the reproduction ratio
# `theta` — plus a per-agent, non-inherited mutation rate `r`. The third operator, CROSSOVER (= the
# paper's HERDING), and the Basic heuristic breed (`gamma`/`delta`) are deferred to Stage C2, so C1 is
# a faithful SUBSET (mutation + selection), not the whole market-as-GA thesis. Reproduction is
# MODEL-MEDIATED (Invariant I): see `SugarscapeModel._reproduce`. Requires exchange=True and
# decisions="rule".
# ==============================================================================================
# Basic-breed movement CES substitution parameter (elasticity sigma = 1/(1-MOVE_RHO)). 1.0 is the paper's
# linear Eq. 8 (strands at the patch margin, collapsing the split map under Leontief); ->0 is Cobb-Douglas
# (fixes stranding but weakens mean_r self-regulation). 0.6 (sigma=2.5) is calibrated to eliminate the
# stranding WHILE preserving mean_r self-regulation. See BasicTwoGoodAgent._choose.
MOVE_RHO = 0.6


def cobb_douglas_welfare(sugar: float, spice: float, m_sugar: int, m_spice: int) -> float:
    """Cobb-Douglas welfare `W = ws^(m_s/m_T) * wt^(m_t/m_T)`, where `w_g = holding_g / metabolism_g`.

    The exponents are the metabolism shares (Epstein & Axtell's welfare function). Zero in either good
    gives zero welfare — acquiring the scarce good is what raises W, which is the whole point of trade.
    """
    mt = m_sugar + m_spice
    ws = (sugar / m_sugar) if m_sugar else sugar
    wt = (spice / m_spice) if m_spice else spice
    if ws <= 0 or wt <= 0:
        return 0.0
    return (ws ** (m_sugar / mt)) * (wt ** (m_spice / mt))


class TwoGoodSugarAgent(SugarAgent):
    """A Sugarscape agent holding TWO goods, moving by Cobb-Douglas welfare and trading via the Market.

    A sibling of `SugarAgent` used ONLY when `exchange=True`, so the single-good agent/`rule_m_choice`/
    construction path stays byte-identical (adversarial C2 parity firewall). Its `step` does movement +
    harvest ONLY; the model applies the market phase and metabolism/death after, so agents may trade to
    survive. POLA: reaches the world only through its `resource` (`ResourceView`) capability; its trade
    authority is a quote computed from its OWN state — the model settles.
    """

    __slots__ = ("good", "metabolism2", "decided_by", "decide_reason", "_markup",
                 # tool/no-tool ablation on the NUMERIC markup: _markup_tool ∈ {None,"notool","tool"};
                 # tool_called records whether the LLM elected to invoke the calculator this tick.
                 "_markup_tool", "tool_called",
                 # distributed-GA tier (Stage C1) — inert unless the model runs with reproduction=True.
                 "theta", "mut_rate", "init_endow", "n_children",
                 # heuristic-breed genome (Stage C2). Carried by BOTH breeds so it survives a breed flip
                 # (Stage C3): an Optimizer holds gamma/delta LATENTLY (its valuation ignores them) and
                 # passes them to a child that flips to Basic — the paper's one-genome, breed-is-a-Boolean
                 # design. Inert (defaults) unless drawn by the model.
                 "gamma", "delta",
                 # herding / crossover tier (Stage C2) — inert unless the model runs with herding=True.
                 "herder", "herd_metric", "best_partner",
                 # Config-2 GA-evolved LLM sampling genome (temperature/top_p/…) + its (provider, model)
                 # key. Both None on the rule path (parity); the MODEL sets them post-construction for an
                 # LLM-movement agent, and mutates a child's copy from a DEDICATED substream at birth.
                 "llm_params", "llm_pm")

    #: breed label used by telemetry and the mixed-market seams; overridden by BasicTwoGoodAgent.
    breed = "optimizer"

    def __init__(self, aid, vision, metabolism_sugar, metabolism_spice, sugar, spice, endowment,
                 theta: float = 0.0, mut_rate: float = 0.0,
                 init_endow: Optional[dict] = None, gamma: float = 1.0, delta: float = 0.0,
                 herder: bool = False, herd_metric: str = "wealth") -> None:
        # `vision` + `sugar`/`alive` come from SugarAgent; `metabolism` (int) kept as sugar metabolism so
        # inherited helpers stay valid, and `good`/`metabolism2` carry the two-good state.
        super().__init__(aid=aid, vision=vision, metabolism=metabolism_sugar, sugar=sugar,
                         endowment=endowment)
        self.good = {"sugar": sugar, "spice": spice}
        self.metabolism2 = {"sugar": metabolism_sugar, "spice": metabolism_spice}
        self.decided_by = None
        self.decide_reason = None
        self._markup = 1.0            # reservation-price multiplier; 1.0 = rule (no backend adjustment)
        # -- Distributed-GA genome (Stage C1, Johnson/Caton/Miljkovic/Rayamajhee). All inert (0/None)
        #    unless the model constructs the agent with reproduction=True, so the exchange-only path is
        #    byte-identical. `theta` is the reproduction ratio (the SCALAR multiplier of the agent's
        #    initial endowment it must exceed in BOTH goods before it reproduces — the paper's lone
        #    heritable Optimizer trait). `mut_rate` (r) governs mutation and is drawn per-agent, NOT
        #    inherited. `init_endow` freezes the agent's ε per good, so R_i = theta * init_endow[i].
        self.theta = theta
        self.mut_rate = mut_rate
        self.init_endow = dict(init_endow) if init_endow is not None else {"sugar": sugar, "spice": spice}
        self.n_children = 0
        # Heuristic-breed genome, carried by both breeds (latent for an Optimizer). `gamma` is the Basic
        # reservation ratio, `delta` its preference-change rate; an Optimizer ignores them in valuation
        # but inherits/passes them so a Stage-C3 breed flip keeps accumulated selection.
        self.gamma = gamma
        self.delta = delta
        # -- Herding / crossover state (Stage C2). Inert unless herding is enabled. `best_partner` is a
        #    model-stored SNAPSHOT (id + fitness + trait dict) of the fittest partner met — never a live
        #    reference to another agent (POLA). The MODEL writes it and applies the copy (Invariant I).
        self.herder = herder
        self.herd_metric = herd_metric      # "wealth" | "children"
        self.best_partner = None
        # Config-2 LLM-movement genome (see slots). None ⇒ pure-rule movement (parity). The model assigns
        # `llm_params` (a draw_genome/mutate_genome dict) + `llm_pm=(provider, model)` only for agents it
        # grants a `model` cap; the sampling recipe itself rides the cap (bound by the model at grant).
        self.llm_params = None
        self.llm_pm = None

    # -- movement (welfare-maximizing generalization of Rule M) -------------------------------------

    def _llm_or_rule_choice(self, candidates, rule_cell_fn):
        """Shared Config-2 per-agent LLM-movement wrapper for EVERY two-good breed. Holds no model cap ⇒
        call the breed's own deterministic `rule_cell_fn()` (returns the winning cell) and return it —
        byte-identical to the pre-LLM path (parity firewall). Holds a `model` cap ⇒ delegate the pick to
        the mediated, fail-closed `request_choice` seam: the LLM picks a candidate INDEX; ANY invalid or
        refused answer degrades to `rule_cell_fn()` (the breed rule). The agent's GA-evolved sampling
        recipe rides its cap (bound by the model at grant), so no LLM params are handled here — the
        `describe` payload is DATA only (own prospective holdings + distance), never model params."""
        # LLM movement fires ONLY for an agent the model gave a MOVEMENT cap (Config-2): `llm_pm` is set
        # exclusively by `_mint_movement_cap`. A `model` cap alone is NOT sufficient — under a `decisions`
        # trade tier the agent holds a `model` cap for the reservation markup, and that cap must never be
        # spent on movement (it would double the per-agent calls and corrupt the trade-only seam).
        if self.llm_pm is None or "model" not in self.endowment.names():
            return rule_cell_fn()
        from augment.llm_choice import request_choice   # lazy: rule path never pulls augment

        def _default():
            # Return the breed rule's cell wrapped as an OPTION (candidate tuple) so `choice.value[0]`
            # is the cell on BOTH the LLM and the fallback path (mirrors LLMSugarAgent).
            cell = rule_cell_fn()
            return next(c for c in candidates if c[0] == cell)

        choice = request_choice(
            self.cap("model"), candidates,
            describe=lambda cand: f"sugar={cand[1]} spice={cand[2]} distance={cand[3]}",   # DATA only
            default=_default,
        )
        self.decided_by = choice.decided_by
        self.decide_reason = choice.reason
        return choice.value[0]   # the (cell, cs, ct, dist) candidate's cell
    def step(self) -> None:
        if not self.alive:
            return
        view = self.cap("resource")
        candidates = view.look()                      # (cell, sugar, spice, distance)
        best_cell = self._choose(candidates)
        if best_cell != view.here():
            view.move_to(best_cell)
        h = view.harvest_both()
        self.good["sugar"] += h["sugar"]
        self.good["spice"] += h["spice"]

    def _choose(self, candidates):
        """Pick the visible candidate maximizing prospective Cobb-Douglas welfare; ties → nearest → rng.
        Under Config-2 (agent holds a `model` cap) the pick is delegated to the LLM via
        `_llm_or_rule_choice`, fail-closed to this rule."""
        ms, mt_ = self.metabolism2["sugar"], self.metabolism2["spice"]
        s, t = self.good["sugar"], self.good["spice"]

        def _rule():
            scored = [
                (cobb_douglas_welfare(s + cs, t + ct, ms, mt_), dist, cell)
                for (cell, cs, ct, dist) in candidates
            ]
            best_w = max(w for w, _d, _c in scored)
            nearest = min(d for w, d, _c in scored if w == best_w)
            winners = [c for w, d, c in scored if w == best_w and d == nearest]
            # The rng (tie-break) is consumed only inside the closure, so the harness seam is the sole
            # consumer of this decision's rng (byte-identical placebo when uses_harness).
            return self._harnessed(
                lambda: winners[0] if len(winners) == 1 else self.cap("rng").choice(winners))

        return self._llm_or_rule_choice(candidates, _rule)

    # -- valuation + trade quote (computed from OWN state only — POLA) ------------------------------
    def mrs(self) -> float:
        """Marginal rate of substitution `(spice/m_spice)/(sugar/m_sugar)` — spice the agent will give per
        sugar. `>1` ⇒ values sugar relatively more (a sugar buyer); `<1` ⇒ a sugar seller."""
        ms, mt_ = self.metabolism2["sugar"], self.metabolism2["spice"]
        s, t = self.good["sugar"], self.good["spice"]
        if s <= 0:
            return float("inf")          # out of sugar — maximal willingness to buy it
        if t <= 0:
            return 1e-9                   # out of spice — cannot pay, effectively a seller
        return (t / mt_) / (s / ms)

    def reservation_mrs(self) -> float:
        """The reservation valuation the Market uses for this agent: the raw MRS times a policy `_markup`.

        `_markup` is 1.0 for the `rule` tier (pure MRS). For the `nn`/`llm` tier it is a small bounded
        multiplier decided ONCE per tick by the injected backend (`decide_markup`), fail-closed to 1.0.
        The raw MRS still recomputes each unit inside the retrade loop, so trading still converges."""
        base = self.mrs()
        if not math.isfinite(base):
            return base
        return max(1e-6, base * self._markup)

    def decide_markup(self, public_price: float) -> None:
        """Set `_markup` for this tick. Rule tier (no `model` cap): stays 1.0. Augmented tier: ask the
        injected backend (LLM or frozen sklearn NN) for a bounded integer markup index via the mediated,
        fail-closed `request_value` seam — one backend call per agent per tick — and map it to a small
        multiplier. Features are OWN state + the PUBLIC price only (adversarial C1); any refusal/failure
        degrades to 1.0 (the rule), recorded in `decided_by` for the H4 telemetry."""
        self._markup = 1.0
        if "model" not in self.endowment.names():
            return
        base = self.mrs()
        if not math.isfinite(base):
            self.decided_by = None          # MRS undefined (out of a good) — no trade decision this tick
            return
        # Lazy imports: plain/rule model never pulls augment. `encode_features` is the SINGLE source of the
        # feature wire format shared with the nn backend's parser (co-located there; no sklearn pulled).
        from augment.llm_choice import request_value
        from augment.backends.sklearn_markup_backend import encode_features
        price = public_price if math.isfinite(public_price) else 1.0
        steps, scale = 5, 0.05
        mode = getattr(self, "_markup_tool", None)
        # TOOL / NO-TOOL ablation (numeric decision only). Both ablation modes give RAW holdings WITHOUT
        # the pre-computed reservation MRS, so the agent must derive it — in "tool" mode the LLM MAY elect
        # to call a calculator that returns it; in "notool" mode it must compute it itself. `mode is None`
        # keeps the original behaviour (MRS handed in via encode_features) byte-identical (parity firewall).
        if mode in ("tool", "notool"):
            ms, mt_ = self.metabolism2["sugar"], self.metabolism2["spice"]
            raw = ("You set a reservation price for trading sugar against spice. "
                   f"Holdings: sugar={self.good['sugar']}, spice={self.good['spice']}; "
                   f"metabolism sugar={ms}, spice={mt_}; public price={price:.3f}. "
                   f"Reply with an integer markup in [-{steps}, {steps}] (negative shades down, positive up).")
            if mode == "tool":
                from augment.llm_choice import request_value_with_tool
                # TWO parameterless calculators the LLM MAY elect to call (its only power is WHICH, if any):
                #   • compute_wta_wtp  — the optimal WTA/WTP valuation (raw MRS = spice-per-sugar);
                #   • price_schedule   — the INCREMENTAL PRICE-CHANGE RULE applied: the reservation price
                #     each candidate markup step in [-steps, steps] would yield (mrs * (1 + scale*step)).
                # Both are deterministic over the agent's OWN holdings/metabolism only (no LLM-supplied args).
                def _schedule():
                    b = self.mrs()
                    return {str(k): round(b * (1.0 + scale * k), 6) for k in range(-steps, steps + 1)}
                choice, called = request_value_with_tool(
                    self.cap("model"), -steps, steps, default=lambda: 0, context=raw, clamp=True,
                    tools=[
                        {"name": "compute_wta_wtp", "fn": lambda: round(self.mrs(), 6),
                         "description": "Return your exact reservation MRS (WTA/WTP, spice-per-sugar) from your holdings and metabolism."},
                        {"name": "price_schedule", "fn": _schedule,
                         "description": "Return the reservation price each markup step in [-5,5] would set (the incremental price-change rule applied to your MRS)."},
                    ])
                self.tool_called = called
            else:
                choice = request_value(self.cap("model"), -steps, steps, default=lambda: 0, context=raw, clamp=True)
                self.tool_called = False
            self.decided_by = choice.decided_by
            self.decide_reason = choice.reason
            self._markup = 1.0 + scale * choice.value
            return
        ctx = (
            "You set a reservation price for trading sugar against spice. Reply with an integer markup "
            f"in [-{steps}, {steps}]: negative shades your price down, positive up (each step ~{scale:.0%}). "
            + encode_features(base, self.good["sugar"], self.good["spice"], price)
        )
        choice = request_value(self.cap("model"), -steps, steps,
                               default=lambda: 0, context=ctx, clamp=True)
        self.decided_by = choice.decided_by
        self.decide_reason = choice.reason
        self._markup = 1.0 + scale * choice.value

    def pay_metabolism(self) -> None:
        """Pay metabolism in both goods, then apply the survival rule. The rule is a single, fixed
        LEONTIEF rule: the agent needs BOTH goods continuously, so it dies if EITHER good depletes
        (goes below zero). Two goods are strict complements for survival — there is no subsistence
        (single-good) tolerance."""
        self.good["sugar"] -= self.metabolism2["sugar"]
        self.good["spice"] -= self.metabolism2["spice"]
        self.sugar = self.good["sugar"]   # keep the inherited `sugar` mirror in sync (telemetry/gini)
        if self.good["sugar"] < 0 or self.good["spice"] < 0:   # Leontief: die if EITHER good depletes
            self.alive = False

    # -- distributed-GA reproduction predicate (computed from OWN state only — POLA) ----------------
    def reproduction_criteria(self) -> dict:
        """`R_i = theta * init_endow[i]` per good — the stock the agent must EXCEED in both goods to
        reproduce (Johnson et al., p.13; Epstein & Axtell reproduction reframed as asexual firm
        expansion). A scalar `theta` scales each good's frozen initial endowment."""
        return {g: self.theta * self.init_endow[g] for g in self.good}

    def can_reproduce(self) -> bool:
        """Wealth precondition: strictly exceed the reproduction criteria in BOTH goods (paper p.13,
        step 2). `theta <= 0` (reproduction tier off) can never satisfy this. The MODEL still owns the
        act of reproduction (empty-cell check, child construction, endowment) — this only reports the
        agent's own-state eligibility, never mutating anything (Invariant I)."""
        if self.theta <= 0 or not self.alive:
            return False
        crit = self.reproduction_criteria()
        return all(self.good[g] > crit[g] for g in self.good)

    # -- mixed-market trade seams (breed-agnostic Market; Optimizer values by MRS) ------------------
    def sugar_reservation(self) -> float:
        """DIRECTION indicator: the agent's reservation price for sugar (in spice), where HIGHER ⇒ more
        eager to buy sugar. For the Optimizer this is the MRS (as in Stage A/B). The Basic overrides it
        to `1/gamma` — the inverse of its target ratio — so that the same 'buyer = higher reservation'
        rule points a Basic the right way (paper's 'gamma works in inverse fashion'). Keeping this equal
        to `reservation_mrs()` for the Optimizer makes the mixed market reduce byte-identically to C1."""
        return self.reservation_mrs()

    def would_cross_target(self, after_sugar: float, after_spice: float) -> bool:
        """Per-breed satiation STOP rule. The Optimizer has none of its own — it stops when reservation
        MRS cross (detected by the Market re-quoting each unit) and when the mutual-benefit gate binds —
        so this returns False. The Basic overrides it to stop before a unit pushes its goods ratio across
        its own gamma."""
        return False

    def herd_fitness(self) -> float:
        """The agent's fitness by its own herding metric (paper p.12): living-children count, or wealth
        (sum of goods). Read from OWN state; the model uses it to update a herder's tracked-best snapshot."""
        if self.herd_metric == "children":
            return float(self.n_children)
        return float(self.good["sugar"] + self.good["spice"])

    def trait_snapshot(self) -> dict:
        """The heritable traits another agent may crossover-copy from this one (paper: herding copies the
        traits of the fittest partner). Own-state read only; the Optimizer exposes just `theta` (its lone
        heritable trait) plus the herder flags. Basic overrides to add gamma/delta/mut_rate."""
        return {"theta": self.theta, "herder": self.herder, "herd_metric": self.herd_metric}

    #: heritable traits this breed can crossover-copy from a fitter partner (paper: herding). The
    #: Optimizer carries only `theta` plus the herding-control bits; the Basic breed widens this.
    _CROSSOVER_KEYS = ("theta", "herder", "herd_metric")

    def apply_crossover(self, snapshot: dict, k: float, rng) -> None:
        """CROSSOVER (= herding): copy each of this breed's heritable traits present in `snapshot` into
        OWN genome independently with probability `k` (paper: crossover rate ~0.5). The agent mutates
        only ITSELF, from a snapshot the MODEL supplies after reading the partner's own state — no agent
        reads/writes another's live genome (Invariant I). Keys absent from the partner's snapshot (e.g.
        an Optimizer partner has no `gamma`) are simply not copied."""
        for key in self._CROSSOVER_KEYS:
            if key in snapshot and rng.random() < k:
                setattr(self, key, snapshot[key])

    def _inherit_herding_flags(self, child_r: float, rng, herding: bool):
        """Herding flag + metric a child inherits (Boolean mutation at the child's rate when herding is
        enabled; a plain copy — no rng draw — when it is off, preserving parity). Shared by both breeds'
        `make_child` so the inheritance rule lives in one place."""
        if not herding:
            return self.herder, self.herd_metric
        return mutate_boolean(self.herder, child_r, rng), self._mutate_metric(child_r, rng)

    def make_child(self, child_aid, gift: dict, rng, herding: bool, breed_mutation: bool = False,
                   r_scale: float = 1.0):
        """Construct this agent's asexual child — the single, breed-agnostic reproduction seam for BOTH
        breeds (Stage C3 unified it). The genome is ONE thing carried by every agent (theta, gamma, delta,
        r); `breed` is a Boolean selecting the active valuation, mutable at rate r (paper p.10).

        Draw discipline / parity: with `breed_mutation=False` and `r_scale=1.0` the child keeps the
        parent's breed and the draw sequence is EXACTLY Stage C2 — an Optimizer child draws `child_r`
        fresh then inherits theta (no gamma/delta draws); a Basic child inherits+mutates r, then theta,
        gamma, delta; herding flags last. When `breed_mutation=True` a single gated `mutate_boolean` flip
        draw precedes these, and a flipped child INHERITS the parent's (possibly latent) gamma/delta.

        `r_scale` (Stage S10) multiplies the effective rate used for the CONTINUOUS trait mutations
        (theta/gamma/delta) only — the mutation *intensity* — while the STORED heritable `mut_rate` and
        the Boolean/flip rates stay at `child_r`. `r_scale=1.0` is an exact identity (parity)."""
        child_is_basic = (self.breed == "basic")
        if breed_mutation:
            child_is_basic = mutate_boolean(child_is_basic, self.mut_rate, rng)   # gated flip draw
        # child_r: a Basic child inherits+mutates the parent's r; an Optimizer child draws fresh.
        child_r = (mutate_continuous(self.mut_rate, self.mut_rate, rng) if child_is_basic
                   else draw_mut_rate(rng))
        eff_r = child_r * r_scale                    # S10: scaled mutation intensity for continuous traits
        child_theta = inherit_theta(self.theta, eff_r, rng)
        child_gamma, child_delta = self.gamma, self.delta
        if child_is_basic:                          # only a Basic child draws gamma/delta (order = C2)
            child_gamma = mutate_continuous(self.gamma, eff_r, rng)
            child_delta = mutate_continuous(self.delta, eff_r, rng)
        child_herder, child_metric = self._inherit_herding_flags(child_r, rng, herding)
        cls = BasicTwoGoodAgent if child_is_basic else TwoGoodSugarAgent
        return cls(
            aid=child_aid, vision=self.vision,
            metabolism_sugar=self.metabolism2["sugar"], metabolism_spice=self.metabolism2["spice"],
            sugar=gift["sugar"], spice=gift["spice"], endowment=Endowment(),
            theta=child_theta, mut_rate=child_r, init_endow=dict(gift),
            gamma=child_gamma, delta=child_delta, herder=child_herder, herd_metric=child_metric,
        )

    def _mutate_metric(self, r: float, rng) -> str:
        """Boolean-style mutation of the herding metric bit (wealth<->children) at rate r."""
        flip = mutate_boolean(self.herd_metric == "children", r, rng)
        return "children" if flip else "wealth"


class BasicTwoGoodAgent(TwoGoodSugarAgent):
    """The paper's BASIC heuristic breed (Stage C2) — a sibling of the Optimizer `TwoGoodSugarAgent`.

    Instead of recomputing a Cobb-Douglas MRS, a Basic holds a scalar reservation ratio `gamma` (its
    preferred spice:sugar holding ratio) and a preference-change rate `delta`. It moves by a gamma-
    weighted site valuation, trades by comparing its ACTUAL goods ratio to its own `gamma` (stopping
    when a unit would push that ratio across gamma), and at the end of each period nudges `gamma` toward
    the ratio implied by its reproduction criteria (Eqs. 9–10). `gamma`, `delta`, `theta`, and the
    mutation rate `r` are ALL heritable and mutable for Basics (contrast the Optimizer: `theta` only).

    Parity firewall: a Basic is constructed ONLY when the model is asked for the Basic breed; the
    single-good, Optimizer, and exchange paths never build one, so they stay byte-identical.

    `gamma`/`delta` live on the BASE class (both breeds carry them, latent for an Optimizer) so a breed
    flip (Stage C3) preserves them; this class only overrides how they are USED (movement/trade)."""

    __slots__ = ()
    breed = "basic"

    # -- movement: DEFICIENCY-SEEKING gamma-weighted CES site valuation (see MOVE_RHO) -------------
    def _choose(self, candidates):
        """Value each visible site by a gamma-weighted CES of prospective holdings —
        ``V = (a*(s+cs)**rho + b*(t+ct)**rho)**(1/rho)`` with ``a=1/(1+g)``, ``b=g/(1+g)`` and
        ``rho = MOVE_RHO = 0.6`` (elasticity of substitution 2.5; V peaks when spice/sugar == g). The mild
        concavity gives diminishing returns, so a Basic already rich in one good is pulled toward the OTHER
        — back toward the divide where it can trade — instead of plowing into single-good territory and
        STRANDING on the sparse patch margin, where under the fixed Leontief rule it starves of the good it
        lacks (that plow collapsed the split supply-chain map). ``rho=0.6`` is CALIBRATED to eliminate the
        stranding while PRESERVING the mean_r self-regulation signature (a lower rho / full Cobb-Douglas
        removes too much death-driven selection and weakens it). This DELIBERATELY replaces the paper's
        linear Eq. 8 site valuation; the Optimizer already moves by a (metabolism-weighted) Cobb-Douglas,
        so both breeds are now deficiency-seeking. Ties → nearest → rng, as the Optimizer."""
        g = self.gamma if self.gamma > 0 else 1e-6
        a, b = 1.0 / (1.0 + g), g / (1.0 + g)
        s, t = self.good["sugar"], self.good["spice"]

        def _rule():
            scored = [
                ((a * ((s + cs) ** MOVE_RHO) + b * ((t + ct) ** MOVE_RHO)) ** (1.0 / MOVE_RHO), dist, cell)
                for (cell, cs, ct, dist) in candidates
            ]
            best_v = max(v for v, _d, _c in scored)
            nearest = min(d for v, d, _c in scored if v == best_v)
            winners = [c for v, d, c in scored if v == best_v and d == nearest]
            return self._harnessed(
                lambda: winners[0] if len(winners) == 1 else self.cap("rng").choice(winners))

        # Config-2: LLM movement (fail-closed to this breed-specific CES rule) when a model cap is held.
        return self._llm_or_rule_choice(candidates, _rule)

    # -- mixed-market trade seams (Basic values by gamma) ------------------------------------------
    def sugar_reservation(self) -> float:
        """HOLDINGS-SENSITIVE reservation price for sugar (in spice), analogous to the Optimizer's MRS but
        with the heritable target ratio `gamma` in place of the metabolism ratio:

            sugar_reservation = (spice / sugar) / gamma

        It equals 1 exactly when the agent already holds its target ratio (`spice/sugar == gamma`), is > 1
        when spice-rich (eager to buy sugar), and DECREASES as the agent accumulates sugar — so inside the
        Market retrade loop it converges and CROSSES the partner's reservation, self-limiting the trade at
        the mutually-beneficial point. This fixes the Basic-breed whipsaw: the previous constant `1/gamma`
        did not vary within the loop, so a pair traded unit-after-unit to near-depletion (the geometric-mean
        price never moved), which drove `gamma` to the clamp bounds. See
        `Projects/DistributedGeneticAlgorithms/05-reservation-controller-reconciliation-audit.md` §5e.
        (Higher reservation ⇒ buyer of sugar, consistent with the Market's `higher = buyer` convention.)"""
        s, t = self.good["sugar"], self.good["spice"]
        if s <= 0:
            return float("inf")            # out of sugar — maximal willingness to buy it
        if t <= 0:
            return 1e-6                     # out of spice — nothing to pay, minimal reservation
        g = self.gamma if self.gamma > 0 else 1e-6
        return (t / s) / g

    def would_cross_target(self, after_sugar: float, after_spice: float) -> bool:
        """Stop before a unit would push the agent's goods ratio `spice/sugar` across its own `gamma`
        (paper Table 2 / trade-algorithm step 5).

        Guards key on the AFTER holding, not the current one: a Basic that currently has zero sugar has an
        (effectively infinite) ratio far above any finite gamma, so acquiring sugar moves it TOWARD gamma
        and must be allowed — the earlier `current sugar == 0 → stop` guard wrongly blocked exactly the
        recovery trade such an agent needs. Only an AFTER holding of zero (an undefined post-trade ratio)
        is refused."""
        if after_sugar <= 0 or after_spice <= 0:
            return True                              # undefined post-trade ratio — refuse
        if self.good["sugar"] <= 0:
            return False                             # was zero (ratio ≫ gamma) → buying sugar helps
        before = self.good["spice"] / self.good["sugar"]
        after = after_spice / after_sugar
        return (before - self.gamma) * (after - self.gamma) < 0

    def reservation_check(self) -> None:
        """NO-OP by design: `gamma` is DETERMINED BY COMPETITION via the distributed GA, not by any
        hand-coded within-life update (operator decision, 2026-W38; see
        `Projects/DistributedGeneticAlgorithms/05-reservation-controller-reconciliation-audit.md` §5i).

        Rationale. `gamma` is the agent's preferred spice:sugar holding ratio, and it is a **heritable,
        mutable trait** of the market-as-distributed-GA: it is drawn at construction, inherited (with
        mutation) at reproduction, copied from fitter neighbours by herding (crossover), and pruned by
        market-exit selection. So which `gamma` values persist is decided by **competition and survival** —
        agents whose target ratio the economy rewards accumulate wealth, reproduce, and spread it; the rest
        die out. This is strictly better than imposing an arbitrary deterministic `gamma` update: the
        equilibrium reservation-target distribution (and hence the emergent price) is discovered by the GA
        rather than assumed.

        History. Earlier versions ran a per-period deterministic adjustment here (a transcription of the
        authors' `checkReservation`, later a convergent-toward-`R_r` variant). Both were removed: the
        authors' multiplicative form has no restoring force at holdings-equilibrium and wound `gamma` to the
        clamp bounds (its price "convergence" was a log-symmetric-clamp artifact), and any hand-coded rule
        is an arbitrary imposition the GA should make instead. With the Basic retrade WHIPSAW fixed in
        `sugar_reservation` (holdings-sensitive, so trades self-limit at the target), a GA-only `gamma` is
        STABLE, tight, and clamp-free (validated: sd(log price) ≈ 0.10, 0 % of gammas at any bound, `gamma`
        gmean drifts under selection while retaining cross-sectional spread). The method is kept (not
        deleted) so the model's per-period call site and the ports stay uniform; it simply does nothing."""
        return

    # -- crossover / inheritance (Basic carries the full heritable genome) --------------------------
    #: the Basic breed can crossover-copy its full heritable genome (base `apply_crossover` loops these).
    _CROSSOVER_KEYS = ("theta", "gamma", "delta", "mut_rate", "herder", "herd_metric")

    def trait_snapshot(self) -> dict:
        return {"theta": self.theta, "gamma": self.gamma, "delta": self.delta,
                "mut_rate": self.mut_rate, "herder": self.herder, "herd_metric": self.herd_metric}

    # `make_child` is inherited from TwoGoodSugarAgent — the unified seam constructs the child's breed
    # class and (for a Basic child) inherits+mutates gamma/delta, so a Basic parent needs no override.


class PolicyTwoGoodAgent(TwoGoodSugarAgent):
    """Stage S2 (@security-cleared bounded-DSL): an agent whose MOVEMENT policy is a heritable, evolvable
    WEIGHT VECTOR over a fixed safe feature set (sugar, spice, distance) of each legal candidate. The
    decision is a pure-arithmetic `argmax` of the weighted score over exactly the candidates the scoped
    `ResourceView` exposes (invariants I1/I2 — no exec/eval, no reaching past the view). The weights are
    inherited + mutated by the GA and may be LLM-proposed ONCE at birth (model-owned one-shot, no cap);
    per tick the move is pure arithmetic (no backend, no capability). This is a linear action-policy with
    evolved weights — richer than the scalar gamma (it adds `distance`) — NOT self-modifying code.

    Trade valuation is inherited from the Optimizer (MRS): S2 evolves MOVEMENT only. Parity firewall: a
    Policy agent is built ONLY when the model runs with policy=True."""

    __slots__ = ("weights",)
    breed = "policy"

    def __init__(self, aid, vision, metabolism_sugar, metabolism_spice, sugar, spice, endowment,
                 theta: float = 0.0, mut_rate: float = 0.0, init_endow: Optional[dict] = None,
                 gamma: float = 1.0, delta: float = 0.0, herder: bool = False,
                 herd_metric: str = "wealth", weights: Optional[list] = None) -> None:
        super().__init__(aid=aid, vision=vision, metabolism_sugar=metabolism_sugar,
                         metabolism_spice=metabolism_spice, sugar=sugar, spice=spice,
                         endowment=endowment, theta=theta, mut_rate=mut_rate, init_endow=init_endow,
                         gamma=gamma, delta=delta, herder=herder, herd_metric=herd_metric)
        self.weights = list(weights) if weights is not None else [0.0 for _ in POLICY_FEATURES]

    def _choose(self, candidates):
        """Pure-arithmetic argmax of the weighted score over the visible candidates (I1/I2). Candidate
        tuples are (cell, sugar, spice, distance) from ResourceView.look(); ties → nearest → rng, as the
        other breeds. No eval/getattr/dynamic dispatch — `score_candidate` is a fixed dot product."""
        scored = [(score_candidate(self.weights, cs, ct, dist), dist, cell)
                  for (cell, cs, ct, dist) in candidates]
        best = max(v for v, _d, _c in scored)
        nearest = min(d for v, d, _c in scored if v == best)
        winners = [c for v, d, c in scored if v == best and d == nearest]
        return self._harnessed(
            lambda: winners[0] if len(winners) == 1 else self.cap("rng").choice(winners))

    def make_child(self, child_aid, gift: dict, rng, herding: bool, breed_mutation: bool = False,
                   r_scale: float = 1.0):
        """A Policy child inherits theta (r fresh, like the Optimizer) AND the weight genome, mutated
        per-weight at the child's rate. Breed does not flip here (S2 is its own tier); draw order:
        child_r → theta → weights → herding flags."""
        child_r = draw_mut_rate(rng)
        child_theta = inherit_theta(self.theta, child_r * r_scale, rng)
        child_weights = [mutate_weight(w, child_r * r_scale, rng) for w in self.weights]
        child_herder, child_metric = self._inherit_herding_flags(child_r, rng, herding)
        return PolicyTwoGoodAgent(
            aid=child_aid, vision=self.vision,
            metabolism_sugar=self.metabolism2["sugar"], metabolism_spice=self.metabolism2["spice"],
            sugar=gift["sugar"], spice=gift["spice"], endowment=Endowment(),
            theta=child_theta, mut_rate=child_r, init_endow=dict(gift),
            herder=child_herder, herd_metric=child_metric, weights=child_weights,
        )


class Market:
    """The MODEL's bilateral exchange institution (Epstein & Axtell rule T). Model-owned; agents never
    hold it. Matches von-Neumann neighbours with differing MRS, prices each trade at the geometric mean
    of the two reservation MRS, and settles atomically — one unit of sugar for `price` spice — repeating
    until the MRS cross or holdings bind. Conserves both goods (sugar integer, spice float).
    """

    __slots__ = ("_grid", "period_prices", "period_price", "max_units_per_pair")

    def __init__(self, grid: Grid, max_units_per_pair: int = 50) -> None:
        self._grid = grid
        self.period_prices: list[float] = []
        self.period_price = float("nan")
        self.max_units_per_pair = max_units_per_pair

    def _neighbours(self, agent) -> list:
        """Living trade candidates on the four von-Neumann-adjacent cells (torus handled by the core grid)."""
        here = self._grid.position_of(agent)
        out = []
        for cell in self._grid.neighbourhood(here, radius=1, moore=False):
            occ = self._grid.occupant(cell)
            if occ is not None and getattr(occ, "alive", False) and occ is not agent:
                out.append(occ)
        return out

    def run(self, agents, rng) -> None:
        """One trade phase: each living agent may trade with one neighbour (partners_per_tick = 1)."""
        self.period_prices = []
        order = list(agents)
        rng.shuffle(order)
        traded = set()
        for a in order:
            if not a.alive or id(a) in traded:
                continue
            partners = [p for p in self._neighbours(a) if id(p) not in traded]
            if not partners:
                continue
            b = partners[0] if len(partners) == 1 else rng.choice(partners)
            if self._trade_pair(a, b):
                traded.add(id(a))
                traded.add(id(b))
        self.period_price = (math.exp(sum(math.log(p) for p in self.period_prices)
                                      / len(self.period_prices))
                             if self.period_prices else float("nan"))

    def _trade_pair(self, a, b) -> bool:
        """Retrade unit-by-unit at the geometric-mean price until valuations cross or holdings bind.
        Returns whether any unit traded. The MODEL performs every mutation; neither agent touches the
        other (Invariant I).

        Breed-agnostic via one valuation scale: each agent exposes `sugar_reservation()` — its reservation
        price for sugar in spice terms (= MRS for an Optimizer, = 1/gamma for a Basic; higher ⇒ more eager
        to buy sugar). Sugar flows to the higher reservation, priced at the GEOMETRIC MEAN of the two
        reservations, which therefore always lies strictly between them — so every executed unit is
        MUTUALLY BENEFICIAL, for a mixed Optimizer–Basic pair as much as for a like pair. Using one scale
        for both direction AND price is what fixes the earlier two-scale defect (a mixed price of
        sqrt(gamma*MRS) could exceed the Optimizer's MRS and force a welfare-reducing trade). For two
        Optimizers `sugar_reservation()` is `reservation_mrs()` and `would_cross_target` is False, so the
        pair reduces BYTE-IDENTICALLY to the Stage-A/B market. A Basic additionally stops when a unit would
        carry its goods ratio across its own gamma (satiation)."""
        did = False
        for _ in range(self.max_units_per_pair):
            ra, rb = a.sugar_reservation(), b.sugar_reservation()
            if not (ra > rb or rb > ra):          # equal (or both non-finite-equal) → no gains
                break
            buyer, seller = (a, b) if ra > rb else (b, a)
            vb, vs = buyer.sugar_reservation(), seller.sugar_reservation()
            price = math.sqrt(vb * vs)            # geometric mean of the two reservations (one scale)
            # Mutual-benefit gate (Invariant I): the price must lie strictly between the two reservations,
            # so the buyer pays below its value and the seller receives above its own. For an all-Optimizer
            # pair this is always true (the geo-mean of two MRS), so the gate never fires — parity. For a
            # mixed pair it is what refuses a unit that would make the Optimizer worse off.
            if not (vs < price < vb):
                break
            # Legality: seller must have a sugar unit, buyer must afford `price` spice, none go negative.
            if seller.good["sugar"] < 1 or buyer.good["spice"] < price:
                break
            # Per-breed satiation STOP: a Basic refuses a unit that would carry its ratio across its own
            # gamma (Optimizers return False here; their stop is the reservation cross detected above).
            if (buyer.would_cross_target(buyer.good["sugar"] + 1, buyer.good["spice"] - price)
                    or seller.would_cross_target(seller.good["sugar"] - 1, seller.good["spice"] + price)):
                break
            buyer.good["sugar"] += 1
            buyer.good["spice"] -= price
            seller.good["sugar"] -= 1
            seller.good["spice"] += price
            buyer.sugar = buyer.good["sugar"]
            seller.sugar = seller.good["sugar"]
            self.period_prices.append(price)
            did = True
        return did



__all__ = [
    "SugarField", "SugarView", "ResourceView", "rule_m_choice", "cobb_douglas_welfare",
    "SugarAgent", "LLMSugarAgent", "TwoGoodSugarAgent", "BasicTwoGoodAgent", "PolicyTwoGoodAgent",
    "Market",
]
