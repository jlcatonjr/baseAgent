#!/usr/bin/env python3
"""A12 compatibility DRIVER — runs INSIDE the scratch directory made by `a12_compat_check.py`, in a clean
`python -I` subprocess, against Kevin Vallier's exported Experiment 1 code and this branch's exported harness.
Not meant to be run from the repository: `python a12_compat_driver.py <scratch-dir>`.

Checks (offline, scripted transports, zero spend): meta reaches events and journal receipts; the production layer's
`finalize_journal` reconciles and replays; `replay_run` matches; `llm_runner.run_cell` settles at `meta.cost` and
records the served [provider, model] pair; a provider change halts (ProviderDrift); and — documenting the production
layer's drift reader, not changing it — what happens when the served provider is UNKNOWN (`meta.provider` None). The
production layer (`experiments/agenticcapital_production`) is the harness's since K9 step 3; the science (`ac_sim`)
is Kevin's.
"""
import glob, json, os, re, sys
HERE = os.path.abspath(sys.argv[1])
sys.path.insert(0, os.path.join(HERE, "experiment1", "sim"))
import ac_sim as S                      # Kevin's module: inserts ./experiment1/baseAgent on sys.path
from experiments.agenticcapital_production import journal as J, decider as DC, llm_runner as R   # K9 step 3
from augment.backends import openrouter as OR
from augment import manager as M

BA = os.path.join(HERE, "experiment1", "baseAgent")
assert os.path.dirname(M.__file__).startswith(BA), ("shadowed harness", M.__file__)
assert os.path.dirname(OR.__file__).startswith(BA), ("shadowed backend", OR.__file__)
assert os.path.dirname(R.__file__).startswith(BA), ("shadowed production layer", R.__file__)
assert S.CODE_ID["harness_head"] is None, "expected fixture mode (no git HEAD) in the scratch directory"
print("fixture mode: CODE_ID.harness_head = None; harness imported from", BA)
print("harness_files sha256 (manager.py differs from the 7cc1600 pin by design):")
for f, h in sorted(S.CODE_ID["harness_files"].items()):
    print(f"  {h[:16]}  {f}")

LLAMA = "meta-llama/llama-3.1-8b-instruct"
PROFILE = {"provider": "deepinfra/fp8", "slug": LLAMA, "temperature": 1.0, "max_tokens": 8}
JEV = {"provider": "typesafe", "slug": "typesafe/jev-1.13", "temperature": None, "max_tokens": None,
       "jev_instruction": "Choose the option that maximizes your earnings this period."}
OPT = re.compile(r"^(\d+): ", re.M)


