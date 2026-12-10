"""T3-1: Experiment 1's 0.2 driver (Projects/AgenticCapital/experiment1/sim/ac_sim02.py) on models/cda.

Fast checks (offline; scripted backends only; no key, no network):
  * the record: a sample of the 132 saved control streams is reproduced from its seeds (recorded-identity hash equal to
    the recorded trace_sha, zero violations) and replayed; the stream equals models.cda.v15's event by event;
  * the LLM arms: every prompt the driver renders equals, byte for byte, the prompt Experiment 1's own path renders for
    the recorded state; endowment custody (each trader holds its ModelAccess; a finite per-trader budget; client
    custody refused); the journal finalizes by replay; a tampered reply is caught;
  * the four 0.1 workarounds are absent from the driver's source; the helpers copied from ac_sim.py are its code;
  * the 0.2 code identity: computed from the imported modules' files (models/cda included), keyed by import path,
    covering every framework module a run imports; verification refuses an unverified or changed identity;
  * models/cda's `llm_access="external"`.
The full acceptance (all 44,000 control runs and 132 streams through the replay oracle; scripted journals equal to
v0.1.0's) is experiments/harness/t31_driver_acceptance.py, with its evidence in experiments/harness/evidence/.

Exposure rule: only the saved control streams (results/events_v15/*, control arms) are read.
"""
import ast
import gzip
import hashlib
import importlib
import importlib.util
import json
import os
import pathlib
import re
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
SIM = ROOT / "Projects/AgenticCapital/experiment1/sim"
V = json.loads((ROOT / "docs/specs/cda-v15-vectors/vectors.json").read_text())
_spec = importlib.util.spec_from_file_location("t31_driver_acceptance",
                                               ROOT / "experiments/harness/t31_driver_acceptance.py")
T = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(T)
PROFILE = T.PROFILE                                    # the one scripted backend, shared with the acceptance harness
SAMPLE = V["saved_streams"][::4]                       # 33 of the 132 (every arm, world and cap); all: the harness


@pytest.fixture(scope="module")
def S():
    """The driver on the v15 configuration (this module checks it against the 0.1 record; the driver's default is v16
    since T5-1 step 3), bound to the production layer for this module only (the binding is restored afterwards)."""
    import experiments.agenticcapital_production as PKG
    saved, env = PKG._SCIENCE, os.environ.get("EXP1_CONFIG")
    before = set(sys.modules)
    PKG._SCIENCE = None
    os.environ["EXP1_CONFIG"] = "experiment1_v15.json"
    sys.path.insert(0, str(SIM))
    try:
        mod = importlib.import_module("ac_sim02")
        yield mod
    finally:
        sys.modules.pop("ac_sim02", None)
        sys.path.remove(str(SIM))
        if env is None:
            os.environ.pop("EXP1_CONFIG", None)
        else:
            os.environ["EXP1_CONFIG"] = env
        PKG._SCIENCE = saved
        # production modules first imported here are dropped again, from sys.modules and as package attributes, so
        # that other test modules that re-import them fresh (with a stand-in simulation bound) never meet these copies
        prefix = PKG.__name__ + "."
        for name in [n for n in set(sys.modules) - before if n.startswith(prefix)]:
            m = sys.modules.pop(name)
            short = name[len(prefix):]
            if "." not in short and getattr(PKG, short, None) is m:
                delattr(PKG, short)


@pytest.fixture(scope="module")
def DC(S):
    from experiments.agenticcapital_production import decider
    return decider


@pytest.fixture(scope="module")
def J(S):
    from experiments.agenticcapital_production import journal
    return journal


def recorded_sha(S, events):
    ev = list(events)
    ev[0] = dict(ev[0], code=V["recorded_code_identity"])
    return hashlib.sha256(S.canon(ev).encode()).hexdigest()


