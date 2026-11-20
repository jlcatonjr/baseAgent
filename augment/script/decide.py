"""Asking for a script card's output: one mediated call, a strict classification, nothing substituted.

`decide(model_cap, card)` sends the card through the agent's own `ModelAccess` (so revocation, budget and caveats still
apply, in that order; a card over a caveat's `max_prompt_len` is refused, never truncated). When the card offers tools
it uses `ask_tool`, with the card's executor; a cap without `ask_tool` is refused before any call
("tools_unsupported"). The reply is classified against the card's contract:

* a legal value: ``decided_by="llm"``, ``reason="ok"``;
* anything else: ``decided_by="none"`` and the reason ("empty", "off_menu", "unparseable", "tool_refused",
  "tools_unsupported", the mediated error kind, or "exception:<type>"). Nothing is substituted and no substituted draw is made (a tool call accepted
  before an unusable reply has drawn already, and is logged).

Production (since 1.2; the Experiment 2 driver): `decide_via_seam(seam, card)` asks through the run's sealed decision
seam instead of the agent's own `model` handle (single request; the reply classified the same way). `RunHalt` is the
production layer's halt: `decide` and `decide_via_seam` re-raise it before their catch-alls, so a custody, replay,
budget or gate failure halts the run and is never recorded as a no-quote.

`ScriptChoice` carries what Experiment 2's records need: the card and template hashes, the manifest, the tool log
(every call, accepted or refused) and, in the draw-aligned mode, the rule's own value and whether the reply matched it (`matched_rule`).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from augment.llm_choice import mediated_reason

from .card import Card


class RunHalt(Exception):
    """Raised through the card path by a production decision seam (the Experiment 2 driver's adapter wraps every
    production-layer failure in a subclass): custody, replay, budget, the coordinator's gate. It must halt the run,
    so `decide` and `decide_via_seam` re-raise it before their catch-alls; it is never recorded as a no-quote."""


@dataclass(frozen=True)
class ScriptChoice:
    value: object                 # a legal value, or None
    index: Optional[int]          # its index in the card's legal set
    decided_by: str               # "llm" | "none"
    reason: str
    seam: str
    card_sha256: str
    template_sha256: str
    draws: str
    tool_log: tuple = ()
    rule_value: object = None     # aligned mode: the rule's own result on the agent's stream
    raw: str = ""                 # the reply, bounded to 256 characters
    manifest: dict = field(default_factory=dict)
    inputs: tuple = ()            # the (name, value) pairs the card showed

    @property
    def matched_rule(self) -> Optional[bool]:
        """Aligned mode, usable reply: did the reply equal the rule's own value? Else None."""
        if self.draws != "aligned" or self.decided_by != "llm":
            return None
        return self.value == self.rule_value


def _make(card: Card, value, reason, raw="") -> ScriptChoice:
    idx = card.contract.index(value) if value is not None else None
    return ScriptChoice(value, idx, "llm" if value is not None else "none", reason, card.seam, card.card_sha256,
                        card.template_sha256, card.draws, tuple(dict(e) for e in card.tool_log), card.rule_value,
                        (raw or "")[:256], dict(card.manifest), tuple(card.inputs))


def decide(model_cap, card: Card) -> ScriptChoice:
    """One decision for `card` through `model_cap` (an agent's `ModelAccess`)."""
    def refused() -> bool:
        return any("refused" in e for e in card.tool_log)

    if card.tool_specs and not hasattr(model_cap, "ask_tool"):
        return _make(card, None, "tools_unsupported")
    try:
        if card.tool_specs:
            result = model_cap.ask_tool(card.text, card.tool_specs, card.tool_exec)
        else:
            result = model_cap.ask(card.text)
    except RunHalt:
        raise                           # a production halt stops the run; it is never a no-quote
    except Exception as e:  # noqa: BLE001 - the agent's LLM path fails closed; the kind is recorded
        return _make(card, None, "tool_refused" if refused() else f"exception:{type(e).__name__}")
    if refused():                       # a backend that swallowed a refusal still gets no decision
        return _make(card, None, "tool_refused")
    mediated = mediated_reason(result)
    if mediated is not None:
        return _make(card, None, mediated)
    answer = result.unwrap_or("") if hasattr(result, "unwrap_or") else result
    value, why = card.contract.classify(answer)
    return _make(card, value, why or "ok", answer if isinstance(answer, str) else "")


