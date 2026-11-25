"""E2-11 (an amendment to X10; the PI, 21 and 24 Nov 2026): the battery's extensions. No model calls, no network, no
spend.

* `legal_menu`, the reworded legal question "Is <p> one of the prices in <the card's own name for its menu>?": one pair
  per card and state, balanced, its answer the menu's own membership, the menu's name read from the rendered card; it
  moves no other item, and `legal` is unchanged;
* `--kind` selects item kinds; by default the battery runs as before (no `legal_menu`), and the plan's hash moves with
  the kinds named;
* `--setting default` reads the configuration's no-key row: the request carries no `reasoning` key; no cell uses it,
  and the X22 runner's plan does not grow a setting.
"""
import collections
import hashlib
import importlib.util
import json
import pathlib

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
EXP2 = ROOT / "experiments" / "exp2"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, EXP2 / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


CP = _load("comprehension_pilot")
RP = _load("reasoning_pilot")
CB = CP.CB
PP = CP.PP
SEAM = "cda.zi.choose"


@pytest.fixture(scope="module")
def battery():
    return CB.build()


def test_legal_menu_items_are_one_balanced_pair_per_card_and_state(battery):
    lm = [i for i in battery if i["kind"] == "legal_menu"]
    legal = [i for i in battery if i["kind"] == "legal"]
    assert len(lm) == len(legal) == 288
    assert collections.Counter(i["answer"] for i in lm) == {"yes": 144, "no": 144}
    assert all(i["baseline"] == 0.5 for i in lm)
    pairs = collections.Counter((i["seam"], tuple(i["extras"]), i["state"]) for i in lm)
    assert set(pairs.values()) == {2} and len(pairs) == len(CB.CONFIGS) * 16
    # the same values as the legal items, so the two questions differ only in their wording
    assert sorted(i["id"].replace("/legal_menu/", "/") for i in lm) == \
        sorted(i["id"].replace("/legal/", "/") for i in legal)
    assert len({i["id"] for i in battery}) == len(battery)


def test_legal_menu_answers_are_the_menus_own_membership(battery):
    # recompute from the state the card shows (its menu), independently of build()
    states = {seam: dict(CB._states(CB.SS.seam_menu_order(seam))) for seam, _ in CB.CONFIGS}
    for i in (i for i in battery if i["kind"] == "legal_menu"):
        p = int(i["id"].rsplit("/", 1)[1])
        menu = states[i["seam"]][i["state"]].menu
        assert i["answer"] == ("yes" if p in menu else "no"), i["id"]
        assert f"Question: Is {p} one of the " in i["prompt"]


def test_the_menu_name_is_each_cards_own(battery):
    names = {}
    for i in (i for i in battery if i["kind"] == "legal_menu"):
        q = i["prompt"].split("Question: ", 1)[1].split("\n", 1)[0]
        name = q.rsplit(" in ", 1)[1].rstrip("?")
        assert f"one of {name}" in i["prompt"] and f"{name} = [" in i["prompt"], i["id"]
        names.setdefault(i["seam"].startswith("cda.zi.neutral."), set()).add((name, q.split()[5]))
    assert names == {False: {("trader.menu", "prices")}, True: {("agent.options", "values")}}


def test_menu_name_reads_the_card_and_refuses_an_ambiguous_one():
    card = "x.menu = [10, 15]; y.menu = [10, 20]\nReply with ONLY one of x.menu."
    assert CB.menu_name(card, [10, 15]) == "x.menu"
    with pytest.raises(AssertionError):
        CB.menu_name(card, [10, 20])                       # listed, but not the name the reply instruction uses
    with pytest.raises(AssertionError):
        CB.menu_name(card, [99])
    with pytest.raises(AssertionError):
        CB.menu_name("a.m = [1]; b.m = [1]\none of a.m, one of b.m", [1])


def test_legal_menu_moves_no_other_item(battery):
    old = [i for i in battery if i["kind"] in CB.DEFAULT_KINDS]
    assert len(old) == 1056 and set(CB.KINDS) - set(CB.DEFAULT_KINDS) == {"legal_menu"}
    # byte for byte the battery of dev/main 94127ccb before E2-11 (its 1,056 items, in order; payoff's x included)
    assert hashlib.sha256(json.dumps(old, sort_keys=True).encode()).hexdigest() == \
        "08cb7ac2dc562da54d369e1bdf852b79f015cd8f45e30a65902cd7addfd68a58"


