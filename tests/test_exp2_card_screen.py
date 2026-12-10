"""X9: the Experiment 2 card screen's runner (25 November 2026; not Experiment 1's reliability screen): no model calls,
no network, no spend.

* the dry run reads no key; the plan covers every registered cell at its own setting on a fixed, seeded panel (with
  the run world's smallest menus as edge states) disjoint from the run world, and its hash covers this module, the
  driver it mirrors, its ceiling and the files that decide "usable";
* the key check: once `script.pins` is non-empty, a missing or mismatched pin refuses; before, the computed hashes are
  recorded, the plan says it is unfrozen and `--live` refuses;
* "usable" is the driver's: the decider's invalid-response and reasoning-breach checks (`_SealedClient._checked`, under
  the reasoning contract) stop a reply before the card; then `decide_via_seam`;
* the driver itself (in a child process): its cell rules match the screen's, a real run card is in the screen's run-card
  set, and its request body for a card is the screen's, byte for byte;
* through a fake transport: a breach in a `none` cell is recorded (not a stop) and reported apart, with the X26
  evidence; another provider stops; a rerun resumes; `--live` refuses without a terminal before any key is read; the
  approval is X9's own.

Tests run on an unfrozen copy of the configuration (`script.pins` emptied) unless they freeze it themselves, so they
hold before and after the battery freeze.
"""
import hashlib
import importlib.util
import json
import pathlib
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
EXP2 = ROOT / "experiments" / "exp2"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, EXP2 / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


CS = _load("card_screen")
DC = CS.DC
_CONFIG = CS.config


def _cfg_with(pins):
    cfg = _CONFIG()
    cfg["script"] = dict(cfg["script"], pins=pins)
    return cfg


@pytest.fixture(autouse=True)
def unfrozen(monkeypatch):
    """Every test sees the configuration with `script.pins` empty unless it freezes it itself."""
    monkeypatch.setattr(CS, "config", lambda: _cfg_with({}))


@pytest.fixture(scope="module")
def full():
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(CS, "config", lambda: _cfg_with({}))
        return CS.plan()


def _pinned(plan):
    return {k: dict(v) for k, v in plan["template_pins"].items()}


@pytest.fixture(scope="module")
def frozen(full):
    """The plan after the freeze: script.pins holds every cell's computed pin."""
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(CS, "config", lambda: _cfg_with(_pinned(full)))
        return CS.plan()


def _no_key(_p):
    raise AssertionError("key read")


# ---------------------------------------------------------------------------------------------- the plan
def test_the_dry_run_reads_no_key(capsys):
    assert CS.main([], read_key=_no_key) == 0
    out = capsys.readouterr().out
    assert "plan_sha256" in out and "no key read" in out and "pins_frozen False" in out


def test_the_plan_covers_every_cell_at_its_own_setting(full):
    cfg = CS.config()
    assert set(full["cells"]) == set(cfg["cells"])
    assert len(full["rows"]) == CS.PANEL_SIZE * len(cfg["cells"])
    for label, c in cfg["cells"].items():
        assert full["cells"][label]["setting"] == c["setting"]
        rows = [r for r in full["rows"] if r["cell"] == label]
        assert len(rows) == CS.PANEL_SIZE and {r["setting"] for r in rows} == {c["setting"]}
        assert {r["template_sha256"] for r in rows} == {full["template_pins"][label]["template_sha256"]}
    assert {c["contract"] for c in full["cells"].values()} == {"reasoning-off", "explicit-effort"}
    assert 0 < full["total_worst_case_usd"] <= CS.SCREEN_CAP_CEILING_USD
    assert full["panel_seed"] == CS.PANEL_SEED != CS.RUN_SEED and full["pins_frozen"] is False
    assert full["twins"]["LC-0-M"] == ["LC-0"] and full["twins"]["LC-N"] == [] and full["call_path"] == CS.CALL_PATH
    assert CS.plan()["plan_sha256"] == full["plan_sha256"]                        # deterministic


