"""augment.script core: extraction, transformations, contracts, tools, decide (no model calls, no spend)."""
import json
import random

import pytest

from augment.llm_choice import NO_QUOTE, request_value, strict_int, tally_outcomes, _strict_int
from augment.manager import CapabilityManager
from augment.script import (OneOf, ScriptSpec, Source, ToolCallError, TransformError, check_style, decide, render,
                            rng_choice, rng_randint, template_sha256)
from augment.script.card import RecordingRNG, probe_calls
from augment.script.extract import source_of


# ---------------------------------------------------------------- fixtures
def pick(xs, rng):
    """docstring removed (T1)"""
    def inner(y):
        """nested docstring removed too"""
        return y  # a comment unparse drops
    return inner(xs[rng.randint(0, len(xs) - 1)])


class Agent:
    def __init__(self, seed=0, xs=(10, 20, 30)):
        self.xs = list(xs)
        self._rng = random.Random(seed)
        self.prompt_style = "script"

    def cap(self, name):
        if name != "rng":
            raise KeyError(name)
        return self._rng


SPEC = ScriptSpec(
    seam="test.pick", script=(Source(pick),),
    inputs=lambda a, ctx: [("xs", a.xs)], legal=lambda a, inp: inp["xs"],
    run_rule=lambda a, inp, rng: pick(inp["xs"], rng),
    header="Run pick(xs, rng).", instruction="Reply with ONLY the value pick(xs, rng) returns.",
    tools=(rng_randint("You may call rng_randint(a, b)."),))


class Backend:
    """answer: a fixed reply; answer_with_tools: optionally call one tool first."""
    def __init__(self, reply="20", call=None, raise_exc=False, finish=None):
        self.reply, self.call, self.raise_exc, self.prompts = reply, call, raise_exc, []
        self.finish = finish   # finish(tool_result) -> reply, for a model that uses the tool's draw

    def answer(self, prompt):
        self.prompts.append(prompt)
        if self.raise_exc:
            raise RuntimeError("down")
        return self.reply

    def answer_with_tools(self, prompt, *, tools, tool_exec, sampling=None):
        self.prompts.append(prompt)
        out = None
        if self.call is not None:
            out = tool_exec(*self.call)
        return (self.finish(out) if self.finish else self.reply), self.call is not None


def cap(backend, **kw):
    return CapabilityManager(backend).grant("a1", **kw)


# ---------------------------------------------------------------- extraction / transformations
def test_t1_strips_docstrings_at_every_level_and_comments():
    src = source_of(pick)
    assert '"""' not in src and "docstring" not in src and "comment" not in src
    assert "def inner(y):" in src


def test_rename_must_apply_exactly_once():
    bad = ScriptSpec(**{**SPEC.__dict__, "script": (Source(pick, renames=(("rng", "r"),)),)})
    with pytest.raises(TransformError):
        render(bad, Agent())


def test_banned_word_refuses_the_card():
    bad = ScriptSpec(**{**SPEC.__dict__, "banned": ("inner",)})
    with pytest.raises(TransformError):
        render(bad, Agent())


def test_render_is_deterministic_and_hashes_split_template_from_state():
    a, b = render(SPEC, Agent()), render(SPEC, Agent())
    assert a.text == b.text and a.card_sha256 == b.card_sha256
    c = render(SPEC, Agent(xs=(1, 2)))
    assert c.template_sha256 == a.template_sha256 and c.card_sha256 != a.card_sha256
    assert template_sha256(SPEC) == a.template_sha256
    assert template_sha256(SPEC, tools=True) != a.template_sha256
    m = a.manifest
    assert m["sources"][0]["qualname"].endswith("pick") and m["python"] and m["draws"] == "live"


# ---------------------------------------------------------------- contract
def test_oneof_int_classes():
    c = OneOf((10, 20, 30))
    assert c.classify("20") == (20, None)
    assert c.classify("<think>x</think> 30") == (30, None)
    assert c.classify("25") == (None, "off_menu")
    assert c.classify("9" * 5000) == (None, "off_menu")
    assert c.classify("  ") == (None, "empty")
    assert c.classify("price = 20") == (None, "unparseable")
    assert c.classify(None) == (None, "unparseable")


