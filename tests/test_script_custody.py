"""The Experiment 2 custody adapter (baseagent/production/script_custody.py) and the card path's seam
(augment.script.decide_via_seam, RunHalt): @security ruling p03-exp2-interposition, option (b)."""
import hashlib
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from augment.script import RunHalt, decide, decide_via_seam, registry, render  # noqa: E402
from baseagent.production import script_custody as SC  # noqa: E402

registry.load(registry.DEFAULT_MODULES)


def card(seam="cda.zi.choose", **kw):
    agent, fkw = registry.fixtures(seam)["zic_buyer_33"]
    return render(registry.get(seam), agent, **{**fkw, **kw})


def test_the_seam_has_one_operation_and_no_attribute_that_leads_to_the_run():
    s = SC.make_seam(lambda aid, text, ps: "25", 3)
    assert isinstance(s, SC.ScriptDecision) and type(s).__slots__ == ("_ask",)
    assert [n for n in dir(s) if not n.startswith("_")] == ["ask"]
    c = card()
    assert s.ask(c.text, c.card_sha256) == "25"


def test_every_failure_behind_the_seam_becomes_a_halt_and_a_wrong_hash_halts():
    class Boom(Exception):
        pass

    def fail(aid, text, ps):
        raise Boom("custody")
    s = SC.make_seam(fail, 0)
    c = card()
    with pytest.raises(SC.ScriptHalt) as h:
        s.ask(c.text, c.card_sha256)
    assert isinstance(h.value.original, Boom) and isinstance(h.value, RunHalt)
    with pytest.raises(SC.ScriptHalt):
        SC.make_seam(lambda *a: "25", 0).ask(c.text, "0" * 64)


def test_decide_via_seam_classifies_with_the_cards_contract_and_re_raises_a_halt():
    c = card()
    ok = decide_via_seam(SC.make_seam(lambda aid, t, ps: "25", 0), c)
    assert ok.decided_by == "llm" and ok.value == 25 and ok.card_sha256 == hashlib.sha256(c.text.encode()).hexdigest()
    off = decide_via_seam(SC.make_seam(lambda aid, t, ps: "999", 0), card())
    assert off.decided_by == "none" and off.reason == "off_menu"
    with pytest.raises(RunHalt):
        decide_via_seam(SC.make_seam(lambda aid, t, ps: (_ for _ in ()).throw(ValueError()), 0), card())

    class Plain:
        def ask(self, text, sha):
            raise KeyError("a fixture's error")
    assert decide_via_seam(Plain(), card()).reason == "exception:KeyError"


def test_a_card_that_offers_tools_is_refused_on_the_seam_path():
    assert decide_via_seam(SC.make_seam(lambda *a: "25", 0), card(tools=True)).reason == "tools_unsupported"


def test_decide_re_raises_a_run_halt_before_its_catch_all():
    class Cap:
        def ask(self, text):
            raise RunHalt("stop")
    with pytest.raises(RunHalt):
        decide(Cap(), card())
