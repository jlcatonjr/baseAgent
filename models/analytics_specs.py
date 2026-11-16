"""Analytics specs for the shipped plain models: a factory and a `Declaration` each (report 06, F6).

    python -m baseagent.analytics.batch --spec models.analytics_specs:SCHELLING --design design.json --out runs/x
    python -m baseagent.analytics.batch --spec models.analytics_specs:CDA --design design.json --out runs/m
    python -m baseagent.analytics.batch --spec models.analytics_specs:DGA --design design.json --out runs/d

A spec sits BESIDE its model and edits nothing in it. The facets read what the model already exposes to its own
observers (`SchellingModel.mean_same_kind_fraction`, `count_unhappy`, the grid's positions, each agent's public
`kind` and its `happy()`), and return scalars only, so the analysis side never holds an agent or the grid. The one
exception is DGA's facet, which calls the reporter functions the model registered, through the base class's private
`Model._collectors` (`baseagent/model.py`), because `Model` has no public reader of them; it reads them and changes nothing.

`CDA` runs the double-auction market (`CDAMarketModel`, institution "kevin_cda") with the plain ZI-family strategies
only, one period per step, and records a market trace (quotes, trades, the end-of-period book) through the model's
`recorder`; its reporters take their units and definitions from `baseagent/analytics/dictionaries/cda-measures.json`.

`DGA` runs the market-as-distributed-genetic-algorithm model (`SugarscapeModel` with exchange, reproduction and herding), rule
decisions only. It declares `exchanges` cumulative, so the analytics pages offer "cumulative exchanges", the transactions clock.
"""
from __future__ import annotations

import math
import pathlib
import sys
from dataclasses import dataclass
from typing import Callable

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from baseagent.analytics import Declaration, Reporter  # noqa: E402
from baseagent.trace import Trace  # noqa: E402


@dataclass(frozen=True)
class Spec:
    factory: Callable
    declaration: Declaration


# -- Schelling ------------------------------------------------------------------------------------------------------
SCHELLING_PARAMS = ("width", "height", "density", "minority_share", "threshold", "num_types", "radius", "move_radius")


def _schelling(params: dict, seed: int):
    from models.schelling import SchellingModel
    unknown = set(params) - set(SCHELLING_PARAMS)
    if unknown:
        raise ValueError(f"unknown Schelling parameters: {sorted(unknown)}")   # plain models only: no llm_* params
    return SchellingModel(seed=seed, **params)


def _schelling_model_facet(m) -> dict:
    n = len(m.agents)
    unhappy = m.count_unhappy()
    return {"segregation": m.mean_same_kind_fraction(), "unhappy": unhappy,
            "share_unhappy": unhappy / n if n else None, "agents": n}


def _schelling_agent_facet(m, a) -> dict:
    x, y = m.grid.position_of(a)
    return {"kind": a.kind, "happy": a.happy(), "x": x, "y": y}


_LEGEND = {0: ("empty", "#eeeeee"), 1: ("type A", "#1f77b4"), 2: ("type B", "#d62728")}


def _schelling_trace_start(m) -> Trace:
    legend = _LEGEND if m.num_types == 2 else {0: ("empty", "#eeeeee"), **{
        k: (f"type {k - 1}", f"hsl({round((k - 1) / m.num_types * 360)},70%,50%)") for k in range(1, m.num_types + 1)}}
    return Trace("schelling", seed=m.seed, grid=(m.grid.width, m.grid.height), cell_kind="categorical", legend=legend)


def _schelling_trace_frame(m, tr: Trace) -> None:
    cells = [(*m.grid.position_of(a), a.kind + 1) for a in m.agents]   # +1 so legend key 0 stays "empty"
    tr.frame(m.ticks, cells=cells, scalars={"segregation": m.mean_same_kind_fraction(), "unhappy": m.count_unhappy()})


