"""Script-card seams on the real models (no model calls, no spend).

* The CDA seam renders the October 2026 battery's six golden prompts exactly, except the corrected payoff note.
* Every seam's fixtures match the committed goldens (`python -m augment.script check`): editing a rule function's
  source changes its card, so drift between a model's code and what its LLM agents are shown fails here.
* An obedient model, one that runs the card's own script with the offered RNG tool, reproduces the plain model
  exactly in every model (the tool draws the rule's draw on the agent's own stream).
* An unusable reply is no decision: nothing is substituted, and each model's declared no-decision behaviour holds.
"""
import ast
import pathlib
import re
import sys
import types

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from augment.script import registry, render, template_sha256  # noqa: E402
from augment.script.__main__ import main as cli  # noqa: E402
from baseagent.markets.cda.model import CDAMarketModel  # noqa: E402
from baseagent.markets.cda.script_trader import ScriptCDATrader  # noqa: E402
from baseagent.markets.zi_traders import ZIMarketModel, make_schedule  # noqa: E402
from models.axtell_firms import AxtellModel, ModelParams  # noqa: E402
from models.schelling import SchellingModel  # noqa: E402
from models.sugarscape import SugarscapeModel  # noqa: E402

registry.load(registry.DEFAULT_MODULES)
BATTERY = ROOT / "Projects/AgenticCapital/experiment1/exploratory/script_prompt_battery/golden"
VALUES = [110, 103, 96, 89, 82, 75, 68, 61, 54, 47, 40, 33, 26, 19, 12]
COSTS = [10, 17, 24, 31, 38, 45, 52, 59, 66, 73, 80, 87, 94, 101, 108]


class Obedient:
    """A model that does exactly what the card says: it executes the card's code blocks on the card's inputs and
    replies with the value of the card's call. RNG calls go through the offered tool. (Test-only `exec` of the
    card's own extracted code.)"""

    def __init__(self):
        self.prompts = []

    def answer(self, prompt):
        self.prompts.append(prompt)
        return self._run(prompt, None)

    def answer_with_tools(self, prompt, *, tools, tool_exec, sampling=None):
        self.prompts.append(prompt)
        return self._run(prompt, tool_exec), True

    @staticmethod
    def _run(prompt, tool_exec):
        head, rest = prompt.split("\n\n", 1)
        code, inputs = rest.split("Inputs for this call:\n", 1)

        class RNG:
            def randint(self, a, b):
                return tool_exec("rng_randint", {"a": a, "b": b})

            def choice(self, seq):
                r = tool_exec("rng_choice", {"seq": [list(x) if isinstance(x, tuple) else x for x in seq]})
                return tuple(r) if isinstance(r, list) else r

        rng = RNG()
        trader = types.SimpleNamespace(cap=lambda name: rng)
        ns = {"rng": rng, "trader": trader}
        exec(code, ns)  # noqa: S102 - the card's own code, in a test
        for line in inputs.split("\n\n")[0].splitlines():
            for item in line.split("; "):
                name, _, val = item.partition(" = ")
                try:
                    v = ast.literal_eval(val)
                except (ValueError, SyntaxError):
                    continue
                if name.startswith("trader."):
                    setattr(trader, name[len("trader."):], v)
                elif name.isidentifier():
                    ns[name] = v
        call = re.search(r"(\w+\([^()]*\)) returns\.", head).group(1)
        out = eval(call, ns)  # noqa: S307 - test-only
        if "first element" in prompt:
            out = out[0]
        return f"({out[0]}, {out[1]})" if isinstance(out, tuple) else str(out)


class Garbage:
    def answer(self, prompt):
        return "I would rather not say."

    def answer_with_tools(self, prompt, *, tools, tool_exec, sampling=None):
        return "nope", False


SCRIPT_TOOLS = dict(llm_prompt="script", llm_script={"tools": True})


# ---------------------------------------------------------------- rendering
BATTERY_NOTE = "trader._settle(price) runs if a quote at that price trades."


