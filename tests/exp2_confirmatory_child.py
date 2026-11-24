"""The confirmatory runner (E2-12; @security e2-12-confirmatory-runner-design-2026-11-23, CONDITIONAL PASS, conditions
1-11), checked in a child process (importing the driver binds the production layer). Prints one JSON object
{check: result}. No model call, no network, no key: scripted backends, temporary ledgers and journals, a non-terminal
stdin. The configuration file is never edited: the caps a ready plan needs are set on the loaded CFG only."""
import copy
import hashlib
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import time
import types

ROOT = pathlib.Path(sys.argv[1])
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "Projects/AgenticCapital/experiment2/sim"))

import ac_sim_exp2 as S                                                       # noqa: E402  (binds the production layer)
from baseagent.production import decider as DC, llm_runner as LR             # noqa: E402
from baseagent.production import identity as ID, spend as SP                 # noqa: E402

PP = S._pilot_controls()
_CODE = S.compose_identity()
S.compose_identity = lambda: _CODE
TMP = pathlib.Path(tempfile.mkdtemp())
OUT = {}
SECRET = "sk-test-SECRET-not-a-key"
PROFILE = {"provider": "scripted", "slug": "test-backend", "temperature": None}
LOW = "LC-0-M"
CFG0 = copy.deepcopy(S.CFG)


def check(name, fn):
    try:
        OUT[name] = fn()
    except BaseException as e:  # noqa: BLE001 - reported to the parent test
        OUT[name] = f"ERROR {type(e).__name__}: {e}"[:400]


def refusal(fn):
    try:
        fn()
    except (RuntimeError, ValueError, SP.Refused) as e:
        return str(e)
    return "no refusal"


def stopped(fn):
    try:
        fn()
    except LR.Halted as e:
        return f"{type(e).__name__}: {e}"
    return "no stop"


def ready_caps(none=50.0, low=100.0, approval=200.0):
    """A ready plan's caps, on the loaded CFG only (the file is unchanged)."""
    S.CFG.clear()
    S.CFG.update(copy.deepcopy(CFG0))
    S.CFG["settings"]["none"]["cap_usd_per_run"] = none
    S.CFG["settings"]["low"]["cap_usd_per_run"] = low
    S.CFG["settings"]["medium"]["cap_usd_per_run"] = low
    S.CFG["spend_cap_usd_per_run"] = approval
    S.CFG["llm"]["concurrency"]["confirmatory"] = {"workers": 1, "blocks_in_flight": 1}
    S.CFG["llm"]["concurrency"]["seconds_per_call_bound"] = {"none": 1.0, "low": 1.0, "medium": 1.0}


def restore():
    S.CFG.clear()
    S.CFG.update(copy.deepcopy(CFG0))


class Trader:
    def __init__(self, meta, reply=None):
        self.meta, self.reply = meta, reply

    def answer(self, prompt):
        import re
        inputs = prompt.split("Inputs for this call:\n", 1)[1].split("\n", 1)[0]
        menu = json.loads(re.search(r"= (\[[^\]]*\])", inputs).group(1))
        r = type("M", (str,), {})(self.reply if self.reply is not None else
                                  str(menu[int(hashlib.sha256(prompt.encode()).hexdigest(), 16) % len(menu)]))
        r.meta = dict(self.meta)
        return r


LUNA = {"provider": "OpenAI", "model": "openai/gpt-6-luna"}
CLEAN = dict(LUNA, reasoning_present=False, reasoning_tokens=0, finish_reason="stop", prompt_tokens=100,
             completion_tokens=2, cost=0.00001)
REASONED = dict(CLEAN, reasoning_present=True, reasoning_tokens=40)


def client_for_label(label, meta=CLEAN, reply=None):
    mt = S.settings()[S.cell_setting(label)]["max_tokens"]
    return DC.endowment_custody(Trader(meta, reply), dict(PROFILE, max_tokens=mt), budget=10 ** 6)[0]


