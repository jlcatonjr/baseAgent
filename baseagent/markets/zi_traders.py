"""Zero-Intelligence Traders (Gode & Sunder 1993) on the baseAgent POLA core.

Reproduces the central Gode-Sunder result: **ZI-C** (Zero-Intelligence-Constrained) traders in a
**continuous double auction (CDA)** — agents that post *random* prices, subject only to a no-loss
budget constraint (a buyer never bids above its redemption value; a seller never asks below its
cost) — nonetheless drive the market to **high allocative efficiency** and transaction prices that
**converge toward the competitive-equilibrium (CE) price**. The intelligence lives in the market
institution (the CDA + the budget constraint), not in the traders.

    Gode, D. K., & Sunder, S. (1993). "Allocative Efficiency of Markets with Zero-Intelligence
    Traders: Market as a Partial Substitute for Individual Rationality." Journal of Political
    Economy 101(1), 119-137.

POLA / capability structure (doc 01, `baseagent/capability.py`)
--------------------------------------------------------------
A `ZITrader` is a *plain* agent (trusted, native, no LLM augmentation). It is ENDOWED with exactly:

  * a `MarketHandle` capability  — post_bid / post_ask + observe best bid/ask + read the ceiling +
                                   check its own fill. It does NOT expose the order book, the market
                                   object, other traders, or anyone's private value/cost.
  * an `rng` (`RNGStream`)        — its private randomness (reproducibility + POLA for stochasticity).
  * its own private valuation     — the buyer's redemption VALUE or the seller's COST, held as agent
                                    state, never surfaced to the market or to other agents.

A trader therefore CANNOT touch the order book directly, CANNOT see another trader's private value,
and CANNOT reach the model — it acts only through the handle it was granted. The `Market` (order
book) and the `MarketHandle` capability are defined HERE, not in `baseagent/`, so this example never
edits the frozen core (avoids conflicts with sibling model builders).

Honest ceiling (doc 01 §2 / §8): this POLA is discipline + trust in Python, not a runtime boundary —
plain agents are trusted modeler code. Nothing here claims otherwise.

Script mode (experimental since 1.2): `ZIMarketModel(..., llm_prompt="script", llm_script={...})` hands each LLM
trader the `zi.quote` script card (`augment.script`): `quote_price`'s source, its inputs, the payoff `_settle`.

Opt-in LLM tier (default OFF): `ZIMarketModel(llm_agents=…, backend=…)` endows some/all traders as
`LLMTrader`, whose posted PRICE is a mediated LLM choice via `request_value` over the no-loss range
(`[1,value]` buyer / `[cost,ceiling]` seller). Because an out-of-range answer fails closed to the ZI
random price, the LLM can never bid above its value or ask below its cost — the market's core invariant
stays model-enforced. With `llm_agents=False` (default) `ZITrader` is exactly the plain agent above.
Opt-in no-substitution (since 1.2): `llm_on_unusable="no_quote"` makes a prose `LLMTrader` post nothing on an
unusable reply (no random price, no draw from its stream; recorded `decided_by="none"` with the reason). The
default, `"default"`, keeps the fail-closed ZI random price above. Under `llm_on_unusable="no_quote"`, declines can
trigger the default quiet stop, so period length depends on the LLM failure rate; report stop and ticks alongside
efficiency.

Period rules (since 1.2; default `period_rules=None`, the rules above unchanged). `run_period` stops after
`quiescence` tradeless ticks only when the book is also empty, and books a resting order's fill on its owner's next
`step`, so a fill made after its owner's last step in a period capped by `max_ticks` is never booked (the `zi.quote`
card's payoff note does not hold at that boundary). `period_rules="booked"` stops after `quiescence` tradeless ticks
whatever the book (it expires with the period) and books every outstanding fill at the end of the period
(`late_bookings`). `llm_membership="substream"` draws each trader's fractional LLM membership from its own
`("llm", aid)` substream instead of the model stream. Both are Python-only: the ports, the Wasm demo host and
`wasm_cda_draw_parity.py` implement the defaults only (`ports/README.md`).

Run:  python3 -m baseagent.markets.zi_traders       (prints efficiency + CE-vs-realized price)
Test: python3 tests/test_zi_traders.py
"""
from __future__ import annotations

