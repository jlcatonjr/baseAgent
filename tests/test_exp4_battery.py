"""Experiment 4 harness (pre-registration §2.7, PI rulings 1-8): offline tests of the agentteams CDA battery.

No test makes a network call or reads OPENROUTER_API_KEY: every live-mode test fails closed in `check_live`, which runs
before the key is read."""
from __future__ import annotations

import importlib.util
import json
import pathlib

import pytest

from augment.backends import openrouter as OR
from augment.backends.agentteams_runner import AgentTeamsRunnerBackend, _load_canonical_team
from augment.sealed import ScriptedBackend
from baseagent.markets.cda import CDAMarketModel
from baseagent.markets.zi_traders import LLMTrader

ROOT = pathlib.Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("exp4_battery", ROOT / "scripts" / "run_agentteams_cda_battery.py")
B = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(B)

SHA = "0" * 64


def _run(tmp: pathlib.Path, *extra: str) -> list[dict]:
    rc = B.main(["--mode", "offline", "--out-dir", str(tmp), *extra])
    assert rc == 0
    return [json.loads(x) for x in (tmp / "runs.jsonl").read_text().splitlines() if x.strip()]


# ------------------------------------------------------------------------------------------- composition (ruling 1)
def test_named_llm_trader_set_selects_exactly_those_ids():
    m = CDAMarketModel(institution="kevin_cda", seed=3, llm_agents=frozenset({0}), backend=ScriptedBackend(["50"]))
    kinds = [isinstance(a, LLMTrader) for a in m.agents]
    assert kinds[0] and not any(kinds[1:])
    assert m.metadata()["llm_agents"] == [0]
    assert CDAMarketModel(institution="kevin_cda", llm_agents={2, 5}, backend=ScriptedBackend(["5"])).metadata()[
        "llm_agents"] == [2, 5]


def test_named_set_draws_nothing_from_the_model_stream():
    plain = CDAMarketModel(institution="kevin_cda", seed=11)
    named = CDAMarketModel(institution="kevin_cda", seed=11, llm_agents=frozenset({0}), backend=ScriptedBackend(["5"]))
    assert plain.rng.random() == named.rng.random()


@pytest.mark.parametrize("bad", [{99}, {-1}, {True}, {"0"}])
def test_named_set_refuses_unknown_ids(bad):
    with pytest.raises(ValueError, match="unknown trader ids"):
        CDAMarketModel(institution="kevin_cda", llm_agents=bad, backend=ScriptedBackend(["5"]))


def test_bool_and_fraction_unchanged():
    m = CDAMarketModel(institution="kevin_cda", llm_agents=True, backend=ScriptedBackend(["5"]))
    assert all(isinstance(a, LLMTrader) for a in m.agents) and m.metadata()["llm_agents"] is True
    a = CDAMarketModel(institution="kevin_cda", seed=4, llm_agents=0.5, backend=ScriptedBackend(["5"]))
    b = CDAMarketModel(institution="kevin_cda", seed=4, llm_agents=0.5, backend=ScriptedBackend(["5"]))
    assert [isinstance(x, LLMTrader) for x in a.agents] == [isinstance(x, LLMTrader) for x in b.agents]
    assert a.metadata()["llm_agents"] == 0.5
    assert not any(isinstance(x, LLMTrader) for x in CDAMarketModel(institution="kevin_cda").agents)


def test_battery_market_is_experiment2_symmetric_with_one_llm_trader():
    spec = B.market_spec()
    assert spec["values"][0] == 110 and spec["values"][-1] == 12 and spec["costs"][0] == 10
    assert spec["costs"][-1] == 108 and (spec["periods"], spec["turns"], spec["quiescence"]) == (5, 20, 8)
    m = B.build_model(spec, seed=20270101, turns=spec["turns"], backend=ScriptedBackend(["50"]), llm_budget=100)
    assert [a.aid for a in m.agents if isinstance(a, LLMTrader)] == [0]
    assert m.agents[0].role == "buyer" and m.agents[0].valuation == 110
    assert (m.grid_low, m.grid_step, m.v_max, m.quiescence, m.initial_wealth) == (10, 5, 110, 8, 100)
    assert m.llm_on_unusable == "no_quote"


