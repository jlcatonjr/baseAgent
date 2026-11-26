"""The X27 throughput probe (X32's design) through the real driver (`ac_sim_exp2.run_blocks`), checked in a child
process (importing the driver binds the production layer). Prints one JSON object {check: result}. No model call, no
network, no key: scripted backends, a temporary ledger and journals, one-period runs and a short hold (speed), and a
non-terminal stdin. `EXP2_PROBE_CHILD_ONLY` (comma-separated check names) runs a subset, for mutation runs."""
import hashlib
import json
import os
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

os.fsync = lambda fd: None                                                   # speed: durability is not under test
PP = TP.PP
TMP = pathlib.Path(tempfile.mkdtemp())
PP.ledger_path = lambda d: TMP / "ledgers" / d / "ledger.jsonl"              # never the machine's fixed ledger
WAITS = []
DC._sleep = WAITS.append                                                     # the fake clock: backoff waits recorded
_REAL_PAUSES = S.resume_pauses
S.resume_pauses = lambda: [0.0, 0.0, 0.0]                                    # a resume, were one allowed, at once
OUT = {}
ONLY = set(filter(None, os.environ.get("EXP2_PROBE_CHILD_ONLY", "").split(",")))
LUNA = {"provider": "OpenAI", "model": "openai/gpt-6-luna"}
CLEAN = dict(LUNA, reasoning_present=False, reasoning_tokens=0, finish_reason="stop", prompt_tokens=100,
             completion_tokens=2, cost=0.00001)
HOLD = 3.0
# Every scripted call takes at least CALL_S, so a run makes at most HOLD / CALL_S (300) calls within the hold: half a
# full one-period run (one decision a trader a turn: 600), so no LLM run, and so no block, finishes within it unless a
# period ends early by quiescence, which these scripted traders do not reach (the hold test's blocks_opened checks the
# outcome). Asserted, so a change to either constant cannot silently let a block close inside a test's hold.
CALL_S = 0.01
_W = S.CFG["worlds"][S.PILOT_WORLD]
_ONE_PERIOD = (len(_W["values"]) + len(_W["costs"])) * S.CFG["quote_turns_per_period"]
assert HOLD / CALL_S < _ONE_PERIOD, "a test block could close within the hold"
MODE = {"cur": None, "slot": None}                                            # (level, try) and slot of the try running
GATES = []                                                                    # every try's gate, in order
_run_stage, _probe_gate = TP.run_stage, TP.probe_gate


def _tracked(p, stage, slot, *a, **kw):
    MODE["cur"], MODE["slot"] = (stage["workers"], int(str(slot)[0])), str(slot)
    return _run_stage(p, stage, slot, *a, **kw)


def _gate(*a, **kw):
    g = _probe_gate(*a, **kw)
    GATES.append(g)
    return g


TP.run_stage, TP.probe_gate = _tracked, _gate


class Crash(BaseException):
    """A process stop, as a KeyboardInterrupt would be."""


class MetaStr(str):
    meta = None


class Backend:
    """A scripted trader: a menu price from the card; `fail(n)` makes the n-th call (1-based, per backend) raise an
    HTTP 429; `meta` is every reply's metadata; `crash_n` raises Crash at this backend's n-th call; `straggle`
    ({token, until, reached}): the first call to take the token is held until `until()` and answers from another
    provider."""
    lock = threading.Lock()
    asked = 0

    def __init__(self, meta=CLEAN, fail=lambda n: False, crash_n=None, straggle=None):
        self.meta, self.fail, self.n, self.crash_n, self.straggle = meta, fail, 0, crash_n, straggle

    def answer(self, prompt):
        with Backend.lock:
            Backend.asked += 1
        time.sleep(CALL_S)                                   # see CALL_S: no test block can close within HOLD
        st = self.straggle
        if st is not None and st["token"].acquire(blocking=False):
            # the one call held in flight across the try's end (deterministic: no reliance on a call happening to be
            # out when the end comes); bounded, so a try that never ends fails the test instead of hanging
            deadline = time.time() + 30.0
            while not st["until"]() and time.time() < deadline:
                time.sleep(0.005)
            st["reached"] = st["until"]()
            self.meta = dict(CLEAN, provider="Azure")        # the provider change, after the try's end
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


def factory(make):
    """run_blocks' llm_client_for(label): a scripted client of the cell's max_tokens; `make(label, (level, try))`."""
    def client_for(label):
        mt = S.settings()[S.cell_setting(label)]["max_tokens"]
        return DC.endowment_custody(make(label, MODE["cur"]), {"provider": "scripted", "slug": "test-backend",
                                                               "temperature": None, "max_tokens": mt},
                                    budget=S.CFG["llm"]["trader_budget_paid"])[0]
    return client_for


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