import baseagent.markets  # noqa: F401  (the parent package, named so that a static import reader reaches it)

from baseagent import Agent, Capability, Endowment, Model, RandomActivation
from ..script_mode import ScriptModeMixin, script_options_from


# ---------------------------------------------------------------------------------------------
# The market institution (order book) — owned by the MODEL, never handed to an agent directly.
# ---------------------------------------------------------------------------------------------
class Market:
    """A continuous double auction order book (single outstanding bid + single outstanding ask).

    This is the *authority-bearing world object*. Agents never hold it; the model wraps it in a
    per-agent `MarketHandle` capability. It records only prices and *which* agents were filled —
    it never learns any trader's private value or cost (surplus is computed by each trader from
    its own private valuation, keeping values confined to their owner).

    Matching rule (Gode-Sunder CDA): a newly posted bid that crosses the standing ask executes at
    the STANDING ask price; a newly posted ask that crosses the standing bid executes at the
    STANDING bid price. On execution both sides are filled and the book clears. A non-crossing
    order updates the book only if it improves it (raises the bid / lowers the ask).
    """

    def __init__(self, ceiling: int) -> None:
        self.ceiling = ceiling
        self.reset_period()

    def reset_period(self) -> None:
        """Start a new period: empty the book, the fills and the transaction prices."""
        self.best_bid: tuple[int, object] | None = None   # (price, buyer)
        self.best_ask: tuple[int, object] | None = None   # (price, seller)
        self._fills: dict[object, int] = {}               # agent.aid -> execution price (stable key:
        #   NOT id(agent) — once endogenous exit lets agents be GC'd, CPython recycles id(), so a later
        #   spawned agent could collide with a dead one's fill and be misattributed surplus. aid is a
        #   unique, stable integer per trader. (Reconciliation R2.B(i).)
        self.transactions: list[int] = []                 # execution prices, in order

    # -- reads the handle exposes (prices only; no identities, no valuations) --------------------
    def best_bid_price(self) -> int | None:
        """The standing bid's price, or None when no bid stands."""
        return None if self.best_bid is None else self.best_bid[0]

    def best_ask_price(self) -> int | None:
        """The standing ask's price, or None when no ask stands."""
        return None if self.best_ask is None else self.best_ask[0]

    def fill_for(self, agent: object) -> int | None:
        """The execution price at which `agent` was filled this period, or None."""
        return self._fills.get(agent.aid)

    # -- order submission (invoked only via a MarketHandle bound to `agent`) ---------------------
    def submit_bid(self, agent: object, price: int) -> int | None:
        """Post a buyer's bid. Returns the execution price if it trades now, else None."""
        if self.best_ask is not None and price >= self.best_ask[0]:
            exec_price = self.best_ask[0]                  # execute at the STANDING ask
            seller = self.best_ask[1]
            self._execute(buyer=agent, seller=seller, price=exec_price)
            return exec_price
        if self.best_bid is None or price > self.best_bid[0]:
            self.best_bid = (price, agent)                 # improve the book
        return None

    def submit_ask(self, agent: object, price: int) -> int | None:
        """Post a seller's ask. Returns the execution price if it trades now, else None."""
        if self.best_bid is not None and price <= self.best_bid[0]:
            exec_price = self.best_bid[0]                  # execute at the STANDING bid
            buyer = self.best_bid[1]
            self._execute(buyer=buyer, seller=agent, price=exec_price)
            return exec_price
        if self.best_ask is None or price < self.best_ask[0]:
            self.best_ask = (price, agent)                 # improve the book
        return None

    def _execute(self, buyer: object, seller: object, price: int) -> None:
        self._fills[buyer.aid] = price
        self._fills[seller.aid] = price
        self.transactions.append(price)
        self.best_bid = None                               # clear the book after a trade
        self.best_ask = None