# ---------------------------------------------------------------- the plan: two hashes, ready, what it binds
def plan_checks():
    out = {}
    restore()
    p = S.confirmatory_plan([1, 2])
    out["draft_not_ready"] = p["ready"] is False and any("cap_usd_per_run is not set" in r for r in p["not_ready"])
    out["approval_cap_unset"] = "spend_cap_usd_per_run is not set" in p["not_ready"]
    out["shape_keys"] = sorted(k for k in ("schedules", "stopping_rules", "rule_arms", "periods", "world", "retries",
                                           "trader_budget", "families", "gate_sources") if k in p["shape"])
    out["gate_sources"] = sorted(p["gate_sources"])
    out["binding_keys"] = sorted(p["binding"])
    S.CFG["harness"] = dict(S.CFG["harness"], commit="1" * 40)        # B10 fills the harness: shape unchanged
    q = S.confirmatory_plan([1, 2])
    out["harness_moves_plan_not_shape"] = q["shape_sha256"] == p["shape_sha256"] and q["plan_sha256"] != p["plan_sha256"]
    restore()
    S.CFG["settings"]["medium"]["max_tokens"] = 2048
    out["setting_moves_shape"] = S.confirmatory_plan([1, 2])["shape_sha256"] != p["shape_sha256"]
    restore()
    out["blocks_move_shape"] = S.confirmatory_plan([1, 3])["shape_sha256"] != p["shape_sha256"]
    real = S._gate_files
    S._gate_files = lambda: dict(real(), **{"spend.py": "0" * 64})
    out["gate_source_moves_shape"] = S.confirmatory_plan([1, 2])["shape_sha256"] != p["shape_sha256"]
    S._gate_files = real
    out["reproducible"] = S.confirmatory_plan([1, 2])["plan_sha256"] == p["plan_sha256"]
    ready_caps(none=0.01)
    out["cap_below_worst_run"] = [r for r in S.confirmatory_plan([1])["not_ready"] if "below its worst-case" in r][:1]
    ready_caps(low=500.0)
    out["cap_above_approval"] = [r for r in S.confirmatory_plan([1])["not_ready"] if "above spend_cap" in r][:1]
    ready_caps()
    S.CFG["llm"]["concurrency"]["confirmatory"] = {"workers": 1, "blocks_in_flight": 4}
    S.CFG["llm"]["concurrency"]["drain_deadline_hours"] = 24
    short = S.confirmatory_plan([1])                     # 4 blocks of 12 runs at 3,000 s each, one worker: 40 h
    out["drain_too_short"] = [x for x in short["not_ready"] if "shorter than its worst case" in x][:1]
    out["drain_hours"] = short["worst_case_drain_hours"]
    S.CFG["llm"]["concurrency"]["seconds_per_call_bound"] = {"none": 1.0, "low": None, "medium": None}
    out["bound_unset"] = [x for x in S.confirmatory_plan([1])["not_ready"] if "seconds_per_call_bound" in x][:1]
    ready_caps()
    r = S.confirmatory_plan([1, 2])
    out["ready"] = r["ready"]
    out["plan_total"] = r["plan_total_cap_usd"] == (8 * 50.0 + 4 * 100.0) * 2
    restore()
    return out


check("plan", plan_checks)


# ---------------------------------------------------------------- settings, profiles, families
def cells_checks():
    restore()
    out = {"none_profile_byte_identical": S.cell_profile("LC-0") == PP.profile_for("none"),
           "low_profile": S.cell_profile(LOW) == PP.profile_for("medium"),
           "pilot_settings_from_config": PP.SETTINGS == {k: dict(reasoning=v["reasoning"], max_tokens=v["max_tokens"])
                                                         for k, v in S.settings().items()},
           "unknown_cell": refusal(lambda: S.cell_setting("LX-9")),
           "families": S.families()}
    S.CFG["cells"]["LC-0"] = dict(S.CFG["cells"]["LC-0"], setting="nope")
    out["unknown_setting"] = refusal(lambda: S.cell_setting("LC-0"))
    restore()
    S.CFG["settings"]["default"] = {"reasoning": None, "max_tokens": 4096, "contract": "no-key", "cap_usd_per_run": 1}
    out["no_key_profile_has_no_reasoning"] = "reasoning" not in S.setting_profile("default")
    S.CFG["cells"]["LC-0"] = dict(S.CFG["cells"]["LC-0"], setting="default")
    out["registered_cell_refuses_no_key"] = refusal(lambda: S.cell_setting("LC-0"))
    restore()
    prim, sec = set(S.required_arms("primary")), set(S.required_arms("secondary (X16, X23)"))
    out["secondary_arms"] = sorted(sec - set(S.CFG["rule_arms"]))
    out["primary_excludes_secondary"] = not any(a.split(":")[-1].endswith("-M") for a in prim)
    seed = S.block_seed(1)
    res = {(1, a): {"seed": seed} for a in S.required_arms()}
    res[(1, LOW)] = None                                     # a secondary failure
    out["primary_complete_despite_secondary"] = S.complete_blocks(res, family="primary") == [1]
    out["secondary_incomplete"] = S.complete_blocks(res, family="secondary (X16, X23)") == []
    out["all_incomplete"] = S.complete_blocks(res) == []
    return out