@pytest.mark.parametrize("name", ["zic_buyer_110", "zic_buyer_33", "zic_seller_10", "zic_seller_73", "ziu_buyer_33",
                                  "zic_buyer_110_tool"])
def test_cda_seam_differs_from_the_battery_goldens_only_by_the_corrected_payoff_note(name):
    """The framework renders the October 2026 battery's prompts exactly, except the payoff note, corrected on
    16 November 2026 (the trade price is the standing order's, not necessarily the quote)."""
    agent, kw = registry.fixtures("cda.zi")[name]
    ours = render(registry.get("cda.zi"), agent, **kw).text.splitlines()
    theirs = (BATTERY / f"{name}.txt").read_text().splitlines()
    assert len(ours) == len(theirs)
    diff = [(a, b) for a, b in zip(ours, theirs) if a != b]
    assert len(diff) == 1 and diff[0][1] == BATTERY_NOTE and diff[0][0].startswith("trader._settle(p) runs if")


def test_committed_goldens_match(capsys):
    assert cli(["check", "--golden", str(ROOT / "tests/golden/script_cards")]) == 0


def test_every_seam_has_fixtures_and_a_tool_fixture():
    seams = registry.seams()
    assert set(seams) >= {"cda.zi", "zi.quote", "schelling.relocate", "sugarscape.rule_m", "axtell.firm"}
    for sid in seams:
        fx = registry.fixtures(sid)
        # a seam that declares a tool has a tool fixture (the hole cards of Experiment 2's family declare none)
        assert fx and (any(kw.get("tools") for _a, kw in fx.values()) or not seams[sid].tools), sid


def test_editing_a_rule_changes_its_template_hash():
    from augment.script import ScriptSpec, Source

    def rule_a(xs, rng):
        return xs[rng.randint(0, len(xs) - 1)]

    def rule_b(xs, rng):
        return xs[rng.randint(0, len(xs) - 2)]
    base = dict(seam="t", inputs=lambda a, c: [("xs", [1])], legal=lambda a, i: [1], run_rule=lambda a, i, r: 1,
                header="h", instruction="i")
    assert template_sha256(ScriptSpec(script=(Source(rule_a),), **base)) != \
        template_sha256(ScriptSpec(script=(Source(rule_b),), **base))


def test_cards_show_the_code_the_plain_agent_runs():
    """Each plain class declares the rule it runs as a class attribute; its step calls through that attribute (the
    tracing tests in tests/test_script_binding.py check the call at runtime), and each card's source is that function."""
    import inspect
    from baseagent.markets.zi_traders import ZITrader, quote_price
    from models.axtell_firms import AxtellAgent, choose_among, tied_alternatives
    from models.schelling import SchellingAgent, relocation_target
    from models.sugarscape_agents import SugarAgent, rule_m_choice
    assert ZITrader.QUOTE_RULE is quote_price and "QUOTE_RULE" in inspect.getsource(ZITrader.step)
    assert SchellingAgent.RELOCATION_RULE is relocation_target and "RELOCATION_RULE" in inspect.getsource(SchellingAgent.step)
    assert SugarAgent.MOVE_RULE is rule_m_choice and "MOVE_RULE" in inspect.getsource(SugarAgent._choose)
    assert AxtellAgent.TIE_RULE is choose_among and AxtellAgent.TIE_SET is tied_alternatives
    assert "TIE_RULE" in inspect.getsource(AxtellAgent.step) and "TIE_SET" in inspect.getsource(AxtellAgent.step)
    for sid, fn in (("zi.quote", quote_price), ("schelling.relocate", relocation_target),
                    ("sugarscape.rule_m", rule_m_choice), ("axtell.firm", choose_among)):
        assert registry.get(sid).script[0].fn is fn


