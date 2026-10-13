"""T5-1 end-to-end rehearsal (offline): Experiment 1's paid pipeline, run in order on the 0.2 driver (sim/ac_sim02.py)
and the draft configuration v16, with scripted transports only.

Nothing here calls a model, opens the network or reads a key: every client is `llm_runner.client_for(profile,
transport=<offline transport>)`, a fixture factory (its runs, screens and diagnostics are labelled fixtures), and the
production path is exercised only to show that it refuses before any call (no approval artifact).

Exposure rule (D9): the only records read under results/ are controls_v15_runs.jsonl.gz and events_v15/*. The screen's
states (configuration screen.states_from, events_v11) are taken from events_v15 (screen02.EVDIR, as
tests/test_t51_prep.py does), and the planner's development controls (simengine.RUNS_FILE, controls_v11) from
controls_v15_runs.jsonl.gz. Nothing is written under results/; every output is in a temporary directory.

The steps (one test each, in file order; a step whose precondition failed is skipped, never faked):
  00 the production gate refuses (no approval artifact) before any call;
  01 the conformance gate admits the model's manifest profiles (core and t0) and a coordinator admits the session;
  02 the reliability screen, core;      03 the reliability screen, t0;
  04 the pilot (every core cell, the declared seeds, five periods);
  05 the planner (plan_model from the pilot; the budget cap sets 60 runs per cell);
  06 approve_plan (with the temperature-zero reserve);
  07 the confirmatory runs of the plan;
  08 the robustness cells (t0; runs per cell reduced in memory);
  09 the extensions and the finer grid (runs per cell reduced in memory);
  10 the reversed-menu diagnostic;
  11 the analysis (analyze_directory; then analyze_model on the same records).
Where the pipeline refuses a fixture by design (the planner and the analysis accept only production runs), the test
asserts that refusal and then continues on relabelled COPIES of the records (harness-only), so the later steps still run.
"""
import copy
import gzip
import hashlib
import importlib
import json
import os
import pathlib
import re
import sys
import time

import pytest

pytest.importorskip("scipy")

ROOT = pathlib.Path(__file__).resolve().parents[1]
EXP = ROOT / "Projects/AgenticCapital/experiment1"
SIM = EXP / "sim"
RESULTS = EXP / "results"
EVENTS_V15 = RESULTS / "events_v15"                  # D9: allowed
CONTROLS_V15_RUNS = RESULTS / "controls_v15_runs.jsonl.gz"   # D9: allowed
MANIFEST = ROOT / "experiments/harness/llm_uniformity.json"
MODEL = "llama-3.1-8b"
SIDE_RUNS = 2                                         # robustness, extensions, finer grid: runs per cell (in memory)
PLAN_DRAWS = 8                                        # planner replications (test_analysis.py uses 8 to 12)

pytestmark = pytest.mark.skipif(not (CONTROLS_V15_RUNS.is_file() and EVENTS_V15.is_dir()),
                                reason="the saved v15 control records are not in this checkout")


def _seeded_transport(calls):
    """An offline chat transport (test_pipeline's _seeded_transport): it answers with the option the request's seed
    picks, reports the served provider and the model, a cost, and no reasoning."""
    opt = re.compile(r"^(\d+): ", re.M)

    def tr(url, body, headers, key, timeout):
        calls.append(1)
        d = json.loads(body)
        n = len(opt.findall(d["messages"][0]["content"]))
        out = {"id": "gen", "model": d["model"], "choices": [{"message": {"content": str(d["seed"] % n)}}],
               "usage": {"prompt_tokens": len(body) // 4, "completion_tokens": 1, "cost": len(body) * 1e-9,
                         "completion_tokens_details": {"reasoning_tokens": 0}},
               "openrouter_metadata": {"attempts": [{"provider": "DeepInfra", "status": 200}]}}
        return 200, json.dumps(out).encode()
    return tr