def saved(s):
    assert "/events_v15/" in s["file"] and json.loads(json.dumps(s))["arm"] in {"ZI-C", "ZI-U", "TAKE", "ZIP",
                                                                               "ZIP-posted", "ZIP-tuned", "GD"}
    packed = (ROOT / s["file"]).read_bytes()
    assert hashlib.sha256(packed).hexdigest() == s["file_sha256"]
    return [json.loads(x) for x in gzip.decompress(packed).decode().splitlines()]


# ------------------------------------------------------------------------------------------------ the record
@pytest.mark.parametrize("s", SAMPLE, ids=lambda s: os.path.basename(s["file"]))
def test_saved_stream_reproduced_and_replayed(S, s):
    res = S.run_one(s["world"], s["arm"], s["Q"], s["seed"], grid_step=s["grid_step"])
    assert res["events"] is not None                                     # D7: every run keeps its full stream
    assert recorded_sha(S, res["events"]) == s["trace_sha"]
    assert res["violations"] == {} and res["n_events"] == len(res["events"])
    rec = saved(s)
    rec[0] = dict(rec[0], code=S.CODE_ID)
    rep = S.replay_run(rec)
    assert rep["events"] == rec and rep["violations"] == {}


def test_event_by_event_equal_to_models_cda_v15(S):
    from models.cda import v15
    for s in V["saved_streams"][:6]:
        mine = S.run_one(s["world"], s["arm"], s["Q"], s["seed"], grid_step=s["grid_step"])["events"]
        ref = v15.run(s["world"], s["arm"], s["Q"], s["seed"], s["grid_step"])
        mine[0] = dict(mine[0], code=None)
        assert mine == ref


def test_replay_catches_a_changed_decision(S):
    s = next(x for x in V["saved_streams"] if x["arm"] == "ZI-C")
    rec = saved(s)
    rec[0] = dict(rec[0], code=S.CODE_ID)
    opp = [e for e in rec if e["k"] == "opp" and e["d"] is not None][2]
    opp["d"] += 5
    with pytest.raises(S.ReplayMismatch, match="the strategy chose"):
        S.replay_run(rec)
    rec2 = saved(s)
    with pytest.raises(S.ReplayMismatch, match="different code"):
        S.replay_run(rec2)                                               # the recorded 0.1 identity is not this code


def test_measures_are_kevins(S):
    res = S.run_one("symmetric", "ZIP", 5, 3)
    m = S.run_measures(res)
    assert set(m) >= {"eff", "price", "take_rate", "claim_gap", "violations", "late_bookings"}
    assert len(res["periods"]) == 5 and m["violations"] == 0


# ------------------------------------------------------------------------------------------------ the LLM arms
def Script(fail=()):
    """The acceptance harness's scripted backend, replying with pseudo-random options so that trades happen."""
    return T.Script(fail=fail, trading=True)


def reference_prompt(S, world, arm, Q, grid_step, descending, opp):
    """Experiment 1's own rendering (ac_sim.Run.decide_llm / state_prompt) of a recorded opportunity, replicated."""
    spec = importlib.util.spec_from_file_location("exp1_prompts_t31", SIM / "prompts.py")
    PR = importlib.util.module_from_spec(spec); spec.loader.exec_module(PR)
    w = S.CFG["worlds"][world]; nb = len(w["values"]); aid = opp["a"]
    role, value = ("buyer", w["values"][aid]) if aid < nb else ("seller", w["costs"][aid - nb])
    lo, hi = (w["c_min"], w["v_max"]) if arm["unconstrained"] else \
        ((w["c_min"], value) if role == "buyer" else (value, w["v_max"]))
    mn = S.grid_menu(lo, hi, grid_step)
    bbp, bbo, bap, bao = opp["bk"]
    book = {"bid": None if bbp is None else (bbp, bbo == aid), "ask": None if bap is None else (bap, bao == aid)}
    return PR.render(arm["tier"], role, value, mn, book if arm["tier"] == "B" else None,
                     unconstrained=arm["unconstrained"], cap=Q, trades_so_far=opp["n"],
                     turns=S.CFG["quote_turns_per_period"], quiescence=S.CFG["quiescence_ticks"], descending=descending)


