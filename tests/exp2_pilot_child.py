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
S.CFG['llm']['breach_policy'] = {'mode': 'stop'}   # these checks test the registered breach rule; D5-19's
#   'retry' (the configuration's) is checked on its own (breach_retry_checks in exp2_confirmatory_child.py)
from baseagent.production import decider as DC, llm_runner as LR             # noqa: E402
from baseagent.production import identity as ID                              # noqa: E402

PP = S._pilot_controls()
_CODE = S.compose_identity()
S.compose_identity = lambda: _CODE                                            # the code does not change in this test
TMP = pathlib.Path(tempfile.mkdtemp())
PP.ledger_path = lambda d: TMP / d / "ledger.jsonl"                           # never the machine's fixed ledger
PROFILE = {"provider": "scripted", "slug": "test-backend", "temperature": None, "max_tokens": 64}
OUT = {}
PLAN = S.pilot_plan([1, 2], periods=1)
SCOPE = dict(plan=PLAN, args=dict(blocks=[1, 2], periods=1))
LOW = "LC-0-M"                                                                # an X23 cell (setting medium)


def profile_for(label):
    """The scripted client's profile carries the cell's max_tokens, as the real cell profile does (the gate checks)."""
    return dict(PROFILE, max_tokens=S.settings()[S.cell_setting(label)]["max_tokens"]) if label in S.cells() \
        else PROFILE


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


LUNA = {"provider": "OpenAI", "model": "openai/gpt-6-luna"}
CLEAN = dict(LUNA, reasoning_present=False, reasoning_tokens=0, finish_reason="stop", prompt_tokens=100,
             completion_tokens=2, cost=0.00001)


class MetaStr(str):
    meta = None


class MetaTrader(Trader):
    """The scripted trader, each reply carrying `meta` as a sealed chat backend's reply does."""
    def __init__(self, meta):
        self.meta = meta

    def answer(self, prompt):
        r = MetaStr(super().answer(prompt))
        r.meta = dict(self.meta)
        return r


def client(production=False, label="LC-0"):
    c, _m = DC.endowment_custody(MetaTrader(CLEAN), profile_for(label), budget=10 ** 6)
    c.production = production
    return c


# ---------------------------------------------------------------- C1: the dispatch; the confirmatory gate unchanged
def cscoped(scope, fn):
    S.CONFIRMATORY_SCOPE = scope
    try:
        return fn()
    finally:
        S.CONFIRMATORY_SCOPE = None


CPLAN = S.confirmatory_plan([1, 2])
CSCOPE = dict(plan=CPLAN, args=dict(blocks=[1, 2]))


def dispatch():
    calls = []
    real = ID.require_paid_exp2, ID.require_pilot_exp2, ID.require_confirmatory_exp2
    ID.require_paid_exp2 = lambda s: calls.append("paid")
    ID.require_pilot_exp2 = lambda s: calls.append("pilot")
    ID.require_confirmatory_exp2 = lambda s: calls.append("confirmatory")
    try:
        outside = refusal(LR.require_verified)
        scoped(SCOPE, LR.require_verified)
        cscoped(CSCOPE, LR.require_verified)
    finally:
        ID.require_paid_exp2, ID.require_pilot_exp2, ID.require_confirmatory_exp2 = real
    src = (ROOT / "baseagent/production/identity.py").read_text()
    node = [n for n in ast.parse(src).body if isinstance(n, ast.FunctionDef) and n.name == "require_paid_exp2"][0]
    return {"order": calls, "outside_scopes": outside,
            "paid_source_sha": hashlib.sha256(ast.get_source_segment(src, node).encode()).hexdigest(),
            "confirmatory_refuses_draft": cscoped(CSCOPE, lambda: refusal(LR.require_verified))}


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
            out["gate_file_changed_hash"] = S.pilot_plan([1, 2], periods=1)["plan_sha256"] != PLAN["plan_sha256"]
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
        "confirmatory_label_production_client": refusal(lambda: S.Run(
            "symmetric", "LC-0", None, S.block_seed(1), periods=1, run_info=info(1, "confirmatory"),
            client=client(True))),
        "no_namespace_production_client": refusal(lambda: S.Run("symmetric", "LC-0", None, 5, periods=1,
                                                                client=client(True))),
        "production_client_without_ledger_gate": scoped(SCOPE, lambda: refusal(lambda: S.Run(
            "symmetric", "LC-0", None, S.block_seed(1, "pilot"), periods=1, run_info=info(1), client=client(True)))),
        "pilot_label_fixture_client": refusal(lambda: S.Run("symmetric", "LC-0", None, S.block_seed(1, "pilot"),
                                                            periods=1, run_info=info(1), client=client(False))),
        "confirmatory_analysis_refuses_pilot": refusal(lambda: S.complete_blocks(
            {(1, "ZI-C"): {"seed": S.block_seed(1, "pilot"), "run_info": info(1)}})),
    }


