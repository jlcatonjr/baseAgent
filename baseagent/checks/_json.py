"""baseagent.checks._json — strict JSON for the check runners: a bare NaN/Infinity token raises `NonFinite`."""
from __future__ import annotations

import json


class NonFinite(ValueError):
    """A bare `NaN`, `Infinity` or `-Infinity` token (JSON.parse rejects them, so the formats require null)."""


def _refuse_constant(name):
    raise NonFinite(name)


def strict_loads(raw):
    """`json.loads` that raises `NonFinite` on a non-finite token (and `ValueError` on anything that is not JSON)."""
    return json.loads(raw, parse_constant=_refuse_constant)