# ------------------------------------------------------------------------------------------------ fixtures
@pytest.fixture(scope="module")
def S():
    """The 0.2 driver on v16, bound to the production layer for this module only (tests/test_t51_prep.py's fixture),
    with the modules that bind it at import (llm_runner, calllog) pointed at it."""
    import baseagent.production as PKG
    saved, before, env = PKG._SCIENCE, set(sys.modules), os.environ.get("EXP1_CONFIG")
    PKG._SCIENCE = None
    os.environ["EXP1_CONFIG"] = "experiment1_v16.json"
    sys.path.insert(0, str(SIM))
    mp = pytest.MonkeyPatch()
    try:
        S = importlib.import_module("ac_sim02")
        from baseagent.production import llm_runner as R, calllog as CL
        for mod, name, val in ((R, "S", S), (R, "CELLS", S.CFG["llm_cells"]), (CL, "S", S)):
            mp.setattr(mod, name, val)
        yield S
    finally:
        mp.undo()
        for m in ("ac_sim02", "screen02", "diagnostics02", "analyze", "planner", "analysis", "simengine"):
            sys.modules.pop(m, None)
        for d in (str(SIM), str(EXP / "analysis")):
            while d in sys.path:
                sys.path.remove(d)
        if env is None:
            os.environ.pop("EXP1_CONFIG", None)
        else:
            os.environ["EXP1_CONFIG"] = env
        PKG._SCIENCE = saved
        prefix = PKG.__name__ + "."
        for name in [n for n in set(sys.modules) - before if n.startswith(prefix)]:
            m = sys.modules.pop(name)
            short = name[len(prefix):]
            if "." not in short and getattr(PKG, short, None) is m:
                delattr(PKG, short)


@pytest.fixture(scope="module")
def P(S, tmp_path_factory):
    """The pipeline's shared state: the model directory, the profiles, the fixture factories, the science modules
    (with the exposure-rule redirections), and each step's outcome."""
    import baseagent.production as PRODUCTION
    from baseagent.production import llm_runner as R, decider as DC
    os.environ.pop("OPENROUTER_API_KEY", None)                       # never a key (the transport is offline anyway)
    mp = pytest.MonkeyPatch()
    SC = PRODUCTION.science_module("screen")
    D = PRODUCTION.science_module("diagnostics")
    Z = PRODUCTION.science_module("analyze")
    PL = PRODUCTION.science_module("planner")
    E = sys.modules["simengine"]
    mp.setattr(SC, "EVDIR", str(EVENTS_V15))                           # D9: not events_v11
    mp.setattr(E, "RUNS_FILE", str(CONTROLS_V15_RUNS))                 # D9: not controls_v11
    mp.setattr(E, "_POP", None)
    work = tmp_path_factory.mktemp("t51e2e")
    marker = work / "ANALYSIS_FROZEN.json"                             # the re-freeze (checklist step 9), in tmp
    marker.write_text(json.dumps({"analysis_code": Z.analysis_code_hash()}))
    mp.setattr(Z, "FREEZE_MARKER", str(marker))
    sb = S.CFG["seed_blocks"]                                          # fewer side runs (in memory; identity unchanged)
    mp.setitem(sb["finer_grid"], "runs", SIDE_RUNS)
    mp.setitem(sb["extensions"], "runs", SIDE_RUNS)
    mp.setitem(sb["temperature_zero"], "runs", SIDE_RUNS)
    man = json.loads(MANIFEST.read_text())
    prof = {(e["model"], e["condition"]): e["profile"] for e in man["models"]}
    core, t0 = prof[(MODEL, "core")], prof[(MODEL, "t0")]
    calls = []
    st = dict(R=R, DC=DC, SC=SC, D=D, Z=Z, PL=PL, E=E, S=S, core=core, t0=t0, calls=calls,
              out=str(work / "model"), mark=DC.HARNESS_CONTRACT, done={}, t_start=time.time(),
              fac=R.client_for(core, key="offline-e2e-key", transport=_seeded_transport(calls)),
              fac_t0=R.client_for(t0, key="offline-e2e-key", transport=_seeded_transport(calls)))
    os.makedirs(st["out"])
    try:
        yield st
    finally:
        mp.undo()
        print(f"\nT5-1 e2e: steps {st['done']}; {len(calls)} offline transport calls; "
              f"{time.time() - st['t_start']:.1f}s")


def need(P, *steps):
    missing = [s for s in steps if not P["done"].get(s)]
    if missing:
        pytest.skip(f"blocked by an earlier step: {missing}")


def relabel(rows):
    """Harness-only: copies of fixture records labelled production, for the analysis's fixture refusal (by design)."""
    out = copy.deepcopy(rows)
    for r in out:
        r["fixture"] = False
    return out


