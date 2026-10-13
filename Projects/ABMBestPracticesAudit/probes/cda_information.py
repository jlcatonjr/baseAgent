"""Probe (E-AGT-01, E-LLM-02, E-AGT-02): what an InformedLLMTrader's prompt contains, per treatment.

In-process recording stub backend (answers "60"; no network, no LLM). For each information treatment and
institution, run CDAMarketModel with InformedLLMTrader on Kevin's symmetric world and scan every prompt for:
 * other traders' private values or costs (numbers equal to another trader's valuation that are not public
   state: best bid/ask, ceiling, a trade price, a shout price, the trader's own range);
 * trader ids (named content only);
 * the ceiling, which defaults to v_max = max(values) under kevin_cda (the top buyer's private value).
Also walks each granted view's public (non-underscore) attributes for reachable valuations of others.
Run from the repository root:  python3 Projects/ABMBestPracticesAudit/probes/cda_information.py
"""
import json, pathlib, re, sys
ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from models.cda.model import CDAMarketModel
from models.cda.information import InformedLLMTrader, TREATMENT_STRINGS

OUT = ROOT / "Projects/ABMBestPracticesAudit/data/probes/cda_information.json"
SYM = ([110, 103, 96, 89, 82, 75, 68, 61, 54, 47, 40, 33, 26, 19, 12],
       [10, 17, 24, 31, 38, 45, 52, 59, 66, 73, 80, 87, 94, 101, 108])

class Rec:
    def __init__(self): self.log = []
    def answer(self, prompt, **kw):
        self.log.append(prompt); return "60"

res = {"probe": "cda_information", "results": {}}
for inst in ("harness", "kevin_cda"):
    for tr in TREATMENT_STRINGS:
        be = Rec()
        m = CDAMarketModel(SYM, institution=inst, seed=3, c_min=10, v_max=110, llm_agents=True, backend=be,
                           llm_agent_cls=InformedLLMTrader, information=tr, llm_budget=40)
        ctx = []
        orig = InformedLLMTrader._choose_price
        def cp(self, lo, hi, market, _o=orig):
            n0 = len(be.log); v = _o(self, lo, hi, market)
            if len(be.log) > n0: ctx.append((self, lo, hi, be.log[-1]))
            return v
        InformedLLMTrader._choose_price = cp
        m.run(2)
        InformedLLMTrader._choose_price = orig
        public = {m.ceiling} | {q["price"] for q in m.market.quotes} | {t["price"] for t in m.market.trades}
        leaks = 0; v_max_in_prompt = 0; ids = 0
        for t, lo, hi, p in ctx:
            nums = {int(x) for x in re.findall(r"\b\d+\b", p)}
            others = {a.valuation for a in m.agents if a.aid != t.aid}
            hidden = others - public - {lo, hi, t.valuation}
            if nums & hidden: leaks += 1
            if str(max(SYM[0])) in re.findall(r"\b\d+\b", p): v_max_in_prompt += 1
            if re.search(r"(buyer|seller) \d+:", p): ids += 1
        res["results"][f"{inst}|{tr}"] = dict(prompts=len(ctx), prompts_with_nonpublic_other_valuation=leaks,
                                             prompts_containing_v_max=v_max_in_prompt,
                                             prompts_with_trader_ids=ids, ceiling=m.ceiling,
                                             sample=(ctx[-1][3] if ctx else None))
OUT.write_text(json.dumps(res, indent=1))
for k, v in res["results"].items():
    print(k, {a: b for a, b in v.items() if a != "sample"})
print(res["results"]["kevin_cda|private"]["sample"])
print(res["results"]["kevin_cda|none"]["sample"])
