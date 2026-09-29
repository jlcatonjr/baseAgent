"""A12 item 2: `Ask.meta` and the manager's single-site, duck-typed reply unwrap (augment/manager.py)."""
import math

import pytest

import augment.manager as M
from augment.backends.reply import Reply
from augment.manager import Ask, AskError, CapabilityManager


class _Const:
    def __init__(self, value):
        self.value = value
        self.calls = 0

    def answer(self, prompt, *, sampling=None):
        self.calls += 1
        return self.value


def test_manager_does_not_import_the_backends():
    src = open(M.__file__).read()
    assert "openrouter" not in src and "backends" not in src.split('"""', 2)[2]


def test_plain_str_backend_is_unchanged_and_has_no_meta():
    r = CapabilityManager(_Const("3")).grant("a").ask("p")
    assert r.is_ok and r.value == "3" and type(r.value) is str and r.meta is None


def test_non_str_values_pass_through_unchanged():
    obj = object()
    r = CapabilityManager(_Const(obj)).grant("a").ask("p")
    assert r.is_ok and r.value is obj and r.meta is None


def test_str_subclass_without_meta_passes_through_unchanged():
    class Tagged(str):
        pass
    v = Tagged("4")
    r = CapabilityManager(_Const(v)).grant("a").ask("p")
    assert r.is_ok and r.value is v and r.meta is None


def test_reply_is_unwrapped_to_plain_str_and_fresh_meta():
    meta = {"provider": "DeepInfra", "model": "m", "cost": 1e-6, "prompt_tokens": 5, "nested": {"xs": [1, 2.5, None, True]}}
    r = CapabilityManager(_Const(Reply("7", meta))).grant("a").ask("p")
    assert r.is_ok and r.value == "7" and type(r.value) is str
    assert r.meta == meta and r.meta is not meta and r.meta["nested"] is not meta["nested"]
    meta["provider"] = "changed"                       # the backend cannot mutate the recorded receipt
    assert r.meta["provider"] == "DeepInfra"


def test_duck_typed_reply_from_any_str_subclass_with_meta():
    class Other(str):
        meta = {"k": 1}
    r = CapabilityManager(_Const(Other("5"))).grant("a").ask("p")
    assert r.value == "5" and type(r.value) is str and r.meta == {"k": 1}


def test_reply_without_meta_gives_none():
    r = CapabilityManager(_Const(Reply("1"))).grant("a").ask("p")
    assert r.is_ok and r.value == "1" and type(r.value) is str and r.meta is None


@pytest.mark.parametrize("bad", [{"x": object()}, {"x": math.nan}, {"x": math.inf}, ["not", "a", "dict"],
                                 {"x": {1, 2}}, {"x": b"bytes"}, "a string"])
def test_non_plain_or_non_dict_meta_fails_closed_uncharged(bad):
    m = CapabilityManager(_Const(Reply("1", bad)))
    r = m.grant("a", budget=3).ask("p")
    assert not r.is_ok and r.error.kind == AskError.BACKEND_UNAVAILABLE
    assert m.remaining_budget("a") == 3 and m.calls_by("a") == 0


def test_json_round_trip_semantics_are_the_documented_ones():
    # json.dumps coerces int keys to str and tuples to lists: the recorded meta is what JSON can hold.
    r = CapabilityManager(_Const(Reply("1", {1: (1, 2)}))).grant("a").ask("p")
    assert r.meta == {"1": [1, 2]}


def test_ask_ok_meta_keyword_and_slot():
    assert Ask.ok("v", meta={"a": 1}).meta == {"a": 1}
    assert Ask(True, "v", None).meta is None
    with pytest.raises(AttributeError):
        Ask.ok("v").other = 1                          # still slotted


def test_tool_path_unwraps_a_reply_too():
    class Tools:
        def answer_with_tools(self, prompt, *, tools, tool_exec, sampling=None):
            return Reply("2", {"model": "m"}), False
    r = CapabilityManager(Tools()).grant("a").ask_tool("p", tools=[], tool_exec=lambda n, a: "")
    assert r.is_ok and r.value == "2" and type(r.value) is str and r.meta == {"model": "m"}
