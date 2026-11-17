"""W1 integration: the new opt-in options together (remaining-items metaplan, step M9).

Script mode (`llm_prompt`), the prose no-quote option (`llm_on_unusable`, P07), the period rules
(`period_rules`, P04) and the LLM membership stream (`llm_membership`, P04) were built and reviewed separately. This
file runs them in combination and checks:

* every combination runs and is deterministic for a seed;
* a script-mode population that follows its cards reproduces the plain run under each period rule (the card still
  shows the code that runs, whatever the period rules are);
* no combination substitutes the rule's draw for an unusable reply where substitution is off;
* the CDA trace declares the options in use.
"""
import itertools
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from test_script_seams import Garbage, Obedient  # noqa: E402

from baseagent.markets.cda.model import CDAMarketModel  # noqa: E402
from baseagent.markets.zi_traders import ZIMarketModel  # noqa: E402

SYM = ([110, 103, 96, 89, 82, 75, 68, 61, 54, 47, 40, 33, 26, 19, 12],
       [10, 17, 24, 31, 38, 45, 52, 59, 66, 73, 80, 87, 94, 101, 108])


class Fifty:
    """A prose backend that always answers 50 (a usable price for most traders)."""

    def answer(self, prompt):
        return "50"


def _zi(seed, *, prompt, unusable, rules, membership, backend, share=0.5):
    kw = dict(seed=seed, llm_agents=share, backend=backend, llm_prompt=prompt, period_rules=rules,
              llm_membership=membership)
    if prompt == "script":
        kw["llm_script"] = {"tools": True}
    else:
        kw["llm_on_unusable"] = unusable
    return ZIMarketModel(**kw)


GRID = list(itertools.product(["prose", "script"], ["default", "no_quote"], [None, "booked"], ["main", "substream"]))


@pytest.mark.parametrize("prompt,unusable,rules,membership", GRID)
def test_every_combination_runs_and_is_deterministic(prompt, unusable, rules, membership):
    if prompt == "script" and unusable == "no_quote":
        pytest.skip("llm_on_unusable applies to prose mode; script mode never substitutes")
    backend = Obedient if prompt == "script" else Fifty
    runs = []
    for _ in range(2):
        m = _zi(7, prompt=prompt, unusable=unusable, rules=rules, membership=membership, backend=backend())
        runs.append([m.run_period() for _ in range(2)] + [(m.llm_decisions, m.fallback_decisions, m.no_decisions)])
    assert runs[0] == runs[1]
    assert runs[0][-1][0] > 0                                   # the LLM tier actually decided


@pytest.mark.parametrize("rules", [None, "booked"])
def test_card_followers_reproduce_the_plain_run_under_each_period_rule(rules):
    plain = ZIMarketModel(seed=11, period_rules=rules)
    script = ZIMarketModel(seed=11, period_rules=rules, llm_agents=True, backend=Obedient(), llm_prompt="script",
                           llm_script={"tools": True})
    for _ in range(3):
        assert script.run_period() == plain.run_period()
    assert script.llm_decisions > 0 and script.no_decisions == 0


@pytest.mark.parametrize("rules,membership", list(itertools.product([None, "booked"], ["main", "substream"])))
def test_no_substitution_where_it_is_off(rules, membership):
    script = _zi(3, prompt="script", unusable=None, rules=rules, membership=membership, backend=Garbage(), share=1.0)
    prose = _zi(3, prompt="prose", unusable="no_quote", rules=rules, membership=membership, backend=Garbage(),
                share=1.0)
    for m in (script, prose):
        assert m.run_period() == []                             # nothing posted, so nothing trades
        assert m.fallback_decisions == 0 and m.no_decisions > 0


def test_cda_trace_declares_the_options_in_use():
    m = CDAMarketModel(SYM, institution="kevin_cda", c_min=10, v_max=110, seed=5, llm_agents=0.5,
                       backend=Obedient(), llm_prompt="script", llm_script={"tools": True},
                       llm_membership="substream")
    m.run_period()
    meta = m.metadata()
    assert meta["llm_membership"] == "substream"
    for key in ("period_rules", "llm_on_unusable", "quiescence", "max_ticks", "turns"):
        assert key in meta, key