check("seeds", seeds)


# ---------------------------------------------------------------- C5, C6: the gate
class FakeRun:
    """A run as the gate sees it: its run_info and its decider's client (whose profile carries max_tokens)."""
    def __init__(self, cell="LC-0", max_tokens=None):
        import types
        self.run_info = {"block": 1, "cell": cell}
        mt = max_tokens if max_tokens is not None else S.settings()[S.cell_setting(cell)]["max_tokens"]
        self.decider = types.SimpleNamespace(client=types.SimpleNamespace(profile={"max_tokens": mt}))


def gate():
    g = S.PilotGate(PLAN, cap=1.0)
    text = "a card " * 200
    req = g.before_request(FakeRun(), 7, text)
    g.settle(FakeRun(), req, {"meta": {"cost": 0.00001}})
    led = [json.loads(x) for x in g.budget.path.read_text().splitlines()]
    tight = S.PilotGate(PLAN, cap=req["pilot_reserve"] * 1.5)
    first, second = tight.before_request(FakeRun(), 1, text), tight.before_request(FakeRun(), 2, text)
    served = {}
    for meta, name in ((dict(CLEAN), "pinned"), (dict(CLEAN, provider="Azure"), "other")):
        try:
            S.PilotGate(PLAN, cap=1.0).after_receipt(FakeRun(), {"meta": meta})
            served[name] = "ok"
        except LR.Halted as e:
            served[name] = str(e)
    low_req = g.before_request(FakeRun(LOW), 8, text)                 # a low cell reserves its own worst case
    mixed = {"low_reserve_larger": low_req["pilot_reserve"] > 10 * req["pilot_reserve"],
             "unknown_cell": refusal(lambda: g.before_request(type("R", (), {"run_info": {"cell": "LX-9"}})(), 9, text)),
             "max_tokens_mismatch": refusal(lambda: g.before_request(FakeRun(LOW, max_tokens=64), 10, text))}
    return {"reserved": req["pilot_reserve"] > 0, "kinds": [r["kind"] for r in led], "mixed": mixed,
            "settled_at_cost": led[-1]["usd"] == 0.00001, "cap_refuses": first is not None and second is None,
            "served": served, "ledger_dir": g.budget.path.parent.name}


check("gate", gate)


