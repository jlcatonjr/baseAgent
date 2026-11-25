"""The X27 throughput probe through the real driver (`ac_sim_exp2`), checked in a child process (importing the driver
binds the production layer). Prints one JSON object {check: result}. No model call, no network, no key: scripted
backends, a temporary ledger and journals, a fake clock for the decider's backoff, and a non-terminal stdin."""
import hashlib
import json
import pathlib
import re
import shutil
import sys
import tempfile
import threading
import time

ROOT = pathlib.Path(sys.argv[1])
sys.path.insert(0, str(ROOT))

from experiments.exp2 import throughput_probe as TP                          # noqa: E402

S = TP.driver()
from augment.backends import openrouter as OR                                # noqa: E402
from baseagent.production import decider as DC                               # noqa: E402
from baseagent.production import identity as ID, llm_runner as LR            # noqa: E402

import os                                                                    # noqa: E402

os.fsync = lambda fd: None                                                   # speed: durability is not under test
PP = TP.PP
TMP = pathlib.Path(tempfile.mkdtemp())
PP.ledger_path = lambda d: TMP / "ledgers" / d / "ledger.jsonl"              # never the machine's fixed ledger
WAITS = []
DC._sleep = WAITS.append                                                     # the fake clock: backoff waits recorded
OUT = {}
LUNA = {"provider": "OpenAI", "model": "openai/gpt-6-luna"}
CLEAN = dict(LUNA, reasoning_present=False, reasoning_tokens=0, finish_reason="stop", prompt_tokens=100,
             completion_tokens=2, cost=0.00001)
CELLS = ("LC-0-M", "LC-0")


class Crash(BaseException):
    """A process stop, as a KeyboardInterrupt would be."""


class MetaStr(str):
    meta = None


class Backend:
    """A scripted trader: a menu price from the card; `fail(n)` makes the n-th call (1-based, per backend) raise an
    HTTP 429; `meta` is every reply's metadata; `crash_n` raises Crash at this backend's n-th call."""
    lock = threading.Lock()
    asked = 0

    def __init__(self, meta=CLEAN, fail=lambda n: False, crash_n=None):
        self.meta, self.fail, self.n, self.crash_n = meta, fail, 0, crash_n

    def answer(self, prompt):
        with Backend.lock:
            Backend.asked += 1
        time.sleep(0.001)                                    # long enough for the runs of a stage to overlap
        self.n += 1
        if self.n == self.crash_n:
            raise Crash()
        if self.fail(self.n):
            raise OR.BackendError("HTTP 429: API error 429: rate limited")
        inputs = prompt.split("Inputs for this call:\n", 1)[1].split("\n", 1)[0]
        menu = json.loads(re.search(r"= (\[[^\]]*\])", inputs).group(1))
        r = MetaStr(menu[int(hashlib.sha256(prompt.encode()).hexdigest(), 16) % len(menu)])
        r.meta = dict(self.meta)
        return r


def reset():
    Backend.asked = 0


def factory(make):
    def client_for(cell, workers):
        mt = S.settings()[S.cell_setting(cell)]["max_tokens"]
        return DC.endowment_custody(make(cell, workers), {"provider": "scripted", "slug": "test-backend",
                                                          "temperature": None, "max_tokens": mt},
                                    budget=S.CFG["llm"]["trader_budget_paid"])[0]
    return client_for


ONLY = set(filter(None, os.environ.get("EXP2_PROBE_CHILD_ONLY", "").split(",")))   # mutation runs: a subset


def check(name, fn):
    if ONLY and name not in ONLY:
        return
    try:
        OUT[name] = fn()
    except BaseException as e:  # noqa: BLE001 - reported to the parent test
        OUT[name] = f"ERROR {type(e).__name__}: {e}"[:400]


def refused(fn):
    try:
        fn()
    except (RuntimeError, ValueError, SystemExit) as e:
        return str(e)
    return "no refusal"


def journals(jd, pattern="stage-*/run-*.jsonl"):
    out = []
    for f in sorted(pathlib.Path(jd).glob(pattern)):
        out.extend(json.loads(x) for x in f.read_text().splitlines() if x.strip())
    return out


PLAN = TP.plan(stages=(1, 2, 3), cells=CELLS)


def short(p):
    """A copy of plan `p` whose wave runs one period: for the checks where the wave is not under test (speed)."""
    q = json.loads(json.dumps(p))
    q["validation"]["periods"] = 1
    return q
GATE = lambda: TP.probe_gate(PLAN, 50.0)                                     # noqa: E731


