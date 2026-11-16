"""Tools a script card may offer: the agent's OWN capability methods, exactly as the rule calls them.

A tool is never a reimplementation. `rng_randint(a, b)` runs ``agent.cap('rng').randint(a, b)`` and `rng_choice(seq)`
runs ``agent.cap('rng').choice(seq)``, on the agent's own random substream: the same capability and method the plain
rule calls (baseAgent's shared CPython MT19937 generator, `docs/specs/rng-cpython-mt19937.spec.md`). The harness adds
only:

* strict argument parsing (a JSON object with exactly the declared keys; integers, or for `rng_choice` a list of
  integers or integer lists; no bools or floats);
* an exactness check: a call is accepted only when its arguments equal the call the rule itself makes in this state
  (declared per seam), so the arguments carry no power, and the draw is the rule's draw;
* one call per decision (a second call is refused, so the model cannot re-roll);
* a call log on the card (name, arguments, result or refusal), so a model can record what was drawn.

The model can neither read the stream nor reach any other capability. A refused call makes the decision unusable (no
action), never a substitute draw. Tools take arguments, unlike `augment.llm_choice.request_value_with_tool`'s
calculators; the exactness check is what keeps them as powerless as a nullary tool.
"""
from __future__ import annotations

import json
from dataclasses import dataclass

_ARGS_MAX = 4096


class ToolCallError(ValueError):
    """A tool call that was refused (bad name, malformed or out-of-bounds arguments)."""


def _no_dupes(pairs):
    seen = {}
    for k, v in pairs:
        if k in seen:
            raise ToolCallError(f"duplicate argument {k!r}")
        seen[k] = v
    return seen


def parse_args(arguments, keys: tuple[str, ...]) -> dict:
    """A JSON object (string or dict) with exactly `keys`."""
    if isinstance(arguments, dict):
        obj = dict(arguments)
    elif isinstance(arguments, str) and len(arguments) <= _ARGS_MAX:
        try:
            obj = json.loads(arguments, object_pairs_hook=_no_dupes)
        except ToolCallError:
            raise
        except ValueError:
            raise ToolCallError("tool arguments are not JSON") from None
    else:
        raise ToolCallError("tool arguments missing or too long")
    if not isinstance(obj, dict) or set(obj) != set(keys):
        raise ToolCallError(f"tool arguments must be exactly {list(keys)}")
    return obj


def _int(v, name):
    if not isinstance(v, int) or isinstance(v, bool):
        raise ToolCallError(f"tool argument {name!r} must be an integer")
    return v


@dataclass(frozen=True)
class ToolDecl:
    """A declared tool. `sentence` is the card's description of it (part of the card text and its template hash).
    The call the rule makes in a state is derived by running the rule against a probe generator that records the call
    and draws nothing (`card.probe_calls`); a model's call is accepted only with exactly those arguments, and refused
    when the rule makes no such call (e.g. Rule M with a single winner)."""

    name: str                    # "rng_randint" | "rng_choice"
    params: tuple
    sentence: str

    @property
    def method(self) -> str:
        return self.name.split("_", 1)[1]

    def spec(self) -> dict:
        """The OpenAI-format function description offered to the model."""
        if self.method == "randint":
            props = {p: {"type": "integer"} for p in self.params}
        else:
            props = {p: {"type": "array", "items": {}} for p in self.params}
        return {"type": "function", "function": {
            "name": self.name, "description": self.sentence,
            "parameters": {"type": "object", "properties": props, "required": list(self.params),
                           "additionalProperties": False}}}

    def key(self, args) -> tuple:
        """The parsed arguments as a comparable tuple (refuses anything malformed)."""
        a = parse_args(args, self.params)
        if self.method == "randint":
            return (_int(a["a"], "a"), _int(a["b"], "b"))
        seq = a["seq"]
        if not isinstance(seq, list) or not seq or len(seq) > 4096:
            raise ToolCallError("seq must be a non-empty list")
        out = []
        for el in seq:
            if isinstance(el, list) and el and all(isinstance(x, int) and not isinstance(x, bool) for x in el):
                out.append(tuple(el))
            elif isinstance(el, int) and not isinstance(el, bool):
                out.append(el)
            else:
                raise ToolCallError("seq elements must be integers or integer lists")
        return (tuple(out),)


def rng_randint(sentence: str) -> ToolDecl:
    """`rng_randint(a, b)`: runs ``agent.cap('rng').randint(a, b)`` with the rule's own `(a, b)`."""
    return ToolDecl("rng_randint", ("a", "b"), sentence)


def rng_choice(sentence: str) -> ToolDecl:
    """`rng_choice(seq)`: runs ``agent.cap('rng').choice(seq)`` with the rule's own sequence."""
    return ToolDecl("rng_choice", ("seq",), sentence)


def jsonable(v):
    return [jsonable(x) for x in v] if isinstance(v, (tuple, list)) else v


__all__ = ["ToolCallError", "ToolDecl", "parse_args", "rng_randint", "rng_choice", "jsonable"]