check("cells", cells_checks)


# ---------------------------------------------------------------- the gate: ledger, caps, halts, served
class FakeRun:
    def __init__(self, cell="LC-0", block=1):
        self.run_info = {"block": block, "cell": cell}
        mt = S.settings()[S.cell_setting(cell)]["max_tokens"]
        self.decider = types.SimpleNamespace(client=types.SimpleNamespace(profile={"max_tokens": mt}))


def gate_checks():
    out = {}
    ready_caps()
    p = S.confirmatory_plan([1, 2])
    d = TMP / "gate"
    permit = SP.Permit()
    g = S.ConfirmatoryGate(p, d / "ledger.jsonl", permit)
    req = g.before_request(FakeRun(), 1, "a card " * 100)
    out["reserved"] = req["exp2_reserve"] > 0
    permit.consume()                                          # the reservation armed one permit
    out["second_consume"] = refusal(permit.consume)
    g.settle(FakeRun(), req, {"meta": {"cost": 0.00001}})
    rows = [json.loads(x) for x in (d / "ledger.jsonl").read_text().splitlines()]
    out["keys"] = rows[0]["key"] == f"{p['plan_sha256'][:12]}/b1/LC-0"
    out["low_reserves_more"] = g.before_request(FakeRun(LOW), 2, "a card " * 100)["exp2_reserve"] > 10 * req["exp2_reserve"]
    out["not_ready_refused"] = refusal(lambda: S.ConfirmatoryGate(dict(p, ready=False), d / "l2.jsonl", permit))
    # a cost above its reservation halts after the receipt is written
    h = S.ConfirmatoryGate(p, d / "ledger.jsonl", SP.Permit())
    rq = h.before_request(FakeRun(), 3, "a card")
    h.settle(FakeRun(), rq, {"meta": {"cost": rq["exp2_reserve"] * 10}})
    out["cost_above_reservation"] = stopped(lambda: h.after_receipt(FakeRun(), {"rid": 3, "meta": dict(CLEAN)}))
    # the cap: a tiny per-run cap stops at the first reservation past it
    ready_caps(none=1e-6, low=1e-6, approval=1.0)
    tiny = S.confirmatory_plan([1])
    tiny = dict(tiny, ready=True)                             # the cap check is the ledger's, not the plan's, here
    c = S.ConfirmatoryGate(tiny, d / "tiny.jsonl", SP.Permit())
    out["cap_returns_none"] = c.before_request(FakeRun(), 1, "a card " * 100) is None and c.capped
    out["after_cap_no_call"] = stopped(lambda: c.before_request(FakeRun("LU-0"), 2, "a card"))   # a full stop
    ready_caps()
    served = S.ConfirmatoryGate(p, d / "ledger.jsonl", SP.Permit())
    out["served_other"] = stopped(lambda: served.after_receipt(FakeRun(), {"rid": 1, "meta": dict(CLEAN, provider="Azure")}))
    restore()
    return out


check("gate", gate_checks)


