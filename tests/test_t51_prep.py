"""T5-1 preparation (draft for Kevin's and John's approval, D26): Experiment 1 re-pinned to baseAgent 0.2 (v0.2.3).

Offline; no key, no network, no model call (scripted backends only). Exposure rule (D9): only the saved control streams
(results/events_v15/*) are read.
  * the 0.2 science scripts (sim/screen02.py, sim/diagnostics02.py, sim/run_controls02.py) are the 0.1 scripts' code,
    function by function, apart from the declared naming and provenance changes; ac_sim02.state_prompt and legal_range
    are ac_sim.py's; state_prompt reproduces the prompts the 0.2 driver's own LLM traders render;
  * the draft configuration v16 differs from v15 only in its version line, its framework pin (`harness`, with the
    interpreter) and the per-trader budget (`llm.trader_budget_paid`);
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
import importlib.util
import json
import os
import pathlib
import platform
import subprocess
import sys
import types

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
EXP = ROOT / "Projects/AgenticCapital/experiment1"
SIM = EXP / "sim"
V15, V16 = EXP / "config/experiment1_v15.json", EXP / "config/experiment1_v16.json"
COMMIT = "3b4306df15293c85344c0e0b022741018a280a50"
WHEEL = "366a59c573bc76bbc7231d7ff7a0af903e57cdf49fe1888c5ad7d5514f57c337"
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


def acceptance_harness():
    """experiments/harness/t31_driver_acceptance.py (its scripted backend and PROFILE), loaded by path."""
    spec = importlib.util.spec_from_file_location("t31_driver_acceptance_t51",
                                                  ROOT / "experiments/harness/t31_driver_acceptance.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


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
    assert set(ab) - set(aa) == {"_N", "RECORD_01"}
    main = lambda src: next(n for n in ast.parse(src).body if isinstance(n, ast.If))   # noqa: E731
    # the 0.1 main block with exactly the two declared edits applied (the never_overwrite call; the log in OUT) must be
    # the 0.2 main block: any other difference fails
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
    T = acceptance_harness()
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
    pytest.importorskip("scipy")                    # the screen's statistics; CI's locked requirements carry no scipy
    import baseagent.production as PRODUCTION
    SC = PRODUCTION.science_module("screen")
    assert SC.__name__ == "screen02" and os.path.realpath(SC.__file__) == str(SIM / "screen02.py")
    monkeypatch.setattr(SC, "EVDIR", str(EXP / "results/events_v15"))
    prompts, shortfall = SC.select_prompts()
    assert prompts and len(prompts) + sum(3 - s["found"] for s in shortfall) == 240
    assert all(hashlib.sha256(p["text"].encode()).hexdigest() == p["ps"] for p in prompts)
    assert SC.cutoff(240) == 6


def test_diagnostics02_is_loaded_by_its_01_name(S):
    pytest.importorskip("scipy")
    import baseagent.production as PRODUCTION
    D = PRODUCTION.science_module("diagnostics")
    assert D.__name__ == "diagnostics02" and D.S is S
    assert D.consequence({"world": "symmetric"}, {"a": 0, "bk": [None, None, None, None]}, None) is None


# ------------------------------------------------------------------------------------------------ configuration v16
def test_v16_differs_from_v15_only_in_the_framework_pin_interpreter_and_budget():
    a, b = json.loads(V15.read_text()), json.loads(V16.read_text())
    assert list(a) == list(b)                                            # the same keys, in the same order
    assert sorted(k for k in a if a[k] != b[k]) == ["harness", "llm", "version"]
    la, lb = dict(a["llm"]), dict(b["llm"])                              # T5-1-c: only the per-trader budget
    assert lb.pop("trader_budget_paid") == 100 and "trader_budget_paid" not in la
    assert sorted(k for k in la if la[k] != lb[k]) == ["sampling_standard", "trader_budget"] and list(la) == list(lb)
    assert lb["sampling_standard"].startswith(la["sampling_standard"] + "; Crusoe (")   # one clause appended
    h = b["harness"]
    assert h["python"] == "3.11.15"                                      # T5-1-a
    assert (h["commit"], h["tag"], h["framework_version"]) == (COMMIT, "v0.2.3", "0.2.3")
    assert h["wheel"]["sha256"] == WHEEL and h["wheel"]["file"] == "baseagent-0.2.3-py3-none-any.whl"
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


def test_exp1_config_must_name_a_file_in_config():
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
    T = acceptance_harness()
    co = R.Coordinator(str(tmp_path / "model"), T.PROFILE)

    class ProductionFactory:
        production = True

        def __call__(self):
            raise AssertionError("never reached")
    try:
        with pytest.raises(RuntimeError, match="no approval artifact"):
            co.run_task(T.PROFILE, "core", "pilot", 1, ProductionFactory())
    finally:
        co.close()


def test_paid_path_refuses_on_v15(ID):
    cid = {"identity": ID.V02_SCHEMA, "config": hashlib.sha256(V15.read_bytes()).hexdigest(), "harness_head": COMMIT}
    sci = types.SimpleNamespace(CONFIG_PATH=str(V15), CODE_ID=cid, compose_identity=lambda: cid,
                                FRAMEWORK_SOURCE="installed")
    with pytest.raises(RuntimeError, match="refused until T5-1"):
        ID.require_paid_v02(sci)


def _git(repo, *args):
    subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@example.invalid", *args],
                   check=True, capture_output=True)


@pytest.fixture(scope="module")
def operator_key():
    """A throwaway Ed25519 key pair for the signed route (Jim's real key never leaves his machine)."""
    ed = pytest.importorskip("cryptography.hazmat.primitives.asymmetric.ed25519")
    from cryptography.hazmat.primitives import serialization
    priv = ed.Ed25519PrivateKey.generate()
    pem = priv.public_key().public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo)
    return priv, pem