# ---------------------------------------------------------------------------------------------
# The capability: a narrow, per-trader handle onto the market (POLA — the only market authority).
# ---------------------------------------------------------------------------------------------
class MarketHandle(Capability):
    """The single market capability a trader is endowed with.

    It is bound to ONE owner agent and attenuates the `Market` to exactly: post my own bid/ask,
    observe the best bid/ask *price*, read the market ceiling, and check whether *I* have been
    filled. It exposes no way to read the book, reach the market object, see other traders, or
    read anyone's valuation — so a trader can act on the market and nothing more.
    """

    __slots__ = ("_market", "_owner")

    def __init__(self, market: Market, owner: object) -> None:
        self._market = market
        self._owner = owner

    def post_bid(self, price: int) -> int | None:
        """Post the owner's bid at `price`; returns the execution price if it trades at once, else None."""
        return self._market.submit_bid(self._owner, price)

    def post_ask(self, price: int) -> int | None:
        """Post the owner's ask at `price`; returns the execution price if it trades at once, else None."""
        return self._market.submit_ask(self._owner, price)

    def best_bid(self) -> int | None:
        """The standing bid's price, or None."""
        return self._market.best_bid_price()

    def best_ask(self) -> int | None:
        """The standing ask's price, or None."""
        return self._market.best_ask_price()

    def ceiling(self) -> int:
        """The market's price ceiling."""
        return self._market.ceiling

    def my_fill(self) -> int | None:
        """The execution price at which the owner was filled this period, or None."""
        return self._market.fill_for(self._owner)


# ---------------------------------------------------------------------------------------------
# The agent: a plain, POLA-endowed Zero-Intelligence-Constrained trader.
# ---------------------------------------------------------------------------------------------
def quote_price(role: str, valuation: int, ceiling: int, rng) -> int:
    """The ZI-C quote: a buyer bids ~ Uniform[1, value] (never above its redemption value); a seller asks
    ~ Uniform[cost, ceiling] (never below its cost). One `randint` on the trader's own stream.

    The rule `ZITrader.step` runs, and the script a script-mode `LLMTrader` is shown (seam `zi.quote`)."""
    if role == "buyer":
        return rng.randint(1, valuation)
    return rng.randint(valuation, ceiling)


class ZITrader(Agent):
    """A ZI-C trader. Posts RANDOM prices, constrained only by its own budget (no-loss) rule.

    Private state: `role` ("buyer"/"seller") and `valuation` (redemption value for a buyer, cost
    for a seller). The valuation is NEVER passed to the market — the trader computes its own
    surplus from it. Authority comes solely from the endowed `market` handle + `rng` stream.
    """

    # `uses_harness` (base slot, inherited by LLMTrader): per-agent MINIMAL-HARNESS membership. False
    # unless the model runs with `agentic_harness=True`; then assigned at construction from a dedicated
    # off-sequence substream. When True the trader draws its no-loss quote price via
    # `augment.harness.minimal_decide` (the SAME rng draw — byte-identical placebo). Not heritable (no
    # reproduction). Meaningful on plain ZI traders only.
    __slots__ = ("role", "valuation", "active", "surplus", "uses_harness")

    #: The quote rule this class runs: the plain path calls it, and a script card shows it and checks this binding.
    QUOTE_RULE = staticmethod(quote_price)

    def __init__(self, aid: object, role: str, valuation: int) -> None:
        super().__init__(aid)
        self.role = role
        self.valuation = valuation      # PRIVATE: buyer value or seller cost
        self.active = True              # holds an untraded unit this period
        self.surplus = 0               # realized this period
        self.uses_harness = False       # model overrides after construction when agentic_harness is on

    def reset_period(self) -> None:
        """Start a new period: the trader holds an untraded unit again, with zero surplus."""
        self.active = True
        self.surplus = 0

    def step(self) -> None:
        """One activation. An inactive trader does nothing; a trader filled while standing books its fill; otherwise it
        posts a price drawn by `QUOTE_RULE` (`quote_price`) inside its no-loss range, and books at once if the quote
        crosses."""
        if not self.active:
            return
        market = self.cap("market")     # raises if not endowed — POLA by name
        rng = self.cap("rng")

        # Was I filled while standing in the book (by someone else's crossing order)?
        fill = market.my_fill()
        if fill is not None:
            self._settle(fill)
            return

        # ZI-C: post a RANDOM price inside the no-loss budget constraint. MINIMAL HARNESS (the
        # once-per-posting-step, sole-rng-consumer quote seam): the no-loss RANGE stays model/market
        # owned; only the price draw is the agent's decision, routed through `minimal_decide` when
        # `uses_harness` — the SAME `rng.randint`, byte-identical placebo (matches the LLM `request_value`
        # seam). A filled/inactive trader returns above and never fires the seam.
        # The draw is `quote_price` (module level, so a script card can show it; same call, same draw). A buyer's
        # thunk also reads `market.ceiling()`, a constant read that draws nothing.
        inp = self.quote_inputs(market)    # the one input path, shared with the script-mode LLMTrader
        quote = type(self).QUOTE_RULE
        rule = lambda: quote(inp["role"], inp["valuation"], inp["ceiling"], rng)   # noqa: E731
        if self.role == "buyer":
            result = market.post_bid(self._harness_price(rule))
        else:
            result = market.post_ask(self._harness_price(rule))

        if result is not None:          # my own order crossed and executed immediately
            self._settle(result)

    def quote_inputs(self, market) -> dict:
        """The inputs of this trader's quote decision: the arguments `quote_price` is called with (besides `rng`).
        Shared by the plain path and the script-mode LLM path, so the card shows exactly what the rule receives."""
        return {"role": self.role, "valuation": self.valuation, "ceiling": market.ceiling()}

    def _harness_price(self, rule):
        """Route the quote-price draw through the minimal harness when this trader uses one — the SAME
        `rule()` (a `rng.randint` in the no-loss range), byte-identical placebo, sole rng consumer."""
        if self.uses_harness:
            from augment.harness import minimal_decide   # lazy: plain path never imports it
            return minimal_decide(rule)
        return rule()

    def _settle(self, price: int) -> None:
        self.surplus = (self.valuation - price) if self.role == "buyer" else (price - self.valuation)
        self.active = False


