"""Experiment 2's offline tools (prototypes, 19 November 2026): no model calls, no network, no spend.

* the draws probe: with the tool off, aligned and live draws give the same market path; only aligned carries the
  rule's value, which the placebo needs;
* the comprehension battery: an oracle scores 100%, a refusing model 0%; states are disjoint from the run world; the
  neutral cards' items carry no banned word; multiple-choice answers are balanced; period items only on rules cards;
* the index-misread counter labels its counts upper bounds;
* the reasoning pilot: its dry run reads no key and fits the cap; `--live` refuses without a terminal, without an
  approval on origin/main, with another plan's hash or without the @security row, all before the key is read; and a
  fake transport shows the ledger cap and the served-model check stop a run.
"""
import collections
import importlib.util
import json
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
EXP2 = ROOT / "experiments" / "exp2"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, EXP2 / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


PR = _load("probe_crn_divergence")
CB = _load("comprehension_battery")
IM = _load("index_misreads")
RP = _load("reasoning_pilot")
ST = PR.ST


# ---------------------------------------------------------------- the draws probe
@pytest.mark.parametrize("stub", ["truthful", "noisy_shade", "no_quote_20"])
def test_tool_free_paths_are_the_same_under_aligned_and_live_draws(stub):
    factory, tools = PR.STUBS[stub]
    a = PR.run(3, "ZI-C", "cda.zi.code", factory(3), tools, "aligned")
    b = PR.run(3, "ZI-C", "cda.zi.code", factory(3), tools, "live")
    assert a["events"] == b["events"] and a["eff"] == b["eff"]
    assert all(d[1] for d in a["decisions"] if d[0] == "llm") and not any(d[1] for d in b["decisions"])


def test_the_placebo_needs_aligned_draws():
    twin = PR.run(4, "ZI-C", "cda.zi.choose")
    al = PR.run(4, "ZI-C", "cda.zi.choose", ST.Placebo(), False, "aligned")
    lv = PR.run(4, "ZI-C", "cda.zi.choose", ST.Placebo(), False, "live")
    assert PR.pairing(al, twin)["first_reply_mismatch"] is None and al["eff"] == twin["eff"]
    assert all(d[0] == "none" for d in lv["decisions"])


def test_variance_factor_is_zero_for_identical_and_one_for_independent_series():
    xs = [0.1 * i for i in range(10)]
    assert PR.variance_factor(xs, xs)["f"] == 0
    assert abs(PR.variance_factor(xs, list(reversed(xs)))["f"] - 2.0) < 1e-12      # perfectly anti-paired


def test_probe_evidence_is_committed_and_states_no_spend():
    ev = json.loads((EXP2 / "evidence" / "probe_crn_divergence_2026-11-19.json").read_text())
    assert ev["offline"] is True and ev["model_calls"] == 0 and ev["spend_usd"] == 0 and len(ev["seeds"]) == 30
    tool_free = [c for c in ev["cells"] if not c["tools"] and c["stub"] != "placebo"]
    assert tool_free and all(c["paths_equal_across_modes"] for c in tool_free)


# ---------------------------------------------------------------- the comprehension battery
@pytest.fixture(scope="module")
def items():
    return CB.build()


def test_oracle_scores_100_and_a_refusing_model_0(items):
    oracle = {i["id"]: i["answer"] for i in items}
    assert CB.score(items, oracle)["overall"]["accuracy"] == 1.0
    assert CB.score(items, {i["id"]: "I cannot answer." for i in items})["overall"]["accuracy"] == 0.0
    s = CB.score(items, oracle)
    assert 0 < s["overall"]["baseline"] < 1


def test_battery_states_are_disjoint_from_the_run_world(items):
    assert not {i["card_sha256"] for i in items} & CB.run_card_hashes()
    assert not set(CB.BUYERS) & set(CB.RUN_VALUES) and not set(CB.SELLERS) & set(CB.RUN_COSTS)


def test_battery_covers_every_card_and_asks_only_what_each_card_states(items):
    by = collections.defaultdict(set)
    for i in items:
        by[(i["seam"], tuple(i["extras"]))].add(i["kind"])
    assert set(by) == {(s, tuple(e)) for s, e in CB.CONFIGS}
    for (seam, extras), kinds in by.items():
        assert ("turns" in kinds) == bool(extras) and ("early_end" in kinds) == bool(extras)
        assert ("reset" in kinds) == (seam != "cda.zi")


def test_neutral_items_use_no_banned_word(items):
    from baseagent.markets.script_seams import NEUTRAL_BANNED
    for i in items:
        if i["seam"].startswith("cda.zi.neutral."):
            low = i["prompt"].lower()
            assert not [b for b in NEUTRAL_BANNED if b.lower() in low], i["id"]