# ---------------------------------------------------------------- the approval binding and the security row
def verify_checks():
    out = {}
    ready_caps()
    p = S.confirmatory_plan([1])
    scope = dict(plan=p, args=dict(blocks=[1]))
    real = ID.check_security_row
    seen = []
    ID.check_security_row = lambda top, item, sha, row: seen.append((item, sha, row))
    try:
        out["ok"] = S.verify_confirmatory(scope, {"plan_sha256": p["plan_sha256"], "security_row": "T"})["plan"][
            "plan_sha256"] == p["plan_sha256"]
        out["row_checked"] = seen == [("EXP2", p["plan_sha256"], "T")]
        out["no_plan_sha"] = refusal(lambda: S.verify_confirmatory(scope, {"security_row": "T"}))
        out["other_plan"] = refusal(lambda: S.verify_confirmatory(scope, {"plan_sha256": "0" * 64,
                                                                          "security_row": "T"}))
        out["no_row"] = refusal(lambda: S.verify_confirmatory(scope, {"plan_sha256": p["plan_sha256"]}))
        out["scope_differs"] = refusal(lambda: S.verify_confirmatory(dict(scope, args=dict(blocks=[2])),
                                                                     {"plan_sha256": p["plan_sha256"]}))
        restore()
        out["not_ready"] = refusal(lambda: S.verify_confirmatory(dict(plan=S.confirmatory_plan([1]),
                                                                      args=dict(blocks=[1])), {}))
    finally:
        ID.check_security_row = real
        restore()
    # require_confirmatory_exp2's order: a malformed scope; then require_paid_exp2 (the draft); then the terminal
    S.CONFIRMATORY_SCOPE = {"plan": 1}
    out["malformed"] = refusal(lambda: ID.require_confirmatory_exp2(S))
    S.CONFIRMATORY_SCOPE = scope
    out["draft"] = refusal(lambda: ID.require_confirmatory_exp2(S))
    rp = ID.require_paid_exp2
    ID.require_paid_exp2 = lambda s: {"template_pins": {}}
    try:
        out["no_terminal"] = refusal(lambda: ID.require_confirmatory_exp2(S))
    finally:
        ID.require_paid_exp2 = rp
        S.CONFIRMATORY_SCOPE = None
    return out


check("verify", verify_checks)


def security_row_checks():
    """check_security_row against a temporary checkout with a bare origin (git config neutralised)."""
    out = {}
    d = TMP / "rows"
    bare, work = d / "origin.git", d / "work"
    env = dict(os.environ, GIT_CONFIG_GLOBAL="/dev/null", GIT_CONFIG_NOSYSTEM="1")
    git = lambda *a, cwd=work: subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", *a],  # noqa: E731
                                              cwd=cwd, check=True, capture_output=True, env=env)
    d.mkdir(parents=True)
    git("init", "--bare", "-b", "main", str(bare), cwd=d)
    git("clone", str(bare), str(work), cwd=d)
    sha = "a" * 64
    log = work / "references" / "security-decisions.log.csv"
    log.parent.mkdir()

    def push(rows):
        log.write_text("timestamp,requesting_agent,action_reviewed,verdict,conditions,conditions_verified\n"
                       + "".join(r + "\n" for r in rows))
        git("add", "-A")
        git("commit", "-m", "log", "--allow-empty")
        git("push", "origin", "HEAD:main")
    push([f'T1,security,"EXP2 confirmatory plan {sha}",PASS,,'])
    out["pass"] = refusal(lambda: ID.check_security_row(str(work), "EXP2", sha, "T1"))
    out["wrong_row"] = refusal(lambda: ID.check_security_row(str(work), "EXP2", sha, "T9"))
    push([f'T1,security,"EXP2 confirmatory plan {sha}",CONDITIONAL PASS,1. x,pending'])
    out["conditional_unverified"] = refusal(lambda: ID.check_security_row(str(work), "EXP2", sha, "T1"))
    push([f'T1,security,"EXP2 confirmatory plan {sha}",CONDITIONAL PASS,1. x,verified'])
    out["conditional_verified"] = refusal(lambda: ID.check_security_row(str(work), "EXP2", sha, "T1"))
    push([f'T1,security,"EXP2 confirmatory plan {sha}",PASS,,', 'T2,security,"EXP2 stop",HALT,,'])
    out["halt"] = refusal(lambda: ID.check_security_row(str(work), "EXP2", sha, "T1"))
    push([f'T1,security,"EXP2 confirmatory plan {sha}",PASS,,', 'T3,security,"stop E2-12 runner",halt,,'])
    out["halt_by_name_any_case"] = refusal(lambda: ID.check_security_row(str(work), "EXP2", sha, "T1"))
    push([f'T1,security,"EXP2 confirmatory plan {sha}",PASS,,', f'T3,security,"stop {sha}",HALT,,'])
    out["halt_by_plan_sha"] = refusal(lambda: ID.check_security_row(str(work), "EXP2", sha, "T1"))
    push([f'T1,security,"EXP20 plan {sha}",PASS,,'])
    out["item_exact"] = refusal(lambda: ID.check_security_row(str(work), "EXP2", sha, "T1"))
    return out