SCHELLING = Spec(_schelling, Declaration(
    model="schelling",
    reporters=(
        Reporter("segregation", "model", "fraction", "mean share of same-kind occupied neighbours (agents with no "
                 "occupied neighbour omitted)"),
        Reporter("unhappy", "model", "agents", "agents below their same-kind threshold"),
        Reporter("share_unhappy", "model", "fraction", "unhappy agents / all agents"),
        Reporter("agents", "model", "agents", "population size"),
        Reporter("kind", "agent", None, "the agent's type (0-based)"),
        Reporter("happy", "agent", None, "true when the agent meets its threshold"),
        Reporter("x", "agent", "cell", "column"),
        Reporter("y", "agent", "cell", "row"),
    ),
    model_facet=_schelling_model_facet,
    agent_facet=_schelling_agent_facet,
    stop=lambda f: f["unhappy"] == 0,
    trace_start=_schelling_trace_start,
    trace_frame=_schelling_trace_frame,
    portrayal={"kind": "grid", "cell_kind": "categorical"},
))


# -- CDA market (plain ZI family; report 06 F6; metaplan P6) -------------------------------------------------------
# The spec drives `CDAMarketModel` (institution "kevin_cda") through its public API only: `run_period()`,
# `period_records`, `metadata()`, the public `values`/`costs` and the `recorder` callable the constructor takes,
# which receives every v15 event (docs/specs/cda-v15.spec.md §8). `baseagent/markets/**` is not edited.
#
# One step is one period. `CDAMarketModel.step()` is `Model.step()`, one scheduler pass, not a period (under
# kevin_cda a period is up to `turns` passes plus the end-of-period settlement), so the factory returns a
# `CDAPeriods` driver whose `step()` calls `run_period()` once and whose `ticks` counts periods. A sample at t is
# taken after the t-th period has ended (t = 0 before the first); that is the end-of-period point of contract C1.
#
# The book. The recorder exposes the book as `bk` = [bid price, bid owner, ask price, ask owner] on every decision
# opportunity and, before expiry, on `pend`. The v15 book holds at most one standing bid and one standing ask
# (spec §4), so `bk` is the whole book: its depth is 0 or 1 on each side.
CDA_STRATEGIES = ("ZI-C", "ZI-U", "TAKE", "ZIP", "GD")      # plain ZI family only; LLM arms are not offered
CDA_PARAMS = ("world", "strategy", "Q", "grid_step", "turns", "quiescence")
CDA_DICTIONARY = pathlib.Path(__file__).resolve().parents[1] / "baseagent" / "analytics" / "dictionaries" / "cda-measures.json"


def _period_dictionary() -> dict:
    """The period-level entries of the measure dictionary (written from the specs; metaplan C5), by name."""
    import json
    doc = json.loads(CDA_DICTIONARY.read_text(encoding="utf-8"))
    return {m["name"]: m for m in doc["measures"] if m["level"] == "period"}


def ce_band(values, costs) -> tuple:
    """(low, high) of the competitive price interval of a schedule: the overlap of the marginal demand and supply
    steps, as `baseagent.markets.zi_traders.competitive_equilibrium` computes it (its CE price is the midpoint)."""
    dem, sup = sorted(values, reverse=True), sorted(costs)
    q = 0
    while q < len(dem) and q < len(sup) and dem[q] >= sup[q]:
        q += 1
    if q == 0:
        return (None, None)
    lo, hi = sup[q - 1], dem[q - 1]
    if q < len(dem):
        lo = max(lo, dem[q])
    if q < len(sup):
        hi = min(hi, sup[q])
    return (lo, hi)


class CDAPeriods:
    """A period driver over `CDAMarketModel`: `step()` runs one period. It holds the market model and the events its
    recorder received during the latest period, and nothing else. Model-side code, like the facets."""

    def __init__(self, market, seed: int) -> None:
        self.market = market
        self.seed = seed
        self.ticks = 0                      # periods run
        self.agents = ()                    # no agent-level reporters
        self.events: list = []              # the latest period's v15 events
        self.summary: dict = {}             # the latest period's values (empty before the first period)

    def record(self, kind: str, fields: dict) -> None:
        """The market's recorder: keeps the current period's events."""
        if kind == "pstart":
            self.events = []
        self.events.append((kind, dict(fields)))

    def step(self) -> None:
        self.market.run_period()
        self.ticks += 1
        self.summary = self._summarize()

    def _summarize(self) -> dict:
        rec = self.market.period_records[-1]
        m = self.market
        nb = len(m.values)
        opps = [f for k, f in self.events if k == "opp"]
        pend = next((f for k, f in self.events if k == "pend"), {})
        bk = pend.get("bk") or [None, None, None, None]
        losses = 0
        for f in opps:
            tr = f.get("tr")
            if f.get("o") == "trade" and tr:
                if m.values[tr["buyer"]] < tr["price"] or m.costs[tr["seller"] - nb] > tr["price"]:
                    losses += 1
        prices = rec["prices"]
        return {"eff": rec["efficiency"], "trades": rec["trades"], "stop": rec["stop"], "ticks": rec["ticks"],
                "mean_price": (sum(prices) / len(prices)) if prices else None,
                "spread": (bk[2] - bk[0]) if bk[0] is not None and bk[2] is not None else None,
                "quotes": sum(1 for f in opps if f.get("q") is not None), "opportunities": len(opps),
                "loss_trades": losses}


