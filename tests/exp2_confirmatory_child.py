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
S.CFG['llm']['breach_policy'] = {'mode': 'stop'}   # these checks test the registered breach rule; D5-19's
#   'retry' (the configuration's) is checked on its own (breach_retry_checks in exp2_confirmatory_child.py)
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
SLEPT = []
S._SLEEP = SLEPT.append                # E2-14: a resume's pause without a gate is recorded, never slept
CFG0 = copy.deepcopy(S.CFG)


# A check runs in this process unless EXP2_CONF_CHILD_ONLY names others, or EXP2_CONF_CHILD_SKIP names it (the D5-19
# checks run in a child of their own, so the main child stays within its fixture's time limit).
ONLY = set(filter(None, os.environ.get("EXP2_CONF_CHILD_ONLY", "").split(",")))
SKIP = set(filter(None, os.environ.get("EXP2_CONF_CHILD_SKIP", "").split(",")))


def check(name, fn):
    if (ONLY and name not in ONLY) or name in SKIP:
        return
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
    # the battery freeze (E2-4, EP5, 28 Nov 2026) sets the caps and the level; the counts (EP8, D5-17, D5-18) set the
    # bounds from the pilot, 12 blocks in flight, the 96 h limit and draft false: the real plan is ready
    out["frozen_ready"] = p["ready"] is True and p["not_ready"] == [] and p["draft"] is False
    out["frozen_drain_hours"] = p["worst_case_drain_hours"]
    # the re-derivation rule (D5-18): a larger bound that puts the drain past the limit at B = 12 makes the plan not
    # ready, until B drops to the largest value whose drain fits
    S.CFG["llm"]["concurrency"]["seconds_per_call_bound"]["medium"] = 44.0
    over = S.confirmatory_plan([1, 2])
    out["rederived_over"] = (over["ready"], round(over["worst_case_drain_hours"], 1),
                             [x for x in over["not_ready"] if "shorter than its worst case" in x][:1])
    S.CFG["llm"]["concurrency"]["confirmatory"]["blocks_in_flight"] = 11
    under = S.confirmatory_plan([1, 2])
    out["rederived_b11"] = (under["ready"], round(under["worst_case_drain_hours"], 1))
    restore()
    unset = copy.deepcopy(S.CFG)
    unset["spend_cap_usd_per_run"] = None
    for st in unset["settings"].values():
        if isinstance(st, dict):                          # the table's `note` is a string
            st["cap_usd_per_run"] = None
    S.CFG.clear()
    S.CFG.update(unset)
    u = S.confirmatory_plan([1, 2])
    out["draft_not_ready"] = u["ready"] is False and any("cap_usd_per_run is not set" in r for r in u["not_ready"])
    out["approval_cap_unset"] = "spend_cap_usd_per_run is not set" in u["not_ready"]
    restore()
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
    S.CFG["llm"]["resume"]["pauses_s"] = [0, 0, 0]       # the list-scheduling bound alone (E2-14 tests the pauses)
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
        S.CFG["spend_cap_usd_per_run"] = None             # the frozen plan is ready (D5-12): unset a cap to test this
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
        # the PI's review (4), (6): breaches counted by cell over both invocations; every summary kept
        out["halts_by_cell"] = {str(k): v for k, v in again["halts_by_cell"].items()}
        out["summaries"] = len((jd / "summaries.jsonl").read_text().splitlines())
        out["comparison_blocks"] = summ["comparison_blocks"]
        cp = summ["complete"]
        out["comparison_is_pairwise"] = summ["comparison_blocks"] == {
            f"{a} | {b}": sorted(set(cp[a]) & set(cp[b])) for a in sorted(cp) for b in sorted(cp) if a < b}
        out["runs_by_cell"] = {str(k): v for k, v in again["runs_by_cell"].items()}
    finally:
        ID.require_confirmatory_exp2, LR.client_for, S.confirmatory_paths, S.ConfirmatoryGate = real
        restore()
    return out


check("drain", drain_checks)