def test_live_profile_is_the_manifest_core_profile_with_only_max_tokens_changed():
    m = json.loads(B.MANIFEST.read_text())
    core = [e for e in m["models"] if e.get("condition") == "core" and e["profile"]["slug"] == B.DEFAULT_MODEL][0]
    p = B.live_profile()
    assert p["max_tokens"] == 1024
    assert {k: v for k, v in p.items() if k != "max_tokens"} == {
        k: v for k, v in core["profile"].items() if k != "max_tokens"}


# ------------------------------------------------------------------------------------------- equal prompts (ruling 4)
def test_clone_and_team_orchestrator_prompts_are_identical(tmp_path):
    clone = B._build_canonical_team(tmp_path, include_delegate=False, rel_dir="renders/cda-clone")
    team = B._build_canonical_team(tmp_path, include_delegate=True, rel_dir="renders/cda-team")
    prompts = {}
    for arm, (sha, rdir) in (("clones", clone), ("team-voluntary", team), ("clones-delib", clone),
                             ("team-delib", team), ("one", clone)):
        cfg = B._runner_config(arm=arm, sums_sha=sha, render_dir=rdir, mode="offline", profile=B.live_profile(),
                               replies=B._scripted_replies(arm, 1))
        loaded = _load_canonical_team(cfg, tmp_path)
        prompts[arm] = loaded["system_prompts"]
    orch = {arm: p["orchestrator"] for arm, p in prompts.items()}
    assert len(set(orch.values())) == 1, orch
    assert "a second agent you may consult" in orch["clones"]
    assert "adversarial" not in orch["clones"] and "@adversarial" not in orch["team-voluntary"]
    # the renders differ only in the delegate's own definition (its file and its roster entry)
    files = {d: {p.relative_to(tmp_path / "renders" / d).as_posix(): p.read_bytes()
                 for p in (tmp_path / "renders" / d).rglob("*") if p.is_file()} for d in ("cda-clone", "cda-team")}
    differ = {k for k in files["cda-clone"].keys() | files["cda-team"].keys()
              if files["cda-clone"].get(k) != files["cda-team"].get(k)}
    assert differ == {"canonical/agents/adversarial.md", "canonical/team.cai.json", "SHA256SUMS"}


def test_sent_orchestrator_system_prompt_is_identical_across_clone_and_team(tmp_path):
    clone = B._build_canonical_team(tmp_path, include_delegate=False, rel_dir="renders/cda-clone")
    team = B._build_canonical_team(tmp_path, include_delegate=True, rel_dir="renders/cda-team")
    sent = {}
    for arm, (sha, rdir) in (("clones", clone), ("team-voluntary", team)):
        cfg = B._runner_config(arm=arm, sums_sha=sha, render_dir=rdir, mode="offline", profile=B.live_profile(),
                               replies=B._scripted_replies(arm, 1))
        be = AgentTeamsRunnerBackend(cfg, base_dir=tmp_path)
        assert str(be.answer("bid?")) == "50"
        calls = be.scripted_backend.calls
        sent[arm] = calls[0]["messages"][0]
        assert calls[1]["role"] == ("orchestrator" if arm == "clones" else "adversarial")
    assert sent["clones"] == sent["team-voluntary"]


# ------------------------------------------------------------------------------------------- records, journal, resume
FIELDS = {"arm", "seed", "status", "efficiency_per_period", "efficiency_mean", "trader0_surplus", "trader_surplus",
          "llm_decisions", "no_decisions", "fallback_decisions", "outer_calls", "internal_calls", "delegations",
          "prompt_tokens", "completion_tokens", "settled_usd", "settled_microusd", "error_classes", "model",
          "provider", "profile", "plan_sha256", "harness_commit", "timestamp_utc"}


