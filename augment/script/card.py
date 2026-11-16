"""Script specs and cards: what a model declares once per LLM decision seam, and what the agent is handed each time.

A `ScriptSpec` is data. It names the rule functions the plain agent actually runs (`script`), the payoff code where the
model defines one (`payoff`), how to read the inputs through the agent's own capabilities (`inputs`), the action domain
a reply is checked against (`legal`), how to run the rule itself on a given random stream (`run_rule`), the wording,
the declared transformations, the optional tools and any opt-in context blocks (`extras`).

`render(spec, agent, ...)` turns a spec and the agent's current state into a `Card`: the text the model is sent, the
output contract, the tool executor, and a manifest. Rendering is deterministic: the same source, transformations and
inputs give the same bytes. `template_sha256` hashes everything that does not depend on the state (the extracted code,
the wording, the transformations, the tools and extras offered), so a registered experiment can pin it the way
Experiment 1 pins `PROMPTS_SHA256`; `card_sha256` hashes the full text sent.

Layout (`docs/specs/script-card.spec.md`, section 3)::

    <header>[ <tool sentences>]
    <blank>
    <script block>            (one block per source, each followed by a blank line)
    <payoff block> ...
    [<extra block> ...]
    Inputs for this call:
    <inputs>                  ("lines": one `name = repr(value)` per line; "inline": joined with "; ")
    <notes ...>
    <blank>
    <instruction>
"""
from __future__ import annotations

import json
import platform
from dataclasses import dataclass, field
from typing import Callable, Mapping, Optional, Sequence

from .contract import OneOf, one_of
from .extract import apply_renames, check_banned, sha256_text, source_of
from .tools import ToolCallError, ToolDecl, jsonable

RENDERER_VERSION = "1"


@dataclass(frozen=True)
class Source:
    """One code block: a function or method, with declared T3 renames (each must apply exactly once)."""

    fn: Callable
    renames: tuple = ()

    def text(self) -> str:
        return apply_renames(source_of(self.fn), self.renames)

    def qualname(self) -> str:
        return f"{self.fn.__module__}.{self.fn.__qualname__}"


@dataclass(frozen=True)
class ScriptSpec:
    seam: str
    script: tuple                                 # Sources: the rule (first) and the helpers it calls
    inputs: Callable                              # (agent, ctx) -> list[(name, value)] in display order
    legal: Callable                               # (agent, inputs: dict) -> the action domain (values)
    run_rule: Callable                            # (agent, inputs: dict, rng) -> the rule's own result (in `legal`)
    header: str
    instruction: str
    payoff: tuple = ()                            # Sources shown after the script (the payoff, where defined)
    notes: tuple = ()                             # static lines after the inputs
    inputs_layout: str = "lines"                  # "lines" | "inline"
    banned: tuple = ()                            # T4
    tools: tuple = ()                             # ToolDecls the card may offer
    extras: Mapping = field(default_factory=dict) # name -> (agent -> text): declared opt-in context blocks
    description: str = ""
    # Documentation facts (not on the card, not in the template hash): the generated seam page
    # (`python -m augment.script docs`) reads them, so each seam's facts are written once, beside its code.
    model: str = ""                               # which model and configuration build this seam
    legal_doc: str = ""                           # the legal set, in words
    no_decision: str = ""                         # what an unusable reply means for the agent

    def __post_init__(self) -> None:
        if self.inputs_layout not in ("lines", "inline"):
            raise ValueError("inputs_layout must be 'lines' or 'inline'")
        if not self.script:
            raise ValueError("a ScriptSpec needs at least one script source")


class ProbeRNG:
    """A stand-in generator that records the rule's calls and draws nothing (randint -> a, choice -> seq[0]). Used to learn the call the rule makes in a state without touching the agent's stream. Valid for
    rules whose calls do not depend on an earlier draw's value (every seam in this repository makes at most one)."""

    def __init__(self) -> None:
        self.calls: list = []

    def randint(self, a, b):
        self.calls.append(("randint", (a, b)))
        return a

    def choice(self, seq):
        seq = list(seq)
        self.calls.append(("choice", (tuple(seq),)))
        return seq[0]


