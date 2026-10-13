"""T5-1 preparation (draft for Kevin's and John's approval, D26): Experiment 1 re-pinned to baseAgent 0.2.0.

Offline; no key, no network, no model call (scripted backends only). Exposure rule (D9): only the saved control streams
(results/events_v15/*) are read.
  * the 0.2 science scripts (sim/screen02.py, sim/diagnostics02.py, sim/run_controls02.py) are the 0.1 scripts' code,
    function by function, apart from the declared naming and provenance changes; ac_sim02.state_prompt and legal_range
    are ac_sim.py's; state_prompt reproduces the prompts the 0.2 driver's own LLM traders render;
  * the draft configuration v16 differs from v15 only in its version line and its framework pin (`harness`);
  * the identity wiring: the declared commit and wheel hash are read from the configuration; the science modules are in
    the identity; the production layer loads the 0.2 editions by their 0.1 names;
  * the gate: the paid path (llm_runner.require_verified -> identity.require_paid_v02) refuses on v15, refuses on v16
    without the approval artifact, and accepts (in a temporary git checkout, with a stand-in installed wheel) only when
    the artifact binds the configuration's SHA-256, the commit, the wheel hash and the identity's hash, names every
    required approver, and is committed; each mismatch is refused.
The run-level equivalence of run_controls02 with the 0.1 record (every row, stream and cell summary of a seed subset) is
sim/check_controls02_equivalence.py, whose result is cited in the draft amendment (spec/AMENDMENT-T5-1-0.2.0-draft.md).
"""
import ast
import gzip
import hashlib
import importlib
import json
import os
import pathlib
import subprocess
import sys
import types

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
EXP = ROOT / "Projects/AgenticCapital/experiment1"
SIM = EXP / "sim"
V15, V16 = EXP / "config/experiment1_v15.json", EXP / "config/experiment1_v16.json"
COMMIT = "a7815c5e5cab65c294b1aa6df76590128f8f5266"
WHEEL = "b83805d49b60b88fd384591b4f9538511c00f6743eb664ac1a8065f66ebea28c"
APPROVERS = ["Kevin Vallier", "John Schuler", "James Caton"]


@pytest.fixture(scope="module")
def S():
    """The 0.2 driver on the draft configuration v16, bound to the production layer for this module only."""
    import baseagent.production as PKG
    saved, before, env = PKG._SCIENCE, set(sys.modules), os.environ.get("EXP1_CONFIG")
    PKG._SCIENCE = None
    os.environ["EXP1_CONFIG"] = "experiment1_v16.json"
    sys.path.insert(0, str(SIM))
    try:
        yield importlib.import_module("ac_sim02")
    finally:
        for m in ("ac_sim02", "screen02", "diagnostics02"):
            sys.modules.pop(m, None)
        sys.path.remove(str(SIM))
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
def ID(S):
    from baseagent.production import identity
    return identity


# ------------------------------------------------------------------------------------------------ the 0.2 scripts
def _top(src):
    """{name: ast dump} of the top-level functions and classes."""
    return {n.name: ast.dump(n) for n in ast.parse(src).body if isinstance(n, (ast.FunctionDef, ast.ClassDef))}


def _assigns(src):
    out = {}
    for n in ast.parse(src).body:
        if isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name):
            out[n.targets[0].id] = ast.dump(n.value)
    return out


def _imports(src):
    return [ast.unparse(n) for n in ast.parse(src).body if isinstance(n, (ast.Import, ast.ImportFrom))]


@pytest.mark.parametrize("old,new", [("screen.py", "screen02.py"), ("diagnostics.py", "diagnostics02.py")])
def test_screen02_and_diagnostics02_are_the_01_code(old, new):
    a, b = (SIM / old).read_text(), (SIM / new).read_text()
    assert _top(a) == _top(b)                                            # every function and class, statement for statement
    assert _assigns(a) == _assigns(b)
    want = [x.replace("import ac_sim as S", "import ac_sim02 as S")
             .replace("import experiments.agenticcapital_production as PRODUCTION",
                      "import baseagent.production as PRODUCTION") for x in _imports(a)]
    assert _imports(b) == want                                          # only the driver and the packaged name differ


