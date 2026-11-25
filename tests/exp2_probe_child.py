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
    HTTP 429; `meta` is every reply's metadata; `crash_at` raises Crash at that global call number."""
    lock = threading.Lock()
    asked = 0
    active = 0
    peak = 0
    crash_at = None

    def __init__(self, meta=CLEAN, fail=lambda n: False):
        self.meta, self.fail, self.n = meta, fail, 0

    def answer(self, prompt):
        cls = Backend
        with cls.lock:
            cls.asked += 1
            k = cls.asked
            cls.active += 1
            cls.peak = max(cls.peak, cls.active)
        try:
            time.sleep(0.001)                       # long enough for the runs of a stage to overlap
            self.n += 1
            if cls.crash_at is not None and k == cls.crash_at:
                raise Crash()
            if self.fail(self.n):
                raise OR.BackendError("HTTP 429: API error 429: rate limited")
            inputs = prompt.split("Inputs for this call:\n", 1)[1].split("\n", 1)[0]
            menu = json.loads(re.search(r"= (\[[^\]]*\])", inputs).group(1))
            r = MetaStr(menu[int(hashlib.sha256(prompt.encode()).hexdigest(), 16) % len(menu)])
            r.meta = dict(self.meta)
            return r
        finally:
            with cls.lock:
                cls.active -= 1


def reset():
    Backend.asked = Backend.active = Backend.peak = 0
    Backend.crash_at = None


def factory(make):
    def client_for(cell, workers):
        mt = S.settings()[S.cell_setting(cell)]["max_tokens"]
        return DC.endowment_custody(make(cell, workers), {"provider": "scripted", "slug": "test-backend",
                                                          "temperature": None, "max_tokens": mt},
                                    budget=S.CFG["llm"]["trader_budget_paid"])[0]
    return client_for


def check(name, fn):
    try:
        OUT[name] = fn()
    except BaseException as e:  # noqa: BLE001 - reported to the parent test
        OUT[name] = f"ERROR {type(e).__name__}: {e}"[:400]


def journals(jd):
    out = []
    for f in sorted(pathlib.Path(jd).glob("stage-*/run-*.jsonl")):
        out.extend(json.loads(x) for x in f.read_text().splitlines() if x.strip())
    return out


PLAN = TP.plan(stages=(1, 2, 3), cells=CELLS, periods=1)


def plan_facts():
    full = TP.plan()
    return {"stages": [s["workers"] for s in full["stages"]], "bif": [s["blocks_in_flight"] for s in full["stages"]],
            "runs": [len(s["runs"]) for s in full["stages"]], "cells": full["cells"],
            "settings": full["cell_settings"], "calls_per_run": full["calls_per_run"],
            "worst": full["total_worst_case_usd"], "ceiling": TP.PROBE_CAP_CEILING_USD,
            "seeds_disjoint": not ({r["seed"] for s in full["stages"] for r in s["runs"]} & TP._foreign_seeds(S)),
            "over_max_workers": refusal(lambda: TP.plan(stages=(8, 64))),
            "falling": refusal(lambda: TP.plan(stages=(16, 8))),
            "unknown_cell": refusal(lambda: TP.plan(cells=("LX-9",))),
            "other_cells_other_hash": TP.plan(cells=("LC-0-M",))["plan_sha256"] != full["plan_sha256"],
            "gate_sources": sorted(full["gate_sources"]), "probe_sha256": full["probe_sha256"],
            "cap_ceiling_usd": full["cap_ceiling_usd"]}


def refusal(fn):
    try:
        fn()
    except (ValueError, SystemExit) as e:
        return str(e)
    return "no refusal"


check("plan", plan_facts)


