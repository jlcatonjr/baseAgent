"""T2-8: the 0.2 public surface for the double-auction pathway (docs/specs/baseagent-api-0.2.request.md).

One test group per surface (§2): the packaged market (`baseagent.markets`), the decision protocol
(`augment.llm_choice` in `augment.__all__`), the sealed-backend recipe (`augment.sealed`), the packaged production layer
(`baseagent.production`). Also: the PEP 420 guard (§3.2), the old import paths as aliases of the same module objects, and
the tutorial's imports against STABILITY.md (gate 4). The gateway client protocol is tests/test_gateway_client.py; the
wheel's contents are tests/test_api_lite.py::test_offline_wheel_contents.
"""
import json
import os
import pathlib
import re
import subprocess
import sys
import textwrap

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
STABILITY = (ROOT / "STABILITY.md").read_text()


# ------------------------------------------------------------------------------------------ surface 1: the market
def test_market_documented_names_exist():
    from baseagent.markets import cda, zi_traders
    from baseagent.markets.cda import (capabilities, exp1_prompt, information, institutions, market, model,
                                       strategies, v15)
    assert cda.CDAMarketModel is model.CDAMarketModel and cda.__all__ == ["CDAMarketModel"]
    for mod, names in [
        (zi_traders, "Market MarketHandle ZITrader LLMTrader ZIMarketModel competitive_equilibrium"),
        (strategies, "STRATEGY_NAMES ZIP_PUBLISHED CDATrader make_strategy grid_menu settle"),
        (institutions, "INSTITUTIONS clear_call CallResult"),
        (market, "ObservedMarket ShoutEvent"), (capabilities, "ShoutFeed"),
        (information, "mint mint_exp1 render_information TREATMENT_STRINGS EXP1_TREATMENTS ALL_TREATMENTS "
                      "InformedLLMTrader"),
        (exp1_prompt, "render_prompt prompt_inputs renderer PROMPTS_SHA256"),
        (v15, "run canonical_sha recorded_sha resolve_arm WORLDS ARMS")]:
        for n in names.split():
            assert hasattr(mod, n), f"{mod.__name__}.{n}"
    assert strategies.STRATEGY_NAMES == ("ZI-C", "ZI-U", "TAKE", "ZIP", "GD")
    assert institutions.INSTITUTIONS == ("harness", "kevin_cda", "call")


def test_market_v15_reproduces_a_recorded_stream_from_the_packaged_path():
    from baseagent.markets.cda import v15
    vec = json.loads((ROOT / "docs/specs/cda-v15-vectors/vectors.json").read_text())
    s = vec["saved_streams"][0]
    ev = v15.run(s["world"], s["arm"], s["Q"], s["seed"], s["grid_step"])
    assert ev[0]["k"] == "start" and ev[0]["code"] is None
    assert v15.canonical_sha(ev) == s["canonical_sha"]
    assert v15.recorded_sha(ev, vec["recorded_code_identity"]) == s["trace_sha"]


def test_market_plain_model_grants_no_model_access():
    from augment.manager import ModelAccess
    from baseagent.markets.cda import CDAMarketModel
    m = CDAMarketModel(institution="kevin_cda", strategies="ZI-C", seed=1)
    m.run(periods=2)
    assert m.agents
    assert not any(isinstance(a.endowment.get(n), ModelAccess) for a in m.agents for n in a.endowment.names())
    # the plain path never imports the augmented tier
    code = ("import sys; from baseagent.markets.cda import CDAMarketModel; "
            "CDAMarketModel(institution='kevin_cda', strategies='ZI-C', seed=1).run(periods=1); "
            "print('augment.manager' in sys.modules)")
    r = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr
    assert r.stdout.strip() == "False"


def test_market_llm_tier_without_a_backend_is_refused():
    from baseagent.markets.cda import CDAMarketModel
    with pytest.raises(ValueError, match="no backend"):
        CDAMarketModel(institution="kevin_cda", strategies="ZI-C", seed=1, llm_agents=1)