#: The values of the `llm_on_unusable` model keyword (since 1.2): `augment.llm_choice.SUBSTITUTE` and `NO_QUOTE`,
#: spelled here so that a plain model validates the keyword without importing `augment`.
ON_UNUSABLE_MODES = ("default", "no_quote")


def check_on_unusable(value: object) -> str:
    """Validate an `llm_on_unusable` keyword: "default" (substitute the ZI random price) or "no_quote"."""
    if value not in ON_UNUSABLE_MODES:
        raise ValueError(f"llm_on_unusable must be one of {ON_UNUSABLE_MODES}, got {value!r}")
    return value


#: The values of the `period_rules` and `llm_membership` model keywords (since 1.2).
PERIOD_RULES = (None, "booked")
LLM_MEMBERSHIPS = ("main", "substream")


def check_period_rules(value: object) -> object:
    """Validate a `period_rules` keyword: None (the default rules) or "booked"."""
    if value is not None and value != "booked":
        raise ValueError(f"period_rules must be one of {PERIOD_RULES}, got {value!r}")
    return value


def check_llm_membership(value: object) -> str:
    """Validate an `llm_membership` keyword: "main" (the model stream) or "substream"."""
    if value not in LLM_MEMBERSHIPS:
        raise ValueError(f"llm_membership must be one of {LLM_MEMBERSHIPS}, got {value!r}")
    return value


def check_no_quote_entry(trader: object) -> None:
    """The no-quote setting still reaches this trader's decision: every method named in a `NO_QUOTE_ENTRY` of its
    class's MRO (`LLMTrader`: `step` and `_choose_price`) is defined by a class that lists it in its OWN
    `NO_QUOTE_ENTRY`, and is not shadowed on the instance. A subclass overriding `step` (e.g. a trader that renders its
    own prompt) or `_choose_price` without declaring it could substitute or ignore the setting silently, so it is
    refused (TypeError). The pattern of `augment.script.decide.check_entry`."""
    cls = type(trader)
    if not isinstance(trader, LLMTrader):
        raise TypeError(f"llm_on_unusable='no_quote' is defined for LLMTrader and its subclasses, not {cls.__name__}")
    names: set[str] = set()
    for k in cls.__mro__:
        names.update(vars(k).get("NO_QUOTE_ENTRY", ()))
    for name in sorted(names):
        owner = next((k for k in cls.__mro__ if name in vars(k)), None)
        if (owner is None or name not in vars(owner).get("NO_QUOTE_ENTRY", ())
                or name in getattr(trader, "__dict__", {})):
            where = owner.__name__ if owner is not None else cls.__name__
            raise TypeError(f"{cls.__name__}.{name} (defined by {where}) is on the no-quote path but {where} does not "
                            f"declare it in its own NO_QUOTE_ENTRY: llm_on_unusable='no_quote' is refused")