def probe_calls(spec: "ScriptSpec", agent, inputs: dict) -> list:
    rec = ProbeRNG()
    spec.run_rule(agent, inputs, rec)
    return rec.calls


class RecordingRNG:
    """Wraps an agent's `rng` capability and records every call (method, args, result), in order. Used by the
    draw-aligned mode: the harness runs the rule itself on the agent's real stream, so the stream advances exactly as
    the plain rule's would, whatever the model then does."""

    def __init__(self, rng) -> None:
        self._rng = rng
        self.calls: list = []

    def randint(self, a, b):
        r = self._rng.randint(a, b)
        self.calls.append(("randint", (a, b), r))
        return r

    def choice(self, seq):
        seq = list(seq)
        r = self._rng.choice(seq)
        self.calls.append(("choice", (tuple(seq),), r))
        return r


@dataclass
class Card:
    seam: str
    text: str
    contract: OneOf
    manifest: dict
    tool_specs: list
    draws: str
    rule_value: object = None                     # the rule's own result (draw-aligned mode), else None
    tool_log: list = field(default_factory=list)
    _executors: dict = field(default_factory=dict, repr=False)
    _replay: list = field(default_factory=list, repr=False)

    @property
    def card_sha256(self) -> str:
        return self.manifest["card_sha256"]

    @property
    def template_sha256(self) -> str:
        return self.manifest["template_sha256"]

    def tool_exec(self, name, args):
        """The executor handed to `ModelAccess.ask_tool`. Every call is logged first; one call per decision. Every
        refusal raises `ToolCallError`, which the decision treats as unusable (no action)."""
        raw = args if isinstance(args, (str, dict)) else repr(args)
        if isinstance(raw, str) and len(raw) > 4096:
            raw = raw[:4096] + "…"
        entry = {"name": name, "args": raw}
        first = not self.tool_log
        self.tool_log.append(entry)
        if not first:
            entry["refused"] = "only one tool call is allowed per decision"
            raise ToolCallError(entry["refused"])
        if name not in self._executors:
            entry["refused"] = f"ungranted tool call: {name!r}"
            raise ToolCallError(entry["refused"])
        try:
            result = self._executors[name](args)
        except ToolCallError as e:
            entry["refused"] = str(e)
            raise
        except Exception as e:  # noqa: BLE001 - any executor failure is a refusal (@security, 16 Nov 2026)
            entry["refused"] = f"{type(e).__name__}"
            raise ToolCallError(f"tool call failed: {type(e).__name__}") from None
        entry["result"] = result
        return result


def _fmt_inputs(pairs, layout) -> list[str]:
    items = [f"{name} = {value!r}" for name, value in pairs]
    return ["; ".join(items)] if layout == "inline" else items


def _template(spec: ScriptSpec, tools: bool, extras: Sequence[str]):
    blocks = [s.text() for s in spec.script]
    pay = [s.text() for s in spec.payoff]
    check_banned(blocks + pay + [spec.header, spec.instruction, *spec.notes, *(t.sentence for t in spec.tools)],
                 spec.banned)
    head = spec.header
    if tools:
        if not spec.tools:
            raise ValueError(f"seam {spec.seam!r} declares no tools")
        head = head + " " + " ".join(t.sentence for t in spec.tools)
    unknown = [e for e in extras if e not in spec.extras]
    if unknown:
        raise ValueError(f"seam {spec.seam!r} declares no extra block(s) {unknown}")
    static = {
        "seam": spec.seam, "renderer": RENDERER_VERSION, "header": head, "blocks": blocks, "payoff": pay,
        "notes": list(spec.notes), "instruction": spec.instruction, "inputs_layout": spec.inputs_layout,
        "renames": [[list(r) for r in s.renames] for s in spec.script + spec.payoff],
        "banned": list(spec.banned), "tools": [t.spec() for t in spec.tools] if tools else [],
        "extras": list(extras),
    }
    return head, blocks, pay, static