@pytest.mark.parametrize("label,world,Q,desc", [("LLM-A", "symmetric", None, False), ("LLM-B", "lopsided", 5, False),
                                                ("LLM-B-U", "steep", None, True)])
def test_llm_prompts_byte_identical_to_experiment1(S, DC, label, world, Q, desc):
    arm = S.llm_arm(label, PROFILE)
    client, _mgr = DC.endowment_custody(Script(fail={4}), PROFILE, budget=10 ** 6)
    res = S.run_one(world, arm, Q, 9, periods=2, descending=desc, client=client)
    opps = [e for e in res["events"] if e["k"] == "opp"]
    assert opps and all(e["who"] == "model" and "llm" in e for e in opps)
    assert sum(p["trades"] for p in res["periods"]) > 0 and res["violations"] == {}
    for e in opps:
        text, options = reference_prompt(S, world, arm, Q, 5, desc, e)
        assert hashlib.sha256(text.encode()).hexdigest() == e["llm"]["ps"]
        assert res["prompts"][e["llm"]["ps"]].encode() == text.encode()
        ix = e["llm"]["ix"]
        assert e["d"] == (options[ix] if ix is not None else None)       # no substitution for an unusable reply
        assert (e["r"] is None) == (ix is not None)


def test_endowment_custody_and_a_finite_budget(S, DC):
    arm = S.llm_arm("LLM-B", PROFILE)
    backend = Script()
    client, mgr = DC.endowment_custody(backend, PROFILE, budget=1)
    run = S.Run("symmetric", arm, None, 5, periods=2, client=client)
    from augment.manager import ModelAccess
    for a in run.model.agents:
        assert isinstance(a.cap("model"), ModelAccess) and a.endowment.has("decide")
        assert a.endowment.has("book") and not a.endowment.has("feed")
    assert not hasattr(client, "manager") and client.handle(0) is run.model.agents[0].cap("model")
    with pytest.raises(DC.InfrastructureInterrupt) as stop:                  # a trader's budget of 1 is exhausted
        run.run()
    att = stop.value.pending["att"]
    assert len(att) == 3 and all(x["kind"] == "rate-limited" for x in att)   # refused before the backend
    assert backend.calls == len({e["a"] for e in run.events if e["k"] == "opp"})   # one call per trader
    mgr.revoke(0)                                                            # the driver's manager revokes
    assert not run.model.agents[0].cap("model").ask("x").is_ok
    with pytest.raises(DC.CustodyError):
        DC.endowment_custody(Script(), PROFILE)                              # no budget and no opt-out: refused


def test_client_custody_and_a_missing_client_are_refused(S, DC):
    arm = S.llm_arm("LLM-A", PROFILE)
    with pytest.raises(ValueError, match="endowment custody"):
        S.Run("symmetric", arm, None, 5, client=DC.MediatedClient(Script(), PROFILE))
    with pytest.raises(ValueError, match="needs a client"):
        S.Run("symmetric", arm, None, 5)
    other = dict(PROFILE, slug="another")
    with pytest.raises(ValueError, match="profiles differ"):
        S.Run("symmetric", arm, None, 5, client=DC.endowment_custody(Script(), other, budget=5)[0])


def test_plain_and_tier_a_traders_hold_only_their_grants(S, DC):
    plain = S.Run("symmetric", "GD", None, 1)
    for a in plain.model.agents:
        assert not a.endowment.has("model") and not a.endowment.has("decide") and not a.endowment.has("rules")
    client, _ = DC.endowment_custody(Script(), PROFILE, budget=5)
    tier_a = S.Run("symmetric", S.llm_arm("LLM-A", PROFILE), None, 1, client=client)
    for a in tier_a.model.agents:
        assert a.endowment.has("rules") and not a.endowment.has("book") and not a.endowment.has("trade_count")


