"""The production layer of the Agentic Capital experiments, maintained by the harness (K9 step 3; spec Part A, A12).

It serves Experiment 1 (its paid runs, screens and diagnostics) and, experimentally, Experiment 2 (its script-mode
driver, its controls and its confirmatory runner). Each experiment keeps its science in its own directory: for
Experiment 1, `experiment1/` holds the market worlds and the period driver with its per-period checks
(`sim/ac_sim.py`), the prompts, the reliability-screen panel and the diagnostics' statistics (`sim/screen.py`,
`sim/diagnostics.py`), the control runs and the pre-registered analysis. This package holds the production layer that
Experiment 1's own code used to carry, moved here unchanged in behaviour (Experiment 1's 136 tests are the acceptance
gate), and the parts added for Experiment 2:

  * `identity.py`: the pinned harness files and the composition of the code identity from its science, production
    and harness parts (K-b), and the verified-harness check for paid work; since P02 also Experiment 2's identity
    schema and paid gate;
  * `journal.py`: the durable run journal, its reconciliation, resumption and finalization;
  * `decider.py`: the one decider call behind which the retries, the call cap, the coordinator's gate and the
    journal's request and receipt records sit (K-a), and the model clients (mediated, recorded);
  * `llm_runner.py`: the paid-run coordinator and writer, and the production entry points (internal);
  * `calllog.py`: the durable record of standalone calls (the screen and the reversed-menu diagnostic);
  * `service.py`: the one service-identity rule (the analysis freeze follows it here, K-e);
  * `conformance.py`: the uniformity manifest and its policy pin as the conformance gate's inputs, and the session
    assertion of each worker's sealed backend (K12 (e), (b));
  * `plans.py`: where the approved plan is recorded (inside the model directory, relative) and how the record is
    resolved (an absolute path only as the named legacy case) (K-d; the @security condition B2);
  * `failure_labels.py`: a descriptive second axis on the reliability screen's unusable replies, which never decides
    usability (internal);
  * `script_custody.py`: Experiment 2's custody adapter, the sealed per-trader decision seam through which a script
    trader's card reaches the decider (P03; internal);
  * `script_controls.py`: Experiment 2's offline control backends, the placebo and obedient controls and the traders'
    twin RNG streams (P03, X20; internal);
  * `spend.py`: the spend controls of paid runs from the installed wheel, the worst-case bound of one call and the
    append-only run ledger (Experiment 2's confirmatory runner, E2-12; internal).

The internal modules are not part of the public surface (`STABILITY.md`, "Not covered").

Experiment 1 imports this package from its pinned harness checkout (`experiment1/baseAgent`), so the package is part
of the pin: `identity.compose` refuses a copy loaded from anywhere else, hashes every file of the package into the code
identity, and the dirty check covers it.

Import order. Import the experiment's `ac_sim` FIRST; it imports this package, composes the code identity and then
binds itself. `identity`, `service`, `plans` and this `__init__` need no binding and may be imported at any time (the
analysis imports `service` and `plans` directly). `decider`, `journal`, `calllog` and `llm_runner` read the bound
simulation when they are imported (`science()`), so importing them before `ac_sim` fails with "no simulation bound".

Binding. The production modules reach the experiment's simulation module (the science) through `bind()`, which the
simulation calls when it is imported, never by a bare-module import of their own. One simulation per process: a second,
different module is refused, so no two copies of the science (and of its classes and exceptions) can mix. Binding the
same module object again (`importlib.reload`) is a no-op. A module object whose import failed after it was bound is not
kept by `sys.modules`; a new import of the same file under the same name replaces that stale binding, so a retry reports
its own error rather than "already bound". The simulation composes its identity before it binds (N3).
"""

# Provenance (kept out of the public docs, which name roles only: P09):
# Experiment 1's science owner (PI) is Kevin Vallier; its directory is Projects/AgenticCapital/experiment1/.
import importlib
import os
import sys

_SCIENCE = None


def bind(module):
    """Bind the experiment's simulation module (called by `ac_sim` at import). Rebinding to another module fails."""
    global _SCIENCE
    if _SCIENCE is not None and _SCIENCE is not module and not _stale(_SCIENCE, module):
        raise RuntimeError(f'the production layer is already bound to the simulation at {_SCIENCE.__file__}; '
                           f'refusing a second one at {getattr(module, "__file__", module)}')
    _SCIENCE = module
    return module


def _stale(old, new):
    """The bound module is a failed earlier import of the same file under the same name: `sys.modules` no longer holds
    it (a failed import is removed from it), so nothing can reach it through an import and it may be replaced."""
    name = getattr(old, '__name__', None)
    if name is None or name != getattr(new, '__name__', None) or sys.modules.get(name) is old:
        return False
    f_old, f_new = getattr(old, '__file__', None), getattr(new, '__file__', None)
    return bool(f_old and f_new) and os.path.realpath(f_old) == os.path.realpath(f_new)


def science():
    """The bound simulation module."""
    if _SCIENCE is None:
        raise RuntimeError("the production layer has no simulation bound: import the experiment's ac_sim first")
    return _SCIENCE


def call_record(path, header, aid='diagnostic', code_files=(), gate=None):
    """K12 step 4: the production-side entry point through which the experiment's standalone calls (the reliability
    screen, the reversed-menu diagnostic) are recorded: a durable call record (calllog.CallLog) bound to its header, to
    the code and to the coordinator's gate. The science modules call this and never import calllog themselves."""
    from . import calllog
    return calllog.CallLog(path, header, aid=aid, code_files=code_files, gate=gate)


def item_set_hash(items):
    """The hash a call record's header binds its item set by (calllog.item_set_hash), for the science modules."""
    from . import calllog
    return calllog.item_set_hash(items)


def science_module(name):
    """A module of the experiment's own folders (sim/, analysis/), such as `screen`, `diagnostics`, `analyze` or
    `planner`, loaded under its own name as the experiment's scripts load it (T5-1: a simulation that declares
    SCIENCE_MODULES, the 0.2 driver, maps a name to its own edition, e.g. `screen` to `screen02`). A module of that name already loaded
    from anywhere else is refused (a shadowed module: seam-map risk 6), so there is never a second copy."""
    S = science()
    name = (getattr(S, 'SCIENCE_MODULES', None) or {}).get(name, name)   # T5-1: the 0.2 driver's own editions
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


__all__ = ["bind", "science", "call_record", "item_set_hash", "science_module"]
