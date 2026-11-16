"""The two links every script card depends on, checked per seam by runtime tracing (REMEDIATION_PLAN.md, v2).

L1, ABM file to card. The plain (non-agent) model calls exactly the code object the card is extracted from, and that
code object is what the manifest's file compiles to. The card text differs from that file's source only by the
declared transformations.

L2, card to agent. Every request that reaches the backend is exactly one recorded card (prompt and tool specs). Each
card's inputs equal the arguments the plain rule received in the same decision of the paired plain run. The card's
text, re-parsed independently, gives back exactly those inputs.

The last section breaks each guarantee on purpose and shows the check catches it.
"""
import ast
import dataclasses
import importlib
import pathlib
import sys
import textwrap

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from test_script_seams import Obedient  # noqa: E402

from augment.script import BindingError, StaleSourceError, TransformError, registry  # noqa: E402
from augment.script.extract import check_round_trip, provenance, source_of  # noqa: E402
from augment.script.verify import (RecordingBackend, paired, prompts_are_cards, trace_cards,  # noqa: E402
                                   trace_rule_calls)
from baseagent.markets.cda.model import CDAMarketModel  # noqa: E402
from baseagent.markets.cda.strategies import ZIC  # noqa: E402
from baseagent.markets.zi_traders import ZIMarketModel, quote_price  # noqa: E402
from models.axtell_firms import AxtellModel, ModelParams, choose_among, tied_alternatives  # noqa: E402
from models.schelling import SchellingModel, relocation_target  # noqa: E402
from models.sugarscape import SugarscapeModel  # noqa: E402
from models.sugarscape_agents import rule_m_choice  # noqa: E402

registry.load(registry.DEFAULT_MODULES)
SYM = ([110, 103, 96, 89, 82, 75, 68, 61, 54, 47, 40, 33, 26, 19, 12],
       [10, 17, 24, 31, 38, 45, 52, 59, 66, 73, 80, 87, 94, 101, 108])
SCRIPT = dict(llm_agents=True, llm_prompt="script", llm_script={"tools": True})


def _firm(c):
    return (c.firm_id, c.startup)


# seam -> (plain model factory(**kw), advance, projectors for the plain rule calls, plain-log -> [(aid, inputs dict)])
def _flat(log):
    return [(aid, proj) for aid, _q, proj in log]


def _axtell_pairs(log):
    """Pair each activation's tied_alternatives call with its choose_among call; label tied firms by position k."""
    out, pending = [], {}
    for aid, q, proj in log:
        if q == "tied_alternatives":
            pending[aid] = proj
        else:
            alts = pending.pop(aid)
            out.append((aid, {"tied": [(alts.index(firm), e, w) for firm, e, w in proj]}))
    return out


CASES = {
    "zi.quote": (lambda seed=5, **kw: ZIMarketModel(seed=seed, **kw), lambda m: [m.run_period() for _ in range(2)],
                 {quote_price: lambda a: {"role": a["role"], "valuation": a["valuation"], "ceiling": a["ceiling"]}},
                 _flat),
    "cda.zi": (lambda seed=5, **kw: CDAMarketModel(SYM, institution="kevin_cda", c_min=10, v_max=110, seed=seed, **kw),
               lambda m: [m.run_period() for _ in range(2)],
               {ZIC.quote: lambda a: {"trader.role": a["trader"].role, "trader.valuation": a["trader"].valuation,
                                      "trader.menu": list(a["trader"].menu)}},
               _flat),
    "cda.zi/ZI-U": (lambda seed=5, **kw: CDAMarketModel(SYM, institution="kevin_cda", c_min=10, v_max=110, seed=seed,
                                                         strategies="ZI-U", **kw),
                    lambda m: [m.run_period() for _ in range(2)],
                    {ZIC.quote: lambda a: {"trader.role": a["trader"].role, "trader.valuation": a["trader"].valuation,
                                           "trader.menu": list(a["trader"].menu)}},
                    _flat),
    "schelling.relocate": (lambda seed=5, **kw: SchellingModel(width=12, height=12, seed=seed, **kw),
                           lambda m: [m.step() for _ in range(3)],
                           {relocation_target: lambda a: {"empties": [tuple(c) for c in a["empties"]]}},
                           _flat),
    "sugarscape.rule_m": (lambda seed=5, **kw: SugarscapeModel(n=50, seed=seed, **kw), lambda m: m.run(4),
                          {rule_m_choice: lambda a: {"candidates": [(tuple(c), s, d) for c, s, d in a["candidates"]]}},
                          _flat),
    "axtell.firm": (lambda seed=5, **kw: AxtellModel(seed=seed, params=ModelParams(n_max=40), **kw),
                    lambda m: [m.run_period() for _ in range(3)],
                    {tied_alternatives: lambda a: [_firm(c) for c, _e, _w in a["alternatives"]],
                     choose_among: lambda a: [(_firm(c), e, w) for c, e, w in a["tied"]]},
                    _axtell_pairs),
}