def plan_facts():
    full = TP.plan()
    lowered = TP.plan(level=16)
    s8 = full["stages"][0]
    first12 = [full["cell_settings"][r["cell"]] for r in s8["runs"][:12]]
    triples = [first12[i:i + 3] for i in range(0, 12, 3)]
    return {"stages": [s["workers"] for s in full["stages"]], "bif": [s["blocks_in_flight"] for s in full["stages"]],
            "runs": [len(s["runs"]) for s in full["stages"]], "cells": full["cells"],
            "triples": [sorted(t) for t in triples], "calls_per_run": full["calls_per_run"],
            "wave": {k: full["validation"][k] for k in ("level", "priced_level", "periods", "calls_per_run")},
            "wave_runs": len(full["validation"]["runs"]), "wave_blocks": [full["validation"]["runs"][0]["block"],
                                                                         full["validation"]["runs"][-1]["block"]],
            "worst": full["total_worst_case_usd"], "parts": [full["repeat_worst_case_usd"], full["wave_worst_case_usd"]],
            "ceiling": S.PROBE_CAP_CEILING_USD, "plan_ceiling": full["cap_ceiling_usd"],
            "seeds_disjoint": not ({S.block_seed(b, "probe") for b in full["blocks"]} & TP._foreign_seeds(S)),
            "lowered_same_steps": lowered["steps_sha256"] == full["steps_sha256"],
            "lowered_other_plan": lowered["plan_sha256"] != full["plan_sha256"],
            "lowered_cheaper": lowered["total_worst_case_usd"] < full["total_worst_case_usd"],
            "over_max_workers": refused(lambda: TP.plan(stages=(8, 64))),
            "level_over_max": refused(lambda: TP.plan(level=64)),
            "falling": refused(lambda: TP.plan(stages=(16, 8))),
            "unknown_cell": refused(lambda: TP.plan(cells=("LX-9",))),
            "gate_sources": sorted(full["gate_sources"]), "probe_sha256": full["probe_sha256"],
            "args": full["args"]}


check("plan", plan_facts)


def stepping():
    """Stage 1 clean; stage 2 unclean on its first try (every 20th call a 429) and clean on its repeat; stage 3
    unclean (no second repeat): the level is 2, and the wave runs 2 five-period runs at 2 workers."""
    reset()
    jd = TMP / "stepping"
    builds = {}

    def make(cell, w):
        builds[w] = builds.get(w, 0) + 1
        flaky = (w == 2 and builds[w] <= 4) or w == 3
        return Backend(fail=(lambda n: n % 20 == 0) if flaky else (lambda n: False))
    gate = GATE()
    s = TP.run_probe(PLAN, factory(make), gate, jd)
    recs = journals(jd, "*/run-*.jsonl")
    led = [json.loads(x) for x in gate.budget.path.read_text().splitlines()]
    st = s["stages"]
    w = s["wave"]
    n0 = Backend.asked
    again = TP.run_probe(PLAN, factory(make), GATE(), jd)
    return {"tries": [(x["workers"], x["try"], x["clean"]) for x in st], "level": s["steps_level"],
            "wave_level": s["wave_level"], "wave_runs": w["runs_planned"], "wave_finished": w["runs_finished"],
            "wave_periods": sorted(w["seconds_per_call"]["medium"]["by_period"]),
            "wave_tokens_periods": sorted(w["tokens"]["none"]),
            "stage2_try1": st[1]["retries_by_cause"], "stage2_try1_attempts": st[1]["attempts"],
            "stage1_runs": st[0]["runs_planned"], "stage3_runs": st[3]["runs_planned"],
            "stage3_inflight": st[3]["inflight"], "stage3_runs_inflight": st[3]["runs_inflight"], "stage3_window": [st[3]["started"] is not None,
                                                                  st[3]["ended"] is not None],
            "bounds": s["proposed_seconds_per_call_bound"],
            "reserved_every_request": sum(r.get("j") == "req" for r in recs) == sum(x["kind"] == "reserve" for x in led)
            and all("probe_ledger" in r for r in recs if r.get("j") == "req"),
            "ledger_dir": gate.budget.path.parent.name, "waits": len(WAITS),
            "rerun_asks": Backend.asked - n0, "rerun_same_level": again["steps_level"] == 2,
            "lowered": (lambda pl: (lambda r: (r["wave_level"], r["wave"]["runs_planned"]))(
                TP.run_probe(pl, factory(make), TP.probe_gate(pl, 50.0), jd)))(
                short(TP.plan(stages=(1, 2, 3), cells=CELLS, level=1))),
            "raised": refused(lambda: TP.run_probe(TP.plan(stages=(1, 2, 3), cells=CELLS, level=3), factory(make),
                                                   GATE(), jd))}


