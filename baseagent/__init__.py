"""baseAgent — a POLA-enforcing agent-based-modeling framework (runnable Python reference core).

This package is the **runnable reference implementation of Tracks A (core ABM engine) + B (capability
model & endowment)** from the development metaplan (CapabilityArchitecture doc `15`),
realizing the base agent model of doc `01`. It is a *reference/validation* build in
Python (a target language, doc `08`); the Endo.js and C anchors (Track E) and the WASM confinement of
the augmented tier (Tracks C/D) remain operator-OOB / gated.

Public API (the frozen core contract other code — incl. the example models — binds to):
  - Agent, Capability, Endowment, CapabilityError, NO_ENDOWMENT   (the agent + POLA model)
  - Grid, LocaleView                                              (scoped spatial capabilities)
  - Model, RNGStream                                             (the authority root + RNG capability)
  - Scheduler, RandomActivation, SimultaneousActivation          (capability-blind activation)

POLA is *by construction of the object graph* (an agent reaches only its endowment), but — honestly —
it is discipline+trust in Python, not a runtime boundary (doc 01 §2). The augmented (LLM) tier is
where the runtime boundary lives; plain agents are trusted. See `capability.py` and the tests.
"""

# Provenance (kept out of the public docs, which name roles only: P09):
# the development metaplan is Projects/CapabilityArchitecture/15-development-metaplan.md.
from ._version import __version__
from .agent import Agent
from .capability import Augmentation, Capability, CapabilityError, Endowment, NO_ENDOWMENT
from .model import Model, RNGStream
from .scheduler import RandomActivation, Scheduler, SimultaneousActivation
from .space import Grid, LocaleView
# The pre-0.2 import paths' alias mechanism (internal; plan item T2-8). Imported here so that a reader of import
# statements (Experiment 1's 0.2 code identity, T3-1) counts it as framework code wherever an alias is used.
from . import _alias  # noqa: F401

__all__ = [
    "Agent",
    "Augmentation",
    "Capability",
    "CapabilityError",
    "Endowment",
    "NO_ENDOWMENT",
    "Grid",
    "LocaleView",
    "Model",
    "RNGStream",
    "Scheduler",
    "RandomActivation",
    "SimultaneousActivation",
]

