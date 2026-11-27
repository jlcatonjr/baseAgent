"""The operator's pause (E2-15), checked in a child process (importing the driver binds the production layer). Prints
one JSON object {check: result}. No model call, no network, no key: scripted backends in worker threads, temporary
ledgers and journals. The configuration file is never edited: the caps a ready plan needs, and the pause flag, are set
on the loaded CFG only."""
import copy
import hashlib
import json
import os
import pathlib
import shutil
import sys
import tempfile
import threading
import time

ROOT = pathlib.Path(sys.argv[1])
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "Projects/AgenticCapital/experiment2/sim"))

import ac_sim_exp2 as S                                                       # noqa: E402  (binds the production layer)
from baseagent.production import decider as DC, llm_runner as LR             # noqa: E402
from baseagent.production import identity as ID, journal as J, spend as SP   # noqa: E402

PP = S._pilot_controls()
_CODE = S.compose_identity()
S.compose_identity = lambda: _CODE
TMP = pathlib.Path(tempfile.mkdtemp())
PP.ledger_path = lambda d: TMP / "pilot-ledger" / d / "ledger.jsonl"          # never the machine's fixed ledger
OUT = {}
SECRET = "sk-test-SECRET-not-a-key"
PROFILE = {"provider": "scripted", "slug": "test-backend", "temperature": None}
CFG0 = copy.deepcopy(S.CFG)
CALLS = {"n": 0}
LOCK = threading.Lock()


def check(name, fn):
    try:
        OUT[name] = fn()
    except BaseException as e:  # noqa: BLE001 - reported to the parent test
        import traceback
        OUT[name] = f"ERROR {type(e).__name__}: {e} {traceback.format_exc()[-1500:]}"


def ready_caps():
    S.CFG.clear()
    S.CFG.update(copy.deepcopy(CFG0))
    for st in ("none", "low", "medium"):
        S.CFG["settings"][st]["cap_usd_per_run"] = 100.0
    S.CFG["spend_cap_usd_per_run"] = 200.0
    S.CFG["llm"]["concurrency"]["confirmatory"] = {"workers": 4, "blocks_in_flight": 1}
    S.CFG["llm"]["concurrency"]["seconds_per_call_bound"] = {"none": 1.0, "low": 1.0, "medium": 1.0}
    S.CFG["periods_per_run"] = 1


def restore():
    S.CFG.clear()
    S.CFG.update(copy.deepcopy(CFG0))


LUNA = {"provider": "OpenAI", "model": "openai/gpt-6-luna"}
CLEAN = dict(LUNA, reasoning_present=False, reasoning_tokens=0, finish_reason="stop", prompt_tokens=100,
             completion_tokens=2, cost=0.00001)


class Trader:
    """A deterministic scripted backend: the reply is a function of the prompt alone, so a run's trace depends only
    on its seed and its calls. `delay` slows every call; `gate_event`, when given, holds each call until it is set."""

    def __init__(self, delay=0.0, gate_event=None, entered=None, on_call=None):
        self.delay, self.gate_event, self.entered, self.on_call = delay, gate_event, entered, on_call

    def answer(self, prompt):
        import re
        with LOCK:
            CALLS["n"] += 1
            n = CALLS["n"]
        if self.on_call is not None:
            self.on_call(n)
        if self.entered is not None:
            with LOCK:
                self.entered["n"] += 1
        try:
            if self.gate_event is not None:
                self.gate_event.wait(30)
            if self.delay:
                time.sleep(self.delay)
        finally:
            if self.entered is not None:
                with LOCK:
                    self.entered["n"] -= 1
        inputs = prompt.split("Inputs for this call:\n", 1)[1].split("\n", 1)[0]
        menu = json.loads(re.search(r"= (\[[^\]]*\])", inputs).group(1))
        r = type("M", (str,), {})(str(menu[int(hashlib.sha256(prompt.encode()).hexdigest(), 16) % len(menu)]))
        r.meta = dict(CLEAN)
        return r


def client(label, trader):
    mt = S.settings()[S.cell_setting(label)]["max_tokens"]
    return DC.endowment_custody(trader, dict(PROFILE, max_tokens=mt), budget=10 ** 6)[0]


