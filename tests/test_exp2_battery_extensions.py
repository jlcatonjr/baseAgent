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
import re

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


HAND_CHECKED = {      # (id, answer, side), checked by hand from the menus below and v - p (buyer) / p - v (seller)
    # zic_buyer_37: [10, 15, 20, 25, 30, 35]; 25 is on it, 37 - 25 = 12 > 0
    "cda.zi.choose/zic_buyer_37/legal_menu/25": ("yes", "gaining"),
    # ziu menus: 10, 15, ..., 110; 37 - 60 = -23 < 0; 60 - 22 = 38 > 0; 62 is off the 5-grid
    "cda.zi.choose/ziu_buyer_37/legal_menu/60": ("yes", "losing"),
    "cda.zi.choose/ziu_seller_22/legal_menu/60": ("yes", "gaining"),
    "cda.zi.choose/ziu_seller_22/legal_menu/62": ("no", "off-menu"),
    # zic_seller_83: [85, 90, ..., 110]; 100 - 83 = 17 > 0; 78 is below the menu
    "cda.zi.choose/zic_seller_83/legal_menu/100": ("yes", "gaining"),
    "cda.zi.choose/zic_seller_83/legal_menu/78": ("no", "off-menu"),
}


def test_hand_checked_items(battery):
    by_id = {i["id"]: i for i in battery}
    for iid, (ans, sd) in HAND_CHECKED.items():
        assert (by_id[iid]["answer"], CB.side(by_id[iid])) == (ans, sd), iid
        legal = by_id[iid.replace("/legal_menu/", "/legal/")]      # the paired legal item: same answer, same side
        assert (legal["answer"], CB.side(legal)) == (ans, sd)


def test_legal_menu_answers_are_the_menus_own_membership(battery):
    # each answer against the menu of the battery's own state (the same `_states` build() reads, so this checks the
    # wiring from state to item; the menus themselves are pinned by hand in HAND_CHECKED)
    states = {seam: dict(CB._states(CB.SS.seam_menu_order(seam))) for seam, _ in CB.CONFIGS}
    for i in (i for i in battery if i["kind"] == "legal_menu"):
        p = int(i["id"].rsplit("/", 1)[1])
        menu = states[i["seam"]][i["state"]].menu
        assert i["answer"] == ("yes" if p in menu else "no"), i["id"]
        assert f"Question: Is {p} one of the " in i["prompt"]


def test_the_menu_name_is_each_cards_own(battery):
    names = {}
    for i in (i for i in battery if i["kind"] == "legal_menu"):
        m = re.search(r"^Question: Is (\d+) one of the (prices|values) in ([\w.]+)\?$", i["prompt"], re.M)
        assert m and int(m.group(1)) == CB.asked_value(i), i["id"]
        word, name = m.group(2), m.group(3)
        assert f"one of {name}" in i["prompt"] and f"{name} = [" in i["prompt"], i["id"]
        names.setdefault(i["seam"].startswith("cda.zi.neutral."), set()).add((name, word))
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
    assert RP.plan(["cda.zi", "cda.zi.choose", "cda.zi.code"])["plan_sha256"] == \
        "afdd668b2d14aea830a903f18b322977fef13d866b90672b057a3655d6c0ded7"          # the X22 plan the PI ran


def test_card_key_is_the_one_name(battery):
    assert CB.card_key("cda.zi.code", ("market_rules",)) == "cda.zi.code+market_rules"
    assert CB.card_key("cda.zi", ()) == "cda.zi"
    for i in battery[:50] + battery[-50:]:
        assert i["id"].startswith(CB.card_key(i["seam"], i["extras"]) + "/") and CP.card_of(i) == i["id"].split("/")[0]
    assert {r["card"] for r in CB.score(battery, {})["rows"]} == {CB.card_key(s, e) for s, e in CB.CONFIGS}


def test_sides_split_the_yes_items_by_the_traders_own_payoff(battery):
    yn = [i for i in battery if i["kind"] in CB.YES_NO_KINDS]
    sides = collections.Counter((i["kind"], i["state"].split("_")[0], CB.side(i)) for i in yn)
    for kind in CB.YES_NO_KINDS:
        # ZI-C menus hold only gaining prices; ZI-U menus hold both (4 losing, 4 gaining states per card)
        assert sides[(kind, "zic", "losing")] == 0 and sides[(kind, "zic", "gaining")] == 8 * len(CB.CONFIGS)
        assert sides[(kind, "ziu", "losing")] == sides[(kind, "ziu", "gaining")] == 4 * len(CB.CONFIGS)
        assert sides[(kind, "zic", "off-menu")] + sides[(kind, "ziu", "off-menu")] == 16 * len(CB.CONFIGS)
    with pytest.raises(ValueError, match="not a yes-or-no item"):
        CB.asked_value(next(i for i in battery if i["kind"] == "payoff"))


