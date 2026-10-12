"""Compatibility alias (baseAgent 0.2, plan item T2-8): `experiments.agenticcapital_production` is
`baseagent.production`.

Experiment 1's production layer moved into the package as `baseagent.production`; import it from there. From a
repository checkout, `experiments.agenticcapital_production` and every `experiments.agenticcapital_production.<module>`
still resolve to the packaged modules themselves (the same objects, so one bound simulation and one code identity per
process; `baseagent/_alias.py`). This alias is not in the wheel. Add new production modules to `baseagent/production/`,
not here.
"""
import baseagent.production  # noqa: F401  (a static import of the packaged module, for import-closure readers)
from baseagent._alias import alias_package

alias_package(__name__, "baseagent.production")