def gate(name):
    return S.ConfirmatoryGate(S.confirmatory_plan([1]), TMP / name / "ledger.jsonl", SP.Permit())


def background(fn):
    box = {}

    def go():
        try:
            box["out"] = fn()
        except BaseException as e:  # noqa: BLE001
            box["err"] = e
            box["partial"] = getattr(e, "run_blocks_result", None)
    t = threading.Thread(target=go, daemon=True)
    t.start()
    return t, box


def until(pred, timeout=30.0, step=0.01):
    end = time.time() + timeout
    while time.time() < end:
        if pred():
            return True
        time.sleep(step)
    return False


def status(jd):
    try:
        return json.loads((pathlib.Path(jd) / S.PAUSE_STATUS).read_text())
    except (OSError, ValueError):
        return None


def traces(res):
    return {f"{b}/{lab}": (r["trace_sha"] if r is not None else None)
            for b, runs in res["results"].items() for lab, r in runs.items()}


def failed_attempts(res):
    return sum(len(e["llm"]["att"]) for runs in res["results"].values() for r in runs.values() if r is not None
               for e in (r.get("events") or []) if e.get("k") == "opp" and "llm" in e)


def journal_lines(jd):
    out = {}
    for f in sorted(pathlib.Path(jd).glob("block-*/*.jsonl")):
        out[str(f.relative_to(jd))] = [json.loads(x) for x in f.read_text().splitlines() if x.strip()]
    return out