def _cda(params: dict, seed: int) -> CDAPeriods:
    from baseagent.markets.cda.model import CDAMarketModel
    from baseagent.markets.cda.v15 import GRID_LOW, INITIAL_WEALTH, QUIESCENCE, TURNS, WORLDS
    llm = sorted(k for k in params if k.startswith("llm") or k in ("backend", "llm_access"))
    if llm:
        raise ValueError(f"the CDA analytics spec runs plain strategies only; LLM parameters refused: {llm}")
    unknown = set(params) - set(CDA_PARAMS)
    if unknown:
        raise ValueError(f"unknown CDA parameters: {sorted(unknown)}")
    strategy = params.get("strategy", "ZI-C")
    if strategy not in CDA_STRATEGIES:
        raise ValueError(f"strategy {strategy!r}: expected one of {CDA_STRATEGIES} (plain strategies only)")
    world = params.get("world", "symmetric")
    if world not in WORLDS:
        raise ValueError(f"world {world!r}: expected one of {sorted(WORLDS)}")
    drv = CDAPeriods(None, seed)
    drv.market = CDAMarketModel(WORLDS[world], institution="kevin_cda", strategies=strategy, seed=seed,
                                grid_low=GRID_LOW, grid_step=params.get("grid_step", 5),
                                turns=params.get("turns", TURNS), quiescence=params.get("quiescence", QUIESCENCE),
                                Q=params.get("Q"), initial_wealth=INITIAL_WEALTH, recorder=drv.record)
    return drv


def cda_reference(drv: CDAPeriods) -> dict:
    """The run's reference values (contract C1 `reference`): the CE price and quantity from `metadata()`, and the
    competitive interval of the schedule."""
    md = drv.market.metadata()
    lo, hi = ce_band(drv.market.values, drv.market.costs)
    return {"ce_price": md["ce_price"], "ce_quantity": md["ce_quantity"], "price_band": [lo, hi],
            "c_min": md["c_min"], "v_max": md["v_max"], "max_surplus": md["max_surplus"]}


def _cda_model_facet(drv: CDAPeriods) -> dict:
    return dict(drv.summary)


def _cda_trace_start(drv: CDAPeriods):
    from baseagent.markets.cda.model import CDATrace
    md = drv.market.metadata()
    md["reference"] = cda_reference(drv)
    return CDATrace("cda-market", seed=drv.seed, cell_kind="categorical", metadata=md)


def _cda_trace_frame(drv: CDAPeriods, tr) -> None:
    """Frame t: the period's scalars. Events (t = the period): every quote with the book it faced, every trade, and
    the book before expiry at the period's end."""
    t = drv.ticks
    s = drv.summary
    tr.frame(t, scalars={k: s.get(k) for k in ("eff", "trades", "mean_price", "spread", "quotes")} if s else None)
    if not t:
        return
    seq = 0
    for kind, f in drv.events:
        if kind == "opp" and f.get("d") is not None:
            bk = f["bk"]
            seq += 1
            tr.event(t=t, kind="quote", seq=seq, turn=f["t"], price=f["d"],
                     side="bid" if f["a"] < len(drv.market.values) else "ask", who=f["a"], outcome=f.get("o"),
                     bid=bk[0], ask=bk[2])
            if f.get("o") == "trade":
                x = f["tr"]
                seq += 1
                tr.event(t=t, kind="trade", seq=seq, turn=f["t"], price=x["price"], buyer=x["buyer"],
                         seller=x["seller"])
        elif kind == "pend":
            bk = f["bk"]
            seq += 1
            tr.event(t=t, kind="book", seq=seq, turn=None, bid=bk[0], ask=bk[2],
                     depth_bid=int(bk[0] is not None), depth_ask=int(bk[2] is not None))