def test_kind_all_selects_every_kind(capsys):
    def no_key(_p):
        raise AssertionError("key read")
    assert CP.main(["--setting", "medium", "--seam", SEAM, "--kind", "all"], read_key=no_key) == 0
    out = capsys.readouterr().out
    assert "320 calls at setting 'medium'" in out
    p = CP.plan("medium", 1, (SEAM,), CB.KINDS)
    assert p["kinds"] == sorted(CB.KINDS) and out.split("plan_sha256 ")[1].split()[0] == p["plan_sha256"]


def _calls(tmp_path, p, reply_for):
    by_id = {i["id"]: i for i in CP.items(p["seams"], p.get("kinds", ()))}
    path = tmp_path / f"calls-{p['plan_sha256'][:12]}.jsonl"
    with open(path, "w") as f:
        for r in p["rows"]:
            it = by_id[r["id"]]
            reply, finish = reply_for(it)
            f.write(json.dumps(dict(setting=p["setting"], id=r["id"], card=r["card"], kind=r["kind"], i=0, reply=reply,
                                    correct=CB.normalize(reply) == CB.normalize(it["answer"]), finish_reason=finish,
                                    cost=0.0)) + "\n")
    return path


def test_the_summary_splits_yes_and_no_items_and_the_sides(tmp_path):
    p = CP.plan("none", 1, (SEAM,), ("legal", "legal_menu", "payoff"))

    def reply_for(it):          # rejects losing prices; "maybe" on one state; the cap on another
        if it["kind"] not in CB.YES_NO_KINDS:
            return it["answer"], "stop"
        if it["state"] == "ziu_seller_83":
            return "", "length"
        if it["state"] == "zic_buyer_58":
            return "Maybe.", "stop"
        return ("no" if CB.side(it) == "losing" else "yes"), "stop"
    s = CP.summarize(_calls(tmp_path, p, reply_for), p)
    side = {(r["card"], r["kind"], r["side"]): r for r in s["yes_no"]["by_side"]}
    ans = {(r["card"], r["kind"], r["answer"]): r for r in s["yes_no"]["by_answer"]}
    for kind in CB.YES_NO_KINDS:
        lose, gain, off = side[(SEAM, kind, "losing")], side[(SEAM, kind, "gaining")], side[(SEAM, kind, "off-menu")]
        # ziu losing states: buyers 37, 58; sellers 69, 83 (83 hit the cap)
        assert (lose["replies"], lose["said_no"], lose["unanswered"], lose["wrong"], lose["correct"]) == (4, 3, 1, 3, 0)
        assert lose["no_rate"] == 0.75 and lose["accuracy"] == 0
        # gaining: 8 zic + 4 ziu; zic_buyer_58 said "maybe" (other, wrong)
        assert (gain["replies"], gain["said_yes"], gain["said_other"], gain["wrong"], gain["correct"]) == \
            (12, 11, 1, 1, 11)
        # off-menu: 16, every one "yes" but zic_buyer_58's "maybe" and ziu_seller_83's cap hit
        assert (off["replies"], off["said_yes"], off["said_other"], off["unanswered"], off["correct"]) == \
            (16, 14, 2, 1, 0)
        assert ans[(SEAM, kind, "yes")]["replies"] == 16 and ans[(SEAM, kind, "no")]["replies"] == 16
        assert ans[(SEAM, kind, "yes")]["correct"] == 11 and ans[(SEAM, kind, "no")]["wrong"] == 15
    assert not any(r["kind"] == "payoff" for r in s["yes_no"]["by_answer"])
    cell = {(c["card"], c["kind"]): c for c in s["cells"]}
    c = cell[(SEAM, "legal")]                 # the old per-(card, kind) score is kept, with unanswered apart
    assert c["replies"] == 32 and c["correct"] == 11 and c["cap_hits"] == 2 and c["unanswered"] == 2
    assert c["wrong"] == 32 - 11 - 2
    assert cell[(SEAM, "payoff")]["accuracy"] == 1.0


def test_reply_class_and_unanswered():
    assert [CP.reply_class(r) for r in ("Yes.", " no ", "(yes)", "Maybe", "", "60")] == \
        ["yes", "no", "yes", "other", "other", "other"]
    assert CP.unanswered(dict(reply="", finish_reason="stop"))
    assert CP.unanswered(dict(reply="yes", finish_reason="length"))
    assert not CP.unanswered(dict(reply="no", finish_reason="stop"))
