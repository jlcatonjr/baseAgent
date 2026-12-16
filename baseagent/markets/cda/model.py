"""`CDAMarketModel`: the harness market with a chosen schedule, institution, strategy mix and information treatment.

Institutions (P4 plan §3):

* `"harness"` — the harness CDA exactly as `baseagent.markets.zi_traders.ZIMarketModel.run_period` runs it (ported here
  step for step: random activation each tick, stop after `quiescence` trade-less ticks with an empty book, at most
  `max_ticks` ticks; no end-of-period booking). With the symmetric `make_schedule()`, all ZI-C and the same seed,
  transactions are byte-identical to `ZIMarketModel` (the golden test). `period_rules="booked"` (since 1.2, harness
  only) stops after `quiescence` trade-less ticks whatever the book and books every outstanding fill at the end of the
  period through `strategies.settle`, as `ZIMarketModel(period_rules="booked")` does (a second golden test).
* `"kevin_cda"` — Experiment 1's CDA variant (`ac_sim.py` `Run.run_period` / `end_period`, commit `84042e9`):
  grid menus (buyer `[c_min, value]`, seller `[cost, v_max]`), `turns` quote turns, the quiescence stop,
  first-come-first-served stop at capacity `Q`, and end-of-period expiry of standing quotes and booking of late
  fills.
* `"call"` — a uniform-price call market (`baseagent.markets.cda.institutions.clear_call`): one sealed quote per trader per
  period, breakeven-prefix clearing, truncation at `Q`, `k`-price, owners paid.
* Posted offer is deferred (P4 plan §3).

The model is built with its own `__init__` (no monkeypatching of `zi_traders`); it reuses `MarketHandle`,
`ZITrader`, `competitive_equilibrium`, `make_schedule` and `RandomActivation`. Trader ids are integers, buyers
first (`0..nb-1`) then sellers, as in `ZIMarketModel`, so per-trader RNG substreams match the harness and Experiment 1's
runs.

Information hook (composition sentence shared by the metaplan, P3 and P4): P4 step 1 ships
`CDAMarketModel(information="none")` with a hook that calls `baseagent.markets.cda.information.mint(model, trader,
treatment)`; P3 owns `information.py` only and never edits `model.py`. The treatment is recorded in the trace
metadata.

LLM tier (opt-in, default OFF; mirrors `ZIMarketModel`). With `llm_agents` set (True, 1, a fraction for a
Bernoulli draw per trader from the model RNG, or a set/frozenset of trader ids naming exactly the LLM traders, with no
draw: Experiment 4's `frozenset({0})`) and an injected `backend`, selected traders are built as
`llm_agent_cls` (default the harness's `LLMTrader`; P3 passes its informed trader here, P4 does not import it) and
endowed with a mediated model handle `CapabilityManager(backend).grant(aid, budget=llm_budget)` — their only added
authority. `llm_agents` without a backend fails closed. With `llm_agents` off, selection makes no RNG draw, so
golden and parity results are unchanged. LLM traders use `LLMTrader`'s own no-loss ranges (`[1, value]` /
`[cost, ceiling]`; `ceiling = v_max` under kevin_cda), not Experiment 1's grid menus, and the `call` institution refuses
them (they have no sealed-quote method). The CDA period drivers tally `decided_by` each tick
(`llm_decisions`, `fallback_decisions`, `no_decisions`, `assert_llm_ran()`), as `ZIMarketModel.run_period` does.
`llm_on_unusable` (since 1.2): "default" (an unusable reply posts the trader's ZI random price) or "no_quote" (it
posts nothing and draws nothing); "no_quote" is checked against each prose LLM trader's `NO_QUOTE_ENTRY`
(`baseagent.markets.zi_traders.check_no_quote_entry`) and refused for a class that overrides its decision path.

Who grants the model handle (`llm_access`, plan item T3-1). `"model"` (the default, above): the model holds the
`CapabilityManager` and grants each LLM trader its handle at construction. `"external"`: the model builds the LLM
traders and grants them nothing; the authority root that built the model grants each one its `ModelAccess` in its
endowment (Experiment 1's production layer, `endowment_custody`: T2-5), so it holds the manager and can revoke. No
backend is passed (one is refused). A trader that is asked without a handle fails closed where it is asked (the
production layer's custody check; `CapabilityError` for a trader that reads its own `model` capability).

Numbers. Under the call market the uniform price is an exact `Fraction` (e.g. k = 1/2 gives half-integers), so
`trader.surplus`, `model.wealth` and `model.last_call` hold exact `Fraction`s. At the output boundary —
`run_period()`'s return value, `period_records` and `trace()` — every number is converted to a JSON-plain `int`
(when integral) or `float` (`plain_number`).

Trace: `trace()` returns a `baseagent-trace/v1` document (`baseagent/trace.py`) with one frame per period
(efficiency, trades, mean price; since 1.2 also the stop reason as a `STOP_CODES` number, ticks and late bookings),
one event per trade, and a `metadata` block (institution, information treatment, strategy mix, Q, k, source
attribution; since 1.2 also `period_rules`, `llm_membership`, `llm_on_unusable`, `quiescence`, `max_ticks`, `turns`
and `stop_codes`).
"""