def test_runs_jsonl_rows_and_persistent_journal(tmp_path):
    rows = _run(tmp_path, "--arms", "one,team-delib", "--replications", "2", "--periods", "2", "--turns", "4",
                "--seed", "20270301", "--plan-sha256", SHA)
    assert sorted((r["arm"], r["seed"]) for r in rows) == [
        ("one", 20270301), ("one", 20270302), ("team-delib", 20270301), ("team-delib", 20270302)]
    for r in rows:
        assert FIELDS <= set(r), FIELDS - set(r)
        assert r["status"] == "valid" and r["plan_sha256"] == SHA and len(r["efficiency_per_period"]) == 2
        assert r["trader0_surplus"] == r["trader_surplus"][0] == sum(r["trader0_surplus_per_period"])
        assert r["fallback_decisions"] == 0
        assert r["settled_microusd"] == r["internal_calls"] * 100          # integer micro-dollars (E-NUM-01)
    for arm in ("one", "team-delib"):
        assert (tmp_path / f"gw-{arm}" / "journal.jsonl").stat().st_size > 0
        assert (tmp_path / f"gw-{arm}" / "state.db").exists()


def test_resume_skips_recorded_seeds_and_never_duplicates(tmp_path):
    args = ["--arms", "clones", "--replications", "3", "--periods", "1", "--turns", "4", "--seed", "20270301"]
    rows = _run(tmp_path, *args, "--stop-after-runs", "1")
    assert [r["seed"] for r in rows] == [20270301]
    rows = _run(tmp_path, *args)
    assert sorted(r["seed"] for r in rows) == [20270301, 20270302, 20270303]
    rows = _run(tmp_path, *args)
    assert len(rows) == 3


def test_resume_after_a_torn_attempt_reruns_the_seed_once(tmp_path):
    log = B.RunLog(tmp_path)
    log.mark_started("one", 20270301)                       # a killed attempt: started, never recorded
    rows = _run(tmp_path, "--arms", "one", "--replications", "1", "--periods", "1", "--turns", "4",
                "--seed", "20270301")
    assert len(rows) == 1 and rows[0]["prior_partial_attempts"] == 1
    with pytest.raises(RuntimeError, match="duplicate"):
        B.RunLog(tmp_path).append(dict(rows[0]))


def test_resume_refuses_rows_of_another_plan(tmp_path):
    _run(tmp_path, "--arms", "one", "--replications", "1", "--periods", "1", "--turns", "2", "--seed", "20270301")
    with pytest.raises(SystemExit):
        B.main(["--mode", "offline", "--out-dir", str(tmp_path), "--arms", "one", "--replications", "1",
                "--seed", "20270301", "--plan-sha256", SHA])


# ------------------------------------------------------------------------------------------- caps (ruling 5 / §5.4)
def test_cap_below_one_reservation_stops_before_any_call(tmp_path):
    rows = _run(tmp_path, "--arms", "clones", "--replications", "2", "--periods", "1", "--turns", "4",
                "--seed", "20270301", "--cap-usd", "0.003")                 # clones reserves 4,000 micro-USD
    assert len(rows) == 1
    r = rows[0]
    assert r["status"] == "infrastructure-invalid" and r["error_classes"] == {"cap-below-reservation": 1}
    assert r["outer_calls"] == 0 and r["settled_microusd"] == 0
    assert not (tmp_path / "gw-clones").exists()                            # no gateway, no journal, no call


def test_cap_stop_mid_arm_is_invalid_and_ends_the_arm(tmp_path):
    rows = _run(tmp_path, "--arms", "one", "--replications", "3", "--periods", "2", "--turns", "6",
                "--seed", "20270301", "--cap-usd", "0.0013")
    assert len(rows) == 1
    r = rows[0]
    assert r["status"] == "infrastructure-invalid"
    assert any(k.startswith("gateway:rate-limited:spend ceiling") for k in r["error_classes"])
    assert r["infra_no_decisions"] == r["gateway_errors"] >= 1 and r["fallback_decisions"] == 0


