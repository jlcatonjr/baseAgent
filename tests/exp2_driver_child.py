"""The Experiment 2 driver's checks, run in a child process (one simulation per process: importing the driver binds the
production layer). Prints one JSON object {check: result}. No model call, no network: scripted and control backends."""
import hashlib
import json
import os
import pathlib
import re
import sys
import tempfile

ROOT = pathlib.Path(sys.argv[1])
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "Projects/AgenticCapital/experiment2/sim"))

import ac_sim_exp2 as S                                                       # noqa: E402  (binds the production layer)
from augment.script import RunHalt                                           # noqa: E402
from baseagent.markets.cda.model import CDAMarketModel                       # noqa: E402
from baseagent.production import decider as DC, journal as J                 # noqa: E402
from baseagent.production import script_custody as SC                       # noqa: E402

PROFILE = {"provider": "scripted", "slug": "test-backend", "temperature": None, "max_tokens": 64}
P = 2                                                                         # periods per test run
OUT = {}


class Crash(BaseException):
    """A process stop: nothing catches it."""


class Trader:
    """A scripted model: a menu price chosen by the prompt's hash and the call number, sometimes unusable."""

    def __init__(self, crash_at=None, fail=()):
        self.calls = 0; self.crash_at = crash_at; self.fail = set(fail)

    def answer(self, prompt):
        self.calls += 1
        if self.calls == self.crash_at:
            raise Crash()
        if self.calls in self.fail:
            raise TimeoutError("provider timeout")
        inputs = prompt.split("Inputs for this call:\n", 1)[1].split("\n", 1)[0]
        menu = json.loads(re.search(r"= (\[[^\]]*\])", inputs).group(1))
        h = int(hashlib.sha256(prompt.encode()).hexdigest(), 16)         # by the card alone (a restart changes nothing)
        return "I would rather not." if h % 9 == 0 else str(menu[h % len(menu)])


def client(backend, budget=10 ** 6):
    return DC.endowment_custody(backend, PROFILE, budget=budget)


def prices(res):
    return [p["prices"] for p in res["periods"]]


def check(name, fn):
    try:
        OUT[name] = fn()
    except BaseException as e:  # noqa: BLE001 - reported to the parent test
        OUT[name] = f"ERROR {type(e).__name__}: {e}"[:300]


# ---------------------------------------------------------------- the controls equal their plain twins (X20)
def controls():
    bad = []
    for kind in ("obedient", "placebo"):
        for cell in S.cells():
            for seed, periods in ((3, 5), (11, P)):
                c, be = S.control_client(kind, seed, arm=cell)
                r = S.run_one("symmetric", {"control": kind, "cell": cell}, None, seed, periods=periods, client=c)
                tw = S.run_one("symmetric", S.plain_twin(cell), None, seed, periods=periods)
                try:
                    S.control_matches_twin(r, tw)               # every event but the model overlay, and every period
                except S.ReplayMismatch:
                    bad.append((kind, cell, seed, "events"))
                if r["usable"] != r["opportunities"] or r["matched"] != r["usable"] or be.calls != r["model_calls"]:
                    bad.append((kind, cell, seed, "counts"))
    # the comparator is not vacuous: a different seed's twin is caught
    c, _ = S.control_client("placebo", 3, arm="LC-0")
    r = S.run_one("symmetric", {"control": "placebo", "cell": "LC-0"}, None, 3, periods=P, client=c)
    try:
        S.control_matches_twin(r, S.run_one("symmetric", "ZI-C", None, 4, periods=P))
        bad.append("comparator vacuous")
    except S.ReplayMismatch:
        pass
    return {"bad": bad}


check("controls", controls)


