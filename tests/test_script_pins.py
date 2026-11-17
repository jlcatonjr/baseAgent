"""augment.script.pins and the extras-text hashing (P02): card-template pins per arm, recomputed and checked.

Offline; no model call, no spend. The "no move" test recomputes every registered seam's template hash with the
pre-P02 algorithm (the extras' names only), so it holds whatever the seams' text is on the head it runs on.
"""
import functools
import importlib.util
import json
import sys

import pytest

from augment.script import (PinMismatch, ScriptSpec, Source, StaleSourceError, TemplatePin, TransformError, pin_for, registry,
                            require_pin, require_pins, template_sha256)
from augment.script.card import _template
from augment.script.extract import sha256_text

MODULES = ("baseagent.markets.script_seams", "models.script_seams")


def pick(xs, rng):
    return xs[rng.randint(0, len(xs) - 1)]


BASE = dict(seam="test.pins", script=(Source(pick),), inputs=lambda a, ctx: [("xs", a.xs)],
            legal=lambda a, inp: inp["xs"], run_rule=lambda a, inp, rng: pick(inp["xs"], rng),
            header="Run pick(xs, rng).", instruction="Reply with ONLY the value pick(xs, rng) returns.")


def _pre_p02_hash(spec, tools):
    """The template hash as computed before P02 (extras by name; here none)."""
    static = dict(_template(spec, tools, ())[3])
    assert "extras_text" not in static
    return sha256_text(json.dumps(static, sort_keys=True, separators=(",", ":")))


# ---------------------------------------------------------------- no move with extras=()
@pytest.mark.parametrize("tools", [False, True])
def test_pins_without_extras_do_not_move(tools):
    seams = registry.load(MODULES)
    assert "cda.zi" in seams
    for name, spec in seams.items():
        if tools and not spec.tools:
            continue
        assert template_sha256(spec, tools=tools) == _pre_p02_hash(spec, tools), name
        assert template_sha256(spec, tools=tools, extras=()) == template_sha256(spec, tools=tools)


# ---------------------------------------------------------------- extras' text is pinned
def _extra_module(tmp_path, body, name="p02_extra_mod"):
    path = tmp_path / f"{name}.py"
    path.write_text(body)
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return path, mod


def test_an_extras_extractor_source_change_moves_the_template_hash(tmp_path):
    path, mod = _extra_module(tmp_path, "def history(agent):\n    return 'Last price: ' + str(agent.last)\n")
    try:
        spec = ScriptSpec(**BASE, extras={"history": mod.history})
        before = template_sha256(spec, extras=("history",))
        assert before != template_sha256(spec)                       # an extra moves the pin
        assert _template(spec, False, ("history",))[3]["extras_text"]["history"]["wording_sha256"] is None
        path.write_text("def history(agent):\n    return 'Previous price: ' + str(agent.last)\n")
        with pytest.raises(StaleSourceError):                        # edited after import: not the running code
            template_sha256(spec, extras=("history",))
        _, mod = _extra_module(tmp_path, path.read_text())           # the edited extractor, loaded
        after = template_sha256(ScriptSpec(**BASE, extras={"history": mod.history}), extras=("history",))
        assert after != before                                       # same name, other text: another pin
    finally:
        sys.modules.pop("p02_extra_mod", None)


def test_an_extras_declared_wording_is_pinned():
    def block(agent):
        return block.wording.format(agent.last)
    block.wording = "Last price: {}"
    spec = ScriptSpec(**BASE, extras={"history": block})
    before = template_sha256(spec, extras=("history",))
    block.wording = "Previous price: {}"
    assert template_sha256(spec, extras=("history",)) != before
    block.wording = 3
    with pytest.raises(TransformError):
        template_sha256(spec, extras=("history",))


@pytest.mark.parametrize("extractor", [functools.partial(str), str, lambda agent: "x"])
def test_an_extractor_without_pinnable_source_is_refused(extractor):
    spec = ScriptSpec(**BASE, extras={"p": extractor})
    with pytest.raises(TransformError):
        template_sha256(spec, extras=("p",))


# ---------------------------------------------------------------- pins
def test_pin_for_and_require_pin():
    spec = ScriptSpec(**BASE)
    pin = pin_for(spec, {"tools": False, "extras": [], "draws": "live"})
    assert pin == TemplatePin("test.pins", False, (), "live", template_sha256(spec))
    assert require_pin(spec, {"draws": "live"}, pin.record()) == pin
    # draws is a run parameter in the pin record, not in the template hash
    aligned = pin_for(spec, {"draws": "aligned"})
    assert aligned.template_sha256 == pin.template_sha256 and aligned != pin
    with pytest.raises(PinMismatch, match="draws"):
        require_pin(spec, {"draws": "aligned"}, pin.record())


def test_require_pin_refuses_a_card_template_that_differs():
    spec = ScriptSpec(**BASE)
    pin = pin_for(spec, {}).record()
    other = ScriptSpec(**{**BASE, "header": "Run pick(xs, rng) now."})
    with pytest.raises(PinMismatch, match="template_sha256"):
        require_pin(other, {}, pin)
    with pytest.raises(PinMismatch, match="seam"):
        require_pin(ScriptSpec(**{**BASE, "seam": "test.other"}), {}, pin)


@pytest.mark.parametrize("bad", [
    {"seam": "x", "tools": False, "extras": [], "draws": "live"},                                  # a field missing
    {"seam": "x", "tools": 0, "extras": [], "draws": "live", "template_sha256": "a" * 64},
    {"seam": "x", "tools": False, "extras": "ab", "draws": "live", "template_sha256": "a" * 64},
    {"seam": "x", "tools": False, "extras": [], "draws": "fast", "template_sha256": "a" * 64},
    {"seam": "x", "tools": False, "extras": [], "draws": "live", "template_sha256": "A" * 64},
])
def test_a_malformed_pin_record_is_refused(bad):
    with pytest.raises(PinMismatch):
        require_pin(ScriptSpec(**BASE), {}, bad)


def test_require_pins_recomputes_each_arm_from_the_registry():
    registry.load(("baseagent.markets.script_seams",))
    spec = registry.get("cda.zi")
    pins = {"zic-script": pin_for(spec, {"tools": False}).record(),
            "zic-script-tool": pin_for(spec, {"tools": True, "draws": "aligned"}).record()}
    got = require_pins(pins, modules=["baseagent.markets.script_seams"])
    assert sorted(got) == ["zic-script", "zic-script-tool"] and got["zic-script-tool"].tools
    stale = dict(pins, **{"zic-script": dict(pins["zic-script"], template_sha256="0" * 64)})
    with pytest.raises(PinMismatch, match="differs"):
        require_pins(stale, modules=["baseagent.markets.script_seams"])
    with pytest.raises(PinMismatch, match="unknown seam"):
        require_pins({"a": dict(pins["zic-script"], seam="no.such")}, modules=["baseagent.markets.script_seams"])
    with pytest.raises(PinMismatch, match="empty"):
        require_pins({}, modules=["baseagent.markets.script_seams"])
    with pytest.raises(PinMismatch, match="modules"):
        require_pins(pins, modules="baseagent.markets.script_seams")