check("security_row", security_row_checks)


# ---------------------------------------------------------------- confirmatory_run end to end (the gate's check stubbed)
def run_checks():
    out = {}
    ready_caps()
    S.CFG["periods_per_run"] = 1                              # one period a run, as the pilot's checks (test time)
    p = S.confirmatory_plan([1, 2])
    jd = TMP / "run" / "journals"
    ledger = TMP / "run" / "ledger.jsonl"
    real = (ID.require_confirmatory_exp2, LR.client_for, S.confirmatory_paths)
    meta = {"value": CLEAN}
    S.confirmatory_paths = lambda plan: (ledger, jd)

    def fake_client_for(profile, key=None, permit=None):
        assert key == SECRET and isinstance(permit, SP.Permit)
        c = DC.endowment_custody(Trader(meta["value"]), dict(PROFILE, max_tokens=profile["max_tokens"]),
                                 budget=10 ** 6)[0]
        return type("F", (), {"for_run": staticmethod(lambda: c)})()
    ID.require_confirmatory_exp2 = lambda s: {"plan": p}
    LR.client_for = fake_client_for
    try:
        one = dict(p, blocks=[1])
        s1 = S.confirmatory_run(one, SECRET)
        out["scope_cleared"] = S.CONFIRMATORY_SCOPE is None
        out["complete"] = s1["complete"]
        out["summary_saved"] = json.loads((jd / "summary.json").read_text()) == json.loads(json.dumps(s1))
        out["ledger_rows"] = ledger.exists() and len(ledger.read_text().splitlines()) > 0
        s2 = S.confirmatory_run(one, SECRET)                 # the same plan again: block 1's folder exists
        out["skips_existing"] = s2["skipped"] == [1]
        blob = "".join(f.read_text() for f in jd.rglob("*") if f.is_file())
        out["key_never_written"] = SECRET not in blob
        # every reply carries reasoning: the first breach drains, the second (another run) is a full stop (D3)
        meta["value"] = REASONED
        s3 = S.confirmatory_run(dict(p, blocks=[2]), SECRET)
        halts = []
        for f in (jd / "block-2").glob("*.jsonl"):
            if any(json.loads(x).get("j") == "halt" for x in f.read_text().splitlines()):
                halts.append(f.stem)
        out["breach_stopped"] = s3["stopped"] or ""
        out["breaches"] = len(s3["breaches"])
        out["halt_records"] = len(halts)
        out["block2_status"] = s3["status"].get("2") or s3["status"].get(2)
        # journals without a ledger are refused
        ledger.unlink()
        out["missing_ledger"] = refusal(lambda: S.confirmatory_run(dict(p, blocks=[3]), SECRET))
    finally:
        ID.require_confirmatory_exp2, LR.client_for, S.confirmatory_paths = real
        restore()
    return out


check("run", run_checks)


def cutoff_probe():
    """abm m2: a low reply cut off at its cap with no content is unusable, never a decision."""
    ready_caps()
    p = S.confirmatory_plan([1])
    g = S.ConfirmatoryGate(p, TMP / "cut" / "ledger.jsonl", SP.Permit())
    S.CONFIRMATORY_SCOPE = dict(plan=p, args=dict(blocks=[1]))
    try:
        info = S.block_run_info(1, LOW, 0, 1, "confirmatory")
        res = S.run_one("symmetric", LOW, None, S.block_seed(1), periods=1, run_info=info,
                        client=client_for_label(LOW, meta=dict(REASONED, finish_reason="length"), reply=""), gate=g)
        return {"unusable": sum(res["unusable"].values()) if isinstance(res.get("unusable"), dict) else res.get("unusable"),
                "usable": res.get("usable")}
    finally:
        S.CONFIRMATORY_SCOPE = None
        restore()


check("cutoff", cutoff_probe)


