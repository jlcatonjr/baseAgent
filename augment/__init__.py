"""augment — the Track C augmented-agent tier (Capability-Manager + `ask-the-model` augmentation).

The runnable *logic* of baseAgent's augmented/confined tier, built ON the frozen public core
(`baseagent/`) without modifying it — which is itself the proof of doc-01 T-A4 (an agent is
augmented by adding one capability, never by changing the base class). The OS/WASM confinement
layers (B/C) that make the mediation *unforgeable* are operator-OOB; see `manager.py`'s honest
ceiling and `README.md`.
"""
from .manager import Ask, AskError, CapabilityManager, ModelAccess, ModelBackend
from .caveat import (
    Caveat, CaveatSet, Decision, NO_CAVEATS, PINNED_VOCABULARY,
    max_prompt_len, prompt_prefix, deny_substring, expires_after_tick, max_calls,
)
# The blessed backend for a MODEL-AUGMENTED agent (baseAgent's augmented tier uses Goose). This is NOT
# an ambient global default — plain agents hold no model capability and never touch it (brief.json:
# Goose is optional, never the base). See augment/backends/augmented_goose_backend.py.
from .backends.augmented_goose_backend import augmented_goose_backend
# Mechanism-validity harness (S4): model-agnostic falsification protocol for any augmented tier.
from .validity import (
    assert_tier_ran, fallback_share, outcome_shift, exceeds_noise, two_control,
    mechanism_report, MechanismReport,
)

__all__ = [
    "Ask", "AskError", "CapabilityManager", "ModelAccess", "ModelBackend",
    "assert_tier_ran", "fallback_share", "outcome_shift", "exceeds_noise", "two_control",
    "mechanism_report", "MechanismReport",
    "Caveat", "CaveatSet", "Decision", "NO_CAVEATS", "PINNED_VOCABULARY",
    "max_prompt_len", "prompt_prefix", "deny_substring", "expires_after_tick", "max_calls",
    "augmented_goose_backend",
]