def _cda_declaration() -> Declaration:
    d = _period_dictionary()
    names = ("eff", "trades", "stop", "ticks", "mean_price", "spread", "quotes", "opportunities", "loss_trades")
    reps = []
    for n in names:
        e = d[n]
        text = e["definition"] if e["source"] == "undefined in spec" else f"{e['definition']} [{e['source']}]"
        if n == "mean_price":
            text = "mean transaction price of the period (as the model's trace computes it); the spec: undefined in spec"
        if n == "spread":
            text += " Empty (null) when a side of the book is empty."
        reps.append(Reporter(n, "model", e["unit"], text))
    return Declaration(
        model="cda-market", reporters=tuple(reps), model_facet=_cda_model_facet, stop=None,
        trace_start=_cda_trace_start, trace_frame=_cda_trace_frame,
        portrayal={"kind": "market", "time_unit": "period", "institution": "kevin_cda"},
        time_unit="period", run_meta=lambda drv: {"reference": cda_reference(drv)})


CDA = Spec(_cda, _cda_declaration())


# -- the distributed genetic algorithm (plain rule decisions; plan clock-gap-c-dga-declaration-2026-11-04) -----------
# The spec evaluates the model's own collector functions, which only read it, so a sample is the value the model records,
# at t = 0 too (the batch driver steps, and only `Model.run` records before the first step). The factory's settings mean every listed
# series is collected, so a name that isn't stops the run rather than giving an empty column. A value that isn't finite reads as null.
# `decisions` isn't a parameter, and LLM settings aren't on the list. No stop condition:
# one would mark runs that outlive it censored.
DGA_PARAMS = ("n", "width", "height", "growback", "crossover_rate", "separation")   # numbers only (@security, 2026-11-04)
DGA_REPORTERS = (
    ("exchanges", "units", "units settled this tick (a count per tick; its running total is the transactions clock)", True),
    ("population", "agents", "agents alive", False),
    ("capital", "agents", "the model's alias of population: each agent is a unit of capital", False),
    ("average_price", None, "the tick's geometric mean price of the units settled", False),
    ("price_dispersion", None, "the population standard deviation of the tick's unit prices", False),
    ("births", "agents", "births so far in the run (a running total, not declared cumulative)", False),
    ("tfp", None, "total wealth per unit of capital", False),
    ("mean_theta", None, "the population's mean reproduction ratio (theta)", False),
    ("mean_r", None, "the mean of the agents' r", False),
    ("herder_share", "fraction", "share of agents that herd", False),
)


def _dga(params: dict, seed: int):
    from models.sugarscape import SugarscapeModel
    unknown = set(params) - set(DGA_PARAMS)
    if unknown:
        raise ValueError(f"unknown DGA parameters: {sorted(unknown)}")   # plain rule decisions only: no llm_* or backend
    wrong = [k for k, v in params.items() if isinstance(v, bool) or not isinstance(v, (int, float))]
    if wrong:
        raise ValueError(f"DGA parameters are numbers: {sorted(wrong)}")
    return SugarscapeModel(seed=seed, exchange=True, reproduction=True, herding=True, decisions="rule", **params)


def _dga_value(m, name: str):
    """The collector's value now, or None when it isn't finite (no unit traded: the model records NaN)."""
    v = m._collectors[name][0](m)   # noqa: SLF001 -- baseagent.model.Model's private table; Model has no public reader of the function
    return v if isinstance(v, (int, float)) and math.isfinite(v) else None


def _dga_model_facet(m) -> dict:
    return {name: _dga_value(m, name) for name, *_ in DGA_REPORTERS}


def _dga_trace_start(m) -> Trace:
    return Trace("dga", seed=m.seed)


def _dga_trace_frame(m, tr: Trace) -> None:
    tr.frame(m.ticks, scalars={k: v for k, v in _dga_model_facet(m).items() if v is not None})


DGA = Spec(_dga, Declaration(
    model="dga",
    reporters=tuple(Reporter(n, "model", u, d, cumulative=c) for n, u, d, c in DGA_REPORTERS),
    model_facet=_dga_model_facet,
    trace_start=_dga_trace_start,
    trace_frame=_dga_trace_frame,
))