class LLMTrader(ScriptModeMixin, ZITrader):
    """A trader whose posted PRICE is chosen by an LLM via the shared scalar protocol (`request_value`).

    The no-loss budget constraint is the MODEL-owned range — buyer `[1, value]`, seller `[cost, ceiling]`
    — passed to `request_value`. An out-of-range answer fails closed to the ZI random draw, so the LLM
    can NEVER bid above its value or ask below its cost: the market's core invariant is enforced by the
    range, not trusted to the agent. The LLM sees only PUBLIC market state (best bid/ask, ceiling) plus
    its own range; no other trader's private valuation is exposed. `decided_by` feeds the H4 telemetry.

    `on_unusable` (since 1.2; set by the model's `llm_on_unusable`, "default" otherwise): "default" substitutes the
    ZI random price for an unusable reply, as above; "no_quote" posts nothing and draws nothing (`decided_by="none"`).
    """

    __slots__ = ("decided_by", "decide_reason", "script_options", "last_script", "on_unusable")

    #: The methods that consult the script card; a subclass overriding one is refused script mode.
    SCRIPT_ENTRY = ("step", "quote_inputs", "prompt_style")

    #: The methods the no-quote setting passes through (`check_no_quote_entry`); a subclass overriding one must list it
    #: in its own `NO_QUOTE_ENTRY`, or `llm_on_unusable="no_quote"` is refused.
    NO_QUOTE_ENTRY = ("step", "_choose_price")

    #: "prose" (the default: the one-line prompt below) or "script" (experimental since 1.2: the trader is handed the
    #: script card of seam ``zi.quote``, i.e. `quote_price`'s source, its inputs, the payoff `_settle` and the price
    #: reply; an unusable reply posts nothing). Set per instance by `augment.script.configure_agent` (via `script_options`).

    def __init__(self, aid: object, role: str, valuation: int) -> None:
        super().__init__(aid=aid, role=role, valuation=valuation)
        self.decided_by = None
        self.decide_reason = None
        self.on_unusable = "default"      # the model sets "no_quote" when llm_on_unusable="no_quote"
        self._init_script_markers()

    def step(self) -> None:
        """One activation, as `ZITrader.step` but with the price chosen by the LLM: in script mode from the `zi.quote`
        card, otherwise through `_choose_price` over the no-loss range. A reply that decides nothing (script mode, or
        `on_unusable="no_quote"`) posts nothing."""
        self.decided_by = None
        if not self.active:
            return
        market = self.cap("market")
        fill = market.my_fill()
        if fill is not None:
            self._settle(fill)
            return
        if self.prompt_style == "script":
            from augment.script import ask_card                      # lazy: script mode only
            from .script_seams import ZI_QUOTE
            price = ask_card(self, ZI_QUOTE, ctx=self.quote_inputs(market)).value
            if price is None:                                        # no decision: no quote, nothing substituted
                return
            result = market.post_bid(price) if self.role == "buyer" else market.post_ask(price)
            if result is not None:
                self._settle(result)
            return
        inp = self.quote_inputs(market)                              # the same input path as the plain rule
        lo, hi = (1, inp["valuation"]) if inp["role"] == "buyer" else (inp["valuation"], inp["ceiling"])
        price = self._choose_price(lo, hi, market)
        if price is None:                                            # on_unusable="no_quote": no quote, no draw
            return
        result = market.post_bid(price) if self.role == "buyer" else market.post_ask(price)
        if result is not None:
            self._settle(result)

    def _choose_price(self, lo: int, hi: int, market) -> int | None:
        from augment.llm_choice import request_value
        rng = self.cap("rng")
        context = (
            f"You are a {self.role} in a continuous double auction. Public state: "
            f"best bid={market.best_bid()}, best ask={market.best_ask()}, ceiling={market.ceiling()}."
        )
        choice = request_value(
            self.cap("model"), lo, hi,
            default=lambda: rng.randint(lo, hi),   # fail-closed to the ZI-C random price (in range)
            context=context,
            on_unusable=self.on_unusable,          # "no_quote": an unusable reply returns None, never calls default
        )
        self.decided_by = choice.decided_by
        self.decide_reason = choice.reason
        return choice.value


