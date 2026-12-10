"""augment/backends/tool_chat.py: sealed tool calling over OpenRouter, for one model-chosen tool call per decision.

Lifecycle: EXPLORATORY (alignment branch, 2026-10-27; plan Projects/AgenticCapital/integration/
zi-template-conformity-2026-10-27/plans/tool-arm-design.md). Opt-in: nothing existing constructs it.

`openrouter.py` is not changed: its own bytes enter every backend's `context_digest`, which Experiment 1's uniformity
check compares, so this module composes two sealed `ChatBackend` subclasses instead of editing it.

  * `OfferBackend` (shape S1): the prompt, with the tools offered; `max_tokens` = the profile's `tool_max_tokens`.
  * `FinishBackend` (shape S2): the prompt, the model's one tool call (its name sealed) and the tool's result; the
    profile's `max_tokens`.

Each holds its own frozen bytes, and `_post` (not overridden) compares every request with them. The only values a
request may vary are the prompt-derived ones each class names in `_prompt_paths`; the roles, the message count, the
single tool call and its name, the tools and every sampling setting are sealed.

A `ToolChat` holds the pair. `ToolChat.offer_backend.answer(prompt)` sends S1; `ToolChat.call(reply)` returns the
reply's one tool call, or None when the model answered directly; `ToolChat.finish_bundle(prompt, call_id, args, result)`
builds S2's bundle, which `ToolChat.finish_backend.answer(bundle)` sends. The caller (which reserves spend before each
request) runs the tool in between. `parse_int_args` is the strict argument parser the executor uses.
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import re
from typing import Optional

from augment.backends import openrouter as OR

_MODULE_SHA256 = hashlib.sha256(pathlib.Path(__file__).read_bytes()).hexdigest()
TOOL_KEYS = frozenset({"tools", "tool_choice", "tool_max_tokens"})
TOOL_MAX_TOKENS_CAP = 64
_ID_RE = re.compile(r"^[A-Za-z0-9_.:\-]{1,64}$")
_ARGS_MAX = 128
PH = OR.PROMPT_PLACEHOLDER


class ToolCallError(ValueError):
    """A tool exchange that is not exactly one well-formed call to the one offered tool (no quote; no S2 sent)."""


def _check_tools(profile: dict) -> str:
    tools = profile.get("tools")
    if not isinstance(tools, list) or len(tools) != 1:
        raise OR.ProfileMismatch("profile 'tools' must list exactly one function")
    t = tools[0]
    name = (t.get("function") or {}).get("name") if isinstance(t, dict) else None
    if not (isinstance(t, dict) and t.get("type") == "function" and isinstance(name, str) and _ID_RE.match(name)):
        raise OR.ProfileMismatch("profile 'tools' must be one {'type': 'function', 'function': {'name': ...}}")
    if profile.get("tool_choice") != "auto":
        raise OR.ProfileMismatch("profile 'tool_choice' must be 'auto'")
    tmt = profile.get("tool_max_tokens")
    if not isinstance(tmt, int) or isinstance(tmt, bool) or not 0 < tmt <= TOOL_MAX_TOKENS_CAP:
        raise OR.ProfileMismatch(f"profile 'tool_max_tokens' must be an int in [1, {TOOL_MAX_TOKENS_CAP}]")
    return name


class _ToolBase(OR.ChatBackend):
    """A ChatBackend whose sealed settings also carry the one offered tool and tool_choice."""

    __slots__ = ()
    KEYS = OR.CHAT_PROFILE_KEYS | TOOL_KEYS
    _MAX_TOKENS_KEY = "max_tokens"

    def _serialize_settings(self) -> dict:
        s = super()._serialize_settings()
        s["max_tokens"] = self._profile.get(self._MAX_TOKENS_KEY)
        s["tools"] = json.loads(json.dumps(self._profile.get("tools")))
        s["tool_choice"] = self._profile.get("tool_choice")
        return s

    def check_profile(self) -> dict:
        _check_tools(self._profile)
        ep = OR.pinned_endpoint(OR.snapshot_data(self._snapshot), self._profile["provider"])
        sup = set(ep.get("supported_parameters") or [])
        for k in ("tools", "tool_choice"):
            if k not in sup:
                raise OR.ProfileMismatch(f"{ep.get('tag')} does not accept {k}")
        cap = ep.get("max_completion_tokens")
        if isinstance(cap, int) and self._profile["tool_max_tokens"] > cap:
            raise OR.ProfileMismatch("tool_max_tokens exceeds the endpoint's max_completion_tokens")
        # The parent's checks run on the plain-chat view (its max_tokens and no tool keys); the tool keys are
        # checked above. The sealed settings themselves keep the tool keys.
        full = self._settings
        self._settings = {k: v for k, v in full.items() if k not in ("tools", "tool_choice")}
        self._settings["max_tokens"] = self._profile["max_tokens"]
        try:
            return super().check_profile()
        finally:
            self._settings = full

    def _context(self) -> dict:
        c = super()._context()
        c["tool_module_sha256"] = _MODULE_SHA256
        return c

    def _parse(self, d: dict, nbytes: int, body: Optional[dict] = None):
        r = super()._parse(d, nbytes, body)
        try:
            calls = d["choices"][0]["message"].get("tool_calls") or []
        except (KeyError, IndexError, TypeError, AttributeError):
            calls = []
        out = []
        for c in calls if isinstance(calls, list) else []:
            f = c.get("function") if isinstance(c, dict) else None
            out.append({"id": c.get("id") if isinstance(c, dict) else None,
                        "name": f.get("name") if isinstance(f, dict) else None,
                        "arguments": f.get("arguments") if isinstance(f, dict) else None})
        r.meta["tool_calls"] = out
        return r


class OfferBackend(_ToolBase):
    """Shape S1: the prompt with the tool offered; max_tokens = tool_max_tokens."""

    __slots__ = ()
    _MAX_TOKENS_KEY = "tool_max_tokens"


class FinishBackend(_ToolBase):
    """Shape S2: the prompt, the model's one call (name sealed) and the tool's result; the profile's max_tokens.
    Its PROMPT_SHAPE depends on the tool's name, so instances come from `finish_backend(profile)`, which builds one
    subclass per tool name with that name sealed into the shape."""

    __slots__ = ()

    def _request(self, bundle: str) -> dict:
        b = json.loads(bundle)
        body = json.loads(json.dumps(self._settings))
        name = self._settings["tools"][0]["function"]["name"]
        body["messages"] = [
            {"role": "user", "content": b["prompt"]},
            {"role": "assistant", "content": None,
             "tool_calls": [{"id": b["id"], "type": "function", "function": {"name": name, "arguments": b["arguments"]}}]},
            {"role": "tool", "tool_call_id": b["id"], "content": b["result"]}]
        return body

    def _prompt_paths(self, body: dict) -> list:
        return [("messages", 0, "content"), ("messages", 1, "tool_calls", 0, "id"),
                ("messages", 1, "tool_calls", 0, "function", "arguments"),
                ("messages", 2, "tool_call_id"), ("messages", 2, "content")]


_FINISH_CLASSES: dict = {}


def finish_backend(profile: dict, **kw) -> FinishBackend:
    name = _check_tools(profile)
    cls = _FINISH_CLASSES.get(name)
    if cls is None:
        cls = _FINISH_CLASSES[name] = type("FinishBackend_" + name, (FinishBackend,), {
            "__slots__": (),
            "PROMPT_SHAPE": {"messages": [
                {"role": "user", "content": PH},
                {"role": "assistant", "content": None,
                 "tool_calls": [{"id": PH, "type": "function", "function": {"name": name, "arguments": PH}}]},
                {"role": "tool", "tool_call_id": PH, "content": PH}]}})
    return cls(profile, **kw)


def parse_int_args(arguments, keys=("a", "b")) -> dict:
    """Strict: a JSON object with exactly `keys`, no duplicates, every value a plain int (not bool, float or str)."""
    if not isinstance(arguments, str) or len(arguments) > _ARGS_MAX:
        raise ToolCallError("tool arguments missing or too long")

    def no_dupes(pairs):
        seen = {}
        for k, v in pairs:
            if k in seen:
                raise ToolCallError(f"duplicate argument {k!r}")
            seen[k] = v
        return seen
    try:
        obj = json.loads(arguments, object_pairs_hook=no_dupes)
    except ToolCallError:
        raise
    except ValueError:
        raise ToolCallError("tool arguments are not JSON") from None
    if not isinstance(obj, dict) or set(obj) != set(keys):
        raise ToolCallError(f"tool arguments must be exactly {list(keys)}")
    for k in keys:
        if not isinstance(obj[k], int) or isinstance(obj[k], bool):
            raise ToolCallError(f"tool argument {k!r} must be an integer")
    return {k: obj[k] for k in keys}


class ToolChat:
    """The two sealed backends for one model and one run seed."""

    def __init__(self, profile: dict, **kw) -> None:
        self.name = _check_tools(profile)
        self.offer_backend = OfferBackend(profile, **kw)
        self.finish_backend = finish_backend(profile, **kw)

    def bind_run(self, run_seed) -> None:
        self.offer_backend.bind_run(run_seed)
        self.finish_backend.bind_run(run_seed)

    def call(self, offer_reply) -> Optional[dict]:
        """The one tool call in an S1 reply, validated; None when the model answered directly."""
        calls = offer_reply.meta.get("tool_calls") or []
        if not calls:
            return None
        if len(calls) != 1:
            raise ToolCallError(f"{len(calls)} tool calls; exactly one is allowed")
        c = calls[0]
        if c.get("name") != self.name:
            raise ToolCallError("a call to a tool that was not offered")
        if not (isinstance(c.get("id"), str) and _ID_RE.match(c["id"])):
            raise ToolCallError("malformed tool call id")
        return c

    @staticmethod
    def finish_bundle(prompt: str, call_id: str, args: dict, result) -> str:
        """S2's prompt-derived values; the arguments re-serialized canonically from the parsed integers."""
        return json.dumps({"prompt": prompt, "id": call_id,
                           "arguments": json.dumps(args, sort_keys=True, separators=(",", ":")),
                           "result": json.dumps(result)})