# ---------------------------------------------------------------- an LLM arm: the overlay, replay, tamper
def llm_arm():
    be = Trader()
    c, _ = client(be)
    res = S.run_one("symmetric", "LC-R", None, 5, periods=P, client=c)
    OUT["answers_equal_receipts"] = be.calls == res["model_calls"]        # no refusals here: one answer per receipt
    OUT["start_script"] = next(e for e in res["events"] if e["k"] == "start")["script"]
    opps = [e for e in res["events"] if e["k"] == "opp"]
    keys_ok = all(e["who"] == "model" and {"ps", "rp", "att", "rid", "card", "tpl", "v", "ix", "rule_v", "matched"}
                  <= set(e["llm"]) for e in opps)
    hashes_ok = all(e["llm"]["ps"] == e["llm"]["card"] == hashlib.sha256(res["prompts"][e["llm"]["ps"]].encode())
                    .hexdigest() for e in opps)
    unusable_no_quote = all(e["d"] is None for e in opps if e["r"] is not None)
    rep = S.replay_run(res["events"])
    events = json.loads(json.dumps(res["events"]))
    k = next(i for i, e in enumerate(events) if e["k"] == "opp" and e["r"] is None)
    events[k]["llm"]["rp"] = str(int(events[k]["llm"]["rp"]) + 1000)      # a tampered reply
    try:
        S.replay_run(events)
        tamper = "not caught"
    except S.ReplayMismatch:
        tamper = "caught"
    events = json.loads(json.dumps(res["events"]))
    events[k]["llm"]["ps"] = "0" * 64                                      # a tampered card hash: halts through the seam
    try:
        S.replay_run(events)
        card_tamper = "not caught"
    except S.ReplayMismatch:
        card_tamper = "caught"
    return {"keys_ok": keys_ok, "hashes_ok": hashes_ok, "unusable_no_quote": unusable_no_quote,
            "usable": res["usable"], "unusable": res["unusable"], "replay_same": rep["trace_sha"] == res["trace_sha"],
            "tamper": tamper, "card_tamper": card_tamper,
            "exception_reasons": [r for r in res["unusable"] if r.startswith("exception")]}


check("llm_arm", llm_arm)


# ---------------------------------------------------------------- journal before call, kill at k, resume
def resume():
    out = {}
    full_c, _ = client(Trader())
    full = S.run_one("symmetric", "LC-0", None, 8, periods=P, client=full_c)
    for k in (1, 7, 40):
        d = tempfile.mkdtemp()
        path = os.path.join(d, "run.jsonl")
        c, _ = client(Trader(crash_at=k))
        try:
            S.run_one("symmetric", "LC-0", None, 8, periods=P, client=c, journal=J.Journal(path))
            out[k] = "no crash"
            continue
        except Crash:
            pass
        recs = [json.loads(x) for x in open(path).read().splitlines() if x.strip()]
        req_ids = {r["rid"] for r in recs if r.get("j") == "req"}
        recv_ids = {r["rid"] for r in recs if r.get("j") == "recv"}
        unknown = len(req_ids - recv_ids)                       # the request on disk before the call, no receipt
        c2, _ = client(Trader())
        res = J.resume_from_journal(path, c2)
        out[k] = {"unknown_attempts": unknown,
                  "same_prices": prices(res) == prices(full),
                  "same_decisions": [e.get("d") for e in res["events"] if e["k"] == "opp"]
                  == [e.get("d") for e in full["events"] if e["k"] == "opp"]}
    return out


check("resume", resume)