def test_oneof_tuple_classes_no_eval():
    c = OneOf(((3, 4), (5, 1)))
    assert c.classify("(3, 4)") == ((3, 4), None)
    assert c.classify("5,1") == ((5, 1), None)
    assert c.classify("(9, 9)") == (None, "off_menu")
    assert c.classify("__import__('os')") == (None, "unparseable")
    assert c.classify("(3, 4) because") == (None, "unparseable")


def test_oneof_rejects_mixed_values():
    with pytest.raises(TypeError):
        OneOf((1, (2, 3)))


# ---------------------------------------------------------------- decide
def test_decide_llm_ok_and_none_without_substitution():
    ag = Agent(seed=5)
    before = ag._rng.getstate()
    ch = decide(cap(Backend("20")), render(SPEC, ag))
    assert (ch.value, ch.decided_by, ch.reason, ch.index) == (20, "llm", "ok", 1)
    for reply, why in (("25", "off_menu"), ("", "empty"), ("twenty", "unparseable")):
        ch = decide(cap(Backend(reply)), render(SPEC, ag))
        assert (ch.value, ch.decided_by, ch.reason) == (None, "none", why)
    assert ag._rng.getstate() == before          # live mode, no tool call: nothing drawn


def test_decide_mediated_errors_are_none():
    ch = decide(cap(Backend(raise_exc=True)), render(SPEC, Agent()))
    assert (ch.decided_by, ch.reason) == ("none", "backend-unavailable")
    ch = decide(cap(Backend("20"), budget=0), render(SPEC, Agent()))
    assert (ch.decided_by, ch.reason) == ("none", "rate-limited")


def test_card_over_a_prompt_caveat_is_refused_not_truncated():
    from augment.caveat import Caveat
    c = CapabilityManager(Backend("20")).grant("a1").attenuate(Caveat("max_prompt_len", 20))
    ch = decide(c, render(SPEC, Agent()))
    assert (ch.decided_by, ch.reason) == ("none", "refused")


def test_tools_unsupported_cap_is_refused_before_any_call():
    class Plain:
        def ask(self, p):
            raise AssertionError("must not be called")
    ch = decide(Plain(), render(SPEC, Agent(), tools=True))
    assert (ch.decided_by, ch.reason) == ("none", "tools_unsupported")


# ---------------------------------------------------------------- tools
def test_tool_accepts_only_the_rules_own_call_and_draws_the_rules_draw():
    ag, twin = Agent(seed=7), Agent(seed=7)
    ch = decide(cap(Backend(call=("rng_randint", json.dumps({"a": 0, "b": 2})), finish=lambda i: str(ag.xs[i]))),
                render(SPEC, ag, tools=True))
    assert ch.decided_by == "llm" and ch.value == pick(twin.xs, twin._rng)
    assert ag._rng.getstate() == twin._rng.getstate()
    assert ch.tool_log[0]["name"] == "rng_randint" and "result" in ch.tool_log[0]


@pytest.mark.parametrize("args", [{"a": 0, "b": 1}, {"a": 0, "b": True}, {"a": 0}, "nope", {"a": 0, "b": 2, "c": 1}])
def test_tool_refuses_other_arguments_without_drawing(args):
    ag = Agent(seed=7)
    before = ag._rng.getstate()
    ch = decide(cap(Backend("20", call=("rng_randint", args))), render(SPEC, ag, tools=True))
    assert (ch.decided_by, ch.reason) == ("none", "tool_refused")
    assert ag._rng.getstate() == before and "refused" in ch.tool_log[0]


def test_one_tool_call_per_decision():
    card = render(SPEC, Agent(), tools=True)
    card.tool_exec("rng_randint", {"a": 0, "b": 2})
    with pytest.raises(ToolCallError):
        card.tool_exec("rng_randint", {"a": 0, "b": 2})


def test_ungranted_tool_name_is_refused():
    card = render(SPEC, Agent(), tools=True)
    with pytest.raises(ToolCallError):
        card.tool_exec("os_system", {})


def test_aligned_mode_draws_like_the_rule_and_replays():
    ag, twin = Agent(seed=3), Agent(seed=3)
    card = render(SPEC, ag, tools=True, draws="aligned")
    assert card.rule_value == pick(twin.xs, twin._rng)
    assert ag._rng.getstate() == twin._rng.getstate()          # drawn already, whatever the model does
    ch = decide(cap(Backend(call=("rng_randint", {"a": 0, "b": 2}), finish=lambda i: str(ag.xs[i]))), card)
    assert ch.value == card.rule_value and ch.matched_rule is True
    assert ag._rng.getstate() == twin._rng.getstate()          # the replay drew nothing more