@pytest.fixture()
def staged(tmp_path, ID, monkeypatch, operator_key):
    """A temporary experiment checkout with a bare `origin` (config/experiment1_v16.json naming a test verify key,
    committed and pushed) and a stand-in for the installed wheel: returns (science, write_approval, installed).
    write_approval(route=...) commits the artifact and then: 'origin' pushes it to origin/main; 'local' keeps the commit
    local; 'signed' keeps it local and signs it with the test operator key; 'none' does not commit."""
    import base64
    priv, pem = operator_key
    exp, origin = tmp_path / "exp", tmp_path / "origin.git"
    for d in ("config", "plan", "references/authorized-verify-keys"):
        (exp / d).mkdir(parents=True)
    (exp / "references/authorized-verify-keys/op.pub.pem").write_bytes(pem)
    c = json.loads(V16.read_text())
    c["harness"]["approval"]["signature_keys"] = {"test-op": {"path": "references/authorized-verify-keys/op.pub.pem",
                                                              "sha256": hashlib.sha256(pem).hexdigest()}}
    c["harness"]["python"] = platform.python_version()            # T5-1-a: the gate checks it; tests run on any
    cfg = exp / "config/experiment1_v16.json"
    cfg.write_text(json.dumps(c))
    _git(tmp_path, "init", "-q", "--bare", str(origin))
    _git(exp, "init", "-q", "-b", "main")
    _git(exp, "remote", "add", "origin", str(origin))
    _git(exp, "add", "config/experiment1_v16.json", "references/authorized-verify-keys/op.pub.pem")
    _git(exp, "commit", "-q", "-m", "v16")
    _git(exp, "push", "-q", "origin", "main")
    _git(exp, "fetch", "-q", "origin")
    cid = {"identity": ID.V02_SCHEMA, "config": hashlib.sha256(cfg.read_bytes()).hexdigest(), "harness_head": COMMIT,
           "driver": "d" * 64, "framework_files": {"baseagent/x.py": "e" * 64}}
    sci = types.SimpleNamespace(CONFIG_PATH=str(cfg), CODE_ID=cid, compose_identity=lambda: dict(cid),
                                FRAMEWORK_SOURCE="installed")
    du = {"url": "file:///w/baseagent-0.2.3-py3-none-any.whl",
          "archive_info": {"hash": f"sha256={WHEEL}", "hashes": {"sha256": WHEEL}}}
    inst = ID.V02Installed(str(tmp_path / "site"), {}, du, COMMIT)
    monkeypatch.setattr(ID, "v02_installed", lambda name="baseagent": inst)
    code = hashlib.sha256(json.dumps(cid, sort_keys=True, separators=(",", ":")).encode()).hexdigest()

    def write(route="origin", signer=None, **over):
        rec = dict(item="T5-1", config_sha256=cid["config"], framework_commit=COMMIT, wheel_sha256=WHEEL,
                   simulation_code=code, date="2026-10-20",
                   approvers=[{"name": n, "date": "2026-10-20"} for n in APPROVERS])
        rec.update(over)
        if route == "signed":
            sig = (signer or priv).sign(ID.approval_signed_bytes(rec))
            rec["signature"] = {"scheme": "ed25519", "key_id": "test-op", "value": base64.b64encode(sig).decode()}
        p = exp / "plan/T5-1-APPROVED.json"
        p.write_text(json.dumps(rec))
        if route != "none":
            _git(exp, "add", "plan/T5-1-APPROVED.json")
            _git(exp, "commit", "-q", "-m", "approval")
        if route == "origin":
            _git(exp, "push", "-q", "origin", "main")
            _git(exp, "fetch", "-q", "origin")
        return p
    return sci, write, inst