# ---------------------------------------------------------------------------------------------
# The model: builds the demand/supply schedule, endows the traders, runs trading periods.
# ---------------------------------------------------------------------------------------------
def make_schedule() -> tuple[list[int], list[int]]:
    """A symmetric linear demand/supply schedule with a clean, known competitive equilibrium.

    Buyer k value = 200 - 10k   (downward demand:  200,190,...,10)
    Seller k cost = 10  + 10k   (upward   supply:   10, 20,...,200)   for k = 0..19.

    Demand meets supply at quantity q*=10 (units where value >= cost), CE price band [100,110],
    CE price = 105, maximum extractable surplus per period = 1000.
    """
    n = 20
    values = [200 - 10 * k for k in range(n)]   # buyers' redemption values (private)
    costs = [10 + 10 * k for k in range(n)]     # sellers' costs (private)
    return values, costs


def competitive_equilibrium(values: list[int], costs: list[int]) -> tuple[float, int, int]:
    """Return (CE price, CE quantity, max surplus) from the schedule, generically.

    Pair the highest values with the lowest costs; the marginal unit is the last where value >= cost.
    """
    dem = sorted(values, reverse=True)
    sup = sorted(costs)
    q = 0
    while q < len(dem) and q < len(sup) and dem[q] >= sup[q]:
        q += 1
    max_surplus = sum(dem[k] - sup[k] for k in range(q))
    # CE price band = overlap of the marginal demand/supply steps around q.
    lo = sup[q - 1]
    hi = dem[q - 1]
    if q < len(dem):
        lo = max(lo, dem[q])
    if q < len(sup):
        hi = min(hi, sup[q])
    ce_price = (lo + hi) / 2.0
    return ce_price, q, max_surplus