# ---------------------------------------------------------------- obedient model == plain model
def test_zi_obedient_script_trader_reproduces_plain():
    plain, script = ZIMarketModel(seed=11), ZIMarketModel(seed=11, llm_agents=True, backend=Obedient(), **SCRIPT_TOOLS)
    for _ in range(3):
        assert script.run_period() == plain.run_period()
    assert script.llm_decisions > 0 and script.fallback_decisions == 0 and script.no_decisions == 0


def test_cda_obedient_script_trader_reproduces_plain():
    kw = dict(institution="kevin_cda", seed=4, c_min=10, v_max=110)
    plain = CDAMarketModel((VALUES, COSTS), **kw)
    script = CDAMarketModel((VALUES, COSTS), llm_agents=True, backend=Obedient(), **SCRIPT_TOOLS, **kw)
    assert all(isinstance(a, ScriptCDATrader) for a in script.agents)
    for _ in range(3):
        assert script.run_period() == plain.run_period()
    assert script.llm_decisions > 0 and script.no_decisions == 0


def test_cda_ziu_script_trader_reproduces_plain():
    kw = dict(institution="kevin_cda", seed=9, c_min=10, v_max=110, strategies="ZI-U")
    plain = CDAMarketModel((VALUES, COSTS), **kw)
    script = CDAMarketModel((VALUES, COSTS), llm_agents=True, backend=Obedient(), **SCRIPT_TOOLS, **kw)
    assert script.run_period() == plain.run_period()


def test_script_mode_refusals():
    with pytest.raises(ValueError):                                    # harness institution: plain twin runs quote_price
        CDAMarketModel(make_schedule(), institution="harness", llm_agents=True, backend=Obedient(), **SCRIPT_TOOLS)
    with pytest.raises(ValueError):                                    # two-good Sugarscape has no script seam
        SugarscapeModel(n=10, seed=1, exchange=True, llm_agents=True, backend=Obedient(), **SCRIPT_TOOLS)


def test_cda_script_mode_refuses_other_strategies_and_custom_classes():
    with pytest.raises(ValueError):
        CDAMarketModel((VALUES, COSTS), institution="kevin_cda", c_min=10, v_max=110, strategies="TAKE",
                       llm_agents=True, backend=Obedient(), **SCRIPT_TOOLS)
    from baseagent.markets.zi_traders import LLMTrader
    with pytest.raises(ValueError):
        CDAMarketModel((VALUES, COSTS), institution="kevin_cda", c_min=10, v_max=110, llm_agents=True,
                       backend=Obedient(), llm_agent_cls=LLMTrader, **SCRIPT_TOOLS)


def _cells(m):
    return sorted((a.aid, m.grid.position_of(a)) for a in m.agents)


def test_schelling_obedient_script_agent_reproduces_plain():
    kw = dict(width=12, height=12, seed=5)
    plain = SchellingModel(**kw)
    script = SchellingModel(llm_agents=True, backend=Obedient(), **SCRIPT_TOOLS, **kw)
    for _ in range(3):
        plain.step()
        script.step()
        assert _cells(script) == _cells(plain)
    assert script.llm_decisions > 0 and script.no_decisions == 0


def test_sugarscape_obedient_script_agent_reproduces_plain():
    plain = SugarscapeModel(n=60, seed=7).run(6)
    script = SugarscapeModel(n=60, seed=7, llm_agents=True, backend=Obedient(), **SCRIPT_TOOLS).run(6)
    state = lambda m: sorted((a.aid, m.grid.position_of(a), a.sugar) for a in m.agents)  # noqa: E731
    assert state(script) == state(plain)
    assert script.llm_decisions > 0 and script.no_decisions == 0
    assert script.agree_decisions == script.llm_decisions          # running the script always lands in Rule M's set


def test_axtell_obedient_script_agent_reproduces_plain():
    p = ModelParams(n_max=60)
    plain, script = AxtellModel(seed=5, params=p), AxtellModel(seed=5, params=p, llm_agents=True, backend=Obedient(),
                                                                **SCRIPT_TOOLS)
    for _ in range(4):
        plain.run_period()
        script.run_period()
    assert script.firm_sizes() == plain.firm_sizes()
    assert script.llm_decisions > 0 and script.no_decisions == 0


