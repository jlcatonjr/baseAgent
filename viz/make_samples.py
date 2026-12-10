"""Generate real `baseagent-trace/v1` sample traces from the three Python reference models.

Runs each model (the same POLA-structured `models/` used by the test suite) and records its run as a
trace via `baseagent.trace.Trace`, writing `viz/samples/python-<model>.trace.json`. These are the
*real* sample traces the D3 template (`viz/index.html`) loads — one per D3 rendering mode:

  * schelling   -> categorical grid (legend colors)         -> D3 categorical cell path
  * sugarscape  -> scalar grid (sugar-level heatmap ramp)   -> D3 scalar-ramp cell path
  * zi_traders  -> no grid: series + trade events (scatter) -> D3 series/events path

The C and Endo.js anchors emit the *same* schema (see `ports/`), so the D3 renders them unchanged;
this script is just the Python reference producer. Run:  python3 viz/make_samples.py
"""
from __future__ import annotations

import math
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from baseagent.trace import Trace  # noqa: E402

SAMPLES = ROOT / "viz" / "samples"


# --------------------------------------------------------------------------------------------------
def make_schelling(seed: int = 42, steps: int = 40) -> Trace:
    from models.schelling import SchellingModel

    m = SchellingModel(width=30, height=30, seed=seed)
    tr = Trace(
        "schelling",
        seed=seed,
        grid=(m.grid.width, m.grid.height),
        cell_kind="categorical",
        legend={
            0: ("empty", "#eeeeee"),
            1: ("type A", "#1f77b4"),
            2: ("type B", "#d62728"),
        },
    )

    def snapshot(t: int) -> None:
        cells = []
        for agent in m.agents:
            x, y = m.grid.position_of(agent)
            cells.append((x, y, agent.kind + 1))  # +1 so legend 0 stays "empty"
        tr.frame(
            t,
            cells=cells,
            scalars={
                "segregation": m.mean_same_kind_fraction(),
                "unhappy": m.count_unhappy(),
            },
        )

    snapshot(0)
    for t in range(1, steps + 1):
        m.step()
        snapshot(t)
    return tr


# --------------------------------------------------------------------------------------------------
def make_sugarscape(seed: int = 42, steps: int = 60) -> Trace:
    from models.sugarscape import SugarscapeModel, gini

    m = SugarscapeModel(n=400, width=50, height=50, seed=seed)
    max_cap = max(m.field.capacity.values()) or 1
    tr = Trace(
        "sugarscape",
        seed=seed,
        grid=(m.grid.width, m.grid.height),
        cell_kind="scalar",  # cell value = sugar level; D3 ramps it
    )
    # A hint for the scalar ramp domain (D3 reads legend["max"] if present).
    tr._legend = {"max": ("sugar", str(max_cap))}  # noqa: SLF001 (reference emitter convenience)

    def snapshot(t: int) -> None:
        cells = []
        for cell, level in m.field.sugar.items():
            if level > 0:
                cells.append((cell[0], cell[1], level))
        wealth = [a.sugar for a in m.agents]
        # Agent positions overlay: `cells` are the sugar heatmap, so the agents need their own layer
        # to be visible (the D3 draws them as markers on top of the ramp). Without this, sugarscape
        # renders the landscape but no agents — the "agents not functioning" report.
        agents = [m.grid.position_of(a) for a in m.agents]
        tr.frame(
            t,
            cells=cells,
            agents=agents,
            scalars={
                "population": len(m.agents),
                "total_sugar_held": sum(wealth),
                "gini": gini(wealth),
            },
        )

    snapshot(0)
    for t in range(1, steps + 1):
        m.step()
        snapshot(t)
    return tr


# --------------------------------------------------------------------------------------------------
# DGA emit helpers, shared with viz/make_ensemble.py.
def san(v):
    """Non-finite -> None (JSON null). _num(None) passes through; _num(NaN) would emit an
    unparseable bare NaN token (breaks r.json()/JSON.parse)."""
    if v is None:
        return None
    if isinstance(v, float) and not math.isfinite(v):
        return None
    return v


def dga_series(m, name: str) -> list:
    """A collector's recorded values (one per step), or [] when the model doesn't collect `name`."""
    return m.data(name) if name in getattr(m, "_collectors", {}) else []


def dga_wealth(m) -> list:
    """Each living agent's two-good wealth, sugar + spice (D8), as gini_wealth uses it."""
    return [a.good["sugar"] + a.good["spice"] for a in m.agents]


