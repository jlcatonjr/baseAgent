"""Experiment 2's code identity and paid gate (P02): identity.EXP2_SCHEMA, compose_v02(schema=), require_approval's
`fields`/`extra_want`, identity.require_paid_exp2 and its llm_runner.require_verified branch.

Offline; no key, no network, no model call, no spend. No Experiment 1 record is read (D9): only this repository's
code, the Experiment 2 configuration skeleton and temporary files. The paid gate is exercised in a temporary git
checkout with a bare `origin` and a stand-in for the installed wheel, as tests/test_t51_prep.py does for the 0.2 gate.
"""
import hashlib
import json
import pathlib
import platform
import shutil
import subprocess
import sys
import types

import pytest

from augment.script import pin_for, registry
from baseagent.production import identity as ID

ROOT = pathlib.Path(__file__).resolve().parents[1]
SKELETON = ROOT / "Projects/AgenticCapital/experiment2/config/experiment2_v0.json"
COMMIT = "3b4306df15293c85344c0e0b022741018a280a50"
WHEEL = "366a59c573bc76bbc7231d7ff7a0af903e57cdf49fe1888c5ad7d5514f57c337"
ROLES = ["PI", "operator"]                       # X24 (Jim, 21 Nov 2026)
SCRIPT_HARNESS = ("augment/script/__init__.py", "augment/script/card.py", "augment/script/contract.py",
                  "augment/script/decide.py", "augment/script/extract.py", "augment/script/registry.py",
                  "augment/script/tools.py", "baseagent/markets/cda/script_trader.py",
                  "baseagent/markets/script_seams.py", "baseagent/script_mode.py")


def _git(repo, *args):
    subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@example.invalid", *args],
                   check=True, capture_output=True)


