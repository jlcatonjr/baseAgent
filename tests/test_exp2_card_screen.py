"""X9: the Experiment 2 card screen's runner (25 November 2026; not Experiment 1's reliability screen): no model calls,
no network, no spend.

* the dry run reads no key; the plan covers every registered cell at its own setting on a fixed, seeded panel disjoint
  from the run world, and its hash covers this module, its ceiling and the files that decide "usable";
* the key check: once `script.pins` is non-empty, a missing or mismatched pin refuses; before, the computed hashes are
  recorded and the plan says it is unfrozen;
* "usable" is the driver's: the decider's invalid-response and reasoning-breach checks (`_SealedClient._checked`, under
  the reasoning contract) and then `decide_via_seam`;
* through a fake transport: a breach in a `none` cell is recorded (not a stop); another provider stops; a rerun resumes;
  `--live` refuses without a terminal before any key is read; the approval is X9's own.
"""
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


RS = _load("card_screen")
DC = RS.DC


@pytest.fixture(scope="module")
def full():
    return RS.plan()


def _no_key(_p):
    raise AssertionError("key read")


# ---------------------------------------------------------------------------------------------- the plan
def test_the_dry_run_reads_no_key(capsys):
    assert RS.main([], read_key=_no_key) == 0
    out = capsys.readouterr().out
    assert "plan_sha256" in out and "no key read" in out and "pins_frozen False" in out


def test_the_plan_covers_every_cell_at_its_own_setting(full):
    cfg = RS.config()
    assert set(full["cells"]) == set(cfg["cells"])
    assert len(full["rows"]) == RS.PANEL_SIZE * len(cfg["cells"])
    for label, c in cfg["cells"].items():
        assert full["cells"][label]["setting"] == c["setting"]
        rows = [r for r in full["rows"] if r["cell"] == label]
        assert len(rows) == RS.PANEL_SIZE and {r["setting"] for r in rows} == {c["setting"]}
        assert {r["template_sha256"] for r in rows} == {full["template_pins"][label]["template_sha256"]}
    assert {c["contract"] for c in full["cells"].values()} == {"reasoning-off", "explicit-effort"}
    assert 0 < full["total_worst_case_usd"] <= RS.SCREEN_CAP_CEILING_USD
    assert full["panel_seed"] == RS.PANEL_SEED and full["pins_frozen"] is False
    assert RS.plan()["plan_sha256"] == full["plan_sha256"]                        # deterministic


def test_the_panel_is_off_the_run_world(full, monkeypatch):
    for seed in [RS.PANEL_SEED] + list(range(20)):                # the residue rule holds for any seed, not by luck
        monkeypatch.setattr(RS, "PANEL_SEED", seed)
        for strat, rows in RS.panel_states().items():
            assert len(rows) == RS.PANEL_SIZE and all(menu for *_x, menu in rows)
            for _sid, role, v, _menu in rows:
                assert v % 7 != (5 if role == "buyer" else 3)
    monkeypatch.undo()
    run = RS.CB.run_card_hashes()
    assert not {r["card_sha256"] for r in full["rows"]} & run


def test_a_panel_card_equal_to_a_run_card_refuses(full, monkeypatch):
    monkeypatch.setattr(RS.CB, "run_card_hashes", lambda: {full["rows"][5]["card_sha256"]})
    RS._cards.cache_clear()
    try:
        with pytest.raises(SystemExit, match="not disjoint"):
            RS.plan()
    finally:
        monkeypatch.undo()
        RS._cards.cache_clear()


def test_the_plan_hash_covers_the_gate_code_and_the_ceiling(full, monkeypatch):
    srcs = full["gate_sources"]
    assert {"card_screen.py", "comprehension_battery.py", "decide.py", "decider.py", "_paid_pilot.py",
            "config"} <= set(srcs)
    assert srcs["card_screen.py"] == hashlib.sha256((EXP2 / "card_screen.py").read_bytes()).hexdigest()
    assert srcs["decider.py"] == hashlib.sha256((ROOT / "baseagent/production/decider.py").read_bytes()).hexdigest()
    for name in srcs:
        monkeypatch.setattr(RS, "gate_sources", lambda name=name: dict(srcs, **{name: "0" * 64}))
        assert RS.plan()["plan_sha256"] != full["plan_sha256"]
    monkeypatch.undo()
    monkeypatch.setattr(RS, "SCREEN_CAP_CEILING_USD", 0.75)
    assert RS.plan()["plan_sha256"] != full["plan_sha256"]