# ------------------------------------------------------------------------------------------------ the steps
def test_00_production_gate_refuses_before_any_call(P, tmp_path):
    """E (by design): without plan/T5-1-APPROVED.json the paid path refuses at every production entry point, before
    a call or a record."""
    R, S = P["R"], P["S"]
    assert S.CONFIG_PATH == str(EXP / "config/experiment1_v16.json") and S.CUSTODY == "endowment"
    assert R.code_sha() == hashlib.sha256(S.canon(S.CODE_ID).encode()).hexdigest()
    assert P["fac"].production is False and not R.is_production(P["fac"])
    if (EXP / "plan/T5-1-APPROVED.json").exists():
        pytest.skip("an approval artifact exists in this checkout (created by the operator)")
    for go in (lambda d: R.run_screen_for_model(P["core"], d, allocation_usd=1.0),
               lambda d: R.run_pilot(P["core"], d),
               lambda d: R.client_for(P["core"]).for_run()):
        d = tmp_path / f"prod{len(list(tmp_path.iterdir()))}"
        d.mkdir()
        with pytest.raises((RuntimeError, R.PreconditionMissing)):
            go(str(d))
        assert R.recorded_usage(str(d))[0] == 0
    with pytest.raises(RuntimeError, match="no approval artifact"):
        R.require_verified()
    P["done"]["00"] = True


def test_01_conformance_gate_and_session_admission(P, tmp_path):
    R = P["R"]
    for prof, cond in ((P["core"], "core"), (P["t0"], "t0")):
        spec = R.conformance_gate(prof, cond)
        assert spec["source"] == "manifest" and spec["condition"] == cond
    assert R.profile_for_condition(P["core"], "t0") == R.canonical(P["t0"])
    spec = R.conformance_gate(P["core"], "core")
    with R.Coordinator(str(tmp_path / "adm"), P["core"]) as co:
        co.expect_sessions({"core": (spec, R.canonical(P["core"]))})
        assert co.sessions
    P["done"]["01"] = True


def test_02_reliability_screen_core(P):
    R = P["R"]
    res = R.run_screen_for_model(P["core"], P["out"], offline_client=P["fac"](), fixture_contract=P["mark"])
    assert res["prompts"] + 0 == 240 and res["passed"], res
    assert R.screen_passed(P["out"], P["core"], fixture=True)
    P["done"]["02"] = True


def test_03_reliability_screen_t0(P):
    need(P, "02")
    R = P["R"]
    res = R.run_screen_for_model(P["core"], P["out"], offline_client=P["fac_t0"](), condition="t0",
                                 fixture_contract=P["mark"])
    assert res["passed"], res
    assert R.screen_passed(P["out"], P["core"], fixture=True, condition="t0")
    assert R.t0_screen_outcome(P["out"], P["core"], fixture=True)["outcome"] == "passed"
    P["done"]["03"] = True


def test_04_pilot(P):
    need(P, "02")
    R, S = P["R"], P["S"]
    st = R.run_pilot(P["core"], P["out"], offline_factory=P["fac"], fixture_contract=P["mark"])
    assert st == dict(status="complete", runs=len(S.CFG["core_cells"]) * S.CFG["seed_blocks"]["pilot"]["runs"]), st
    rows = [r for r in R.collect_results(P["out"]) if r["phase"] == "pilot"]
    assert len(rows) == 50 and all(r["fixture"] and r["violations"] == 0 and r["replay"] == "ok" for r in rows)
    assert all(r["limits"]["trader_budget"] == S.CFG["llm"]["trader_budget_paid"] for r in rows)   # T5-1-c custody
    assert {r["periods"] for r in rows} == {S.CFG["periods_per_run"]}
    P["pilot"] = rows
    P["done"]["04"] = True


def test_05_planner(P):
    need(P, "03", "04")
    R, PL, Z = P["R"], P["PL"], P["Z"]
    rows = P["pilot"]
    with pytest.raises(PL.PlanError, match="fixture"):                 # E: the planner plans from production pilots
        PL.validate_pilot(rows, R.canonical(P["core"]))
    pilot = relabel(rows)                                               # H: continue on relabelled copies
    calls = {c: sum(r["model_calls"] for r in pilot if r["cell"] == c) / 10 for c in Z.CORE}
    cpr = {c: round(calls[c] * 1e-5, 6) for c in Z.CORE}               # stand-in prices: no fixture cost is a price
    share = 1.0
    diag = R.plan_reserve_usd(P["out"], P["core"], cpr, share, fixture=True)
    assert diag > share                                                 # the t0 screen passed: the t0 reserve is added
    spent = 2.0
    conf = 60 * sum(cpr.values())                                       # the budget fits 60 per cell and not 70
    alloc = spent + diag + conf + 0.5 * 10 * sum(cpr.values())
    scr = json.load(open(os.path.join(P["out"], "SCREEN_RESULT.json")))
    path = os.path.join(P["out"], "plan_c1.json")
    plan = PL.plan_model(pilot, R.canonical(P["core"]), path, allocation_usd=alloc, spent_usd=spent,
                         diagnostics_usd=diag, cost_per_run=cpr, draws=PLAN_DRAWS, screen_record_sha=scr["record_sha"])
    assert plan["simulation_code"] == R.code_sha() and plan["cohort"] == 1
    assert {c: v["n"] for c, v in plan["cells"].items()} == {c: 60 for c in Z.CORE}, plan["notes"]
    Z.verify_plan(plan)
    P.update(plan=plan, plan_path=path, share=share)
    P["done"]["05"] = True


