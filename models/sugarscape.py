"""SUGARSCAPE (Epstein & Axtell 1996, *Growing Artificial Societies*) on baseAgent.

Implements the two classic rules of the "Animation II-2" carrying-capacity model:

  - **Rule G (growback):** every site regrows sugar toward its fixed capacity by a rate
    ``growback`` each tick (the canonical Gα rule; α = 1 here).
  - **Rule M (movement):** each agent looks out to ``vision`` sites in the four principal
    (von Neumann / cardinal) lattice directions, moves to the nearest *unoccupied* visible
    site holding the most sugar (staying put is a candidate), harvests **all** the sugar
    there, then pays its ``metabolism``. An agent whose sugar stock falls below zero dies
    and is removed.

These two rules, with no replacement, reproduce the textbook emergent results: a population
seeded ABOVE the environment's carrying capacity suffers a die-off and then STABILIZES on a
plateau (population non-increasing to a fixed point), and the surviving distribution of
wealth is strongly SKEWED (a Gini coefficient well above zero) — inequality emerging from a
population of agents that differ only in vision/metabolism draws.

POLA (doc 01 §2, §3). By default the agents are **plain** — no LLM, native/fast. Each
`SugarAgent` reaches the world ONLY through a per-agent **`SugarView`** capability, minted by
the model and scoped to that agent's own position + vision, exactly as `LocaleView` scopes the
core grid. The agent never holds the `SugarField` (the per-cell value grid) nor the `Model`:

  - it may *see* sugar + occupancy at the sites within its own vision, and
  - it may *move + harvest* from its own position,

and nothing else. The whole `SugarField` — every other cell, every capacity, the growback —
stays with the model. Honest ceiling (doc 01 §2, §8): in Python this POLA is discipline +
trust, not a runtime boundary — a hostile plain agent could still reach past the view via
reflection. Plain agents are trusted modeler code by design; the runtime boundary is reserved
for the augmented (LLM) tier.

**Opt-in LLM tier (default OFF).** This model also carries an OPTIONAL augmented tier:
`SugarscapeModel(llm_agents=…, backend=…)` endows some/all agents as `LLMSugarAgent`, whose
movement CHOICE is a mediated, fail-closed LLM call over the SAME legal candidate set (the shared
`augment.llm_choice` protocol behind an injected `ModelBackend`, e.g.
`augment.augmented_goose_backend`). The LLM can only influence *which* candidate it moves to — never
a movement-governing parameter — and any failure degrades to the deterministic Rule-M default
(`fallback_rate` / `assert_llm_ran` telemetry). With `llm_agents=False` (the default) the model is
byte-identical to the plain version above.

Only the public frozen core (`baseagent`) is imported; the `SugarField` and its scoped
`SugarView` capability live HERE, in the model, so this build never edits `baseagent/`.
"""
from __future__ import annotations

import math
import sys
import pathlib
from typing import Optional

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from baseagent import Agent, Capability, Endowment, Grid, Model, RandomActivation