def _canon(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


# ---------------------------------------------------------------- the schema, the defaults, the closure
def test_the_0_1_lists_and_the_0_2_schema_are_unchanged():
    assert ID.V02_SCHEMA == "exp1-code-identity/0.2" and ID.EXP2_SCHEMA == "exp2-code-identity/0.1"
    assert ID.APPROVAL_FIELDS == ("item", "config_sha256", "framework_commit", "wheel_sha256", "simulation_code")
    assert ID.APPROVAL_FIELDS_EXP2 == ID.APPROVAL_FIELDS + ("card_pins", "python", "renderer",
                                                            "spend_cap_usd_per_run")
    assert set(ID.PARTS) == {"science", "production", "harness"}


def test_compose_v02_stamps_the_schema_it_is_given(tmp_path):
    sci = {"driver": "d" * 64}
    kw = dict(repo_root=str(ROOT), roots=("baseagent.markets.cda.model",))
    default = ID.compose_v02(sci, **kw)
    exp2 = ID.compose_v02(sci, **kw, schema=ID.EXP2_SCHEMA)
    assert default["identity"] == ID.V02_SCHEMA and exp2["identity"] == ID.EXP2_SCHEMA
    assert {k: v for k, v in default.items() if k != "identity"} == {k: v for k, v in exp2.items() if k != "identity"}
    with pytest.raises(RuntimeError, match="unknown identity schema"):
        ID.compose_v02(sci, **kw, schema="exp3")
    with pytest.raises(TypeError):
        ID.compose_v02(sci, str(ROOT), (), (), (), (), None, None, None, ID.EXP2_SCHEMA)   # keyword-only


def test_the_closure_holds_the_script_harness_files():
    closure = ID.v02_closure(str(ROOT), roots=("baseagent.markets.cda.model",))
    missing = [f for f in SCRIPT_HARNESS + ("augment/script/pins.py", "baseagent/markets/cda/strategies.py")
               if f not in closure]
    assert not missing


_COMPOSE = """
import json, sys
sys.path.insert(0, sys.argv[1])
from baseagent.production import identity as ID
assert ID.__file__.startswith(sys.argv[1]), ID.__file__
cid = ID.compose_v02({'driver': 'd' * 64}, sys.argv[1], roots=('baseagent.markets.cda.model',), schema=ID.EXP2_SCHEMA)
print(json.dumps(cid['framework_files'], sort_keys=True))
"""


# With test_the_gate_refuses_a_changed_identity_and_a_checkout below (a recomputed identity that differs is refused),
# this shows the acceptance item: a mutated harness file changes the Experiment 2 identity, and require_paid_exp2 refuses.
@pytest.mark.parametrize("victim", ["baseagent/markets/script_seams.py", "baseagent/markets/cda/strategies.py"])
def test_mutating_a_harness_file_in_a_copy_changes_the_exp2_identity(tmp_path, victim):
    tree = tmp_path / "tree"
    for pkg in ("baseagent", "augment"):
        shutil.copytree(ROOT / pkg, tree / pkg, ignore=shutil.ignore_patterns("__pycache__"))

    def files():
        r = subprocess.run([sys.executable, "-I", "-c", _COMPOSE, str(tree)], capture_output=True, text=True,
                           cwd=str(tmp_path), timeout=120)
        assert r.returncode == 0, r.stderr
        return json.loads(r.stdout)
    before = files()
    assert victim in before
    with open(tree / victim, "a") as f:
        f.write("\n# a mutation\n")
    after = files()
    assert [k for k in before if before[k] != after.get(k)] == [victim]


# ---------------------------------------------------------------- the paid gate
@pytest.fixture()
def staged(tmp_path, monkeypatch):
    """A temporary Experiment 2 checkout with a bare `origin`: config/experiment2_v1.json (the skeleton with every
    placeholder filled, no pending decision), committed and pushed, and a stand-in installed wheel. Returns
    (science, write_config, write_approval)."""
    exp, origin = tmp_path / "exp", tmp_path / "origin.git"
    for d in ("config", "plan"):
        (exp / d).mkdir(parents=True)
    registry.load(("baseagent.markets.script_seams",))
    spec = registry.get("cda.zi")
    c = json.loads(SKELETON.read_text())
    c.update(draft=False, pending_decisions=[], spend_cap_usd_per_run=5.0)
    c["harness"].update(commit=COMMIT, python=platform.python_version())
    c["harness"]["wheel"]["sha256"] = WHEEL
    c["harness"]["approval"]["signature_keys"] = {}
    c["script"].update(python=platform.python_version(),
                       pins={"zic-script": pin_for(spec, {"tools": False, "draws": "live"}).record(),
                             "zic-script-tool": pin_for(spec, {"tools": True, "draws": "live"}).record()})
    cfg = exp / "config/experiment2_v1.json"
    _git(tmp_path, "init", "-q", "--bare", str(origin))
    _git(exp, "init", "-q", "-b", "main")
    _git(exp, "remote", "add", "origin", str(origin))
    cid = {"identity": ID.EXP2_SCHEMA, "harness_head": COMMIT, "driver": "d" * 64,
           "framework_files": {"augment/script/card.py": "e" * 64}}
    sci = types.SimpleNamespace(CONFIG_PATH=str(cfg), CODE_ID=cid, compose_identity=lambda: dict(cid),
                                FRAMEWORK_SOURCE="installed")

    def write_config(**over):
        conf = json.loads(json.dumps(c))
        for k, v in over.items():
            if "." in k:
                a, b = k.split(".")
                conf[a][b] = v
            else:
                conf[k] = v
        cfg.write_text(json.dumps(conf))
        cid["config"] = hashlib.sha256(cfg.read_bytes()).hexdigest()
        _git(exp, "add", "config/experiment2_v1.json")
        _git(exp, "commit", "-q", "--allow-empty", "-m", "config")
        _git(exp, "push", "-q", "origin", "main")
        _git(exp, "fetch", "-q", "origin")
        return conf

    def write_approval(fields=ID.APPROVAL_FIELDS_EXP2, **over):
        conf = json.loads(cfg.read_text())
        full = dict(item="EXP2", config_sha256=cid["config"], framework_commit=COMMIT, wheel_sha256=WHEEL,
                    simulation_code=_canon(cid), card_pins=conf["script"]["pins"], python=platform.python_version(),
                    renderer=conf["script"]["renderer"], spend_cap_usd_per_run=conf["spend_cap_usd_per_run"])
        rec = {k: full[k] for k in fields}
        rec.update(date="2026-11-17", approvers=[{"name": n, "date": "2026-11-17"} for n in ROLES])
        rec.update(over)
        p = exp / "plan/EXP2-APPROVED.json"
        p.write_text(json.dumps(rec))
        _git(exp, "add", "plan/EXP2-APPROVED.json")
        _git(exp, "commit", "-q", "-m", "approval")
        _git(exp, "push", "-q", "origin", "main")
        _git(exp, "fetch", "-q", "origin")
        return p
    du = {"url": "file:///w/baseagent-x-py3-none-any.whl",
          "archive_info": {"hash": f"sha256={WHEEL}", "hashes": {"sha256": WHEEL}}}
    inst = ID.V02Installed(str(tmp_path / "site"), {}, du, COMMIT)
    monkeypatch.setattr(ID, "v02_installed", lambda name="baseagent": inst)
    write_config()
    return sci, write_config, write_approval


def test_the_gate_accepts_a_matching_exp2_approval(staged):
    sci, _, write_approval = staged
    write_approval()
    rec = ID.require_paid_exp2(sci)
    assert rec["provenance"] == "origin/main" and set(rec["card_pins"]) == {"zic-script", "zic-script-tool"}
    assert rec["template_pins"]["zic-script-tool"].tools and rec["template_pins"]["zic-script"].draws == "live"


def test_the_counted_configuration_is_still_refused_without_its_harness():
    """The battery freeze (E2-4, EP5, 28 Nov 2026) empties pending_decisions and fills the pins, the interpreter and
    the spend cap; the counts (E2-6, EP8) set `draft` false; v1.3.0 populates the harness block, and require_paid_exp2
    still refuses a synthetic/unverified test caller."""
    skel = json.loads(SKELETON.read_text())
    assert skel["draft"] is False and skel["pending_decisions"] == []
    assert set(skel["script"]["pins"]) == set(skel["cells"]) and skel["script"]["python"] == "3.12.7"
    assert all(p["tools"] is False and p["draws"] == "aligned" and len(p["template_sha256"]) == 64
               for p in skel["script"]["pins"].values())
    assert skel["spend_cap_usd_per_run"] == 7.5
    assert skel["harness"]["commit"] == "30f7c651b27a16f419ddab7f35e4378e0b95b754"
    assert skel["harness"]["wheel"]["sha256"] == "13a9a71b639dd947ab36e28cef1ad6ffa22e3d95c7d3b759e5e813d98a42b89d"
    assert skel["harness"]["python"] == "3.12.7"
    assert skel["harness"]["approval"]["required_approvers"] == ROLES
    assert skel["harness"]["approval"]["signature_keys"] == {}                       # D5-13: origin/main only
    cid = {"identity": ID.EXP2_SCHEMA, "config": hashlib.sha256(SKELETON.read_bytes()).hexdigest()}
    sci = types.SimpleNamespace(CONFIG_PATH=str(SKELETON), CODE_ID=cid, compose_identity=lambda: cid,
                                FRAMEWORK_SOURCE="installed")
    with pytest.raises(RuntimeError,
                       match=r"(paid runs need the interpreter|no approval artifact|does not match|origin/main|a checkout is refused)"):
        ID.require_paid_exp2(sci)


@pytest.mark.parametrize("over,match", [
    ({"draft": True}, "is a draft"),
    ({"draft": "no"}, "is a draft"),
    ({"pending_decisions": ["X1"]}, "open design decisions"),
    ({"pending_decisions": None}, "open design decisions"),
    ({"harness.commit": None}, "declares no framework commit"),
    ({"script.renderer": "0"}, "renderer"),
    ({"script.python": "3.0.0"}, "interpreter"),
    ({"harness.python": "3.0.0"}, "interpreter"),
    ({"script.pins": {}}, "empty"),
    ({"spend_cap_usd_per_run": None}, "spend_cap_usd_per_run"),
    ({"spend_cap_usd_per_run": 0}, "spend_cap_usd_per_run"),
    ({"spend_cap_usd_per_run": True}, "spend_cap_usd_per_run"),
])
def test_the_gate_refuses_each_configuration_fault(staged, over, match):
    sci, write_config, write_approval = staged
    write_config(**over)
    write_approval()
    with pytest.raises(RuntimeError, match=match):
        ID.require_paid_exp2(sci)


def test_the_gate_refuses_a_card_template_that_differs_from_its_pin(staged):
    sci, write_config, write_approval = staged
    conf = write_config()
    pins = json.loads(json.dumps(conf["script"]["pins"]))
    pins["zic-script"]["template_sha256"] = "0" * 64
    write_config(**{"script.pins": pins})
    write_approval()
    with pytest.raises(RuntimeError, match="card template differs"):
        ID.require_paid_exp2(sci)
    pins["zic-script"] = dict(conf["script"]["pins"]["zic-script"], tools=True)   # the options differ from the hash
    write_config(**{"script.pins": pins})
    write_approval()
    with pytest.raises(RuntimeError, match="card template differs"):
        ID.require_paid_exp2(sci)
    pins["zic-script"] = dict(conf["script"]["pins"]["zic-script"], draws="aligned")   # draws: a run parameter, pinned
    write_config(**{"script.pins": pins})                                              # in the record, not the hash
    write_approval()
    assert ID.require_paid_exp2(sci)["card_pins"]["zic-script"]["draws"] == "aligned"


def test_the_gate_refuses_another_interpreter_and_renderer(staged, monkeypatch):
    sci, _, write_approval = staged
    write_approval()
    monkeypatch.setattr(ID.platform, "python_version", lambda: "3.99.0")
    with pytest.raises(RuntimeError, match="interpreter"):
        ID.require_paid_exp2(sci)
    monkeypatch.undo()
    from augment.script import card as CARD
    monkeypatch.setattr(CARD, "RENDERER_VERSION", "2")
    with pytest.raises(RuntimeError, match="renderer"):
        ID.require_paid_exp2(sci)


def test_the_gate_refuses_an_experiment1_identity_and_approval(staged):
    sci, _, write_approval = staged
    write_approval(fields=ID.APPROVAL_FIELDS, item="T5-1")     # an Experiment 1 (T5-1) approval
    with pytest.raises(RuntimeError, match="does not match"):
        ID.require_paid_exp2(sci)
    exp1 = types.SimpleNamespace(**dict(vars(sci), CODE_ID=dict(sci.CODE_ID, identity=ID.V02_SCHEMA)))
    with pytest.raises(RuntimeError, match="Experiment 2 driver"):
        ID.require_paid_exp2(exp1)
    with pytest.raises(RuntimeError, match="0.2 driver"):          # and the 0.2 gate refuses an Experiment 2 identity
        ID.require_paid_v02(sci)


@pytest.mark.parametrize("over", [{"spend_cap_usd_per_run": 50.0}, {"card_pins": {}}, {"renderer": "0"},
                                  {"python": "3.0.0"}, {"item": "T5-1"}])
def test_the_gate_refuses_an_approval_that_does_not_bind_the_configuration(staged, over):
    sci, _, write_approval = staged
    write_approval(**over)
    with pytest.raises(RuntimeError, match="does not match"):
        ID.require_paid_exp2(sci)


def test_the_gate_refuses_a_changed_identity_and_a_checkout(staged, monkeypatch):
    sci, _, write_approval = staged
    write_approval()
    changed = types.SimpleNamespace(**dict(vars(sci), compose_identity=lambda: dict(
        sci.CODE_ID, framework_files={"augment/script/card.py": "f" * 64})))
    with pytest.raises(RuntimeError, match="changed since the driver was loaded"):
        ID.require_paid_exp2(changed)
    checkout = types.SimpleNamespace(**dict(vars(sci), FRAMEWORK_SOURCE="checkout"))
    with pytest.raises(RuntimeError, match="checkout is refused"):
        ID.require_paid_exp2(checkout)


@pytest.mark.parametrize("present", [["PI"], ["operator"], []])
def test_an_approval_missing_the_pi_or_the_operator_is_refused(staged, present):
    """X24 (Jim, 21 Nov 2026): the Experiment 2 approval needs both roles, the PI and the operator; one alone, or
    neither, is refused at the missing-approver check (identity.require_approval), before the approval's provenance."""
    sci, _, write_approval = staged
    write_approval(approvers=[{"name": n, "date": "2026-11-28"} for n in present])
    with pytest.raises(RuntimeError, match="lacks"):                 # the missing-approver branch, exactly
        ID.require_paid_exp2(sci)
    write_approval(approvers=[{"name": n, "date": "2026-11-28"} for n in present + ["co-investigator"]])
    with pytest.raises(RuntimeError, match="lacks"):
        ID.require_paid_exp2(sci)


def test_require_approval_fields_and_extra_want(staged):
    sci, _, write_approval = staged
    p = write_approval()
    kw = dict(item="EXP2", config_path=sci.CONFIG_PATH, required_approvers=ROLES, declared_commit=COMMIT,
              declared_wheel_sha256=WHEEL, simulation_code=_canon(sci.CODE_ID))
    assert ID.require_approval(str(p), **kw)["provenance"] == "origin/main"           # the defaults: today's check
    with pytest.raises(RuntimeError, match="no expected value"):
        ID.require_approval(str(p), **kw, fields=ID.APPROVAL_FIELDS_EXP2)
    with pytest.raises(RuntimeError, match="must include"):
        ID.require_approval(str(p), **kw, fields=("card_pins",))
    with pytest.raises(RuntimeError, match="may not override"):
        ID.require_approval(str(p), **kw, extra_want={"item": "T5-1"})
    with pytest.raises(TypeError):
        ID.require_approval(str(p), "EXP2")                                            # keyword-only


def test_require_verified_dispatches_an_exp2_driver(staged):
    """llm_runner.require_verified, run from its own source with a stand-in driver (importing llm_runner needs a bound
    Experiment 1 driver): an Experiment 2 identity reaches require_confirmatory_exp2 inside the confirmatory scope,
    require_pilot_exp2 inside the pilot scope, and is refused outside both (E2-12, @security condition 1); a 0.2 one
    reaches require_paid_v02."""
    import ast
    sci, _, _ = staged
    src = (ROOT / "baseagent/production/llm_runner.py").read_text()
    fn = next(n for n in ast.parse(src).body if isinstance(n, ast.FunctionDef) and n.name == "require_verified")
    stub = types.SimpleNamespace(V02_SCHEMA=ID.V02_SCHEMA, EXP2_SCHEMA=ID.EXP2_SCHEMA,
                                 require_paid_v02=lambda s: "v02", require_paid_exp2=lambda s: "exp2",
                                 require_pilot_exp2=lambda s: "pilot", require_confirmatory_exp2=lambda s: "conf",
                                 require_probe_exp2=lambda s: "probe", require_verified_harness=lambda: "0.1")
    ns = {"ID": stub, "science": lambda: sci}
    exec(compile(ast.Module([fn], []), "llm_runner.py", "exec"), ns)
    with pytest.raises(RuntimeError, match="built only by the planning pilot's, the confirmatory runner's or the "
                                           "throughput probe's"):
        ns["require_verified"]()
    sci.CONFIRMATORY_SCOPE = {"plan": {}}
    assert ns["require_verified"]() == "conf"
    sci.CONFIRMATORY_SCOPE, sci.PILOT_SCOPE = None, {"plan": {}}
    assert ns["require_verified"]() == "pilot"
    sci.PILOT_SCOPE, sci.PROBE_SCOPE = None, {"plan": {}}            # X27: the throughput probe's scope
    assert ns["require_verified"]() == "probe"
    sci.PROBE_SCOPE = None
    sci.CODE_ID["identity"] = ID.V02_SCHEMA
    assert ns["require_verified"]() == "v02"