def test_06_approve_plan(P):
    need(P, "05")
    R = P["R"]
    sha = R.approve_plan(P["out"], P["core"], P["plan_path"], "T5-1 e2e rehearsal (fixture)",
                         diagnostics_share_usd=P["share"])
    ap = R.load_state(P["out"])["approved_plan"]
    assert ap["sha"] == sha == P["plan"]["plan_sha"] and ap["fixture"] is True and ap["t0_screen_outcome"] == "passed"
    assert ap["path"] == "plan_c1.json"
    P["done"]["06"] = True


def test_07_confirmatory(P):
    need(P, "06")
    R = P["R"]
    st = R.run_confirmatory(P["core"], P["out"], offline_factory=P["fac"], workers=4, fixture_contract=P["mark"])
    assert st == dict(status="complete", runs=300), st
    rows = [r for r in R.collect_results(P["out"]) if r["phase"] == "confirmatory"]
    assert len(rows) == 300 and all(r["violations"] == 0 for r in rows)
    P["done"]["07"] = True


def test_08_robustness(P):
    need(P, "03", "06")
    R = P["R"]
    out = R.run_robustness(P["core"], P["out"], offline_factory=P["fac_t0"], fixture_contract=P["mark"])
    assert sorted(out) == sorted(R.T0_CELLS) and all(v["status"] == "complete" for v in out.values()), out
    rc = R.robustness_complete(P["out"], P["core"], fixture=True)
    assert rc["status"] == "complete", rc
    P["done"]["08"] = True


def test_09_extensions_and_finer_grid(P):
    need(P, "02")
    R = P["R"]
    out = R.run_extensions(P["core"], P["out"], offline_factory=P["fac"], fixture_contract=P["mark"])
    assert all(v["status"] == "complete" for v in out.values()), out
    st = R.run_finer_grid(P["core"], P["out"], offline_factory=P["fac"], fixture_contract=P["mark"])
    assert st["status"] == "complete", st
    P["done"]["09"] = True


def test_10_reversed_menu_diagnostic(P):
    need(P, "04")
    R = P["R"]
    out = R.run_reversed_menu_for_model(P["core"], P["out"], offline_client=P["fac"](), fixture_contract=P["mark"])
    assert out["cohort"] == 1 and out["fixture"] and out["states"] > 0, {k: out[k] for k in out if k != "rows"}
    assert os.path.exists(os.path.join(P["out"], "REVERSED_MENU_RESULT.c1.json"))
    P["done"]["10"] = True


def _comparator_block(plan_code):
    """Harness-only stand-in for the final comparator block (run_controls02 --final refuses without the approval):
    the development block of controls_v15_runs.jsonl.gz moved onto the final block's seeds and labelled with the
    plan's simulation identity."""
    out = []
    with gzip.open(CONTROLS_V15_RUNS, "rt") as f:
        for line in f:
            r = json.loads(line)
            if r["Q"] is None and r.get("grid_step", 5) == 5:
                r["seed"] += 300001 - 100001
                r["code_sha"] = plan_code
                out.append(r)
    return out


