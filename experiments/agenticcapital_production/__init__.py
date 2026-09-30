"""Experiment 1's production layer (Agentic Capital), maintained by the harness (K9 step 3; spec Part A, A12).

Kevin Vallier's Experiment 1 keeps its science in `Projects/AgenticCapital/experiment1/`: the market worlds and the
period driver with its per-period checks (`sim/ac_sim.py`), the prompts, the reliability-screen panel and the
diagnostics' statistics (`sim/screen.py`, `sim/diagnostics.py`), the control runs and the pre-registered analysis.
This package holds the production layer that the experiment's own code used to carry, moved here unchanged in
behaviour (Kevin's 136 tests are the acceptance gate):

  * `identity.py`: the pinned harness files and the composition of the code identity from its science, production
    and harness parts (K-b), and the verified-harness check for paid work;
  * `journal.py`: the durable run journal, its reconciliation, resumption and finalization;
  * `decider.py`: the one decider call behind which the retries, the call cap, the coordinator's gate and the
    journal's request and receipt records sit (K-a), and the model clients (mediated, recorded);
  * `llm_runner.py`: the paid-run coordinator and writer, and the production entry points;
  * `calllog.py`: the durable record of standalone calls (the screen and the reversed-menu diagnostic);
  * `service.py`: the one service-identity rule (the analysis freeze follows it here, K-e).

The experiment imports this package from its pinned harness checkout (`experiment1/baseAgent`), so the package is part
of the pin: `identity.compose` refuses a copy loaded from anywhere else, hashes every file of the package into the code
identity, and the dirty check covers it.

Binding. The production modules reach the experiment's simulation module (the science) through `bind()`, which the
simulation calls when it is imported, never by a bare-module import of their own. One simulation per process: a second,
different module is refused, so no two copies of the science (and of its classes and exceptions) can mix.
"""
import importlib
import os
import sys

_SCIENCE = None


def bind(module):
    """Bind the experiment's simulation module (called by `ac_sim` at import). Rebinding to another module fails."""
    global _SCIENCE
    if _SCIENCE is not None and _SCIENCE is not module:
        raise RuntimeError(f'the production layer is already bound to the simulation at {_SCIENCE.__file__}; '
                           f'refusing a second one at {getattr(module, "__file__", module)}')
    _SCIENCE = module
    return module


def science():
    """The bound simulation module."""
    if _SCIENCE is None:
        raise RuntimeError("the production layer has no simulation bound: import the experiment's ac_sim first")
    return _SCIENCE


def science_module(name):
    """A module of the experiment's own folders (sim/, analysis/), such as `screen`, `diagnostics`, `analyze` or
    `planner`, loaded under its own name as the experiment's scripts load it. A module of that name already loaded
    from anywhere else is refused (a shadowed module: seam-map risk 6), so there is never a second copy."""
    S = science()
    dirs = (S.HERE, os.path.join(S.ROOT, 'analysis'))
    for d in dirs:
        path = os.path.join(d, name + '.py')
        if os.path.isfile(path):
            break
    else:
        raise ImportError(f'{name} is not a module of the experiment at {S.ROOT}')
    mod = sys.modules.get(name)
    if mod is None:
        if d not in sys.path:
            sys.path.insert(0, d)
        mod = importlib.import_module(name)
    got = getattr(mod, '__file__', None)
    if not got or os.path.realpath(got) != os.path.realpath(path):
        raise ImportError(f'module {name!r} is loaded from {got}, not from the experiment ({path}): refused as shadowed')
    return mod