def test_the_existing_runners_plans_are_unchanged():
    RP = _load("reasoning_pilot")
    assert RP.plan(["cda.zi", "cda.zi.choose", "cda.zi.code"])["plan_sha256"] == \
        "afdd668b2d14aea830a903f18b322977fef13d866b90672b057a3655d6c0ded7"


# ---------------------------------------------------------------------------------------------- the key check
_CONFIG = RS.config


def _cfg_with(pins):
    cfg = _CONFIG()
    cfg["script"] = dict(cfg["script"], pins=pins)
    return cfg


def test_frozen_pins_that_match_pass_and_are_recorded_as_frozen(full, monkeypatch):
    pins = {k: dict(v) for k, v in full["template_pins"].items()}
    monkeypatch.setattr(RS, "config", lambda: _cfg_with(pins))
    p = RS.plan()
    assert p["pins_frozen"] is True and p["template_pins"] == pins and p["plan_sha256"] != full["plan_sha256"]


@pytest.mark.parametrize("how", ["missing", "sha", "extras", "draws"])
def test_after_the_freeze_a_missing_or_mismatched_pin_refuses(full, monkeypatch, how):
    pins = {k: dict(v) for k, v in full["template_pins"].items()}
    if how == "missing":
        pins.pop("LU-R")
    elif how == "sha":
        pins["LU-R"]["template_sha256"] = "0" * 64
    elif how == "extras":
        pins["LU-R"]["extras"] = []
    else:
        pins["LU-R"]["draws"] = "live" if pins["LU-R"]["draws"] == "aligned" else "aligned"
    monkeypatch.setattr(RS, "config", lambda: _cfg_with(pins))
    with pytest.raises(SystemExit, match="REFUSED.*LU-R"):
        RS.plan()


# ---------------------------------------------------------------------------------------------- usable: the driver's
class _Gate:
    def __init__(self, on):
        self.on = on

    def reasoning_check(self):
        return self.on


class _Client(DC._SealedClient):
    def __init__(self):
        self.profile = {}


def _driver(card, text, meta, contract):
    """The driver's path for one reply: the decider's checks (`_SealedClient._checked` under `reasoning_scope`), then,
    for a reply that reaches the card, `decide_via_seam`."""
    with DC.reasoning_scope(_Gate(contract == "reasoning-off")):
        res = _Client()._checked(DC._Ok(text, meta))
    if not res.is_ok:
        return False, res.error.kind
    ch = RS.decide_via_seam(RS._Said(res.value), card)
    return ch.decided_by == "llm", ch.reason


def _meta(**over):
    m = dict(provider="OpenAI", model="openai/gpt-6-luna", reasoning_present=False, reasoning_tokens=0,
             finish_reason="stop", cost=1e-5)
    m.update(over)
    return m


def test_usable_matches_the_drivers_classification():
    label, _sid, card = RS.cards(RS.config())[0]
    legal = list(card.contract.values)
    texts = [str(legal[0]), f" {legal[-1]} ", f"{legal[0]}.", str(legal[0] + 1), "999", "", "the answer is 15",
             "abc", str(legal[0]) + "\n" + str(legal[-1])]
    metas = [_meta(), _meta(reasoning_present=True, reasoning_tokens=40), _meta(reasoning_tokens=3),
             _meta(usage_invalid=["cost"]), _meta(usage_invalid=["cost"], reasoning_present=True),
             {k: v for k, v in _meta().items() if k != "reasoning_present"}]
    seen = set()
    for contract in ("reasoning-off", "explicit-effort"):
        for t in texts:
            for m in metas:
                got = RS.classify(card, t, m, contract)
                assert (got["usable"], got["why"]) == _driver(card, t, m, contract), (contract, t, m)
                seen.add(got["why"])
    assert {"ok", "off_menu", DC.REASONING_BREACH, "invalid-usage"} <= seen and len(seen) >= 5


