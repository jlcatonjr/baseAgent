"""Data collection with export (F1): sample a model's declared reporters and write them as tidy tables.

`Collector` drives a model from outside: it calls `model.step()` and samples between steps. It does not use or change
`Model.collect`/`Model.data`, so `baseagent/model.py` is untouched (it is part of Experiment 1's harness identity,
`baseagent/production/identity.py`).

When a value is measured (E-OUT-01, error catalogue v1.1). A sample at tick `t` is taken after the `t`-th call to
`model.step()` has returned and before the next one; the sample at t=0 is taken before the first step. Every table
records this as its `point` ("after_step"), together with the sampling interval `every`. The last tick is always
sampled, whatever `every` is.

Table format `baseagent-table/v1` (`baseagent/schemas/table.schema.json`): one table per level. A model table has
the key column `t`; an agent table has `t` and `agent`; then one column per reporter, in declaration order. Rows are
lists in column order (tidy: one row per sample, or per agent per sample).
"""
from __future__ import annotations

import csv
import io
import json
import time
from typing import Optional

from .declare import Declaration

TABLE_SCHEMA = "baseagent-table/v1"
POINT = "after_step"


class Table:
    """One tidy table. `columns` are dicts (name, unit, description, role: "key" or "value")."""

    def __init__(self, model: str, level: str, columns: list, every: int, time_unit: str = "tick") -> None:
        self.time_unit = time_unit
        self.model = model
        self.level = level
        self.columns = columns
        self.every = every
        self.rows: list = []

    def to_dict(self) -> dict:
        return {"schema": TABLE_SCHEMA, "model": self.model, "level": self.level,
                "point": "end_of_period" if self.time_unit == "period" else POINT, "time_unit": self.time_unit,
                "every": self.every, "columns": self.columns, "rows": self.rows}

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), separators=(",", ":"), allow_nan=False)

    def to_csv(self) -> str:
        buf = io.StringIO()
        w = csv.writer(buf, lineterminator="\n")
        w.writerow([c["name"] for c in self.columns])
        for row in self.rows:
            w.writerow(["" if v is None else v for v in row])
        return buf.getvalue()


class Collector:
    """Samples one model run's declared reporters."""

    def __init__(self, declaration: Declaration, *, every: int = 1, levels=("model", "agent")) -> None:
        if not isinstance(every, int) or every < 1:
            raise ValueError("every is a positive number of ticks")
        if not set(levels) <= {"model", "agent"}:
            raise ValueError("levels are 'model' and/or 'agent'")
        self.decl = declaration
        self.every = every
        unit = "period" if declaration.time_unit == "period" else "tick"     # the key's unit is the model's time unit
        key_t = {"name": "t", "unit": unit, "description": f"{unit} at which the sample was taken", "role": "key"}
        key_a = {"name": "agent", "unit": None, "description": "agent id (aid)", "role": "key"}
        self.tables: dict = {}
        for level, keys in (("model", [key_t]), ("agent", [key_t, key_a])):
            reps = declaration.of_level(level)
            if reps and level in levels:
                cols = keys + [{**r.to_dict(), "role": "value"} for r in reps]
                for c in cols:
                    c.pop("level", None)
                self.tables[level] = Table(declaration.model, level, cols, every, declaration.time_unit)
        self._last_t: Optional[int] = None
        self.trace = None             # the run's Trace, when the declaration has trace hooks

    def sample(self, model) -> None:
        """Record one sample at the model's current tick (twice at the same tick records nothing new)."""
        t = int(model.ticks)
        if t == self._last_t:
            return
        self._last_t = t
        if self.decl.trace_start is not None:
            if self.trace is None:
                self.trace = self.decl.trace_start(model)
            self.decl.trace_frame(model, self.trace)
        if "model" in self.tables:
            mv = self.decl.model_view(model)
            self.tables["model"].rows.append([t] + [r.value(mv) for r in self.decl.of_level("model")])
        if "agent" in self.tables:
            reps = self.decl.of_level("agent")
            rows = self.tables["agent"].rows
            for aid, fv in self.decl.agent_views(model):
                rows.append([t, aid] + [r.value(fv) for r in reps])

    def _stopped(self, model) -> bool:
        """True when the declared stop condition holds now (it reads the frozen model facet, records nothing)."""
        return self.decl.stop is not None and bool(self.decl.stop(self.decl.model_view(model)))

    def drive(self, model, steps: int, *, max_wall_s: Optional[float] = None) -> dict:
        """Run up to `steps` steps, sampling as described above. Returns the outcome:
        {"status": "completed" | "censored", "reason": str, "steps_done": int}.

        "completed" means the requested steps ran, or the declared stop condition held. "censored" means a limit cut
        the run short: the time limit, or the step limit when the model declares a stop condition that had not yet
        held. An exception from the model propagates (the run record marks the run "failed"); the samples taken so
        far stay in the tables."""
        if not isinstance(steps, int) or steps < 0:
            raise ValueError("steps is a non-negative number of ticks")
        start = time.perf_counter()
        self.sample(model)
        if self._stopped(model):
            return {"status": "completed", "reason": "stop condition held at t=0", "steps_done": 0}
        done = 0
        while done < steps:
            if max_wall_s is not None and time.perf_counter() - start > max_wall_s:
                self.sample(model)
                return {"status": "censored", "reason": f"time limit of {max_wall_s:g} s reached after {done} "
                        f"of {steps} steps (host-dependent)", "steps_done": done}
            model.step()
            done += 1
            if done % self.every == 0 or done == steps:
                self.sample(model)
            if self._stopped(model):
                self.sample(model)
                return {"status": "completed", "reason": f"stop condition held at t={int(model.ticks)}",
                        "steps_done": done}
        if self.decl.stop is not None:
            return {"status": "censored", "reason": f"step limit of {steps} reached before the stop condition held",
                    "steps_done": done}
        return {"status": "completed", "reason": f"ran the {steps} requested steps", "steps_done": done}

    def last(self) -> dict:
        """The last sample's model-level values ({} without model reporters): a run's final outputs."""
        tab = self.tables.get("model")
        if not tab or not tab.rows:
            return {}
        return {c["name"]: v for c, v in zip(tab.columns[1:], tab.rows[-1][1:])}