def _parse_inputs(text):
    """Independent re-reading of a card's 'Inputs for this call:' block (not the harness's code)."""
    block = text.split("Inputs for this call:\n", 1)[1].split("\n\n", 1)[0]
    out = {}
    for line in block.splitlines():
        for item in line.split("; "):
            name, sep, val = item.partition(" = ")
            if not sep:
                continue
            try:
                out[name] = ast.literal_eval(val)
            except (ValueError, SyntaxError):
                continue
    return out


def _run_pair(seam, plain_kw=None, seed=5):
    build, advance, projectors, to_pairs = CASES[seam]
    with trace_rule_calls(projectors) as plain_log:
        advance(build(seed=seed, **(plain_kw or {})))
    backend = RecordingBackend(Obedient())
    with trace_cards() as cards:
        m = build(seed=seed, backend=backend, **SCRIPT)
        advance(m)
    return to_pairs(plain_log), cards, backend, m


# ---------------------------------------------------------------- L1 and L2, per seam
@pytest.mark.parametrize("seam", sorted(CASES))
def test_plain_agent_runs_the_cards_code_object_from_the_named_file(seam):
    spec = registry.get(seam.split("/")[0])
    plain, cards, _b, _m = _run_pair(seam)
    assert plain, f"{seam}: the plain model never called {spec.script[0].fn.__qualname__}"
    fn = spec.script[0].fn
    prov = provenance(fn)
    assert (ROOT / prov["file"]).resolve() == pathlib.Path(fn.__code__.co_filename).resolve()
    assert prov["module"] == fn.__module__
    for _aid, card in cards:
        assert card.manifest["sources"][0]["qualname"] == fn.__qualname__
        assert card.manifest["sources"][0]["file"] == prov["file"]


@pytest.mark.parametrize("seam", sorted(CASES))
def test_every_backend_request_is_exactly_a_recorded_card(seam):
    _plain, cards, backend, m = _run_pair(seam)
    assert cards and not prompts_are_cards(backend.requests, cards)
    assert m.llm_decisions == len(cards) and m.no_decisions == 0


@pytest.mark.parametrize("seed", [5, 11, 23])
@pytest.mark.parametrize("seam", sorted(CASES))
def test_each_cards_inputs_are_what_the_plain_rule_received(seam, seed):
    plain, cards, _b, _m = _run_pair(seam, seed=seed)
    pairs, problems = paired(plain, [(aid, dict(c.inputs)) for aid, c in cards])
    assert not problems, problems
    bad = [(aid, p, s) for aid, p, s in pairs if p != s]
    assert pairs and not bad, bad[:2]


@pytest.mark.parametrize("seam", sorted(CASES))
def test_card_text_reparsed_gives_its_inputs(seam):
    _plain, cards, _b, _m = _run_pair(seam)
    for _aid, card in cards:
        assert _parse_inputs(card.text) == dict(card.inputs)


@pytest.mark.parametrize("seam", ["zi.quote", "schelling.relocate", "sugarscape.rule_m", "axtell.firm"])
def test_minimal_harness_plain_agents_run_the_same_code_object(seam):
    """Plain agents routed through `minimal_decide` (agentic_harness, the placebo) call the same rule function."""
    plain, _cards, _b, _m = _run_pair(seam, plain_kw={"agentic_harness": True, "harness_prob": 1.0})
    assert plain


@pytest.mark.parametrize("seam", sorted(registry.seams()))
def test_every_source_round_trips_and_is_the_running_code(seam):
    spec = registry.get(seam)
    for src in spec.script + spec.payoff:
        check_round_trip(src.fn, src.text(), src.renames)        # raises on any undeclared difference
        assert provenance(src.fn)["source_sha256"]


# ---------------------------------------------------------------- the checks catch deliberate breaks
def test_break_strategy_override_is_refused():
    class Override(ZIC):
        def quote(self, trader):
            return trader.menu[0]
    m = CDAMarketModel(SYM, institution="kevin_cda", c_min=10, v_max=110, seed=5, backend=Obedient(), **SCRIPT)
    for a in m.agents:
        a.strategy = Override()
    with pytest.raises(BindingError):
        m.run_period()