PLAN = TP.plan(stages=(4, 8), hold_s=HOLD, periods=1, allowance_per_worker=1.0)
FLAKY = lambda n: n % 20 == 0                                                 # noqa: E731  5% of calls a 429
NEVER = lambda n: False                                                       # noqa: E731


def held_to_the_stop(x):
    """A try's hold ends at its stop (the gate's first full stop), the drain after it reported apart."""
    return (x["stopped_at"] is not None and x["drain_s"] is not None and x["drain_s"] >= 0
            and abs(x["held_s"] - (x["stopped_at"] - x["started"])) < 1e-6)


def tries(s):
    return [(x["workers"], x["try"], x["clean"]) for x in s["stages"]]


def plan_facts():
    full = TP.plan()
    n_by = {}
    for c in full["cells"]:
        n_by[full["cell_settings"][c]] = n_by.get(full["cell_settings"][c], 0) + 1
    return {"stages": [s["workers"] for s in full["stages"]], "bif": [s["blocks_in_flight"] for s in full["stages"]],
            "listed": [len(s["slots"]["1"]) for s in full["stages"]], "hold_s": full["hold_s"],
            "slots": sorted(full["stages"][0]["slots"]),
            "fresh_blocks": (lambda bl: len(bl) == len(set(bl)))(
                [b for s in full["stages"] for sl in s["slots"].values() for b in sl]),
            "n_blocks": len(full["blocks"]),
            "rerun_allowances": [s["rerun_allowance_usd"] for s in full["stages"]],
            "periods": full["periods"], "cells_by_setting": n_by,
            "required_arms": full["required_arms"] == S.required_arms(), "n_arms": len(full["required_arms"]),
            "max_blocks_in_flight": S.concurrency_bounds()[1],
            "allowances": [s["allowance_usd"] for s in full["stages"]], "per_worker": full["allowance_per_worker_usd"],
            "worst": full["total_worst_case_usd"], "ceiling": S.PROBE_CAP_CEILING_USD,
            "plan_ceiling": full["cap_ceiling_usd"], "proposed": TP.proposed_ceiling(full["total_worst_case_usd"]),
            "seeds_disjoint": not ({S.block_seed(b, "probe") for b in full["blocks"]} & TP._foreign_seeds(S)),
            "not_multiple": refused(lambda: TP.plan(stages=(6,))),
            "over_bound": refused(lambda: TP.plan(stages=(52,))),
            "falling": refused(lambda: TP.plan(stages=(16, 8))),
            "other_hold_other_plan": TP.plan(hold_s=600)["plan_sha256"] != full["plan_sha256"],
            "gate_sources": sorted(full["gate_sources"]), "probe_sha256": full["probe_sha256"], "args": full["args"]}


check("plan", plan_facts)


def hold():
    """Both levels clean; each try ends by its time, about HOLD seconds after it started; whole blocks at level / 4."""
    jd = TMP / "hold"
    s = TP.run_probe(PLAN, factory(lambda label, cur: Backend()), 50.0, jd)
    st = s["stages"]
    sched = [json.loads((p / "schedule.json").read_text()) for p in sorted((jd / "stage-8-try1").glob("block-*"))]
    n0 = Backend.asked
    again = TP.run_probe(PLAN, factory(lambda label, cur: Backend()), 50.0, jd)
    led = [json.loads(x) for x in PP.ledger_path(TP.LEDGER_DIR).read_text().splitlines()]
    reqs = [json.loads(x) for f in jd.glob("stage-*/block-*/*.jsonl") for x in f.read_text().splitlines()
            if '"j":"req"' in x]
    return {"tries": tries(s), "level": s["level"], "bif_at_level": s["blocks_in_flight_at_level"],
            "ended_by": [x["ended_by"] for x in st], "held": [x["held_s"] for x in st],
            "drain": [x["drain_s"] for x in st], "held_to_the_stop": [held_to_the_stop(x) for x in st],
            "blocks_opened": [len(x["block_status"]) for x in st],
            "schedules_whole": all(sorted(r["order"]) == sorted(S.required_arms()) for r in sched),
            "runs_by_setting": st[1]["runs_by_setting"], "runs_inflight_peak": st[1]["runs_inflight"]["peak"],
            "runs_inflight_by_setting": st[1]["runs_inflight"]["by_setting"],
            "calls_inflight": st[1]["inflight"], "bounds": s["proposed_seconds_per_call_bound"],
            "requests": len(reqs), "reserves": sum(x["kind"] == "reserve" for x in led),
            "every_request_reserved": all('"probe_ledger"' in json.dumps(r) for r in reqs),
            "reserved_within_allowance": all(x["reserved_usd"] <= x["allowance_usd"] for x in st),
            "rerun_asks": Backend.asked - n0, "rerun_level": again["level"],
            "try_blocks_disjoint": not (set(st[0]["blocks"]) & set(st[1]["blocks"])),
            "slots": [x["slot"] for x in st], "run_level": s["run_level"]["by_setting"],
            "bound_label": s["bound_label"], "periods_reached": s["periods_reached"], "refreeze": s["refreeze"],
            "mix": st[1]["mix_in_flight"]}


