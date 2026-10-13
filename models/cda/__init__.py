"""Compatibility alias (baseAgent 0.2, plan item T2-8): `models.cda` is `baseagent.markets.cda`.

The market moved into the package as `baseagent.markets.cda`; import it from there. From a repository checkout,
`models.cda` and every `models.cda.<module>` still resolve to the packaged modules themselves (the same objects, never a
second copy; `baseagent/_alias.py`). This alias is not in the wheel. `models/` stays a PEP 420 namespace portion (no
`models/__init__.py`), so a 0.1 nested clone's `models.zi_traders` still resolves to the clone.
"""
import baseagent.markets.cda  # noqa: F401  (a static import of the packaged module, for import-closure readers)
from baseagent._alias import alias_package

alias_package(__name__, "baseagent.markets.cda")
