"""Declarations (F6): what a model says about its own outputs, so that analytics applications stay generic.

A `Declaration` names the model's reporters (their level, unit and meaning), the two read-only FACETS the reporters
read, and a few display hints. It is written by the modeller, beside the model, and never edits the model.

POLA (report 06 §6.1, F1). A reporter never receives the model or an agent:

  * `model_facet(model)` and `agent_facet(model, agent)` are modeller-written functions on the model side. They read what
    they choose and return a mapping of SCALARS (bool, int, float, str or None).
  * `freeze()` checks that every value is a scalar and returns a read-only `MappingProxyType`, so no object reference
    (an agent, a capability, a grid) can cross into a reporter, and a reporter cannot write back.
  * A `Reporter` either names a facet key (`fn=None`) or derives a value from the frozen facet (`fn(facet)`).

The facet functions themselves are trusted, modeller-authored code, the same trust the model's own `step()` has
(`models/schelling.py`, "Honest POLA ceiling"); they must only read (a facet that draws from the model's RNG would
change the run). What the facet boundary buys is that a reporter is GIVEN only the facets, never the agents. It runs
in the same process with ordinary Python authority, so this is a discipline, like the rest of Python POLA here, not a
runtime boundary.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Callable, Iterable, Mapping, Optional

LEVELS = ("model", "agent")
SCALAR_TYPES = (bool, int, float, str, type(None))


class DeclarationError(ValueError):
    """A declaration that cannot be used: a duplicate name, an unknown level, a facet a reporter needs but the
    declaration lacks, or a facet value that is not a scalar."""


def freeze(facet: Mapping, *, where: str) -> Mapping:
    """`facet` as a read-only mapping of scalars. A non-finite float becomes None (JSON has no NaN); any non-scalar
    value raises `DeclarationError`, naming the key and its type but never its value."""
    if not isinstance(facet, Mapping):
        raise DeclarationError(f"{where}: a facet must be a mapping, not {type(facet).__name__}")
    out = {}
    for k, v in facet.items():
        if not isinstance(k, str):
            raise DeclarationError(f"{where}: facet keys must be strings, not {type(k).__name__}")
        if not isinstance(v, SCALAR_TYPES):
            raise DeclarationError(f"{where}: facet value {k!r} is a {type(v).__name__}; facets carry scalars only")
        if isinstance(v, float) and not math.isfinite(v):
            v = None
        out[k] = v
    return MappingProxyType(out)


@dataclass(frozen=True)
class Reporter:
    """One recorded quantity. `level` is "model" (one value per sample) or "agent" (one value per agent per sample).
    `fn` derives the value from the frozen facet; when it is None the value is `facet[name]`.
    `cumulative` (model level only) says the value is a count per tick (e.g. units exchanged), so its running total is
    a clock: the analytics app then offers "cumulative <name>" as an x-axis, for runs sampled every tick. A missing
    sample counts as 0 in that total."""
    name: str
    level: str = "model"
    unit: Optional[str] = None
    description: str = ""
    fn: Optional[Callable[[Mapping], object]] = None
    cumulative: bool = False

    def value(self, facet: Mapping):
        v = self.fn(facet) if self.fn is not None else facet.get(self.name)
        if not isinstance(v, SCALAR_TYPES):
            raise DeclarationError(f"reporter {self.name!r} returned a {type(v).__name__}; reporters return scalars")
        if isinstance(v, float) and not math.isfinite(v):
            return None
        return v

    def to_dict(self) -> dict:
        d = {"name": self.name, "level": self.level, "unit": self.unit, "description": self.description}
        if self.cumulative:              # written only when set, so a declaration without it reads as before
            d["cumulative"] = True
        return d


@dataclass(frozen=True)
class Declaration:
    """What a model declares for analytics.

    model        the model's name, as in its traces.
    reporters    the recorded quantities (`Reporter`).
    model_facet  model -> mapping of scalars (needed by model-level reporters and by `stop`).
    agent_facet  (model, agent) -> mapping of scalars (needed by agent-level reporters).
    agents       model -> the agents to sample (default: `model.agents`).
    stop         frozen model facet -> True when the model has finished on its own (a run that stops this way is
                 "completed"; one cut off by a step or time limit first is "censored").
    trace_start  model -> an empty `baseagent.trace.Trace` (its header: name, seed, grid, legend), optional.
    trace_frame  (model, trace) -> None: add the current tick's frame. Called at every sample, so the trace and the
                 tables share their ticks. Both trace hooks are model-side code, like the facets.
    augmented    True when any agent may hold the LLM capability. The v1 batch runner refuses such a declaration, with or
                 without a budget, until it can meter spending (report 06 §6.1, F3, and §12).
    warmup       a display hint, in ticks: the window M1 marks as warm-up. Not used in any computation here.
    portrayal    a display hint for viewers (free-form JSON, e.g. {"kind": "grid"}); not interpreted here.
    time_unit    "tick" (default) or "period": what one `model.step()` advances (contract C1). Tables then record the
                 point "end_of_period" instead of "after_step".
    run_meta     model -> {"reference": {name: scalar}}: run-level reference values (e.g. a market's competitive price)
                 written into the run record once the run ends. Model-side code, like the facets.
    """
    model: str
    reporters: tuple = ()
    model_facet: Optional[Callable] = None
    agent_facet: Optional[Callable] = None
    agents: Optional[Callable] = None
    stop: Optional[Callable[[Mapping], bool]] = None
    trace_start: Optional[Callable] = None
    trace_frame: Optional[Callable] = None
    augmented: bool = False
    warmup: Optional[int] = None
    portrayal: Optional[Mapping] = field(default=None)
    time_unit: str = "tick"
    run_meta: Optional[Callable] = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "reporters", tuple(self.reporters))
        if not self.model:
            raise DeclarationError("a declaration needs the model's name")
        names = [r.name for r in self.reporters]
        dup = sorted({n for n in names if names.count(n) > 1})
        if dup:
            raise DeclarationError(f"duplicate reporter names: {dup}")
        for r in self.reporters:
            if r.level not in LEVELS:
                raise DeclarationError(f"reporter {r.name!r}: level must be one of {LEVELS}, not {r.level!r}")
            if not isinstance(r.cumulative, bool):
                raise DeclarationError(f"reporter {r.name!r}: cumulative is True or False")
            if r.cumulative and r.level != "model":
                raise DeclarationError(f"reporter {r.name!r}: only a model-level reporter can be cumulative")
            if r.name in ("t", "agent"):
                raise DeclarationError(f"reporter name {r.name!r} is reserved for a table key")
        if self.of_level("model") and self.model_facet is None:
            raise DeclarationError("model-level reporters need a model_facet")
        if self.of_level("agent") and self.agent_facet is None:
            raise DeclarationError("agent-level reporters need an agent_facet")
        if self.stop is not None and self.model_facet is None:
            raise DeclarationError("a stop condition reads the model facet; declare a model_facet")
        if (self.trace_start is None) != (self.trace_frame is None):
            raise DeclarationError("declare both trace_start and trace_frame, or neither")
        if self.time_unit not in ("tick", "period"):
            raise DeclarationError("time_unit is 'tick' or 'period'")
        if self.warmup is not None and (not isinstance(self.warmup, int) or self.warmup < 0):
            raise DeclarationError("warmup is a non-negative number of ticks")

    def of_level(self, level: str) -> tuple:
        return tuple(r for r in self.reporters if r.level == level)

    def model_view(self, model) -> Mapping:
        return freeze(self.model_facet(model), where=f"{self.model} model facet")

    def agent_views(self, model) -> Iterable:
        """(agent id, frozen agent facet) for each sampled agent. The id is the agent's `aid` when it is a scalar,
        else its `repr`; the agent object itself never leaves this method."""
        population = self.agents(model) if self.agents is not None else model.agents
        for a in population:
            aid = getattr(a, "aid", None)
            yield (aid if isinstance(aid, SCALAR_TYPES) else repr(aid)), freeze(self.agent_facet(model, a),
                                                                                  where=f"{self.model} agent facet")

    def to_dict(self) -> dict:
        """The declaration as JSON (no functions): written into every run record and manifest."""
        return {"model": self.model, "reporters": [r.to_dict() for r in self.reporters],
                "augmented": bool(self.augmented), "warmup": self.warmup,
                "portrayal": dict(self.portrayal) if self.portrayal is not None else None,
                "has_stop": self.stop is not None, "has_trace": self.trace_start is not None,
                "time_unit": self.time_unit}