def test_the_panel_is_off_the_run_world_and_covers_its_smallest_menus(full, monkeypatch):
    cfg = CS.config()
    w = cfg["worlds"]["symmetric"]
    for seed in [CS.PANEL_SEED] + list(range(20)):                # the residue rule holds for any seed, not by luck
        monkeypatch.setattr(CS, "PANEL_SEED", seed)
        for strat, rows in CS.panel_states(cfg).items():
            assert len(rows) == CS.PANEL_SIZE and all(menu for *_x, menu in rows)
            for _sid, role, v, _menu in rows:
                assert v % 7 != (5 if role == "buyer" else 3)
                assert v not in (w["values"] if role == "buyer" else w["costs"])
    monkeypatch.undo()
    zic = {sid: menu for sid, _r, _v, menu in CS.panel_states(cfg)["ZI-C"]}
    run_min = sorted({len(CS._menu(cfg, "ZI-C", "buyer", v, w["c_min"], w["v_max"])) for v in w["values"]}
                     | {len(CS._menu(cfg, "ZI-C", "seller", c, w["c_min"], w["v_max"])) for c in w["costs"]})[:2]
    assert zic["zic_buyer_13"] == [10] and zic["zic_buyer_17"] == [10, 15]
    assert zic["zic_seller_103"] == [105, 110] and zic["zic_seller_107"] == [110]
    assert sorted({len(m) for m in zic.values()})[:2] == run_min == [1, 2]
    assert not {r["card_sha256"] for r in full["rows"]} & CS.run_card_hashes(cfg)


@pytest.mark.parametrize("run", ["clash", "empty"])
def test_the_disjointness_check_refuses_a_clash_and_never_passes_vacuously(full, monkeypatch, run):
    hit = {full["rows"][5]["card_sha256"]} if run == "clash" else set()
    monkeypatch.setattr(CS, "run_card_hashes", lambda cfg: hit)
    CS._cards.cache_clear()
    try:
        with pytest.raises(SystemExit, match="not disjoint" if run == "clash" else "vacuously"):
            CS.plan()
    finally:
        monkeypatch.undo()
        CS._cards.cache_clear()


def test_the_plan_hash_covers_the_gate_code_and_the_ceiling(full, monkeypatch):
    srcs = full["gate_sources"]
    assert {"card_screen.py", "ac_sim_exp2.py", "decide.py", "decider.py", "_paid_pilot.py", "config"} <= set(srcs)
    assert srcs["card_screen.py"] == hashlib.sha256((EXP2 / "card_screen.py").read_bytes()).hexdigest()
    assert srcs["ac_sim_exp2.py"] == hashlib.sha256(CS.DRIVER.read_bytes()).hexdigest()
    assert srcs["decider.py"] == hashlib.sha256((ROOT / "baseagent/production/decider.py").read_bytes()).hexdigest()
    for name in srcs:
        monkeypatch.setattr(CS, "gate_sources", lambda name=name: dict(srcs, **{name: "0" * 64}))
        assert CS.plan()["plan_sha256"] != full["plan_sha256"]
    monkeypatch.undo()
    monkeypatch.setattr(CS, "config", lambda: _cfg_with({}))
    monkeypatch.setattr(CS, "SCREEN_CAP_CEILING_USD", 0.75)
    p = CS.plan()
    assert p["cap_ceiling_usd"] == 0.75 and p["plan_sha256"] != full["plan_sha256"]


# ---------------------------------------------------------------------------------------------- the driver (child)
@pytest.fixture(scope="module")
def driver():
    r = subprocess.run([sys.executable, str(ROOT / "tests/exp2_card_screen_child.py"), str(ROOT)], capture_output=True,
                       text=True, timeout=600)
    assert r.returncode == 0, r.stderr[-2000:]
    return json.loads(r.stdout.strip().splitlines()[-1])


def test_the_screens_cell_rules_match_the_drivers(driver, full):
    cfg = _CONFIG()
    for label, d in driver["cells"].items():
        c = full["cells"][label]
        o = CS.options(cfg, c)
        assert d["setting"] == c["setting"] and d["under_contract"] == (c["contract"] == "reasoning-off")
        assert [d["tools"], d["extras"], d["draws"]] == [o["tools"], o["extras"], o["draws"]]
        assert d["template_sha256"] == full["template_pins"][label]["template_sha256"]
    assert set(driver["cells"]) == set(full["cells"])


