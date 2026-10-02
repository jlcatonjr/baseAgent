"""baseagent.errors — the exception hierarchy for the code added in v0.1 (the schemas and the check runners).

`BaseAgentError` is the package base. Each docstring states whether the error is FATAL to the operation that raised
it (the operation stops and reports; nothing is retried or guessed) or NON-FATAL (the caller records it and goes on).

Existing exceptions stay where they are (their modules are pinned or already public): `baseagent.CapabilityError`,
`augment.AskError`, and in `augment.backends.*` `ProfileMismatch`, `BackendError` and `UniformityError`. They are
not re-parented under `BaseAgentError`. See `STABILITY.md`.
"""
from __future__ import annotations

__all__ = ["BaseAgentError", "SchemaError", "CheckInputError"]


class BaseAgentError(Exception):
    """Base class for errors raised by the code added in baseAgent v0.1 (schemas, check runners)."""


class SchemaError(BaseAgentError):
    """A shipped JSON Schema cannot be loaded, or uses a keyword the stdlib validator does not implement.

    FATAL: a schema that cannot be applied in full is never applied in part (fail-closed). A runner reports it as a
    HIGH finding and exits 1. A document that merely does not conform is a finding, not this error."""


class CheckInputError(BaseAgentError):
    """A check runner's input is missing or unusable: an unreadable or non-JSON file, or no manifest path and no
    repository checkout to default from. (`drift --live` outside a checkout is not this error: it is reported as a
    HIGH `live-unavailable` finding.)

    FATAL to that runner invocation: the runner reports it as a HIGH finding (HALT) and exits 1; an input that could
    not be checked is never reported as clean."""