check("stepping", stepping)


def stopped_run():
    """Stage 2's backends always answer 429: its runs stop on both tries; the level is 1."""
    reset()
    jd = TMP / "stopped"
    make = factory(lambda cell, w: Backend(fail=(lambda n: True) if w == 2 else (lambda n: False)))
    s = TP.run_probe(short(TP.plan(stages=(1, 2, 3), cells=CELLS, level=1)), make, GATE(), jd)
    return {"tries": [(x["workers"], x["try"], x["clean"]) for x in s["stages"]],
            "stopped": [x["runs_stopped_provider"] for x in s["stages"]], "level": s["steps_level"],
            "causes": [x["outcome"] for x in s["stages"][1]["stops"]], "halted": s["halted"]}


check("stopped_run", stopped_run)


def served():
    """Another provider in stage 2: the gate halts the probe; it is not resumed."""
    reset()
    jd = TMP / "served"
    make = factory(lambda cell, w: Backend(meta=dict(CLEAN, provider="Azure") if w == 2 else CLEAN))
    s = TP.run_probe(PLAN, make, GATE(), jd)
    halt_record = any(r.get("j") == "halt" and r.get("kind") == "served" for r in journals(jd))
    return {"halted": s["halted"], "tries": [x["workers"] for x in s["stages"]], "level": s["steps_level"],
            "wave": s["wave"], "halt_record": halt_record, "halt_file": (jd / "halt.json").is_file(),
            "rerun": refused(lambda: TP.run_probe(PLAN, make, GATE(), jd))}


check("served", served)


def resume():
    """A process stop at the 100th call of a stage-2 run; the rerun resumes: the calls already recorded are not asked
    again, and the finished stage 1 is not rerun."""
    reset()
    jd = TMP / "resume"
    pl = short(TP.plan(stages=(1, 2), cells=CELLS, level=1))
    armed = [True]

    def crash_once(cell, w):
        if w == 2 and armed[0]:
            armed[0] = False
            return Backend(crash_n=100)
        return Backend()
    make = factory(crash_once)
    try:
        TP.run_probe(pl, make, TP.probe_gate(pl, 50.0), jd)
        first = "no crash"
    except Crash:
        first = "crash"
    ok = lambda: [r for r in journals(jd, "*/run-*.jsonl") if r.get("j") == "recv" and "reply" in r]  # noqa: E731
    before = ok()
    reset()
    s = TP.run_probe(pl, make, TP.probe_gate(pl, 50.0), jd)
    outcomes = [json.loads(x) for x in (jd / "stage-2-try1" / "outcomes.jsonl").read_text().splitlines()]
    return {"first": first, "asked_second": Backend.asked, "new_successes": len(ok()) - len(before),
            "tries": [(x["workers"], x["clean"]) for x in s["stages"]], "wave": s["wave_level"],
            "resumed_runs": sum(bool(o.get("resumed")) for o in outcomes),
            "no_halt_file": not (jd / "halt.json").exists()}


check("resume", resume)


def live_gates():
    def no_key(_p):
        raise AssertionError("key read")
    args = ["--stages", "1", "--cells", "LC-0", "--level", "1", "--live"]
    return {"non_terminal": refused(lambda: TP.main(args, isatty=False, read_key=no_key)),
            "scope_terminal": refused(lambda: TP.main(args, isatty=True, read_key=no_key)),
            "dry_run": TP.main(args[:-1], read_key=no_key)}


check("live_gates", live_gates)


# ---------------------------------------------------------------- the probe scope (X27; the driver's probe branch)
SMALL = TP.plan(stages=(1, 2), cells=("LC-0",), level=1)
SCOPE = dict(plan=SMALL, args=dict(SMALL["args"]))


def pscoped(scope, fn):
    S.PROBE_SCOPE = scope
    try:
        return fn()
    finally:
        S.PROBE_SCOPE = None


def constants():
    return {"item": S.PROBE_ITEM, "approval": S.PROBE_APPROVAL, "ceiling": S.PROBE_CAP_CEILING_USD,
            "namespaces": list(S.SEED_NAMESPACES), "plan_blocks": SMALL["blocks"],
            "seeds_probe": all(r["seed"] == S.block_seed(r["block"], "probe") for s in SMALL["stages"]
                               for r in s["runs"])}


check("constants", constants)


