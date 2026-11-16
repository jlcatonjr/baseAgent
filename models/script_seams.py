"""Script-card seams for the baseline models (experimental since 1.2; `augment.script`).

Imported only on the LLM path (`prompt_style="script"`): plain agents never import this module. Each seam's script is
the function the plain agent runs, so the card shows the code that actually decides.

* ``schelling.relocate``: `relocation_target(empties, rng)`. The legal set is `empties` as the census returns it
  (order and any duplicates kept). Unlike the prose mode, script mode offers no STAY and does not cap the list at 8.
* ``sugarscape.rule_m``: `rule_m_choice(candidates, rng)`. The legal set is every candidate cell (Rule M's input
  domain: any candidate is a legal move). Agreement with the rule is scored RNG-free by `rule_m_optimal`, as in the
  prose mode. The rule draws only when two or more cells tie, so the RNG tool is accepted only then.
* ``axtell.firm``: `choose_among(tied, rng)`. The tie set is computed in code by `tied_alternatives`, because a
  1e-12 floating-point comparison is arithmetic ("math via tools", `augment/harness.py`). The card shows that helper
  and hands the model its result. Each tied alternative is shown as `(k, effort, welfare)`, where `k` is the firm's
  position in the agent's candidate list, and the reply is `k`.
"""
from __future__ import annotations

import random

from augment.script import ScriptSpec, Source, register, rng_choice, rng_randint
from augment.script.card import exact_int

from models.axtell_firms import choose_among, tied_alternatives
from models.schelling import relocation_target
from models.sugarscape_agents import rule_m_choice

_TOOL_CHOICE = ("You may call the tool rng_choice(seq). It runs rng.choice(seq) on this agent's random stream and "
                "returns the result.")
_TOOL_CHOICE_TIES = _TOOL_CHOICE + " The code calls it only when several cells tie."

SCHELLING = register(ScriptSpec(
    seam="schelling.relocate",
    description="Schelling: an unhappy agent's relocation target (relocation_target)",
    model="SchellingModel(llm_prompt=\"script\") (LLMSchellingAgent)",
    legal_doc="the census's empty cells within move_radius, in its order, duplicates kept (no STAY, no cap of 8, "
              "unlike the prose mode)",
    no_decision="the agent stays where it is",
    script=(Source(relocation_target, bound=lambda a: getattr(type(a), "RELOCATION_RULE", None)),),
    inputs=lambda a, ctx: [("empties", [tuple(c) for c in ctx["empties"]])],
    legal=lambda a, inp: inp["empties"],
    run_rule=lambda a, inp, rng: relocation_target(inp["empties"], rng),
    header="The Python code below runs for one agent in a simulation. Your reply is the cell "
           "relocation_target(empties, rng) returns.",
    notes=("relocation_target runs because this agent is unhappy where it stands.",),
    instruction="Reply with ONLY the cell relocation_target(empties, rng) returns, written (x, y): one of empties.",
    tools=(rng_choice(_TOOL_CHOICE),),
), fixtures=lambda: _schelling_fixtures())


SUGARSCAPE = register(ScriptSpec(
    seam="sugarscape.rule_m",
    description="Sugarscape Rule M: the cell an agent moves to (rule_m_choice)",
    model="SugarscapeModel(llm_prompt=\"script\"), single-good only (LLMSugarAgent); refused with exchange=True",
    legal_doc="every candidate cell in the agent's vision (Rule M's input domain); agreement with Rule M is scored "
              "RNG-free by rule_m_optimal",
    no_decision="the agent stays where it is, and still harvests and pays metabolism",
    script=(Source(rule_m_choice, bound=lambda a: getattr(type(a), "MOVE_RULE", None)),),
    inputs=lambda a, ctx: [("candidates", [(tuple(c), exact_int(s), exact_int(d)) for c, s, d in ctx["candidates"]])],
    legal=lambda a, inp: [c for c, _s, _d in inp["candidates"]],
    run_rule=lambda a, inp, rng: rule_m_choice(inp["candidates"], rng),
    header="The Python code below runs for one agent in a simulation. Your reply is the cell "
           "rule_m_choice(candidates, rng) returns.",
    notes=("Each candidate is (cell, sugar, distance). The agent moves to the returned cell and harvests its sugar.",),
    instruction="Reply with ONLY the cell rule_m_choice(candidates, rng) returns, written (x, y): one of the cells "
                "in candidates.",
    tools=(rng_choice(_TOOL_CHOICE_TIES),),
), fixtures=lambda: _sugarscape_fixtures())