# Distributed-GA operator + metrics library (Stages C1–C3). Pure helpers, one-way import (no cycle);
# the agent classes / Market / model stay in THIS file because they construct each other — moving them
# to the genetics module would close a model↔agent import cycle, so class extraction is deliberately
# deferred (this file exceeds the ~1100-line hygiene tripwire by design). The helpers below are re-exported
# here so callers/tests may keep importing them from `models.sugarscape`. Imported by its package path
# (`models.sugarscape_genetics`) — the repo root is on sys.path above, so this resolves to the SAME
# module object whether this file is imported as `models.sugarscape` or run directly as a script,
# avoiding a dual top-level/package load of the same source.
from models.sugarscape_genetics import (  # noqa: E402
    mutate_continuous, mutate_boolean, draw_mut_rate, draw_theta, draw_gamma, draw_delta, inherit_theta,
    draw_weights, mutate_weight, score_candidate, POLICY_FEATURES, THETA_MIN, THETA_MAX,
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
        self._grid.move(self._agent, cell)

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

    __slots__ = ("vision", "metabolism", "sugar", "alive")

    def __init__(self, aid: object, vision: int, metabolism: int, sugar: int,
                 endowment: Endowment) -> None:
        super().__init__(aid=aid, endowment=endowment)
        self.vision = vision
        self.metabolism = metabolism
        self.sugar = sugar
        self.alive = True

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
        """
        return rule_m_choice(candidates, self.cap("rng"))


# ----------------------------------------------------------------------------------------------
# The LLM agent: identical to SugarAgent EXCEPT the movement choice is a mediated, validated,
# fail-closed model call over the SAME legal candidate set. It holds a `model` capability; it does
# NOT hold vision/metabolism/growback as authority, so it cannot change a movement-governing rule —
# only its choice among candidates. Any model failure degrades to the deterministic Rule-M default.
# ----------------------------------------------------------------------------------------------
class LLMSugarAgent(SugarAgent):
    """A Sugarscape agent whose movement CHOICE is delegated to an LLM via the mediated `model` cap.

    POLA: its only added authority is `model` (a `ModelAccess` handle). It can influence solely which
    candidate it moves to; the model still applies one-move-per-turn, harvest-all, metabolism, and death,
    from state the agent never holds. `decided_by`/`decide_reason` record whether the LLM or the
    fail-closed default decided this step (telemetry for the H4 "did the LLM actually run" detector).
    """

    __slots__ = ("decided_by", "decide_reason")

    def __init__(self, aid, vision, metabolism, sugar, endowment) -> None:
        super().__init__(aid=aid, vision=vision, metabolism=metabolism, sugar=sugar,
                         endowment=endowment)
        self.decided_by: Optional[str] = None
        self.decide_reason: Optional[str] = None

    def _choose(self, candidates: list[tuple[tuple[int, int], int, int]]) -> tuple[int, int]:
        # Use the shared, model-agnostic choice protocol. It is mediated, validated, and fail-closed: the
        # LLM picks a candidate INDEX; anything invalid degrades to the deterministic Rule-M default, so
        # the model never crashes on an agent's LLM behaviour and the pick is always a legal candidate.
        # Lazily imported so the plain model (and `tests/test_sugarscape.py`) need not pull `augment`.
        from augment.llm_choice import request_choice
        rng = self.cap("rng")

        def _default():
            # The Rule-M default, returned as the SAME shape as an option (a candidate tuple) so the
            # caller's `value[0]` is always the cell — on both the LLM and the fallback path.
            cell = rule_m_choice(candidates, rng)
            return next(c for c in candidates if c[0] == cell)

        choice = request_choice(
            self.cap("model"),
            candidates,
            describe=lambda cand: f"sugar={cand[1]} distance={cand[2]}",   # DATA only — no model params
            default=_default,
        )
        self.decided_by = choice.decided_by
        self.decide_reason = choice.reason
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
                 # distributed-GA tier (Stage C1) — inert unless the model runs with reproduction=True.
                 "theta", "mut_rate", "init_endow", "n_children",
                 # heuristic-breed genome (Stage C2). Carried by BOTH breeds so it survives a breed flip
                 # (Stage C3): an Optimizer holds gamma/delta LATENTLY (its valuation ignores them) and
                 # passes them to a child that flips to Basic — the paper's one-genome, breed-is-a-Boolean
                 # design. Inert (defaults) unless drawn by the model.
                 "gamma", "delta",
                 # herding / crossover tier (Stage C2) — inert unless the model runs with herding=True.
                 "herder", "herd_metric", "best_partner")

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

    # -- movement (welfare-maximizing generalization of Rule M) -------------------------------------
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
        """Pick the visible candidate maximizing prospective Cobb-Douglas welfare; ties → nearest → rng."""
        ms, mt_ = self.metabolism2["sugar"], self.metabolism2["spice"]
        s, t = self.good["sugar"], self.good["spice"]
        scored = [
            (cobb_douglas_welfare(s + cs, t + ct, ms, mt_), dist, cell)
            for (cell, cs, ct, dist) in candidates
        ]
        best_w = max(w for w, _d, _c in scored)
        nearest = min(d for w, d, _c in scored if w == best_w)
        winners = [c for w, d, c in scored if w == best_w and d == nearest]
        return winners[0] if len(winners) == 1 else self.cap("rng").choice(winners)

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

    def pay_metabolism(self, survival_rule: str = "either") -> None:
        self.good["sugar"] -= self.metabolism2["sugar"]
        self.good["spice"] -= self.metabolism2["spice"]
        self.sugar = self.good["sugar"]   # keep the inherited `sugar` mirror in sync (telemetry/gini)
        starved = (self.good["sugar"] < 0 or self.good["spice"] < 0) if survival_rule == "either" \
            else (self.good["sugar"] < 0 and self.good["spice"] < 0)
        if starved:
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

    # -- movement: gamma-weighted site valuation (paper Eq. 8) --------------------------------------
    def _choose(self, candidates):
        """Value each visible site by a gamma-weighted sum of prospective holdings — sugar weighted by
        `1/gamma`, spice by `gamma`, so a spice-preferring agent (gamma>1) favours spice-rich sites
        (paper Eq. 8, rendered as a scalar for site ranking). Ties → nearest → rng, as the Optimizer."""
        g = self.gamma if self.gamma > 0 else 1e-6
        s, t = self.good["sugar"], self.good["spice"]
        scored = [
            (((s + cs) / g) + ((t + ct) * g), dist, cell)
            for (cell, cs, ct, dist) in candidates
        ]
        best_v = max(v for v, _d, _c in scored)
        nearest = min(d for v, d, _c in scored if v == best_v)
        winners = [c for v, d, c in scored if v == best_v and d == nearest]
        return winners[0] if len(winners) == 1 else self.cap("rng").choice(winners)

    # -- mixed-market trade seams (Basic values by gamma) ------------------------------------------
    def sugar_reservation(self) -> float:
        """Direction indicator = `1/gamma` (inverse of the target ratio), so 'buyer = higher reservation'
        points a low-gamma agent — one wanting more sugar — to BUY sugar (paper's inverse-of-MRS form)."""
        return 1.0 / self.gamma if self.gamma > 0 else float("inf")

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
        """End-of-period preference adjustment (paper Eqs. 9–10): nudge `gamma` by
        `delta * ln((spice/sugar) / R_r)`, where `R_r = init_endow_spice / init_endow_sugar` (theta
        cancels out of the ratio). No-op when a holding is non-positive (ratio undefined)."""
        s, t = self.good["sugar"], self.good["spice"]
        if s <= 0 or t <= 0:
            return
        rr = self.init_endow["spice"] / self.init_endow["sugar"] if self.init_endow["sugar"] else 0.0
        if rr <= 0:
            return
        self.gamma += self.delta * math.log((t / s) / rr)
        if self.gamma <= 0:
            self.gamma = 1e-6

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
        return winners[0] if len(winners) == 1 else self.cap("rng").choice(winners)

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


# ----------------------------------------------------------------------------------------------
# The model: builds the sugar landscape, endows each agent with its scoped view, runs G + M.
# ----------------------------------------------------------------------------------------------
class SugarscapeModel(Model):
    """Owns the `Grid` (occupancy) + `SugarField` (sugar), endows agents, and drives G then M.

    Default parameters follow the classic carrying-capacity setup: a 50x50 torus, a two-peak sugar
    landscape (max capacity 4), agents with vision U[1,6], metabolism U[1,4], initial sugar U[5,25],
    seeded ABOVE carrying capacity so the population dies off to a plateau.
    """

    # Two sugar "mountains" and concentric capacity rings (Euclidean distance -> capacity).
    _RINGS = ((6, 4), (12, 3), (18, 2), (24, 1))

    def __init__(self, n: int = 400, width: int = 50, height: int = 50, growback: int = 1,
                 vision_max: int = 6, metabolism_max: int = 4,
                 sugar_min: int = 5, sugar_max: int = 25, seed: int = 0,
                 llm_agents: object = False, backend: object = None,
                 llm_budget: Optional[int] = None, llm_agent_cls: object = None,
                 exchange: bool = False, decisions: str = "rule",
                 spice_metabolism_max: int = 4, spice_min: int = 5, spice_max: int = 25,
                 survival_rule: str = "either", reproduction: bool = False,
                 breeds: object = "optimizer", herding: bool = False,
                 crossover_rate: float = 0.5, breed_mutation: bool = False,
                 operator_controller: object = None, controller_period: int = 10,
                 param_controller: object = None, param_controller_budget: Optional[int] = None,
                 directed_mutation: str = "off", mutation_controller: object = None,
                 mutation_budget: Optional[int] = None,
                 policy: bool = False, policy_controller: object = None,
                 policy_budget: Optional[int] = None) -> None:
        super().__init__(seed=seed, scheduler=RandomActivation())
        self.grid = Grid(width, height, torus=True)

        # EXCHANGE tier — OPT-IN, default OFF. When off, the construction below is the LITERAL single-good
        # path (byte-identical, adversarial C2 parity firewall). When on, a two-good landscape + market are
        # built and a sibling `TwoGoodSugarAgent` is used, so the single-good agent/rng draw order is never
        # touched. Stage A supports `decisions="rule"` only; `nn`/`llm` trade backends are Stage B.
        self._exchange = bool(exchange)
        self._decisions = decisions
        self._survival_rule = survival_rule
        self._trade_manager = None
        self._trade_budget = llm_budget
        self.trade_backend_decisions = 0     # trade-tier H4 telemetry (backend decided a reservation)
        self.trade_fallback_decisions = 0    # reservation decisions that fell back to the rule MRS
        # DISTRIBUTED-GA tier (Stage C1) — OPT-IN, default OFF. When off, no genome is drawn and no
        # reproduction phase runs, so the exchange-only path is byte-identical (parity firewall). It is
        # meaningful only with two goods, so it REQUIRES exchange=True; and a dynamically-born child
        # cannot be granted a trade `model` capability without breaking the scoped-endowment guarantee,
        # so C1 REQUIRES decisions="rule" (nn/llm reproduction is a named later seam).
        self._reproduction = bool(reproduction)
        self._next_aid = n            # monotonic child-id counter → collision-free rng substream keys
        self.births = 0
        # HEURISTIC-BREED + HERDING tier (Stage C2) — OPT-IN, default OFF. `breeds`: "optimizer" (all
        # Optimizer, byte-identical to C1) | "basic" (all Basic) | a fraction in (0,1] = share Basic
        # (rng-selected). `herding` enables the crossover operator (fittest-partner trait copy at
        # `crossover_rate`). Both are meaningful only with the two-good market and the rule valuation, so
        # they REQUIRE exchange=True + decisions="rule". `breed_mutation` (Stage C3) lets a child flip
        # breed at its mutation rate (paper p.10); with it OFF, breed is fixed at construction and evolves
        # only via reproduction/selection (byte-identical to C2). When ON, every agent draws a full latent
        # genome (Optimizers too) so a flip inherits gamma/delta rather than re-drawing.
        self._breeds = breeds
        self._herding = bool(herding)
        self._crossover_rate = float(crossover_rate)
        self._breed_mutation = bool(breed_mutation)
        self._has_basic = not (breeds == "optimizer" or breeds == 0)
        if self._reproduction:
            if not self._exchange:
                raise ValueError(
                    "reproduction=True requires exchange=True — the distributed-GA tier is two-good "
                    "(reservation/reproduction criteria are defined over sugar+spice)."
                )
            if decisions != "rule":
                raise ValueError(
                    "reproduction=True requires decisions='rule' (Stage C1) — a born child would need a "
                    "trade backend capability, contradicting scoped-endowment POLA. nn/llm reproduction "
                    "is a deferred seam."
                )
        # Fail-closed validation of the C2 knobs (consistent with the other constructor guards): breeds
        # must be a known label or a fraction in [0,1]; crossover_rate a probability in [0,1].
        if not (breeds in ("optimizer", "basic") or (isinstance(breeds, (int, float))
                                                     and 0.0 <= float(breeds) <= 1.0)):
            raise ValueError(
                f"breeds must be 'optimizer' | 'basic' | a fraction in [0,1] (got {breeds!r})."
            )
        if not (0.0 <= self._crossover_rate <= 1.0):
            raise ValueError(
                f"crossover_rate must be a probability in [0,1] (got {crossover_rate!r})."
            )
        if self._breed_mutation and not self._reproduction:
            raise ValueError(
                "breed_mutation=True requires reproduction=True — breed flips are applied at "
                "reproduction (there is no other point at which a new breed is realized)."
            )
        if (self._has_basic or self._herding or self._breed_mutation):
            if not self._exchange or decisions != "rule":
                raise ValueError(
                    "breeds!='optimizer', herding=True, and breed_mutation=True require exchange=True "
                    "with decisions='rule' (the Basic breed values by gamma, not an MRS-markup backend)."
                )
        # ADAPTIVE OPERATOR-RATE CONTROLLER (Stage S10) — OPT-IN, default OFF. A population-level meta-
        # controller (a ModelBackend) that, once per `controller_period` ticks, adjusts the mutation-
        # intensity scale `_r_scale` from ABSTRACT population signals. Model-mediated (Invariant I): the
        # MODEL owns the manager and a single ModelAccess; no agent holds it (no capability leakage into
        # the per-agent trade path). `_r_scale` multiplies the mutation DRAW MAGNITUDE only, never the
        # stored heritable `mut_rate`, so `operator_controller=None` (scale 1.0) is byte-identical.
        self._operator_controller = operator_controller
        self._controller_period = max(1, int(controller_period))
        self._r_scale = 1.0
        self.controller_decisions = 0        # population-level H4 marker (distinct from per-agent)
        self.controller_fallbacks = 0
        self._controller_mgr = None
        self._controller_cap = None
        if operator_controller is not None:
            if not (self._reproduction and self._exchange and decisions == "rule"):
                raise ValueError(
                    "operator_controller requires reproduction=True, exchange=True, decisions='rule' "
                    "(it tunes the genetic-algorithm mutation scale over the two-good reproduction tier)."
                )
            from augment.manager import CapabilityManager  # lazy: rule path never pulls augment
            self._controller_mgr = CapabilityManager(operator_controller)
            self._controller_cap = self._controller_mgr.grant("__operator_controller__", budget=llm_budget)
        # AMORTIZED PARAM META-CONTROLLER (Stage S3) — OPT-IN, default OFF. At each birth the MODEL asks
        # this backend ONCE (a model-owned one-shot in _reproduce, AFTER make_child, before endowment) for
        # a bounded adjustment to the child's inherited theta/gamma, fail-closed to normal inheritance.
        # POLA: the cap is MODEL-owned (single reused id + a run-level call BUDGET); the child holds NO
        # cap (no leakage into decide_markup). param_controller=None ⇒ no call ⇒ byte-identical (parity).
        self._param_controller = param_controller
        self._param_mgr = None
        self._param_cap = None
        self.param_controller_decisions = 0     # population-level H4 marker (distinct from per-agent)
        self.param_controller_fallbacks = 0
        if param_controller is not None:
            if not (self._reproduction and self._exchange and decisions == "rule"):
                raise ValueError(
                    "param_controller requires reproduction=True, exchange=True, decisions='rule' "
                    "(it sets a born child's heritable params via a model-owned one-shot)."
                )
            from augment.manager import CapabilityManager  # lazy
            self._param_mgr = CapabilityManager(param_controller)
            self._param_cap = self._param_mgr.grant("__param_controller__", budget=param_controller_budget)
        # DIRECTED MUTATION (Stage S1) — OPT-IN, default "off". At each birth the child's inherited theta
        # is nudged by an operator: "elitist" (deterministic — toward the theta of the living agent with
        # the most living children, a causal reproductive-fitness signal) or "llm" (a model-owned one-shot
        # bounded signed step, fail-closed). The two are the informed and treatment arms of the S4
        # two-control falsification; "off" is byte-identical (parity).
        if directed_mutation not in ("off", "elitist", "llm"):
            raise ValueError(f"directed_mutation must be 'off'|'elitist'|'llm' (got {directed_mutation!r}).")
        self._directed_mutation = directed_mutation
        self._mut_mgr = None
        self._mut_cap = None
        self._elitist_theta = None          # cached per _reproduce tick (elitist target)
        self.directed_mut_decisions = 0     # population-level H4 marker (llm arm)
        self.directed_mut_fallbacks = 0
        if directed_mutation != "off":
            if not (self._reproduction and self._exchange and decisions == "rule"):
                raise ValueError(
                    "directed_mutation requires reproduction=True, exchange=True, decisions='rule'."
                )
            if directed_mutation == "llm":
                if mutation_controller is None:
                    raise ValueError("directed_mutation='llm' needs a mutation_controller backend.")
                from augment.manager import CapabilityManager  # lazy
                self._mut_mgr = CapabilityManager(mutation_controller)
                self._mut_cap = self._mut_mgr.grant("__mutation_controller__", budget=mutation_budget)
        # POLICY BREED (Stage S2, @security-cleared bounded-DSL) — OPT-IN, default OFF. Agents move by an
        # evolved WEIGHT VECTOR (pure argmax over the scoped candidates); the optional policy_controller
        # LLM-proposes weights ONCE at birth via the model-owned one-shot, fail-closed. NO child cap; per
        # tick the move is pure arithmetic. policy=False ⇒ no policy agents, no weight draws (parity).
        self._policy = bool(policy)
        self._policy_controller = policy_controller
        self._policy_mgr = None
        self._policy_cap = None
        self.policy_proposal_decisions = 0     # population-level H4 marker (S2 llm birth proposal)
        self.policy_proposal_fallbacks = 0
        if self._policy or policy_controller is not None:
            if not (self._reproduction and self._exchange and decisions == "rule"):
                raise ValueError(
                    "policy / policy_controller require reproduction=True, exchange=True, decisions='rule'."
                )
            if policy_controller is not None:
                from augment.manager import CapabilityManager  # lazy
                self._policy_mgr = CapabilityManager(policy_controller)
                self._policy_cap = self._policy_mgr.grant("__policy_controller__", budget=policy_budget)
        if self._exchange:
            if decisions not in ("rule", "nn", "llm"):
                raise ValueError(f"decisions must be 'rule' | 'nn' | 'llm' (got {decisions!r}).")
            if llm_agents:
                raise NotImplementedError(
                    "exchange=True with llm_agents (single-good LLM movement) is not combined here; the "
                    "exchange tier's own decision backend is selected via `decisions`."
                )
            self.field = SugarField(width, height, growback=growback, goods=("sugar", "spice"))
            self._build_two_good_landscape(width, height)
            self._market = Market(self.grid)
            # Trade decision backend (D2 reservation-price lever) — EITHER-OR: `nn` | `llm`. Both ride ONE
            # CapabilityManager (grant/budget/revoke/telemetry). `nn` self-provisions a frozen sklearn
            # policy if no backend is injected; `llm` requires an injected ModelBackend (fail-closed).
            if decisions in ("nn", "llm"):
                trade_backend = backend
                if trade_backend is None:
                    if decisions == "nn":
                        from augment.backends.sklearn_markup_backend import default_markup_backend
                        trade_backend = default_markup_backend(seed=seed)
                    else:
                        raise ValueError(
                            "decisions='llm' needs an injected backend=(ModelBackend); none given "
                            "(fail-closed — a run must never claim an LLM tier while running the rule)."
                        )
                from augment.manager import CapabilityManager  # lazy: rule path never pulls augment
                self._trade_manager = CapabilityManager(trade_backend)
        else:
            self.field = SugarField(width, height, growback=growback)
            self._build_landscape(width, height)
            self._market = None

        # LLM movement tier — OPT-IN, default OFF (single-good only). `llm_agents`: False (all plain Rule M,
        # unchanged) | True (all LLM) | a fraction in (0,1] (that share LLM, rng-selected). When ANY LLM
        # agent exists a `backend` (a `ModelBackend`) MUST be injected: fail-closed, so a misconfigured run
        # can NEVER masquerade as a plain one (adversarial H4). Confinement + harness live inside the
        # injected backend; this model stays backend-agnostic and testable with a stub at zero spend.
        self._llm_agents = llm_agents
        if llm_agents and backend is None:
            raise ValueError(
                "llm_agents is set but no backend was injected — refusing to run plain while claiming "
                "LLM (fail-closed). Pass backend=augmented_goose_backend(...) or a test stub."
            )
        if backend is not None:
            from augment.manager import CapabilityManager  # lazy: plain model never pulls augment
            self._manager = CapabilityManager(backend)
        else:
            self._manager = None
        self.llm_decisions = 0        # H4 telemetry: LLM-decided agent-steps over the run
        self.fallback_decisions = 0   # agent-steps that fell back to the deterministic Rule-M default

        cells = [(x, y) for x in range(width) for y in range(height)]
        self.rng.shuffle(cells)
        if n > len(cells):
            raise ValueError("more agents than cells")

        if self._exchange:
            self._build_two_good_agents(n, cells, vision_max, metabolism_max, spice_metabolism_max,
                                        sugar_min, sugar_max, spice_min, spice_max)
            self.collect("population", lambda m: len(m.agents))
            self.collect("total_sugar", lambda m: sum(ag.good["sugar"] for ag in m.agents))
            self.collect("total_spice", lambda m: sum(ag.good["spice"] for ag in m.agents))
            self.collect("average_price", lambda m: m._market.period_price)
            if self._reproduction:
                # Distributed-GA fitness analogues (paper §"Results"): capital = number of firms/agents
                # (each agent is a unit of capital), Y = total wealth (both goods), TFP A = Y/K, and the
                # mean reproduction ratio θ across the population (tracks the evolving fitness function).
                self.collect("births", lambda m: m.births)
                # `capital` is a deliberate GA-framing ALIAS of `population` (each agent = a unit of
                # capital / a firm); kept as its own named series so the macro reading (K in A=Y/K) is
                # legible alongside the demographic `population` series.
                self.collect("capital", lambda m: len(m.agents))
                self.collect("tfp", lambda m: _total_factor_productivity(m))
                self.collect("mean_theta", lambda m: (
                    sum(ag.theta for ag in m.agents) / len(m.agents)) if m.agents else 0.0)
                # mean mutation rate r across the population. NOTE: informative only when r is HERITABLE —
                # i.e. for the Basic breed (Optimizer children redraw r fresh, so an Optimizer-only run
                # pins mean_r near the draw-distribution mean by construction). Used by the E4 search-
                # dynamics experiment to look for the paper's mutation-rate self-regulation.
                self.collect("mean_r", lambda m: (
                    sum(ag.mut_rate for ag in m.agents) / len(m.agents)) if m.agents else 0.0)
                # mean living-offspring count — per-agent reproductive-fitness telemetry; it is also the
                # herding fitness signal the Basic breed will read in Stage C2.
                self.collect("mean_children", lambda m: (
                    sum(ag.n_children for ag in m.agents) / len(m.agents)) if m.agents else 0.0)
                if self._operator_controller is not None:
                    # S10 telemetry: the meta-controller's current mutation-intensity scale over time.
                    self.collect("r_scale", lambda m: m._r_scale)
            if self._has_basic or self._breed_mutation:
                # Heuristic-breed telemetry: share of the population that is Basic, and the mean Basic
                # reservation ratio gamma (tracks where the heuristic strategy converges). Registered
                # when breed_mutation is on too, since Basics can then appear from an all-Optimizer start.
                self.collect("basic_share", lambda m: (
                    sum(1 for a in m.agents if a.breed == "basic") / len(m.agents)) if m.agents else 0.0)
                self.collect("mean_gamma", lambda m: _mean_gamma(m))
            if self._herding:
                self.collect("herder_share", lambda m: (
                    sum(1 for a in m.agents if a.herder) / len(m.agents)) if m.agents else 0.0)
            return

        for i in range(n):
            vision = self.rng.randint(1, vision_max)
            metabolism = self.rng.randint(1, metabolism_max)
            sugar = self.rng.randint(sugar_min, sugar_max)
            is_llm = self._select_llm(llm_agents)
            cls = (llm_agent_cls or LLMSugarAgent) if is_llm else SugarAgent
            # construct, place (view is bound to position), then endow the scoped view (+ model if LLM).
            a = cls(aid=i, vision=vision, metabolism=metabolism, sugar=sugar, endowment=Endowment())
            self.grid.place(a, cells[i])
            caps = dict(
                sugar=SugarView(self.grid, self.field, a, vision),
                rng=self.rng_substream(i),  # private stream for the rule-M random tie-break (POLA)
            )
            if is_llm:
                # the ONLY added authority: a mediated model handle (budget-bounded, revocable).
                caps["model"] = self._manager.grant(i, budget=llm_budget)
            a.endowment = Endowment(**caps)
            self.add(a)

        self.collect("population", lambda m: len(m.agents))
        self.collect("total_sugar", lambda m: sum(ag.sugar for ag in m.agents))

    def _build_two_good_agents(self, n, cells, vision_max, metabolism_max, spice_metabolism_max,
                               sugar_min, sugar_max, spice_min, spice_max) -> None:
        """Construct the two-good exchange population (used ONLY when exchange=True — separate rng regime
        from the single-good path, which is left byte-identical).

        Parity firewall: the distributed-GA genome (`theta`, `mut_rate`) is drawn ONLY when
        `reproduction=True`, and those draws come AFTER every existing per-agent draw, so with
        reproduction OFF the rng draw order — and therefore every existing exchange test — is untouched.
        The genome draws use each agent's OWN private substream (POLA + cross-process reproducibility),
        not the shared model rng, so they cannot perturb the model-rng sequence either."""
        for i in range(n):
            vision = self.rng.randint(1, vision_max)
            m_sugar = self.rng.randint(1, metabolism_max)
            m_spice = self.rng.randint(1, spice_metabolism_max)
            sugar = self.rng.randint(sugar_min, sugar_max)
            spice = self.rng.randint(spice_min, spice_max)
            is_basic = self._select_basic()          # no model-rng draw unless breeds is a fraction
            theta = mut_rate = delta = 0.0
            gamma = 1.0
            herder, herd_metric = False, "wealth"
            # Genome is drawn only when a GA/heuristic/herding/breed-mutation tier is active; with all off
            # the exchange path draws nothing extra (parity). Draws come from a DISTINCT ("genome", i)
            # substream so they never correlate with the agent's movement rng and never touch model rng.
            weights = None
            if self._reproduction or self._has_basic or self._herding or self._breed_mutation or self._policy:
                sub = self.rng_substream(("genome", i))
                theta = draw_theta(sub)
                mut_rate = draw_mut_rate(sub)
                # gamma/delta drawn for a Basic (it USES them) and, when breed_mutation is on, for an
                # Optimizer too (LATENT — carried so a future flip to Basic inherits accumulated values).
                # With breed_mutation off, an Optimizer draws no gamma/delta → C2 draw order preserved.
                if is_basic or self._breed_mutation:
                    gamma = draw_gamma(sub)
                    delta = draw_delta(sub)
                if self._herding:                     # initial herder mix (spreads later via inheritance)
                    herder = sub.random() < 0.5
                    herd_metric = "children" if sub.random() < 0.5 else "wealth"
                if self._policy:                      # S2: initial movement-policy weight genome
                    weights = draw_weights(sub)
            if self._policy:
                a = PolicyTwoGoodAgent(aid=i, vision=vision, metabolism_sugar=m_sugar,
                                       metabolism_spice=m_spice, sugar=sugar, spice=spice,
                                       endowment=Endowment(), theta=theta, mut_rate=mut_rate,
                                       herder=herder, herd_metric=herd_metric, weights=weights)
            elif is_basic:
                a = BasicTwoGoodAgent(aid=i, vision=vision, metabolism_sugar=m_sugar,
                                      metabolism_spice=m_spice, sugar=sugar, spice=spice,
                                      endowment=Endowment(), theta=theta, mut_rate=mut_rate,
                                      gamma=gamma, delta=delta, herder=herder, herd_metric=herd_metric)
            else:
                a = TwoGoodSugarAgent(aid=i, vision=vision, metabolism_sugar=m_sugar,
                                      metabolism_spice=m_spice, sugar=sugar, spice=spice,
                                      endowment=Endowment(), theta=theta, mut_rate=mut_rate,
                                      gamma=gamma, delta=delta,   # latent for Optimizers (breed_mutation)
                                      herder=herder, herd_metric=herd_metric)
            self.grid.place(a, cells[i])
            caps = dict(
                resource=ResourceView(self.grid, self.field, a, vision),
                rng=self.rng_substream(i),
            )
            if self._trade_manager is not None:
                # The ONLY added authority for the trade tier: a mediated model handle (budget-bounded,
                # revocable). Its use is confined to the reservation-price (D2) markup; the model still
                # owns matching + settlement (Invariant I).
                caps["model"] = self._trade_manager.grant(i, budget=self._trade_budget)
            a.endowment = Endowment(**caps)
            self.add(a)

    def _select_llm(self, llm_agents: object) -> bool:
        """Per-agent LLM selection. `False`/0 → no draw (plain rng stream preserved, byte-identical);
        `True`/1 → all LLM (no draw); a fraction in (0,1) → a Bernoulli draw from the model rng."""
        if llm_agents is False or llm_agents == 0:
            return False
        if llm_agents is True or llm_agents == 1:
            return True
        return self.rng.random() < float(llm_agents)

    def _select_basic(self) -> bool:
        """Per-agent breed selection (mirrors `_select_llm`). `breeds="optimizer"`/0 → no draw (byte-
        identical); `"basic"`/1 → all Basic (no draw); a fraction in (0,1) → a model-rng Bernoulli draw."""
        b = self._breeds
        if b == "optimizer" or b == 0:
            return False
        if b == "basic" or b == 1:
            return True
        return self.rng.random() < float(b)

    def _build_landscape(self, width: int, height: int) -> None:
        peaks = ((round(0.70 * width), round(0.30 * height)),
                 (round(0.30 * width), round(0.70 * height)))
        for x in range(width):
            for y in range(height):
                cap = 0
                for px, py in peaks:
                    d = ((x - px) ** 2 + (y - py) ** 2) ** 0.5
                    for radius, ring_cap in self._RINGS:
                        if d <= radius:
                            cap = max(cap, ring_cap)
                            break
                self.field.set_capacity((x, y), cap)

    def _build_two_good_landscape(self, width: int, height: int) -> None:
        """Two OPPOSED pairs of peaks (Epstein & Axtell ch. 4): sugar NE/SW, spice NW/SE — so the two
        goods are spatially anti-correlated and gains from trade are geographically structured."""
        good_peaks = {
            "sugar": ((round(0.70 * width), round(0.30 * height)),
                      (round(0.30 * width), round(0.70 * height))),
            "spice": ((round(0.30 * width), round(0.30 * height)),
                      (round(0.70 * width), round(0.70 * height))),
        }
        for good, peaks in good_peaks.items():
            for x in range(width):
                for y in range(height):
                    cap = 0
                    for px, py in peaks:
                        d = ((x - px) ** 2 + (y - py) ** 2) ** 0.5
                        for radius, ring_cap in self._RINGS:
                            if d <= radius:
                                cap = max(cap, ring_cap)
                                break
                    self.field.set_capacity((x, y), cap, good)

    def _reap(self) -> None:
        dead = [a for a in self.agents if not a.alive]
        for a in dead:
            self.grid.remove(a)
        if dead:
            self.agents = [a for a in self.agents if a.alive]

    def step(self) -> None:
        self.field.grow()                          # Rule G
        self.scheduler.step(self.agents, self.rng)  # Rule M (per agent: move + harvest)
        if self._exchange:
            # Trade tier: each augmented agent decides its reservation markup ONCE (from own state + the
            # PUBLIC previous-period price), then Rule T (trade), then metabolism/death — trade BEFORE
            # metabolism so agents can trade to survive. The model-owned Market does all matching +
            # settlement (Invariant I); agents only ever quote from their own state.
            if self._trade_manager is not None:
                public_price = self._market.period_price   # previous tick's public gmean (nan on tick 1)
                for a in self.agents:
                    if a.alive:
                        a.decide_markup(public_price)
            self._market.run([a for a in self.agents if a.alive], self.rng)
            if self._trade_manager is not None:
                # H4 telemetry: tally whether the backend actually decided each agent's reservation.
                for a in self.agents:
                    if getattr(a, "decided_by", None) is not None:
                        if a.decided_by == "llm":
                            self.trade_backend_decisions += 1
                        else:
                            self.trade_fallback_decisions += 1
                        a.decided_by = None
            if self._herding:
                self._herd()               # crossover (= herding) — model-mediated, after trade
            if self._has_basic:
                for a in self.agents:      # Basic end-of-period preference adjustment (Δγ via δ)
                    if a.alive and a.breed == "basic":
                        a.reservation_check()
            for a in self.agents:
                if a.alive:
                    a.pay_metabolism(self._survival_rule)
        if self._manager is not None:
            # H4 telemetry: tally who decided this tick (once per acting LLM agent), then reset the marker.
            for a in self.agents:
                if isinstance(a, LLMSugarAgent) and a.decided_by is not None:
                    if a.decided_by == "llm":
                        self.llm_decisions += 1
                    else:
                        self.fallback_decisions += 1
                    a.decided_by = None
        if self._operator_controller is not None and self.ticks % self._controller_period == 0:
            self._control_operators()  # S10: population-level mutation-scale meta-controller
        self._reap()                   # remove the starved FIRST, so cells freed by death this tick
        if self._reproduction:         # are available birth cells (a dead-but-unreaped neighbour must
            self._reproduce()          # not block a fertile agent's birth). Children born here are
        self.ticks += 1                # alive and are not reaped until a later tick.
        self._record()

    def _control_operators(self) -> None:
        """S10 — MODEL-MEDIATED adaptive operator-rate control. Once per window, build an ABSTRACT
        population signal (no Sugarscape surface) and ask the model-owned controller backend for a
        bounded adjustment to `_r_scale` (the mutation-intensity scale), fail-closed to unchanged. The
        MODEL owns the capability; no agent holds it (no leakage into the per-agent trade path)."""
        from models.sugarscape_control import encode_population_signal, decide_operator_scale
        pop = len(self.agents)
        cap_series = self.data("capital") if "capital" in self._collectors else self.data("population")
        capital_delta = (cap_series[-1] - cap_series[-2]) if len(cap_series) >= 2 else 0.0
        thetas = [a.theta for a in self.agents]
        diversity = (max(thetas) - min(thetas)) if len(thetas) > 1 else 0.0
        signal = encode_population_signal(pop, capital_delta, diversity, self.births)
        self._r_scale, decided_by = decide_operator_scale(self._controller_cap, signal, self._r_scale)
        if decided_by == "llm":
            self.controller_decisions += 1
        else:
            self.controller_fallbacks += 1

    def _reproduce(self) -> None:
        """Distributed-GA reproduction phase (Stage C1) — MODEL-MEDIATED (Invariant I).

        The paper models market growth as asexual firm reproduction: an agent that has EXCEEDED its
        reproduction criteria in both goods spawns a child, gives it HALF of each criterion (a
        parent-debited transfer — goods are conserved), and passes on its `theta` with mutation. Here
        the MODEL performs every step: it reads each parent's own-state eligibility (`can_reproduce`),
        finds an empty von-Neumann birth cell, computes the child genome from the PARENT's private
        substream, debits the parent, and constructs + places + endows the child. A parent never
        spawns, reads another agent, or mints a capability — its whole role is reporting eligibility
        and holding its own genome.

        Determinism/parity: iterate a SNAPSHOT taken before any birth (children are appended but do not
        act or reproduce until the next tick); a parent that starved this tick does not reproduce; all
        child-creation randomness comes from the parent's substream, so seeded runs are reproducible and
        reproduction=False is byte-identical (this method never runs)."""
        if self._directed_mutation == "elitist":    # S1: cache the elitist target once per tick (O(pop))
            self._elitist_theta = self._fittest_theta()
        for parent in list(self.agents):            # snapshot — never iterate the list we append to
            if not parent.can_reproduce():
                continue
            here = self.grid.position_of(parent)
            empties = [c for c in self.grid.neighbourhood(here, radius=1, moore=False)
                       if self.grid.occupant(c) is None]
            if not empties:
                continue                            # no room to place a child this tick
            rng = parent.cap("rng")                 # ALL child-creation draws from the parent's stream
            birth_cell = empties[0] if len(empties) == 1 else rng.choice(empties)
            crit = parent.reproduction_criteria()
            gift = {g: crit[g] / 2.0 for g in parent.good}          # child gets half each criterion
            gift["sugar"] = int(gift["sugar"])                      # sugar is integer (conserved exactly)
            for g in parent.good:                                   # parent-debited transfer (Invariant I)
                parent.good[g] -= gift[g]
            parent.sugar = parent.good["sugar"]
            child_aid = self._next_aid
            self._next_aid += 1
            # Breed-agnostic child construction: the parent's own `make_child` inherits+mutates the
            # traits its breed carries (Optimizer: theta only, r fresh — byte-identical to Stage C1;
            # Basic: theta/gamma/delta/r). `self._herding` gates the extra Boolean-inheritance draws.
            child = parent.make_child(child_aid, gift, rng, self._herding, self._breed_mutation,
                                      self._r_scale)
            if self._param_controller is not None:
                self._apply_param_controller(child)   # S3: model-owned one-shot, AFTER make_child
            if self._directed_mutation != "off":
                self._apply_directed_mutation(child)   # S1: elitist / llm directed mutation of theta
            if self._policy_controller is not None and child.breed == "policy":
                self._apply_policy_controller(child)   # S2: model-owned birth weight proposal
            self.grid.place(child, birth_cell)
            # POLA: the child reaches the world ONLY through a scoped ResourceView + its own private rng
            # substream (keyed on its unique id) — the same endowment the model mints for gen-0 agents,
            # and no more. It never holds the field, the grid, the model, or a trade capability.
            child.endowment = Endowment(
                resource=ResourceView(self.grid, self.field, child, parent.vision),
                rng=self.rng_substream(child_aid),
            )
            self.add(child)
            parent.n_children += 1
            self.births += 1

    def _apply_param_controller(self, child) -> None:
        """S3 — MODEL-MEDIATED born-child parameter one-shot. Ask the model-owned param backend for a
        bounded integer adjustment (fail-closed to 0 = no change) and apply it multiplicatively to the
        child's inherited `theta` (and `gamma` for a Basic child), clamped to legal ranges. The MODEL
        holds the capability; the child holds none. Runs AFTER `make_child`, so the parent-rng draw order
        is untouched (parity when off). A run-level call budget caps total calls across all births."""
        from models.sugarscape_control import decide_birth_adjustment
        steps, step = 5, 0.1
        ctx = ("Set a firm's reproduction threshold. Reply with an integer in "
               f"[-{steps}, {steps}] (negative lowers it, positive raises it; each step ~{int(step*100)}%). "
               f"Own state: sugar={child.good['sugar']}, spice={child.good['spice']:.3g}, "
               f"theta={child.theta:.3g}.")
        value, decided_by = decide_birth_adjustment(self._param_cap, ctx, -steps, steps)
        if decided_by == "llm":
            self.param_controller_decisions += 1
            child.theta = max(THETA_MIN, min(THETA_MAX, child.theta * (1.0 + step * value)))   # bounded to legal θ
            if child.breed == "basic":
                child.gamma = max(1e-6, child.gamma * (1.0 + step * value))
        else:
            self.param_controller_fallbacks += 1

    def _fittest_theta(self):
        """S1 elitist target: the `theta` of the living agent with the most LIVING CHILDREN (realized
        reproductive success — a causal fitness signal for a reproduction-ratio trait, unlike wealth).
        Deterministic tie-break: lowest `aid`. Returns None when no agent has reproduced yet (degenerate
        → the elitist nudge is a no-op), so early die-off cannot make it a random target."""
        reproducers = [a for a in self.agents if a.alive and a.n_children > 0]
        if not reproducers:
            return None
        best = max(reproducers, key=lambda a: (a.n_children, -a.aid))
        return best.theta

    def _apply_directed_mutation(self, child) -> None:
        """S1 — nudge the child's inherited `theta` at birth (bounded to [1.25, 5]). 'elitist': a
        deterministic step toward `_elitist_theta` (the informed, non-LLM control). 'llm': a model-owned
        one-shot bounded signed step (the treatment arm), fail-closed to no change. MODEL-mediated; the
        child holds no capability."""
        step = 0.2
        if self._directed_mutation == "elitist":
            target = self._elitist_theta
            if target is not None:
                child.theta = max(THETA_MIN, min(THETA_MAX, child.theta + step * (target - child.theta)))
        elif self._directed_mutation == "llm":
            from models.sugarscape_control import decide_birth_adjustment
            steps = 5
            ctx = ("Adjust a firm's reproduction threshold for its offspring. Reply with an integer in "
                   f"[-{steps}, {steps}]. Own state: sugar={child.good['sugar']}, "
                   f"spice={child.good['spice']:.3g}, theta={child.theta:.3g}.")
            value, decided_by = decide_birth_adjustment(self._mut_cap, ctx, -steps, steps)
            if decided_by == "llm":
                self.directed_mut_decisions += 1
                child.theta = max(THETA_MIN, min(THETA_MAX, child.theta * (1.0 + (step / steps) * value)))
            else:
                self.directed_mut_fallbacks += 1

    def _apply_policy_controller(self, child) -> None:
        """S2 — MODEL-OWNED birth-time weight proposal for a Policy child. For each weight the model asks
        the policy backend for ONE bounded integer step via the disciplined `request_value` seam (reusing
        the existing single-int parser — no new multi-int parser, per @security I7) and applies it as a
        signed, clamped adjustment (I3). Any refusal/parse-failure → that weight keeps its inherited value
        (fail-closed, I4). The child holds NO capability (I5); this is the only backend touch — per tick
        the move is pure arithmetic over the child's own weights."""
        from models.sugarscape_control import decide_birth_adjustment
        from models.sugarscape_genetics import WEIGHT_BOUND
        steps, step = 5, 0.3
        any_llm = False
        for k, feat in enumerate(POLICY_FEATURES):
            ctx = (f"Set the movement weight for feature '{feat}'. Reply with an integer in "
                   f"[-{steps}, {steps}] (each step ~{step}). Current weights={ [round(w,2) for w in child.weights] }.")
            value, decided_by = decide_birth_adjustment(self._policy_cap, ctx, -steps, steps)
            if decided_by == "llm":
                any_llm = True
                child.weights[k] = max(-WEIGHT_BOUND, min(WEIGHT_BOUND, child.weights[k] + step * value))
        if any_llm:
            self.policy_proposal_decisions += 1
        else:
            self.policy_proposal_fallbacks += 1

    def _herd(self) -> None:
        """Crossover phase (Stage C2) = HERDING — MODEL-MEDIATED (Invariant I).

        The paper's crossover: a herding agent copies (at `crossover_rate` k) the traits of the fittest
        trade partner it has met, still alive (p.12). Here the MODEL does the touching-of-another-agent:
        it reads each living neighbour's OWN-state fitness/traits, maintains each herder's tracked-best
        as a SNAPSHOT (id + fitness + trait dict — never a live reference), refreshes or drops that
        snapshot by liveness, and then calls the herder's `apply_crossover`, which copies from the
        snapshot into the herder's OWN genome. No agent reads or writes another agent's live genome.

        Determinism/parity: herding OFF ⇒ this never runs ⇒ byte-identical. Each copy draws from a
        per-agent, per-tick substream keyed `("herd", aid, ticks)`, so it is reproducible and advances
        every tick without shared state."""
        id_to_agent = {a.aid: a for a in self.agents if a.alive}
        for h in self.agents:
            if not h.alive or not h.herder:
                continue
            best = h.best_partner
            # Refresh the tracked-best from the live agent if it survives; drop it if it died.
            if best is not None:
                live = id_to_agent.get(best["aid"])
                best = None if live is None or live is h else {
                    "aid": live.aid, "fitness": live.herd_fitness(), "traits": live.trait_snapshot()}
            # Consider current von-Neumann neighbours; adopt a strictly fitter one.
            here = self.grid.position_of(h)
            for cell in self.grid.neighbourhood(here, radius=1, moore=False):
                occ = self.grid.occupant(cell)
                if occ is None or occ is h or not getattr(occ, "alive", False):
                    continue
                f = occ.herd_fitness()
                if best is None or f > best["fitness"]:
                    best = {"aid": occ.aid, "fitness": f, "traits": occ.trait_snapshot()}
            h.best_partner = best
            if best is not None:
                rng = self.rng_substream(("herd", h.aid, self.ticks))
                h.apply_crossover(best["traits"], self._crossover_rate, rng)

    def fallback_rate(self) -> float:
        """Share of LLM-agent decisions that fell back to Rule M (0.0 when no LLM decisions yet)."""
        total = self.llm_decisions + self.fallback_decisions
        return (self.fallback_decisions / total) if total else 0.0

    def assert_llm_ran(self) -> None:
        """H4 detector — if the LLM tier is configured but produced ZERO llm-decided steps, the run
        silently fell back to Rule M. Delegates to the single-source generalized detector
        `augment.validity.assert_tier_ran` (S4), so the H4 logic lives in one place."""
        from augment.validity import assert_tier_ran  # lazy: rule path never pulls augment
        assert_tier_ran(self.llm_decisions, self._manager is not None, tier="LLM-movement")

    def trade_fallback_rate(self) -> float:
        """Share of trade-tier reservation decisions that fell back to the rule MRS (0.0 when none yet)."""
        total = self.trade_backend_decisions + self.trade_fallback_decisions
        return (self.trade_fallback_decisions / total) if total else 0.0

    def assert_trade_backend_ran(self) -> None:
        """H4 detector for the trade tier — delegates to the single-source `augment.validity`
        detector (S4), so all H4 logic lives in one place."""
        from augment.validity import assert_tier_ran  # lazy: rule path never pulls augment
        assert_tier_ran(self.trade_backend_decisions, self._trade_manager is not None,
                        tier="trade-backend")


def mean_welfare(model: "SugarscapeModel") -> float:
    """Mean Cobb-Douglas welfare of the surviving two-good population (0.0 if none / single-good)."""
    ws = [cobb_douglas_welfare(a.good["sugar"], a.good["spice"],
                               a.metabolism2["sugar"], a.metabolism2["spice"])
          for a in model.agents if hasattr(a, "good")]
    return sum(ws) / len(ws) if ws else 0.0


def _total_factor_productivity(model: "SugarscapeModel") -> float:
    """The paper's fitness analogue A = Y/K (§"Total Factor Productivity"): each agent is a unit of
    capital (K = population), Y = total wealth across both goods. Returns wealth-per-capital; 0 when the
    population is empty. Used only as distributed-GA telemetry (reproduction=True)."""
    agents = model.agents
    if not agents:
        return 0.0
    y = sum(ag.good["sugar"] + ag.good["spice"] for ag in agents if hasattr(ag, "good"))
    return y / len(agents)


def _mean_gamma(model: "SugarscapeModel") -> float:
    """Mean Basic reservation ratio `gamma` across the living Basic agents (0.0 if none). Distributed-GA
    telemetry for the heuristic breed (Stage C2)."""
    gammas = [a.gamma for a in model.agents if getattr(a, "breed", None) == "basic"]
    return sum(gammas) / len(gammas) if gammas else 0.0


def compare_trade_backend_to_rule(seed: int = 0, decisions: str = "nn", backend: object = None,
                                  n: int = 200, steps: int = 40, **model_kwargs) -> dict:
    """Degradation / mechanism guard (SEPARATE-MARKET A/B, adversarial C3/C7). Run the exchange model
    twice from the SAME seed — once with `decisions='rule'`, once with the `nn`/`llm` backend — in
    ISOLATED markets (so a backend's direct effect is not confounded by shared-price contamination), and
    return the welfare / survival / price deltas. A NEGATIVE `welfare_delta` means the backend is
    *degrading* the outcome versus the deterministic control — surface it, do not ship it silently.

    This is necessary, NOT sufficient (adversarial C7): it measures a scalar outcome, not mechanistic
    validity. Pair it with domain judgement about *why* a delta appears."""
    rule = SugarscapeModel(n=n, seed=seed, exchange=True, decisions="rule", **model_kwargs).run(steps)
    aug = SugarscapeModel(n=n, seed=seed, exchange=True, decisions=decisions, backend=backend,
                          **model_kwargs).run(steps)

    def _last_price(m):
        series = [p for p in m.data("average_price") if not math.isnan(p)]
        return series[-1] if series else float("nan")

    return {
        "rule_population": rule.data("population")[-1],
        "aug_population": aug.data("population")[-1],
        "rule_mean_welfare": mean_welfare(rule),
        "aug_mean_welfare": mean_welfare(aug),
        "welfare_delta": mean_welfare(aug) - mean_welfare(rule),
        "rule_final_price": _last_price(rule),
        "aug_final_price": _last_price(aug),
        "aug_trade_fallback_rate": aug.trade_fallback_rate(),
    }


def gini(values: list[float]) -> float:
    """Gini coefficient of a list of non-negative wealth values (0 = equal, ->1 = concentrated)."""
    xs = sorted(v for v in values)
    n = len(xs)
    total = sum(xs)
    if n == 0 or total == 0:
        return 0.0
    cum = 0.0
    for i, x in enumerate(xs, start=1):
        cum += i * x
    # Standard ordered-sample Gini.
    return (2.0 * cum) / (n * total) - (n + 1.0) / n


if __name__ == "__main__":
    m = SugarscapeModel(n=400, seed=42).run(150)
    pop = m.data("population")
    wealth = [a.sugar for a in m.agents]
    print(f"population: start={pop[0]} peak={max(pop)} final={pop[-1]} "
          f"min_after_dieoff={min(pop)}")
    print(f"carrying capacity (final plateau) ~= {pop[-1]}")
    print(f"final Gini (surviving wealth) = {gini(wealth):.3f}")