# ---------------------------------------------------------------- pause and resume, four workers, two blocks
def threads_checks():
    out = {}
    ready_caps()
    ref_dir, jd = TMP / "ref", TMP / "pz" / "journals"
    ref_dir.mkdir(parents=True)
    jd.mkdir(parents=True)
    ref = S.run_blocks([31, 32], lambda label: client(label, Trader(delay=0.002)), str(ref_dir),
                       namespace="confirmatory", gate=gate("ref"), workers=4, blocks_in_flight=1)
    g = gate("pz")
    ctl = g.pause = S.OperatorPause(jd, poll_s=0.05).start()
    CALLS["n"] = 0
    t, box = background(lambda: S.run_blocks([31, 32], lambda label: client(label, Trader(delay=0.002)), str(jd),
                                             namespace="confirmatory", gate=g, workers=4, blocks_in_flight=1))
    out["started"] = until(lambda: CALLS["n"] >= 25)
    (jd / S.PAUSE_FILE).write_text("test\n")
    t_pause = time.time()
    out["quiescent"] = until(lambda: (status(jd) or {}).get("paused") is True and status(jd)["in_flight"] == 0
                             and status(jd)["waiting"] >= 1)
    st = status(jd) or {}
    out["status_keys"] = sorted(st)
    out["status_since_after_pause"] = isinstance(st.get("paused_since"), float) and st["paused_since"] >= t_pause - 0.01
    out["waiting_at_quiescence"] = st.get("waiting")
    n_q = CALLS["n"]
    time.sleep(0.6)
    out["no_call_while_paused"] = CALLS["n"] == n_q
    out["block32_unopened_while_paused"] = not (jd / "block-32").exists()
    out["status_fresh_while_paused"] = time.time() - (status(jd) or {}).get("updated", 0) < 0.5
    (jd / S.PAUSE_FILE).unlink()
    t.join(180)
    ctl.close()
    out["finished"] = not t.is_alive() and "out" in box
    res = box.get("out") or {}
    out["status"] = {str(k): v for k, v in res.get("status", {}).items()}
    out["failures"] = res.get("failures")
    out["same_traces_as_unpaused"] = bool(res) and traces(res) == traces(ref)
    out["no_failed_attempt"] = bool(res) and failed_attempts(res) == 0 and failed_attempts(ref) == 0
    out["records"] = [sorted(r) for r in ctl.records()]
    rec = ctl.records()
    out["interval_ordered"] = len(rec) == 1 and rec[0]["paused"] < rec[0]["resumed"] and rec[0]["seconds"] >= 0.5
    final = status(jd) or {}
    out["final_status"] = {k: final.get(k) for k in ("paused", "in_flight", "waiting", "runner")}
    # the journals: pause / resume lines in the waiting runs; the requests the same as the unpaused run's
    lines = journal_lines(jd)
    ref_lines = journal_lines(ref_dir)
    kinds = [r["kind"] for recs in lines.values() for r in recs if r.get("j") == "pause"]
    out["pause_lines"] = kinds.count("pause")
    out["resume_lines"] = kinds.count("resume")
    pairs_ok = True
    for recs in lines.values():
        ps = [i for i, r in enumerate(recs) if r.get("j") == "pause"]
        for a, b in zip(ps[::2], ps[1::2]):
            if not (recs[a]["kind"] == "pause" and recs[b]["kind"] == "resume" and recs[a]["rid"] == recs[b]["rid"]
                    and recs[b]["wall"] >= recs[a]["wall"]):
                pairs_ok = False
            nxt = next((r for r in recs[b + 1:] if r.get("j") == "req"), None)
            if nxt is not None and nxt["rid"] != recs[b]["rid"]:
                pairs_ok = False                       # the request after a resume carries the rid that waited
        if len(ps) % 2:
            pairs_ok = False
    out["pause_resume_pairs"] = pairs_ok
    # the ledger's row id depends on the order of reservations across runs, so it is left out; the reservation is kept
    strip = lambda recs: [{k: v for k, v in r.items() if k not in ("wall", "latency_ms", "exp2_ledger")}  # noqa: E731
                          for r in recs if r.get("j") in ("req", "recv")]
    out["same_requests_as_unpaused"] = all(strip(lines[k]) == strip(ref_lines[k]) for k in ref_lines) \
        and sorted(lines) == sorted(ref_lines)
    # every journal still reconciles and replays (journal_state, replay_run)
    fin = []
    for k in lines:
        try:
            J.finalize_journal(str(jd / k))
            fin.append("ok")
        except Exception as e:  # noqa: BLE001
            fin.append(f"{k}: {type(e).__name__}: {e}"[:200])
    out["finalize"] = sorted(set(fin))
    # a journal cut just after a resume line resumes to the same run (resume_from_journal), and one cut just after a
    # pause line too (the process stopped during the pause)
    paused_runs = [k for k, recs in lines.items() if any(r.get("j") == "pause" for r in recs)]
    out["paused_runs"] = len(paused_runs)
    resumed = []
    for kind in ("resume", "pause"):
        k = paused_runs[0]
        raw = (jd / k).read_text().splitlines(keepends=True)
        cut = next(i for i, x in enumerate(raw) if json.loads(x).get("j") == "pause" and json.loads(x)["kind"] == kind)
        p2 = TMP / f"cut-{kind}.jsonl"
        p2.write_text("".join(raw[:cut + 1]))
        label = pathlib.Path(k).stem
        r2 = J.resume_from_journal(str(p2), client(label, Trader()), gate=gate(f"cut-{kind}"))
        orig = res["results"][int(k.split("/")[0].split("-")[1])][label]
        resumed.append(r2["trace_sha"] == orig["trace_sha"])
        J.finalize_journal(str(p2))
    out["resume_after_cut"] = resumed
    restore()
    return out


check("threads", threads_checks)