# Provenance (kept out of the public docs, which name roles only: P09):
# the kevin_cda institution is Kevin Vallier's CDA variant, Projects/AgenticCapital/experiment1/sim/ac_sim.py.
from __future__ import annotations

import hashlib
from collections import Counter
from fractions import Fraction
from typing import Callable


from baseagent import Endowment, Model, RandomActivation  # noqa: E402
from baseagent.trace import Trace  # noqa: E402
from ...script_mode import script_options_from
from ..zi_traders import (LLMTrader, MarketHandle, ZITrader, check_llm_membership,  # noqa: E402
                          check_no_quote_entry, check_on_unusable, check_period_rules, competitive_equilibrium,
                          make_schedule)

from . import information as _information  # noqa: E402  (P3 replaces the module; looked up at call)
from .capabilities import ShoutFeed  # noqa: E402
from .institutions import DEFERRED_INSTITUTIONS, INSTITUTIONS, clear_call  # noqa: E402
from .market import ObservedMarket  # noqa: E402
from .strategies import STRATEGY_NAMES, CDATrader, grid_menu, make_strategy, settle  # noqa: E402

def plain_number(x):
    """JSON-plain form of a model number: `Fraction`/`int` -> `int` when integral, else `float`; None stays None."""
    if x is None or isinstance(x, (bool, int, float)):
        return x
    if isinstance(x, Fraction) and x.denominator == 1:
        return int(x)
    return float(x)


#: Each period's stop reason as a number, for trace frame scalars (which hold numbers only); recorded in `metadata()`.
STOP_CODES = {"max_ticks": 0, "quiet": 1, "turn_limit": 2, "capacity": 3, "cleared": 4}


SOURCE = ("Kevin Vallier, Projects/AgenticCapital/experiment1/sim/ac_sim.py (commit 84042e9), ported in "
          "models/cda/ (P4)")


class CDATrace(Trace):
    """`Trace` with a top-level `metadata` object (the viewer ignores unknown top-level keys)."""

    def __init__(self, *args, metadata: dict | None = None, **kw) -> None:
        super().__init__(*args, **kw)
        self.metadata = dict(metadata or {})

    def to_dict(self) -> dict:
        doc = super().to_dict()
        doc["metadata"] = self.metadata
        return doc