def test_a_journal_finalizes_by_replay_and_a_tampered_reply_is_caught(S, DC, J, tmp_path):
    arm = S.llm_arm("LLM-B", PROFILE)
    p = tmp_path / "run.jsonl"
    j = J.Journal(str(p))
    try:
        res = S.run_one("symmetric", arm, None, 2, periods=1, client=DC.endowment_custody(Script(fail={5}), PROFILE,
                                                                                        budget=10 ** 6)[0], journal=j)
    finally:
        j.close()
    fin, _state = J.finalize_journal(str(p))
    assert fin["trace_sha"] == res["trace_sha"] and fin["calls_this_session"] == 0
    ev = res["events"]
    k = next(i for i, e in enumerate(ev) if e["k"] == "opp" and e["llm"]["ix"] is not None)
    ev[k] = dict(ev[k], llm=dict(ev[k]["llm"], rp="garbage"))
    with pytest.raises(S.ReplayMismatch):
        S.replay_run(ev)


# ------------------------------------------------------------------------------------------------ no workarounds
DRIVER_SRC = (SIM / "ac_sim02.py").read_text()


def _code_only(src):
    """The source without docstrings or comments (the docstrings name the 0.1 workarounds they replace)."""
    tree = ast.parse(src)
    for node in ast.walk(tree):
        body = getattr(node, "body", None)
        if isinstance(body, list) and body and isinstance(body[0], ast.Expr) and \
                isinstance(getattr(body[0], "value", None), ast.Constant) and isinstance(body[0].value.value, str):
            node.body = body[1:] or [ast.Pass()]
    return ast.unparse(tree)


DRIVER_CODE = _code_only(DRIVER_SRC)


@pytest.mark.parametrize("pattern,what", [
    (r"__class__\s*=", "a class swap"),
    (r"__globals__|FunctionType|__code__", "a constructor rebuild"),
    (r"\._fills|\._settle\(|_oid\b|\._manager\b|\._book_qid", "a private read"),
    (r"\.best_(bid|ask)\s*=(?!=)|\.transactions\s*=(?!=)|\.transactions\.(append|clear)", "a direct book write"),
    (r"import ac_sim\b|zi_traders import .*ZIMarketModel", "the 0.1 driver or market model"),
])
def test_the_driver_has_none_of_the_01_workarounds(pattern, what):
    assert not re.search(pattern, DRIVER_CODE), what


def test_the_driver_reads_no_private_attribute_except_its_own():
    """No `_`-prefixed (non-dunder) attribute is read or written on anything but `self`."""
    bad = [(n.lineno, ast.unparse(n)) for n in ast.walk(ast.parse(DRIVER_SRC))
           if isinstance(n, ast.Attribute) and n.attr.startswith("_") and not n.attr.startswith("__")
           and not (isinstance(n.value, ast.Name) and n.value.id == "self")]
    assert bad == []


COPIED = ("grid_menu", "max_gains", "feasible_residual_gains", "competitive_interval", "canon",
          "stream_sha", "resolve_arm", "llm_arm", "run_measures", "describe", "summarize_runs", "_start_kwargs")


def _functions(src):
    return {n.name: ast.dump(n) for n in ast.parse(src).body if isinstance(n, ast.FunctionDef)}


def test_the_copied_helpers_are_ac_sims_code():
    mine, kevins = _functions(DRIVER_SRC), _functions((SIM / "ac_sim.py").read_text())
    for name in COPIED:
        assert mine[name] == kevins[name], name
    kev_run = next(n for n in ast.parse((SIM / "ac_sim.py").read_text()).body if getattr(n, "name", "") == "Run")
    exp = next(n for n in kev_run.body if getattr(n, "name", "") == "expected_transition")
    assert ast.dump(exp).replace("decorator_list=[Name(id='staticmethod', ctx=Load())]", "decorator_list=[]") \
        .split("body=")[1] == mine["expected_transition"].split("body=")[1]


def _method(src, cls, name):
    c = next(n for n in ast.parse(src).body if isinstance(n, ast.ClassDef) and n.name == cls)
    return next(n for n in c.body if isinstance(n, ast.FunctionDef) and n.name == name)