def breach_retry_checks():
    """D5-19 (pending the PI): under llm.breach_policy 'retry' a reasoning-off reply that carries reasoning is a failed
    attempt: counted, retried, never applied; no drain and no halt. (1) one breach, then clean replies: every block
    closes; (2) every reply breaches in one cell: its retries run out, the run takes the provider-stop path and is lost,
    and the runner still neither drains nor halts; (3) an unknown mode is refused."""
    out = {}
    ready_caps()
    S.CFG["llm"]["breach_policy"] = {"mode": "retry", "halt_share": 0.001, "halt_min": 3}
    S.CFG["periods_per_run"] = 1
    S.CFG["llm"]["concurrency"]["confirmatory"] = {"workers": 4, "blocks_in_flight": 2}
    real = (ID.require_confirmatory_exp2, LR.client_for, S.confirmatory_paths, S.ConfirmatoryGate)
    caught = []

    class Capture(real[3]):
        def __init__(self, *a, **k):
            super().__init__(*a, **k)
            caught.append(self)

    def run(tag, blocks, meta_now):
        p = S.confirmatory_plan(blocks)
        jd = TMP / tag / "journals"
        ledger = TMP / tag / "ledger.jsonl"

        class T(Trader):
            def answer(self, prompt):
                self.meta = meta_now()
                return super().answer(prompt)

        def fake_client_for(profile, key=None, permit=None):
            c = DC.endowment_custody(T(CLEAN), dict(PROFILE, max_tokens=profile["max_tokens"]), budget=10 ** 6)[0]
            return type("F", (), {"for_run": staticmethod(lambda: c)})()
        S.confirmatory_paths = lambda plan: (ledger, jd)
        ID.require_confirmatory_exp2 = lambda s: {"plan": p}
        LR.client_for = fake_client_for
        S.ConfirmatoryGate = Capture
        caught.clear()
        return S.confirmatory_run(p, SECRET), jd

    try:
        seen = []

        def once():                                         # the first contract call breaches, every later one is clean
            g = caught[-1] if caught else None
            if g is not None and not g.breach_retries:
                seen.append(1)
                return REASONED
            return CLEAN
        summ, jd = run("retry_once", [4, 5, 6], once)
        out["once"] = dict(breaches=summ["breaches"], state=summ["state"], stopped=summ["stopped"] or "",
                           statuses=sorted(set(summ["status"].values())), mode=summ["breach_mode"],
                           retried=summ["breach_retries_by_cell"], halts=summ["halts_by_cell"],
                           block6=(jd / "block-6").exists())
        restore(); ready_caps()
        S.CFG["llm"]["breach_policy"] = {"mode": "retry", "halt_share": 0.001, "halt_min": 3}
        S.CFG["periods_per_run"] = 1
        S.CFG["llm"]["concurrency"]["confirmatory"] = {"workers": 4, "blocks_in_flight": 2}
        S.CFG["llm"]["resume"]["pauses_s"] = [0, 0, 0]   # the resumes' pauses are E2-14's to test; here only the path
        S.CFG["llm"]["breach_policy"]["halt_min"] = 10 ** 9   # the threshold out of reach: the provider-stop path alone
        SLEPT.clear()
        summ, jd = run("retry_always", [7], lambda: REASONED)
        out["always"] = dict(breaches=summ["breaches"], state=summ["state"], stopped=summ["stopped"] or "",
                             retried=summ["breach_retries_by_cell"], failures=sorted(summ["failures"]),
                             complete=summ["complete"], statuses=summ["status"])
        # the PI's threshold (D5-19, 1 Dec 2026): every reply breaches, so a cell's third breach receipt is over 0.1% of
        # its calls: the run stops as X19 has it, the runner drains and halts
        restore(); ready_caps()
        S.CFG["llm"]["breach_policy"] = {"mode": "retry", "halt_share": 0.001, "halt_min": 3}
        S.CFG["periods_per_run"] = 1
        S.CFG["llm"]["concurrency"]["confirmatory"] = {"workers": 4, "blocks_in_flight": 1}
        S.CFG["llm"]["resume"]["pauses_s"] = [0, 0, 0]
        summ, jd = run("retry_threshold", [8, 9], lambda: REASONED)
        out["threshold"] = dict(breaches=len(summ["breaches"]), state=summ["state"], stopped=summ["stopped"] or "",
                                first=(summ["breaches"] or [""])[0], block9=(jd / "block-9").exists())
        restore(); ready_caps()
        S.CFG["llm"]["breach_policy"] = {"mode": "retry", "halt_share": 0.001, "halt_min": 3}
        # @security (c): a journal halted under 'stop' is refused on resume under 'retry'; a retried breach receipt is not
        h = S.ConfirmatoryGate(S.confirmatory_plan([1]), TMP / "rr" / "ledger.jsonl", SP.Permit())
        start = {"k": "start", "e": 0, "run": {"cell": "LC-0", "block": 3}}
        receipt = {"j": "recv", "rid": 1, "err": {"kind": DC.REASONING_BREACH, "detail": "reasoning_present is True"},
                   "meta": dict(REASONED)}
        out["halted_refused"] = stopped(lambda: h.check_resume([start, receipt, {"j": "halt", "kind": DC.REASONING_BREACH,
                                                                                 "rid": 1, "reason": "a breach"}]))
        out["retried_receipt_resumes"] = h.check_resume([start, receipt]) is None and h.breaches == []
        out["pilot_gate_mode"] = (S.PilotGate(S.pilot_plan([1], periods=1), cap=1.0).breach_mode, h.breach_mode)
        restore()
        S.CFG["llm"]["breach_policy"] = {"mode": "warn"}
        out["unknown_mode"] = refusal(S.breach_policy)
        S.CFG["llm"]["breach_policy"] = {"mode": "retry"}
        out["no_threshold"] = refusal(S.breach_halt)
        S.CFG["llm"]["breach_policy"] = {"mode": "retry", "halt_share": 0.001, "halt_min": 0}
        out["bad_min"] = refusal(S.breach_halt)
    finally:
        ID.require_confirmatory_exp2, LR.client_for, S.confirmatory_paths, S.ConfirmatoryGate = real
        restore()
    return out


