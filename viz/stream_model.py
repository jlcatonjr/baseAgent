"""stream_model.py — run a Python reference model LIVE, tick by tick, emitting one NDJSON line per
frame to stdout so the viz backend (viz/live-server.mjs) can relay it as it happens. This is the
Python entry in the "live native" execution tier used to compare per-implementation speed.

Protocol (one JSON object per line):
    {"kind":"meta", "model":..., "grid":{"width":w,"height":h}?, "cell_kind":..., "legend":{...}?}
    {"kind":"frame","t":k,"dt_us":<compute microseconds for THIS tick>, "cells":[[x,y,v]...]?,
                    "agents":[[x,y]...]?, "scalars":{...}?, "events":[{...}]?}
    {"kind":"done","ticks":n,"total_us":<total compute microseconds>}

`dt_us` is the model's OWN step() wall-clock (excluding serialization / stdout), so the browser reads
the implementation's speed, not the pipe's. Frame shapes MATCH make_samples.py so the viz renders them
with the existing trace/live renderer.

Usage:  python3 viz/stream_model.py <schelling|sugarscape|zi|axtell|dga> --stream [--seed N --n N
        --steps N --crossover F --basic-frac F --threshold F --split --basic --evolve-breed]
"""
from __future__ import annotations

import argparse
import json
import pathlib
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def _emit(obj) -> None:
    sys.stdout.write(json.dumps(obj, separators=(",", ":")) + "\n")
    sys.stdout.flush()


def _now_us() -> int:
    return time.perf_counter_ns() // 1000


# -- spatial models: one grid frame per tick ------------------------------------------------------
def _schelling_legend(num_types: int) -> dict:
    """HSL legend matching schellingLegend() in ports/endojs/models/schelling.mjs: key 0 = empty,
    keys 1..num_types are the 0-based types coloured hsl(((k-1)/n)*360, 70%, 50%)."""
    n = max(2, min(10, int(num_types)))
    legend = {"0": ["empty", "#1a1d26"]}
    for k in range(1, n + 1):
        legend[str(k)] = [f"type {k - 1}", f"hsl({round((k - 1) / n * 360)},70%,50%)"]
    return legend


def run_schelling(a) -> None:
    from models.schelling import SchellingModel
    num_types = max(2, min(10, int(a.num_types if a.num_types is not None else 2)))
    pct_vacant = a.pct_vacant if a.pct_vacant is not None else 0.2
    density = max(0.0, min(1.0, 1.0 - pct_vacant))
    threshold = a.threshold if a.threshold is not None else 0.55
    m = SchellingModel(width=30, height=30, seed=a.seed, num_types=num_types, density=density, threshold=threshold)
    _emit({"kind": "meta", "model": "schelling", "grid": {"width": m.grid.width, "height": m.grid.height},
           "cell_kind": "categorical", "legend": _schelling_legend(num_types)})

    def frame(t, dt):
        cells = [[*m.grid.position_of(ag), ag.kind + 1] for ag in m.agents]
        _emit({"kind": "frame", "t": t, "dt_us": dt, "cells": cells,
               "scalars": {"segregation": m.mean_same_kind_fraction(), "unhappy": m.count_unhappy()}})
    # Quiescence: stop once no agent is unhappy (t>3), mirroring the in-browser engine, so the run
    # ends at convergence instead of grinding out identical frames to the large --steps ceiling.
    _drive(m, a.steps or 60, frame, should_stop=lambda t: t > 3 and m.count_unhappy() == 0)


def run_sugarscape(a) -> None:
    from models.sugarscape import SugarscapeModel, gini
    m = SugarscapeModel(n=a.n or 400, width=50, height=50, seed=a.seed)
    _emit({"kind": "meta", "model": "sugarscape", "grid": {"width": m.grid.width, "height": m.grid.height},
           "cell_kind": "scalar", "legend": {"max": ["sugar", str(max(m.field.capacity.values()) or 1)]}})

    def frame(t, dt):
        cells = [[c[0], c[1], lv] for c, lv in m.field.sugar.items() if lv > 0]
        agents = [list(m.grid.position_of(ag)) for ag in m.agents]
        w = [ag.sugar for ag in m.agents]
        _emit({"kind": "frame", "t": t, "dt_us": dt, "cells": cells, "agents": agents,
               "scalars": {"population": len(m.agents), "total_sugar_held": sum(w), "gini": gini(w)}})
    _drive(m, a.steps or 60, frame)