class ZIMarketModel(Model):
    """Owns the Market and a population of ZI-C traders; grants each a MarketHandle + RNG stream."""

    def __init__(self, seed: int = 0, ceiling: int = 200,
                 llm_agents: object = False, backend: object = None, llm_budget=None,
                 llm_agent_cls: object = None,
                 agentic_harness: bool = False, harness_prob: float = 0.0,
                 llm_prompt: str = "prose", llm_script: object = None,
                 llm_on_unusable: str = "default", period_rules: str | None = None,
                 llm_membership: str = "main") -> None:
        super().__init__(seed=seed, scheduler=RandomActivation())
        # Period rules and LLM membership (since 1.2; see the module docstring). Defaults: today's rules.
        self.period_rules = check_period_rules(period_rules)
        self.llm_membership = check_llm_membership(llm_membership)
        self.late_bookings = 0   # fills booked at the end of a period (period_rules="booked")
        # No-substitution (since 1.2): "no_quote" makes each prose LLMTrader post nothing on an unusable reply.
        self.llm_on_unusable = check_on_unusable(llm_on_unusable)
        # Script mode (experimental since 1.2): `llm_prompt="script"` hands each LLM trader its script card
        # (`augment.script`, seam `zi.quote`); `llm_script` = {"tools", "draws", "extras"}. Prose is the default.
        self._llm_script = script_options_from(llm_prompt, llm_script, llm_agents)
        values, costs = make_schedule()
        self.ceiling = ceiling
        # MINIMAL AGENT HARNESS (opt-in, default OFF) — see augment/harness.py + ZITrader.step. Master
        # switch off ⇒ prob must be 0, every uses_harness False (no draw). Membership drawn from a
        # dedicated ("harness", aid) substream so a minimal harness never perturbs the main rng (parity +
        # placebo). Not heritable (no reproduction). `harness_share()` reports the fixed-population share.
        from augment.harness import validate_harness  # lazy
        validate_harness(agentic_harness, harness_prob)
        self._agentic_harness = bool(agentic_harness)
        self._harness_prob = float(harness_prob)
        self.market = Market(ceiling=ceiling)             # the model owns the order book
        self.ce_price, self.ce_quantity, self.max_surplus = competitive_equilibrium(values, costs)

        # LLM tier — OPT-IN, default OFF. Fail-closed if set without an injected backend (H4).
        self._llm_agents = llm_agents
        self._llm_budget = llm_budget
        self._llm_agent_cls = llm_agent_cls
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
        self.llm_decisions = 0
        self.fallback_decisions = 0
        self.no_decisions = 0   # script mode / no-substitution: decisions that chose nothing

        # Integer aids, buyers first: `rng_substream` seeds each per-agent RNG with the string
        # f"{seed}\x00{aid!r}" (`baseagent/model.py`), which `random.Random` hashes with SHA-512, so the
        # substreams reproduce across processes whatever the key's type (PYTHONHASHSEED plays no part).
        for k, value in enumerate(values):
            self._make_trader(k, role="buyer", valuation=value)
        for k, cost in enumerate(costs):
            self._make_trader(len(values) + k, role="seller", valuation=cost)

    def _select_llm(self, llm_agents: object, aid: object = None) -> bool:
        """False/0 -> no draw (plain rng stream preserved); True/1 -> all LLM; a fraction -> Bernoulli, drawn from the
        model stream (`llm_membership="main"`) or from the trader's own `("llm", aid)` substream ("substream")."""
        if llm_agents is False or llm_agents == 0:
            return False
        if llm_agents is True or llm_agents == 1:
            return True
        rng = self.rng_substream(("llm", aid)) if self.llm_membership == "substream" else self.rng
        return rng.random() < float(llm_agents)

    def _make_trader(self, aid, role: str, valuation: int) -> None:
        is_llm = self._select_llm(self._llm_agents, aid)
        cls = (self._llm_agent_cls or LLMTrader) if is_llm else ZITrader
        trader = cls(aid=aid, role=role, valuation=valuation)
        if is_llm and self._llm_script is None and self.llm_on_unusable == "no_quote":
            check_no_quote_entry(trader)                   # fail closed: the setting must reach the decision
            trader.on_unusable = "no_quote"                # prose LLM traders only (script mode never substitutes)
        if self._agentic_harness:                          # off-sequence draw; no-op when switch off
            from augment.harness import assign_uses_harness
            trader.uses_harness = assign_uses_harness(
                self._agentic_harness, self._harness_prob, self.rng_substream(("harness", aid)))
        # POLA endowment: ONLY a market handle (bound to this trader) + a private RNG substream
        # (+ a mediated model handle for LLM traders — their ONLY added authority).
        caps = dict(
            market=MarketHandle(self.market, trader),
            rng=self.rng_substream(aid),
        )
        if is_llm:
            caps["model"] = self._manager.grant(aid, budget=self._llm_budget)
            if self._llm_script is not None:
                from augment.script import configure_agent
                configure_agent(trader, self._llm_script)
        trader.endowment = Endowment(**caps)
        self.add(trader)

    def harness_share(self) -> float:
        """Share of the fixed trader population that uses a minimal harness (the slider's observable;
        0.0 when the master switch is off). No per-decision counter: the quote seam is conditional (a
        filled/inactive trader skips it), so membership share is the exact, primary telemetry."""
        return (sum(1 for a in self.agents if a.uses_harness) / len(self.agents)) if self.agents else 0.0

    def fallback_rate(self) -> float:
        """Share of the LLM tier's decisions that fell back to the ZI random price: `fallback_decisions` over
        `llm_decisions + fallback_decisions` (0.0 before any). No-decisions are left out (`no_decision_rate`)."""
        total = self.llm_decisions + self.fallback_decisions
        return (self.fallback_decisions / total) if total else 0.0

    def no_decision_rate(self) -> float:
        """Share of LLM-tier decisions that chose nothing (since 1.2): `no_decisions` over all three outcomes."""
        total = self.llm_decisions + self.fallback_decisions + self.no_decisions
        return (self.no_decisions / total) if total else 0.0

    def assert_llm_ran(self) -> None:
        """H4 detector: raise if the LLM tier is configured but produced zero llm-decided prices."""
        if self._manager is not None and self.llm_decisions == 0:
            raise AssertionError(
                "no LLM decisions occurred though llm_agents is set — the LLM tier silently fell back "
                "to the ZI random price (check the injected backend). See adversarial H4."
            )

    def _all_settled(self) -> bool:
        # An untraded trader is "done for the period" once it can no longer improve the book toward
        # a crossing. We use the simple, robust proxy of quiescence in run_period() instead.
        return not any(a.active for a in self.agents)

    def run_period(self, max_ticks: int = 200, quiescence: int = 8) -> list[int]:
        """Run one trading period until the market goes quiet (no trade for `quiescence` ticks).

        Default rules: the quiet stop also needs an empty book, which only a trade or a population with no active
        quoting trader leaves, and a fill is booked on its owner's next step, so a fill made after that step in a
        period ended by `max_ticks` is not booked. `period_rules="booked"`: stop after `quiescence` tradeless ticks
        whatever the book, then book every outstanding fill (counted in `late_bookings`)."""
        booked = self.period_rules == "booked"
        self.market.reset_period()
        for a in self.agents:
            a.reset_period()
        stale = 0
        for _ in range(max_ticks):
            before = len(self.market.transactions)
            self.scheduler.step(self.agents, self.rng)
            if self._manager is not None:
                from augment.llm_choice import tally_outcomes
                l, f, n_none = tally_outcomes(self.agents)
                self.no_decisions += n_none
                self.llm_decisions += l
                self.fallback_decisions += f
            self.ticks += 1
            if len(self.market.transactions) == before:
                stale += 1
                if stale >= quiescence and (booked or (self.market.best_bid is None
                                                       and self.market.best_ask is None)):
                    break
            else:
                stale = 0
        if booked:                                         # end-of-period booking: no fill is lost at the cap
            for a in self.agents:
                f = self.market.fill_for(a)
                if f is not None and a.active:
                    a._settle(f)
                    self.late_bookings += 1
        return list(self.market.transactions)