def decide_via_seam(seam, card: Card) -> ScriptChoice:
    """One decision for `card` through a production decision seam (since 1.2; the Experiment 2 driver): the run's
    sealed per-trader facet, `seam.ask(text, card_sha256) -> raw reply`, behind which the run journals, budgets, gates
    and replays the call. Single request: a card that offers tools is refused here. The reply is classified against the
    card's own contract, exactly as in `decide`. A `RunHalt` propagates (the run halts); any other exception is an
    unusable reply of kind "exception:<type>" (the adapter wraps every production failure in a RunHalt, so this is a
    fixture's or a programming error's path)."""
    if card.tool_specs:
        return _make(card, None, "tools_unsupported")
    try:
        answer = seam.ask(card.text, card.card_sha256)
    except RunHalt:
        raise
    except Exception as e:  # noqa: BLE001 - fail closed; the kind is recorded
        return _make(card, None, f"exception:{type(e).__name__}")
    answer = answer if isinstance(answer, str) else ""
    value, why = card.contract.classify(answer)
    return _make(card, value, why or "ok", answer)


_OPTION_KEYS = {"tools", "draws", "extras"}


def check_style(llm_prompt: str, llm_script, llm_agents=True) -> dict:
    """Validate a model's `llm_prompt` / `llm_script` arguments; returns the normalized options. Fail-closed:
    an unknown style or option, script options without script mode, or script mode without an LLM tier."""
    if llm_prompt not in ("prose", "script"):
        raise ValueError(f"llm_prompt must be 'prose' or 'script', got {llm_prompt!r}")
    if llm_prompt == "prose":
        if llm_script is not None:
            raise ValueError("llm_script is set but llm_prompt is 'prose'")
        return {}
    if not llm_agents:
        raise ValueError("llm_prompt='script' needs an LLM tier (llm_agents)")
    opts = dict(llm_script or {})
    unknown = set(opts) - _OPTION_KEYS
    if unknown:
        raise ValueError(f"unknown llm_script option(s) {sorted(unknown)}; expected {sorted(_OPTION_KEYS)}")
    opts.setdefault("tools", False)
    opts.setdefault("draws", "live")
    opts["extras"] = tuple(opts.get("extras", ()))
    if opts["draws"] not in ("live", "aligned"):
        raise ValueError("llm_script draws must be 'live' or 'aligned'")
    return opts


def check_entry(agent) -> None:
    """The agent still decides through the card: every method its class declares in `SCRIPT_ENTRY` (the methods
    holding the script branch) is the declaring class's own, not overridden by a subclass that could skip the card
    (for example `models/ask_entry.py`'s agents). Refused otherwise (TypeError)."""
    cls = type(agent)
    declared = {}                                   # name -> the base-most class that declared it in SCRIPT_ENTRY
    for k in reversed(cls.__mro__):
        for name in vars(k).get("SCRIPT_ENTRY", ()):
            declared.setdefault(name, k)            # a subclass can add names, never remove or re-own one
    if not declared:
        raise TypeError(f"{cls.__name__} declares no SCRIPT_ENTRY, so it cannot show that it decides from the card")
    for name, owner in declared.items():
        if getattr(cls, name) is not getattr(owner, name) or name in getattr(agent, "__dict__", {}):
            raise TypeError(f"{cls.__name__}.{name} overrides {owner.__name__}.{name}, which is on the script path "
                            "(the card, its inputs or the mode): script mode is refused")


def configure_agent(agent, options: dict) -> None:
    """Put one LLM agent in script mode. Its class must declare `script_options` (None = prose), derive
    `prompt_style` from it, and keep its `SCRIPT_ENTRY` methods (`check_entry`)."""
    if not (hasattr(type(agent), "prompt_style") and hasattr(agent, "script_options")):
        raise TypeError(f"{type(agent).__name__} has no script mode (prompt_style/script_options)")
    check_entry(agent)
    agent.script_options = dict(options)


def ask_card(agent, spec, ctx=None, seam=None) -> ScriptChoice:
    """Render `spec` for `agent` with its script options, decide through its own `model` capability (or, when the run
    granted one, through its production decision `seam`: `decide_via_seam`), and set its `decided_by` /
    `decide_reason` / `last_script` markers."""
    from .card import render
    check_entry(agent)
    o = agent.script_options
    card = render(spec, agent, ctx=ctx, tools=o.get("tools", False), extras=o.get("extras", ()),
                  draws=o.get("draws", "live"))
    ch = decide_via_seam(seam, card) if seam is not None else decide(agent.cap("model"), card)
    agent.decided_by, agent.decide_reason, agent.last_script = ch.decided_by, ch.reason, ch
    return ch


__all__ = ["ScriptChoice", "RunHalt", "decide", "decide_via_seam", "check_style", "check_entry", "configure_agent",
           "ask_card"]
