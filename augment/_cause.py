"""The cause of a failed model call, safe to print and to record (internal; 20 Nov 2026, after the PI's plan B report).

Kept out of `augment/backends/openrouter.py` on purpose: that module's own bytes enter every reply's `context_digest`
(`_MODULE_SHA256`), so editing it would invalidate the recorded uniformity manifests.
"""
from __future__ import annotations

import re
from typing import Optional

from augment.backends.openrouter import scrub

__all__ = ["CAUSE_CHARS", "scrub_cause"]

CAUSE_CHARS = 200
# Shapes a credential can take in an error message: `sk-...` keys, and any run of 32 or more key characters. The
# second also removes long identifiers (request ids, sha256 digests); that loss is accepted, since a key's bare body
# would otherwise pass (tests/test_decider_failure_cause.py pins it).
_CREDENTIAL_SHAPES = (re.compile(r"\bsk-[A-Za-z0-9_-]{6,}"), re.compile(r"[A-Za-z0-9_-]{32,}"))


def scrub_cause(exc: BaseException, key: Optional[str] = None) -> str:
    """`scrub` (the given key, any bearer token), then every credential-shaped run, then every non-printable character
    (provider text is untrusted: no terminal escapes or bidi overrides), on one line, at most CAUSE_CHARS characters.
    Without a key (a caller that holds none), the shape patterns alone apply."""
    text = scrub(str(exc), key)
    for pat in _CREDENTIAL_SHAPES:
        text = pat.sub("***", text)
    text = " ".join("".join(c if c.isprintable() else " " for c in text).split())
    return text[:CAUSE_CHARS] if text else "(no message)"