# ------------------------------------------------------------------------------------------- error path (§2.5 / §5.7)
def test_gateway_error_is_recorded_infrastructure_not_a_decision(tmp_path):
    rows = _run(tmp_path, "--arms", "team-voluntary", "--replications", "2", "--periods", "1", "--turns", "6",
                "--seed", "20270301", "--offline-fault", "error", "--offline-fault-at", "3")
    r = rows[0]
    assert r["status"] == "infrastructure-invalid"
    assert not any(k.startswith("crash:") for k in r["error_classes"])       # the RuntimeError did not crash the run
    assert any(k.startswith("gateway:backend-unavailable") for k in r["error_classes"])
    assert r["gateway_errors"] == r["infra_no_decisions"] >= 1
    assert r["no_decisions"] == 0 and r["fallback_decisions"] == 0 and r["llm_decisions"] == 2
    assert r["settled_microusd"] == r["internal_calls"] * 100 + r["gateway_errors"] * B.reservation_microusd(
        "team-voluntary")                                                   # an errored call stays billed at its reservation
    assert r["periods_completed"] == 1


def test_unusable_reply_is_a_no_quote_decision(tmp_path):
    rows = _run(tmp_path, "--arms", "one", "--replications", "1", "--periods", "1", "--turns", "6",
                "--seed", "20270301", "--offline-fault", "unusable", "--offline-fault-at", "1")
    r = rows[0]
    assert r["status"] == "valid" and r["no_decisions"] == 1 and r["fallback_decisions"] == 0
    assert r["infra_no_decisions"] == 0


def test_adapter_runtime_error_is_caught_by_the_model():
    class Failing:
        def answer(self, prompt):
            raise RuntimeError("gateway said no")
    spec = B.market_spec()
    m = B.build_model(spec, seed=1, turns=4, backend=Failing(), llm_budget=20)
    m.run_period()
    assert m.llm_decisions == 0 and m.fallback_decisions == 0 and m.no_decisions >= 1
    assert m._manager.denials_by_kind(0) == {"backend-unavailable": m.no_decisions}


# ------------------------------------------------------------------------------------------- live gates (rulings 5, 7)
def _live(tmp_path, *extra):
    return B.main(["--mode", "live", "--out-dir", str(tmp_path), *extra])


@pytest.mark.parametrize("extra, why", [
    (["--arms", "one,clones", "--cap-usd", "1", "--plan-sha256", SHA], "exactly one arm"),
    (["--arms", "one", "--seed", "20261210", "--cap-usd", "1", "--plan-sha256", SHA], "outside 20270101-20270130"),
    (["--arms", "one", "--seed", "20270101", "--replications", "31", "--cap-usd", "1", "--plan-sha256", SHA],
     "outside 20270101-20270130"),
    (["--arms", "one", "--pilot", "--seed", "20270101", "--replications", "2", "--cap-usd", "1",
      "--plan-sha256", SHA], "outside 20270201-20270202"),
    (["--arms", "one", "--periods", "1", "--cap-usd", "1", "--plan-sha256", SHA], "confirmatory runs use 5"),
    (["--arms", "one", "--cap-usd", "1"], "plan-sha256"),
    (["--arms", "one", "--plan-sha256", SHA], "explicit --cap-usd"),
    (["--arms", "one", "--pilot", "--seed", "20270201", "--replications", "2", "--periods", "1", "--cap-usd", "1",
      "--plan-sha256", SHA], "OPENROUTER_API_KEY must be set"),   # every gate passes; only the key is missing
    (["--arms", "one", "--proof-of-concept", "--seed", "20270201", "--cap-usd", "0.5", "--replications", "1",
      "--plan-sha256", SHA], "outside 20279901-20279905 (proof of concept)"),
    (["--arms", "one", "--proof-of-concept", "--seed", "20279901", "--cap-usd", "1.5", "--replications", "1",
      "--plan-sha256", SHA], "at most $1.00"),
    (["--arms", "one", "--proof-of-concept", "--pilot", "--seed", "20279901", "--cap-usd", "0.5",
      "--replications", "1", "--plan-sha256", SHA], "exclusive"),
    (["--arms", "one", "--proof-of-concept", "--seed", "20279901", "--replications", "1", "--periods", "1",
      "--turns", "3", "--cap-usd", "0.5", "--plan-sha256", SHA], "OPENROUTER_API_KEY must be set"),
])
def test_live_refusals_come_before_the_key(tmp_path, monkeypatch, capsys, extra, why):
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)     # never set here; every refusal precedes the read
    with pytest.raises(SystemExit) as e:
        _live(tmp_path, *extra)
    assert e.value.code == 2
    assert why in capsys.readouterr().err
    assert not (tmp_path / "runs.jsonl").exists()