def _assigned(fn, target):
    return next(n.value for n in ast.walk(fn) if isinstance(n, ast.Assign) and len(n.targets) == 1
                and isinstance(n.targets[0], ast.Name) and n.targets[0].id == target)


def test_the_copied_methods_and_measures_are_ac_sims_code():
    """The per-opportunity decision measures (Run.decision_stats) and the period measures (the `out` dictionary of
    Run.end_period, computed in _pend here) are ac_sim.py's code, statement for statement."""
    kev, mine = (SIM / "ac_sim.py").read_text(), DRIVER_SRC
    assert ast.dump(_method(kev, "Run", "decision_stats")) == ast.dump(_method(mine, "Run", "decision_stats"))
    for target in ("out", "prices", "rem", "rv", "rc", "k", "qs", "val", "bad", "rmsd", "gains", "ledger", "tr"):
        a = ast.dump(_assigned(_method(kev, "Run", "end_period"), target))
        b = ast.dump(_assigned(_method(mine, "Run", "_pend"), target))
        assert a == b, target


def test_classify_reply_is_the_strict_parser(S):
    import augment.llm_choice as LC
    assert S.classify_reply is LC.classify_reply
    assert S.classify_reply("1", 3) == (1, None) and S.classify_reply("", 3) == (None, "empty")


# ------------------------------------------------------------------------------------------------ the 0.2 identity
def test_the_identity_names_the_driver_the_prompts_and_models_cda(S):
    from models.cda import exp1_prompt
    cid = S.CODE_ID
    assert cid["identity"] == "exp1-code-identity/0.2" and cid["framework_version"] == __import__("baseagent").__version__
    assert cid["prompts"] == exp1_prompt.PROMPTS_SHA256
    assert cid["driver"] == hashlib.sha256((SIM / "ac_sim02.py").read_bytes()).hexdigest()
    files = cid["framework_files"]
    for key in ("baseagent/markets/cda/model.py", "baseagent/markets/cda/strategies.py", "baseagent/markets/cda/information.py",
                "baseagent/markets/cda/exp1_prompt.py", "baseagent/markets/cda/market.py", "baseagent/markets/zi_traders.py", "baseagent/capability.py",
                "augment/manager.py", "augment/llm_choice.py", "augment/backends/openrouter.py",
                "baseagent/production/decider.py", "experiments/harness/llm_uniformity.json",
                "experiments/harness/uniformity_policy_pin.py"):
        assert files[key] == hashlib.sha256((ROOT / key).read_bytes()).hexdigest(), key
    assert any(k.startswith("augment/backends/snapshots/") for k in files)
    assert not any(k.endswith(".md") or "__pycache__" in k for k in files)


def test_the_identity_follows_the_imports(S):
    """The closure is computed from import statements, resolved to the loaded modules' files: a module that is not
    imported (baseagent/markets/cda/v15.py, augment/live_goose.py) is not in it, whatever directory it sits in."""
    from experiments.agenticcapital_production import identity as ID
    import models.cda.model as M
    files = ID.v02_closure(str(ROOT), start_files=(str(SIM / "ac_sim02.py"),), roots=S.PRODUCTION_ENTRY_POINTS)
    assert files["baseagent/markets/cda/model.py"] == os.path.realpath(M.__file__)
    assert files["baseagent/model.py"] == os.path.realpath(importlib.import_module("baseagent.model").__file__)
    assert "baseagent/markets/cda/v15.py" not in files and "augment/live_goose.py" not in files
    assert set(files) <= set(S.CODE_ID["framework_files"])