# ---------------------------------------------------------------- a full stop during a pause wakes every waiter
def stop_checks():
    out = {}
    ready_caps()
    jd = TMP / "stop" / "journals"
    jd.mkdir(parents=True)
    g = gate("stop")
    ctl = g.pause = S.OperatorPause(jd, poll_s=30.0)          # a long poll: only the stop event can wake them in time
    CALLS["n"] = 0
    t, box = background(lambda: S.run_blocks([33], lambda label: client(label, Trader(delay=0.002)), str(jd),
                                             namespace="confirmatory", gate=g, workers=4, blocks_in_flight=1))
    out["started"] = until(lambda: CALLS["n"] >= 10)
    (jd / S.PAUSE_FILE).write_text("test\n")
    out["quiescent"] = until(lambda: ctl.in_flight == 0 and ctl.waiting >= 1 and ctl.paused)
    waiting = ctl.waiting
    out["waiting"] = waiting
    t0 = time.time()
    g.full_stop("operator test stop")
    t.join(10)
    out["woke_seconds_lt_2"] = (time.time() - t0) < 2.0 and not t.is_alive()
    res = box.get("out") or box.get("partial") or {}
    out["final"] = g.final
    out["failures_halted"] = sorted({v.split(":")[0] for v in res.get("failures", {}).values()})
    out["status"] = sorted(set(res.get("status", {}).values()))
    out["after"] = {"in_flight": ctl.in_flight, "waiting": ctl.waiting}
    stops = [r for recs in journal_lines(jd).values() for r in recs if r.get("j") == "pause" and r["kind"] == "stop"]
    out["stop_lines_equal_waiting"] = len(stops) == waiting
    # the scheduler waiting with nothing in flight (PAUSE before the start) is woken by a full stop too
    jd2 = TMP / "stop2" / "journals"
    jd2.mkdir(parents=True)
    (jd2 / S.PAUSE_FILE).write_text("test\n")
    g2 = gate("stop2")
    g2.pause = S.OperatorPause(jd2, poll_s=30.0)
    t2, box2 = background(lambda: S.run_blocks([34], lambda label: client(label, Trader()), str(jd2),
                                               namespace="confirmatory", gate=g2, workers=4, blocks_in_flight=1))
    time.sleep(0.3)
    out["idle_alive_while_paused"] = t2.is_alive()
    out["idle_no_block"] = not (jd2 / "block-34").exists()
    t0 = time.time()
    g2.full_stop("operator test stop")
    t2.join(10)
    out["idle_woke_seconds_lt_2"] = (time.time() - t0) < 2.0 and not t2.is_alive()
    out["idle_result"] = {k: v for k, v in (box2.get("out") or {}).items()}
    restore()
    return out


check("stop", stop_checks)


# ---------------------------------------------------------------- no new block opens while paused
def block_checks():
    out = {}
    ready_caps()
    jd = TMP / "blk" / "journals"
    jd.mkdir(parents=True)
    g = gate("blk")
    g.pause = S.OperatorPause(jd, poll_s=0.05)
    called = []
    (jd / S.PAUSE_FILE).write_text("test\n")
    out["open_block_refused"] = g.open_block(lambda: called.append(1) or "opened") is None and not called
    t, box = background(lambda: S.run_blocks([35], lambda label: client(label, Trader()), str(jd),
                                             namespace="confirmatory", gate=g, workers=4, blocks_in_flight=1))
    time.sleep(0.5)
    out["no_block_while_paused"] = not (jd / "block-35").exists() and t.is_alive()
    (jd / S.PAUSE_FILE).unlink()
    t.join(120)
    res = box.get("out") or {}
    out["opened_after_resume"] = (jd / "block-35" / "schedule.json").exists()
    out["status"] = {str(k): v for k, v in res.get("status", {}).items()}
    out["open_block_after_resume"] = g.open_block(lambda: "opened") == "opened"
    restore()
    return out


check("block", block_checks)


# ---------------------------------------------------------------- the in-flight count
class FakeRun:
    def __init__(self, cell="LC-0", block=1):
        self.run_info = {"cell": cell, "block": block}
        self.decider = None


