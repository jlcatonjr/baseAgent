"""Script mode on the general market: each LLM trader is handed its script card (seam cda.zi). Offline: no network."""
import re

from baseagent.markets.cda.model import CDAMarketModel

# Experiment 1's symmetric world: 15 buyer values and 15 seller costs.
schedule = ([110, 103, 96, 89, 82, 75, 68, 61, 54, 47, 40, 33, 26, 19, 12],
            [10, 17, 24, 31, 38, 45, 52, 59, 66, 73, 80, 87, 94, 101, 108])


class FirstPrice:
    """An offline stand-in for an LLM: it replies with the first price on the card's menu."""

    def answer(self, prompt):
        return re.search(r"trader\.menu = \[(\d+)", prompt).group(1)

    def answer_with_tools(self, prompt, *, tools, tool_exec, sampling=None):
        return self.answer(prompt), False                   # offered the RNG tool; answers without calling it


my_backend = FirstPrice()

model = CDAMarketModel(
    schedule, institution="kevin_cda", c_min=10, v_max=110, seed=4,
    llm_agents=True, backend=my_backend,              # the LLM tier, as before
    llm_prompt="script",                              # hand each LLM trader its script card
    llm_script={"tools": True, "draws": "live"},      # optional: the RNG tool; live or aligned draws
)
prices = model.run_period()
trader = next(a for a in model.agents if a.last_script)
print(trader.last_script.reason, trader.last_script.card_sha256)
print(model.llm_decisions, model.no_decisions)
