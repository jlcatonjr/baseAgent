"""Trace emitter — the language-neutral viz data contract (`baseagent-trace/v1`).

A `Trace` accumulates frames / series / events from a model run and serializes to the JSON shape
that `viz/trace-schema.md` defines. Every language port emits the *same* shape; the D3 template
(`viz/index.html`) renders any conforming trace with no knowledge of the producing language. This is
the Python reference emitter, used by `viz/make_samples.py` to generate `viz/samples/*.trace.json`.

The trace is *data*, not a capability: it is written by the model (the authority root), never by an
agent. An agent has no `Trace` in its endowment — recording the run is a model-side concern, exactly
as the grid/market are model-owned (doc 01 §3). This keeps POLA intact: nothing an agent can reach
lets it observe or edit the global trace.
"""
from __future__ import annotations

import json
from typing import Iterable


class Trace:
    """Builder for one `baseagent-trace/v1` document.

    Usage (model-side):
        tr = Trace("schelling", seed=42, grid=(30, 30), cell_kind="categorical",
                   legend={0: ("empty", "#eee"), 1: ("A", "#1f77b4"), 2: ("B", "#d62728")})
        tr.frame(t, cells=[(x, y, kind), ...], scalars={"segregation": 0.5})
        tr.series("segregation", [...])          # or accumulate via frame scalars, then .lift_series()
        tr.event(t=3, kind="trade", price=104.0)
        tr.write("viz/samples/python-schelling.trace.json")
    """

    def __init__(
        self,
        model: str,
        *,
        seed: int | None = None,
        grid: tuple[int, int] | None = None,
        legend: dict | None = None,
        cell_kind: str = "categorical",
    ) -> None:
        self.model = model
        self.seed = seed
        self.grid = grid
        self.cell_kind = cell_kind
        self._legend = dict(legend) if legend else None
        self._frames: list[dict] = []
        self._series: dict[str, list] = {}
        self._events: list[dict] = []

    # -- accumulation ------------------------------------------------------------------------
    def frame(
        self,
        t: int,
        *,
        cells: Iterable[tuple[int, int, float]] | None = None,
        scalars: dict | None = None,
        agents: Iterable[tuple[int, int]] | None = None,
    ) -> None:
        """Record one tick. `cells` are only the notable cells as (x, y, value); `scalars` are the
        per-tick metrics (also auto-lifted into `series` on write). `agents` is an OPTIONAL overlay of
        agent positions as (x, y) — drawn as markers ON TOP of the cell layer (used by Sugarscape, whose
        `cells` are the sugar heatmap, so the agents need their own layer to be visible)."""
        f: dict = {"t": t}
        if cells is not None:
            f["cells"] = [[int(x), int(y), _num(v)] for (x, y, v) in cells]
        if agents is not None:
            f["agents"] = [[int(x), int(y)] for (x, y) in agents]
        if scalars:
            f["scalars"] = {k: _num(v) for k, v in scalars.items()}
        self._frames.append(f)

    def series(self, name: str, values: Iterable) -> None:
        """Attach a named standalone time-series (used when there are no per-frame scalars)."""
        self._series[name] = [_num(v) for v in values]

    def event(self, t: int, kind: str, **fields) -> None:
        """Record a point event (e.g. a ZI trade). Extra keyword fields are carried through."""
        ev = {"t": int(t), "kind": kind}
        ev.update({k: _num(v) for k, v in fields.items()})
        self._events.append(ev)

    # -- serialization -----------------------------------------------------------------------
    def to_dict(self) -> dict:
        doc: dict = {"schema": "baseagent-trace/v1", "model": self.model}
        if self.seed is not None:
            doc["seed"] = self.seed
        if self.grid is not None:
            doc["grid"] = {"width": self.grid[0], "height": self.grid[1]}
        if self._legend is not None:
            doc["legend"] = {
                str(k): {"label": lbl, "color": col} for k, (lbl, col) in self._legend.items()
            }
        doc["cell_kind"] = self.cell_kind
        if self._frames:
            doc["frames"] = self._frames
        # Auto-lift per-frame scalars into aligned series (so the D3 line panel always has data),
        # without clobbering any explicitly-attached series of the same name.
        lifted = self._lift_frame_scalars()
        merged = {**lifted, **self._series}
        if merged:
            doc["series"] = merged
        if self._events:
            doc["events"] = self._events
        return doc

    def _lift_frame_scalars(self) -> dict[str, list]:
        names: list[str] = []
        for f in self._frames:
            for k in f.get("scalars", {}):
                if k not in names:
                    names.append(k)
        out: dict[str, list] = {}
        for name in names:
            out[name] = [f.get("scalars", {}).get(name) for f in self._frames]
        return out

    def to_json(self, *, indent: int | None = None) -> str:
        return json.dumps(self.to_dict(), indent=indent)

    def write(self, path: str, *, indent: int | None = None) -> str:
        import os

        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(self.to_json(indent=indent))
        return path


def _num(v):
    """Coerce numpy/decimal-ish and round floats lightly for compact, stable JSON."""
    if isinstance(v, bool):
        return v
    if isinstance(v, float):
        return round(v, 6)
    if isinstance(v, int):
        return v
    try:
        f = float(v)
        return round(f, 6)
    except (TypeError, ValueError):
        return v