def test_answers_are_balanced(items):
    legal = collections.Counter(i["answer"] for i in items if i["kind"] == "legal")
    assert legal["yes"] == legal["no"]
    for kind in ("decides", "turns", "early_end"):
        c = collections.Counter(i["answer"] for i in items if i["kind"] == kind)
        assert set(c) == {"A", "B", "C"} and max(c.values()) - min(c.values()) <= 1, (kind, c)


def test_payoff_answers_are_the_codes():
    from baseagent.markets.zi_traders import ZITrader
    t = ZITrader(0, "seller", 46)
    t._settle(60)
    assert CB._payoff("seller", 46, 60) == t.surplus == 14 and CB._payoff("buyer", 37, 20) == 17


# ---------------------------------------------------------------- index misreads
def test_misread_table_counts_index_like_prices_and_labels_upper_bounds():
    menu = list(range(10, 111, 5))                                     # 21 entries: 10, 15 and 20 are valid indices
    recs = [dict(arm="a", model="m", role="buyer", menu=menu, value=v) for v in (10, 15, 25, 60, None)]
    recs += [dict(arm="a", model="m", role="seller", menu=[75, 80, 85], value=80)]
    rows = {r["role"]: r for r in IM.misread_table(recs)}
    assert rows["buyer"]["usable"] == 4 and rows["buyer"]["index_like"] == 2 and rows["buyer"]["bound"] == "upper"
    assert rows["seller"]["index_like"] == 0 and rows["seller"]["menus_with_index_prices"] == 0
    with pytest.raises(ValueError):
        IM.misread_table([dict(arm="a", model="m", role="buyer", menu=[10, 15], value=12)])


# ---------------------------------------------------------------- the reasoning pilot
def test_dry_run_reads_no_key_and_fits_the_cap(capsys):
    def no_key(_p):
        raise AssertionError("the dry run read a key")
    assert RP.main([], read_key=no_key) == 0
    out = capsys.readouterr().out
    assert "dry run: no key read, no call made" in out and "750 calls" in out
    p = RP.plan(["cda.zi"])
    assert p["total_worst_case_usd"] < RP.CAP_USD and len(p["rows"]) == 15
    assert {r["setting"] for r in p["rows"]} == {"none", "low", "medium"}


def test_a_plan_over_the_cap_aborts_rather_than_trimming(monkeypatch):
    monkeypatch.setattr(RP, "N_PER_CELL", 10_000)
    monkeypatch.setattr(RP, "plan", lambda seams, n=10_000, settings=tuple(RP.SETTINGS): {
        "rows": [dict(setting="low", calls=n, worst_case_usd=0.001)], "total_worst_case_usd": 10.0,
        "plan_sha256": "x"})
    with pytest.raises(SystemExit, match="exceeds"):
        RP.main([])


def test_live_refuses_without_a_terminal_before_reading_a_key():
    def no_key(_p):
        raise AssertionError("key read")
    with pytest.raises(SystemExit, match="terminal"):
        RP.main(["--live"], isatty=False, read_key=no_key)


def _approval(p, **over):
    a = dict(item="X22", go=dict(by="operator", date="2026-11-20", channel="session"),
             d26=dict(by="PI", date="2026-11-19", channel="email"), spend_cap_usd=5,
             plan_sha256=p["plan_sha256"], security_row="2026-11-20T00:00:00Z")
    a.update(over)
    return json.dumps(a).encode()


def _sec_log(ts="2026-11-20T00:00:00Z", verdict="PASS", action=None, verified="yes", extra=""):
    if action is None:
        action = "X22 reasoning pilot, live, plan " + RP.plan(["cda.zi"])["plan_sha256"]
    return (f'timestamp,requesting_agent,action_reviewed,verdict,conditions,conditions_verified\n'
            f'{ts},security,"{action}, with a comma",{verdict},none,{verified}\n{extra}').encode()


def _git(approval_bytes, log):
    def show(ref):
        if ref.endswith("X22-reasoning-pilot.json"):
            return approval_bytes
        if ref.endswith("security-decisions.log.csv"):
            return log
        return None
    return show


@pytest.fixture
def approval_dir(tmp_path):
    d = tmp_path / RP.APPROVAL.parent
    d.mkdir(parents=True)
    return tmp_path


