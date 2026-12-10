"""`ScriptCDATrader`: the general market's LLM trader in script mode (experimental since 1.2; the Experiment 2 core).

A `CDATrader` with a ZI-C or ZI-U strategy and its model-granted menu, whose quote is decided by its LLM from the
script card of seam ``cda.zi`` (`baseagent/markets/script_seams.py`), or of the seam of its Experiment 2 family that
the model names (`llm_seam`). The card holds the rule's own code (`ZIC.quote`),
the trader's role, valuation and menu, and the payoff (`ZITrader._settle`). The reply is a price checked against the
menu. It overrides `decide()`, the method `step` and the call institution both use, so no path bypasses it. An
unusable reply is no quote: nothing is substituted and the strategy's draw is not made.

Built by `CDAMarketModel(llm_agents=..., llm_prompt="script")`; never imported on the plain path.
"""
from __future__ import annotations

from .strategies import ZIC, ZIU, CDATrader


class ScriptCDATrader(CDATrader):
    __slots__ = ("decided_by", "decide_reason", "script_options", "last_script", "seam", "period_facts",
                 "seam_required")

    prompt_style = "script"

    #: The methods that consult the script card; a subclass overriding one is refused.
    SCRIPT_ENTRY = ("step", "decide", "prompt_style", "cap", "endowment")   # cap/endowment: where the seam is read

    def __init__(self, aid, role: str, valuation: int, strategy, legal, menu, script_options=None,
                 seam: str = "cda.zi") -> None:
        if type(strategy) not in (ZIC, ZIU):
            raise ValueError(f"script mode is defined for ZI-C and ZI-U only (got {getattr(strategy, 'name', strategy)!r})")
        super().__init__(aid=aid, role=role, valuation=valuation, strategy=strategy, legal=legal, menu=menu)
        self.decided_by = None
        self.decide_reason = None
        self.script_options = dict(script_options or {})
        self.last_script = None
        self.seam = seam                   # `cda.zi` or a seam of `script_seams.CDA_FAMILY` (the model checks it)
        self.period_facts = None           # kevin_cda's turns, quiescence and Q (the `market_rules` extra reads them)
        self.seam_required = False         # set by a production run that grants the seam: it never falls back

    def decide(self):
        from augment.script import ask_card          # lazy: script mode only
        from ..script_seams import cda_seam
        # Production (the Experiment 2 driver, since 1.2): the run grants each script trader a sealed decision seam
        # (`decide`), and every call goes through it (journal, budget, gate, replay). Without one, the trader asks
        # through its own `model` handle, as before.
        from augment.script import RunHalt
        seam = self.endowment.get("decide") if self.endowment.has("decide") else None
        if self.seam_required and (seam is None or not callable(getattr(seam, "ask", None))):
            # fail closed BEFORE any call: a trader the run put on the seam path never asks through its own handle
            raise RunHalt(f"script trader {self.aid} has lost its decision seam (no unjournaled fallback)")
        return ask_card(self, cda_seam(self.seam), seam=seam).value


__all__ = ["ScriptCDATrader"]