# ---------------------------------------------------------------------------------------------- the live path
def _transport(p, reasoning_cells=(), provider="OpenAI", fail_at=None, wrong_cells=(), cost=0.00002):
    """Answers each card with its first legal value ("zzz" for `wrong_cells`), with reasoning for `reasoning_cells`."""
    cs = RS.cells(RS.config())        # cells of one strategy and seam share card text: the setting tells them apart
    by_prompt = {(card.text, cs[label]["setting"]): (label, card) for label, _s, card in RS.cards(RS.config())}
    n = {"calls": 0}

    def t(url, body, headers, key, timeout):
        n["calls"] += 1
        if n["calls"] == fail_at:
            raise RuntimeError("curl exit 28: Operation timed out")
        req = json.loads(body)
        label, card = by_prompt[(req["messages"][-1]["content"], req["reasoning"]["effort"])]
        msg = dict(content="zzz" if label in wrong_cells else str(card.contract.values[0]))
        rt = 0
        if label in reasoning_cells:
            msg["reasoning"] = "Let me think about the surplus."
            rt = 25
        d = dict(id="gen-1", model="openai/gpt-6-luna", choices=[dict(message=msg, finish_reason="stop")],
                 usage=dict(prompt_tokens=900, completion_tokens=2 + rt,
                            completion_tokens_details=dict(reasoning_tokens=rt),
                            **({} if cost is None else dict(cost=cost))),
                 openrouter_metadata=dict(attempts=[dict(provider=provider, status=200)]))
        return 200, json.dumps(d).encode()
    return t


def _pinned(plan):
    return {k: dict(v) for k, v in plan["template_pins"].items()}


@pytest.fixture(scope="module")
def frozen(full):
    """The plan after the freeze: script.pins holds every cell's computed pin."""
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(RS, "config", lambda: _cfg_with(_pinned(full)))
        return RS.plan()


@pytest.fixture
def out(tmp_path, monkeypatch, full):
    monkeypatch.setattr(RS, "config", lambda: _cfg_with(_pinned(full)))   # the live path runs on frozen cards only
    monkeypatch.setattr(RS, "LEDGER", tmp_path / "ledger.jsonl")
    monkeypatch.setattr(RS, "OUT_DIR", tmp_path)
    return tmp_path


def _small(full, cells=("LC-0", "LU-0-M", "LC-N")):
    return dict(full, rows=[r for r in full["rows"] if r["cell"] in cells])


def test_a_breach_in_a_none_cell_is_recorded_not_a_stop(out, full, frozen):
    p = _small(frozen)
    s = RS.run_live(p, dict(spend_cap_usd=1), "sk-test-not-a-key",
                    transport=_transport(p, reasoning_cells=("LC-0", "LU-0-M"), wrong_cells=("LC-N",)))
    c = s["cells"]
    assert s["report_only"] is True and s["replies"] == len(p["rows"]) == 3 * RS.PANEL_SIZE
    assert c["LC-0"]["breaches"] == RS.PANEL_SIZE and c["LC-0"]["usable"] == 0
    assert c["LC-0"]["unusable_by_cause"] == {DC.REASONING_BREACH: RS.PANEL_SIZE}
    assert c["LU-0-M"]["breaches"] == 0 and c["LU-0-M"]["usable_rate"] == 1.0            # explicit-effort: no breach
    assert c["LU-0-M"]["reasoning_present"] == RS.PANEL_SIZE
    assert c["LC-N"]["usable"] == 0 and sum(c["LC-N"]["unusable_by_cause"].values()) == RS.PANEL_SIZE
    assert DC.REASONING_BREACH not in c["LC-N"]["unusable_by_cause"]
    rows = [json.loads(x) for x in (out / f"calls-{p['plan_sha256'][:12]}.jsonl").read_text().splitlines()]
    assert all(r["template_sha256"] == full["template_pins"][r["cell"]]["template_sha256"] for r in rows)
    assert {r["text_reason"] for r in rows if r["cell"] == "LC-0"} == {"ok"}             # the text itself was legal
    assert s["pins_frozen"] is True and "frozen ones" in s["validity"]
    led = [json.loads(x) for x in (out / "ledger.jsonl").read_text().splitlines()]
    assert [r["kind"] for r in led].count("reserve") == len(p["rows"]) == [r["kind"] for r in led].count("settle")