def test_11_analysis(P):
    need(P, "06", "07")
    R, Z = P["R"], P["Z"]
    with pytest.raises(Z.AnalysisError, match="no execution identity"):   # E: a fixture directory has none
        Z.analyze_directory(P["out"], [])
    st = R.load_state(P["out"])
    ap = st["approved_plan"]
    rows = relabel(R.collect_results(P["out"]))                          # H: past the fixture refusal
    core = [r for r in rows if r["cell"] in Z.CELL and r["phase"] in ("pilot", "confirmatory")]
    side = [r for r in rows if r["cell"] in Z.SIDE_PHASE]
    assert len(core) + len(side) == len(rows)
    with pytest.raises(Z.AnalysisError, match="fixture"):
        Z.analyze_model([r for r in R.collect_results(P["out"]) if r["phase"] in ("pilot", "confirmatory")], [],
                        P["plan"], approved_sha=ap["sha"])
    ctrl = _comparator_block(P["plan"]["simulation_code"])
    t0_status = dict(outcome=ap["t0_screen_outcome"])
    t0_status.update({k: json.load(open(os.path.join(P["out"], "SCREEN_RESULT.t0.json"))).get(k)
                      for k in ("passed", "unusable", "prompts", "cutoff")})
    out = Z.analyze_model(core, ctrl, P["plan"], approved_sha=ap["sha"], side_runs=side,
                          t0_model=Z._t0_model(st, P["plan"]), t0_status=t0_status)
    assert set(out["contrasts"]) == {f"C{i}" for i in range(1, 9)} and not out["incomplete_cells"]
    assert out["pilot_runs_excluded"] == 50 and out["side_runs"]["robustness"]
    P["analysis"] = out
    P["done"]["11"] = True


# ------------------------------------------------------------------------------------------------ production-shaped pass
# The fixture pass above cannot reach the planner or the analysis without relabelling (they refuse fixtures, by design),
# and it never exercises the production branches (execution identity, pricing and the dollar ledger, the conformance
# session asserted in every worker, the planner's expected-service check, approve_plan's production validation,
# analyze_directory itself). This pass runs the same order through the PRODUCTION entry points, offline:
#   * llm_runner.require_verified is replaced by a no-op: it stands for the approval artifact, whose gate is tested on
#     its own in tests/test_t51_prep.py (and refuses here without one: step 00);
#   * llm_runner.client_for builds every client over the offline transport and marks the factory production (as
#     test_pipeline.py's _production_style does);
#   * augment.backends.openrouter.curl_transport (the only real transport) is replaced by one that fails the test, so
#     no request can leave the machine whatever is built.
ALLOC_USD = 50.0


@pytest.fixture(scope="module")
def Q(P, tmp_path_factory):
    from augment.backends import openrouter as OR
    R = P["R"]
    mp = pytest.MonkeyPatch()
    calls = []
    orig = R.client_for

    def no_network(*a, **k):
        raise AssertionError("the real transport was reached")

    def offline_client_for(profile, key=None, transport=None, endpoint_snapshot=None):
        fac = orig(profile, key="offline-e2e-key", transport=_seeded_transport(calls))
        fac.production = fac.for_run.production = True
        return fac
    mp.setattr(OR, "curl_transport", no_network)
    mp.setattr(R, "require_verified", lambda: None)
    mp.setattr(R, "client_for", offline_client_for)
    out = tmp_path_factory.mktemp("t51e2e_prod") / "model"
    out.mkdir()
    st = dict(out=str(out), calls=calls, done={}, t_start=time.time())
    try:
        yield st
    finally:
        mp.undo()
        print(f"\nT5-1 e2e (production-shaped): steps {st['done']}; {len(calls)} offline transport calls; "
              f"{time.time() - st['t_start']:.1f}s")


def needq(Q, *steps):
    missing = [s for s in steps if not Q["done"].get(s)]
    if missing:
        pytest.skip(f"blocked by an earlier step: {missing}")


def test_20_prod_screens(P, Q):
    R = P["R"]
    res = R.run_screen_for_model(P["core"], Q["out"], allocation_usd=ALLOC_USD)
    assert res["passed"], res
    res = R.run_screen_for_model(P["core"], Q["out"], condition="t0")
    assert res["passed"], res
    st = R.load_state(Q["out"])
    assert st["execution"]["params_digest"] == R.conformance_gate(P["core"], "core")["params_digest"]
    assert st["extension_execution"]["profile"] == R.canonical(P["t0"])
    assert R.screen_passed(Q["out"], P["core"]) and R.screen_passed(Q["out"], P["core"], condition="t0")
    Q["done"]["20"] = True


def test_21_prod_pilot(P, Q):
    needq(Q, "20")
    R = P["R"]
    st = R.run_pilot(P["core"], Q["out"])
    assert st == dict(status="complete", runs=50), st
    rows = [r for r in R.collect_results(Q["out"]) if r["phase"] == "pilot"]
    assert len(rows) == 50 and not any(r["fixture"] for r in rows)
    Q["pilot"] = rows
    Q["done"]["21"] = True