def test_break_source_edited_after_import_is_refused(tmp_path, monkeypatch):
    mod = tmp_path / "stale_rule_mod.py"
    mod.write_text(textwrap.dedent('''
        def rule(xs, rng):
            return xs[rng.randint(0, len(xs) - 1)]
    '''))
    monkeypatch.syspath_prepend(str(tmp_path))
    monkeypatch.delitem(sys.modules, "stale_rule_mod", raising=False)
    m = importlib.import_module("stale_rule_mod")
    monkeypatch.delitem(sys.modules, "stale_rule_mod", raising=False)
    assert "len(xs) - 1" in source_of(m.rule)
    mod.write_text(mod.read_text().replace("len(xs) - 1", "len(xs) - 2"))      # edited on disk; old code still runs
    with pytest.raises(StaleSourceError):
        source_of(m.rule)


def test_break_wrong_file_or_function_is_refused(tmp_path, monkeypatch):
    mod = tmp_path / "moved_rule_mod.py"
    mod.write_text("def rule(xs, rng):\n    return xs[0]\n")
    monkeypatch.syspath_prepend(str(tmp_path))
    monkeypatch.delitem(sys.modules, "moved_rule_mod", raising=False)
    m = importlib.import_module("moved_rule_mod")
    monkeypatch.delitem(sys.modules, "moved_rule_mod", raising=False)
    mod.write_text("def other(xs, rng):\n    return xs[0]\n")                    # the function is no longer there
    with pytest.raises(StaleSourceError):
        source_of(m.rule)


def test_break_undeclared_transformation_is_refused():
    src = registry.get("zi.quote").script[0]
    tampered = src.text().replace("randint(1, valuation)", "randint(2, valuation)")
    with pytest.raises(TransformError):
        check_round_trip(src.fn, tampered, src.renames)


def test_break_tampered_prompt_is_caught():
    _plain, cards, backend, _m = _run_pair("zi.quote")
    backend.requests[0] = dict(backend.requests[0], prompt=backend.requests[0]["prompt"] + " ")
    assert prompts_are_cards(backend.requests, cards)


def test_break_wrong_input_mapping_is_caught(monkeypatch):
    import baseagent.markets.script_seams as seams
    wrong = dataclasses.replace(seams.ZI_QUOTE, inputs=lambda t, ctx: [("role", ctx["role"]),
                                                                        ("valuation", int(ctx["valuation"])
                                                                         - (ctx["role"] == "buyer")),
                                                                        ("ceiling", int(ctx["ceiling"]))])
    monkeypatch.setattr(seams, "ZI_QUOTE", wrong)
    plain, cards, _b, _m = _run_pair("zi.quote")
    pairs, _problems = paired(plain, [(aid, dict(c.inputs)) for aid, c in cards])
    assert any(p != s for _aid, p, s in pairs)


@pytest.mark.parametrize("seam", ["zi.quote", "cda.zi"])
def test_both_runs_settle_through_the_payoff_the_card_shows(seam):
    from baseagent.markets.zi_traders import ZITrader
    build, advance, _p, _t = CASES[seam]
    with trace_rule_calls({ZITrader._settle: lambda a: a["price"]}) as plain:
        advance(build())
    with trace_rule_calls({ZITrader._settle: lambda a: a["price"]}) as script:
        advance(build(backend=Obedient(), **SCRIPT))
    assert plain and [p for _a, _q, p in plain] == [p for _a, _q, p in script]


# ---------------------------------------------------------------- round-2 breaks: bypass, binding, rounding, helpers
def test_break_agent_that_skips_its_card_is_refused():
    """The pattern of models/ask_entry.py's AskSugarAgent (defined inside a function there): a subclass overriding the
    method that consults the card. Script mode is refused."""
    from models.sugarscape_agents import LLMSugarAgent

    class Skips(LLMSugarAgent):
        def _choose(self, candidates):
            return candidates[0][0]
    with pytest.raises(TypeError):
        SugarscapeModel(n=10, seed=1, backend=Obedient(), llm_agent_cls=Skips, **SCRIPT)


def test_break_swapped_rule_is_refused():
    from models.schelling import LLMSchellingAgent

    class Swapped(LLMSchellingAgent):
        RELOCATION_RULE = staticmethod(lambda empties, rng: empties[0])
    m = SchellingModel(width=12, height=12, seed=5, backend=Obedient(), llm_agent_cls=Swapped, **SCRIPT)
    with pytest.raises(BindingError):
        m.step()


def test_break_swapped_payoff_is_refused():
    from baseagent.markets.zi_traders import LLMTrader

    class OtherPayoff(LLMTrader):
        def _settle(self, price):
            self.surplus, self.active = 0, False
    m = ZIMarketModel(seed=5, backend=Obedient(), llm_agent_cls=OtherPayoff, **SCRIPT)
    with pytest.raises(BindingError):
        m.run_period()


def test_break_non_integer_input_is_refused_not_rounded():
    from augment.script import render
    spec = registry.get("cda.zi")
    agent, _kw = registry.fixtures("cda.zi")["zic_buyer_33"]
    agent.valuation = 33.5
    with pytest.raises(TransformError):
        render(spec, agent)