def test_confirmatory_defaults():
    assert (B.DEFAULT_SEED, B.DEFAULT_REPLICATIONS) == (20270101, 30)
    assert list(B.CONFIRMATORY_SEEDS) == list(range(20270101, 20270131))
    assert list(B.PILOT_SEEDS) == [20270201, 20270202]


def test_unbound_seed_policy_is_refused_before_the_transport(tmp_path):
    """The sealed runner refuses a seed_policy call when no run seed / call identity is bound: no transport is
    reached. The battery binds both through the gateway (Gateway.bind_run / call_identity)."""
    sha, rdir = B._build_canonical_team(tmp_path, include_delegate=False, rel_dir="renders/cda-clone")
    cfg = B._runner_config(arm="one", sums_sha=sha, render_dir=rdir, mode="live", profile=B.live_profile(),
                           replies=None)

    def no_transport(*_a, **_k):
        raise AssertionError("the transport must not be reached")
    be = AgentTeamsRunnerBackend(cfg, base_dir=tmp_path, key="not-a-key", transport=no_transport)
    with pytest.raises(OR.ProfileMismatch, match="seed_policy"):
        be.answer("bid?")


def test_bound_seed_policy_reaches_the_transport_with_a_seed(tmp_path):
    """With the run seed and call identity bound, the sealed runner sends the call, carrying an int31 seed that is
    the same for the same identity and differs for the next call number. The fake transport stops the call."""
    sha, rdir = B._build_canonical_team(tmp_path, include_delegate=False, rel_dir="renders/cda-clone")
    cfg = B._runner_config(arm="one", sums_sha=sha, render_dir=rdir, mode="live", profile=B.live_profile(),
                           replies=None)
    sent = []

    class _Stop(Exception):
        pass

    def capture(*a, **k):
        body = next((x for x in list(a) + list(k.values()) if isinstance(x, (bytes, str)) and b'"seed"' in
                     (x if isinstance(x, bytes) else x.encode())), None)
        assert body is not None, "no request body carrying a seed reached the transport"
        sent.append(json.loads(body)["seed"])
        raise _Stop()
    be = AgentTeamsRunnerBackend(cfg, base_dir=tmp_path, key="not-a-key", transport=capture)
    be.bind_run(20270201)
    for n in (1, 1, 2):
        with be.call_identity(B.LLM_TRADER, 0, n):
            with pytest.raises(Exception):
                be.answer("bid?")
    assert len(sent) >= 3
    assert all(isinstance(x, int) and 0 <= x < 2 ** 31 for x in sent)
    assert sent[0] == sent[1] != sent[-1]


def test_adapter_dispatches_each_call_under_its_identity():
    """The battery's adapter wraps every dispatch in Gateway.call_identity(handle, Trader 0, 0, n), n = 1, 2, ..."""
    import contextlib

    class FakeGw:
        def __init__(self):
            self.seen, self.current = [], None

        @contextlib.contextmanager
        def call_identity(self, handle, agent, period, n):
            self.current = (handle, agent, period, n)
            yield
            self.current = None

        def dispatch(self, req):
            self.seen.append(self.current)
            from augment.manager import Ask
            return Ask.ok("bid 50")
    gw = FakeGw()
    a = B._GatewayModelBackend(gw, "h", "aid", seeded=True)
    a.answer("p")
    a.answer("p")
    assert gw.seen == [("h", B.LLM_TRADER, 0, 1), ("h", B.LLM_TRADER, 0, 2)]
    gw2 = FakeGw()
    B._GatewayModelBackend(gw2, "h", "aid").answer("p")
    assert gw2.seen == [None]