def test_a_framework_module_outside_the_repository_is_refused(tmp_path, monkeypatch):
    from experiments.agenticcapital_production import identity as ID
    with pytest.raises(RuntimeError, match="outside the repository"):
        ID.v02_closure(str(tmp_path), roots=("baseagent",))           # this checkout is outside that "repository"
    fake = tmp_path / "site-packages" / "strategies.py"; fake.parent.mkdir(); fake.write_text("")
    mod = importlib.util.module_from_spec(importlib.util.spec_from_file_location("models.cda.strategies", fake))
    monkeypatch.setitem(sys.modules, "models.cda.strategies", mod)      # as if loaded from an installed copy
    with pytest.raises(RuntimeError, match="outside the repository"):
        ID.v02_closure(str(ROOT), roots=("models.cda.strategies",))


def test_every_framework_module_a_run_imports_is_in_the_identity(tmp_path):
    """In a fresh process: import the driver, run a rule arm and a scripted LLM arm (journaled, finalized); every
    module then loaded from this repository is a file of the identity, or the driver itself."""
    code = f"""
import json, os, sys, hashlib
sys.path.insert(0, {str(SIM)!r})
import ac_sim02 as S
from experiments.agenticcapital_production import decider as DC, journal as J
S.run_one('symmetric', 'ZIP', 5, 1); S.run_one('steep', 'GD', None, 2)
import importlib.util
spec = importlib.util.spec_from_file_location('t31', {str(ROOT / "experiments/harness/t31_driver_acceptance.py")!r})
T = importlib.util.module_from_spec(spec); spec.loader.exec_module(T)
c, _ = DC.endowment_custody(T.Script(trading=True), {PROFILE!r}, budget=10**6)
p = os.path.join({str(tmp_path)!r}, 'journal.jsonl')
j = J.Journal(p)
try:
    S.run_one('symmetric', S.llm_arm('LLM-B', {PROFILE!r}), None, 1, periods=1, client=c, journal=j)
finally:
    j.close()
J.finalize_journal(p)
root = {str(ROOT)!r}
files = set(S.CODE_ID['framework_files'])
loaded = sorted(os.path.relpath(os.path.realpath(m.__file__), root) for m in list(sys.modules.values())
                if getattr(m, '__file__', None) and os.path.realpath(m.__file__).startswith(root + os.sep)
                and m is not T)
print(json.dumps({{'missing': [f for f in loaded if f not in files], 'loaded': len(loaded)}}))
"""
    r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, cwd=str(ROOT), timeout=300)
    assert r.returncode == 0, r.stderr[-2000:]
    out = json.loads(r.stdout.strip().splitlines()[-1])
    assert out["loaded"] > 20
    assert out["missing"] == ["Projects/AgenticCapital/experiment1/sim/ac_sim02.py"], out["missing"]


def test_a_changed_file_changes_the_identity_and_verification_refuses(tmp_path):
    from experiments.agenticcapital_production import identity as ID
    data = tmp_path / "data.json"; data.write_text("{}")
    sci = {"driver": "d", "prompts": "p", "config": "c"}
    a = ID.compose_v02(sci, str(tmp_path), data_files=(("x/data.json", str(data)),))
    data.write_text("{ }")
    b = ID.compose_v02(sci, str(tmp_path), data_files=(("x/data.json", str(data)),))
    assert a["framework_files"]["x/data.json"] != b["framework_files"]["x/data.json"]
    assert a["harness_head"] is None                                       # an untracked file: not verified
    with pytest.raises(RuntimeError, match="could not be verified"):
        ID.require_verified_v02(a, lambda: a)
    with pytest.raises(RuntimeError, match="changed since"):
        ID.require_verified_v02(dict(a, harness_head="abc"), lambda: dict(a, harness_head="abc", driver="x"))
    ID.require_verified_v02(dict(a, harness_head="abc"), lambda: dict(a, harness_head="abc"))
    with pytest.raises(RuntimeError, match="reserved"):
        ID.compose_v02(dict(sci, harness_head="x"), str(tmp_path))