check("breach_retry", breach_retry_checks)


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


# ---------------------------------------------------------------- the PI's review of X19 (24 Nov 2026)
def _slow(meta, delay, reply=None):
    class Slow(Trader):
        def answer(self, prompt):
            time.sleep(delay)
            return super().answer(prompt)
    return Slow(meta, reply)


def _client(label, trader):
    mt = S.settings()[S.cell_setting(label)]["max_tokens"]
    return DC.endowment_custody(trader, dict(PROFILE, max_tokens=mt), budget=10 ** 6)[0]


def review_checks():
    """The PI's review (findings 1-7 and the three missing tests)."""
    import concurrent.futures as CF
    import threading
    out = {}
    # (1) the drain's bound: eight equal one-hour runs on three workers take three hours
    ready_caps()
    S.CFG["llm"]["resume"]["pauses_s"] = [0, 0, 0]       # the list-scheduling bound alone (E2-14 tests the pauses)
    eight = {f"c{i}": "none" for i in range(8)}
    out["drain_8_on_3"] = S.worst_case_drain_hours(3, 1, eight, 3600)
    out["drain_1_on_1"] = S.worst_case_drain_hours(1, 1, {"c": "none"}, 3600)

    # (2) a real run passing the drain's limit while its calls are out: a full stop at the limit; every open block is
    # abandoned. One worker, two blocks in flight; the first contract call breaches, every later call takes 0.6 s,
    # the limit is 0.3 s.
    ready_caps()
    S.CFG["periods_per_run"] = 1
    g = S.ConfirmatoryGate(S.confirmatory_plan([1]), TMP / "dl" / "ledger.jsonl", SP.Permit())
    S.CFG["llm"]["concurrency"]["drain_deadline_hours"] = 0.3 / 3600   # read at the breach (the plan was ready first)

    class Once(Trader):
        def answer(self, prompt):
            if g.breaches:
                time.sleep(0.6)
            self.meta = CLEAN if g.breaches else REASONED
            return super().answer(prompt)
    stop_at = []
    real_fs = g.full_stop

    def timed_full_stop(why):
        stop_at.append(time.time())
        real_fs(why)
    g.full_stop = timed_full_stop
    t0 = time.time()
    r = S.run_blocks([21, 22, 23], lambda label: _client(label, Once(CLEAN)), str(TMP / "dl"),
                     namespace="confirmatory", gate=g, workers=1, blocks_in_flight=2)
    out["deadline_final"] = g.final or ""
    out["deadline_status"] = {str(k): v for k, v in r["status"].items()}
    out["deadline_block23"] = (TMP / "dl" / "block-23").exists()
    out["deadline_seconds"] = round(time.time() - t0, 1)
    out["stopped_at_the_limit"] = bool(stop_at) and stop_at[0] - g.drain_deadline < 0.2   # not at the next call (0.6 s)
    restore()

    # (3) the pilot: a cost above its reservation is a full stop
    PP.ledger_path = lambda d: TMP / "pc" / "ledger.jsonl"
    pg = S.PilotGate(S.pilot_plan([1], periods=1), cap=1.0)
    lid = pg.budget.reserve(0.001, "b1/LC-0/r1")
    pg._settle({"pilot_ledger": lid, "pilot_reserve": 0.001}, {"meta": {"cost": 5.0}})
    out["pilot_cost_stop"] = stopped(lambda: pg.after_receipt(FakeRun(), {"rid": 1, "meta": dict(CLEAN)}))
    out["pilot_cost_state"] = pg.state
    restore()

    # (3) the pilot: a breach is a full stop; the estimate takes closed blocks only; a restart needs the PI's ruling
    S.CFG["periods_per_run"] = 1
    S.CFG["llm"]["concurrency"]["confirmatory"] = {"workers": None, "blocks_in_flight": None}  # the level: level_refused
    pp = S.pilot_plan([31, 32], periods=1)
    pj = TMP / "pilot-review"
    pj.mkdir()
    PP.ledger_path = lambda d: TMP / "pilot-review-ledger.jsonl"
    real = (ID.require_pilot_exp2, LR.client_for)
    approval = {"spend_cap_usd": 50.0}
    ID.require_pilot_exp2 = lambda s: {"approval": approval}
    first = []

    class FirstBreach(Trader):
        off = False                                          # a reasoning-off client: only there is reasoning a breach

        def answer(self, prompt):
            self.meta = REASONED if (self.off and not first) else CLEAN
            if self.off:
                first.append(1)
            return super().answer(prompt)

    def fake_client_for(profile, key=None, permit=None):
        t = FirstBreach(CLEAN)
        t.off = profile["max_tokens"] == S.settings()["none"]["max_tokens"]
        c = DC.endowment_custody(t, dict(PROFILE, max_tokens=profile["max_tokens"]), budget=10 ** 6)[0]
        return type("F", (), {"for_run": staticmethod(lambda: c)})()
    LR.client_for = fake_client_for
    try:
        a = S.pilot_run(pp, SECRET, journal_dir=str(pj))
        out["pilot_status"] = {str(k): v for k, v in a["status"].items()}
        out["pilot_runs_counted"] = sum(c["runs"] for c in a["cells"].values())
        out["pilot_abandoned_runs"] = sum(c["abandoned_runs"] for c in a["cells"].values())
        out["pilot_restart"] = refusal(lambda: S.pilot_run(pp, SECRET, journal_dir=str(pj)))
        approval["resume_after_stop"] = S._prior_stop(pj)["sha256"]
        b = S.pilot_run(pp, SECRET, journal_dir=str(pj))
        out["pilot_resumed_skips"] = b["skipped"]
        out["pilot_halts_by_cell"] = b["halts_by_cell"]
        out["pilot_summaries"] = len((pj / "summaries.jsonl").read_text().splitlines())
        out["pilot_resumed_runs"] = {c: v["runs"] for c, v in b["cells"].items()}
        out["pilot_resumed_closed"] = {str(k): v for k, v in b["status"].items()}
        # a third invocation (nothing left to run) keeps block 32's estimate from the second (@abm item 3)
        approval["resume_after_stop"] = S._prior_stop(pj)["sha256"]     # the halt record still stands: a ruling
        c = S.pilot_run(pp, SECRET, journal_dir=str(pj))
        out["pilot_estimate_kept"] = {k: v["runs"] for k, v in c["cells"].items()} == out["pilot_resumed_runs"]
        # @security (2): a fault stop leaves a summary, and a restart is refused until the PI rules
        fj = TMP / "pilot-fault"
        fj.mkdir()
        approval.pop("resume_after_stop", None)

        def faulty(profile, key=None, permit=None):
            raise RuntimeError("a code fault")
        LR.client_for = faulty
        out["fault_raised"] = refusal(lambda: S.pilot_run(S.pilot_plan([33], periods=1), SECRET, journal_dir=str(fj)))
        out["fault_summary"] = (fj / "summary.json").is_file()
        out["fault_restart"] = refusal(lambda: S.pilot_run(S.pilot_plan([33], periods=1), SECRET,
                                                           journal_dir=str(fj)))
    finally:
        ID.require_pilot_exp2, LR.client_for = real
        restore()

    # (4) a breach found only at a resume joins the list and drains
    ready_caps()
    h = S.ConfirmatoryGate(S.confirmatory_plan([1]), TMP / "rs" / "ledger.jsonl", SP.Permit())
    recs = [{"k": "start", "e": 0, "run": {"cell": "LC-0", "block": 3}},
            {"j": "recv", "rid": 1, "reply": "60", "meta": dict(REASONED)}]
    out["resume_breach"] = stopped(lambda: h.check_resume(recs))
    out["resume_breaches"] = len(h.breaches)
    out["resume_state"] = h.state
    # @security (1): a corrupt journal never loses the summary; it is counted as unreadable
    cj = TMP / "corrupt" / "block-1"
    cj.mkdir(parents=True)
    (cj / "LC-0.jsonl").write_text('{"k": "start"\n{"j": "recv", "rid": 1}\n')
    (cj / "LU-0.jsonl").write_text(json.dumps({"k": "start", "e": 0, "run": {"cell": "LU-0"}}) + "\n"
                                   + json.dumps({"j": "recv", "rid": 1, "err": "not a dict"}) + "\n")
    try:
        out["corrupt_halts"] = {str(k): v for k, v in h.halts_by_cell(TMP / "corrupt").items()}
        out["corrupt_runs"] = {str(k): v for k, v in h.runs_by_cell(TMP / "corrupt").items()}
    except Exception as e:  # noqa: BLE001
        out["corrupt_halts"] = f"raised {type(e).__name__}"
    # the deadline: past the limit with no run active and nothing waiting is a normal drain (abm, item 2's note)
    q = S.ConfirmatoryGate(S.confirmatory_plan([1]), TMP / "dq" / "ledger.jsonl", SP.Permit())
    q.state, q.breaches, q.drain_deadline = "draining", ["a breach"], time.time() - 1
    q.check_deadline(waiting=False)
    out["idle_past_limit"] = q.state
    q.finish_drain()
    out["idle_final"] = q.final
    q2 = S.ConfirmatoryGate(S.confirmatory_plan([1]), TMP / "dq2" / "ledger.jsonl", SP.Permit())
    q2.state, q2.breaches, q2.drain_deadline = "draining", ["a breach"], time.time() - 1
    q2.check_deadline(waiting=True)
    out["waiting_past_limit"] = q2.final
    q3 = S.ConfirmatoryGate(S.confirmatory_plan([1]), TMP / "dq3" / "ledger.jsonl", SP.Permit())
    q3.state, q3.breaches, q3.drain_deadline = "draining", ["a breach"], time.time() + 3600
    q3.run_started()
    q3.drain_deadline = time.time() - 1
    out["run_ended_past_limit"] = [q3.run_ended(), q3.final]
    restore()

    # (5) a block whose runs all ended before another block's full stop is closed, however late its last result is
    # processed: the scheduler is held just after the wait that returns that result, while the stop comes
    ready_caps()
    S.CFG["periods_per_run"] = 1
    g5 = S.ConfirmatoryGate(S.confirmatory_plan([1]), TMP / "t5" / "ledger.jsonl", SP.Permit())
    n1, seen, b1_done, held = len(S.required_arms()), [], threading.Event(), []
    lock = threading.Lock()
    real_arm, real_wait = S._run_arm, CF.wait

    def arm(block, *a, **k):
        if block == 42:
            if b1_done.wait(10) and not held:
                held.append(1)
                time.sleep(0.1)
                g5.full_stop("a test stop")
            return None
        res = real_arm(block, *a, **k)
        with lock:
            seen.append(1)
            if len(seen) == n1:
                b1_done.set()
        return res
    hold = []

    def slow_wait(fs, timeout=None, return_when=CF.ALL_COMPLETED):
        r = real_wait(fs, timeout=timeout, return_when=return_when)
        if b1_done.is_set() and not hold:
            hold.append(1)
            time.sleep(0.4)
        return r
    S._run_arm, CF.wait = arm, slow_wait
    try:
        r5 = S.run_blocks([41, 42], lambda label: client_for_label(label), str(TMP / "t5"),
                          namespace="confirmatory", gate=g5, workers=4, blocks_in_flight=2)
    finally:
        S._run_arm, CF.wait = real_arm, real_wait
    out["timing_status"] = {str(k): v for k, v in r5["status"].items()}
    restore()

    # missing test: a block complete for one family before a full stop, still in flight for the other, is abandoned
    ready_caps()
    S.CFG["periods_per_run"] = 1
    g6 = S.ConfirmatoryGate(S.confirmatory_plan([1]), TMP / "fam" / "ledger.jsonl", SP.Permit())

    def by_family(label):
        return _client(label, _slow(CLEAN, 1.0) if S.cell_setting(label) == "medium" else Trader(CLEAN))
    prim, done6, lock6 = set(S.required_arms("primary")), set(), threading.Lock()
    real_arm6 = S._run_arm

    def arm6(block, d, seed, pos, label, *a, **k):
        res = real_arm6(block, d, seed, pos, label, *a, **k)
        with lock6:
            if label in prim:
                done6.add(label)
                if done6 == prim:
                    g6.full_stop("an operator stop")      # the primary family has finished; the medium runs have not
        return res
    S._run_arm = arm6
    try:
        r6 = S.run_blocks([51], by_family, str(TMP / "fam"), namespace="confirmatory", gate=g6, workers=48,
                          blocks_in_flight=1)
    finally:
        S._run_arm = real_arm6
    out["fam_primary_finished"] = all(r6["results"][51].get(c) is not None for c in prim)
    out["fam_medium_unfinished"] = any(r6["results"][51].get(c) is None for c in S.cells()
                                       if S.cell_setting(c) == "medium")
    out["fam_status"] = {str(k): v for k, v in r6["status"].items()}
    out["fam_complete"] = S._family_complete(r6["results"], r6["status"], "confirmatory")
    restore()

    # missing tests: a cost above its reservation and a provider change, with runs side by side, are full stops
    # a reported cost far above a call's reservation, but below every per-run cap and the plan's total, so a cap stop
    # cannot race the cost stop (25 Nov: $1,000 let a concurrent reservation pass the $800 plan total first)
    for name, meta in (("cost", dict(CLEAN, cost=1.0)), ("served", dict(CLEAN, provider="Azure"))):
        ready_caps()
        S.CFG["periods_per_run"] = 1
        gx = S.ConfirmatoryGate(S.confirmatory_plan([1]), TMP / name / "ledger.jsonl", SP.Permit())
        try:
            rx = S.run_blocks([61, 62, 63], lambda label, m=meta: _client(label, Trader(m)), str(TMP / name),
                              namespace="confirmatory", gate=gx, workers=8, blocks_in_flight=2)
            out[f"{name}_status"] = {str(k): v for k, v in rx["status"].items()}
        except Exception as e:  # noqa: BLE001
            out[f"{name}_status"] = f"raised {type(e).__name__}: {e}"[:200]
        out[f"{name}_final"] = gx.final or ""
        out[f"{name}_block63"] = (TMP / name / "block-63").exists()
        restore()
    return out