check("hold", hold)


def retest():
    """Level 8 fails its first try (5% of calls a 429) and passes its retest: the level is 8."""
    s = TP.run_probe(PLAN, factory(lambda label, cur: Backend(fail=FLAKY if cur == (8, 1) else NEVER)), 50.0,
                     TMP / "retest")
    st = s["stages"]
    return {"tries": tries(s), "level": s["level"], "try1": st[1]["retries_by_cause"],
            "try1_attempts": st[1]["attempts"], "waits": len(WAITS)}


check("retest", retest)


def first_fails_twice():
    """Level 4 fails both tries: no level is clean, and the probe stops (level 8 never runs)."""
    s = TP.run_probe(PLAN, factory(lambda label, cur: Backend(fail=FLAKY if cur[0] == 4 else NEVER)), 50.0,
                     TMP / "first")
    return {"tries": tries(s), "level": s["level"], "no_clean_level": s["no_clean_level"], "halted": s["halted"]}


check("first_fails_twice", first_fails_twice)


def provider_stop():
    """Every call at level 8 fails: its runs are stopped by the provider (no resume: retries=0), so both tries are
    unclean, and the level is 4."""
    s = TP.run_probe(PLAN, factory(lambda label, cur: Backend(fail=(lambda n: True) if cur[0] == 8 else NEVER)), 50.0,
                     TMP / "stop")
    st = s["stages"]
    return {"tries": tries(s), "level": s["level"], "stopped": [x["runs_stopped_provider"] for x in st],
            "resumed": [x["runs_resumed"] for x in st]}


check("provider_stop", provider_stop)


# a few calls a worker; the hold is long (30 s), so "early" (0.9 x the hold) does not depend on the runner's speed
TIGHT = TP.plan(stages=(4, 8), hold_s=30.0, periods=1, allowance_per_worker=0.004)


def allowance():
    """A try whose allowance is a few calls' worth ends by its allowance early, its reservations within it: it is
    inconclusive and rerun once at double the allowance on fresh blocks; the rerun decides."""
    jd = TMP / "allowance"
    s = TP.run_probe(TIGHT, factory(lambda label, cur: Backend()), 50.0, jd)
    st = s["stages"]
    return {"slots": [(x["workers"], x["slot"]) for x in st], "inconclusive": [x["inconclusive"] for x in st],
            "allowance_rerun": [x["allowance_rerun"] for x in st], "ended_by": [x["ended_by"] for x in st],
            "allowances": [x["allowance_usd"] for x in st], "reserved_within": all(
                x["reserved_usd"] <= x["allowance_usd"] for x in st),
            "rerun_fresh": not (set(st[0]["blocks"]) & set(st[1]["blocks"])), "level": s["level"],
            "halted": s["halted"], "stage_allowances": [x["allowance_usd"] for x in TIGHT["stages"]],
            "held_to_the_stop": [held_to_the_stop(x) for x in st]}


check("allowance", allowance)


# History (#519): an earlier form of this fixture changed the provider only on a call that happened to be in flight
# when the try's end came, which a slow interpreter can miss (flaky on py3.11); the held "straggler" call replaced it.
def hidden(which):
    """A served-provider change that arrives after the try's own end (STAGE_TIME or STAGE_ALLOWANCE), from a call
    still in flight: the try is halted all the same (@security, X32 review, must 1). The first call is held in flight
    until the try's gate reports that end, then answers from another provider, so the late change happens on every
    run."""
    jd = TMP / f"hidden-{which}"
    p = PLAN if which == "time" else TIGHT
    end = TP.STAGE_TIME if which == "time" else TP.STAGE_ALLOWANCE
    n0 = len(GATES)
    straggle = dict(token=threading.Lock(), reached=None,
                    until=lambda: len(GATES) > n0 and GATES[-1].final == end)
    s = TP.run_probe(p, factory(lambda label, cur: Backend(straggle=straggle)), 50.0, jd)
    st = s["stages"][-1]
    halts = [json.loads(x) for f in jd.glob("stage-*/block-*/*.jsonl") for x in f.read_text().splitlines()
             if '"j":"halt"' in x]
    return {"halted": s["halted"], "ended_by": st["ended_by"], "level": s["level"], "tries": len(s["stages"]),
            "halt_records": len(halts), "halt_file": (jd / "halt.json").is_file(),
            "straggler_reached_the_end": straggle["reached"]}