def run_dga(a) -> None:
    from models.sugarscape import SugarscapeModel, gini
    breeds = "evolve" if a.evolve_breed else ("basic" if (a.basic_frac is None or a.basic_frac >= 1)
                                              else ("optimizer" if a.basic_frac <= 0 else a.basic_frac))
    n = a.n or (2000 if a.split else 250)
    m = SugarscapeModel(n=n, width=50, height=50, seed=a.seed, exchange=True, reproduction=True,
                        herding=True, decisions="rule", breeds=breeds,
                        crossover_rate=(a.crossover if a.crossover is not None else 0.5),
                        landscape=("split" if a.split else "peaks"))
    _emit({"kind": "meta", "model": "dga", "grid": {"width": m.grid.width, "height": m.grid.height},
           "cell_kind": "scalar", "legend": {"max": ["sugar+spice", "4"]}})

    def last(name):
        s = m.data(name) if name in getattr(m, "_collectors", {}) else []
        v = s[-1] if s else None
        return None if (v is None or (isinstance(v, float) and v != v)) else v

    def frame(t, dt):
        cells = []
        for cell in set(m.field.value["sugar"]) | set(m.field.value["spice"]):
            s = int(m.field.value["sugar"].get(cell, 0)); p = int(m.field.value["spice"].get(cell, 0))
            if s + p > 0:
                cells.append([cell[0], cell[1], s * 1000 + p])
        agents = [list(m.grid.position_of(ag)) for ag in m.agents]
        wealth = [ag.good["sugar"] + ag.good["spice"] for ag in m.agents]
        sc = {"population": len(m.agents), "average_price": last("average_price"),
              "gini_wealth": gini(wealth), "tfp": last("tfp"), "capital": last("capital"),
              "mean_r": last("mean_r"), "births": last("births"), "basic_share": last("basic_share"),
              "mean_gamma": last("mean_gamma"), "herder_share": last("herder_share"),
              "exchanges": last("exchanges"), "price_dispersion": last("price_dispersion")}
        _emit({"kind": "frame", "t": t, "dt_us": dt, "cells": cells, "agents": agents,
               "scalars": {k: v for k, v in sc.items() if v is not None}})
    _drive(m, a.steps or 100, frame, stop_on_empty=True)


def _drive(m, steps, frame, stop_on_empty=False, should_stop=None):
    total = 0
    frame(0, 0)
    t = 0
    for t in range(1, steps + 1):
        t0 = _now_us()
        m.step()
        dt = _now_us() - t0
        total += dt
        frame(t, dt)
        if stop_on_empty and len(m.agents) == 0:
            break
        if should_stop is not None and should_stop(t):   # quiescence (e.g. schelling unhappy==0)
            break
    _emit({"kind": "done", "ticks": t, "total_us": total})


# -- non-spatial models: emit per-period scalars + trade events -----------------------------------
def run_zi(a) -> None:
    from models.zi_traders import ZIMarketModel
    m = ZIMarketModel(seed=a.seed)
    _emit({"kind": "meta", "model": "zi", "cell_kind": "categorical"})
    total = 0; gt = 0; periods = a.steps or 25
    for k in range(periods):
        t0 = _now_us()
        m.market.reset_period()
        for ag in m.agents:
            ag.reset_period()
        prices = []; stale = 0; evts = []
        for _tick in range(200):
            before = len(m.market.transactions)
            m.scheduler.step(m.agents, m.rng); m.ticks += 1; gt += 1
            for price in m.market.transactions[before:]:
                evts.append({"t": gt, "kind": "trade", "price": float(price)}); prices.append(int(price))
            if len(m.market.transactions) == before:
                stale += 1
                if stale >= 8 and m.market.best_bid is None and m.market.best_ask is None:
                    break
            else:
                stale = 0
        dt = _now_us() - t0; total += dt
        mean_p = (sum(prices) / len(prices)) if prices else None
        _emit({"kind": "frame", "t": k, "dt_us": dt, "events": evts,
               "scalars": {"ce_price": float(m.ce_price), "mean_price_per_period": mean_p}})
    _emit({"kind": "done", "ticks": periods, "total_us": total})


def run_axtell(a) -> None:
    from models.axtell_firms import AxtellModel, ModelParams
    m = AxtellModel(seed=a.seed, params=ModelParams(n_max=a.n or 1000))
    _emit({"kind": "meta", "model": "axtell", "cell_kind": "categorical"})

    def scalars():
        sizes = m.firm_sizes()
        nf = len(sizes) or 1
        return {"n_firms": len(sizes), "mean_firm_size": m.params.n_max / nf,
                "largest_firm_size": m.largest_firm_size(), "mean_effort": m.mean_effort(),
                "free_rider_share": m.free_rider_share(), "total_output": sum(m.firm_outputs().values())}

    total = 0; steps = a.steps or 40
    _emit({"kind": "frame", "t": 0, "dt_us": 0, "scalars": scalars()})
    for t in range(1, steps + 1):
        t0 = _now_us(); m.run_period(); dt = _now_us() - t0; total += dt
        _emit({"kind": "frame", "t": t, "dt_us": dt, "scalars": scalars()})
    _emit({"kind": "done", "ticks": steps, "total_us": total})


RUNNERS = {"schelling": run_schelling, "sugarscape": run_sugarscape, "dga": run_dga,
           "zi": run_zi, "axtell": run_axtell}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("model", choices=list(RUNNERS))
    ap.add_argument("--stream", action="store_true")   # accepted for symmetry with the native binaries
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--n", type=int, default=None)
    ap.add_argument("--steps", type=int, default=None)
    ap.add_argument("--crossover", type=float, default=None)
    ap.add_argument("--basic-frac", dest="basic_frac", type=float, default=None)
    ap.add_argument("--threshold", type=float, default=None)
    ap.add_argument("--num-types", dest="num_types", type=int, default=None)
    ap.add_argument("--pct-vacant", dest="pct_vacant", type=float, default=None)
    ap.add_argument("--split", action="store_true")
    ap.add_argument("--basic", action="store_true")
    ap.add_argument("--evolve-breed", dest="evolve_breed", action="store_true")
    a = ap.parse_args()
    RUNNERS[a.model](a)


if __name__ == "__main__":
    main()