def resume_checks():
    """@security, e2-12 code review, mitigation 3: a resume with gate=None and a production client is refused, in
    scope (the ledger gate) and out of scope (the scope check)."""
    from baseagent.production import journal as J
    ready_caps()
    p = S.confirmatory_plan([1])
    info = S.block_run_info(1, "LC-0", 0, 1, "confirmatory")
    scope = dict(plan=p, args=dict(blocks=[1]))
    S.CONFIRMATORY_SCOPE = scope
    try:
        start = S.Run("symmetric", "LC-0", None, S.block_seed(1), periods=1, run_info=info,
                      client=client_for_label("LC-0")).events[0]
        prod = client_for_label("LC-0")
        prod.production = True
        out = {"in_scope_no_gate": refusal(lambda: J.resume_run([start], None, prod, gate=None))}
    finally:
        S.CONFIRMATORY_SCOPE = None
    out["out_of_scope"] = refusal(lambda: J.resume_run([start], None, prod, gate=None))
    restore()
    return out


check("resume", resume_checks)


def drain_checks():
    """X19 as amended (the PI, 24 Nov), X26: one breach stops only its run; no new block opens; the open blocks finish;
    then the runner halts. Concurrent (4 workers, 2 blocks in flight) over blocks 4-6: block 6 never opens."""
    out = {}
    ready_caps()
    S.CFG["periods_per_run"] = 1
    S.CFG["llm"]["concurrency"]["confirmatory"] = {"workers": 4, "blocks_in_flight": 2}
    p = S.confirmatory_plan([4, 5, 6])
    jd = TMP / "drain" / "journals"
    ledger = TMP / "drain" / "ledger.jsonl"
    caught = []
    real = (ID.require_confirmatory_exp2, LR.client_for, S.confirmatory_paths, S.ConfirmatoryGate)

    class Capture(real[3]):
        def __init__(self, *a, **k):
            super().__init__(*a, **k)
            caught.append(self)

    def meta_now():
        return CLEAN if (caught and caught[-1].breaches) else REASONED   # one breach, then clean replies

    class OnceTrader(Trader):
        def answer(self, prompt):
            self.meta = meta_now()
            return super().answer(prompt)

    def fake_client_for(profile, key=None, permit=None):
        c = DC.endowment_custody(OnceTrader(CLEAN), dict(PROFILE, max_tokens=profile["max_tokens"]),
                                 budget=10 ** 6)[0]
        return type("F", (), {"for_run": staticmethod(lambda: c)})()
    S.confirmatory_paths = lambda plan: (ledger, jd)
    ID.require_confirmatory_exp2 = lambda s: {"plan": p}
    LR.client_for = fake_client_for
    S.ConfirmatoryGate = Capture
    try:
        summ = S.confirmatory_run(p, SECRET)
        out["breaches"] = len(summ["breaches"])
        out["state"] = summ["state"]
        out["stopped"] = summ["stopped"] or ""
        out["statuses"] = {str(k): v for k, v in summ["status"].items()}
        out["block6_folder"] = (jd / "block-6").exists()
        out["complete"] = summ["complete"]
        # @security (1): a stopped runner does not restart until the approval records the PI's ruling
        out["restart_refused"] = refusal(lambda: S.confirmatory_run(p, SECRET))
        prior = S._prior_stop(jd)
        ID.require_confirmatory_exp2 = lambda s: {"plan": p, "resume_after_stop": prior["sha256"]}
        caught.clear()
        again = S.confirmatory_run(p, SECRET)
        out["resumed_after_ruling"] = again["skipped"] == [4, 5] and (jd / "block-6").exists()
    finally:
        ID.require_confirmatory_exp2, LR.client_for, S.confirmatory_paths, S.ConfirmatoryGate = real
        restore()
    return out


check("drain", drain_checks)


