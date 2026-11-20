"""The planning pilot's gate (X15; @security exp2-planning-pilot-gate-2026-11-20, C1-C8), checked in a child process
(importing the driver binds the production layer). Prints one JSON object {check: result}. No model call, no network,
no key: scripted backends, a temporary ledger, and a non-terminal stdin."""
import ast
import hashlib
import json
import os
import pathlib
import shutil
import sys
import tempfile

ROOT = pathlib.Path(sys.argv[1])
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "Projects/AgenticCapital/experiment2/sim"))

import ac_sim_exp2 as S                                                       # noqa: E402  (binds the production layer)
from baseagent.production import decider as DC, llm_runner as LR             # noqa: E402
from baseagent.production import identity as ID                              # noqa: E402

PP = S._pilot_controls()
_CODE = S.compose_identity()
S.compose_identity = lambda: _CODE                                            # the code does not change in this test
TMP = pathlib.Path(tempfile.mkdtemp())
PP.ledger_path = lambda d: TMP / d / "ledger.jsonl"                           # never the machine's fixed ledger
PROFILE = {"provider": "scripted", "slug": "test-backend", "temperature": None, "max_tokens": 64}
OUT = {}
PLAN = S.pilot_plan([1, 2], "none", periods=1)
SCOPE = dict(plan=PLAN, args=dict(blocks=[1, 2], setting="none", periods=1))


def check(name, fn):
    try:
        OUT[name] = fn()
    except BaseException as e:  # noqa: BLE001 - reported to the parent test
        OUT[name] = f"ERROR {type(e).__name__}: {e}"[:300]


def refusal(fn):
    try:
        fn()
    except (RuntimeError, ValueError) as e:
        return str(e)
    return "no refusal"


def scoped(scope, fn):
    S.PILOT_SCOPE = scope
    try:
        return fn()
    finally:
        S.PILOT_SCOPE = None


class Trader:
    def answer(self, prompt):
        import re
        inputs = prompt.split("Inputs for this call:\n", 1)[1].split("\n", 1)[0]
        menu = json.loads(re.search(r"= (\[[^\]]*\])", inputs).group(1))
        return str(menu[int(hashlib.sha256(prompt.encode()).hexdigest(), 16) % len(menu)])


def client(production=False):
    c, _m = DC.endowment_custody(Trader(), PROFILE, budget=10 ** 6)
    c.production = production
    return c


# ---------------------------------------------------------------- C1: the dispatch; the confirmatory gate unchanged
def dispatch():
    calls = []
    real_paid, real_pilot = ID.require_paid_exp2, ID.require_pilot_exp2
    ID.require_paid_exp2 = lambda s: calls.append("paid")
    ID.require_pilot_exp2 = lambda s: calls.append("pilot")
    try:
        LR.require_verified()
        scoped(SCOPE, LR.require_verified)
    finally:
        ID.require_paid_exp2, ID.require_pilot_exp2 = real_paid, real_pilot
    src = (ROOT / "baseagent/production/identity.py").read_text()
    node = [n for n in ast.parse(src).body if isinstance(n, ast.FunctionDef) and n.name == "require_paid_exp2"][0]
    return {"order": calls, "paid_source_sha": hashlib.sha256(ast.get_source_segment(src, node).encode()).hexdigest(),
            "confirmatory_refuses_draft": refusal(lambda: LR.require_verified())}


check("dispatch", dispatch)


# ---------------------------------------------------------------- C3, C4: require_pilot_exp2's refusals
def pilot_check():
    bad_code = dict(SCOPE, plan=dict(PLAN, code_sha256="0" * 64))
    bad_ns = dict(SCOPE, plan=dict(PLAN, namespace="confirmatory"))
    out = {"malformed": scoped({"plan": 1}, lambda: refusal(lambda: ID.require_pilot_exp2(S))),
           "code": scoped(bad_code, lambda: refusal(lambda: ID.require_pilot_exp2(S))),
           "namespace": scoped(bad_ns, lambda: refusal(lambda: ID.require_pilot_exp2(S))),
           "no_terminal": scoped(SCOPE, lambda: refusal(lambda: ID.require_pilot_exp2(S)))}
    tty = sys.stdin.isatty, sys.stdout.isatty
    sys.stdin.isatty = sys.stdout.isatty = lambda: True
    try:
        other = dict(SCOPE, args=dict(SCOPE["args"], blocks=[1, 3]))
        out["plan_differs"] = scoped(other, lambda: refusal(lambda: ID.require_pilot_exp2(S)))
        out["no_approval"] = scoped(SCOPE, lambda: refusal(lambda: ID.require_pilot_exp2(S)))
        real = PP.gate_sources                                   # mitigation 1: a changed gate file changes the plan
        PP.gate_sources = lambda: dict(real(), **{"k2_preflight.py": "0" * 64})
        try:
            out["gate_file_changed_hash"] = S.pilot_plan([1, 2], "none", periods=1)["plan_sha256"] != PLAN["plan_sha256"]
            out["gate_file_changed"] = scoped(SCOPE, lambda: refusal(lambda: ID.require_pilot_exp2(S)))
        finally:
            PP.gate_sources = real
        out["gate_sources_recorded"] = sorted(PLAN["gate_sources"])
    finally:
        sys.stdin.isatty, sys.stdout.isatty = tty
    return out


check("pilot_check", pilot_check)