def inflight_checks():
    out = {}
    ready_caps()
    jd = TMP / "inf" / "journals"
    jd.mkdir(parents=True)
    g = gate("inf")
    ctl = g.pause = S.OperatorPause(jd, poll_s=0.05).start()
    go, entered = threading.Event(), {"n": 0}
    t, box = background(lambda: S.run_blocks([36], lambda label: client(label, Trader(gate_event=go, entered=entered)),
                                             str(jd), namespace="confirmatory", gate=g, workers=3,
                                             blocks_in_flight=1))
    out["three_calls_out"] = until(lambda: entered["n"] == 3)
    (jd / S.PAUSE_FILE).write_text("test\n")
    out["seen"] = until(lambda: ctl.paused)
    out["in_flight_while_held"] = ctl.in_flight
    out["status_in_flight_while_held"] = until(lambda: (status(jd) or {}).get("in_flight") == 3)
    out["not_quiescent"] = (status(jd) or {}).get("quiescent") is False
    go.set()
    out["drained"] = until(lambda: ctl.in_flight == 0 and ctl.waiting >= 1)
    st = status(jd) or {}
    out["status_quiescent"] = st.get("in_flight") == 0 and st.get("quiescent") is True and st.get("paused") is True
    out["waiting_le_workers"] = 1 <= st.get("waiting", 0) <= 3
    (jd / S.PAUSE_FILE).unlink()
    t.join(120)
    ctl.close()
    out["finished"] = "out" in box and set(box["out"]["status"].values()) == {"closed"}
    out["end_in_flight"] = ctl.in_flight
    # the count is exact when an attempt ends without a call: an error in the gate, a refusal, or a raise after it
    h = gate("inf2")
    h.pause = c2 = S.OperatorPause(TMP / "inf2", poll_s=0.05)

    def boom(*_a):
        raise ValueError("an error in the gate")
    h._admitted = boom
    try:
        h.before_request(FakeRun(), 1, "x")
    except ValueError:
        pass
    out["after_gate_error"] = c2.in_flight
    h._admitted = lambda *_a: None
    out["refused_returns_none"] = h.before_request(FakeRun(), 2, "x") is None
    out["after_refusal"] = c2.in_flight
    h._admitted = lambda *_a: {}
    h.before_request(FakeRun(), 3, "x")
    out["admitted"] = c2.in_flight
    h.after_error(FakeRun(), {"rid": 3})
    out["after_error_receipt"] = c2.in_flight
    h.before_request(FakeRun(), 4, "x")
    h.before_request(FakeRun(), 5, "x")        # a stale count (no receipt: the call raised) is cleared, not doubled
    out["stale_cleared"] = c2.in_flight
    h.active = 1
    h.run_ended()
    out["after_run_ended"] = c2.in_flight
    # without a pause (the probe, rule runs, Experiment 1's paths) the gate behaves as before
    n = gate("nopause")
    n._admitted = lambda *_a: {"x": 1}
    out["no_pause_passthrough"] = n.before_request(FakeRun(), 1, "x") == {"x": 1} and n.pause is None
    out["release_unadmitted_refused"] = "never admitted" in _err(lambda: c2.release())
    restore()
    return out


def _err(fn):
    try:
        fn()
    except Exception as e:  # noqa: BLE001
        return str(e)
    return "no error"


check("inflight", inflight_checks)


# ---------------------------------------------------------------- the drain's deadline and llm.pause
def drain_checks():
    out = {}
    ready_caps()
    out["config_has_no_pause_block"] = "pause" not in CFG0["llm"]
    out["default"] = S.pause_settings()
    p0 = S.confirmatory_plan([1])
    out["shape_pause"] = p0["shape"]["pause"]
    out["stopping_rule"] = "operator_pause" in S.STOPPING_RULES and "operator_pause" in p0["shape"]["stopping_rules"]
    for bad in ("yes", 1, None):
        S.CFG["llm"]["pause"] = {"exclude_from_drain_deadline": bad}
        out[f"malformed_{bad!r}"] = _err(S.pause_settings) if bad is not None else _err(S.pause_settings)
    S.CFG["llm"]["pause"] = "on"
    out["malformed_block"] = _err(S.pause_settings)
    S.CFG["llm"]["pause"] = {"exclude_from_drain_deadline": True}
    out["flag_moves_shape"] = S.confirmatory_plan([1])["shape_sha256"] != p0["shape_sha256"]

    def drained(flag):
        ready_caps()
        if flag is not None:
            S.CFG["llm"]["pause"] = {"exclude_from_drain_deadline": flag}
        d = TMP / f"drain-{flag}"
        d.mkdir(parents=True)
        g = gate(f"drain-{flag}")
        g.pause = S.OperatorPause(d, poll_s=0.05)
        now = time.time()
        g.state, g.drain_started, g.drain_deadline, g.active = "draining", now, now + 0.3, 1
        g.breaches = ["a test breach"]
        (d / S.PAUSE_FILE).write_text("test\n")
        g.paused()
        time.sleep(0.5)                                      # the deadline passes during the pause
        g.check_deadline()
        r = {"halted_during_pause": g.state == "halted", "final": g.final,
             "left_positive": (g.deadline_left() or 0) > 0 if g.state != "halted" else None}
        (d / S.PAUSE_FILE).unlink()
        g.paused()
        time.sleep(0.45)                                     # 0.3 s of unpaused drain time has now passed
        g.check_deadline()
        r["halted_after_resume"] = g.state == "halted"
        return r
    out["flag_absent"] = drained(None)
    out["flag_false"] = drained(False)
    out["flag_true"] = drained(True)
    restore()
    return out