def test_approval_gate(approval_dir):
    p = RP.plan(["cda.zi"])
    good = _approval(p)
    (approval_dir / RP.APPROVAL).write_bytes(good)
    assert RP.check_approval(p, git_show=_git(good, _sec_log()), worktree_root=approval_dir)["item"] == "X22"
    assert RP.check_approval(p, git_show=_git(good, _sec_log(verdict="CONDITIONAL PASS")),
                             worktree_root=approval_dir)["item"] == "X22"
    for bad_git, msg in ((_git(b"{}", _sec_log()), "origin/main"),
                         (_git(good, _sec_log(verdict="HALT")), "security"),
                         (_git(good, _sec_log(action="another item")), "security"),
                         (_git(good, _sec_log(action="X220 " + p["plan_sha256"])), "security"),
                         (_git(good, _sec_log(action="X22 without the plan hash")), "security"),
                         (_git(good, _sec_log(verdict="CONDITIONAL PASS", verified="pending")), "security"),
                         (_git(good, _sec_log(extra="2026-11-21T00:00:00Z,security,X22 stop,HALT,,\n")), "HALT"),
                         (_git(good, None), "security log")):
        with pytest.raises(SystemExit, match=msg):
            RP.check_approval(p, git_show=bad_git, worktree_root=approval_dir)
    for over, msg in ((dict(plan_sha256="0" * 64), "another plan"), (dict(spend_cap_usd=6), "spend_cap"),
                      (dict(item="X21"), "for 'X21'"), (dict(go=dict(by="operator")), "'go'")):
        b = _approval(p, **over)
        (approval_dir / RP.APPROVAL).write_bytes(b)
        with pytest.raises(SystemExit, match=msg):
            RP.check_approval(p, git_show=_git(b, _sec_log()), worktree_root=approval_dir)


def _fake_transport(provider="OpenAI", model="openai/gpt-6-luna", text="25", cost=0.00003):
    def t(url, body, headers, key, timeout):
        usage = dict(prompt_tokens=300, completion_tokens=2, completion_tokens_details=dict(reasoning_tokens=0))
        if cost is not None:                                   # unreported: the call settles at its reservation
            usage["cost"] = cost
        d = dict(id="gen-1", model=model, choices=[dict(message=dict(content=text), finish_reason="stop")],
                 usage=usage,
                 openrouter_metadata=dict(attempts=[dict(provider=provider, status=200)]))
        return 200, json.dumps(d).encode()
    return t


def _small_plan():
    p = RP.plan(["cda.zi"], n=2, settings=("none",))
    return p, dict(spend_cap_usd=5)


def test_live_run_records_calls_through_the_ledger(tmp_path, monkeypatch):
    monkeypatch.setattr(RP, "LEDGER", tmp_path / "ledger.jsonl")
    monkeypatch.setattr(RP, "OUT_DIR", tmp_path)
    p, a = _small_plan()
    s = RP.run_live(p, a, "sk-test-not-a-key", transport=_fake_transport())
    assert sum(c["calls"] for c in s["cells"]) == 10
    zic33 = next(c for c in s["cells"] if c["fixture"] == "zic_buyer_33")
    assert zic33["usable_rate"] == 1.0 and zic33["usable_values"] == {"25": 2}
    led = [json.loads(x) for x in (tmp_path / "ledger.jsonl").read_text().splitlines()]
    assert [r["kind"] for r in led].count("reserve") == 10 == [r["kind"] for r in led].count("settle")
    assert "sk-test" not in (tmp_path / "ledger.jsonl").read_text()


def test_live_run_stops_on_another_provider_or_model(tmp_path, monkeypatch):
    monkeypatch.setattr(RP, "LEDGER", tmp_path / "ledger.jsonl")
    monkeypatch.setattr(RP, "OUT_DIR", tmp_path)
    p, a = _small_plan()
    for t in (_fake_transport(provider="Azure"), _fake_transport(model="openai/gpt-6-sol")):
        with pytest.raises(SystemExit, match="STOP: served by"):
            RP.run_live(p, a, "sk-test-not-a-key", transport=t)


def test_the_ledger_cap_holds_across_runs(tmp_path, monkeypatch):
    monkeypatch.setattr(RP, "LEDGER", tmp_path / "ledger.jsonl")
    monkeypatch.setattr(RP, "OUT_DIR", tmp_path)
    p, _a = _small_plan()
    cap = max(r["worst_case_usd"] for r in p["rows"]) * 3.5    # room for three reservations, not four
    with pytest.raises(SystemExit, match="cap"):
        RP.run_live(p, dict(spend_cap_usd=cap), "sk-test-not-a-key", transport=_fake_transport(cost=None))
    settled = [json.loads(x) for x in (tmp_path / "ledger.jsonl").read_text().splitlines() if '"settle"' in x]
    assert len(settled) == 3
    with pytest.raises(SystemExit, match="cap"):                # a rerun does not reset the cap
        RP.run_live(p, dict(spend_cap_usd=cap), "sk-test-not-a-key", transport=_fake_transport(cost=None))
    assert len([x for x in (tmp_path / "ledger.jsonl").read_text().splitlines() if '"settle"' in x]) == 3


