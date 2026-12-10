"""The comprehension battery's paid runner (X10; 20 November 2026): no model calls, no network, no spend.

* the dry run reads no key, needs an explicit setting (X18 is the PI's), and its plan hash moves with the setting,
  the number of replies and the seams, and with the gate's code (`gate_sources`);
* `--live` refuses without a terminal and without its own approval (item X10, not X22) before any key is read;
* through a fake transport: every call is reserved in the item's ledger, scored against the item's answer and summarised
  beside the uniform-guess baseline; a rerun resumes without repeating a call; a stop records its cause; the cap holds;
* the shared controls left the X22 runner's plan hash as it was (`afdd668b...`, the hash the PI ran).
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


CP = _load("comprehension_pilot")
RP = _load("reasoning_pilot")
SEAM = "cda.zi.choose"


@pytest.fixture(scope="module")
def small():
    return CP.plan("none", 1, (SEAM,))


def test_the_dry_run_reads_no_key_and_needs_a_setting(capsys):
    def no_key(_p):
        raise AssertionError("key read")
    with pytest.raises(SystemExit):
        CP.main([], read_key=no_key)                         # argparse: --setting is required
    assert CP.main(["--setting", "none", "--seam", SEAM], read_key=no_key) == 0
    out = capsys.readouterr().out
    assert "plan_sha256" in out and "no key read" in out


def test_the_plan_hash_moves_with_setting_n_and_seams(small):
    assert CP.plan("none", 1, (SEAM,))["plan_sha256"] == small["plan_sha256"]          # deterministic
    others = {CP.plan("low", 1, (SEAM,))["plan_sha256"], CP.plan("none", 2, (SEAM,))["plan_sha256"],
              CP.plan("none", 1, (SEAM, "cda.zi"))["plan_sha256"]}
    assert small["plan_sha256"] not in others and len(others) == 3
    assert {r["card"] for r in small["rows"]} == {SEAM, SEAM + "+market_rules"}
    with pytest.raises(SystemExit, match="no battery items"):
        CP.plan("none", 1, ("cda.zi.nonesuch",))
    with pytest.raises(SystemExit, match="--n"):
        CP.plan("none", 0, (SEAM,))


def test_the_plan_hash_covers_the_gate_code(small, monkeypatch):
    srcs = small["gate_sources"]
    assert set(srcs) == {"_paid_pilot.py", "k2_preflight.py", "snapshot", "_live_spend.py", "openrouter.py",
                         "_cause.py", "comprehension_pilot.py", "comprehension_battery.py", "spend.py", "config"}
    assert srcs["openrouter.py"] == hashlib.sha256((ROOT / "augment/backends/openrouter.py").read_bytes()).hexdigest()
    assert srcs["_live_spend.py"] == hashlib.sha256((ROOT / "experiments/harness/_live_spend.py").read_bytes()).hexdigest()
    assert srcs["comprehension_pilot.py"] == hashlib.sha256((EXP2 / "comprehension_pilot.py").read_bytes()).hexdigest()
    for name in srcs:                       # a change to any one of them names another plan
        monkeypatch.setattr(CP, "gate_sources", lambda name=name: dict(srcs, **{name: "0" * 64}))
        assert CP.plan("none", 1, (SEAM,))["plan_sha256"] != small["plan_sha256"]
    monkeypatch.undo()                      # and the shared controls' hashes are the runner's own
    monkeypatch.setattr(CP.PP, "gate_sources", lambda: {"_paid_pilot.py": "1" * 64})
    assert CP.gate_sources()["_paid_pilot.py"] == "1" * 64


@pytest.fixture(scope="module")
def full_plans():
    return {s: CP.plan(s) for s in ("none", "low", "medium")}


def test_the_full_battery_fits_the_ceiling_at_every_setting(full_plans):
    for p in full_plans.values():
        assert sum(r["calls"] for r in p["rows"]) == 1056 and 0 < p["total_worst_case_usd"] <= CP.CAP_USD
    assert len({p["plan_sha256"] for p in full_plans.values()}) == 3


def test_the_x22_plan_the_pi_ran_is_unchanged():
    assert RP.plan(["cda.zi", "cda.zi.choose", "cda.zi.code"])["plan_sha256"] == \
        "afdd668b2d14aea830a903f18b322977fef13d866b90672b057a3655d6c0ded7"


def test_live_refuses_without_a_terminal_before_reading_a_key():
    def no_key(_p):
        raise AssertionError("key read")
    with pytest.raises(SystemExit, match="terminal"):
        CP.main(["--setting", "none", "--seam", SEAM, "--live"], isatty=False, read_key=no_key)


def _approval(p, **over):
    a = dict(item="X10", go=dict(by="operator", date="2026-11-21", channel="session"),
             d26=dict(by="PI", date="2026-11-21", channel="email"), spend_cap_usd=1,
             plan_sha256=p["plan_sha256"], security_row="2026-11-21T00:00:00Z")
    a.update(over)
    return json.dumps(a).encode()


def _git(approval_bytes, log):
    def show(ref):
        if ref.endswith("X10-comprehension.json"):
            return approval_bytes
        if ref.endswith("security-decisions.log.csv"):
            return log
        return None
    return show


def _log(p, item="X10", verdict="PASS"):
    return ("timestamp,requesting_agent,action_reviewed,verdict,conditions,conditions_verified\n"
            f'2026-11-21T00:00:00Z,security,"{item} comprehension battery, live, plan {p["plan_sha256"]}",'
            f"{verdict},none,yes\n").encode()


def test_the_approval_gate_is_x10s_own(tmp_path, small):
    (tmp_path / CP.APPROVAL.parent).mkdir(parents=True)
    good = _approval(small)
    (tmp_path / CP.APPROVAL).write_bytes(good)
    assert CP.check_approval(small, git_show=_git(good, _log(small)), worktree_root=tmp_path)["item"] == "X10"
    for show, msg in ((_git(good, _log(small, item="X22")), "security"),            # an X22 row never opens X10
                      (_git(good, _log(small, verdict="HALT")), "HALT"),
                      (_git(b"{}", _log(small)), "origin/main")):
        with pytest.raises(SystemExit, match=msg):
            CP.check_approval(small, git_show=show, worktree_root=tmp_path)
    for over, msg in ((dict(item="X22"), "for 'X22'"), (dict(plan_sha256="0" * 64), "another plan"),
                      (dict(spend_cap_usd=6), "spend_cap")):
        b = _approval(small, **over)
        (tmp_path / CP.APPROVAL).write_bytes(b)
        with pytest.raises(SystemExit, match=msg):
            CP.check_approval(small, git_show=_git(b, _log(small)), worktree_root=tmp_path)


def _answering_transport(p, wrong=(), fail_at=None, provider="OpenAI", cost=0.00002):
    """Replies with each item's own answer (or a wrong one for the ids in `wrong`); the fail_at-th call raises."""
    answers = {it["prompt"]: (it["id"], it["answer"]) for it in CP.items(p["seams"])}
    n = {"calls": 0}

    def t(url, body, headers, key, timeout):
        n["calls"] += 1
        if n["calls"] == fail_at:
            raise RuntimeError("curl exit 28: Operation timed out after 60001 ms\x1b[2J")
        prompt = json.loads(body)["messages"][-1]["content"]
        iid, ans = answers[prompt]
        d = dict(id="gen-1", model="openai/gpt-6-luna",
                 choices=[dict(message=dict(content="zzz" if iid in wrong else ans), finish_reason="stop")],
                 usage=dict(prompt_tokens=900, completion_tokens=2, completion_tokens_details=dict(reasoning_tokens=0),
                            **({} if cost is None else dict(cost=cost))),
                 openrouter_metadata=dict(attempts=[dict(provider=provider, status=200)]))
        return 200, json.dumps(d).encode()
    return t