check("review", review_checks)


# ---------------------------------------------------------------- E2-14: resumes, pauses, sets, faults (25 Nov 2026)
def e2_14_checks():
    """The PI's D3-07 (three resumes, each after its pause), D3-09 (a fault stops every block in flight) and X29 (the
    pilot's parallel sets), and the operator's X31 (the bound of 12)."""
    import threading
    out = {}
    restore()
    S.CFG["periods_per_run"] = 1
    out["bound"] = S.concurrency_bounds()
    out["retries"] = [S.PILOT_RETRIES, S.CONFIRMATORY_RETRIES]
    out["pauses"] = S.resume_pauses()

    class Down(Trader):
        def answer(self, prompt):
            raise RuntimeError("HTTP 503: unavailable")

    def down(label):
        return _client(label, Down(CLEAN))
    real_sleep = DC._sleep
    DC._sleep = lambda s: None
    try:
        # three resumes, each after its pause, then the run is lost (no gate: the pauses go to S._SLEEP)
        SLEPT.clear()
        r = S.run_blocks([91], down, str(TMP / "e14-down"), namespace="confirmatory", workers=4,
                         retries=S.CONFIRMATORY_RETRIES)
        llm = [c for c in S.cells()]
        out["lost_why"] = sorted({v for k, v in r["failures"].items() if k.split("/")[1] in llm})
        out["slept"] = sorted(set(SLEPT)) and {x: SLEPT.count(x) for x in sorted(set(SLEPT))}
        # a resume succeeds after its first pause
        n = {"k": 0}
        lock = threading.Lock()

        class Flaky(Trader):
            def answer(self, prompt):
                with lock:
                    n["k"] += 1
                    k = n["k"]
                if k <= 1 + S.CFG["llm"]["infra_retries"]:
                    raise RuntimeError("HTTP 503: unavailable")
                return super().answer(prompt)
        SLEPT.clear()
        r2 = S.run_blocks([92], lambda label: _client(label, Flaky(CLEAN)) if label == "LC-0" else client_for_label(label),
                          str(TMP / "e14-flaky"), namespace="confirmatory", workers=1, retries=S.CONFIRMATORY_RETRIES)
        out["resumed_ok"] = r2["results"][92].get("LC-0") is not None and r2["status"] == {92: "closed"}
        out["resumed_slept"] = list(SLEPT)
        # a pause ends early when the runner stops (with a gate: its stop event)
        ready_caps()
        S.CFG["periods_per_run"] = 1
        S.CFG["llm"]["resume"]["pauses_s"] = [30, 30, 30]
        g = S.ConfirmatoryGate(S.confirmatory_plan([1]), TMP / "e14-stop" / "ledger.jsonl", SP.Permit())
        threading.Timer(1.0, g.full_stop, ["an operator stop"]).start()
        t0 = time.time()
        r3 = S.run_blocks([93], down, str(TMP / "e14-stop"), namespace="confirmatory", gate=g, workers=12,
                          retries=S.CONFIRMATORY_RETRIES)
        out["pause_cut_short_s"] = round(time.time() - t0, 1)
        out["pause_stop_status"] = {str(k): v for k, v in r3["status"].items()}
    finally:
        DC._sleep = real_sleep
        restore()

    # the drain's bound counts every pause: one 1-hour run on one worker, plus 2 + 10 + 30 minutes, taken twice
    S.CFG["llm"]["concurrency"]["seconds_per_call_bound"] = {"none": 1.0, "low": 1.0, "medium": 1.0}
    out["drain_with_pauses"] = S.worst_case_drain_hours(1, 1, {"c": "none"}, 3600)
    restore()

    # D3-09: a fault in one block stops every block in flight; none counts for any family
    ready_caps()
    S.CFG["periods_per_run"] = 1
    g9 = S.ConfirmatoryGate(S.confirmatory_plan([1]), TMP / "e14-fault" / "ledger.jsonl", SP.Permit())
    seen = {"n": 0}

    def faulty(label):
        if label == "LU-R":
            with lock:
                seen["n"] += 1
                first = seen["n"] == 1
            if first:
                time.sleep(0.3)                             # the other block's runs are under way
                raise RuntimeError("a code fault")
        return _client(label, _slow(CLEAN, 0.05))
    try:
        S.run_blocks([94, 95], faulty, str(TMP / "e14-fault"), namespace="confirmatory", gate=g9, workers=24,
                     blocks_in_flight=2)
        out["fault"] = "not raised"
    except RuntimeError as e:
        res = getattr(e, "run_blocks_result", None) or {}
        out["fault"] = str(e)
        out["fault_status"] = {str(k): v for k, v in (res.get("status") or {}).items()}
        out["fault_complete"] = S._family_complete(res.get("results") or {}, res.get("status") or {}, "confirmatory")
    out["fault_final"] = g9.final or ""
    restore()

    # X29: the pilot as two parallel sets; a breach in set 1 stops set 1 only; one ledger and cap
    S.CFG["periods_per_run"] = 1
    S.CFG["llm"]["concurrency"]["confirmatory"] = {"workers": None, "blocks_in_flight": None}  # the level: level_refused
    pp = S.pilot_plan([101, 102, 103, 104], periods=1, sets=2)
    out["set_blocks"] = pp["set_blocks"]
    out["sets_refused"] = refusal(lambda: S.pilot_plan([1, 2], periods=1, sets=3))
    pj = TMP / "e14-sets"
    pj.mkdir()
    PP.ledger_path = lambda d: TMP / "e14-sets-ledger.jsonl"
    caught = []
    real = (ID.require_pilot_exp2, LR.client_for, S.PilotGate)

    class SetGate(real[2]):
        BREACH = True                                       # the test breach in set 1 (off for the cap test)

        def __init__(self, *a, **k):
            super().__init__(*a, **k)
            caught.append(self)

        def after_receipt(self, run, recv):
            if SetGate.BREACH and (run.run_info or {}).get("set") == 1 and S.under_contract(self._label(run)) \
                    and not self.breaches:
                self._stop(run, recv, "a test breach in set 1")
            return super().after_receipt(run, recv)

    def fake_client_for(profile, key=None, permit=None):
        c = DC.endowment_custody(Trader(CLEAN), dict(PROFILE, max_tokens=profile["max_tokens"]), budget=10 ** 6)[0]
        return type("F", (), {"for_run": staticmethod(lambda: c)})()
    ID.require_pilot_exp2 = lambda s: {"approval": {"spend_cap_usd": 50.0}}
    LR.client_for = fake_client_for
    S.PilotGate = SetGate
    try:
        x29_cfg = S.CFG["llm"]["concurrency"]["x29_adopted"]   # the PI adopted X29 (25 Nov); both modes are tested
        for mode in (False, True):                          # x29_adopted false: every stop stops every set
            caught.clear()
            S.CFG["periods_per_run"] = 1
            S.CFG["llm"]["concurrency"]["x29_adopted"] = mode
            mj = TMP / f"e14-sets-{mode}"
            mj.mkdir()
            a = S.pilot_run(pp, SECRET, journal_dir=str(mj), workers=8, blocks_in_flight=2)
            out[f"sets_status_{mode}"] = {str(k): v for k, v in a["status"].items()}
            out[f"sets_stopped_{mode}"] = [bool(x) for x in a["set_stopped"]]
            out[f"sets_states_{mode}"] = [g.state for g in caught]
            out[f"sets_final2_{mode}"] = caught[1].final or ""
            out[f"sets_one_budget_{mode}"] = len({id(g.budget) for g in caught}) == 1 and len(caught) == 2
            out[f"sets_no_secret_{mode}"] = SECRET not in (mj / "summary.json").read_text()
            S.CFG["llm"]["concurrency"]["x29_adopted"] = x29_cfg
        # the shared cap: a tiny cap stops both sets; the ledger never passes it (no test breach to race the cap)
        caught.clear()
        SetGate.BREACH = False
        ID.require_pilot_exp2 = lambda s: {"approval": {"spend_cap_usd": 0.001}}
        PP.ledger_path = lambda d: TMP / "e14-cap-ledger.jsonl"
        cj = TMP / "e14-cap"
        cj.mkdir()
        c = S.pilot_run(pp, SECRET, journal_dir=str(cj), workers=8, blocks_in_flight=2)
        out["cap_capped"] = c["capped"]
        out["cap_states"] = [g.state for g in caught]
        with open(TMP / "e14-cap-ledger.jsonl") as f:
            out["cap_committed"] = PP._committed(f)
    finally:
        ID.require_pilot_exp2, LR.client_for, S.PilotGate = real
        restore()

    # @security (1): an interrupt of the main thread stops every set before the set pool joins
    import _thread
    S.CFG["periods_per_run"] = 1
    S.CFG["llm"]["concurrency"]["confirmatory"] = {"workers": None, "blocks_in_flight": None}  # the level: level_refused
    PP.ledger_path = lambda d: TMP / "e14-int-ledger.jsonl"
    ij = TMP / "e14-int"
    ij.mkdir()

    def slow_client_for(profile, key=None, permit=None):
        c = DC.endowment_custody(_slow(CLEAN, 0.2), dict(PROFILE, max_tokens=profile["max_tokens"]), budget=10 ** 6)[0]
        return type("F", (), {"for_run": staticmethod(lambda: c)})()
    real2 = (ID.require_pilot_exp2, LR.client_for)
    ID.require_pilot_exp2 = lambda s: {"approval": {"spend_cap_usd": 50.0}}
    LR.client_for = slow_client_for
    at = {}

    def reserves():
        try:
            return sum('"reserve"' in ln for ln in open(TMP / "e14-int-ledger.jsonl"))
        except OSError:
            return 0

    def interrupt():
        at["n"] = reserves()
        _thread.interrupt_main()
    threading.Timer(2.0, interrupt).start()
    try:
        S.pilot_run(S.pilot_plan([111, 112, 113, 114], periods=1, sets=2), SECRET, journal_dir=str(ij), workers=8,
                    blocks_in_flight=2)
        out["interrupt"] = "not raised"
    except KeyboardInterrupt:
        out["interrupt"] = "raised"
    finally:
        ID.require_pilot_exp2, LR.client_for = real2
        restore()
    out["interrupt_extra_reserves"] = reserves() - at.get("n", 0)
    summ = json.loads((ij / "summary.json").read_text())
    out["interrupt_stopped"] = summ["stopped"] or ""
    out["interrupt_no_secret"] = SECRET not in (ij / "summary.json").read_text()
    out["sets_over_bound"] = refusal(lambda: S.check_concurrency(48 * 2, 1))
    # X27: once the confirmatory level is frozen, the pilot runs at it (workers x sets)
    real3 = ID.require_pilot_exp2
    ID.require_pilot_exp2 = lambda s: {"approval": {"spend_cap_usd": 50.0}}
    S.CFG["llm"]["concurrency"]["confirmatory"] = {"workers": 16, "blocks_in_flight": 4}
    try:
        out["level_refused"] = refusal(lambda: S.pilot_run(S.pilot_plan([121, 122], periods=1, sets=2), SECRET,
                                                           journal_dir=str(TMP / "e14-level"), workers=4))
    finally:
        ID.require_pilot_exp2 = real3
        restore()
    return out


check("e2_14", e2_14_checks)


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