def test_another_provider_stops_the_screen(out, full, frozen):
    p = _small(frozen)
    with pytest.raises(SystemExit, match="STOP: served by"):
        RS.run_live(p, dict(spend_cap_usd=1), "sk-test-not-a-key", transport=_transport(p, provider="Azure"))
    assert not (out / f"calls-{p['plan_sha256'][:12]}.jsonl").read_text().strip()


def test_a_stop_is_recorded_and_a_rerun_resumes_without_repeating(out, full, frozen):
    p = _small(frozen)
    with pytest.raises(SystemExit, match="curl exit 28"):
        RS.run_live(p, dict(spend_cap_usd=1), "sk-test-not-a-key", transport=_transport(p, fail_at=7))
    t = _transport(p)
    s = RS.run_live(p, dict(spend_cap_usd=1), "sk-test-not-a-key", transport=t)
    calls = out / f"calls-{p['plan_sha256'][:12]}.jsonl"
    keys = [(r["cell"], r["state"]) for r in map(json.loads, calls.read_text().splitlines())]
    assert len(keys) == len(set(keys)) == len(p["rows"]) and s["failed_attempts"] == 1
    led = [json.loads(x) for x in (out / "ledger.jsonl").read_text().splitlines()]
    assert [r["kind"] for r in led].count("reserve") == len(p["rows"]) + 1      # 6 + the failed one + the rest
    s2 = RS.run_live(p, dict(spend_cap_usd=1), "sk-test-not-a-key", transport=_transport(p, fail_at=1))
    assert s2["replies"] == len(p["rows"])                                       # nothing left: no call made


def test_a_changed_card_refuses_before_any_call(out, full, frozen):
    p = _small(frozen)
    p["rows"] = [dict(p["rows"][0], prompt_sha256="0" * 64)] + p["rows"][1:]
    with pytest.raises(SystemExit, match="differs from the plan"):
        RS.run_live(p, dict(spend_cap_usd=1), "sk-test-not-a-key", transport=_transport(p, fail_at=1))


def test_live_refuses_without_a_terminal_before_reading_a_key():
    with pytest.raises(SystemExit, match="terminal"):
        RS.main(["--live"], isatty=False, read_key=_no_key)


def test_live_runs_the_approval_gate_before_reading_a_key(monkeypatch):
    seen = []

    def refuse(p):
        seen.append(p["plan_sha256"])
        raise RS.Refused("REFUSED: no approval file")
    monkeypatch.setattr(RS, "check_approval", refuse)
    with pytest.raises(SystemExit, match="no approval"):
        RS.main(["--live"], isatty=True, read_key=_no_key)
    assert len(seen) == 1


def _approval(p, **over):
    a = dict(item="X9", go=dict(by="operator", date="2026-11-25", channel="session"),
             d26=dict(by="PI", date="2026-11-25", channel="email"), spend_cap_usd=0.5,
             plan_sha256=p["plan_sha256"], security_row="2026-11-25T00:00:00Z")
    a.update(over)
    return json.dumps(a).encode()


def _git(approval_bytes, log):
    def show(ref):
        if ref.endswith("X9-screen.json"):
            return approval_bytes
        if ref.endswith("security-decisions.log.csv"):
            return log
        return None
    return show


def _log(p, item="X9", verdict="PASS"):
    return ("timestamp,requesting_agent,action_reviewed,verdict,conditions,conditions_verified\n"
            f'2026-11-25T00:00:00Z,security,"{item} Experiment 2 card screen, live, plan {p["plan_sha256"]}",'
            f"{verdict},none,yes\n").encode()