def make_dga(seed: int = 42, steps: int = 100, *, n: int = 250,
             landscape: str = "peaks", breeds: object = "basic") -> Trace:
    """Two-good Sugarscape-with-exchange = distributed genetic algorithm (Johnson, Caton, Miljkovic &
    Rayamajhee). Canonical zero-spend base DGA: exchange + reproduction + herding, rule decisions, the
    BASIC breed (so mean_r / basic_share / mean_gamma are meaningful — the Hayekian mutation-rate
    self-regulation signature). Each grid cell PACKS both goods as sugar*1000 + spice (see snapshot),
    so the viewer can colour sugar (amber) vs spice (violet) distinctly and no agent renders on visibly
    empty land. Two-good economics is also told through the series (price, Gini, TFP, mean_r, capital,
    births).

    `landscape="split"` (with breeds="evolve" and a large `n`) produces the supply-chain map: the two
    mountains sit ON the SW->NE divide, so both goods are locally reachable and the population survives
    under the single fixed Leontief rule. This is the Python instance of the split view shown live in
    the viewer's endojs engine.
    Non-finite scalars (e.g. average_price before the first trade) are emitted as JSON null, never NaN.
    """
    from models.sugarscape import SugarscapeModel, gini

    m = SugarscapeModel(n=n, width=50, height=50, seed=seed,
                        exchange=True, reproduction=True, herding=True,
                        decisions="rule", breeds=breeds, landscape=landscape)

    def combined_level(cell) -> int:
        return int(m.field.value["sugar"].get(cell, 0)) + int(m.field.value["spice"].get(cell, 0))

    all_cells = set(m.field.value["sugar"]) | set(m.field.value["spice"])
    max_cap = max((combined_level(c) for c in all_cells), default=1) or 1

    tr = Trace("dga", seed=seed, grid=(m.grid.width, m.grid.height), cell_kind="scalar")
    tr._legend = {"max": ("sugar+spice", str(max_cap))}  # noqa: SLF001 (reference emitter convenience)

    def last(name):
        s = dga_series(m, name)
        return san(s[-1]) if s else None

    def snapshot(t: int) -> None:
        cells = []
        for cell in all_cells:
            s = int(m.field.value["sugar"].get(cell, 0))
            p = int(m.field.value["spice"].get(cell, 0))
            if s + p > 0:
                # Pack BOTH goods into one scalar cell value: sugar*1000 + spice (levels are small
                # ints). The viewer's DGA render/tooltip unpack it to colour sugar (amber) vs spice
                # (violet) and report both — identical packing to the Endo.js live engine.
                cells.append((cell[0], cell[1], s * 1000 + p))
        agents = [m.grid.position_of(a) for a in m.agents]
        wealth = dga_wealth(m)
        scalars = {
            "population": len(m.agents),
            "average_price": last("average_price"),
            "gini_wealth": gini(wealth),
            "tfp": last("tfp"),
            "capital": last("capital"),
            "mean_r": last("mean_r"),
            "mean_theta": last("mean_theta"),
            "births": last("births"),
            "basic_share": last("basic_share"),
            "mean_gamma": last("mean_gamma"),
            "herder_share": last("herder_share"),
            "exchanges": last("exchanges"),
            "price_dispersion": last("price_dispersion"),
        }
        tr.frame(t, cells=cells, agents=agents,
                 scalars={k: v for k, v in scalars.items() if v is not None})

    snapshot(0)
    for t in range(1, steps + 1):
        m.step()
        snapshot(t)
    return tr


# --------------------------------------------------------------------------------------------------
def make_zi(seed: int = 42, periods: int = 25) -> Trace:
    from models.zi_traders import ZIMarketModel

    m = ZIMarketModel(seed=seed)
    tr = Trace("zi_traders", seed=seed, cell_kind="categorical")

    ce_series: list[float] = []
    mean_price_series: list[float] = []
    global_t = 0
    for _ in range(periods):
        m.market.reset_period()
        for a in m.agents:
            a.reset_period()
        stale = 0
        period_prices: list[int] = []
        for _tick in range(200):
            before = len(m.market.transactions)
            m.scheduler.step(m.agents, m.rng)
            m.ticks += 1
            global_t += 1
            new = m.market.transactions[before:]
            for price in new:
                tr.event(global_t, "trade", price=float(price))
                period_prices.append(int(price))
            if len(m.market.transactions) == before:
                stale += 1
                if stale >= 8 and m.market.best_bid is None and m.market.best_ask is None:
                    break
            else:
                stale = 0
        ce_series.append(float(m.ce_price))
        mean_price_series.append(
            sum(period_prices) / len(period_prices) if period_prices else float("nan")
        )

    tr.series("ce_price", ce_series)
    tr.series("mean_price_per_period", mean_price_series)
    return tr


# The DGA fixture matrix (mirrors the viewer's two discrete toggles and the native binaries' flags):
#   {peaks, split} x {evolve, basic}. Filename convention: python-dga[-split][-basic].trace.json, where
#   the bare name is the GA-breed (evolve) run and "-basic" is the all-Basic run. Peaks use n=250 (the
#   live default); split uses n=2000 (enough agents cross the divide). All run the single Leontief rule.
_DGA_MATRIX = {
    "dga":              dict(n=250,  landscape="peaks", breeds="evolve"),  # GA breed on,  no split
    "dga-basic":        dict(n=250,  landscape="peaks", breeds="basic"),   # GA breed off, no split
    "dga-split":        dict(n=2000, landscape="split", breeds="evolve"),  # GA breed on,  split
    "dga-split-basic":  dict(n=2000, landscape="split", breeds="basic"),   # GA breed off, split
}


def make_dga_variant(name: str):
    cfg = _DGA_MATRIX[name]
    return lambda seed=42, steps=100: make_dga(seed, steps, **cfg)


# --------------------------------------------------------------------------------------------------
def main() -> None:
    SAMPLES.mkdir(parents=True, exist_ok=True)
    builders = {
        "schelling": make_schelling,
        "sugarscape": make_sugarscape,
        "zi_traders": make_zi,
        **{name: make_dga_variant(name) for name in _DGA_MATRIX},
    }
    for name, build in builders.items():
        tr = build()
        path = SAMPLES / f"python-{name}.trace.json"
        tr.write(str(path))
        d = tr.to_dict()
        nframes = len(d.get("frames", []))
        nevents = len(d.get("events", []))
        print(f"wrote {path.relative_to(ROOT)}  frames={nframes} events={nevents} "
              f"series={list(d.get('series', {}))}")


if __name__ == "__main__":
    main()