def test_22_prod_plan_and_approval(P, Q):
    needq(Q, "21")
    R, PL, Z, S = P["R"], P["PL"], P["Z"], P["S"]
    st = R.load_state(Q["out"])
    rows = Q["pilot"]
    cpr = {c: sum(sum(v["usd"] for v in r["cost_by_source"].values()) for r in rows if r["cell"] == c) / 10
           for c in Z.CORE}
    assert all(v > 0 for v in cpr.values()), cpr
    share = 0.05
    diag = R.plan_reserve_usd(Q["out"], P["core"], cpr, share)
    spent = R.recorded_usage(Q["out"])[1]
    alloc = spent + diag + 60 * sum(cpr.values()) + 5 * sum(cpr.values())    # 60 per cell fits, 70 does not
    ex = st["execution"]
    path = os.path.join(Q["out"], "plan_c1.json")
    scr = json.load(open(os.path.join(Q["out"], "SCREEN_RESULT.json")))
    plan = PL.plan_model(rows, R.canonical(P["core"]), path, allocation_usd=alloc, spent_usd=spent,
                         diagnostics_usd=diag, cost_per_run=cpr, draws=PLAN_DRAWS,
                         expected_service=ex["expected_service"], screen_record_sha=scr["record_sha"],
                         execution_sha=hashlib.sha256(S.canon(ex).encode()).hexdigest())
    assert {c: v["n"] for c, v in plan["cells"].items()} == {c: 60 for c in Z.CORE}, plan["notes"]
    sha = R.approve_plan(Q["out"], P["core"], path, "T5-1 e2e rehearsal (production-shaped)",
                         diagnostics_share_usd=share)
    ap = R.load_state(Q["out"])["approved_plan"]
    assert ap["sha"] == sha and ap["fixture"] is False and ap["params_digest"] == ex["params_digest"]
    Q.update(plan=plan)
    Q["done"]["22"] = True


def test_23_prod_confirmatory(P, Q):
    needq(Q, "22")
    R = P["R"]
    st = R.run_confirmatory(P["core"], Q["out"], workers=4)
    assert st == dict(status="complete", runs=300), st
    Q["done"]["23"] = True


def test_24_prod_robustness_extensions_finer_grid_reversed_menu(P, Q):
    needq(Q, "22")
    R = P["R"]
    out = R.run_robustness(P["core"], Q["out"])
    assert all(v["status"] == "complete" for v in out.values()), out
    assert R.robustness_complete(Q["out"], P["core"])["status"] == "complete"
    out = R.run_extensions(P["core"], Q["out"])
    assert all(v["status"] == "complete" for v in out.values()), out
    assert R.run_finer_grid(P["core"], Q["out"])["status"] == "complete"
    out = R.run_reversed_menu_for_model(P["core"], Q["out"])
    assert out["states"] > 0 and not out["fixture"]
    Q["done"]["24"] = True


def test_25_prod_analyze_directory(P, Q):
    needq(Q, "23", "24")
    Z = P["Z"]
    ctrl = _comparator_block(Q["plan"]["simulation_code"])
    out = Z.analyze_directory(Q["out"], ctrl)                               # the operator's entry point, as is
    assert set(out["contrasts"]) == {f"C{i}" for i in range(1, 9)} and not out["incomplete_cells"]
    assert out["runs_of_other_cohorts_excluded"] == 0 and out["robustness"]
    Q["analysis"] = out
    Q["done"]["25"] = True


def test_26_prod_new_cohort_then_screen_again(P, Q):
    """Checklist step 13.1 (T5-1-b): a new cohort withdraws the screen, the plan and the execution identity; the
    directory then screens again under the same identity, and nothing of the earlier cohort authorizes runs."""
    needq(Q, "25")
    R, Z = P["R"], P["Z"]
    with R.Coordinator(Q["out"], P["core"]) as co:
        co.new_cohort("T5-1 e2e rehearsal: a new cohort")
    with pytest.raises(R.PreconditionMissing):
        R.run_confirmatory(P["core"], Q["out"])
    with pytest.raises(Z.AnalysisError, match="no approved plan"):
        Z.analyze_directory(Q["out"], [])
    assert R.run_screen_for_model(P["core"], Q["out"])["passed"]
    st = R.load_state(Q["out"])
    assert st["cohort"] == 2 and st["execution"]["code_sha"] == R.code_sha()
    Q["done"]["26"] = True