def test_the_approval_gate_is_x9s_own(tmp_path, frozen):
    full = frozen
    (tmp_path / RS.APPROVAL.parent).mkdir(parents=True)
    good = _approval(full)
    (tmp_path / RS.APPROVAL).write_bytes(good)
    assert RS.check_approval(full, git_show=_git(good, _log(full)), worktree_root=tmp_path)["item"] == "X9"
    for show, msg in ((_git(good, _log(full, item="X10")), "security"),
                      (_git(good, _log(full, verdict="HALT")), "HALT"),
                      (_git(b"{}", _log(full)), "origin/main")):
        with pytest.raises(SystemExit, match=msg):
            RS.check_approval(full, git_show=show, worktree_root=tmp_path)
    for over, msg in ((dict(item="X10"), "for 'X10'"), (dict(plan_sha256="0" * 64), "another plan"),
                      (dict(spend_cap_usd=RS.SCREEN_CAP_CEILING_USD + 0.01), "spend_cap")):
        b = _approval(full, **over)
        (tmp_path / RS.APPROVAL).write_bytes(b)
        with pytest.raises(SystemExit, match=msg):
            RS.check_approval(full, git_show=_git(b, _log(full)), worktree_root=tmp_path)


def test_the_cap_holds(out, full, frozen):
    p = _small(frozen)
    wc = [r["worst_case_usd"] for r in p["rows"]]
    cap = sum(wc[:3]) + wc[3] / 2                       # the first three calls fit; the fourth reservation does not
    with pytest.raises(SystemExit, match="cap"):
        RS.run_live(p, dict(spend_cap_usd=cap), "sk-test-not-a-key",
                    transport=_transport(p, cost=None))   # unreported: each settles at its reservation
    rows = (out / f"calls-{p['plan_sha256'][:12]}.jsonl").read_text().splitlines()
    assert len(rows) == 3


def test_a_plan_over_the_ceiling_aborts_untrimmed(monkeypatch):
    monkeypatch.setattr(RS, "SCREEN_CAP_CEILING_USD", 0.01)
    with pytest.raises(SystemExit, match="exceeds"):
        RS.main([], read_key=_no_key)


# ---------------------------------------------------------------------------------------------- live needs the freeze
def test_live_refuses_before_the_freeze_without_reading_a_key(full, monkeypatch):
    assert full["pins_frozen"] is False                       # dev/main today: script.pins is empty
    assert RS.main([], read_key=_no_key) == 0                 # the dry run stays allowed
    shown = []
    monkeypatch.setattr(RS.PP, "check_approval", lambda *a, **k: shown.append(1))
    with pytest.raises(SystemExit, match="frozen cards"):
        RS.main(["--live"], isatty=True, read_key=_no_key)
    with pytest.raises(SystemExit, match="frozen cards"):
        RS.check_approval(full)
    assert not shown                                          # refused before the approval is even read


def test_run_live_refuses_an_unfrozen_plan_or_changed_pins(out, full, frozen, monkeypatch):
    for p in (_small(full), dict(_small(frozen), pins_frozen=None)):
        with pytest.raises(SystemExit, match="frozen cards"):
            RS.run_live(p, dict(spend_cap_usd=1), "sk-test-not-a-key", transport=_transport(p, fail_at=1))
    other = _pinned(full)                                     # pins that still match, but not the plan's
    other["LC-0"]["draws"] = "live" if other["LC-0"]["draws"] == "aligned" else "aligned"
    p = _small(frozen)
    monkeypatch.setattr(RS, "template_pins", lambda cfg, cs: (other, True))
    with pytest.raises(SystemExit, match="not the plan's"):
        RS.run_live(p, dict(spend_cap_usd=1), "sk-test-not-a-key", transport=_transport(p, fail_at=1))
    monkeypatch.setattr(RS, "template_pins", lambda cfg, cs: (frozen["template_pins"], False))
    with pytest.raises(SystemExit, match="frozen cards"):
        RS.run_live(p, dict(spend_cap_usd=1), "sk-test-not-a-key", transport=_transport(p, fail_at=1))
