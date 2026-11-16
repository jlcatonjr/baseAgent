"""The seam registry. Spec modules register their own seams; `augment` imports no model.

A spec module calls `register(spec, fixtures=...)` at import time. `fixtures` is a zero-argument callable returning
``{name: (agent, render_kwargs)}``: deterministic stand-in agents the CLI and the golden tests render cards for.
`load(modules)` imports the named spec modules (explicit paths only; `DEFAULT_MODULES` lists the ones in this
repository, which only a source checkout has, since `models/` is not packaged).
"""
from __future__ import annotations

import importlib
from typing import Callable, Iterable, Optional

from .card import ScriptSpec

#: Spec modules in this repository (a source checkout). Data only: nothing is imported until `load`.
DEFAULT_MODULES = ("baseagent.markets.script_seams", "models.script_seams")

_SEAMS: dict = {}
_FIXTURES: dict = {}


def register(spec: ScriptSpec, fixtures: Optional[Callable] = None) -> ScriptSpec:
    prev = _SEAMS.get(spec.seam)
    if prev is not None and prev is not spec:
        raise ValueError(f"seam {spec.seam!r} is already registered by another spec")
    _SEAMS[spec.seam] = spec
    if fixtures is not None:
        _FIXTURES[spec.seam] = fixtures
    return spec


def load(modules: Iterable[str] = DEFAULT_MODULES) -> dict:
    for m in modules:
        importlib.import_module(m)
    return dict(_SEAMS)


def get(seam: str) -> ScriptSpec:
    try:
        return _SEAMS[seam]
    except KeyError:
        raise KeyError(f"unknown seam {seam!r}; registered: {sorted(_SEAMS)}") from None


def fixtures(seam: str) -> dict:
    f = _FIXTURES.get(seam)
    return f() if f is not None else {}


def seams() -> dict:
    return dict(_SEAMS)


__all__ = ["DEFAULT_MODULES", "register", "load", "get", "fixtures", "seams"]