@pytest.fixture
def out(tmp_path, monkeypatch):
    monkeypatch.setattr(CP, "LEDGER", tmp_path / "ledger.jsonl")
    monkeypatch.setattr(CP, "OUT_DIR", tmp_path)
    return tmp_path


def test_a_live_run_is_reserved_scored_and_summarised(out, small):
    wrong = {r["id"] for r in small["rows"][:5]}
    s = CP.run_live(small, dict(spend_cap_usd=1), "sk-test-not-a-key", transport=_answering_transport(small, wrong))
    assert s["overall"]["replies"] == len(small["rows"]) == s["planned_calls"]
    assert s["overall"]["correct"] == len(small["rows"]) - 5
    assert all(0 < c["baseline"] < 1 for c in s["cells"]) and s["failed_attempts"] == 0
    led = [json.loads(x) for x in (out / "ledger.jsonl").read_text().splitlines()]
    assert [r["kind"] for r in led].count("reserve") == len(small["rows"]) == [r["kind"] for r in led].count("settle")
    assert "sk-test" not in "".join(f.read_text() for f in out.iterdir())


def test_a_stop_is_recorded_and_a_rerun_resumes_without_repeating(out, small):
    with pytest.raises(SystemExit) as stop:
        CP.run_live(small, dict(spend_cap_usd=1), "sk-test-not-a-key", transport=_answering_transport(small, fail_at=4))
    assert "curl exit 28" in str(stop.value) and "\x1b" not in str(stop.value)
    s = CP.run_live(small, dict(spend_cap_usd=1), "sk-test-not-a-key", transport=_answering_transport(small))
    calls = out / f"calls-{small['plan_sha256'][:12]}.jsonl"
    keys = [(r["id"], r["i"]) for r in map(json.loads, calls.read_text().splitlines())]
    assert len(keys) == len(set(keys)) == len(small["rows"])
    assert s["failed_attempts"] == 1 and "curl exit 28" in s["failures"][0]["cause"]


