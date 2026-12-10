"""Trading strategies for `CDAMarketModel`: ZI-C, ZI-U, TAKE, ZIP, GD.

Attribution. The menu-based ZI-C / ZI-U draws, TAKE, ZIP and GD are ported from the Experiment 1
simulation, `sim/ac_sim.py` at commit `84042e9` (`Run.policy_zi`,
`policy_take`, `zip_latent` / `zip_posted` / `zip_alter` / `zip_event`, `gd_window` / `gd_belief` / `policy_gd`,
and the ZIP initialization draws in `Run.__init__`), and follow their configuration `config/experiment1_v8.json`.
Experiment 1's code is the reference; the port keeps its arithmetic and its order of random draws so the parity harness
(`experiments/harness/cda_parity_check.py`) can compare draw for draw. The original strategies are
Gode and Sunder (1993) for ZI, Cliff and Bruten (1997, HP Labs technical report HPL-97-91; the co-author is recorded in
the Tier-A integration project's bibliography, not re-verified here) for ZIP, and Gjerstad and Dickhaut
(1998) for GD; those citations are not yet verified into the project bibliography (P4 step 6).

Structure (POLA). A `CDATrader` is the harness `ZITrader` (imported, not edited) plus a `strategy` object and two
pieces of private state the model grants at construction: its legal price range and its price menu. It acts only
through `MarketHandle` (post, best bid/ask, own fill) and its private `rng`; ZIP and GD also hold a `ShoutFeed`
and learn from public events only (no identities, no valuations). Experiment 1's code computes every learner's update
centrally from the run object; here each trader updates itself from the feed. Because every trader draws from its
own RNG stream, the change of locus does not change any draw.

Declared deviations from the published strategies (inherited from Experiment 1's design unless marked "port"):

* ZI-U draws from Experiment 1's `[c_min, v_max]` grid menu, not Gode and Sunder's `[1, ceiling]` range.
* ZI-C and ZI-U draw a uniform menu index (`rng.randint(0, len(menu) - 1)`), i.e. a uniform grid price, not a
  continuous or integer-uniform price (under the `harness` institution the menu is every integer in the range, so
  the draw coincides with the harness's `randint(lo, hi)`).
* ZIP posts the nearest grid point in its legal range (ties to the lower price); learning uses the latent
  (unrounded) price in arm `ZIP` and the rounded price in `ZIP-posted`. Experiment 1's config labels the "published"
  parameters "BSE reference parameters [verify]"; they are reported here as Experiment 1's, not Cliff's, until verified.
* ZIP's feed is trades and quotes that become standing (Experiment 1's `public_feed`); ignored shouts are published by
  `ObservedMarket` but ZIP does not react to them.
* GD's belief is evaluated only on the trader's grid points by counting (no cubic-spline interpolation as in
  Gjerstad and Dickhaut); memory is the messages since the sixth most recent trade, carried across periods;
  cold start takes a strictly profitable crossing if one exists, else a ZI menu draw.
* (port) Each GD trader keeps its own copy of the public message history, built from `ShoutFeed` events; Experiment 1's
  run keeps one shared list. Both are functions of the same public events.
"""

# Provenance (kept out of the public docs, which name roles only: P09):
# the Experiment 1 simulation is Kevin Vallier's, Projects/AgenticCapital/experiment1/sim/ac_sim.py; the ZIP co-author is recorded in
# Projects/IntegrationTierA-PersonasAndInformedControls/references/bibliography.bib.
from __future__ import annotations

import math


from ..zi_traders import ZITrader  # noqa: E402  (reused, unmodified)

#: The strategy names `CDAMarketModel(strategies=...)` and `make_strategy` accept.
STRATEGY_NAMES = ("ZI-C", "ZI-U", "TAKE", "ZIP", "GD")

#: Experiment 1's `zip_published` parameters (config/experiment1_v8.json, "BSE reference parameters [verify]").
ZIP_PUBLISHED = dict(beta_lo=0.1, beta_hi=0.5, gamma_lo=0.0, gamma_hi=0.1, m_lo=0.05, m_hi=0.35, cr=0.05, ca=0.05)
ZIP_PARAM_KEYS = ("beta_lo", "beta_hi", "gamma_lo", "gamma_hi", "m_lo", "m_hi", "cr", "ca")


