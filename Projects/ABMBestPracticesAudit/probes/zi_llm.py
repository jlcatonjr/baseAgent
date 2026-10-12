"""Probe (E-LLM-02, E-LLM-03, E-VER-05, E-LLM-07): LLMTrader prompts and fallback accounting in ZIMarketModel.

In-process scripted stub backends only (no network, no LLM):
 * Recorder: answers "50"; every prompt is recorded and scanned for numbers that are not public state or the
   trader's own range (to detect information leaks).
 * MostlyBad: a valid answer on the first call only, then an unparseable reply ("I cannot") for every call.
 * Budget: llm_budget=1 per trader, valid answers (later asks are refused by the mediation layer).
Reports llm_decisions, fallback_decisions, fallback_rate, whether assert_llm_ran() raises, and whether the model
keeps any per-reason tally of fallbacks.
Run from the repository root:  python3 Projects/ABMBestPracticesAudit/probes/zi_llm.py
"""
import json, pathlib, re, sys
ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
import models.zi_traders as Z

OUT = ROOT / "Projects/ABMBestPracticesAudit/data/probes/zi_llm.json"

class Recorder:
    def __init__(self, answer="50"): self.prompts, self.a = [], answer
    def answer(self, prompt, **kw):
        self.prompts.append(prompt); return self.a

class MostlyBad:
    def __init__(self): self.n = 0
    def answer(self, prompt, **kw):
        self.n += 1
        return "60" if self.n == 1 else "I cannot"

res = {"probe": "zi_llm"}
# prompts
be = Recorder()
m = Z.ZIMarketModel(seed=1, llm_agents=True, backend=be)
prompts_by_agent = {}
orig = Z.LLMTrader._choose_price
def cp(self, lo, hi, market):
    n0 = len(be.prompts); v = orig(self, lo, hi, market)
    if len(be.prompts) > n0: prompts_by_agent.setdefault(self.aid, []).append((lo, hi, be.prompts[-1], market.best_bid(), market.best_ask()))
    return v
Z.LLMTrader._choose_price = cp
for _ in range(2): m.run_period()
Z.LLMTrader._choose_price = orig
others_val = 0; extra_numbers = 0
vals = {a.aid: a.valuation for a in m.agents}
for aid, lst in prompts_by_agent.items():
    for lo, hi, p, bb, ba in lst:
        nums = {int(x) for x in re.findall(r"-?\d+", p)}
        allowed = {lo, hi, m.ceiling} | ({bb} if bb is not None else set()) | ({ba} if ba is not None else set())
        if nums - allowed: extra_numbers += 1
sample_aid = sorted(prompts_by_agent)[0]
res["prompts_recorded"] = len(be.prompts)
res["prompts_with_numbers_outside_public_state_or_own_range"] = extra_numbers
res["sample_prompt"] = prompts_by_agent[sample_aid][0][2]
res["sample_prompt_trader"] = dict(aid=sample_aid, role=m.agents[sample_aid].role, valuation=vals[sample_aid])
res["prompt_states_own_valuation_explicitly"] = "value" in res["sample_prompt"].lower().replace("values", "")
# mostly-bad backend
mb = Z.ZIMarketModel(seed=1, llm_agents=True, backend=MostlyBad())
for _ in range(3): mb.run_period()
try:
    mb.assert_llm_ran(); raised = False
except AssertionError:
    raised = True
res["mostly_bad_backend"] = dict(llm_decisions=mb.llm_decisions, fallback_decisions=mb.fallback_decisions,
                                 fallback_rate=round(mb.fallback_rate(), 5), assert_llm_ran_raises=raised)
# budget refusals
bm = Z.ZIMarketModel(seed=1, llm_agents=True, backend=Recorder("60"), llm_budget=1)
for _ in range(2): bm.run_period()
res["budget_1"] = dict(llm_decisions=bm.llm_decisions, fallback_decisions=bm.fallback_decisions,
                       fallback_rate=round(bm.fallback_rate(), 5),
                       last_reasons=sorted({a.decide_reason for a in bm.agents if a.decide_reason}))
res["model_keeps_per_reason_fallback_tally"] = any(hasattr(bm, n) for n in
                                                   ("fallback_reasons", "fallback_by_reason", "decide_reasons"))
OUT.write_text(json.dumps(res, indent=1))
print(json.dumps(res, indent=1))