def stop_checks():
    """@security (2), (5), D4: an exception escaping the scheduler stops the gate before the pool joins; a run lost to
    the provider is recorded with its cause; in the pilot any breach is a full stop."""
    out = {}
    ready_caps()
    S.CFG["periods_per_run"] = 1
    g = S.ConfirmatoryGate(S.confirmatory_plan([1]), TMP / "esc" / "ledger.jsonl", SP.Permit())

    def boom(label):
        raise SystemExit("an operator's interrupt")
    d = TMP / "esc"
    try:
        S.run_blocks([9], boom, str(d), namespace="confirmatory", gate=g, workers=4, blocks_in_flight=1)
        out["escaped"] = "not raised"
    except SystemExit:
        out["escaped"] = "raised"
    out["escape_state"] = g.state
    out["escape_final"] = g.final or ""

    class Down(Trader):
        def answer(self, prompt):
            raise RuntimeError("HTTP 503: unavailable")
    real_sleep = DC._sleep
    DC._sleep = lambda s: None
    try:
        r = S.run_blocks([10], lambda label: DC.endowment_custody(Down(CLEAN), dict(PROFILE, max_tokens=S.settings()[
            S.cell_setting(label)]["max_tokens"]), budget=10 ** 6)[0], str(TMP / "down"), namespace="confirmatory",
            workers=4)
    finally:
        DC._sleep = real_sleep
    out["lost_cause"] = sorted({v.split(":")[0] for v in r["failures"].values()})
    out["lost_status"] = r["status"]
    PP.ledger_path = lambda d: TMP / d / "ledger.jsonl"
    pg = S.PilotGate(S.pilot_plan([1], periods=1), cap=1.0)
    out["pilot_breach"] = stopped(lambda: pg._stop(FakeRun(), {"rid": 1}, "reasoning_present is True"))
    out["pilot_state"] = pg.state
    restore()
    return out


check("stops", stop_checks)