def test_run_controls02_is_the_01_code_but_for_naming_and_provenance():
    a, b = (SIM / "run_controls.py").read_text(), (SIM / "run_controls02.py").read_text()
    ta, tb = _top(a), _top(b)
    assert set(tb) - set(ta) == {"never_overwrite"}
    assert all(ta[k] == tb[k] for k in ta)                              # tuning, scoring, jobs, keys, final preconditions
    aa, ab = _assigns(a), _assigns(b)
    assert {k for k in aa if aa[k] != ab.get(k)} == {"VER", "PREV"}      # named after the configuration's version
    assert set(ab) - set(aa) == {"_N"}
    main = lambda src: next(n for n in ast.parse(src).body if isinstance(n, ast.If))   # noqa: E731
    src_a = ast.unparse(main(a)).replace(
        "frozen = final_preconditions() if FINAL else None\n",
        "frozen = final_preconditions() if FINAL else None\n    never_overwrite()\n").replace(
        "os.path.join(OUT if FINAL else S.ROOT, f'results_run_{TAG}.log')", "os.path.join(OUT, f'results_run_{TAG}.log')")
    assert src_a == ast.unparse(main(b))


def test_never_overwrite_stops_a_second_run(tmp_path):
    out = tmp_path / "o"
    out.mkdir()
    (out / "controls_v16.json").write_text("{}")
    env = dict(os.environ, EXP1_CONFIG="experiment1_v16.json")
    r = subprocess.run([sys.executable, str(SIM / "run_controls02.py"), "--out", str(out), "--seeds", "1"],
                       env=env, capture_output=True, text=True, timeout=300)
    assert r.returncode != 0 and "never overwritten" in r.stderr + r.stdout
    assert sorted(p.name for p in out.iterdir()) == ["controls_v16.json"]


def test_state_prompt_and_legal_range_are_ac_sims_code():
    kev, mine = _top((SIM / "ac_sim.py").read_text()), _top((SIM / "ac_sim02.py").read_text())
    for name in ("state_prompt", "legal_range"):
        assert mine[name] == kev[name], name


def test_state_prompt_reproduces_the_02_drivers_own_prompts(S):
    """The screen's and the diagnostic's renderer (ac_sim.py's state_prompt) gives, for every opportunity of a scripted
    LLM run, byte for byte the prompt the 0.2 driver's LLM trader rendered from its views (by hash), both orders."""
    from baseagent.production import decider as DC
    sys.path.insert(0, str(ROOT / "experiments/harness"))
    try:
        import t31_driver_acceptance as T
    finally:
        sys.path.remove(str(ROOT / "experiments/harness"))
    for label, world, Q, desc in (("LLM-B", "lopsided", 5, False), ("LLM-A", "symmetric", None, True),
                                  ("LLM-B-U", "steep", None, False)):
        client, _ = DC.endowment_custody(T.Script(trading=True), T.PROFILE, budget=10 ** 6)
        res = S.run_one(world, S.llm_arm(label, T.PROFILE), Q, 11, periods=2, descending=desc, client=client)
        start, opps = res["events"][0], [e for e in res["events"] if e["k"] == "opp"]
        assert opps
        for e in opps:
            text, _ = S.state_prompt(start, e, descending=desc)
            assert hashlib.sha256(text.encode()).hexdigest() == e["llm"]["ps"]


def test_screen02_selects_and_renders_from_recorded_control_states(S, monkeypatch):
    """screen02.select_prompts on the saved v15 control streams (the only states this test may read): every prompt is
    state_prompt's rendering of its recorded state under the stratum's tier, menu and cap, and its hash is recorded."""
    import baseagent.production as PRODUCTION
    SC = PRODUCTION.science_module("screen")
    assert SC.__name__ == "screen02" and os.path.realpath(SC.__file__) == str(SIM / "screen02.py")
    monkeypatch.setattr(SC, "EVDIR", str(EXP / "results/events_v15"))
    prompts, shortfall = SC.select_prompts()
    assert prompts and len(prompts) + sum(3 - s["found"] for s in shortfall) == 240
    assert all(hashlib.sha256(p["text"].encode()).hexdigest() == p["ps"] for p in prompts)
    assert SC.cutoff(240) == 6