AXTELL = register(ScriptSpec(
    seam="axtell.firm",
    description="Axtell firms: which tied best-welfare firm to join (choose_among over tied_alternatives)",
    model="AxtellModel(llm_prompt=\"script\") (LLMFirmAgent)",
    legal_doc="the labels k of the tied best-welfare firms (k is the position in the candidate list; k = 0 is the "
              "current firm); the 1e-12 tie test runs in code",
    no_decision="declared fallback: the agent stays in its current firm at best-response effort (decide_reason "
                "prefixed 'stay:')",
    script=(Source(choose_among, bound=lambda a: getattr(type(a), "TIE_RULE", None)),
            Source(tied_alternatives, role="shown", bound=lambda a: getattr(type(a), "TIE_SET", None))),
    inputs=lambda a, ctx: [("tied", [(int(k), float(e), float(w)) for k, e, w in ctx["tied"]])],
    legal=lambda a, inp: [k for k, _e, _w in inp["tied"]],
    run_rule=lambda a, inp, rng: choose_among(inp["tied"], rng)[0],
    header="The Python code below runs for one agent in a simulation. Your reply is the firm k of the alternative "
           "choose_among(tied, rng) returns.",
    notes=("tied = tied_alternatives(alternatives, tolerance) was computed for this agent: its candidate firms "
           "within tolerance of the best welfare, each written (k, effort, welfare). k is the firm's position in the "
           "agent's candidate list; k = 0 is its current firm.",
           "The agent joins firm k at that effort."),
    instruction="Reply with ONLY the firm k (the first element of the tuple choose_among(tied, rng) returns): one of "
                "the k in tied.",
    tools=(rng_randint("You may call the tool rng_randint(a, b). It runs rng.randint(a, b) on this agent's random "
                       "stream and returns the result."),),
), fixtures=lambda: _axtell_fixtures())


class _Fixture:
    SCRIPT_FIXTURE = True        # a stand-in agent: no plain path to bind to

    def __init__(self, seed=0) -> None:
        self._rng = random.Random(seed)

    def cap(self, name):
        if name != "rng":
            raise KeyError(name)
        return self._rng


def _schelling_fixtures() -> dict:
    empties = [(3, 4), (5, 1), (6, 6), (2, 7)]
    return {"four_empties": (_Fixture(), {"ctx": {"empties": empties}}),
            "four_empties_tool": (_Fixture(), {"ctx": {"empties": empties}, "tools": True})}


def _sugarscape_fixtures() -> dict:
    tie = [((10, 10), 0, 0), ((10, 12), 4, 2), ((13, 10), 4, 3), ((10, 8), 4, 2), ((7, 10), 1, 3)]
    single = [((10, 10), 0, 0), ((10, 11), 3, 1), ((12, 10), 2, 2)]
    return {"tie": (_Fixture(), {"ctx": {"candidates": tie}}),
            "tie_tool": (_Fixture(), {"ctx": {"candidates": tie}, "tools": True}),
            "single_winner": (_Fixture(), {"ctx": {"candidates": single}})}


def _axtell_fixtures() -> dict:
    tied = [(0, 0.5, 1.25), (3, 0.5, 1.25)]
    return {"two_tied": (_Fixture(), {"ctx": {"tied": tied}}),
            "two_tied_tool": (_Fixture(), {"ctx": {"tied": tied}, "tools": True})}


__all__ = ["SCHELLING", "SUGARSCAPE", "AXTELL"]