def grid_menu(lo, hi, low: int, step: int) -> list[int]:
    """Grid points `low + k*step` inside `[lo, hi]` (Experiment 1's `grid_menu`)."""
    k0 = math.ceil((lo - low) / step)
    k1 = math.floor((hi - low) / step)
    return [low + k * step for k in range(k0, k1 + 1)]


# ---------------------------------------------------------------------------------------------
# The trader
# ---------------------------------------------------------------------------------------------
def settle(trader, price) -> None:
    """Book one unit for any harness-derived trader (`CDATrader`, the harness `ZITrader`, `LLMTrader` or a subclass
    such as P3's informed trader). The single place in `baseagent.markets.cda` that reaches `ZITrader._settle`; the model never
    calls the private method itself."""
    trader._settle(price)


class CDATrader(ZITrader):
    """A harness `ZITrader` whose quote comes from a `strategy`, over a model-granted private menu.

    Turn semantics are Experiment 1's `Run.agent_step` (and the harness's `ZITrader.step`): an inactive trader does
    nothing; a trader whose standing order was filled books the fill and ends its turn; otherwise it quotes once
    and, if its own quote crossed, books at once. `strategy.quote` may return None (no quote).
    """

    __slots__ = ("strategy", "legal", "menu")

    def __init__(self, aid, role: str, valuation: int, strategy, legal: tuple[int, int], menu: list[int]) -> None:
        super().__init__(aid=aid, role=role, valuation=valuation)
        self.strategy = strategy
        self.legal = legal        # PRIVATE: the no-loss (or unconstrained) range, derived from own valuation
        self.menu = menu          # PRIVATE: the price menu inside `legal`
        if not menu:
            raise ValueError(f"trader {aid}: empty price menu for legal range {legal}")

    def step(self) -> None:
        """One turn. An inactive trader does nothing; a trader whose standing order was filled books the fill; otherwise
        it quotes `decide()` (None posts nothing) and books at once if the quote crosses."""
        if not self.active:
            return
        market = self.cap("market")
        fill = market.my_fill()
        if fill is not None:
            self.settle(fill)
            return
        price = self.decide()
        if price is None:
            return
        result = market.post_bid(price) if self.role == "buyer" else market.post_ask(price)
        if result is not None:
            self.settle(result)

    def settle(self, price) -> None:
        """Book one unit at `price` (public wrapper over the harness's `ZITrader._settle`)."""
        settle(self, price)

    def decide(self):
        """This trader's quote now (no submission). Used by `step` and by the call institution."""
        return self.strategy.quote(self)

    def on_shout(self, ev) -> None:
        """ShoutFeed listener: forward public events to a learning strategy."""
        self.strategy.on_event(self, ev)


# ---------------------------------------------------------------------------------------------
# Strategies (one object per trader; state lives here)
# ---------------------------------------------------------------------------------------------
class Strategy:
    name = "?"
    needs_feed = False
    unconstrained = False

    def bind(self, trader: CDATrader) -> None:
        """Called once after the trader is endowed (initialization draws happen here)."""

    def quote(self, trader: CDATrader):  # pragma: no cover - abstract
        raise NotImplementedError

    def on_event(self, trader: CDATrader, ev) -> None:
        """Public-event hook (learners only)."""


class ZIC(Strategy):
    """ZI-C on a menu: a uniform menu index (Experiment 1's `policy_zi`); the menu lies inside the no-loss range."""

    name = "ZI-C"

    def quote(self, trader):
        opts = trader.menu
        return opts[trader.cap("rng").randint(0, len(opts) - 1)]


class ZIU(ZIC):
    """ZI-U: the same draw over the unconstrained menu `[c_min, v_max]` (Experiment 1's arm ZI-U)."""

    name = "ZI-U"
    unconstrained = True


class Take(ZIC):
    """TAKE (Experiment 1's `policy_take`): take a strictly profitable standing quote, else a ZI-C menu draw.

    Under the `call` institution the book is always empty, so TAKE falls back to ZI-C on every quote."""

    name = "TAKE"

    def quote(self, trader):
        m = trader.cap("market")
        bb, ba = m.best_bid(), m.best_ask()
        if trader.role == "buyer" and ba is not None and ba < trader.valuation:
            return ba
        if trader.role == "seller" and bb is not None and bb > trader.valuation:
            return bb
        return super().quote(trader)