check("hidden_time", lambda: hidden("time"))
check("hidden_allowance", lambda: hidden("allowance"))


def served():
    """Another provider at level 8: the gate halts the probe; it is not resumed."""
    jd = TMP / "served"
    make = factory(lambda label, cur: Backend(meta=dict(CLEAN, provider="Azure") if cur[0] == 8 else CLEAN))
    s = TP.run_probe(PLAN, make, 50.0, jd)
    return {"halted": s["halted"], "tries": [x["workers"] for x in s["stages"]], "level": s["level"],
            "halt_file": (jd / "halt.json").is_file(), "rerun": refused(lambda: TP.run_probe(PLAN, make, 50.0, jd))}


check("served", served)


def interrupted():
    """A process stop during level 8's first try; the same command runs that try again from its start (its folder set
    aside), and the recorded level-4 try is not rerun."""
    jd = TMP / "interrupted"
    armed = [True]

    def make(label, cur):
        if cur == (8, 1) and armed[0]:
            armed[0] = False
            return Backend(crash_n=5)
        return Backend()
    try:
        TP.run_probe(PLAN, factory(make), 50.0, jd)
        first = "no crash"
    except Crash:
        first = "crash"
    s = TP.run_probe(PLAN, factory(make), 50.0, jd)
    return {"first": first, "tries": tries(s), "set_aside": sorted(p.name for p in jd.glob("*.interrupted-*")),
            "recorded": len(TP._read(jd / "stages.jsonl")), "no_halt_file": not (jd / "halt.json").exists()}


check("interrupted", interrupted)


def live_gates():
    def no_key(_p):
        raise AssertionError("key read")
    args = ["--stages", "4", "--live"]
    return {"non_terminal": refused(lambda: TP.main(args, isatty=False, read_key=no_key)),
            "scope_terminal": refused(lambda: TP.main(args, isatty=True, read_key=no_key)),
            "dry_run": TP.main(args[:-1], read_key=no_key)}


check("live_gates", live_gates)


# ---------------------------------------------------------------- the probe scope (X27; the driver's probe branch)
SMALL = TP.plan(stages=(4, 8), hold_s=HOLD, periods=1, allowance_per_worker=1.0)
SCOPE = dict(plan=SMALL, args=dict(SMALL["args"]))


def pscoped(scope, fn):
    S.PROBE_SCOPE = scope
    try:
        return fn()
    finally:
        S.PROBE_SCOPE = None


def constants():
    return {"item": S.PROBE_ITEM, "approval": S.PROBE_APPROVAL, "ceiling": S.PROBE_CAP_CEILING_USD,
            "namespaces": list(S.SEED_NAMESPACES), "plan_blocks": SMALL["blocks"]}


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
             d26=dict(by="PI", date="2026-11-26", channel="email"), spend_cap_usd=100,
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
        out["plan_differs"] = req(dict(SCOPE, args=dict(SCOPE["args"], stages=[4, 12])))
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
        out["via_main"] = refused(lambda: TP.main(["--stages", "4,8", "--live"], isatty=True,
                                                  read_key=lambda _p: 1 / 0))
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
        "unplanned_block": pscoped(SCOPE, lambda: refused(lambda: run(S.block_seed(99, "probe"), info(99)))),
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
        s = TP.run_live(SMALL, {"spend_cap_usd": 50.0}, "sk-test-not-a-key", journal_dir=TMP / "live")
        return {"tries": [x["workers"] for x in s["stages"]], "clean": [x["clean"] for x in s["stages"]],
                "scope_while_building": bool(scopes) and all(scopes), "scope_cleared": S.PROBE_SCOPE is None}
    finally:
        ID.require_probe_exp2, LR.client_for = real


check("live_path", live_path)


def other_paths():
    """With the real resume pauses (the plans record them)."""
    Z = "0" * 64
    fake, S.resume_pauses = S.resume_pauses, _REAL_PAUSES
    try:
        cp = S.confirmatory_plan([1, 2], code_sha256=Z)
        pp = S.pilot_plan([1, 2], periods=1, code_sha256=Z)
    finally:
        S.resume_pauses = fake
    return {"pilot_pinned": pp["plan_sha256"], "conf_shape": cp["shape_sha256"], "conf_pinned": cp["plan_sha256"],
            "pilot_gate_keys": [S.PilotGate.RESERVE_KEY, S.PilotGate.LEDGER_KEY, S.PilotGate.CAP_STOP]}


check("other_paths", other_paths)
shutil.rmtree(TMP, ignore_errors=True)
print(json.dumps(OUT, default=str))