def dispatch():
    calls = []
    real = ID.require_paid_exp2, ID.require_pilot_exp2, ID.require_confirmatory_exp2, ID.require_probe_exp2
    ID.require_paid_exp2 = lambda s: calls.append("paid")
    ID.require_pilot_exp2 = lambda s: calls.append("pilot")
    ID.require_confirmatory_exp2 = lambda s: calls.append("confirmatory")
    ID.require_probe_exp2 = lambda s: calls.append("probe")
    try:
        outside = refused(LR.require_verified)
        S.PILOT_SCOPE = {"plan": {}}
        LR.require_verified()
        S.PILOT_SCOPE = None
        S.CONFIRMATORY_SCOPE = {"plan": {}}
        LR.require_verified()
        S.CONFIRMATORY_SCOPE = None
        pscoped(SCOPE, LR.require_verified)
    finally:
        S.PILOT_SCOPE = S.CONFIRMATORY_SCOPE = None
        ID.require_paid_exp2, ID.require_pilot_exp2, ID.require_confirmatory_exp2, ID.require_probe_exp2 = real
    return {"order": calls, "outside": outside}


check("dispatch", dispatch)


def exclusive():
    """@security recommendation 5: neither the pilot's nor the probe's scope opens while any scope is set."""
    out = {}

    def open_probe():
        with S.probe_scope(SMALL):
            return "opened"

    def open_pilot():
        with S.pilot_scope({"blocks": [1]}, None):
            return "opened"
    out["probe_alone"], out["pilot_alone"] = open_probe(), open_pilot()
    for name, attr in (("pilot", "PILOT_SCOPE"), ("confirmatory", "CONFIRMATORY_SCOPE"), ("probe", "PROBE_SCOPE")):
        setattr(S, attr, {"plan": {}})
        try:
            out[f"probe_under_{name}"] = refused(open_probe)
            out[f"pilot_under_{name}"] = refused(open_pilot)
            out[f"{name}_kept"] = getattr(S, attr) == {"plan": {}}
        finally:
            setattr(S, attr, None)
    out["cleared"] = (S.PILOT_SCOPE, S.CONFIRMATORY_SCOPE, S.PROBE_SCOPE) == (None, None, None)
    return out


check("exclusive", exclusive)

APPROVAL_ROOT = TMP / "approval-root"


def _approval(p, **over):
    a = dict(item="X27", go=dict(by="operator", date="2026-11-26", channel="session"),
             d26=dict(by="PI", date="2026-11-26", channel="email"), spend_cap_usd=50,
             plan_sha256=p["plan_sha256"], security_row="2026-11-26T00:00:00Z")
    a.update(over)
    return json.dumps(a).encode()


def _log(p, item="X27"):
    return ("timestamp,requesting_agent,action_reviewed,verdict,conditions,conditions_verified\n"
            f'2026-11-26T00:00:00Z,security,"{item} throughput probe, live, plan {p["plan_sha256"]}",'
            "PASS,none,yes\n").encode()


def with_approval(data, log, fn):
    """The shared gate with a fake origin/main and a temporary checkout holding `data` as the approval file; records
    the item, approval and ceiling the driver passes."""
    real, seen = PP.check_approval, {}
    path = APPROVAL_ROOT / S.PROBE_APPROVAL
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)

    def show(ref):
        return data if ref.endswith("X27-probe.json") else log if ref.endswith(".log.csv") else None

    def gate(p, **kw):
        seen.update(item=kw["item"], approval=str(kw["approval"]), ceiling=kw["cap_ceiling"])
        return real(p, **dict(kw, git_show=show, worktree_root=APPROVAL_ROOT))
    PP.check_approval = gate
    try:
        return fn(), seen
    finally:
        PP.check_approval = real


def probe_check():
    req = lambda scope: pscoped(scope, lambda: refused(lambda: ID.require_probe_exp2(S)))  # noqa: E731
    out = {"malformed": req({"plan": 1}), "code": req(dict(SCOPE, plan=dict(SMALL, code_sha256="0" * 64))),
           "namespace": req(dict(SCOPE, plan=dict(SMALL, namespace="pilot"))), "no_terminal": req(SCOPE)}
    tty = sys.stdin.isatty, sys.stdout.isatty
    sys.stdin.isatty = sys.stdout.isatty = lambda: True
    try:
        out["plan_differs"] = req(dict(SCOPE, args=dict(SCOPE["args"], stages=[1, 3])))
        out["blocks_differ"] = req(dict(SCOPE, plan=dict(SMALL, blocks=SMALL["blocks"] + [99])))
        out["no_approval"] = req(SCOPE)
        go = lambda: pscoped(SCOPE, lambda: ID.require_probe_exp2(S)["approval"]["item"])  # noqa: E731
        ok, seen = with_approval(_approval(SMALL), _log(SMALL), go)
        out["approved"], out["driver_passes"] = ok, seen
        bad = lambda log=None, **o: with_approval(_approval(SMALL, **o), log or _log(SMALL),  # noqa: E731
                                                  lambda: req(SCOPE))[0]
        out["pilot_item"] = bad(item="X15")
        out["other_plan"] = bad(plan_sha256="0" * 64)
        out["over_ceiling"] = bad(spend_cap_usd=S.PROBE_CAP_CEILING_USD + 1)
        out["pilot_row"] = bad(log=_log(SMALL, item="X15"))
        out["via_main"] = refused(lambda: TP.main(["--stages", "1,2", "--cells", "LC-0", "--level", "1", "--live"],
                                                  isatty=True, read_key=lambda _p: 1 / 0))
    finally:
        sys.stdin.isatty, sys.stdout.isatty = tty
    return out