# ---------------------------------------------------------------- no decision
def test_zi_unusable_reply_posts_nothing():
    m = ZIMarketModel(seed=2, llm_agents=True, backend=Garbage(), llm_prompt="script")
    assert m.run_period() == []
    assert m.no_decisions > 0 and m.llm_decisions == 0 and m.fallback_decisions == 0


def test_cda_unusable_reply_posts_nothing():
    m = CDAMarketModel((VALUES, COSTS), institution="kevin_cda", seed=4, c_min=10, v_max=110, llm_agents=True,
                       backend=Garbage(), llm_prompt="script")
    assert m.run_period() == [] and m.no_decisions > 0


def test_schelling_unusable_reply_stays():
    kw = dict(width=12, height=12, seed=5)
    m = SchellingModel(llm_agents=True, backend=Garbage(), llm_prompt="script", **kw)
    before = _cells(m)
    m.step()
    assert _cells(m) == before and m.no_decisions > 0


def test_sugarscape_unusable_reply_stays_but_still_harvests_and_metabolizes():
    m = SugarscapeModel(n=40, seed=3, llm_agents=True, backend=Garbage(), llm_prompt="script")
    pos = {a.aid: m.grid.position_of(a) for a in m.agents}
    m.run(1)
    survivors = [a for a in m.agents if a.aid in pos]
    assert survivors and all(m.grid.position_of(a) == pos[a.aid] for a in survivors)
    assert m.no_decisions > 0 and m.llm_decisions == 0


def test_axtell_unusable_reply_stays_with_declared_fallback():
    p = ModelParams(n_max=60)
    m = AxtellModel(seed=5, params=p, llm_agents=True, backend=Garbage(), llm_prompt="script")
    m.run_period()
    assert m.no_decisions > 0 and m.llm_decisions == 0
    assert any(str(getattr(a, "decide_reason", "")).startswith("stay:") for a in m.agents)


# ---------------------------------------------------------------- prose stays the default
def test_prose_is_the_default_everywhere():
    for m in (ZIMarketModel(seed=1, llm_agents=True, backend=Garbage()),
              SchellingModel(width=10, height=10, seed=1, llm_agents=True, backend=Garbage()),
              AxtellModel(seed=1, params=ModelParams(n_max=20), llm_agents=True, backend=Garbage())):
        assert all(getattr(a, "prompt_style", "prose") == "prose" for a in m.agents)
        assert m._llm_script is None


def test_script_options_are_validated():
    with pytest.raises(ValueError):
        ZIMarketModel(seed=1, llm_agents=True, backend=Garbage(), llm_prompt="script", llm_script={"model": "x"})
    with pytest.raises(ValueError):
        ZIMarketModel(seed=1, llm_prompt="script")                       # no LLM tier


# ---------------------------------------------------------------- card size
def test_schelling_card_size_at_default_parameters():
    """Script mode lists every empty cell within move_radius (6 by default), so Schelling cards are the longest.
    Measured here so a caller can set a `max_prompt_len` caveat knowingly; a card over a granted limit is refused
    (no decision), never truncated."""
    backend = Obedient()
    m = SchellingModel(seed=0, llm_agents=True, backend=backend, **SCRIPT_TOOLS)
    m.step()
    assert backend.prompts
    longest = max(len(p) for p in backend.prompts)
    assert longest < 2000, longest           # measured 16 Nov 2026: 356 cards, 719 to 960 characters