def run_simulation(seed: int = 0, periods: int = 25) -> dict:
    """Run `periods` trading periods; return efficiency + price-convergence metrics."""
    model = ZIMarketModel(seed=seed)
    period_prices: list[list[int]] = []
    period_surplus: list[int] = []
    for _ in range(periods):
        prices = model.run_period()
        period_prices.append(prices)
        period_surplus.append(sum(a.surplus for a in model.agents))

    all_prices = [p for period in period_prices for p in period]
    realized = sum(period_surplus)
    max_possible = model.max_surplus * periods
    last = next((p for p in reversed(period_prices) if p), [])
    return {
        "ce_price": model.ce_price,
        "ce_quantity": model.ce_quantity,
        "max_surplus_per_period": model.max_surplus,
        "periods": periods,
        "efficiency": realized / max_possible,
        "realized_surplus": realized,
        "max_possible_surplus": max_possible,
        "mean_price_all": sum(all_prices) / len(all_prices) if all_prices else float("nan"),
        "mean_price_last_period": sum(last) / len(last) if last else float("nan"),
        "trades_per_period_mean": sum(len(p) for p in period_prices) / periods,
        "period_prices": period_prices,
        "all_prices": all_prices,
    }


def main() -> None:
    r = run_simulation(seed=0, periods=25)
    print("=" * 72)
    print("Zero-Intelligence Traders (Gode & Sunder 1993) — ZI-C in a continuous double auction")
    print("=" * 72)
    print(f"Competitive equilibrium:  price = {r['ce_price']:.1f}   quantity = {r['ce_quantity']}"
          f"   max surplus/period = {r['max_surplus_per_period']}")
    print(f"Periods run: {r['periods']}   mean trades/period: {r['trades_per_period_mean']:.2f}")
    print("-" * 72)
    print(f"ALLOCATIVE EFFICIENCY  = {r['efficiency']:.4f}"
          f"   (realized {r['realized_surplus']} / max {r['max_possible_surplus']})")
    print(f"PRICE CONVERGENCE      : CE = {r['ce_price']:.1f}"
          f"   mean(all trades) = {r['mean_price_all']:.2f}"
          f"   mean(last period) = {r['mean_price_last_period']:.2f}")
    print("=" * 72)


if __name__ == "__main__":
    main()