def run_extra_clash():
    d = tempfile.mkdtemp()
    try:
        return scoped(SCOPE, lambda: refusal(lambda: S.run_block(1, lambda label: client(label=label), d, namespace="pilot",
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
        res = scoped(SCOPE, lambda: S.run_block(1, lambda label: client(label=label), d, namespace="pilot", periods=1, gate=g,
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
    p = S.pilot_plan([1], periods=1)
    real = (ID.require_pilot_exp2, LR.client_for, S.PilotGate.after_receipt)
    ID.require_pilot_exp2 = lambda s: {"approval": {"spend_cap_usd": 50.0}}

    def fake_client_for(profile, key=None, permit=None):
        c, _m = DC.endowment_custody(MetaTrader(CLEAN), dict(PROFILE, max_tokens=profile["max_tokens"]), budget=10 ** 6)
        return type("F", (), {"for_run": staticmethod(lambda: c)})()
    LR.client_for = fake_client_for
    S.PilotGate.after_receipt = lambda self, run, recv: None          # a scripted backend reports no provider
    try:
        w = S.CFG["llm"]["concurrency"]["confirmatory"]["workers"]   # X27: the pilot runs at the frozen level (D5-11)
        out = S.pilot_run(p, "sk-test-not-a-key", journal_dir=d, workers=w)
        saved = json.loads(open(os.path.join(d, "summary.json")).read())
        return {"scope_cleared": S.PILOT_SCOPE is None, "saved_equals_returned": saved == json.loads(json.dumps(out)),
                "cells": sorted(out["cells"]) == sorted(S.cells()),
                "runs": all(c["runs"] == 1 for c in out["cells"].values()), "capped": out["capped"]}
    finally:
        ID.require_pilot_exp2, LR.client_for, S.PilotGate.after_receipt = real
        shutil.rmtree(d)


check("pilot_run", pilot_run)


# ---------------------------------------------------------------- X18's reasoning contract (@security condition 2)
def stopped(fn):
    try:
        fn()
    except LR.Halted as e:
        return f"{type(e).__name__}: {e}"
    return "no stop"


def reasoning():
    out = {}
    g = S.PilotGate(PLAN, cap=1.0)
    low = S.PilotGate(PLAN, cap=1.0)
    g._run, low._run = FakeRun(), FakeRun(LOW)                       # the verdict is the calling cell's (E2-5)
    out["check_none"], out["check_low"] = g.reasoning_check(), low.reasoning_check()
    u = S.PilotGate(PLAN, cap=1.0)
    u._run = type("R", (), {"run_info": {"cell": "LX-9"}})()
    out["check_unknown"] = refusal(u.reasoning_check)
    out["clean_ok"] = stopped(lambda: g.after_receipt(FakeRun(), {"rid": 1, "meta": dict(CLEAN)}))
    cases = {"tokens": dict(CLEAN, reasoning_tokens=12), "present": dict(CLEAN, reasoning_present=True),
             "present_missing": {k: v for k, v in CLEAN.items() if k != "reasoning_present"}}
    for name, meta in cases.items():
        out[name] = stopped(lambda m=meta: S.PilotGate(PLAN, cap=1.0).after_receipt(FakeRun(), {"rid": 3, "meta": m}))
    out["low_allows_reasoning"] = stopped(lambda: low.after_receipt(FakeRun(LOW), {"rid": 1, "meta": cases["tokens"]}))
    h = S.PilotGate(PLAN, cap=1.0)
    out["after_error"] = stopped(lambda: h.after_error(FakeRun(), {"rid": 4, "err": {"kind": DC.REASONING_BREACH,
                                                                                     "detail": "reasoning_tokens 9 > 0"}}))
    out["halted_refuses"] = stopped(lambda: h.before_request(FakeRun(), 5, "a card"))
    out["low_breach_receipt_stops"] = stopped(lambda: S.PilotGate(PLAN, cap=1.0)
                                              .after_error(FakeRun(LOW), {"rid": 8, "err": {"kind": DC.REASONING_BREACH,
                                                                                            "detail": "x"}}))
    out["other_error_passes"] = stopped(lambda: S.PilotGate(PLAN, cap=1.0).after_error(
        FakeRun(), {"rid": 6, "err": {"kind": "rate-limited", "detail": ""}}))
    return out


check("reasoning", reasoning)


def reasoning_probe():
    """The probe: a none-plan block whose backend's replies carry reasoning. The mediated client turns the first reply
    into a reasoning-breach error receipt, its meta kept; the gate stops the pilot before any reply reaches the market.
    The same block with clean replies runs through the real after_receipt."""
    out = {}
    for name, meta in (("breach", dict(CLEAN, reasoning_tokens=12, reasoning_present=True)), ("clean", CLEAN)):
        d = tempfile.mkdtemp()
        g = S.PilotGate(PLAN, cap=50.0)
        try:
            def go():
                return S.run_block(1, lambda label: DC.endowment_custody(MetaTrader(meta), profile_for(label),
                                                                         budget=10 ** 6)[0],
                                   d, namespace="pilot", periods=1, gate=g)
            if name == "breach":
                out["stop"] = stopped(lambda: scoped(SCOPE, go))
                path = next(p for p in pathlib.Path(d, "block-1").glob("L*.jsonl")
                            if S.under_contract(p.stem))
                j = [json.loads(x) for x in path.read_text().splitlines()]
                recvs = [r for r in j if r.get("j") == "recv"]
                out["receipts"] = len(recvs)
                out["receipt_kind"] = (recvs[0].get("err") or {}).get("kind") if recvs else None
                out["meta_kept"] = bool(recvs) and (recvs[0].get("meta") or {}).get("reasoning_tokens") == 12
                out["no_reply_applied"] = not any("reply" in r for r in recvs)
                out["gate_halted"] = bool(g.halted)
            else:
                res = scoped(SCOPE, go)
                out["clean_complete"] = all(v is not None for v in res.values())
        finally:
            shutil.rmtree(d)
    return out


check("reasoning_probe", reasoning_probe)


class SecondLayerOnly(S.PilotGate):
    """A gate whose first layer is off, so the mediated client lets a breaching reply through to after_receipt."""
    def reasoning_check(self):
        return False


def reasoning_resume():
    """@security 2026-11-21T22:30:00Z, mitigation 1: the stop writes a halt record into the run's journal, and a resume
    of a stopped pilot journal with a fresh gate is refused before anything is written, whichever layer caught it; a
    breaching reply with no halt record (a process stopped between the receipt's write and its check) is refused too."""
    from baseagent.production import journal as J
    out = {}
    bad = dict(CLEAN, reasoning_tokens=12, reasoning_present=True)
    for name, cls in (("first", S.PilotGate), ("second", SecondLayerOnly)):
        d = tempfile.mkdtemp()
        try:
            g = cls(PLAN, cap=50.0)
            mk = lambda label: DC.endowment_custody(MetaTrader(bad), profile_for(label or "LC-0"), budget=10 ** 6)[0]
            stopped(lambda: scoped(SCOPE, lambda: S.run_block(1, mk, d, namespace="pilot", periods=1, gate=g)))
            path = next(p for p in pathlib.Path(d, "block-1").glob("L*.jsonl") if S.under_contract(p.stem))
            recs = [json.loads(x) for x in path.read_text().splitlines()]
            out[f"{name}_halt_record"] = any(r.get("j") == "halt" and r.get("kind") == DC.REASONING_BREACH for r in recs)
            out[f"{name}_reply_on_disk"] = any(r.get("j") == "recv" and "reply" in r for r in recs)
            n = len(recs)
            out[f"{name}_resume"] = stopped(lambda: scoped(SCOPE, lambda: J.resume_from_journal(
                str(path), mk(path.stem), gate=S.PilotGate(PLAN, cap=50.0))))
            out[f"{name}_nothing_written"] = len(path.read_text().splitlines()) == n
        finally:
            shutil.rmtree(d)
    start = lambda cell: {"k": "start", "e": 0, "run": {"cell": cell}}   # noqa: E731  (the journal's own cell)
    unrecorded = [start("LC-0"), {"j": "recv", "rid": 1, "reply": "60", "meta": bad}]
    out["unrecorded_breach"] = stopped(lambda: S.PilotGate(PLAN, cap=1.0).check_resume(unrecorded))
    out["clean_resume_check"] = stopped(lambda: S.PilotGate(PLAN, cap=1.0).check_resume(
        [start("LC-0"), {"j": "recv", "rid": 1, "reply": "60", "meta": dict(CLEAN)}]))
    out["low_resume_allows_reasoning"] = stopped(lambda: S.PilotGate(PLAN, cap=1.0).check_resume(
        [start(LOW), {"j": "recv", "rid": 1, "reply": "60", "meta": bad}]))
    out["resume_without_cell"] = refusal(lambda: S.PilotGate(PLAN, cap=1.0).check_resume(
        [{"j": "recv", "rid": 1, "reply": "60", "meta": dict(CLEAN)}]))
    return out


check("reasoning_resume", reasoning_resume)
shutil.rmtree(TMP, ignore_errors=True)
print(json.dumps(OUT, default=str))