def template_sha256(spec: ScriptSpec, *, tools: bool = False, extras: Sequence[str] = ()) -> str:
    """The state-independent hash of a seam's card template (pin this in a registered design)."""
    return sha256_text(json.dumps(_template(spec, tools, tuple(extras))[3], sort_keys=True, separators=(",", ":")))


def render(spec: ScriptSpec, agent, *, ctx=None, tools: bool = False, extras: Sequence[str] = (),
           draws: str = "live") -> Card:
    """The card for `agent`'s current decision.

    `draws="live"` (default; Jim, 16 November 2026): nothing is drawn unless the model calls a tool, which then draws
    on the agent's own stream (the October 2026 battery's semantics). A model that answers directly leaves its stream
    behind its plain twin's. `draws="aligned"`: the rule is run first on the agent's own `rng` through a
    `RecordingRNG`, so the stream advances exactly as the plain twin's whatever the model replies, and a tool call
    replays the recorded draw. In both modes a tool call is accepted only with the rule's own arguments, once.
    """
    if draws not in ("aligned", "live"):
        raise ValueError("draws must be 'aligned' or 'live'")
    extras = tuple(extras)
    head, blocks, pay, static = _template(spec, tools, extras)
    pairs = list(spec.inputs(agent, ctx))
    inputs = dict(pairs)
    contract = one_of(spec.legal(agent, inputs))
    lines = [head, ""]
    for b in blocks + pay:
        lines += [b, ""]
    for name in extras:
        lines += [spec.extras[name](agent), ""]
    lines.append("Inputs for this call:")
    lines += _fmt_inputs(pairs, spec.inputs_layout)
    lines += list(spec.notes)
    lines += ["", spec.instruction]
    text = "\n".join(lines)

    rule_value, replay = None, []
    if draws == "aligned":
        rec = RecordingRNG(agent.cap("rng"))
        rule_value = spec.run_rule(agent, inputs, rec)
        replay = list(rec.calls)

    template_hash = sha256_text(json.dumps(static, sort_keys=True, separators=(",", ":")))
    manifest = {
        "seam": spec.seam, "renderer": RENDERER_VERSION,
        "python": platform.python_version(), "implementation": platform.python_implementation(),
        "sources": [{"qualname": s.qualname(), "sha256": sha256_text(t)}
                    for s, t in zip(spec.script + spec.payoff, blocks + pay)],
        "tools": [t.name for t in spec.tools] if tools else [], "extras": list(extras), "draws": draws,
        "template_sha256": template_hash, "card_sha256": sha256_text(text),
    }
    card = Card(spec.seam, text, contract, manifest, [t.spec() for t in spec.tools] if tools else [], draws,
                rule_value=rule_value, _replay=replay)
    if tools:
        card._executors = {t.name: _executor(spec, t, agent, inputs, draws, replay) for t in spec.tools}
    return card


def _executor(spec, decl: ToolDecl, agent, inputs: dict, draws: str, replay: list):
    def run(args):
        key = decl.key(args)
        if draws == "live":
            expected = next((a for m, a in probe_calls(spec, agent, inputs) if m == decl.method), None)
            if expected is None:
                raise ToolCallError(f"the rule makes no {decl.method} call in this state")
            expected = tuple(tuple(x) if isinstance(x, list) else x for x in expected)
            if decl.method == "choice":
                expected = (tuple(tuple(e) if isinstance(e, list) else e for e in expected[0]),)
            if key != expected:
                raise ToolCallError(f"{decl.name} arguments differ from the rule's own call")
            rng = agent.cap("rng")
            if decl.method == "choice":
                return jsonable(rng.choice(list(key[0])))
            return jsonable(rng.randint(*key))
        for m, recorded_args, result in replay:
            if m == decl.method:
                if recorded_args != key:
                    raise ToolCallError(f"{decl.name} arguments differ from the rule's own call")
                return jsonable(result)
        raise ToolCallError(f"the rule makes no {decl.method} call in this state")
    return run


__all__ = ["RENDERER_VERSION", "Source", "ScriptSpec", "ProbeRNG", "probe_calls", "RecordingRNG", "Card", "render", "template_sha256"]