def test_plain_and_prose_runs_never_import_the_script_harness():
    """Plain agents pay nothing: a plain or prose run of every model leaves augment.script and the seam modules
    unimported (checked in a fresh interpreter)."""
    import subprocess
    code = r'''
import sys
sys.path.insert(0, sys.argv[1])
from baseagent.markets.zi_traders import ZIMarketModel
from baseagent.markets.cda.model import CDAMarketModel
from models.schelling import SchellingModel
from models.sugarscape import SugarscapeModel
from models.axtell_firms import AxtellModel, ModelParams

class B:
    def answer(self, p):
        return "1"

ZIMarketModel(seed=1).run_period()
ZIMarketModel(seed=1, llm_agents=True, backend=B()).run_period()
CDAMarketModel(seed=1, llm_agents=True, backend=B()).run_period()
SchellingModel(width=10, height=10, seed=1, llm_agents=True, backend=B()).step()
SugarscapeModel(n=20, seed=1, llm_agents=True, backend=B()).run(1)
AxtellModel(seed=1, params=ModelParams(n_max=20), llm_agents=True, backend=B()).run_period()
bad = [m for m in ("augment.script", "models.script_seams", "baseagent.markets.script_seams",
                   "baseagent.markets.cda.script_trader") if m in sys.modules]
print(bad)
sys.exit(1 if bad else 0)
'''
    r = subprocess.run([sys.executable, "-c", code, str(ROOT)], capture_output=True, text=True, cwd=ROOT)
    assert r.returncode == 0, r.stdout + r.stderr


# ---------------------------------------------------------------- the declared wording is bound to the code
def test_header_call_matches_the_script_function_signature():
    """The header names the call the card's own code defines: the function's name and parameters as the card shows
    them, after its declared renames (`cda.zi` drops `self`; the neutral variants rename `quote` to `act`)."""
    for sid, spec in registry.seams().items():
        call = re.search(r"(\w+)\(([^()]*)\) returns", spec.header)
        assert call, sid
        shown = ast.parse(spec.script[0].text()).body[0]          # the def as the card shows it
        name = shown.name
        params = [x.arg for x in shown.args.args if x.arg != "self"]
        assert call.group(1) == name, sid
        assert [x.strip() for x in call.group(2).split(",")] == params, sid
        assert f"{name}(" in spec.instruction or spec.seam == "axtell.firm" and "choose_among(" in spec.instruction


def test_legal_set_is_what_the_rules_own_draw_can_reach():
    from augment.script.card import probe_calls
    for sid, spec in registry.seams().items():
        for name, (agent, kw) in registry.fixtures(sid).items():
            inputs = dict(spec.inputs(agent, kw.get("ctx")))
            legal = list(spec.legal(agent, inputs))
            calls = probe_calls(spec, agent, inputs)
            if sid == "cda.zi" or sid.startswith("cda.zi."):          # cda.zi and Experiment 2's family
                assert calls == [("randint", (0, len(legal) - 1))], (sid, name)
            elif sid == "zi.quote":
                (_m, (a, b)), = calls
                assert legal == list(range(a, b + 1)), (sid, name)
            elif sid == "axtell.firm":
                assert calls == [("randint", (0, len(legal) - 1))], (sid, name)
            else:                                    # rng_choice seams: every drawable value is legal
                for _m, (seq,) in calls:
                    assert set(seq) <= set(legal), (sid, name)


def test_trade_price_is_the_standing_orders_price_as_the_payoff_note_says():
    from baseagent.markets.zi_traders import Market, MarketHandle, ZITrader
    m = Market(ceiling=200)
    b, s = ZITrader(1, "buyer", 150), ZITrader(2, "seller", 50)
    assert MarketHandle(m, s).post_ask(80) is None            # the ask stands at 80
    assert MarketHandle(m, b).post_bid(120) == 80             # the crossing bid trades at the standing ask
    note = registry.get("cda.zi").notes[0] + registry.get("zi.quote").notes[0]
    assert note.count("standing") >= 4


def test_seam_reference_page_is_current():
    """The guide's seam reference is generated from the code (`python -m augment.script docs`); it must not go stale."""
    assert cli(["docs", "--check", "--out", str(ROOT / "docs_src/guides/_generated/script-seams.md")]) == 0