# ---------------------------------------------------------------- halts: every production failure halts the run
def halts():
    out = {}
    c, _ = client(Trader(), budget=1)                            # the budget: refused before the backend, then halt
    try:
        S.run_one("symmetric", "LC-0", None, 2, periods=P, client=c)
        out["budget"] = "no halt"
    except DC.InfrastructureInterrupt:
        out["budget"] = "halted"
    c, _ = client(Trader(fail=range(1, 100)))                   # the provider never answers: retries, then halt
    try:
        S.run_one("symmetric", "LC-0", None, 2, periods=P, client=c)
        out["infra"] = "no halt"
    except DC.InfrastructureInterrupt as e:
        out["infra"] = f"halted after {len(e.pending['att'])} attempts"

    class Refuse:
        def before_request(self, run, rid, text):
            return None
    c, _ = client(Trader())
    try:
        S.run_one("symmetric", "LC-0", None, 2, periods=P, client=c, gate=Refuse())
        out["gate_refusal"] = "no halt"
    except DC.InfrastructureInterrupt:
        out["gate_refusal"] = "halted"

    class Stop(Exception):
        pass

    class AfterReceipt:
        def before_request(self, run, rid, text):
            return {}

        def settle(self, run, req, recv):
            return {}

        def after_receipt(self, run, recv):
            raise Stop("provider changed")
    c, _ = client(Trader())
    try:
        S.run_one("symmetric", "LC-0", None, 2, periods=P, client=c, gate=AfterReceipt())
        out["after_receipt"] = "no halt"
    except Stop:
        out["after_receipt"] = "halted"

    class AfterError(AfterReceipt):
        def after_receipt(self, run, recv):
            return None

        def after_error(self, run, recv):
            raise Stop("accounting error")
    c, _ = client(Trader(fail={1}))
    try:
        S.run_one("symmetric", "LC-0", None, 2, periods=P, client=c, gate=AfterError())
        out["after_error"] = "no halt"
    except Stop:
        out["after_error"] = "halted"
    c, mgr = client(Trader())
    run = S.Run("symmetric", "LC-0", None, 2, periods=P, client=c)
    run.decider.live._traders[0].endowment = run.decider.live._traders[0].endowment.replaced(model=object())
    try:
        run.run()
        out["custody"] = "no halt"
    except DC.CustodyError:
        out["custody"] = "halted"
    out["runhalt_is_script_halt_base"] = issubclass(SC.ScriptHalt, RunHalt)
    # a trader that loses its seam mid-run halts before any call, never asking through its own handle
    be = Trader()
    c, _ = client(be)
    run = S.Run("symmetric", "LC-0", None, 2, periods=P, client=c)
    a0 = run.model.agents[0]
    from baseagent.capability import Endowment
    a0.endowment = Endowment(**{n: a0.endowment.get(n) for n in a0.endowment.names() if n != "decide"})
    try:
        run.run()
        out["seam_lost"] = "no halt"
    except RunHalt:
        out["seam_lost"] = f"halted; calls by trader 0 after the loss: {sum(1 for e in run.events if e['k'] == 'opp' and e['a'] == 0)}"
    out["no_exception_reasons"] = all(not r.startswith("exception") for r in run.unusable)
    return out


check("halts", halts)