check("probe_check", probe_check)


def seeds():
    info = lambda b, ns="probe": S.block_run_info(b, "ZI-C", 0, 1, ns)   # noqa: E731
    run = lambda seed, ri, **kw: S.Run("symmetric", "ZI-C", None, seed, periods=1, run_info=ri, **kw)  # noqa: E731

    def prod():
        c, _m = DC.endowment_custody(Backend(), {"provider": "scripted", "slug": "t", "temperature": None,
                                                 "max_tokens": 64}, budget=10 ** 6)
        c.production = True
        return c
    return {
        "planned_block_ok": pscoped(SCOPE, lambda: refused(lambda: run(S.block_seed(1, "probe"), info(1)))),
        "unplanned_block": pscoped(SCOPE, lambda: refused(lambda: run(S.block_seed(9, "probe"), info(9)))),
        "pilot_seed": pscoped(SCOPE, lambda: refused(lambda: run(S.block_seed(1, "pilot"), info(1)))),
        "confirmatory_seed": pscoped(SCOPE, lambda: refused(lambda: run(S.block_seed(1), info(1)))),
        "pilot_label": pscoped(SCOPE, lambda: refused(lambda: run(S.block_seed(1, "pilot"), info(1, "pilot")))),
        "production_outside_scope": refused(lambda: S.Run("symmetric", "LC-0", None, S.block_seed(1, "probe"),
                                                          periods=1, run_info=info(1), client=prod())),
        "production_without_gate": pscoped(SCOPE, lambda: refused(lambda: S.Run(
            "symmetric", "LC-0", None, S.block_seed(1, "probe"), periods=1, run_info=info(1), client=prod()))),
        "confirmatory_analysis_refuses_probe": refused(lambda: S.complete_blocks(
            {(1, "ZI-C"): {"seed": S.block_seed(1, "probe"), "run_info": info(1)}})),
    }


check("probe_seeds", seeds)


def live_path():
    """run_live end to end, the gate's check stubbed and LR.client_for faked: the scope is set while clients are
    built, cleared after, and every run is one of the plan's probe blocks."""
    real = ID.require_probe_exp2, LR.client_for
    scopes = []
    ID.require_probe_exp2 = lambda s: {"approval": {"spend_cap_usd": 50.0}}

    def fake_client_for(profile, key=None, permit=None):
        scopes.append(S.PROBE_SCOPE is not None)
        c, _m = DC.endowment_custody(Backend(), {"provider": "scripted", "slug": "test-backend", "temperature": None,
                                                 "max_tokens": profile["max_tokens"]},
                                     budget=S.CFG["llm"]["trader_budget_paid"])
        return type("F", (), {"for_run": staticmethod(lambda: c)})()
    LR.client_for = fake_client_for
    try:
        s = TP.run_live(short(SMALL), {"spend_cap_usd": 50.0}, "sk-test-not-a-key", journal_dir=TMP / "live")
        return {"tries": [x["workers"] for x in s["stages"]], "clean": [x["clean"] for x in s["stages"]],
                "wave_level": s["wave_level"], "scope_while_building": bool(scopes) and all(scopes),
                "scope_cleared": S.PROBE_SCOPE is None}
    finally:
        ID.require_probe_exp2, LR.client_for = real


check("live_path", live_path)


def other_paths():
    Z = "0" * 64
    cp = S.confirmatory_plan([1, 2], code_sha256=Z)
    return {"pilot_pinned": S.pilot_plan([1, 2], periods=1, code_sha256=Z)["plan_sha256"],
            "conf_shape": cp["shape_sha256"], "conf_pinned": cp["plan_sha256"],
            "pilot_gate_keys": [S.PilotGate.RESERVE_KEY, S.PilotGate.LEDGER_KEY, S.PilotGate.CAP_STOP]}


check("other_paths", other_paths)
shutil.rmtree(TMP, ignore_errors=True)
print(json.dumps(OUT, default=str))