def stepping():
    """Stages 1 and 2 clean; stage 3's backends answer every 20th call with a 429 (5% retried): the probe stops there
    and the highest clean level is 2."""
    reset()
    jd = TMP / "stepping"
    gate = TP.probe_gate(50.0)
    make = factory(lambda cell, w: Backend(fail=(lambda n: n % 20 == 0) if w == 3 else (lambda n: False)))
    s = TP.run_probe(PLAN, make, gate, jd)
    recs = journals(jd)
    led = [json.loads(x) for x in gate.budget.path.read_text().splitlines()]
    return {"stages": [st["workers"] for st in s["stages"]], "clean": [st["clean"] for st in s["stages"]],
            "highest": s["highest_clean_workers"], "bound": s["proposed_seconds_per_call_bound"],
            "stage3": {k: s["stages"][2][k] for k in ("attempts", "retries", "http_429", "transport_errors",
                                                         "runs_finished", "runs_planned", "runs_stopped_provider")},
            "stage1_retries": s["stages"][0]["retries"],
            "settings_timed": sorted(s["stages"][0]["seconds_per_call"]),
            "reserved_every_request": sum(r.get("j") == "req" for r in recs) == sum(x["kind"] == "reserve" for x in led)
            and all("pilot_ledger" in r for r in recs if r.get("j") == "req"),
            "ledger_dir": gate.budget.path.parent.name, "waits": len(WAITS), "peak": Backend.peak,
            "rerun_skips": (lambda n0: (TP.run_probe(PLAN, make, TP.probe_gate(50.0), jd), Backend.asked - n0)[1])(
                Backend.asked)}


check("stepping", stepping)


def stopped_run():
    """A backend that always answers 429 in stage 2: its runs stop after 1 + infra_retries attempts; not clean."""
    reset()
    jd = TMP / "stopped"
    make = factory(lambda cell, w: Backend(fail=(lambda n: True) if w == 2 else (lambda n: False)))
    s = TP.run_probe(PLAN, make, TP.probe_gate(50.0), jd)
    st = s["stages"][1]
    return {"stages": [x["workers"] for x in s["stages"]], "stopped": st["runs_stopped_provider"],
            "clean": st["clean"], "highest": s["highest_clean_workers"], "halted": s["halted"]}


check("stopped_run", stopped_run)


def served():
    """Another provider in stage 2: the gate halts the probe; it is not resumed."""
    reset()
    jd = TMP / "served"
    make = factory(lambda cell, w: Backend(meta=dict(CLEAN, provider="Azure") if w == 2 else CLEAN))
    s = TP.run_probe(PLAN, make, TP.probe_gate(50.0), jd)
    halt_record = any(r.get("j") == "halt" and r.get("kind") == "served" for r in journals(jd))
    return {"halted": s["halted"], "stages": [x["workers"] for x in s["stages"]], "highest": s["highest_clean_workers"],
            "halt_record": halt_record, "halt_file": (jd / "halt.json").is_file(),
            "rerun": refusal(lambda: TP.run_probe(PLAN, make, TP.probe_gate(50.0), jd))}


check("served", served)


def resume():
    """A process stop at the 700th call of stage 2; the rerun resumes: the calls already recorded are not asked
    again, and the finished stage 1 is not rerun."""
    reset()
    jd = TMP / "resume"
    make = factory(lambda cell, w: Backend())
    Backend.crash_at = 700
    try:
        TP.run_probe(PLAN, make, TP.probe_gate(50.0), jd)
        first = "no crash"
    except Crash:
        first = "crash"
    before = [r for r in journals(jd) if r.get("j") == "recv" and "reply" in r]
    reset()
    s = TP.run_probe(PLAN, make, TP.probe_gate(50.0), jd)
    after = [r for r in journals(jd) if r.get("j") == "recv" and "reply" in r]
    outcomes = [json.loads(x) for x in (jd / "stage-2" / "outcomes.jsonl").read_text().splitlines()]
    return {"first": first, "asked_second": Backend.asked, "new_successes": len(after) - len(before),
            "stages": [x["workers"] for x in s["stages"]], "clean": [x["clean"] for x in s["stages"]],
            "resumed_runs": sum(bool(o.get("resumed")) for o in outcomes),
            "no_halt_file": not (jd / "halt.json").exists()}


check("resume", resume)


def live_gates():
    def no_key(_p):
        raise AssertionError("key read")
    out = {"non_terminal": refusal(lambda: TP.main(["--stages", "1", "--cells", "LC-0", "--live"], isatty=False,
                                                   read_key=no_key)),
           "no_approval": refusal(lambda: TP.main(["--stages", "1", "--cells", "LC-0", "--live"], isatty=True,
                                                  read_key=no_key)),
           "dry_run": TP.main(["--stages", "1", "--cells", "LC-0"], read_key=no_key)}
    return out


check("live_gates", live_gates)
shutil.rmtree(TMP, ignore_errors=True)
print(json.dumps(OUT, default=str))