# ---------------------------------------------------------------- one mediated path; the paid gate; blocks; plain
def gates():
    out = {}
    c, _ = client(Trader())
    run = S.Run("symmetric", "LC-0", None, 2, periods=P, client=c)
    a = run.model.agents[1]
    try:
        SC.check_single_path([a], type("Other", (), {"handle": lambda self, aid: object()})())
        out["outside_custody"] = "not refused"
    except ValueError:
        out["outside_custody"] = "refused"
    run.run()
    try:
        run.run()
        out["run_twice"] = "allowed"
    except RuntimeError:
        out["run_twice"] = "refused"
    c, _ = S.control_client("placebo", 2, arm="LC-0")
    rec = DC.RecordedClient([], live=c)
    try:
        S.Run("symmetric", {"control": "placebo", "cell": "LC-0"}, None, 2, periods=P, decider=DC.make(client=rec))
        out["control_resume"] = "allowed"
    except ValueError:
        out["control_resume"] = "refused"
    pins = S.CFG["script"]["pins"]
    good = S.script_record("LC-0")
    pins["LC-0"] = {"seam": good["seam"], "tools": good["tools"], "extras": good["extras"], "draws": good["draws"],
                    "template_sha256": "f" * 64}
    be = Trader()
    try:
        S.Run("symmetric", "LC-0", None, 2, periods=P, client=client(be)[0])
        out["pin_mismatch"] = "accepted"
    except Exception as e:  # noqa: BLE001
        out["pin_mismatch"] = f"refused before any call: {type(e).__name__}, calls={be.calls}"
    pins["LC-0"] = {k: good[k] for k in ("seam", "tools", "extras", "draws", "template_sha256")}
    out["pin_match_pinned"] = S.Run("symmetric", "LC-0", None, 2, periods=P, client=client(Trader())[0]).script["pinned"]
    pins.clear()
    from augment.backends import openrouter as OR
    from baseagent.production import llm_runner as LR
    luna = json.loads((ROOT / "experiments/harness/llm_uniformity.json").read_text())
    prof = next(e["profile"] for e in luna["models"] if e["model"] == "gpt-6-luna" and e["condition"] == "core")

    def refuse(*a, **k):
        raise OR.BackendError("offline")
    fr = LR.client_for(prof, transport=refuse, endpoint_snapshot=OR.load_snapshot(prof["slug"])).for_run()
    out["for_run_custody"] = type(fr).__name__
    c, _ = client(Trader())
    run = S.Run("symmetric", "LC-0", None, 2, periods=P, client=c)
    a = run.model.agents[0]
    a.endowment = a.endowment.replaced(decide=object())
    try:
        SC.check_single_path(run.model.agents, run.decider.live)
        out["second_path"] = "not refused"
    except ValueError:
        out["second_path"] = "refused"
    try:                                # E2-12: no production client outside the pilot's or the confirmatory scope
        LR.client_for(prof).for_run()
        out["paid_gate"] = "not refused"
    except Exception as e:  # noqa: BLE001
        out["paid_gate"] = f"refused: {type(e).__name__}: {e}"
    try:
        S.Run("symmetric", "LC-0", None, 2, periods=P, client=DC.MediatedClient(Trader(), PROFILE))
        out["client_custody"] = "accepted"
    except ValueError:
        out["client_custody"] = "refused"
    sched = [S.block_schedule(b) for b in range(3)]
    out["blocks"] = {"deterministic": sched == [S.block_schedule(b) for b in range(3)],
                     "permutations": all(sorted(s) == sorted(S.cells()) for s in sched),
                     "differ": len({tuple(s) for s in sched}) > 1,
                     "complete": S.complete_blocks({(0, x): {"seed": S.block_seed(0)} for x in S.required_arms()}
                                                   | {(1, "LC-0"): {"seed": S.block_seed(1)}}
                                                   | {(2, x): {"seed": 7} for x in S.required_arms()}) == [0]}
    w = S.CFG["worlds"]["symmetric"]
    direct = CDAMarketModel((w["values"], w["costs"]), institution="kevin_cda", seed=4, c_min=10, v_max=110,
                            grid_low=10, grid_step=5, turns=20, quiescence=8, initial_wealth=100)
    direct.run(P)
    out["plain_equals_model"] = prices(S.run_one("symmetric", "ZI-C", None, 4, periods=P)) == \
        [r["prices"] for r in direct.period_records]
    out["code_identity_schema"] = S.CODE_ID["identity"]
    return out


check("gates", gates)


def block():
    import shutil
    d = tempfile.mkdtemp()
    try:
        res = S.run_block(0, lambda label: client(Trader())[0], d, periods=1)
        sched = json.loads(open(os.path.join(d, "block-0", "schedule.json")).read())
        return {"complete": S.complete_blocks({(0, k): v for k, v in res.items()}) == [0],
                "all_arms": sorted(res) == sorted(S.required_arms()),
                "schedule_first": sorted(sched["order"]) == sorted(S.required_arms()),
                "seeds": all(v["seed"] == sched["seed"] for v in res.values()),
                "journals": sorted(f for f in os.listdir(os.path.join(d, "block-0")) if f.endswith(".jsonl"))
                == sorted(f"{c}.jsonl" for c in S.cells())}
    finally:
        shutil.rmtree(d)


check("block", block)

print(json.dumps(OUT, default=str))