class ChatScript:
    """Offline OpenRouter chat: answers the middle option; reports usage.cost and the served provider."""
    def __init__(self, served="DeepInfra"):
        # served: a provider display name, None (no openrouter_metadata: served provider unknown), or a
        # function of the 1-based call number returning either
        self.served = served; self.calls = 0; self.bodies = []

    def __call__(self, url, body, headers, key, timeout):
        assert url == OR.CHAT_URL and headers == {"X-OpenRouter-Metadata": "enabled"}
        d = json.loads(body); self.calls += 1; self.bodies.append(d)
        assert d["provider"] == {"order": ["deepinfra/fp8"], "allow_fallbacks": False, "require_parameters": True}
        n = len(OPT.findall(d["messages"][0]["content"]))
        pt = len(body) // 4
        served = self.served(self.calls) if callable(self.served) else self.served
        out = {"id": f"gen-{self.calls}", "model": LLAMA, "system_fingerprint": None,
               "choices": [{"message": {"role": "assistant", "content": str(n // 2)}}],
               "usage": {"prompt_tokens": pt, "completion_tokens": 1, "cost": round((pt * 0.02 + 0.04) / 1e6, 12),
                         "completion_tokens_details": {"reasoning_tokens": 0}}}
        if served is not None:
            out["openrouter_metadata"] = {"attempts": [{"provider": served, "model": LLAMA, "status": 200}]}
        return 200, json.dumps(out).encode()


class JevScript:
    """Offline decisions API: a fixed distribution peaked at the lowest-index option; argmax is returned."""
    def __init__(self):
        self.calls = 0

    def __call__(self, url, body, headers, key, timeout):
        assert url == OR.DECISIONS_URL
        d = json.loads(body); self.calls += 1
        crit = d["questions"]["choice"]["criteria"]
        assert d["state"].count("\n") > 5 and list(crit) == [str(i) for i in range(len(crit))]
        k = len(crit); probs = {str(i): (0.5 if i == 0 else 0.5 / (k - 1)) for i in range(k)} if k > 1 else {"0": 1.0}
        it = len(body) // 4
        out = {"id": f"dec-{self.calls}", "model": "typesafe/jev-1.13-20260917", "provider": "TypeSafe",
               "answers": {"choice": {"type": "choice", "choice": "0", "probabilities": probs, "confidence": 0.5}},
               "usage": {"input_tokens": it, "output_tokens": 0, "cost": round(it * 0.042 / 1e6, 12)}}
        return 200, json.dumps(out).encode()


def lines(p):
    return [json.loads(l) for l in open(p) if l.strip()]


def check_run(tag, profile, backend_cls, script, arm_label, world, seed):
    be = backend_cls.from_profile(profile, key="offline-dummy", transport=script)
    client = DC.MediatedClient(be, profile)
    path = os.path.join(HERE, f"{tag}.journal.jsonl"); j = J.Journal(path)
    out = S.run_one(world, S.llm_arm(arm_label, profile), None, seed, periods=1, client=client, journal=j,
                    fixture=True, record=True)
    j.close()
    opps = [e for e in out["events"] if e["k"] == "opp" and "llm" in e]
    assert opps and all(isinstance(e["llm"].get("meta"), dict) for e in opps), "meta missing from events"
    for e in opps:
        m = e["llm"]["meta"]
        assert json.loads(json.dumps(m)) == m
        assert m["provider_requested"] == profile["provider"] and m["model"] and m["provider"]
        assert isinstance(m["cost"], float) and "offline-dummy" not in json.dumps(m)
    recv = [r for r in lines(path) if r.get("j") == "recv"]
    assert recv and all(isinstance(r.get("meta"), dict) for r in recv), "meta missing from journal receipts"
    assert "offline-dummy" not in open(path).read(), "key leaked into the journal"
    res, st = J.finalize_journal(path)                    # reconciliation (meta included) + replay from disk
    assert res["trace_sha"] == out["trace_sha"], "finalize_journal replay diverged"
    rep = S.replay_run(out["events"])
    assert rep["trace_sha"] == out["trace_sha"], "replay_run diverged"
    print(f"[{tag}] opportunities with a model call: {len(opps)}; receipts with meta: {len(recv)}; "
          f"trace {out['trace_sha'][:16]} == finalize == replay; transport calls {script.calls}")
    print(f"[{tag}] sample meta: {json.dumps(opps[0]['llm']['meta'], sort_keys=True)}")
    return opps


# 1. chat, Tier B (Kevin's LS-B arm), and Jev, Tier A
chat_opps = check_run("chat", PROFILE, OR.ChatBackend, ChatScript(), "LLM-B", "symmetric", 11)
jev_opps = check_run("jev", JEV, OR.JevBackend, JevScript(), "LLM-A", "symmetric", 12)
for e in jev_opps:
    m = e["llm"]["meta"]
    assert m["draw"] == "0" and e["llm"]["ix"] == 0 and abs(sum(m["distribution"].values()) - 1) < 1e-9
print("[jev] draw == parsed index for every opportunity; distribution recorded")

# 2. the production layer's paid-run coordinator: cost reader + drift reader
pricing = {"input_usd_per_mtok": 0.02, "output_usd_per_mtok": 0.04, "max_output_tokens": 8, "input_copies": 1,
           "overhead_tokens": 64}
out_dir = os.path.join(HERE, "runner")
script = ChatScript()
factory = lambda: DC.MediatedClient(OR.ChatBackend.from_profile(PROFILE, key="offline-dummy", transport=script), PROFILE)
st = R.run_cell(PROFILE, "LS-B", "pilot", [21], factory, out_dir, periods=1, fixture=True,
                allocation_usd=1.0, pricing=pricing, max_calls_per_run=2000)
assert st["status"] == "complete", st
def served(state):
    """Kevin's served-by record: v8 stored [provider, model]; v11 stores {"provider": ..., "model": ...}."""
    sb = state.get("served_by")
    return [sb.get("provider"), sb.get("model")] if isinstance(sb, dict) else sb


state = json.load(open(os.path.join(out_dir, "MODEL_STATE.json")))
assert served(state) == ["DeepInfra", LLAMA], state["served_by"]
recs = [r for p in glob.glob(os.path.join(out_dir, "*.journal.jsonl")) for r in lines(p)]
settled = [r for r in recs if r.get("j") == "recv" and "reply" in r]
assert settled and all(r["cost"] == r["meta"]["cost"] for r in settled), "cost reader did not settle at meta.cost"
calls, usd = R.recorded_usage(out_dir)
assert abs(usd - sum(r["meta"]["cost"] for r in settled)) < 1e-12
print(f"[runner] run_cell complete; served_by={state['served_by']}; {len(settled)} receipts settled at meta.cost; "
      f"recorded usage {calls} requests, ${usd:.8f}")

drift = ChatScript(served="Groq")
factory2 = lambda: DC.MediatedClient(OR.ChatBackend.from_profile(PROFILE, key="offline-dummy", transport=drift), PROFILE)
try:
    R.run_cell(PROFILE, "LS-B", "pilot", [22], factory2, out_dir, periods=1, fixture=True, max_calls_per_run=2000)
except R.ProviderDrift as exc:
    print(f"[runner] provider change halts the directory as designed: ProviderDrift({str(exc)[:90]}...)")
else:
    raise AssertionError("a receipt served by another provider did not halt the directory")
halt = json.load(open(os.path.join(out_dir, "MODEL_STATE.json")))["halt"]
assert halt and "Groq" in halt["reason"]

# 3. provider UNKNOWN (adversarial case; the production layer unchanged — this documents what it does). Kevin's v11 rule
#    (letter of 2026-09-30, accepted as K6-D2): a receipt that does not report its provider is COUNTED but neither
#    fixes nor changes the recorded value; only a REPORTED, different provider or model halts. (v8 locked onto the
#    first report, None included, and halted at the next differing one.)
def runner_case(tag, served, seed):
    d = os.path.join(HERE, f"runner-{tag}")
    sc = ChatScript(served=served)
    fac = lambda: DC.MediatedClient(OR.ChatBackend.from_profile(PROFILE, key="offline-dummy", transport=sc), PROFILE)
    try:
        st = R.run_cell(PROFILE, "LS-B", "pilot", [seed], fac, d, periods=1, fixture=True, max_calls_per_run=2000)
        outcome = f"status={st['status']}"
    except R.ProviderDrift as exc:
        outcome = f"ProviderDrift: {str(exc)[:140]}"
    state = json.load(open(os.path.join(d, "MODEL_STATE.json")))
    recs = [r for p in glob.glob(os.path.join(d, "*.journal.jsonl")) for r in lines(p)]
    provs = [r["meta"].get("provider") for r in recs if r.get("j") == "recv" and "meta" in r]
    print(f"[unknown-provider:{tag}] {outcome}; served_by={state['served_by']}; halt="
          f"{(state['halt'] or {}).get('reason')}; receipts={len(provs)}; receipt providers="
          f"{sorted(set(map(str, provs)))}")
    return state, provs

st1, p1 = runner_case("first-unknown", lambda k: None if k == 1 else "DeepInfra", 31)
assert p1[0] is None and not st1["halt"] and "DeepInfra" in p1, "v11: a missing first report must not lock or halt"
st2, p2 = runner_case("always-unknown", None, 32)
assert not st2["halt"] and set(p2) == {None}, "v11: missing reports are counted, never a halt"
st3, p3 = runner_case("later-unknown", lambda k: "DeepInfra" if k < 5 else None, 33)
assert not st3["halt"] and p3[-1] is None and len(p3) > 5, "v11: a later missing report must not halt"
# 4. merge-review fixes, against the real coordinator: N4 (a handle without a declared kind is refused at the gate and
#    raises elsewhere) and B2 (a NEW approval records only a plan inside the model directory).
class NoKind:
    cohort = None
with R.Coordinator(os.path.join(HERE, "runner-n4"), R.canonical(PROFILE)) as co:
    assert co.before_request(NoKind(), 1, "x") is None, "N4: a handle without a kind was admitted"
    try:
        co._handle_cohort(NoKind())
    except R.UnknownHandleKind:
        pass
    else:
        raise AssertionError("N4: a handle without a kind passed as standalone")
for bad in (os.path.join(HERE, "plan.json"), os.path.join(out_dir, "..", "plan.json")):
    try:
        R.plan_ref(out_dir, bad)
    except R.PlanPathError:
        pass
    else:
        raise AssertionError(f"B2: a plan outside the model directory was recorded: {bad}")
assert R.plan_ref(out_dir, os.path.join(out_dir, "plan.json")) == "plan.json"
print("[review] N4: undeclared handle kinds refused; B2: plans outside the model directory refused")
print("A12 COMPAT CHECK: PASS")