def test_another_provider_stops_the_run(out, small):
    with pytest.raises(SystemExit, match="STOP: served by"):
        CP.run_live(small, dict(spend_cap_usd=1), "sk-test-not-a-key",
                    transport=_answering_transport(small, provider="Azure"))


def test_the_cap_holds(out, small):
    wc = [r["worst_case_usd"] for r in small["rows"]]
    cap = sum(wc[:3]) + wc[3] / 2                       # the first three calls fit; the fourth reservation does not
    with pytest.raises(SystemExit, match="cap"):
        CP.run_live(small, dict(spend_cap_usd=cap), "sk-test-not-a-key",
                    transport=_answering_transport(small, cost=None))   # unreported: each settles at its reservation
    led = [json.loads(x) for x in (out / "ledger.jsonl").read_text().splitlines()]
    assert [r["kind"] for r in led].count("reserve") == 3


def test_the_ledgers_are_separate_per_item():
    assert CP.ledger_path().parts[-2] == "exp2-comprehension" and RP.ledger_path().parts[-2] == "exp2-reasoning-pilot"


def test_the_shared_controls_directly(tmp_path):
    PP = CP.PP
    a, b = PP.Budget(1.0, tmp_path / "a" / "ledger.jsonl"), PP.Budget(1.0, tmp_path / "b" / "ledger.jsonl")
    a.reserve(0.9, "x")
    b.reserve(0.9, "y")                                  # two ledgers never share a cap
    with pytest.raises(SystemExit, match="cap"):
        a.reserve(0.2, "z")
    calls = tmp_path / "calls-abc.jsonl"
    stop = PP.failed_attempt(b, "rid", 0.9, calls, dict(setting="none", id="q", i=0), RuntimeError("boom"), "k", 0.0)
    assert "at none/q/0: boom" in str(stop)
    assert PP.failures(calls, ("id", "cause")) == [dict(id="q", cause="boom")]
    with pytest.raises(PP.OR.BackendError, match="no reservation armed"):
        PP.armed(PP.Budget(1.0, tmp_path / "c.jsonl"), transport=lambda *a: (200, b"{}"))("u", b"", {}, "k", 1)