def test_diagnostics02_is_loaded_by_its_01_name(S):
    import baseagent.production as PRODUCTION
    D = PRODUCTION.science_module("diagnostics")
    assert D.__name__ == "diagnostics02" and D.S is S
    assert D.consequence({"world": "symmetric"}, {"a": 0, "bk": [None, None, None, None]}, None) is None


# ------------------------------------------------------------------------------------------------ configuration v16
def test_v16_differs_from_v15_only_in_the_framework_pin():
    a, b = json.loads(V15.read_text()), json.loads(V16.read_text())
    assert list(a) == list(b)                                            # the same keys, in the same order
    assert sorted(k for k in a if a[k] != b[k]) == ["harness", "version"]
    h = b["harness"]
    assert (h["commit"], h["tag"], h["framework_version"]) == (COMMIT, "v0.2.0", "0.2.0")
    assert h["wheel"]["sha256"] == WHEEL and h["wheel"]["file"] == "baseagent-0.2.0-py3-none-any.whl"
    assert h["approval"]["path"] == "plan/T5-1-APPROVED.json" and h["approval"]["required_approvers"] == APPROVERS
    assert b["version"].startswith("v16 (DRAFT")


def test_the_driver_reads_its_declarations_from_the_configuration(S):
    assert S.CONFIG_PATH == str(V16)
    assert (S.DECLARED_COMMIT, S.DECLARED_WHEEL_SHA256) == (COMMIT, WHEEL)
    assert S.CODE_ID["config"] == hashlib.sha256(V16.read_bytes()).hexdigest()
    assert S.CODE_ID["sim_modules"] == {m: hashlib.sha256((SIM / m).read_bytes()).hexdigest()
                                        for m in ("screen02.py", "diagnostics02.py", "run_controls02.py")}
    src = (SIM / "ac_sim02.py").read_text()
    assert COMMIT not in src and WHEEL not in src                        # never hard-coded in the driver


def test_exp1_config_must_name_a_file_in_config(tmp_path):
    env = dict(os.environ, EXP1_CONFIG="../config/experiment1_v16.json")
    r = subprocess.run([sys.executable, "-c", "import ac_sim02"], cwd=str(SIM), env=env, capture_output=True, text=True)
    assert r.returncode != 0 and "EXP1_CONFIG must name" in r.stderr


# ------------------------------------------------------------------------------------------------ the gate
def test_paid_path_refuses_on_v16_without_the_approval_artifact(S, ID, tmp_path):
    if (EXP / "plan/T5-1-APPROVED.json").exists():
        pytest.skip("an approval artifact exists in this checkout (created by the operator)")
    with pytest.raises(RuntimeError, match="no approval artifact"):
        S.require_verified_harness()
    from baseagent.production import llm_runner as R
    with pytest.raises(RuntimeError, match="no approval artifact"):
        R.require_verified()                                             # the paid path reaches the 0.2 check
    sys.path.insert(0, str(ROOT / "experiments/harness"))
    try:
        import t31_driver_acceptance as T
    finally:
        sys.path.remove(str(ROOT / "experiments/harness"))
    co = R.Coordinator(str(tmp_path / "model"), T.PROFILE)

    class ProductionFactory:
        production = True

        def __call__(self):
            raise AssertionError("never reached")
    try:
        with pytest.raises(RuntimeError, match="no approval artifact"):
            co.run_task(T.PROFILE, "core", "pilot", 1, ProductionFactory())
    finally:
        co.close() if hasattr(co, "close") else None


