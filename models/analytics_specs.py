"""Analytics specs for the shipped plain models: a factory and a `Declaration` each (report 06, F6).

    python -m baseagent.analytics.batch --spec models.analytics_specs:SCHELLING --design design.json --out runs/x

A spec sits BESIDE its model and edits nothing in it. The facets read what the model already exposes to its own
observers (`SchellingModel.mean_same_kind_fraction`, `count_unhappy`, the grid's positions, each agent's public
`kind` and its `happy()`), and return scalars only, so the analysis side never holds an agent or the grid.
"""
from __future__ import annotations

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
