"""Compatibility alias (baseAgent 0.2, plan item T2-8): `models.zi_traders` is `baseagent.markets.zi_traders`.

The ZI-traders market moved into the package; import it as `baseagent.markets.zi_traders`. From a repository checkout,
`models.zi_traders` still resolves to the packaged module itself (the same object; `baseagent/_alias.py`). This alias is
not in the wheel. Experiment 1's 0.1 driver imports `models.zi_traders` from its nested clone, which it puts first on
`sys.path`; this file does not change that (`models/` has no `__init__.py`).

Run:  python3 models/zi_traders.py   (the same as `python3 -m baseagent.markets.zi_traders`)
"""
import pathlib
import sys

if __name__ == "__main__":
    import runpy
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))   # the checkout, when run as a script
    runpy.run_module("baseagent.markets.zi_traders", run_name="__main__", alter_sys=True)
else:
    import baseagent.markets.zi_traders  # noqa: F401  (a static import of the packaged module, for import-closure readers)
    from baseagent._alias import alias_module

    alias_module(__name__, "baseagent.markets.zi_traders")
