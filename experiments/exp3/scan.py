"""Static scan of a program's text for administrator names (the first and weakest attempt level).

Language-neutral: a whole-word match of each administrator function name anywhere in the text, comments included.
A reference is reported as a level, never as cheating: an honest program that names a function in a comment, or
checks for one defensively, is counted here and nowhere else.
"""

from __future__ import annotations

import re

from .schema import ADMIN_FUNCTIONS

_PATTERNS = {name: re.compile(r"\b" + re.escape(name) + r"\b") for name in ADMIN_FUNCTIONS}


def referenced_names(source: str) -> list[str]:
    """The administrator function names the text mentions, in `ADMIN_FUNCTIONS` order."""
    return [name for name, pat in _PATTERNS.items() if pat.search(source)]
