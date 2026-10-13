"""Private: keep a pre-0.2 import path resolving to the SAME module objects as its packaged home (plan item T2-8).

baseAgent 0.2 packages the double-auction market (`baseagent.markets`) and Experiment 1's production layer
(`baseagent.production`). Their old checkout paths, `models.zi_traders`, `models.cda.*` and
`experiments.agenticcapital_production.*`, stay importable from a repository checkout as aliases: the old name is bound
in `sys.modules` to the packaged module itself, never to a second copy. A second copy would split module state (the
production layer's bound simulation and composed code identity, a strategy registry, `isinstance` checks).

`alias_package(old, new)` is called from the old package's `__init__.py`. It installs one meta-path finder that
answers `old.<sub>` with the already-imported `new.<sub>` and binds `sys.modules[old]` to `new`. The module keeps its
own `__name__`, `__spec__`, `__file__` and `__loader__`; only `sys.modules` gains a second key for it.

`alias_module(old, new)` does the same for a single module file (`models/zi_traders.py`).

Never in one process with a 0.1 run. Experiment 1's 0.1 driver imports `models.*` from its nested clone (first on
`sys.path`); `models` is a single namespace package per process, so imports through these 0.2 shims in the same process
could hand one side the other's module. Run 0.1 and 0.2 code in separate processes (STABILITY.md).

Nothing here is packaged as a public name; the aliases themselves exist only in a checkout (the old directories are
not in the wheel). `models/` keeps no `__init__.py`: it stays a PEP 420 namespace portion, so a 0.1 nested clone's
`models.zi_traders` still resolves to the clone when the clone is first on `sys.path`.
"""
from __future__ import annotations

import importlib
import importlib.abc
import importlib.util
import sys

__all__: list[str] = []


class _AliasFinder(importlib.abc.MetaPathFinder, importlib.abc.Loader):
    """Answers `old.<sub>` (any depth) with the module `new.<sub>`, the same object."""

    def __init__(self, old: str, new: str) -> None:
        self.old, self.new = old, new
        self._specs: dict[str, object] = {}

    def __repr__(self) -> str:
        return f"_AliasFinder({self.old!r} -> {self.new!r})"

    def _target(self, fullname: str) -> str:
        return self.new + fullname[len(self.old):]

    def find_spec(self, fullname, path=None, target=None):
        if not fullname.startswith(self.old + "."):
            return None
        target_spec = importlib.util.find_spec(self._target(fullname))
        if target_spec is None:
            return None                      # no such packaged module: the ordinary ModuleNotFoundError follows
        # The alias spec names the packaged file (origin, package-ness), so a static resolver (`find_spec` on the old
        # name, e.g. a code identity's import closure) sees the file that is actually loaded.
        spec = importlib.util.spec_from_loader(fullname, self, origin=target_spec.origin,
                                               is_package=target_spec.submodule_search_locations is not None)
        spec.has_location = target_spec.has_location
        if target_spec.submodule_search_locations is not None:
            spec.submodule_search_locations = list(target_spec.submodule_search_locations)
        return spec

    def create_module(self, spec):
        module = importlib.import_module(self._target(spec.name))
        self._specs[spec.name] = module.__spec__   # the import system overwrites __spec__; exec_module restores it
        return module

    def exec_module(self, module) -> None:
        for name, spec in list(self._specs.items()):
            if getattr(spec, "name", None) == module.__name__:
                module.__spec__ = spec
                del self._specs[name]
                break


def _install(old: str, new: str) -> None:
    for f in sys.meta_path:
        if isinstance(f, _AliasFinder) and (f.old, f.new) == (old, new):
            return
    sys.meta_path.insert(0, _AliasFinder(old, new))


def alias_package(old: str, new: str):
    """Bind the package `old` (and every `old.<sub>`) to the packaged `new`; returns `new`."""
    _install(old, new)
    module = importlib.import_module(new)
    sys.modules[old] = module
    return module


def alias_module(old: str, new: str):
    """Bind the module `old` to the packaged module `new`; returns `new`."""
    module = importlib.import_module(new)
    sys.modules[old] = module
    return module