class CDAMarketModel(Model):
    """A double-auction (or call) market over a given schedule, with a per-trader strategy mix.

    Parameters
    ----------
    schedule: (values, costs); default the harness's symmetric `make_schedule()`.
    institution: "harness" | "kevin_cda" | "call".
    strategies: one name for every trader, or a sequence with one name per trader in population order (buyers
        first). Names: ZI-C, ZI-U, TAKE, ZIP, GD.
    strategy_params: {name: params}, e.g. {"ZIP": {"params": {...eight keys...}, "learning": "posted"}}.
    information: treatment passed to `baseagent.markets.cda.information.mint` ("none" by default).
    seed: model seed (scheduler RNG and per-trader substreams).
    ceiling: harness ceiling (default 200, as `ZIMarketModel`); for kevin_cda/call it defaults to `v_max`.
    c_min, v_max: the price band for grid menus (defaults: min cost, max value).
    grid_low, grid_step: the price grid for kevin_cda/call (defaults: `c_min`, 5 as in Experiment 1's config).
    turns, quiescence: kevin_cda quote turns per period and quiescence ticks (Experiment 1's 20 and 8).
    max_ticks: harness tick limit (200, as `ZIMarketModel.run_period`).
    Q: capacity (kevin_cda: stop at the Q-th trade; call: truncation). None = no cap.
    k, price_pair: call-market price weight and marginal pair (see `clear_call`).
    initial_wealth: starting wealth per trader for the cumulative wealth ledger.
    llm_agents, backend, llm_budget, llm_agent_cls: the opt-in LLM tier (see the module docstring).
    llm_access: "model" (the model grants the LLM traders' handles over `backend`) or "external" (the authority root
        that built the model grants them; no backend). See the module docstring.
    llm_prompt, llm_script: experimental since 1.2. "prose" (default) builds `llm_agent_cls`/`LLMTrader`; "script"
        builds `ScriptCDATrader`s (ZI-C/ZI-U strategies only) that decide from the `cda.zi` script card
        (`augment.script`); `llm_script` = {"tools": bool, "draws": "live"|"aligned", "extras": ()}.
    period_rules: since 1.2, harness only. None (the default rules above) or "booked" (stop after `quiescence`
        trade-less ticks whatever the book; book every outstanding fill at the end of the period; `late_bookings`).
    llm_seam, menu_order: since 1.2 (Experiment 2 prototypes). `llm_seam` (script mode only) is the card:
        "cda.zi" (default) or a seam of `script_seams.CDA_FAMILY`; `menu_order` "ascending" (default) or
        "descending" (kevin_cda, ZI-C/ZI-U only), which the `cda.zi.reversed.*` seams require.
    llm_membership: since 1.2. "main" (a fractional `llm_agents` draws each trader's membership from the model stream)
        or "substream" (from the trader's own `("llm", aid)` substream, so the model stream is untouched).
    llm_on_unusable: since 1.2. "default" (an unusable prose reply posts the ZI random price) or "no_quote" (it posts
        nothing and draws nothing; `decided_by="none"`). Prose LLM traders only; script mode never substitutes.
        Under "no_quote", declines can trigger the default quiet stop, so period length depends on the LLM failure
        rate; report stop and ticks alongside efficiency (each trace frame carries them).
    """

    def __init__(self, schedule=None, *, institution: str = "harness", strategies="ZI-C",
                 strategy_params: dict | None = None, information: str = "none", seed: int = 0,
                 ceiling: int | None = None, c_min: int | None = None, v_max: int | None = None,
                 grid_low: int | None = None, grid_step: int = 5, turns: int = 20, quiescence: int = 8,
                 max_ticks: int = 200, Q: int | None = None, k=Fraction(1, 2), price_pair: str = "breakeven",
                 initial_wealth=0, llm_agents: object = False, backend: object = None, llm_budget=None,
                 llm_agent_cls: object = None, recorder: Callable[[str, dict], None] | None = None,
                 llm_access: str = "model", llm_prompt: str = "prose", llm_script: object = None,
                 llm_on_unusable: str = "default", period_rules: str | None = None,
                 llm_membership: str = "main", llm_seam: str | None = None,
                 menu_order: str = "ascending") -> None:
        super().__init__(seed=seed, scheduler=RandomActivation())
        self.period_rules = check_period_rules(period_rules)             # since 1.2
        self.llm_membership = check_llm_membership(llm_membership)       # since 1.2
        if period_rules is not None and institution != "harness":
            raise ValueError(f"period_rules={period_rules!r} is defined for institution='harness' only "
                             "(kevin_cda already books late fills; call clears once)")
        self.llm_on_unusable = check_on_unusable(llm_on_unusable)   # since 1.2; prose LLM traders only
        # Script mode (experimental since 1.2; the Experiment 2 core): LLM traders are `ScriptCDATrader`s over their
        # ZI-C/ZI-U strategy's menu, deciding from the `cda.zi` script card. Prose (the default) is unchanged.
        self._llm_script = script_options_from(llm_prompt, llm_script, llm_agents)
        if self._llm_script is not None:
            if institution == "harness":
                raise ValueError("llm_prompt='script' is not defined for institution='harness' (its plain ZI-C trader runs "
                                 "quote_price, not ZIC.quote); use ZIMarketModel's zi.quote seam or kevin_cda")
            if llm_agent_cls is not None:
                raise ValueError("llm_prompt='script' builds ScriptCDATrader; llm_agent_cls must be None")
            _names = [strategies] if isinstance(strategies, str) else list(strategies)
            if any(n not in ("ZI-C", "ZI-U") for n in _names):
                raise ValueError("llm_prompt='script' is defined for strategies ZI-C and ZI-U only (cda.zi)")
            if information != "none":
                raise ValueError(f"llm_prompt='script' with information={information!r}: the cda.zi card shows no "
                                 "information views, so the treatment would be granted but never reach the LLM (a silent "
                                 "null treatment). Declare it as a card extra block first")
        # Since 1.2 (Experiment 2 prototypes, 19 Nov 2026): `llm_seam` picks the card from `cda.zi` (the default) or
        # its Experiment 2 family (`baseagent.markets.script_seams.CDA_FAMILY`); `menu_order="descending"` gives every
        # trader its menu in descending order (the reversed-menu arm). The reversed seams show descending menus and
        # every other seam ascending ones, so the two must agree. Both defaults leave every run unchanged.
        if menu_order not in ("ascending", "descending"):
            raise ValueError(f"menu_order must be 'ascending' or 'descending', got {menu_order!r}")
        if menu_order != "ascending":
            _ms = [strategies] if isinstance(strategies, str) else list(strategies)
            if institution != "kevin_cda" or any(n not in ("ZI-C", "ZI-U") for n in _ms):
                raise ValueError("menu_order='descending' is defined for institution='kevin_cda' with ZI-C/ZI-U "
                                 "traders only (their rule draws uniformly, so the order changes no distribution)")
        self.menu_order = menu_order
        if llm_seam is not None and self._llm_script is None:
            raise ValueError("llm_seam is set but llm_prompt is not 'script'")
        self.llm_seam = llm_seam
        if self._llm_script is not None:
            from ..script_seams import cda_seam, seam_menu_order    # lazy: script mode only
            cda_seam(llm_seam or "cda.zi")                         # fail closed on an unknown seam
            if seam_menu_order(llm_seam or "cda.zi") != menu_order:
                raise ValueError(f"llm_seam {llm_seam or 'cda.zi'!r} shows {seam_menu_order(llm_seam or 'cda.zi')} "
                                 f"menus but menu_order={menu_order!r}")
        # The v15 event stream (docs/specs/cda-v15.spec.md §8; plan item T2-3): an optional callable
        # recorder(kind, fields) that receives every event, in order. kevin_cda only. Model-side observation: the
        # model, as the authority root, reads its own book and its traders' strategy state; no trader gains anything.
        if recorder is not None and institution != "kevin_cda":
            raise ValueError("the v15 event stream is defined for institution='kevin_cda' only")
        self._recorder = recorder
        self._oid = 0
        if institution in DEFERRED_INSTITUTIONS:
            raise NotImplementedError(f"institution {institution!r} is deferred (P4 plan §3)")
        if institution not in INSTITUTIONS:
            raise ValueError(f"unknown institution {institution!r}; expected one of {INSTITUTIONS}")
        values, costs = schedule if schedule is not None else make_schedule()
        self.values, self.costs = list(values), list(costs)
        self.institution = institution
        self.information = information
        self.c_min = min(self.costs) if c_min is None else c_min
        self.v_max = max(self.values) if v_max is None else v_max
        self.ceiling = (200 if institution == "harness" else self.v_max) if ceiling is None else ceiling
        self.grid_low = self.c_min if grid_low is None else grid_low
        self.grid_step = grid_step
        self.turns, self.quiescence, self.max_ticks = turns, quiescence, max_ticks
        self.Q, self.k, self.price_pair = Q, Fraction(k), price_pair
        self.market = ObservedMarket(ceiling=self.ceiling)
        self.ce_price, self.ce_quantity, self.max_surplus = competitive_equilibrium(self.values, self.costs)

        n = len(self.values) + len(self.costs)
        names = [strategies] * n if isinstance(strategies, str) else list(strategies)
        if len(names) != n:
            raise ValueError(f"strategies: need one name per trader ({n}), got {len(names)}")
        for s in names:
            if s not in STRATEGY_NAMES:
                raise ValueError(f"unknown strategy {s!r}; expected one of {STRATEGY_NAMES}")
            if institution == "call" and s in ("ZIP", "GD"):
                raise ValueError(f"strategy {s} learns from CDA shout events and is not defined for the call market")
        self.strategy_names = names
        self._strategy_params = strategy_params or {}
        if isinstance(llm_agents, (set, frozenset)):     # named LLM traders: every id must be a trader of this market
            bad = [a for a in llm_agents if isinstance(a, bool) or not isinstance(a, int) or not 0 <= a < n]
            if bad:
                raise ValueError(f"llm_agents: unknown trader ids {sorted(map(repr, bad))}; expected ints in 0..{n - 1}")
            llm_agents = frozenset(llm_agents)

        # LLM tier — OPT-IN, default OFF. Fail closed if set without an injected backend (as ZIMarketModel).
        self._llm_agents, self._llm_budget, self._llm_agent_cls = llm_agents, llm_budget, llm_agent_cls
        if llm_access not in ("model", "external"):
            raise ValueError(f"llm_access must be 'model' or 'external', got {llm_access!r}")
        self._llm_external = llm_access == "external"
        if self._llm_external and (backend is not None or llm_budget is not None):
            raise ValueError("llm_access='external': the authority root grants the model handles (and their budgets); "
                             "the model takes no backend and no budget")
        if llm_agents and backend is None and not self._llm_external:
            raise ValueError("llm_agents is set but no backend was injected — refusing to run plain while claiming "
                             "LLM (fail-closed). Pass a backend (e.g. a scripted test backend).")
        if llm_agents and institution == "call":
            raise ValueError("LLM traders are not defined for the call market (no sealed-quote method)")
        if backend is not None:
            from augment.manager import CapabilityManager  # lazy: the plain model never imports augment
            self._manager = CapabilityManager(backend)
        else:
            self._manager = None
        self.llm_decisions = 0
        self.fallback_decisions = 0
        self.no_decisions = 0   # script mode / no-substitution: decisions that chose nothing

        self.period = -1
        self.period_records: list[dict] = []
        self.turn_orders: list[tuple] = []           # (period, turn, [aid, ...]) — model-side record
        self.late_bookings = 0                       # cumulative end-of-period bookings (kevin_cda; harness "booked")
        self.last_call = None                        # CallResult of the latest call-market period
        self.initial_wealth = initial_wealth
        roles = [("buyer", v) for v in self.values] + [("seller", c) for c in self.costs]
        for aid, ((role, val), sname) in enumerate(zip(roles, names)):
            self._make_trader(aid, role, val, sname)
        self.wealth = {a.aid: initial_wealth for a in self.agents}

    # -- construction ----------------------------------------------------------------------------
    def _legal(self, role: str, valuation: int, unconstrained: bool) -> tuple[int, int]:
        lo_band = 1 if self.institution == "harness" else self.c_min
        hi_band = self.ceiling if self.institution == "harness" else self.v_max
        if unconstrained:
            return lo_band, hi_band
        return (lo_band, valuation) if role == "buyer" else (valuation, hi_band)

    def _menu(self, lo: int, hi: int) -> list[int]:
        if self.institution == "harness":
            return list(range(lo, hi + 1))
        menu = grid_menu(lo, hi, self.grid_low, self.grid_step)
        return menu[::-1] if self.menu_order == "descending" else menu

    def _select_llm(self, aid: object = None) -> bool:
        """False/0 -> no draw (the model RNG stream is untouched); True/1 -> all LLM; a fraction -> Bernoulli, from
        the model stream (`llm_membership="main"`) or the trader's own `("llm", aid)` substream ("substream")."""
        llm = self._llm_agents
        if isinstance(llm, (set, frozenset)):          # a set of ids (Experiment 4): exactly those traders; no draw
            return aid in llm
        if llm is False or llm is None or llm == 0:
            return False
        if llm is True or llm == 1:
            return True
        rng = self.rng_substream(("llm", aid)) if self.llm_membership == "substream" else self.rng
        return rng.random() < float(llm)

    def _make_trader(self, aid: int, role: str, valuation: int, sname: str) -> None:
        strategy = None
        is_llm = self._select_llm(aid)
        if is_llm and self._llm_script is not None:
            from .script_trader import ScriptCDATrader     # lazy: script mode only
            strategy = make_strategy(sname, self._strategy_params.get(sname))
            legal = self._legal(role, valuation, strategy.unconstrained)
            trader = ScriptCDATrader(aid=aid, role=role, valuation=valuation, strategy=strategy, legal=legal,
                                     menu=self._menu(*legal), script_options=self._llm_script,
                                     seam=self.llm_seam or "cda.zi")
            if self.institution == "kevin_cda":                        # what the `market_rules` extra states
                trader.period_facts = dict(turns=self.turns, quiescence=self.quiescence, Q=self.Q)
        elif is_llm:
            trader = (self._llm_agent_cls or LLMTrader)(aid=aid, role=role, valuation=valuation)
            if self.llm_on_unusable == "no_quote":
                check_no_quote_entry(trader)                               # fail closed (TypeError)
                trader.on_unusable = "no_quote"
        elif self.institution == "harness" and sname == "ZI-C":
            trader = ZITrader(aid=aid, role=role, valuation=valuation)       # the harness trader itself
        else:
            strategy = make_strategy(sname, self._strategy_params.get(sname))
            legal = self._legal(role, valuation, strategy.unconstrained)
            trader = CDATrader(aid=aid, role=role, valuation=valuation, strategy=strategy, legal=legal,
                               menu=self._menu(*legal))
        caps = dict(market=MarketHandle(self.market, trader), rng=self.rng_substream(aid))
        if strategy is not None and strategy.needs_feed:
            caps["feed"] = ShoutFeed(self.market)
        if is_llm:
            if self._manager is not None:                                  # llm_access="external": granted later
                caps["model"] = self._manager.grant(aid, budget=self._llm_budget)   # the only added authority
        trader.endowment = Endowment(**caps)
        extra = _information.mint(self, trader, self.information)         # the information hook (P3)
        if extra:
            trader.endowment = trader.endowment.augmented(**extra)
        self.add(trader)
        if strategy is not None:
            strategy.bind(trader)                                          # ZIP init draws; feed subscription

    # -- periods ---------------------------------------------------------------------------------
    def _emit(self, kind: str, **fields) -> None:
        if self._recorder is not None:
            self._recorder(kind, fields)

    def native_book(self) -> list:
        """[bid price, bid owner aid, ask price, ask owner aid] (nulls when a side is empty) — the v15 `bk`."""
        bb, ba = self.market.best_bid, self.market.best_ask
        return [bb[0] if bb else None, bb[1].aid if bb else None, ba[0] if ba else None, ba[1].aid if ba else None]

    def run_period(self) -> list:
        """Run one period under the model's institution; return its transaction prices."""
        self.period += 1
        self._emit("pstart", p=self.period)
        late0 = self.late_bookings
        if self.institution == "harness":
            prices, stop, ticks = self._period_harness()
        elif self.institution == "kevin_cda":
            prices, stop, ticks = self._period_kevin()
        else:
            prices, stop, ticks = self._period_call()
        gains = sum(a.surplus for a in self.agents)
        for a in self.agents:
            self.wealth[a.aid] += a.surplus
        prices = [plain_number(p) for p in prices]
        self.period_records.append(dict(
            period=self.period, trades=len(prices), prices=prices, gains=plain_number(gains),
            efficiency=plain_number(gains / self.max_surplus) if self.max_surplus else None, stop=stop, ticks=ticks,
            late_bookings=self.late_bookings - late0))
        return list(prices)

    def run(self, periods: int) -> list[dict]:
        """Run `periods` periods (`run_period`), emit the `end` event with every trader's wealth to the recorder when
        one is attached, and return `period_records`, the records of every period run so far."""
        for _ in range(periods):
            self.run_period()
        self._emit("end", wealth=[self.wealth[aid] for aid in sorted(self.wealth)])
        return self.period_records

    def _period_harness(self):
        """`ZIMarketModel.run_period`, step for step (same scheduler and trader draws), under the same period rules."""
        booked = self.period_rules == "booked"
        mk = self.market
        mk.reset_period()
        for a in self.agents:
            a.reset_period()
        stale, ticks, stop = 0, 0, "max_ticks"
        for t in range(self.max_ticks):
            mk.set_clock(self.period, t)
            before = len(mk.transactions)
            self.scheduler.step(self.agents, self.rng)
            self._tally_llm()
            self.ticks += 1
            ticks += 1
            if len(mk.transactions) == before:
                stale += 1
                if stale >= self.quiescence and (booked or (mk.best_bid is None and mk.best_ask is None)):
                    stop = "quiet"
                    break
            else:
                stale = 0
        mk.set_clock(self.period, None)
        mk.expire_standing()                     # mirror bookkeeping only; the harness book resets next period
        if booked:                               # end-of-period booking (a CDATrader too: through settle)
            for a in self.agents:
                f = mk.fill_for(a)
                if f is not None and a.active:
                    settle(a, f)
                    self.late_bookings += 1
        return list(mk.transactions), stop, ticks

    def _period_kevin(self):
        """Experiment 1's `Run.run_period` + the settlement part of `end_period` (same draws)."""
        mk = self.market
        mk.reset_period()
        for a in self.agents:
            a.reset_period()
        stale, ticks, stop = 0, 0, "turn_limit"
        for t in range(self.turns):
            before = len(mk.transactions)
            order = list(self.scheduler.order(self.agents, self.rng))
            self.turn_orders.append((self.period, t, [a.aid for a in order]))
            self._emit("turn", p=self.period, t=t, order=[a.aid for a in order])
            mk.set_clock(self.period, t)
            hit_cap = False
            for slot, a in enumerate(order):
                if self._recorder is None:
                    a.step()
                else:
                    self._observed_step(a, t, slot)
                if self.Q is not None and len(mk.transactions) >= self.Q:
                    hit_cap = True
                    break
            self._tally_llm()
            self.ticks += 1
            ticks += 1
            if hit_cap:
                stop = "capacity"
                break
            if len(mk.transactions) == before:
                stale += 1
                if stale >= self.quiescence and mk.best_bid is None and mk.best_ask is None:
                    stop = "quiet"
                    break
            else:
                stale = 0
        mk.set_clock(self.period, None)
        pre = self.native_book()
        expired = mk.expire_standing(clear_book=True)
        for a in self.agents:                    # settlement rule: book every outstanding fill
            f = mk.fill_for(a)
            if f is not None and a.active:
                settle(a, f)
                self.late_bookings += 1
                self._emit("book", p=self.period, t=None, s=None, a=a.aid, price=f, when="end")
        self._emit("pend", p=self.period, stop=stop, ticks=ticks, bk=pre, expired=expired,
                   trades=len(mk.transactions))
        return list(mk.transactions), stop, ticks

    def _observed_step(self, a, t: int, slot: int) -> None:
        """One trader's turn with its v15 events (spec §5): a fill booked at its turn, or a decision opportunity."""
        mk = self.market
        if not a.active:
            a.step()
            return
        fill = mk.fill_for(a)
        if fill is not None:
            a.step()
            self._emit("book", p=self.period, t=t, s=slot, a=a.aid, price=fill, when="turn")
            return
        self._oid += 1
        ctx = dict(oid=self._oid, p=self.period, t=t, s=slot, a=a.aid, bk=self.native_book(), n=len(mk.transactions))
        snap = _snapshot(getattr(a, "strategy", None))
        if snap is not None:
            ctx["st"] = snap
        side = "bid" if a.role == "buyer" else "ask"
        same_pre = mk.standing_qid(side)
        q0 = len(mk.quotes)
        a.step()
        if len(mk.quotes) == q0:                 # no quote (a strategy may decline)
            self._emit("opp", **ctx, d=None, who="rule", r=None, q=None, o=None)
            return
        q = mk.quotes[q0]
        out = dict(d=q["price"], who="rule", r=None, q=q["qid"])
        if q["status"] == "crossed":
            tr = mk.trades[-1]
            out.update(o="trade", tr=dict(tid=tr["tid"], sq=tr["standing_qid"], cl=same_pre, buyer=tr["buyer"],
                                          seller=tr["seller"], price=tr["price"], booked_now=a.aid))
        elif q["status"] == "standing":
            out.update(o="stand", x=same_pre)
        else:
            out.update(o="ignore")
        self._emit("opp", **ctx, **out)

    def _period_call(self):
        """One sealed quote per trader (population order), then one uniform-price clearing.

        The book is empty in a sealed-bid call, so TAKE never finds a standing quote and falls back to its ZI-C
        menu draw (TAKE under `call` behaves as ZI-C). ZIP and GD are refused at construction."""
        self.market.reset_period()
        for a in self.agents:
            a.reset_period()
        bids, asks = [], []
        for idx, a in enumerate(self.agents):
            price = a.decide()
            if price is None:
                continue
            (bids if a.role == "buyer" else asks).append((price, idx))
        res = clear_call(bids, asks, Q=self.Q, k=self.k, price_pair=self.price_pair)
        for idx in res.buyers + res.sellers:
            settle(self.agents[idx], res.price)
        self.ticks += 1
        self.last_call = res
        return [res.price] * res.cleared, "cleared", 1

    # -- LLM tier telemetry (as ZIMarketModel) ----------------------------------------------------
    def _tally_llm(self) -> None:
        if self._manager is not None or (self._llm_external and self._llm_agents):
            from augment.llm_choice import tally_outcomes
            n_llm, n_fb, n_none = tally_outcomes(self.agents)
            self.no_decisions += n_none
            self.llm_decisions += n_llm
            self.fallback_decisions += n_fb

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
        if (self._manager is not None or (self._llm_external and self._llm_agents)) and self.llm_decisions == 0:
            raise AssertionError("no LLM decisions occurred though llm_agents is set — the LLM tier silently fell "
                                 "back to the ZI random price (check the injected backend)")

    # -- outputs -----------------------------------------------------------------------------------
    def efficiency(self) -> float | None:
        """Mean per-period efficiency over the periods run so far."""
        e = [r["efficiency"] for r in self.period_records if r["efficiency"] is not None]
        return sum(e) / len(e) if e else None

    def metadata(self) -> dict:
        """The run's settings as a JSON-plain dict: the institution and information treatment, the LLM settings, the
        strategy counts, the market's parameters and equilibrium, and the period-rule, stop and membership options
        (`menu_order` and `llm_seam` only when not the default). `trace()` records it."""
        return dict(institution=self.institution, information=self.information,
                    llm_agents=(sorted(self._llm_agents) if isinstance(self._llm_agents, frozenset) else
                                self._llm_agents if isinstance(self._llm_agents, (bool, int, float)) else True),
                    strategies=dict(Counter(self.strategy_names)), Q=self.Q,
                    k=str(self.k) if self.institution == "call" else None,
                    price_pair=self.price_pair if self.institution == "call" else None,
                    grid=None if self.institution == "harness" else {"low": self.grid_low, "step": self.grid_step},
                    c_min=self.c_min, v_max=self.v_max, ce_price=self.ce_price, ce_quantity=self.ce_quantity,
                    max_surplus=self.max_surplus, source=SOURCE, period_rules=self.period_rules,
                    llm_membership=self.llm_membership, llm_on_unusable=self.llm_on_unusable,
                    quiescence=self.quiescence, max_ticks=self.max_ticks, turns=self.turns, stop_codes=dict(STOP_CODES),
                    **({} if self.menu_order == "ascending" else {"menu_order": self.menu_order}),
                    **({} if self.llm_seam is None else {"llm_seam": self.llm_seam}))

    def trace(self) -> CDATrace:
        """The periods run so far as a `baseagent-trace/v1` trace with `metadata()` on top: one frame per period
        (efficiency, trades, mean price, stop code, ticks, late bookings) and a `trade` event per transaction price."""
        tr = CDATrace("cda-market", seed=self.seed, cell_kind="categorical", metadata=self.metadata())
        for r in self.period_records:
            prices = r["prices"]
            tr.frame(r["period"], scalars={
                "efficiency": r["efficiency"], "trades": r["trades"],
                "mean_price": (sum(prices) / len(prices)) if prices else None,
                # since 1.2: how the period ended (frame scalars are numbers, so `stop` is its code in metadata's
                # `stop_codes`), its length and its end-of-period bookings
                "stop": STOP_CODES[r["stop"]], "ticks": r["ticks"], "late_bookings": r["late_bookings"]})
            for p in prices:
                tr.event(t=r["period"], kind="trade", price=p)
        return tr

    # -- public reads of the rules ------------------------------------------------------------------
    def menu_for(self, role: str, valuation: int, unconstrained: bool = False) -> list[int]:
        """The price menu of a trader with this role and valuation: the institution's menu over its legal range
        (no-loss, or the whole band when unconstrained). A public read of the model's rules; no state changes."""
        return self._menu(*self._legal(role, valuation, unconstrained))


def _snapshot(strategy):
    """The learning state a trader decides from (v15 `st`): ZIP's margin and momentum; GD's window size and the
    first 16 hex digits of the SHA-1 of its window (spec §6.3-6.4). None for the other strategies."""
    name = getattr(strategy, "name", None)
    if name == "ZIP":
        return {"margin": strategy.margin, "prev": strategy.prev}
    if name == "GD":
        W = strategy.window()
        fp = ",".join(f"{r['side'][0]}{r['price']}{r['status'][0]}{r['episode']}" for r in W)
        return {"window": len(W), "fp": hashlib.sha1(fp.encode()).hexdigest()[:16]}
    return None