# ------------------------------------------------------------------------------------------ old paths: aliases
@pytest.mark.parametrize("old,new", [
    ("models.zi_traders", "baseagent.markets.zi_traders"),
    ("models.cda", "baseagent.markets.cda"),
    ("models.cda.model", "baseagent.markets.cda.model"),
    ("models.cda.v15", "baseagent.markets.cda.v15"),
    ("models.cda.information", "baseagent.markets.cda.information"),
    ("models.cda.exp1_prompt", "baseagent.markets.cda.exp1_prompt"),
    ("experiments.agenticcapital_production", "baseagent.production"),
    ("experiments.agenticcapital_production.decider", "baseagent.production.decider"),
    ("experiments.agenticcapital_production.identity", "baseagent.production.identity"),
    ("experiments.agenticcapital_production.journal", "baseagent.production.journal"),
])
def test_old_import_paths_are_the_same_module_objects(old, new):
    code = textwrap.dedent(f"""
        import importlib, sys
        a = importlib.import_module({old!r}); b = importlib.import_module({new!r})
        assert a is b, (a, b)
        assert b.__name__ == {new!r} and b.__spec__.name == {new!r}
        assert sys.modules[{old!r}] is b
        # the other order too, in the same process: no second copy
        assert importlib.import_module({old!r}) is b
        print("ok")
    """)
    for first in (old, new):        # whichever path is imported first, one module object
        pre = f"import importlib; importlib.import_module({first!r})\n"
        r = subprocess.run([sys.executable, "-c", pre + code], cwd=ROOT, capture_output=True, text=True, timeout=120)
        assert r.returncode == 0 and r.stdout.strip() == "ok", r.stderr


def test_from_import_through_the_old_path_binds_the_packaged_class():
    from baseagent.markets.cda.model import CDAMarketModel as New
    from models.cda.model import CDAMarketModel as Old
    from models.cda import CDAMarketModel as Old2
    assert Old is New is Old2


def test_a_missing_module_under_an_old_path_is_still_an_import_error():
    with pytest.raises(ModuleNotFoundError):
        __import__("models.cda.no_such_module")
    with pytest.raises(ModuleNotFoundError):
        __import__("experiments.agenticcapital_production.no_such_module")


def test_zi_traders_still_runs_as_a_script_from_its_old_path():
    r = subprocess.run([sys.executable, str(ROOT / "models" / "zi_traders.py")], cwd=ROOT / "tests",
                       capture_output=True, text=True, timeout=300)
    assert r.returncode == 0, r.stderr
    assert r.stdout.strip()


# ------------------------------------------------------------------------------------------ PEP 420 guard (§3.2)
def test_no_top_level_models_package():
    assert not (ROOT / "models" / "__init__.py").exists()
    assert not (ROOT / "experiments" / "__init__.py").exists()
    assert not (ROOT / "baseagent" / "models").exists()


def _clone(tmp_path):
    """A stand-in for Experiment 1's 0.1 nested clone: a `models/` namespace portion with its own zi_traders."""
    clone = tmp_path / "clone"
    (clone / "models").mkdir(parents=True)
    (clone / "models" / "zi_traders.py").write_text("MARK = 'the 0.1 clone'\n")
    return clone


def test_pep420_nested_clone_wins_over_the_checkout(tmp_path):
    clone = _clone(tmp_path)
    # Experiment 1's 0.1 driver puts its clone FIRST on sys.path; the 0.2 checkout (with its alias) is also present.
    code = textwrap.dedent(f"""
        import sys
        sys.path[:0] = [{str(clone)!r}, {str(ROOT)!r}]
        import baseagent.markets.cda, baseagent.production    # importing the packaged code first must not matter
        import models.zi_traders as Z
        assert Z.MARK == 'the 0.1 clone', Z.__file__
        assert Z.__file__.startswith({str(clone)!r})
        assert not hasattr(sys.modules['models'], '__file__') or sys.modules['models'].__file__ is None
        print('ok')
    """)
    r = subprocess.run([sys.executable, "-I", "-c", code], cwd=tmp_path, capture_output=True, text=True, timeout=120)
    assert r.returncode == 0 and r.stdout.strip() == "ok", r.stderr


@pytest.mark.parametrize("pre", ["", "import baseagent", "import experiments.agenticcapital_production",
                                 "import baseagent.markets.zi_traders, baseagent.production.identity"])