class ZIP(Strategy):
    """ZIP (Cliff and Bruten 1997) as ported from Experiment 1's `zip_*` methods.

    State: margin, beta, gamma, prev (momentum). Initialization draws three uniforms from the trader's own
    stream, in Experiment 1's order: margin, beta, gamma. Each learning step draws two uniforms per perturbed target.
    `learning` is "latent" (arm ZIP) or "posted" (arm ZIP-posted).
    """

    name = "ZIP"
    needs_feed = True

    def __init__(self, params: dict | None = None, learning: str = "latent") -> None:
        prm = dict(ZIP_PUBLISHED if params is None else params)
        missing = [k for k in ZIP_PARAM_KEYS if k not in prm]
        if missing:
            raise ValueError(f"ZIP needs all eight parameters; missing {missing}")
        if learning not in ("latent", "posted"):
            raise ValueError("ZIP learning must be 'latent' or 'posted'")
        self.p = {k: prm[k] for k in ZIP_PARAM_KEYS}
        self.learning = learning
        self.margin = self.beta = self.gamma = None
        self.prev = 0.0

    def bind(self, trader):
        pz, r = self.p, trader.cap("rng")
        mg = pz["m_lo"] + (pz["m_hi"] - pz["m_lo"]) * r.random()
        self.beta = pz["beta_lo"] + (pz["beta_hi"] - pz["beta_lo"]) * r.random()
        self.gamma = pz["gamma_lo"] + (pz["gamma_hi"] - pz["gamma_lo"]) * r.random()
        self.prev = 0.0
        self.margin = -mg if trader.role == "buyer" else mg
        trader.cap("feed").subscribe(trader.on_shout)

    # prices ---------------------------------------------------------------------------------
    def latent(self, trader) -> float:
        return trader.valuation * (1.0 + self.margin)

    def posted(self, trader) -> int:
        lo, hi = trader.legal
        p = min(max(self.latent(trader), lo), hi)
        return min(trader.menu, key=lambda x: (abs(x - p), x))

    def quote(self, trader):
        return self.posted(trader)

    # learning -------------------------------------------------------------------------------
    def _price(self, trader) -> float:
        return self.latent(trader) if self.learning == "latent" else float(self.posted(trader))

    def _alter(self, trader, target: float) -> None:
        p = self._price(trader)
        change = (1.0 - self.gamma) * self.beta * (target - p) + self.gamma * self.prev
        self.prev = change
        new = (p + change) / trader.valuation - 1.0
        if trader.role == "buyer":
            if -1.0 <= new < 0.0:
                self.margin = new
        elif new > 0.0:
            self.margin = new

    def on_event(self, trader, ev):
        if ev.kind != "shout":
            return
        if ev.outcome == "accepted":         # a trade: Experiment 1's zip_event(True, <side of the quote hit>, price)
            self.react(trader, True, "ask" if ev.side == "bid" else "bid", float(ev.trade_price))
        elif ev.outcome == "standing":       # a quote became standing: zip_event(False, side, price)
            self.react(trader, False, ev.side, float(ev.price))

    def react(self, trader, accepted: bool, side: str, q: float) -> None:
        """One trader's share of Experiment 1's `zip_event` (same branches, same draw order)."""
        cr, ca = self.p["cr"], self.p["ca"]
        rng = trader.cap("rng")
        up = lambda x: x * (1.0 + cr * rng.random()) + ca * rng.random()      # noqa: E731
        down = lambda x: x * (1.0 - cr * rng.random()) - ca * rng.random()    # noqa: E731
        p = self._price(trader)
        avail = trader.active and trader.cap("market").my_fill() is None
        if trader.role == "seller":
            if accepted:
                if p <= q:
                    self._alter(trader, up(q))
                elif side == "bid" and avail and p >= q:
                    self._alter(trader, down(q))
            elif side == "ask" and avail and p >= q:
                self._alter(trader, down(q))
        else:
            if accepted:
                if p >= q:
                    self._alter(trader, down(q))
                elif side == "ask" and avail and p <= q:
                    self._alter(trader, up(q))
            elif side == "bid" and avail and p <= q:
                self._alter(trader, up(q))