def test_a_modified_driver_never_yields_a_verified_head(tmp_path):
    """@security condition 3: the driver, the prompts and the configuration are in the clean-tree check."""
    from experiments.agenticcapital_production import identity as ID
    git = ["git", "-C", str(tmp_path), "-c", "user.name=t", "-c", "user.email=t@example.invalid"]
    subprocess.run(git[:3] + ["init", "-q"], check=True)
    data = tmp_path / "data.json"; data.write_text("{}")
    drv = tmp_path / "driver.py"; drv.write_text("x = 1\n")
    subprocess.run(git + ["add", "data.json", "driver.py"], check=True)
    subprocess.run(git + ["commit", "-q", "-m", "t"], check=True)
    kw = dict(data_files=(("data.json", str(data)),), science_files=(str(drv),))
    assert ID.compose_v02({"driver": "d"}, str(tmp_path), **kw)["harness_head"]
    drv.write_text("x = 2\n")
    assert ID.compose_v02({"driver": "d"}, str(tmp_path), **kw)["harness_head"] is None


def test_paid_runs_on_the_02_driver_are_refused(S, monkeypatch, tmp_path):
    """@security condition 3: with the 0.2 driver bound, the 0.1 check refuses explicitly, and the paid path
    (llm_runner.require_verified -> identity.require_paid_v02, T5-1) refuses on the v15 configuration, which declares
    no framework commit, wheel or approval; so does the driver's own check."""
    from experiments.agenticcapital_production import identity as ID
    monkeypatch.setattr(ID, "CODE_ID", None)                           # no 0.1 identity in a 0.2 process
    with pytest.raises(RuntimeError, match="no 0.1 code identity"):
        ID.require_verified_harness()
    with pytest.raises(RuntimeError, match="refused until T5-1"):
        S.require_verified_harness()
    from experiments.agenticcapital_production import llm_runner as R
    co = R.Coordinator(str(tmp_path / "model"), PROFILE)

    class ProductionFactory:
        production = True

        def __call__(self):
            raise AssertionError("never reached")
    try:
        with pytest.raises(RuntimeError, match="refused until T5-1"):
            co.run_task(PROFILE, "core", "pilot", 1, ProductionFactory())
    finally:
        co.close() if hasattr(co, "close") else None


def test_write_stream_round_trips(S, tmp_path):
    res = S.run_one("symmetric", "TAKE", 5, 2)
    p = tmp_path / "s.jsonl.gz"
    S.write_stream(res["events"], str(p))
    back = [json.loads(x) for x in gzip.open(p, "rt")]
    assert back == res["events"] and S.stream_sha(back) == res["trace_sha"]


def test_the_01_identity_is_unchanged():
    from experiments.agenticcapital_production import identity as ID
    assert "models/cda/model.py" not in ID.HARNESS_FILES                 # 0.1 stays as recorded at v0.1.0
    assert ID.PARTS == {'science': ('ac_sim', 'prompts', 'config', 'sim_modules'),
                        'production': ('production_files',),
                        'harness': ('harness_commit', 'harness_head', 'harness_files')}


# ------------------------------------------------------------------------------------------------ models/cda
def test_models_cda_external_llm_access():
    from models.cda.model import CDAMarketModel
    sched = ([110, 103, 96], [10, 17, 24])

    class B:
        def answer(self, p): return "1"
    m = CDAMarketModel(sched, institution="kevin_cda", llm_agents=True, llm_access="external", seed=1)
    assert m._manager is None and not any(a.endowment.has("model") for a in m.agents)
    with pytest.raises(ValueError):
        CDAMarketModel(sched, institution="kevin_cda", llm_agents=True, llm_access="external", backend=B())
    with pytest.raises(ValueError):
        CDAMarketModel(sched, institution="kevin_cda", llm_agents=True, llm_access="external", llm_budget=3)
    with pytest.raises(ValueError):
        CDAMarketModel(sched, institution="kevin_cda", llm_access="both")
    with pytest.raises(ValueError):                                       # the default still fails closed
        CDAMarketModel(sched, institution="kevin_cda", llm_agents=True)
    granted = CDAMarketModel(sched, institution="kevin_cda", llm_agents=True, backend=B(), seed=1)
    assert all(a.endowment.has("model") for a in granted.agents)