def test_paid_path_refuses_on_v15(ID):
    cid = {"identity": ID.V02_SCHEMA, "config": hashlib.sha256(V15.read_bytes()).hexdigest(), "harness_head": COMMIT}
    sci = types.SimpleNamespace(CONFIG_PATH=str(V15), CODE_ID=cid, compose_identity=lambda: cid,
                                FRAMEWORK_SOURCE="installed")
    with pytest.raises(RuntimeError, match="refused until T5-1"):
        ID.require_paid_v02(sci)


def _git(repo, *args):
    subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@example.invalid", *args],
                   check=True, capture_output=True)


@pytest.fixture()
def staged(tmp_path, ID, monkeypatch):
    """A temporary experiment checkout (config/experiment1_v16.json, committed) and a stand-in for the installed wheel:
    returns (science, write_approval, installed)."""
    exp = tmp_path / "exp"
    (exp / "config").mkdir(parents=True)
    (exp / "plan").mkdir()
    cfg = exp / "config/experiment1_v16.json"
    cfg.write_bytes(V16.read_bytes())
    _git(exp, "init", "-q")
    _git(exp, "add", "config/experiment1_v16.json")
    _git(exp, "commit", "-q", "-m", "v16")
    cid = {"identity": ID.V02_SCHEMA, "config": hashlib.sha256(cfg.read_bytes()).hexdigest(), "harness_head": COMMIT,
           "driver": "d" * 64, "framework_files": {"baseagent/x.py": "e" * 64}}
    sci = types.SimpleNamespace(CONFIG_PATH=str(cfg), CODE_ID=cid, compose_identity=lambda: dict(cid),
                                FRAMEWORK_SOURCE="installed")
    du = {"url": "file:///w/baseagent-0.2.0-py3-none-any.whl",
          "archive_info": {"hash": f"sha256={WHEEL}", "hashes": {"sha256": WHEEL}}}
    inst = ID.V02Installed(str(tmp_path / "site"), {}, du, COMMIT)
    monkeypatch.setattr(ID, "v02_installed", lambda name="baseagent": inst)
    code = hashlib.sha256(json.dumps(cid, sort_keys=True, separators=(",", ":")).encode()).hexdigest()

    def write(commit=True, **over):
        rec = dict(item="T5-1", config_sha256=cid["config"], framework_commit=COMMIT, wheel_sha256=WHEEL,
                   simulation_code=code, date="2026-10-20",
                   approvers=[{"name": n, "date": "2026-10-20"} for n in APPROVERS])
        rec.update(over)
        p = exp / "plan/T5-1-APPROVED.json"
        p.write_text(rec if isinstance(rec, str) else json.dumps(rec))
        if commit:
            _git(exp, "add", "plan/T5-1-APPROVED.json")
            _git(exp, "commit", "-q", "-m", "approval")
        return p
    return sci, write, inst


def test_the_gate_accepts_a_matching_committed_approval(ID, staged):
    sci, write, _ = staged
    write()
    rec = ID.require_paid_v02(sci)
    assert rec["item"] == "T5-1" and {a["name"] for a in rec["approvers"]} == set(APPROVERS)


@pytest.mark.parametrize("over,match", [
    (dict(config_sha256="0" * 64), "does not match .*config_sha256"),
    (dict(framework_commit="0" * 40), "does not match .*framework_commit"),
    (dict(wheel_sha256="0" * 64), "does not match .*wheel_sha256"),
    (dict(simulation_code="0" * 64), "does not match .*simulation_code"),
    (dict(item="T5-2"), "does not match .*item"),
    (dict(approvers=[{"name": "Kevin Vallier", "date": "2026-10-20"}]), "lacks"),
    (dict(approvers=[{"name": n, "date": "soon"} for n in APPROVERS]), "approvers as a list"),
    (dict(date="tomorrow"), "no ISO date"),
])
def test_the_gate_refuses_each_mismatch(ID, staged, over, match):
    sci, write, _ = staged
    write(**over)
    with pytest.raises(RuntimeError, match=match):
        ID.require_paid_v02(sci)