def concurrency_checks():
    """E2-13: determinism, thread-local verdicts, the gate's state machine, bounds and the backoff."""
    import threading
    out = {}
    restore()
    S.CFG["periods_per_run"] = 1
    # determinism: sequential and concurrent runs of the same blocks give the same runs, schedules and statuses
    runs = {}
    for name, w, bif in (("seq", 1, 1), ("conc", 8, 2)):
        d = TMP / f"det-{name}"
        d.mkdir()
        r = S.run_blocks([7, 8], lambda label: client_for_label(label), str(d), namespace="confirmatory",
                         workers=w, blocks_in_flight=bif)
        runs[name] = (r, d)
    (a, da), (b, db) = runs["seq"], runs["conc"]
    key = lambda res: (res["events"], [(q["prices"], q["efficiency"]) for q in res["periods"]])   # noqa: E731
    out["same_runs"] = all(key(a["results"][blk][lab]) == key(b["results"][blk][lab])
                           for blk in a["results"] for lab in a["results"][blk])
    out["same_schedules"] = all((da / f"block-{x}" / "schedule.json").read_text()
                                == (db / f"block-{x}" / "schedule.json").read_text() for x in (7, 8))
    out["same_status"] = a["status"] == b["status"] and set(a["status"].values()) == {"closed"}
    # thread-local verdicts: each thread sees its own run's cell
    ready_caps()
    g = S.ConfirmatoryGate(S.confirmatory_plan([1]), TMP / "tl" / "ledger.jsonl", SP.Permit())
    seen, barrier = {}, threading.Barrier(2)

    def look(cell):
        g._run = FakeRun(cell)
        barrier.wait()
        seen[cell] = g.reasoning_check()
    ts = [threading.Thread(target=look, args=(c,)) for c in ("LC-0", LOW)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    out["verdicts"] = seen
    out["unset_fails_closed"] = S.ConfirmatoryGate(S.confirmatory_plan([1]), TMP / "tl2" / "ledger.jsonl",
                                                   SP.Permit()).reasoning_check() is True
    # the state machine
    h = S.ConfirmatoryGate(S.confirmatory_plan([1]), TMP / "sm" / "ledger.jsonl", SP.Permit())
    h.state = "draining"
    called = []
    out["no_block_while_draining"] = h.open_block(lambda: called.append(1)) is None and not called
    h.breached.add("b1/LC-0")
    out["breached_run_refused"] = stopped(lambda: h.before_request(FakeRun("LC-0"), 1, "a card"))
    out["peer_proceeds"] = h.before_request(FakeRun("LU-0"), 2, "a card") is not None
    h.drain_deadline = time.time() - 1
    out["deadline_full_stop"] = stopped(lambda: h.before_request(FakeRun("LU-0"), 3, "a card"))
    out["deadline_state"] = h.state
    ready_caps(none=1e-6, low=1e-6, approval=1.0)
    tiny = dict(S.confirmatory_plan([1]), ready=True)
    c = S.ConfirmatoryGate(tiny, TMP / "cap" / "ledger.jsonl", SP.Permit())
    c.state = "draining"
    out["cap_during_drain"] = c.before_request(FakeRun(), 1, "a card " * 50) is None and c.state == "halted"
    restore()
    # bounds
    out["bounds"] = refusal(lambda: S.check_concurrency(49, 1)) + " | " + refusal(lambda: S.check_concurrency(1, 0))
    # the backoff: a transport failure waits before its retry; none without llm.retry_backoff
    cfg = {"base_s": 2, "factor": 2, "cap_s": 120, "jitter": 0}
    out["delays"] = [DC.backoff_delay(cfg, k, {"kind": "exception"}) for k in (1, 2, 3)]
    out["no_wait_for_breach"] = DC.backoff_delay(cfg, 1, {"kind": DC.REASONING_BREACH})
    out["retry_after_capped"] = DC.backoff_delay(cfg, 1, {"kind": "exception", "retry_after": 1e9})
    out["malformed"] = DC.backoff_delay({"base_s": "x"}, 1, {"kind": "exception"})

    class FlakyTrader(Trader):
        n = 0

        def answer(self, prompt):
            FlakyTrader.n += 1
            if FlakyTrader.n == 1:
                raise RuntimeError("HTTP 429: API error 429: rate limited")
            return super().answer(prompt)
    waits = []
    real_sleep = DC._sleep
    DC._sleep = waits.append
    try:
        for name, bk in (("with", {"base_s": 2, "factor": 2, "cap_s": 120, "jitter": 0}), ("without", None)):
            FlakyTrader.n = 0
            waits.clear()
            if bk is None:
                S.CFG["llm"].pop("retry_backoff", None)
            else:
                S.CFG["llm"]["retry_backoff"] = bk
            cl = DC.endowment_custody(FlakyTrader(CLEAN), dict(PROFILE, max_tokens=64), budget=10 ** 6)[0]
            S.Run("symmetric", "LC-0", None, 3, periods=1, client=cl).run()
            out[f"waits_{name}"] = list(waits)
    finally:
        DC._sleep = real_sleep
        restore()
    return out


check("concurrency", concurrency_checks)


# ---------------------------------------------------------------- the armed transport
def transport_checks():
    from augment.backends import openrouter as OR
    permit = SP.Permit()
    t = LR.armed_transport(permit)
    out = {"unarmed": refusal(lambda: t("u", b"", {}, None, 1)), "wrapped": t.__wrapped__ is OR.curl_transport,
           "scripted_permit": refusal(lambda: LR.client_for(S.cell_profile("LC-0"), transport=lambda *a: None,
                                                            permit=permit))}
    f = LR.client_for(S.cell_profile("LC-0"), permit=permit)
    out["still_production"] = bool(f.production)
    return out


check("transport", transport_checks)


# ---------------------------------------------------------------- the entry point
def cli_checks():
    import exp2_confirmatory as CLI
    out = {}
    import io
    import contextlib as cl

    def boom(*_a):
        raise AssertionError("the key was read")
    buf = io.StringIO()
    with cl.redirect_stdout(buf):
        out["dry_rc"] = CLI.main(["--blocks", "1-2"], read_key=boom)
    out["dry_prints"] = "plan_sha256" in buf.getvalue() and "no key read" in buf.getvalue()
    gate_called = []
    real = ID.require_confirmatory_exp2
    ID.require_confirmatory_exp2 = lambda s: gate_called.append(1)
    try:
        ready_caps()
        try:
            with cl.redirect_stdout(io.StringIO()):
                CLI.main(["--blocks", "1", "--live"], isatty=False, read_key=boom)
            out["no_terminal"] = "not refused"
        except SystemExit as e:
            out["no_terminal"] = str(e)
        out["gate_not_called"] = gate_called == []
    finally:
        ID.require_confirmatory_exp2 = real
        restore()
    return out


check("cli", cli_checks)
shutil.rmtree(TMP, ignore_errors=True)
print(json.dumps(OUT, default=str))
