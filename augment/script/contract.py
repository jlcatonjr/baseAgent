"""Output contracts for script cards: the reply must be one of the values the script can return.

`OneOf(values)` is the only contract kind. Values are integers (a price, an index label) or tuples of integers (a grid
cell). A reply is classified, never interpreted:

* ``(value, None)`` when the reply is exactly one of the legal values;
* ``(None, "empty")`` for an empty or whitespace reply;
* ``(None, "off_menu")`` for a well-formed value that is not legal;
* ``(None, "unparseable")`` for anything else (prose, code, a non-string).

Integers use the strict whole-token rule of `augment.llm_choice` (think blocks and fences stripped; the whole reply or
its first whitespace token must be an integer), exactly as the battery's `classify_price` does. Tuples accept one
bounded line of the form ``(x, y)`` or ``x, y`` (integers only; no `eval`, no `literal_eval`).
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Optional, Sequence

from augment.llm_choice import strict_int, strip_reply

_TUPLE_LINE_CAP = 256
_TUPLE_RE = re.compile(r"^\(?\s*(-?\d{1,9}(?:\s*,\s*-?\d{1,9})+)\s*,?\s*\)?$")


def _is_int(v) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _is_int_tuple(v) -> bool:
    return isinstance(v, tuple) and len(v) >= 2 and all(_is_int(x) for x in v)


@dataclass(frozen=True)
class OneOf:
    """The legal set: the values the script can return, in the order the card shows them."""

    values: tuple

    def __post_init__(self) -> None:
        if not self.values:
            raise ValueError("OneOf needs a non-empty legal set")
        if all(_is_int(v) for v in self.values):
            object.__setattr__(self, "kind", "int")
        elif all(_is_int_tuple(v) for v in self.values):
            object.__setattr__(self, "kind", "tuple")
        else:
            raise TypeError("OneOf values must be all integers or all tuples of integers")

    def classify(self, reply: object) -> tuple[Optional[object], Optional[str]]:
        if not isinstance(reply, str):
            return None, "unparseable"
        if not reply.strip():
            return None, "empty"
        if self.kind == "int":
            try:
                v = strict_int(reply)
            except ValueError:            # an all-digit token too long for int(): well-formed, not legal
                return None, "off_menu"
            if v is None:
                return None, "unparseable"
            return (v, None) if v in self.values else (None, "off_menu")
        s = strip_reply(reply)
        if not s:
            return None, "empty"
        first = s.splitlines()[0].strip()[:_TUPLE_LINE_CAP]
        m = _TUPLE_RE.match(first)
        if m is None:
            return None, "unparseable"
        v = tuple(int(x) for x in re.split(r"\s*,\s*", m.group(1).strip()))
        return (v, None) if v in self.values else (None, "off_menu")

    def index(self, value) -> int:
        return self.values.index(value)


def one_of(values: Sequence) -> OneOf:
    return OneOf(tuple(tuple(v) if isinstance(v, list) else v for v in values))


__all__ = ["OneOf", "one_of"]