class GD(ZIC):
    """GD (Gjerstad and Dickhaut 1998) as ported from Experiment 1's `gd_window`, `gd_belief`, `policy_gd`.

    Message history (per trader, from public events): each quote that became standing is a message with the
    number of trades so far as its episode; it becomes `accepted` when hit and `rejected` when displaced, cleared
    or expired. The window is the resolved messages with episode >= trades_so_far - 5.
    """

    name = "GD"
    needs_feed = True
    MEMORY = 5

    def __init__(self) -> None:
        self.msgs: list[dict] = []
        self.by_qid: dict[int, dict] = {}
        self.trades_so_far = 0

    def bind(self, trader):
        trader.cap("feed").subscribe(trader.on_shout)

    def on_event(self, trader, ev):
        if ev.kind == "resolve":
            rec = self.by_qid.get(ev.qid)
            if rec is not None:
                rec["status"] = "accepted" if ev.outcome == "accepted" else "rejected"
        elif ev.outcome == "standing":
            rec = dict(side=ev.side, price=ev.price, status="pending", episode=self.trades_so_far)
            self.msgs.append(rec)
            self.by_qid[ev.qid] = rec
        elif ev.outcome == "accepted":
            self.trades_so_far += 1

    def window(self) -> list[dict]:
        lo_ep = self.trades_so_far - self.MEMORY
        return [r for r in self.msgs if r["episode"] >= lo_ep and r["status"] != "pending"]

    @staticmethod
    def belief(role: str, x, W) -> float:
        if role == "seller":
            num = sum(1 for r in W if (r["side"] == "ask" and r["status"] == "accepted" and r["price"] >= x)
                      or (r["side"] == "bid" and r["price"] >= x))
            den = num + sum(1 for r in W if r["side"] == "ask" and r["status"] == "rejected" and r["price"] <= x)
        else:
            num = sum(1 for r in W if (r["side"] == "bid" and r["status"] == "accepted" and r["price"] <= x)
                      or (r["side"] == "ask" and r["price"] <= x))
            den = num + sum(1 for r in W if r["side"] == "bid" and r["status"] == "rejected" and r["price"] >= x)
        return num / den if den else 0.0

    def quote(self, trader):
        m = trader.cap("market")
        opts, bb, ba, W, v = trader.menu, m.best_bid(), m.best_ask(), self.window(), trader.valuation
        evs = []
        for x in opts:
            if trader.role == "buyer":
                if ba is not None and x >= ba:
                    evs.append((x, v - ba, "cross"))
                elif bb is not None and x <= bb:
                    evs.append((x, 0.0, "ignored"))
                else:
                    evs.append((x, (v - x) * self.belief("buyer", x, W) if W else None, "stand"))
            else:
                if bb is not None and x <= bb:
                    evs.append((x, bb - v, "cross"))
                elif ba is not None and x >= ba:
                    evs.append((x, 0.0, "ignored"))
                else:
                    evs.append((x, (x - v) * self.belief("seller", x, W) if W else None, "stand"))
        if not W:
            crosses = [e for e in evs if e[2] == "cross" and e[1] > 0]
            if not crosses:
                return super().quote(trader)
            evs = crosses
        order = list(reversed(evs)) if trader.role == "buyer" else evs   # ties to the price more likely to trade
        best = None
        for x, ev, _ in order:
            if ev is None:
                continue
            if best is None or ev > best[1] + 1e-12:
                best = (x, ev)
        return best[0]


def make_strategy(name: str, params: dict | None = None):
    """Build one per-trader strategy object by name. `params` (per name) is e.g. {"params": {...},
    "learning": "posted"} for ZIP."""
    params = params or {}
    if name == "ZI-C":
        return ZIC()
    if name == "ZI-U":
        return ZIU()
    if name == "TAKE":
        return Take()
    if name == "ZIP":
        return ZIP(params.get("params"), params.get("learning", "latent"))
    if name == "GD":
        return GD()
    raise ValueError(f"unknown strategy {name!r}; expected one of {STRATEGY_NAMES}")