def test_pep420_clone_first_on_the_path_wins_whatever_was_imported_before(tmp_path, pre):
    """The clone comes FIRST on sys.path (as Experiment 1's 0.1 driver puts it), the 0.2 checkout after it, and the
    packaged code or a 0.2 shim outside `models` was imported first: `models.zi_traders` is still the clone's.
    (Imports through the `models.*` shims themselves must not share a process with a 0.1 run: STABILITY.md.)"""
    clone = _clone(tmp_path)
    code = textwrap.dedent(f"""
        import sys
        sys.path[:0] = [{str(clone)!r}, {str(ROOT)!r}]
        {pre}
        import models.zi_traders as Z
        assert Z.MARK == 'the 0.1 clone' and Z.__file__.startswith({str(clone)!r}), Z.__file__
        assert sys.modules['models'].__path__[0].startswith({str(clone)!r})
        print('ok')
    """)
    r = subprocess.run([sys.executable, "-I", "-c", code], cwd=tmp_path, capture_output=True, text=True, timeout=120)
    assert r.returncode == 0 and r.stdout.strip() == "ok", r.stderr


def test_pep420_installed_package_alone_provides_no_models(tmp_path):
    """With only the packaged code importable (a stand-in for site-packages: copies of baseagent/ and augment/),
    `models` resolves to the clone alone, and importing the market and the production layer adds no `models`."""
    import shutil
    site = tmp_path / "site"
    ignore = shutil.ignore_patterns("__pycache__", "*.pyc")
    for d in ("baseagent", "augment"):
        shutil.copytree(ROOT / d, site / d, ignore=ignore)
    clone = _clone(tmp_path)
    code = textwrap.dedent(f"""
        import sys
        sys.path[:0] = [{str(site)!r}]
        import baseagent.markets.cda.v15, baseagent.production.identity, augment.sealed, augment.gateway_client
        assert 'models' not in sys.modules and 'experiments' not in sys.modules, sorted(sys.modules)
        sys.path.insert(0, {str(clone)!r})
        import models.zi_traders as Z
        assert Z.MARK == 'the 0.1 clone' and list(sys.modules['models'].__path__) == [{str(clone / 'models')!r}]
        print('ok')
    """)
    r = subprocess.run([sys.executable, "-I", "-c", code], cwd=tmp_path, capture_output=True, text=True, timeout=120)
    assert r.returncode == 0 and r.stdout.strip() == "ok", r.stderr


# ------------------------------------------------------------------------------------------ surface 2: llm_choice
DECISION_NAMES = ("llm_choice", "Choice", "request_choice", "request_value", "classify_reply", "parse_index",
                  "parse_int_in_range", "encode_choices", "tally_decisions", "SUBSTITUTE", "NO_QUOTE")


def test_llm_choice_is_in_augment_all():
    import augment
    from augment import llm_choice
    for n in DECISION_NAMES:
        assert n in augment.__all__ and hasattr(augment, n), n
    assert augment.request_choice is llm_choice.request_choice and augment.NO_QUOTE == "no_quote"
    assert augment.SUBSTITUTE == "default"


class _Cap:
    """A duck-typed model capability returning a fixed answer (or raising)."""
    def __init__(self, answer):
        self.answer = answer

    def ask(self, prompt):
        if isinstance(self.answer, Exception):
            raise self.answer
        from augment import Ask
        return Ask.ok(self.answer)


@pytest.mark.parametrize("answer,value,by,reason", [
    ("1", "b", "llm", "ok"), ("9", "z", "default", "unparseable-or-refused"),
    ("I pick 1", "z", "default", "unparseable-or-refused"), (RuntimeError("x"), "z", "default", "exception")])
def test_request_choice_substitute_mode(answer, value, by, reason):
    from augment import request_choice
    ch = request_choice(_Cap(answer), ["a", "b", "c"], str, default=lambda: "z")
    assert (ch.value, ch.decided_by, ch.reason) == (value, by, reason)


@pytest.mark.parametrize("answer,value,by,reason", [
    ("2", "c", "llm", "ok"), ("", None, "none", "empty"), ("7", None, "none", "out_of_range"),
    ("two", None, "none", "unparseable"), (RuntimeError("x"), None, "none", "exception")])
def test_request_choice_no_quote_mode(answer, value, by, reason):
    from augment import NO_QUOTE, request_choice
    ch = request_choice(_Cap(answer), ["a", "b", "c"], str, on_unusable=NO_QUOTE)
    assert (ch.value, ch.decided_by, ch.reason) == (value, by, reason)