def test_the_gate_refuses_an_uncommitted_or_malformed_artifact(ID, staged):
    sci, write, _ = staged
    write(commit=False)
    with pytest.raises(RuntimeError, match="tracked and unmodified"):
        ID.require_paid_v02(sci)
    (pathlib.Path(sci.CONFIG_PATH).parents[1] / "plan/T5-1-APPROVED.json").write_text("{not json")
    with pytest.raises(RuntimeError, match="not valid JSON"):
        ID.require_paid_v02(sci)


def test_the_gate_refuses_a_wrong_wheel_a_checkout_and_a_changed_identity(ID, staged, monkeypatch):
    sci, write, inst = staged
    write()
    bad = inst._replace(direct_url={"archive_info": {"hashes": {"sha256": "0" * 64}}})
    monkeypatch.setattr(ID, "v02_installed", lambda name="baseagent": bad)
    with pytest.raises(RuntimeError, match="not the declared one"):
        ID.require_paid_v02(sci)                                         # direct_url archive_info.hashes.sha256
    monkeypatch.setattr(ID, "v02_installed", lambda name="baseagent": inst._replace(commit="f" * 40))
    with pytest.raises(RuntimeError, match="names commit"):
        ID.require_paid_v02(sci)
    monkeypatch.setattr(ID, "v02_installed", lambda name="baseagent": inst)
    sci.FRAMEWORK_SOURCE = "checkout"
    with pytest.raises(RuntimeError, match="a checkout is refused"):
        ID.require_paid_v02(sci)
    sci.FRAMEWORK_SOURCE = "installed"
    sci.compose_identity = lambda: dict(sci.CODE_ID, driver="0" * 64)
    with pytest.raises(RuntimeError, match="changed since the driver was loaded"):
        ID.require_paid_v02(sci)


def test_the_gate_refuses_a_changed_configuration_and_an_approval_path_outside(ID, staged):
    sci, write, _ = staged
    write()
    cfg = pathlib.Path(sci.CONFIG_PATH)
    cfg.write_text(cfg.read_text() + " ")
    with pytest.raises(RuntimeError, match="configuration changed"):
        ID.require_paid_v02(sci)
    c = json.loads(V16.read_text())
    c["harness"]["approval"]["path"] = "../../elsewhere.json"
    cfg.write_text(json.dumps(c))
    sci.CODE_ID["config"] = hashlib.sha256(cfg.read_bytes()).hexdigest()
    with pytest.raises(RuntimeError, match="outside the experiment"):
        ID.require_paid_v02(sci)


def test_require_verified_v02_declarations(ID):
    cid = {"harness_head": COMMIT, "x": 1}
    du = {"archive_info": {"hashes": {"sha256": WHEEL}}}
    inst = ID.V02Installed("/nowhere", {}, du, COMMIT)
    ID.require_verified_v02(cid, lambda: cid)                            # T3-1 behaviour, unchanged
    ID.require_verified_v02(cid, lambda: cid, declared_commit=COMMIT, declared_wheel_sha256=WHEEL, installed=inst)
    for kw, match in ((dict(declared_commit=COMMIT[:12]), "full 40-character"),
                      (dict(declared_commit="0" * 40), "not the declared commit"),
                      (dict(declared_wheel_sha256=WHEEL, installed=inst), "without its commit"),
                      (dict(declared_commit=COMMIT, declared_wheel_sha256=WHEEL), "a checkout is refused"),
                      (dict(declared_commit=COMMIT, declared_wheel_sha256="0" * 64, installed=inst), "not the declared one")):
        with pytest.raises(RuntimeError, match=match):
            ID.require_verified_v02(cid, lambda: cid, **kw)


def test_saved_v15_control_streams_carry_the_recorded_01_identity():
    """The recorded-identity substitution of the equivalence check uses the 0.1 identity of the saved control streams."""
    V = json.loads((ROOT / "docs/specs/cda-v15-vectors/vectors.json").read_text())
    s = V["saved_streams"][0]
    with gzip.open(ROOT / s["file"], "rt") as f:
        start = json.loads(f.readline())
    assert start["code"] == V["recorded_code_identity"]