# ---------------------------------------------------------------- C7: seeds and namespaces
def seeds():
    info = lambda b, ns="pilot": S.block_run_info(b, "ZI-C", 0, 1, ns)   # noqa: E731
    run = lambda seed, ri, **kw: S.Run("symmetric", "ZI-C", None, seed, periods=1, run_info=ri, **kw)  # noqa: E731
    return {
        "planned_block_ok": scoped(SCOPE, lambda: refusal(lambda: run(S.block_seed(1, "pilot"), info(1)))),
        "unplanned_block": scoped(SCOPE, lambda: refusal(lambda: run(S.block_seed(3, "pilot"), info(3)))),
        "wrong_seed": scoped(SCOPE, lambda: refusal(lambda: run(S.block_seed(1, "confirmatory"), info(1)))),
        "confirmatory_label": scoped(SCOPE, lambda: refusal(lambda: run(S.block_seed(1), info(1, "confirmatory")))),
        "pilot_label_production_client": refusal(lambda: S.Run("symmetric", "LC-0", None, S.block_seed(1, "pilot"),
                                                               periods=1, run_info=info(1), client=client(True))),
        "pilot_label_fixture_client": refusal(lambda: S.Run("symmetric", "LC-0", None, S.block_seed(1, "pilot"),
                                                            periods=1, run_info=info(1), client=client(False))),
        "confirmatory_analysis_refuses_pilot": refusal(lambda: S.complete_blocks(
            {(1, "ZI-C"): {"seed": S.block_seed(1, "pilot"), "run_info": info(1)}})),
    }


check("seeds", seeds)


# ---------------------------------------------------------------- C5, C6: the gate
class FakeRun:
    run_info = {"block": 1, "cell": "LC-0"}


def gate():
    g = S.PilotGate(PLAN, cap=1.0)
    text = "a card " * 200
    req = g.before_request(FakeRun(), 7, text)
    g.settle(FakeRun(), req, {"meta": {"cost": 0.00001}})
    led = [json.loads(x) for x in g.budget.path.read_text().splitlines()]
    tight = S.PilotGate(PLAN, cap=req["pilot_reserve"] * 1.5)
    first, second = tight.before_request(FakeRun(), 1, text), tight.before_request(FakeRun(), 2, text)
    served = {}
    for meta, name in (({"provider": "OpenAI", "model": "openai/gpt-6-luna"}, "pinned"),
                       ({"provider": "Azure", "model": "openai/gpt-6-luna"}, "other")):
        try:
            g.after_receipt(FakeRun(), {"meta": meta})
            served[name] = "ok"
        except SystemExit as e:
            served[name] = str(e)
    return {"reserved": req["pilot_reserve"] > 0, "kinds": [r["kind"] for r in led],
            "settled_at_cost": led[-1]["usd"] == 0.00001, "cap_refuses": first is not None and second is None,
            "served": served, "ledger_dir": g.budget.path.parent.name}


check("gate", gate)


def run_extra_clash():
    d = tempfile.mkdtemp()
    try:
        return scoped(SCOPE, lambda: refusal(lambda: S.run_block(1, lambda label: client(), d, namespace="pilot",
                                                                  periods=1, run_extra={"namespace": "confirmatory"})))
    finally:
        shutil.rmtree(d)


check("run_extra_clash", run_extra_clash)


# ---------------------------------------------------------------- a pilot block through the gate (scripted backend)
def block():
    d = tempfile.mkdtemp()
    g = S.PilotGate(PLAN, cap=50.0)
    g.after_receipt = lambda run, recv: None                 # a scripted backend reports no provider
    extra = dict(plan_sha256=PLAN["plan_sha256"], draft=PLAN["draft"], pending_decisions=PLAN["pending_decisions"])
    try:
        res = scoped(SCOPE, lambda: S.run_block(1, lambda label: client(), d, namespace="pilot", periods=1, gate=g,
                                                run_extra=extra))
        j = [json.loads(x) for x in open(os.path.join(d, "block-1", "LC-0.jsonl"))]
        reqs = [r for r in j if r.get("j") == "req"]
        start = next(r for r in j if r.get("j") == "start" or r.get("k") == "start")
        ri = res["LC-0"]["run_info"]
        return {"all_arms": sorted(res) == sorted(S.required_arms()) and all(v is not None for v in res.values()),
                "reserved_every_request": bool(reqs) and all("pilot_ledger" in r for r in reqs),
                "run_info": {k: ri.get(k) for k in ("namespace", "plan_sha256", "draft", "pending_decisions")},
                "seed": res["LC-0"]["seed"] == S.block_seed(1, "pilot"), "start_seen": bool(start)}
    finally:
        shutil.rmtree(d)


check("block", block)


# ---------------------------------------------------------------- pilot_run end to end (the gate's check stubbed)
def pilot_run():
    d = tempfile.mkdtemp()
    p = S.pilot_plan([1], "none", periods=1)
    real = (ID.require_pilot_exp2, LR.client_for, S.PilotGate.after_receipt)
    ID.require_pilot_exp2 = lambda s: {"approval": {"spend_cap_usd": 50.0}}
    LR.client_for = lambda profile, key=None: type("F", (), {"for_run": staticmethod(lambda: client())})()
    S.PilotGate.after_receipt = lambda self, run, recv: None          # a scripted backend reports no provider
    try:
        out = S.pilot_run(p, "sk-test-not-a-key", journal_dir=d)
        saved = json.loads(open(os.path.join(d, "summary.json")).read())
        return {"scope_cleared": S.PILOT_SCOPE is None, "saved_equals_returned": saved == json.loads(json.dumps(out)),
                "cells": sorted(out["cells"]) == sorted(S.cells()),
                "runs": all(c["runs"] == 1 for c in out["cells"].values()), "capped": out["capped"]}
    finally:
        ID.require_pilot_exp2, LR.client_for, S.PilotGate.after_receipt = real
        shutil.rmtree(d)


check("pilot_run", pilot_run)
shutil.rmtree(TMP, ignore_errors=True)
print(json.dumps(OUT, default=str))