def test_request_choice_no_quote_mediated_error_is_the_reason():
    from augment import NO_QUOTE, CapabilityManager, request_choice
    mgr = CapabilityManager(object())
    cap = mgr.grant("t1", budget=0)
    ch = request_choice(cap, ["a", "b"], str, on_unusable=NO_QUOTE)
    assert (ch.value, ch.decided_by, ch.reason) == (None, "none", "rate-limited")


def test_classify_reply_and_request_value():
    from augment import classify_reply, request_value
    assert classify_reply("3", 5) == (3, None)
    assert classify_reply("  ", 5) == (None, "empty")
    assert classify_reply("5", 5) == (None, "out_of_range")
    assert classify_reply(None, 5) == (None, "unparseable")
    assert classify_reply("9" * 5000, 5) == (None, "out_of_range")
    v = request_value(_Cap("42"), 10, 50, default=lambda: 10)
    assert (v.value, v.decided_by) == (42, "llm")
    v = request_value(_Cap("99"), 10, 50, default=lambda: 10)
    assert (v.value, v.decided_by, v.reason) == (10, "default", "out-of-range")


# ------------------------------------------------------------------------------------------ surface 3: sealed recipe
def _manifest_entry():
    m = json.loads((ROOT / "experiments/harness/llm_uniformity.json").read_text())
    e = next(x for x in m["models"] if x["backend"] == "chat")
    return m, e


def test_sealed_recipe_rebuilds_a_manifest_entry_offline(monkeypatch):
    from augment import sealed
    monkeypatch.delenv("CI", raising=False)
    manifest, e = _manifest_entry()
    frozen = sealed.freeze_profile(e["profile"])
    assert frozen == e["profile"] and frozen is not e["profile"]
    assert sealed.profile_sha256(frozen) == sealed.profile_sha256(json.loads(json.dumps(e["profile"])))

    def refuse(*a, **k):
        raise AssertionError("no network in tests")
    be = sealed.sealed_backend(frozen, kind="chat", transport=refuse)
    assert be.params_digest == e["params_digest"] and be.context_digest == e["context_digest"]
    assert sealed.assert_session(be, manifest, e["model"], e["condition"]) == {
        "params_digest": e["params_digest"], "context_digest": e["context_digest"]}
    with pytest.raises(sealed.UniformityError):
        sealed.assert_session(sealed.ScriptedBackend(["1"], params_digest="x", context_digest="y"), manifest,
                              e["model"], e["condition"])


def test_sealed_recipe_manifest_check_uses_the_policy_pin():
    from augment import sealed
    sys.path.insert(0, str(ROOT))
    from experiments.harness.uniformity_policy_pin import APPROVED_POLICY_SHA256
    v = sealed.check_manifest(ROOT / "experiments/harness/llm_uniformity.json",
                              approved_policy_sha256=APPROVED_POLICY_SHA256)
    assert v["ok"], v["failures"][:3]
    bad = sealed.check_manifest(ROOT / "experiments/harness/llm_uniformity.json", approved_policy_sha256="0" * 64)
    assert not bad["ok"]
    assert sealed.check_manifest("/nonexistent/manifest.json")["ok"] is False


def test_sealed_backend_refuses_in_ci_without_a_transport(monkeypatch):
    from augment import sealed
    _m, e = _manifest_entry()
    monkeypatch.setenv("CI", "true")
    with pytest.raises(sealed.SealedBackendRefused):
        sealed.sealed_backend(e["profile"])
    with pytest.raises(sealed.SealedBackendRefused):
        sealed.sealed_backend(e["profile"], kind="nope", transport=lambda *a, **k: None)
    with pytest.raises(sealed.ProfileMismatch):
        sealed.sealed_backend(dict(e["profile"], not_a_key=1), transport=lambda *a, **k: None)


def test_scripted_backend_behind_the_manager():
    from augment import CapabilityManager, NO_QUOTE, request_choice
    from augment.sealed import ScriptedBackend
    be = ScriptedBackend(["1", ValueError("boom"), "x"], meta={"tokens": 3})
    mgr = CapabilityManager(be)                         # the backend's sole holder
    cap = mgr.grant("buyer-1", budget=5)
    first = cap.ask("p1")
    assert first.is_ok and first.value == "1" and first.meta == {"tokens": 3}
    assert cap.ask("p2").error.kind == "backend-unavailable"
    assert request_choice(cap, ["a", "b"], str, on_unusable=NO_QUOTE).reason == "unparseable"
    assert cap.ask("p4").error.kind == "backend-unavailable"   # exhausted script: fail-closed
    assert be.prompts[:2] == ["p1", "p2"] and "buyer" not in repr(be)
    assert ScriptedBackend(lambda p: p.upper()).answer("ab") == "AB"