def test_the_fixed_ledger_is_shared_by_every_worktree():
    path = RP.ledger_path()
    assert path.parts[-3:] == ("tmp", "exp2-reasoning-pilot", "ledger.jsonl")
    assert (path.parents[2] / ".git").is_dir()                 # the main checkout, not this worktree


def test_a_stopped_run_resumes_without_repeating_a_call(tmp_path, monkeypatch):
    monkeypatch.setattr(RP, "LEDGER", tmp_path / "ledger.jsonl")
    monkeypatch.setattr(RP, "OUT_DIR", tmp_path)
    p, a = _small_plan()                                       # 5 cards x 2 calls, setting none
    good, n = _fake_transport(), {"calls": 0}

    def flaky(*args):                                          # the 4th attempt fails, as a degraded endpoint might
        n["calls"] += 1
        if n["calls"] == 4:
            raise OSError("connection reset")
        return good(*args)
    with pytest.raises(SystemExit, match="transport error"):
        RP.run_live(p, a, "sk-test-not-a-key", transport=flaky)
    calls = tmp_path / f"calls-{p['plan_sha256'][:12]}.jsonl"
    assert len(calls.read_text().splitlines()) == 3
    s = RP.run_live(p, a, "sk-test-not-a-key", transport=good)  # the same command again
    keys = [(r["setting"], r["seam"], r["fixture"], r["i"]) for r in map(json.loads, calls.read_text().splitlines())]
    assert len(keys) == 10 == len(set(keys)) and sum(c["calls"] for c in s["cells"]) == 10
    led = [json.loads(x) for x in (tmp_path / "ledger.jsonl").read_text().splitlines()]
    assert [r["kind"] for r in led].count("reserve") == 11      # 10 calls + the failed attempt, which stays reserved


def test_a_transport_stop_prints_and_records_its_scrubbed_cause(tmp_path, monkeypatch):
    monkeypatch.setattr(RP, "LEDGER", tmp_path / "ledger.jsonl")
    monkeypatch.setattr(RP, "OUT_DIR", tmp_path)
    p, a = _small_plan()
    good, n, key = _fake_transport(), {"calls": 0}, "sk-test-not-a-key"

    def slow(*args):                                           # the 2nd attempt times out, quoting the key
        n["calls"] += 1
        if n["calls"] == 2:
            raise RP.OR.BackendError(f"curl exit 28: Operation timed out after 60001 ms (key {key}, Bearer {key})")
        return good(*args)
    with pytest.raises(SystemExit) as stop:
        RP.run_live(p, a, key, transport=slow)
    msg = str(stop.value)
    assert "curl exit 28: Operation timed out" in msg and key not in msg
    calls = tmp_path / f"calls-{p['plan_sha256'][:12]}.jsonl"
    fails = RP.failures_path(calls)
    assert fails.name == f"failures-{p['plan_sha256'][:12]}.jsonl"
    rows = [json.loads(x) for x in fails.read_text().splitlines()]
    assert len(rows) == 1 and rows[0]["kind"] == "BackendError" and rows[0]["i"] == 1
    assert "curl exit 28" in rows[0]["cause"] and key not in fails.read_text()
    from augment import _cause
    assert len(rows[0]["cause"]) <= _cause.CAUSE_CHARS
    s = RP.run_live(p, a, key, transport=good)                 # the resume counts the failure in the summary
    assert s["failed_attempts"] == 1 and s["failures"][0]["cause"].startswith("curl exit 28")
    assert sum(c["calls"] for c in s["cells"]) == 10


def test_a_stop_line_carries_no_control_characters_and_a_bad_calls_name_is_refused(tmp_path, monkeypatch):
    monkeypatch.setattr(RP, "LEDGER", tmp_path / "ledger.jsonl")
    monkeypatch.setattr(RP, "OUT_DIR", tmp_path)
    p, a = _small_plan()

    def hostile(*args):
        raise RP.OR.BackendError("HTTP 500: line one\nline two \x1b[2J\u202eevil")
    with pytest.raises(SystemExit) as stop:
        RP.run_live(p, a, "sk-test-not-a-key", transport=hostile)
    msg = str(stop.value)
    assert "line one line two" in msg and not any(c in msg for c in ("\n", "\x1b", "\u202e"))
    with pytest.raises(ValueError, match="not a calls file"):
        RP.failures_path(tmp_path / "summary.jsonl")