def test_break_rule_calling_an_off_card_helper_is_refused(tmp_path, monkeypatch):
    (tmp_path / "helper_rule_mod.py").write_text(
        "def helper(x):\n    return x + 1\n\n\ndef rule(xs, rng):\n    return helper(xs[0])\n")
    monkeypatch.syspath_prepend(str(tmp_path))
    monkeypatch.delitem(sys.modules, "helper_rule_mod", raising=False)
    m = importlib.import_module("helper_rule_mod")
    monkeypatch.delitem(sys.modules, "helper_rule_mod", raising=False)
    with pytest.raises(TransformError):
        source_of(m.rule)


# ---------------------------------------------------------------- round-3 breaks: entry list, inputs, mode, binding
def test_break_subclass_cannot_shrink_its_script_entry():
    from models.sugarscape_agents import LLMSugarAgent

    class Shrunk(LLMSugarAgent):
        SCRIPT_ENTRY = ()

        def _choose(self, candidates):
            return candidates[0][0]
    with pytest.raises(TypeError):
        SugarscapeModel(n=10, seed=1, backend=Obedient(), llm_agent_cls=Shrunk, **SCRIPT)


@pytest.mark.parametrize("make", [
    lambda: (SchellingModel, dict(width=10, height=10), "models.schelling", "LLMSchellingAgent", "relocation_inputs",
             lambda self: {"empties": []}),
    lambda: (SchellingModel, dict(width=10, height=10), "models.schelling", "LLMSchellingAgent", "happy",
             lambda self: False),
    lambda: (SugarscapeModel, dict(n=10), "models.sugarscape_agents", "LLMSugarAgent", "step", lambda self: None),
    lambda: (ZIMarketModel, dict(), "baseagent.markets.zi_traders", "LLMTrader", "quote_inputs",
             lambda self, market: {"role": self.role, "valuation": self.valuation, "ceiling": 0}),
    lambda: (AxtellModel, dict(params=ModelParams(n_max=20)), "models.axtell_firms", "LLMFirmAgent",
             "firm_alternatives", lambda self, view: []),
    lambda: (ZIMarketModel, dict(), "baseagent.markets.zi_traders", "LLMTrader", "prompt_style",
             property(lambda self: "prose")),
])
def test_break_overriding_an_input_entry_or_mode_method_is_refused(make):
    model_cls, kw, mod, cls_name, attr, impl = make()
    base = getattr(importlib.import_module(mod), cls_name)
    sub = type("Override", (base,), {attr: impl})
    with pytest.raises(TypeError):
        model_cls(seed=1, backend=Obedient(), llm_agent_cls=sub, **kw, **SCRIPT)


def test_break_missing_rule_attribute_is_refused():
    from models.schelling import LLMSchellingAgent

    class NoRule(LLMSchellingAgent):
        RELOCATION_RULE = None
    m = SchellingModel(width=12, height=12, seed=5, backend=Obedient(), llm_agent_cls=NoRule, **SCRIPT)
    with pytest.raises(BindingError):
        m.step()


def test_break_look_alike_callable_is_refused():
    from models.schelling import LLMSchellingAgent

    class LookAlike:
        __func__ = relocation_target

        def __call__(self, empties, rng):
            return empties[0]

    class Wrapped(LLMSchellingAgent):
        RELOCATION_RULE = LookAlike()
    m = SchellingModel(width=12, height=12, seed=5, backend=Obedient(), llm_agent_cls=Wrapped, **SCRIPT)
    with pytest.raises(BindingError):
        m.step()


def test_break_shadowed_builtin_is_refused(tmp_path, monkeypatch):
    (tmp_path / "shadow_rule_mod.py").write_text(
        "def max(*a):\n    return 0\n\n\ndef rule(xs, rng):\n    return max(xs)\n")
    monkeypatch.syspath_prepend(str(tmp_path))
    monkeypatch.delitem(sys.modules, "shadow_rule_mod", raising=False)
    m = importlib.import_module("shadow_rule_mod")
    monkeypatch.delitem(sys.modules, "shadow_rule_mod", raising=False)
    with pytest.raises(TransformError):
        source_of(m.rule)


def test_information_treatment_cannot_silently_vanish_in_script_mode():
    with pytest.raises(ValueError):
        CDAMarketModel(SYM, institution="kevin_cda", c_min=10, v_max=110, seed=5, information="exp1:B",
                       backend=Obedient(), **SCRIPT)


def test_break_card_sent_twice_is_caught():
    _plain, cards, backend, _m = _run_pair("zi.quote")
    backend.requests[1] = backend.requests[0]
    assert prompts_are_cards(backend.requests, cards)