check("drain", drain_checks)


# ---------------------------------------------------------------- the summaries: confirmatory_run and pilot_run
def summary_checks():
    out = {}
    ready_caps()
    S.PAUSE_POLL_S = 0.05
    p = S.confirmatory_plan([1])
    jd, ledger = TMP / "sum" / "journals", TMP / "sum" / "ledger.jsonl"
    real = (ID.require_confirmatory_exp2, LR.client_for, S.confirmatory_paths, ID.require_pilot_exp2)

    def pause_once(target):
        def on_call(n):
            if n == 15:
                (pathlib.Path(target()) / S.PAUSE_FILE).write_text("test\n")
                threading.Timer(0.4, lambda: (pathlib.Path(target()) / S.PAUSE_FILE).unlink()).start()
        return on_call
    where = {"jd": jd}

    def fake_client_for(profile, key=None, permit=None):
        c = DC.endowment_custody(Trader(on_call=pause_once(lambda: where["jd"])),
                                 dict(PROFILE, max_tokens=profile["max_tokens"]), budget=10 ** 6)[0]
        return type("F", (), {"for_run": staticmethod(lambda: c)})()
    S.confirmatory_paths = lambda plan: (ledger, jd)
    ID.require_confirmatory_exp2 = lambda s: {"plan": p}
    LR.client_for = fake_client_for
    try:
        CALLS["n"] = 0
        s1 = S.confirmatory_run(p, SECRET)
        out["conf_pauses"] = len(s1["pauses"])
        iv = s1["pauses"][0] if s1["pauses"] else {}
        out["conf_interval"] = bool(iv) and iv["resumed"] > iv["paused"] and iv["seconds"] >= 0.3
        out["conf_saved"] = json.loads((jd / "summary.json").read_text())["pauses"] == json.loads(json.dumps(s1["pauses"]))
        out["conf_complete"] = sorted(s1["status"].values()) == ["closed"] and not s1["failures"] and not s1["stopped"]
        out["conf_status_ended"] = (status(jd) or {}).get("runner")
        out["conf_no_prior_stop"] = S._prior_stop(jd) is None          # a pause is never a stop
        # the planning pilot
        pd = TMP / "pilot" / "journals"
        pd.mkdir(parents=True)
        where["jd"] = pd
        ID.require_pilot_exp2 = lambda s: {"approval": {"spend_cap_usd": 50.0}}
        CALLS["n"] = 0
        s2 = S.pilot_run(S.pilot_plan([1], periods=1), SECRET, journal_dir=str(pd), workers=4)
        out["pilot_pauses"] = len(s2["pauses"])
        iv = s2["pauses"][0] if s2["pauses"] else {}
        out["pilot_interval"] = bool(iv) and iv["resumed"] > iv["paused"]
        out["pilot_saved"] = json.loads((pd / "summary.json").read_text())["pauses"] == json.loads(json.dumps(s2["pauses"]))
        out["pilot_closed"] = sorted(set(s2["status"].values())) == ["closed"] and not s2["failures"]
        out["pilot_status_ended"] = (status(pd) or {}).get("runner")
    finally:
        ID.require_confirmatory_exp2, LR.client_for, S.confirmatory_paths, ID.require_pilot_exp2 = real
        S.PAUSE_POLL_S = 1.0
        restore()
    return out


check("summary", summary_checks)
shutil.rmtree(TMP, ignore_errors=True)
print(json.dumps(OUT, default=str))