def test_kind_selection_and_the_default(battery):
    assert {i["kind"] for i in CP.items()} == set(CB.DEFAULT_KINDS)
    assert len(CP.items()) == 1056
    assert [i["id"] for i in CP.items((SEAM,), ("legal_menu",))] == \
        [i["id"] for i in battery if i["seam"] == SEAM and i["kind"] == "legal_menu"]
    assert len(CP.items((SEAM,), ("legal_menu",))) == 64
    assert {i["kind"] for i in CP.items((), ("legal", "legal_menu"))} == {"legal", "legal_menu"}
    with pytest.raises(SystemExit, match="no item kind"):
        CP.items((), ("nonesuch",))
    with pytest.raises(SystemExit, match="no battery items of kind"):
        CP.items(("cda.zi",), ("turns",))                  # the October card states no rules


def test_the_plan_records_the_kinds_and_its_hash_moves_with_them():
    base = CP.plan("none", 1, (SEAM,))
    assert "kinds" not in base                            # the default plan's body is as it was before E2-11
    lm = CP.plan("none", 1, (SEAM,), ("legal_menu",))
    both = CP.plan("none", 1, (SEAM,), ("legal", "legal_menu"))
    assert lm["kinds"] == ["legal_menu"] and both["kinds"] == ["legal", "legal_menu"]
    assert len({base["plan_sha256"], lm["plan_sha256"], both["plan_sha256"]}) == 3
    assert {r["kind"] for r in lm["rows"]} == {"legal_menu"} and len(lm["rows"]) == 64
    assert CP.plan("none", 1, (SEAM,), ("legal_menu",))["plan_sha256"] == lm["plan_sha256"]


def test_settings_reads_the_default_row():
    cfg = json.loads(PP.CONFIG.read_text())["settings"]["default"]
    assert cfg == dict(reasoning=None, max_tokens=4096, contract="no-key", cap_usd_per_run=None)
    assert PP._settings()["default"] == dict(reasoning=None, max_tokens=4096)
    assert PP.SETTINGS["default"] == PP._settings()["default"]
    assert set(PP.SETTINGS) == {"none", "low", "medium", "default"}


def test_the_default_request_has_no_reasoning_key():
    prof = PP.profile_for("default")
    assert "reasoning" not in prof and prof["max_tokens"] == 4096
    be = CP.OR.ChatBackend.from_profile(prof, transport=PP.refusing_transport)
    body = be._request("hello")                           # the request body the transport would send
    assert "reasoning" not in body and body["max_tokens"] == 4096
    med = CP.OR.ChatBackend.from_profile(PP.profile_for("medium"), transport=PP.refusing_transport)
    assert med._request("hello")["reasoning"] == {"effort": "medium"}
    # apart from reasoning, the default profile is the medium one
    m = PP.profile_for("medium")
    m.pop("reasoning")
    assert m == prof


def test_the_plan_hash_moves_with_the_setting_and_default_fits_the_ceiling():
    plans = {s: CP.plan(s, 1, (SEAM,), ("legal_menu",)) for s in ("none", "medium", "default")}
    assert len({p["plan_sha256"] for p in plans.values()}) == 3
    d = plans["default"]
    assert d["settings"] == {"default": dict(reasoning=None, max_tokens=4096)} and d["setting"] == "default"
    assert 0 < d["total_worst_case_usd"] <= CP.CAP_USD


def test_the_cli_selects_kinds_and_the_default_setting(capsys):
    def no_key(_p):
        raise AssertionError("key read")
    assert CP.main(["--setting", "default", "--seam", SEAM, "--kind", "legal_menu"], read_key=no_key) == 0
    out = capsys.readouterr().out
    assert "64 calls at setting 'default'" in out and "kinds legal_menu" in out and "no key read" in out
    with pytest.raises(SystemExit):
        CP.main(["--setting", "none", "--kind", "nonesuch"], read_key=no_key)


def test_no_cell_uses_default_and_the_x22_plan_does_not_grow():
    cfg = json.loads(PP.CONFIG.read_text())
    assert all(c.get("setting") != "default" for c in cfg["cells"].values())
    assert RP.X22_SETTINGS == ("none", "low", "medium")
    assert set(RP.plan(["cda.zi"])["settings"]) == {"none", "low", "medium"}
