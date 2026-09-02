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

    __slots__ = ("good", "metabolism2", "decided_by", "decide_reason")

    def __init__(self, aid, vision, metabolism_sugar, metabolism_spice, sugar, spice, endowment) -> None:
        # `vision` + `sugar`/`alive` come from SugarAgent; `metabolism` (int) kept as sugar metabolism so
        # inherited helpers stay valid, and `good`/`metabolism2` carry the two-good state.
        super().__init__(aid=aid, vision=vision, metabolism=metabolism_sugar, sugar=sugar,
                         endowment=endowment)
        self.good = {"sugar": sugar, "spice": spice}
        self.metabolism2 = {"sugar": metabolism_sugar, "spice": metabolism_spice}
        self.decided_by = None
        self.decide_reason = None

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
        """The reservation valuation the Market uses for this agent. Rule tier: the raw MRS. This is the
        seam a Stage-B `nn`/`llm` policy overrides (a bounded markup via `request_value`), fail-closed to
        this rule value."""
        return self.mrs()

    def propose_quote(self) -> float:
        return self.reservation_mrs()

    def pay_metabolism(self, survival_rule: str = "either") -> None:
        self.good["sugar"] -= self.metabolism2["sugar"]
        self.good["spice"] -= self.metabolism2["spice"]
        self.sugar = self.good["sugar"]   # keep the inherited `sugar` mirror in sync (telemetry/gini)
        starved = (self.good["sugar"] < 0 or self.good["spice"] < 0) if survival_rule == "either" \
            else (self.good["sugar"] < 0 and self.good["spice"] < 0)
        if starved:
            self.alive = False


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
        """Retrade unit-by-unit at the geometric-mean price until MRS cross or holdings bind. Returns
        whether any unit traded. The MODEL performs every mutation; neither agent touches the other."""
        did = False
        for _ in range(self.max_units_per_pair):
            ma, mb = a.propose_quote(), b.propose_quote()
            if not (ma > mb or mb > ma):          # equal (or both non-finite-equal) → no gains
                break
            buyer, seller = (a, b) if ma > mb else (b, a)
            price = math.sqrt(buyer.reservation_mrs() * seller.reservation_mrs())
            # Legality (Invariant I): seller must have a sugar unit, buyer must afford `price` spice,
            # and neither may go negative. Enforced by the MODEL, not trusted to the agents.
            if seller.good["sugar"] < 1 or buyer.good["spice"] < price:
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
                 survival_rule: str = "either") -> None:
        super().__init__(seed=seed, scheduler=RandomActivation())
        self.grid = Grid(width, height, torus=True)

        # EXCHANGE tier — OPT-IN, default OFF. When off, the construction below is the LITERAL single-good
        # path (byte-identical, adversarial C2 parity firewall). When on, a two-good landscape + market are
        # built and a sibling `TwoGoodSugarAgent` is used, so the single-good agent/rng draw order is never
        # touched. Stage A supports `decisions="rule"` only; `nn`/`llm` trade backends are Stage B.
        self._exchange = bool(exchange)
        self._decisions = decisions
        self._survival_rule = survival_rule
        if self._exchange:
            if decisions != "rule":
                raise NotImplementedError(
                    f"decisions={decisions!r} is a Stage-B trade backend; Stage A implements 'rule' only."
                )
            if llm_agents:
                raise NotImplementedError(
                    "exchange=True with llm_agents (single-good LLM movement) is not combined in Stage A."
                )
            self.field = SugarField(width, height, growback=growback, goods=("sugar", "spice"))
            self._build_two_good_landscape(width, height)
            self._market = Market(self.grid)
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
        from the single-good path, which is left byte-identical)."""
        for i in range(n):
            vision = self.rng.randint(1, vision_max)
            m_sugar = self.rng.randint(1, metabolism_max)
            m_spice = self.rng.randint(1, spice_metabolism_max)
            sugar = self.rng.randint(sugar_min, sugar_max)
            spice = self.rng.randint(spice_min, spice_max)
            a = TwoGoodSugarAgent(aid=i, vision=vision, metabolism_sugar=m_sugar,
                                  metabolism_spice=m_spice, sugar=sugar, spice=spice,
                                  endowment=Endowment())
            self.grid.place(a, cells[i])
            a.endowment = Endowment(
                resource=ResourceView(self.grid, self.field, a, vision),
                rng=self.rng_substream(i),
            )
            self.add(a)

    def _select_llm(self, llm_agents: object) -> bool:
        """Per-agent LLM selection. `False`/0 → no draw (plain rng stream preserved, byte-identical);
        `True`/1 → all LLM (no draw); a fraction in (0,1) → a Bernoulli draw from the model rng."""
        if llm_agents is False or llm_agents == 0:
            return False
        if llm_agents is True or llm_agents == 1:
            return True
        return self.rng.random() < float(llm_agents)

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
            # Rule T (trade), then metabolism/death — trade BEFORE metabolism so agents can trade to
            # survive. The model-owned Market does all matching + settlement (Invariant I); agents only
            # quoted from their own state.
            self._market.run([a for a in self.agents if a.alive], self.rng)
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
        self._reap()                                # remove the starved
        self.ticks += 1
        self._record()

    def fallback_rate(self) -> float:
        """Share of LLM-agent decisions that fell back to Rule M (0.0 when no LLM decisions yet)."""
        total = self.llm_decisions + self.fallback_decisions
        return (self.fallback_decisions / total) if total else 0.0

    def assert_llm_ran(self) -> None:
        """H4 detector — if the LLM tier is configured but produced ZERO llm-decided steps, the run
        silently fell back to Rule M (misconfigured / unwired / always-failing backend). Raise, don't
        hide: a green plain-model result must never be mistaken for a working LLM run."""
        if self._manager is not None and self.llm_decisions == 0:
            raise AssertionError(
                "no LLM decisions occurred though llm_agents is set — the LLM tier silently fell back to "
                "Rule M (check the injected backend / model config). See adversarial H4."
            )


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
