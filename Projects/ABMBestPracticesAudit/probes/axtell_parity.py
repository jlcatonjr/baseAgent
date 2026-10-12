"""Probe: Axtell treatment switches and the random stream (E-RNG-03/04, E-LLM-02/03).

Compares the FULL end state (every agent's firm_id and effort repr) - not just snapshots - between the
plain baseline and: all nine extension flags on; llm_agents=False / 0; agentic_harness on (prob 1.0);
a fully-refusing stub LLM tier with llm_agents=True (fail-closed default == plain rule); and the same
refusing stub with a FRACTIONAL llm_agents=0.5 (Bernoulli membership drawn on the shared model rng).
A capturing stub records rendered prompts for the information-set check. Zero-spend stubs only.
"""
import json, pathlib, sys, hashlib
ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from models.axtell_firms import AxtellModel, ModelParams, ModelConfig
OUT = ROOT / "Projects/ABMBestPracticesAudit/data/probes/axtell_parity.json"

class Refusing:
    def answer(self, prompt): return ""

class Capturing:
    def __init__(self): self.prompts = []
    def answer(self, prompt):
        self.prompts.append(prompt); return "0"

P = ModelParams(n_max=200)
PERIODS = 6

def state(**kw):
    m = AxtellModel(seed=11, params=P, **kw)
    first_acts = []
    for _ in range(PERIODS):
        m.run_period()
    st = sorted((aid, r.firm_id, repr(r.effort)) for aid, r in m.registry._records.items())
    return hashlib.sha256(json.dumps(st).encode()).hexdigest(), m

def first_activation_ids(**kw):
    m = AxtellModel(seed=11, params=P, **kw)
    # read the next 10 activation draws without disturbing the model: copy rng state
    import random
    r = random.Random(); r.setstate(m.rng.getstate())
    return [r.randint(1, P.n_max) for _ in range(10)]

if __name__ == "__main__":
    base, mb = state()
    rows = {}
    for name, kw in {
        "all_flags_on": dict(config=ModelConfig.all_extensions_enabled()),
        "llm_agents_False": dict(llm_agents=False),
        "llm_agents_0": dict(llm_agents=0),
        "harness_on_prob1": dict(agentic_harness=True, harness_prob=1.0),
        "refusing_llm_all": dict(llm_agents=True, backend=Refusing()),
        "refusing_llm_fraction_0.5": dict(llm_agents=0.5, backend=Refusing()),
        "refusing_llm_fraction_0.0001": dict(llm_agents=0.0001, backend=Refusing()),
    }.items():
        h, m = state(**kw)
        rows[name] = {"full_state_identical_to_plain": h == base,
                      "first10_activation_draws_identical": first_activation_ids(**kw) == first_activation_ids(),
                      "n_llm_agents": sum(1 for a in m.agents if type(a).__name__ == "LLMFirmAgent"),
                      "llm_decisions": m.llm_decisions, "fallback_decisions": m.fallback_decisions}
    cap = Capturing()
    m = AxtellModel(seed=11, params=ModelParams(n_max=30), llm_agents=True, backend=cap)
    m.run_period()
    sample = cap.prompts[0] if cap.prompts else None
    thetas = [repr(r.theta)[:8] for r in m.registry._records.values()]
    leaks_theta = any(t in p for p in cap.prompts for t in thetas if len(t) >= 6)
    out = {"probe": "axtell_parity", "n_max": P.n_max, "periods": PERIODS, "seed": 11,
           "plain_hash": base, "variants": rows,
           "prompt_sample": sample, "n_prompts": len(cap.prompts),
           "prompt_contains_any_agent_theta_prefix": leaks_theta}
    OUT.write_text(json.dumps(out, indent=2))
    print(json.dumps(out, indent=1))