# ------------------------------------------------------------------------------------------ surface 4: production
def test_production_documented_names_exist():
    """`identity`, `conformance`, `plans`, `service` and the package import at any time; `decider`, `journal` and
    `calllog` read the bound simulation at import (the package docstring), so their names are checked in the source."""
    import ast
    # in a subprocess: tests/test_reasoning_breach.py re-imports these modules fresh, and an earlier in-process import
    # of a production submodule would leave a stale package attribute behind
    code = textwrap.dedent("""
        import baseagent.production as P
        from baseagent.production import conformance, identity, plans, service
        for n in ("bind", "science", "call_record", "item_set_hash", "science_module"):
            assert callable(getattr(P, n)), n
        for n in "compose require_verified_harness HARNESS_FILES HARNESS_DIRS PRODUCTION_DIR".split():
            assert hasattr(identity, n), n
        for n in "verdict assert_session GateError MANIFEST POLICY_PIN".split():
            assert hasattr(conformance, n), n
        print("ok")
    """)
    r = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True, timeout=60)
    assert r.returncode == 0 and r.stdout.strip() == "ok", r.stderr
    for mod, names in [
        ("decider", "Decider make MediatedClient EndowedClient endowment_custody RecordedClient "
                    "InfrastructureInterrupt CustodyError check_trader_budget"),
        ("journal", "Journal resume_from_journal finalize_journal scan_journal read_journal"),
        ("calllog", "CallLog")]:
        tree = ast.parse((ROOT / "baseagent" / "production" / f"{mod}.py").read_text())
        defined = {n.name for n in tree.body if isinstance(n, (ast.FunctionDef, ast.ClassDef))}
        for n in names.split():
            assert n in defined, f"baseagent.production.{mod}.{n}"


def test_production_identity_follows_the_move():
    from baseagent.production import identity
    assert identity.PRODUCTION_DIR == "baseagent/production"
    identity._check_location(str(ROOT))                 # loaded from this checkout: accepted
    files = identity.production_identity(str(ROOT))["production_files"]
    assert "baseagent/production/decider.py" in files and all(f.startswith("baseagent/production/") for f in files)
    for f in identity.HARNESS_FILES:
        assert (ROOT / f).is_file(), f
    for f in ("baseagent/markets/zi_traders.py", "baseagent/_alias.py",
              "experiments/agenticcapital_production/__init__.py", "models/zi_traders.py"):
        assert f in identity.HARNESS_FILES


def test_production_endowment_custody_requires_a_budget_and_takes_no_global():
    code = textwrap.dedent("""
        import types, baseagent.production as P
        P.bind(types.ModuleType('stub_sim'))              # decider reads the bound simulation at import
        from baseagent.production import decider
        from augment import CapabilityManager
        from augment.sealed import ScriptedBackend
        try:
            decider.endowment_custody(ScriptedBackend([]), {'slug': 'x'})   # no budget and no recorded opt-out
            print('accepted')
        except decider.CustodyError:
            pass
        client, manager = decider.endowment_custody(ScriptedBackend([]), {'slug': 'x'}, budget=3)
        assert isinstance(manager, CapabilityManager)     # the driver's own manager, not a global
        print('ok')
    """)
    r = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True, timeout=60)
    assert r.returncode == 0 and r.stdout.strip() == "ok", r.stdout + r.stderr


def test_production_needs_a_bound_simulation():
    code = ("import baseagent.production as P\n"
            "try:\n    P.science()\nexcept RuntimeError as e:\n    print('refused' if 'no simulation bound' in str(e) else e)\n")
    r = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True, timeout=60)
    assert r.stdout.strip() == "refused", r.stderr


# ------------------------------------------------------------------------------------------ gate 4: the tutorial
def _python_blocks(md):
    return re.findall(r"```(?:bash|python)?\n(.*?)```", md, re.S)