def test_probe_records_the_rules_call_without_drawing():
    ag = Agent(seed=1)
    before = ag._rng.getstate()
    assert probe_calls(SPEC, ag, {"xs": [1, 2, 3, 4]}) == [("randint", (0, 3))]
    assert ag._rng.getstate() == before


def test_rng_choice_tool_exact_sequence():
    def choose(cells, rng):
        return rng.choice(cells)
    spec = ScriptSpec(seam="test.choose", script=(Source(choose),), inputs=lambda a, ctx: [("cells", ctx)],
                      legal=lambda a, inp: inp["cells"], run_rule=lambda a, inp, rng: choose(inp["cells"], rng),
                      header="h", instruction="i", tools=(rng_choice("You may call rng_choice(seq)."),))
    cells = [(1, 2), (3, 4), (1, 2)]
    ag, twin = Agent(seed=9), Agent(seed=9)
    card = render(spec, ag, ctx=cells, tools=True)
    assert card.tool_exec("rng_choice", {"seq": [[1, 2], [3, 4], [1, 2]]}) == list(twin._rng.choice(cells))
    with pytest.raises(ToolCallError):
        render(spec, Agent(), ctx=cells, tools=True).tool_exec("rng_choice", {"seq": [[1, 2], [3, 4]]})


def test_recording_rng_records_in_order():
    r = RecordingRNG(random.Random(0))
    r.randint(1, 3), r.choice([5, 6])
    assert [c[0] for c in r.calls] == ["randint", "choice"]


# ---------------------------------------------------------------- llm_choice additions (template fix 1.1)
def test_strict_int_is_the_same_function():
    assert strict_int is _strict_int


def test_request_value_no_quote_substitutes_nothing():
    def default():
        raise AssertionError("default must not be called")
    for reply, why in (("7", None), ("99", "out_of_range"), ("", "empty"), ("x", "unparseable")):
        ch = request_value(cap(Backend(reply)), 1, 10, default=default, on_unusable=NO_QUOTE)
        if why is None:
            assert (ch.value, ch.decided_by) == (7, "llm")
        else:
            assert (ch.value, ch.decided_by, ch.reason) == (None, "none", why)
    with pytest.raises(ValueError):
        request_value(cap(Backend("1")), 1, 10, default=default, on_unusable=NO_QUOTE, clamp=True)


def test_tally_outcomes_counts_three_and_resets():
    class A:
        def __init__(self, d):
            self.decided_by = d
    ags = [A("llm"), A("default"), A("none"), A("none"), A(None)]
    assert tally_outcomes(ags) == (1, 1, 2)
    assert all(a.decided_by is None for a in ags)


def test_check_style():
    assert check_style("prose", None) == {}
    assert check_style("script", None)["draws"] == "live"
    for bad in (("haiku", None), ("prose", {}), ("script", {"temperature": 0}), ("script", {"draws": "x"})):
        with pytest.raises(ValueError):
            check_style(*bad)
    with pytest.raises(ValueError):
        check_style("script", None, llm_agents=False)


def test_executor_failure_is_a_refusal_even_if_the_backend_swallows_it():
    """@security condition (16 Nov 2026): a non-ToolCallError executor failure must still make the decision unusable."""
    class Swallow(Backend):
        def answer_with_tools(self, prompt, *, tools, tool_exec, sampling=None):
            try:
                tool_exec("rng_randint", {"a": 0, "b": 2})
            except Exception:
                pass
            return "20", True

    class Broken(Agent):
        def cap(self, name):
            raise RuntimeError("capability gone")
    ch = decide(cap(Swallow()), render(SPEC, Broken(), tools=True))
    assert (ch.decided_by, ch.reason) == ("none", "tool_refused")
    assert ch.tool_log[0]["refused"] == "RuntimeError"


def test_refused_calls_are_logged_too():
    card = render(SPEC, Agent(), tools=True)
    with pytest.raises(ToolCallError):
        card.tool_exec("os_system", {})
    with pytest.raises(ToolCallError):
        card.tool_exec("rng_randint", {"a": 0, "b": 2})
    assert [e["name"] for e in card.tool_log] == ["os_system", "rng_randint"]
    assert all("refused" in e for e in card.tool_log)