def test_a_real_run_card_is_in_the_screens_run_card_set(driver):
    run = CS.run_card_hashes(_CONFIG())
    for label, hashes in driver["run_cards"].items():
        assert hashes and set(hashes) <= run, label


def test_the_request_body_is_the_drivers_byte_for_byte(driver):
    for setting, body in driver["bodies"].items():
        be = CS.OR.ChatBackend.from_profile(CS.PP.profile_for(setting), transport=CS.PP.refusing_transport)
        assert json.dumps(be._request(driver["text"])) == body, setting


# ---------------------------------------------------------------------------------------------- the key check
def test_frozen_pins_that_match_pass_and_are_recorded_as_frozen(full, frozen):
    assert frozen["pins_frozen"] is True and frozen["template_pins"] == _pinned(full)
    assert frozen["plan_sha256"] != full["plan_sha256"]


@pytest.mark.parametrize("how", ["missing", "sha", "extras", "draws"])
def test_after_the_freeze_a_missing_or_mismatched_pin_refuses(full, monkeypatch, how):
    pins = _pinned(full)
    if how == "missing":
        pins.pop("LU-R")
    elif how == "sha":
        pins["LU-R"]["template_sha256"] = "0" * 64
    elif how == "extras":
        pins["LU-R"]["extras"] = []
    else:
        pins["LU-R"]["draws"] = "live" if pins["LU-R"]["draws"] == "aligned" else "aligned"
    monkeypatch.setattr(CS, "config", lambda: _cfg_with(pins))
    with pytest.raises(SystemExit, match="REFUSED.*LU-R"):
        CS.plan()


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
    for a reply that reaches the card, `decide_via_seam`. Returns (reached the card, usable or None, why)."""
    with DC.reasoning_scope(_Gate(contract == "reasoning-off")):
        res = _Client()._checked(DC._Ok(text, meta))
    if not res.is_ok:
        return False, None, res.error.kind
    ch = CS.decide_via_seam(CS._Said(res.value), card)
    return True, ch.decided_by == "llm", ch.reason


def _meta(**over):
    m = dict(provider="OpenAI", model="openai/gpt-6-luna", reasoning_present=False, reasoning_tokens=0,
             finish_reason="stop", cost=1e-5)
    m.update(over)
    return m


def test_usable_matches_the_drivers_classification():
    label, _sid, card = CS.cards(CS.config())[0]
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
                got = CS.classify(card, t, m, contract)
                assert (got["reached_card"], got["usable"], got["why"]) == _driver(card, t, m, contract), \
                    (contract, t, m)
                seen.add(got["why"])
    assert {"ok", "off_menu", DC.REASONING_BREACH, "invalid-usage"} <= seen and len(seen) >= 5


def test_a_reply_that_is_not_a_string_is_empty_as_the_decider_makes_it():
    assert CS.reply_text(None) == "" and CS.reply_text(42) == "" and CS.reply_text("15") == "15"
    _l, _s, card = CS.cards(CS.config())[0]
    assert CS.classify(card, CS.reply_text(None), _meta(), "explicit-effort")["why"] == "empty"


def test_invalid_and_breached_replies_are_reported_apart_from_the_rate(full):
    rows = ([dict(cell="LC-0", why="ok", reached_card=True, usable=True, text_reason="ok")] * 6
            + [dict(cell="LC-0", why="off_menu", reached_card=True, usable=False, text_reason="off_menu")] * 2
            + [dict(cell="LC-0", why=DC.REASONING_BREACH, reached_card=False, usable=None, text_reason="ok",
                    breach="reasoning_present is True")] * 3
            + [dict(cell="LC-0", why="invalid-usage", reached_card=False, usable=None, text_reason="ok")] * 4)
    a = CS._cell_summary(full, "LC-0", 15, rows)
    assert a["reached_card"] == 8 and a["usable"] == 6 and a["usable_rate"] == 6 / 8
    assert a["usable_ci95"] == CS.cp_interval(6, 8) and a["unusable_by_cause"] == {"off_menu": 2}
    assert a["breached"] == 3 and a["invalid_usage"] == 4
    assert a["usable_if_breach_ignored"] == dict(count=9, of=11, rate=9 / 11, ci95=CS.cp_interval(9, 11))
    assert a["x26"]["calls_under_contract"] == 15 and a["x26"]["breach_by_reason"] == {"reasoning_present is True": 3}


def test_clopper_pearson():
    assert CS.cp_interval(0, 0) is None
    lo, hi = CS.cp_interval(18, 20)
    assert abs(lo - 0.683017) < 1e-5 and abs(hi - 0.987651) < 1e-5
    assert CS.cp_interval(0, 20) == [0.0, pytest.approx(0.168433, abs=1e-5)]
    assert CS.cp_interval(20, 20) == [pytest.approx(0.831567, abs=1e-5), 1.0]
    assert abs(CS.cp_upper(0, 20, 0.05) - (1 - 0.05 ** (1 / 20))) < 1e-8


# ---------------------------------------------------------------------------------------------- the live path
def _transport(p, reasoning_cells=(), provider="OpenAI", fail_at=None, wrong_cells=(), cost=0.00002):
    """Answers each card with its first legal value ("zzz" for `wrong_cells`), with reasoning for `reasoning_cells`."""
    # Only the plan's cells: twins share card text (the setting tells them apart), and a base and a reversed seam show
    # the same card for a one-price menu.
    cs = CS.cells(CS.config())
    mine = {r["cell"] for r in p["rows"]}
    by_prompt = {(card.text, cs[label]["setting"]): (label, card) for label, _s, card in CS.cards(CS.config())
                 if label in mine}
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


@pytest.fixture
def out(tmp_path, monkeypatch, full):
    monkeypatch.setattr(CS, "config", lambda: _cfg_with(_pinned(full)))   # the live path runs on frozen cards only
    monkeypatch.setattr(CS, "LEDGER", tmp_path / "ledger.jsonl")
    monkeypatch.setattr(CS, "OUT_DIR", tmp_path)
    return tmp_path


def _small(plan, cells=("LC-0", "LU-0-M", "LC-N")):
    return dict(plan, rows=[r for r in plan["rows"] if r["cell"] in cells])


def test_a_breach_in_a_none_cell_is_recorded_apart_not_a_stop(out, full, frozen):
    p = _small(frozen)
    s = CS.run_live(p, dict(spend_cap_usd=1), "sk-test-not-a-key",
                    transport=_transport(p, reasoning_cells=("LC-0", "LU-0-M"), wrong_cells=("LC-N",)))
    c, n = s["cells"], CS.PANEL_SIZE
    assert s["report_only"] is True and s["replies"] == len(p["rows"]) == 3 * n
    lc0 = c["LC-0"]                                    # every reply breached: none reached the card
    assert lc0["breached"] == n and lc0["reached_card"] == 0 and lc0["usable"] == 0 and lc0["usable_rate"] is None
    assert lc0["unusable_by_cause"] == {} and lc0["invalid_usage"] == 0 and lc0["usable_ci95"] is None
    assert lc0["usable_if_breach_ignored"] == dict(count=n, of=n, rate=1.0, ci95=CS.cp_interval(n, n))
    x26 = lc0["x26"]
    assert x26["source"] == "X9 screen" and x26["calls_under_contract"] == n and x26["breaches"] == n
    assert sum(x26["breach_by_reason"].values()) == n and x26["breach_rate_upper95_one_sided"] == 1.0
    m = c["LU-0-M"]                                    # explicit-effort: reasoning is no breach, and no X26 block
    assert m["breached"] == 0 and m["usable_rate"] == 1.0 and m["reasoning_present"] == n and "x26" not in m
    assert m["usable_ci95"] == CS.cp_interval(n, n) and m["twin_of"] == ["LU-0"]
    lcn = c["LC-N"]
    assert lcn["reached_card"] == n and lcn["usable"] == 0 and sum(lcn["unusable_by_cause"].values()) == n
    assert lcn["x26"]["breaches"] == 0
    assert lcn["x26"]["breach_rate_upper95_one_sided"] == pytest.approx(0.139108, abs=1e-5)
    assert s["scope"] == CS.SCOPE and s["twins_note"] == CS.TWINS_NOTE and s["call_path"] == CS.CALL_PATH
    assert sum(len(g["cells"]) for g in s["by_template_and_setting"].values()) == 3
    assert all("|" in k for k in s["by_template_and_setting"])
    rows = [json.loads(x) for x in (out / f"calls-{p['plan_sha256'][:12]}.jsonl").read_text().splitlines()]
    assert {r["source"] for r in rows} == {"X9 screen"}
    assert all(r["template_sha256"] == full["template_pins"][r["cell"]]["template_sha256"] for r in rows)
    assert {r["text_reason"] for r in rows if r["cell"] == "LC-0"} == {"ok"}             # the text itself was legal
    assert {r["usable"] for r in rows if r["cell"] == "LC-0"} == {None}
    assert s["pins_frozen"] is True and "frozen ones" in s["validity"]
    assert "reply" not in json.dumps(s["cells"])                    # per-call values stay in the calls file
    led = [json.loads(x) for x in (out / "ledger.jsonl").read_text().splitlines()]
    assert [r["kind"] for r in led].count("reserve") == len(p["rows"]) == [r["kind"] for r in led].count("settle")


def test_another_provider_stops_the_screen(out, frozen):
    p = _small(frozen)
    with pytest.raises(SystemExit, match="STOP: served by"):
        CS.run_live(p, dict(spend_cap_usd=1), "sk-test-not-a-key", transport=_transport(p, provider="Azure"))
    assert not (out / f"calls-{p['plan_sha256'][:12]}.jsonl").read_text().strip()


def test_a_stop_is_recorded_and_a_rerun_resumes_without_repeating(out, frozen):
    p = _small(frozen)
    with pytest.raises(SystemExit, match="curl exit 28"):
        CS.run_live(p, dict(spend_cap_usd=1), "sk-test-not-a-key", transport=_transport(p, fail_at=7))
    s = CS.run_live(p, dict(spend_cap_usd=1), "sk-test-not-a-key", transport=_transport(p))
    calls = out / f"calls-{p['plan_sha256'][:12]}.jsonl"
    keys = [(r["cell"], r["state"]) for r in map(json.loads, calls.read_text().splitlines())]
    assert len(keys) == len(set(keys)) == len(p["rows"]) and s["failed_attempts"] == 1
    assert sum(s["failures_by_kind"].values()) == 1 and "cause" not in json.dumps(s["failures_by_kind"])
    led = [json.loads(x) for x in (out / "ledger.jsonl").read_text().splitlines()]
    assert [r["kind"] for r in led].count("reserve") == len(p["rows"]) + 1      # 6 + the failed one + the rest
    s2 = CS.run_live(p, dict(spend_cap_usd=1), "sk-test-not-a-key", transport=_transport(p, fail_at=1))
    assert s2["replies"] == len(p["rows"])                                       # nothing left: no call made


def test_a_changed_card_refuses_before_any_call(out, frozen):
    p = _small(frozen)
    p["rows"] = [dict(p["rows"][0], prompt_sha256="0" * 64)] + p["rows"][1:]
    with pytest.raises(SystemExit, match="differs from the plan"):
        CS.run_live(p, dict(spend_cap_usd=1), "sk-test-not-a-key", transport=_transport(p, fail_at=1))


def test_live_refuses_without_a_terminal_before_reading_a_key():
    with pytest.raises(SystemExit, match="terminal"):
        CS.main(["--live"], isatty=False, read_key=_no_key)


def test_live_runs_the_approval_gate_before_reading_a_key(monkeypatch):
    seen = []

    def refuse(p):
        seen.append(p["plan_sha256"])
        raise CS.Refused("REFUSED: no approval file")
    monkeypatch.setattr(CS, "check_approval", refuse)
    with pytest.raises(SystemExit, match="no approval"):
        CS.main(["--live"], isatty=True, read_key=_no_key)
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
    p = frozen
    (tmp_path / CS.APPROVAL.parent).mkdir(parents=True)
    good = _approval(p)
    (tmp_path / CS.APPROVAL).write_bytes(good)
    assert CS.check_approval(p, git_show=_git(good, _log(p)), worktree_root=tmp_path)["item"] == "X9"
    for show, msg in ((_git(good, _log(p, item="X10")), "security"),
                      (_git(good, _log(p, verdict="HALT")), "HALT"),
                      (_git(b"{}", _log(p)), "origin/main")):
        with pytest.raises(SystemExit, match=msg):
            CS.check_approval(p, git_show=show, worktree_root=tmp_path)
    for over, msg in ((dict(item="X10"), "for 'X10'"), (dict(plan_sha256="0" * 64), "another plan"),
                      (dict(spend_cap_usd=CS.SCREEN_CAP_CEILING_USD + 0.01), "spend_cap")):
        b = _approval(p, **over)
        (tmp_path / CS.APPROVAL).write_bytes(b)
        with pytest.raises(SystemExit, match=msg):
            CS.check_approval(p, git_show=_git(b, _log(p)), worktree_root=tmp_path)


def test_the_cap_holds(out, frozen):
    p = _small(frozen)
    wc = [r["worst_case_usd"] for r in p["rows"]]
    cap = sum(wc[:3]) + wc[3] / 2                       # the first three calls fit; the fourth reservation does not
    with pytest.raises(SystemExit, match="cap"):
        CS.run_live(p, dict(spend_cap_usd=cap), "sk-test-not-a-key",
                    transport=_transport(p, cost=None))   # unreported: each settles at its reservation
    rows = (out / f"calls-{p['plan_sha256'][:12]}.jsonl").read_text().splitlines()
    assert len(rows) == 3


def test_a_plan_over_the_ceiling_aborts_untrimmed(monkeypatch):
    monkeypatch.setattr(CS, "SCREEN_CAP_CEILING_USD", 0.01)
    with pytest.raises(SystemExit, match="exceeds"):
        CS.main([], read_key=_no_key)


# ---------------------------------------------------------------------------------------------- live needs the freeze
def test_live_refuses_before_the_freeze_without_reading_a_key(full, monkeypatch):
    assert full["pins_frozen"] is False                       # an unfrozen configuration
    assert CS.main([], read_key=_no_key) == 0                 # the dry run stays allowed
    shown = []
    monkeypatch.setattr(CS.PP, "check_approval", lambda *a, **k: shown.append(1))
    with pytest.raises(SystemExit, match="frozen cards"):
        CS.main(["--live"], isatty=True, read_key=_no_key)
    with pytest.raises(SystemExit, match="frozen cards"):
        CS.check_approval(full)
    assert not shown                                          # refused before the approval is even read


def test_run_live_refuses_an_unfrozen_plan_or_changed_pins(out, full, frozen, monkeypatch):
    for p in (_small(full), dict(_small(frozen), pins_frozen=None)):
        with pytest.raises(SystemExit, match="frozen cards"):
            CS.run_live(p, dict(spend_cap_usd=1), "sk-test-not-a-key", transport=_transport(p, fail_at=1))
    other = _pinned(full)                                     # pins that still match, but not the plan's
    other["LC-0"]["draws"] = "live" if other["LC-0"]["draws"] == "aligned" else "aligned"
    p = _small(frozen)
    monkeypatch.setattr(CS, "template_pins", lambda cfg, cs: (other, True))
    with pytest.raises(SystemExit, match="not the plan's"):
        CS.run_live(p, dict(spend_cap_usd=1), "sk-test-not-a-key", transport=_transport(p, fail_at=1))
    monkeypatch.setattr(CS, "template_pins", lambda cfg, cs: (frozen["template_pins"], False))
    with pytest.raises(SystemExit, match="frozen cards"):
        CS.run_live(p, dict(spend_cap_usd=1), "sk-test-not-a-key", transport=_transport(p, fail_at=1))