def test_tutorial_route_b_imports_only_documented_names():
    md = (ROOT / "docs/tutorials/zi-vs-llm-on-baseagent.md").read_text()
    route_b = md.split("## Route B", 1)[1]
    imports = []
    for block in _python_blocks(route_b):
        for m in re.finditer(r"^\s*from ([\w.]+) import ([\w, ]+)$|^\s*import ([\w.]+)", block, re.M):
            if m.group(1):
                imports += [f"{m.group(1)}.{n.strip()}" for n in m.group(2).split(",")]
            else:
                imports.append(m.group(3))
    assert imports, "Route B imports nothing?"
    public = STABILITY.split("## Public (documented) surface", 1)[1].split("## Not covered", 1)[0]
    for name in imports:
        assert not name.startswith(("models.", "experiments.")), name
        mod, _, attr = name.rpartition(".")
        assert f"`{name}`" in public or (f"`{mod}`" in public and f"`{attr}`" in public), \
            f"the tutorial imports {name}, which STABILITY.md does not document as public"
        __import__(mod)
        assert hasattr(sys.modules[mod], attr), name


def test_tutorial_route_b_runs():
    md = (ROOT / "docs/tutorials/zi-vs-llm-on-baseagent.md").read_text()
    route_b = md.split("## Route B", 1)[1]
    (script,) = re.findall(r"python3 - <<'PY'\n(.*?)PY", route_b, re.S)
    r = subprocess.run([sys.executable, "-c", script], cwd=ROOT, capture_output=True, text=True, timeout=300)
    assert r.returncode == 0, r.stderr
    assert r.stdout.count("\n") == 2


def test_stability_documents_every_new_surface():
    for name in ("baseagent.markets.cda", "baseagent.markets.zi_traders", "baseagent.production", "augment.sealed",
                 "augment.gateway_client", "augment.llm_choice", "NO_QUOTE", "SUBSTITUTE", "classify_reply",
                 "ScriptedBackend", "GatewayClient"):
        assert name in STABILITY, name


def test_the_names_experiment_1s_02_driver_imports_resolve_inside_the_repository():
    """T3-1's driver imports these through the old paths; its 0.2 identity refuses a framework module loaded from
    outside the repository. Each must resolve, through the alias, to a file inside this checkout, and once imported a
    `find_spec` on the old name must name the file the import loaded."""
    code = textwrap.dedent(f"""
        import importlib, importlib.util, os
        root = os.path.realpath({str(ROOT)!r})
        names = {{
            "models.cda.model": ["CDAMarketModel"], "models.cda.exp1_prompt": ["render_prompt", "renderer", "PROMPTS_PATH"],
            "models.cda.strategies": ["settle"], "models.zi_traders": ["LLMTrader"],
            "augment.llm_choice": ["classify_reply"], "augment.backends.openrouter": ["SNAPSHOT_DIR"],
            "experiments.agenticcapital_production.identity": [], "experiments.agenticcapital_production.decider": [],
            "experiments.agenticcapital_production.journal": [], "experiments.agenticcapital_production.llm_runner": [],
            "experiments.agenticcapital_production.calllog": [],
            "experiments.agenticcapital_production.conformance": ["MANIFEST", "POLICY_PIN"]}}
        import types, experiments.agenticcapital_production as P
        S = types.ModuleType("stub_sim")             # decider, journal, calllog and llm_runner read the bound simulation
        S.__file__ = os.path.join(root, "stub_sim.py")
        S.CFG = {{"llm": {{"infra_retries": 0}}, "llm_cells": {{}}}}
        S.CODE_ID, S.RUNTIME = {{"stub": 1}}, {{"stub": True}}
        S.ReplayMismatch = type("ReplayMismatch", (Exception,), {{}})
        P.bind(S)
        for name, attrs in names.items():
            spec = importlib.util.find_spec(name)
            m = importlib.import_module(name)
            f = os.path.realpath(m.__file__)
            assert f.startswith(root + os.sep), (name, f)
            # before the import a single-file or package shim's own file may be named (also inside the checkout);
            # once imported, find_spec names the file actually loaded
            assert spec.origin is None or os.path.realpath(spec.origin).startswith(root + os.sep), (name, spec.origin)
            assert os.path.realpath(importlib.util.find_spec(name).origin) == f, name
            for a in attrs:
                assert hasattr(m, a), (name, a)
        from experiments.agenticcapital_production import conformance as C
        assert os.path.isfile(C.MANIFEST) and os.path.isfile(C.POLICY_PIN)
        print("ok")
    """)
    r = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True, timeout=120)
    assert r.returncode == 0 and r.stdout.strip() == "ok", r.stdout + r.stderr