def test_the_gate_accepts_a_matching_approval_on_origin_main(ID, staged):
    sci, write, _ = staged
    write()
    rec = ID.require_paid_v02(sci)
    assert rec["item"] == "T5-1" and {a["name"] for a in rec["approvers"]} == set(APPROVERS)
    assert rec["provenance"] == "origin/main"


def test_the_gate_accepts_a_local_commit_signed_by_the_operator_key(ID, staged):
    sci, write, _ = staged
    write(route="signed")
    assert ID.require_paid_v02(sci)["provenance"] == "signature:test-op"


def test_the_gate_refuses_a_local_only_commit(ID, staged):
    """@security: a local commit is not proof of approval (any agent can commit locally)."""
    sci, write, _ = staged
    write(route="local")
    with pytest.raises(RuntimeError, match="a local commit is not proof"):
        ID.require_paid_v02(sci)


def test_the_gate_refuses_a_signature_by_a_key_only_a_local_commit_added(ID, staged, tmp_path):
    """The operator's ruling of 2026-11-23 (@security item 4): a key added by a local commit, with a configuration
    (also only local) naming it, cannot sign an approval; the key must be byte-identical on origin/main."""
    import base64
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    sci, write, _ = staged
    exp = pathlib.Path(sci.CONFIG_PATH).parents[1]
    mine = Ed25519PrivateKey.generate()
    pem = mine.public_key().public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo)
    (exp / "references/authorized-verify-keys/mine.pub.pem").write_bytes(pem)
    c = json.loads(pathlib.Path(sci.CONFIG_PATH).read_text())
    c["harness"]["approval"]["signature_keys"]["mine"] = {"path": "references/authorized-verify-keys/mine.pub.pem",
                                                          "sha256": hashlib.sha256(pem).hexdigest()}
    pathlib.Path(sci.CONFIG_PATH).write_text(json.dumps(c))
    sci.CODE_ID["config"] = hashlib.sha256(pathlib.Path(sci.CONFIG_PATH).read_bytes()).hexdigest()
    _git(exp, "add", "-A")
    _git(exp, "commit", "-q", "-m", "a local key")                  # never pushed
    code = hashlib.sha256(json.dumps(sci.CODE_ID, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    p = write(route="local", simulation_code=code)                  # everything else matches: only the key fails
    rec = json.loads(p.read_text())
    rec["signature"] = {"scheme": "ed25519", "key_id": "mine",
                        "value": base64.b64encode(mine.sign(ID.approval_signed_bytes(rec))).decode()}
    p.write_text(json.dumps(rec))
    _git(exp, "commit", "-q", "-am", "self-signed")
    with pytest.raises(RuntimeError, match="a local commit is not proof"):
        ID.require_paid_v02(sci)
    keys = exp / "references/authorized-verify-keys"
    good = str((keys / "op.pub.pem").resolve())
    assert ID._key_on_origin_main(str(exp), good) is True
    mine_path = str((keys / "mine.pub.pem").resolve())                             # committed locally, never pushed
    assert ID._key_on_origin_main(str(exp), mine_path) is False
    _git(exp, "branch", "origin/main")                    # a local branch named origin/main, holding the local key:
    assert ID._key_on_origin_main(str(exp), mine_path) is False   # the full ref refs/remotes/origin/main is read
    _git(exp, "branch", "-D", "origin/main")
    # @security conditions: a key elsewhere on origin/main is refused; so is a local branch named origin/main
    (exp / "elsewhere").mkdir()
    (exp / "elsewhere/op.pub.pem").write_bytes((keys / "op.pub.pem").read_bytes())
    _git(exp, "add", "-A")
    _git(exp, "commit", "-q", "-m", "a key elsewhere")
    _git(exp, "push", "-q", "origin", "HEAD:main")
    _git(exp, "fetch", "-q", "origin")
    assert ID._key_on_origin_main(str(exp), str((exp / "elsewhere/op.pub.pem").resolve())) is False
    (keys / "op.pub.pem").write_bytes(b"not the key")                               # the local copy, edited
    assert ID._key_on_origin_main(str(exp), good) is False
    assert ID._key_on_origin_main(str(exp), "/etc/hosts") is False                  # outside the checkout


def test_the_gate_refuses_a_bad_or_foreign_signature(ID, staged):
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    sci, write, _ = staged
    write(route="signed", signer=Ed25519PrivateKey.generate())       # signed by a key the configuration does not name
    with pytest.raises(RuntimeError, match="a local commit is not proof"):
        ID.require_paid_v02(sci)
    p = write(route="signed")
    rec = json.loads(p.read_text())
    rec["date"] = "2026-10-21"                                       # changed after signing
    p.write_text(json.dumps(rec))
    _git(p.parents[1], "commit", "-q", "-am", "edit")
    with pytest.raises(RuntimeError, match="a local commit is not proof"):
        ID.require_paid_v02(sci)


def test_the_gate_refuses_an_artifact_changed_after_it_reached_origin(ID, staged):
    sci, write, _ = staged
    write()                                                          # on origin/main
    write(route="local", date="2026-10-22")                          # then changed by a local commit
    with pytest.raises(RuntimeError, match="a local commit is not proof"):
        ID.require_paid_v02(sci)


def test_the_gate_refuses_a_last_commit_that_is_not_on_origin_main(ID, staged):
    """The same file content as on origin/main, but its last commit is local (removed and re-added): refused."""
    sci, write, _ = staged
    p = write()
    rel = "plan/T5-1-APPROVED.json"
    body = p.read_bytes()
    _git(p.parents[1], "rm", "-q", rel)
    _git(p.parents[1], "commit", "-q", "-m", "remove")
    p.parent.mkdir(exist_ok=True)                                    # git rm removed the emptied plan/
    p.write_bytes(body)
    _git(p.parents[1], "add", rel)
    _git(p.parents[1], "commit", "-q", "-m", "re-add")
    with pytest.raises(RuntimeError, match="a local commit is not proof"):
        ID.require_paid_v02(sci)


def test_v16_pins_the_committed_operator_verify_key():
    spec = json.loads(V16.read_text())["harness"]["approval"]["signature_keys"]["jim-operator-2026-10"]
    assert hashlib.sha256((ROOT / spec["path"]).read_bytes()).hexdigest() == spec["sha256"]


def test_a_production_client_cannot_be_built_without_the_gate(S, tmp_path):
    """@security: the production client factory runs the paid path's check, so a production client handed straight to
    the screen (screen02.run_screen(client_for(p)(), ...)) cannot skip it; fixture factories are not gated."""
    if (EXP / "plan/T5-1-APPROVED.json").exists():
        pytest.skip("an approval artifact exists in this checkout (created by the operator)")
    import baseagent.production as PRODUCTION
    from baseagent.production import llm_runner as R
    T = acceptance_harness()
    with pytest.raises(RuntimeError, match="no approval artifact"):
        R.client_for(T.PROFILE)()                  # the factory itself is gated, whatever entry point receives it
    assert R.client_for(T.PROFILE, transport=object()).production is False
    pytest.importorskip("scipy")
    SC = PRODUCTION.science_module("screen")
    with pytest.raises(RuntimeError, match="no approval artifact"):
        SC.run_screen(R.client_for(T.PROFILE)(), [], str(tmp_path / "screen.jsonl"))
    assert not (tmp_path / "screen.jsonl").exists()


def test_run_controls02_refuses_the_01_configuration(tmp_path):
    out = tmp_path / "o"
    env = dict(os.environ, EXP1_CONFIG="experiment1_v15.json")
    r = subprocess.run([sys.executable, str(SIM / "run_controls02.py"), "--out", str(out), "--seeds", "1"],
                       env=env, capture_output=True, text=True, timeout=300)
    assert r.returncode != 0 and "0.1 record's configuration version" in r.stderr + r.stdout
    assert not out.exists() or not any(out.iterdir())


def test_the_identity_hash_is_the_same_everywhere(S, ID, monkeypatch):
    """The approval's simulation_code (identity._canon_sha), the plans' and runs' code_sha (llm_runner.code_sha) and
    the driver's canonical JSON agree."""
    from baseagent.production import llm_runner as R
    monkeypatch.setattr(R, "S", S)          # llm_runner binds its simulation at import; another test module may have
                                            # imported it first with a stand-in bound
    want = hashlib.sha256(S.canon(S.CODE_ID).encode()).hexdigest()
    assert ID._canon_sha(S.CODE_ID) == want == R.code_sha()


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
    write(route="none")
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


# ------------------------------------------------------------------------------------------------ T5-1-a, T5-1-c
def test_the_gate_refuses_another_interpreter(ID, staged, monkeypatch):
    """T5-1-a (Kevin, 2026-10-13; D33): paid runs need exactly the interpreter v16 declares."""
    sci, write, _ = staged
    write("origin")
    ID.require_paid_v02(sci)                                             # the declared one (the fixture's own)
    monkeypatch.setattr(platform, "python_version", lambda: "3.99.0")
    with pytest.raises(RuntimeError, match="harness.python"):
        ID.require_paid_v02(sci)


def test_a_run_of_the_02_driver_gets_endowment_custody_with_the_v16_budget(S, monkeypatch):
    """T5-1-c (D31): the production factory's run client is an EndowedClient whose budget is v16's
    llm.trader_budget_paid (100); screens and diagnostics, which ask without a market, keep factory()."""
    from baseagent.production import llm_runner as R, decider as DC
    monkeypatch.setattr(R, "S", S)                  # llm_runner binds its driver at import; an earlier test may own it
    assert S.CUSTODY == "endowment" and R.run_trader_budget() == 100
    T = acceptance_harness()
    monkeypatch.setattr(R, "backend_for", lambda *a, **k: object())
    fac = R.client_for(T.PROFILE, transport=object())                   # a fixture factory: not gated
    c = fac.for_run()
    assert isinstance(c, DC.EndowedClient) and c.budget == 100 and c.budget_opt_out is None
    assert isinstance(fac(), DC.MediatedClient)


def test_a_production_run_client_is_gated_too(S, monkeypatch):
    if (EXP / "plan/T5-1-APPROVED.json").exists():
        pytest.skip("an approval artifact exists in this checkout (created by the operator)")
    from baseagent.production import llm_runner as R
    monkeypatch.setattr(R, "S", S)
    T = acceptance_harness()
    with pytest.raises(RuntimeError, match="no approval artifact"):
        R.client_for(T.PROFILE).for_run()


def test_a_run_budget_must_be_declared(S, monkeypatch):
    from baseagent.production import llm_runner as R, decider as DC
    monkeypatch.setattr(R, "S", S)
    llm = dict(S.CFG["llm"]); llm.pop("trader_budget_paid")
    monkeypatch.setitem(S.CFG, "llm", llm)
    with pytest.raises(DC.CustodyError):
        R.run_trader_budget()


def test_run_task_runs_the_02_driver_in_endowment_custody(S, monkeypatch, tmp_path):
    """The run path itself (Coordinator.run_task, through run_cell) takes the factory's run client: the journal's
    limits record the v16 per-trader budget, and the 0.2 driver (which refuses client custody) completes the run."""
    from baseagent.production import llm_runner as R, calllog as CL
    for mod, name, val in ((R, "S", S), (R, "CELLS", S.CFG["llm_cells"]), (CL, "S", S)):
        monkeypatch.setattr(mod, name, val)         # bound at import; an earlier test may have bound another driver
    T = acceptance_harness()
    monkeypatch.setattr(R, "backend_for", lambda *a, **k: T.Script())
    fac = R.client_for(T.PROFILE, transport=object())
    st = R.run_cell(T.PROFILE, "LS-B", "pilot", [1], fac, str(tmp_path), periods=1)
    assert st["status"] == "complete", st
    (jp,) = list(tmp_path.glob("*.journal.jsonl"))
    limits = [r for r in map(json.loads, jp.read_text().splitlines()) if r.get("j") == "limits"]
    assert limits and limits[0]["trader_budget"] == 100 and "trader_budget_opt_out" not in limits[0]


def test_a_borrowed_production_run_builder_cannot_run_as_a_fixture(S, monkeypatch, tmp_path):
    """@security (T5-1 custody review): a wrapper with no `production` mark that carries a production factory's
    `for_run` is refused as a fixture, and so is the EndowedClient it would build (its seal is seen through)."""
    from baseagent.production import llm_runner as R, calllog as CL
    from augment.backends import openrouter as OR
    for mod, name, val in ((R, "S", S), (R, "CELLS", S.CFG["llm_cells"]), (CL, "S", S)):
        monkeypatch.setattr(mod, name, val)
    T = acceptance_harness()
    real = R.client_for(T.PROFILE)
    wrapper = types.SimpleNamespace(for_run=real.for_run)
    assert R.is_production(wrapper)
    with pytest.raises(R.NonConforming):
        R.run_cell(T.PROFILE, "LS-B", "pilot", [1], wrapper, str(tmp_path), periods=1, fixture=True)
    if not (EXP / "plan/T5-1-APPROVED.json").exists():         # unlabelled: the run builder's own gate refuses first
        with pytest.raises((R.NonConforming, RuntimeError)):
            R.run_cell(T.PROFILE, "LS-B", "pilot", [2], wrapper, str(tmp_path / "u"), periods=1)
    assert not list(tmp_path.rglob("*.result.json"))
    be = types.SimpleNamespace(_transport=OR.curl_transport)
    from baseagent.production import decider as DC
    c, _ = DC.endowment_custody(be, T.PROFILE, budget=1)
    assert R.is_production(c)


# ------------------------------------------------------------------------------------------------ the Jev standard
def test_the_jev_profile_has_one_definition(S):
    """The decisions-only model's profile is defined once, in the driver (ac_sim02.jev_profile): the slug the
    production layer admits outside the manifest, no sampling settings, the configuration's instruction verbatim.
    The 0.2 tools and tests take it from there; none spells the slug or the instruction itself."""
    from baseagent.production import conformance as CF
    p = S.jev_profile()
    assert p == {"provider": "typesafe", "slug": S.JEV_SLUG, "temperature": None, "max_tokens": None,
                 "jev_instruction": S.CFG["llm"]["jev_instruction"]}
    assert S.JEV_SLUG in CF.DECLARED_OUTSIDE and CF.DECLARED_OUTSIDE[S.JEV_SLUG] == ("core",)
    for rel in ("experiments/harness/t51_run_model.py", "tests/test_t51_e2e.py"):
        text = (ROOT / rel).read_text()
        assert "'typesafe/jev-1.13'" not in text and '"typesafe/jev-1.13"' not in text, rel
        assert S.CFG["llm"]["jev_instruction"] not in text, rel
