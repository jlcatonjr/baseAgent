"""augment.backends.reply — `Reply`, a backend's completion text carrying call metadata (A12 item 2).

A `str` subclass, so every consumer that treats a reply as text keeps working. `CapabilityManager._ask`
(step 4) unwraps any str subclass that has a `.meta` attribute into a plain `str` `Ask.value` plus a fresh,
validated JSON-plain `Ask.meta` dict (`json.loads(json.dumps(meta, allow_nan=False))`; a non-dict or
non-plain meta fails closed as `backend-unavailable`). The manager does not import this module: the unwrap
is duck-typed, so the hash-pinned `manager.py` stays minimal.
"""
from __future__ import annotations

__all__ = ["Reply"]


class Reply(str):
    """Completion text + `.meta` (information ABOUT the call; confers no authority)."""

    __slots__ = ("meta",)

    def __new__(cls, text: str, meta: "dict | None" = None) -> "Reply":
        obj = super().__new__(cls, text)
        obj.meta = meta
        return obj
