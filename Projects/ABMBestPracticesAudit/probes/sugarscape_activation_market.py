"""E-SCH-01 / E-SCH-05 / E-PAR-03 / E-RNG-04 probe (Sugarscape).

* activation order: RandomActivation (hard-coded) vs fixed and reversed list order, 20 seeds — final
  population (carrying capacity) and surviving-wealth Gini; plus the early-mover advantage under a fixed order
  (survival share of the lowest vs highest aid quartile);
* the Market's per-pair unit cap (`max_units_per_pair=50`, sugarscape_agents.py:927): how often a pair stops
  because the cap binds, and whether final population / price change when it is raised to 10_000;
* llm_agents as a fraction: does the Bernoulli selection draw (model rng, interleaved with the trait draws)
  change the gen-0 trait vectors vs the plain model of the same seed? On the exchange tier, is a fraction
  honoured or silently treated as "all agents"?
"""
from __future__ import annotations

import math

import _model_audit_common as C  # noqa: E402
import models.sugarscape_agents as SA
from models.sugarscape import SugarscapeModel, gini

SEEDS = list(range(20))


def act_run(seed, sched):
    m = SugarscapeModel(n=400, seed=seed)
    if sched is not None:
        m.scheduler = sched
    alive0 = {a.aid for a in m.agents}
    m.run(100)
    surv = {a.aid for a in m.agents}
    q1 = sum(1 for i in range(100) if i in surv) / 100
    q4 = sum(1 for i in range(300, 400) if i in surv) / 100
    assert len(alive0) == 400
    return {"final_pop": len(m.agents), "gini": gini([a.sugar for a in m.agents]), "surv_q1": q1, "surv_q4": q4}


act = {lab: [act_run(s, mk()) for s in SEEDS]
       for lab, mk in (("random", lambda: None), ("fixed", C.FixedOrder), ("reverse", C.ReverseOrder))}
act_sum = {}
for lab, rows in act.items():
    act_sum[lab] = {k: C.mean_sd([r[k] for r in rows]) for k in ("final_pop", "gini", "surv_q1", "surv_q4")}
act_sum["welch_t_final_pop_random_vs_fixed"] = C.welch_t([r["final_pop"] for r in act["random"]],
                                                         [r["final_pop"] for r in act["fixed"]])
act_sum["welch_t_surv_q1_minus_q4_fixed"] = C.welch_t([r["surv_q1"] for r in act["fixed"]],
                                                      [r["surv_q4"] for r in act["fixed"]])
act_sum["welch_t_surv_q1_minus_q4_random"] = C.welch_t([r["surv_q1"] for r in act["random"]],
                                                       [r["surv_q4"] for r in act["random"]])

# ---- market cap -----------------------------------------------------------------------------------
CAP = {"pairs": 0, "cap_bound": 0}
_orig_tp = SA.Market._trade_pair


def tp(self, a, b):
    before = len(self.period_prices)
    r = _orig_tp(self, a, b)
    CAP["pairs"] += 1
    if len(self.period_prices) - before >= self.max_units_per_pair:
        CAP["cap_bound"] += 1
    return r


SA.Market._trade_pair = tp


def market_run(seed, cap, **kw):
    m = SugarscapeModel(n=300, seed=seed, exchange=True, **kw)
    m._market.max_units_per_pair = cap
    m.run(60)
    prices = [p for p in m.data("average_price") if not math.isnan(p)]
    return {"final_pop": len(m.agents), "final_price": prices[-1] if prices else None}


market = {}
for label, kw in (("exchange", {}), ("ga_basic", dict(reproduction=True, breeds="basic"))):
    rows = []
    for s in range(5):
        CAP.update(pairs=0, cap_bound=0)
        r50 = market_run(s, 50, **kw)
        bound = dict(CAP)
        r10k = market_run(s, 10_000, **kw)
        rows.append({"seed": s, "cap50": r50, "cap10000": r10k, "pairs_cap50": bound["pairs"],
                     "pairs_where_cap50_bound": bound["cap_bound"],
                     "outcome_identical": r50 == r10k})
    market[label] = rows
SA.Market._trade_pair = _orig_tp

# ---- llm fraction draws --------------------------------------------------------------------------
plain = SugarscapeModel(n=200, seed=4)
frac = SugarscapeModel(n=200, seed=4, llm_agents=0.5, backend=C.FailingBackend())
traits_p = [(a.vision, a.metabolism, a.sugar) for a in plain.agents]
traits_f = [(a.vision, a.metabolism, a.sugar) for a in frac.agents]
ex_frac = SugarscapeModel(n=200, seed=4, exchange=True, llm_agents=0.25, backend=C.FailingBackend())
llm_fraction = {
    "single_good_gen0_traits_identical_to_plain": traits_p == traits_f,
    "single_good_agents_with_different_traits": sum(1 for x, y in zip(traits_p, traits_f) if x != y),
    "exchange_llm_agents_0.25_share_with_movement_cap": sum(1 for a in ex_frac.agents
                                                           if a.llm_pm is not None) / len(ex_frac.agents),
}

C.write("sugarscape_activation_market", {
    "target": "model-sugarscape", "errors": ["E-SCH-01", "E-SCH-05", "E-PAR-03", "E-RNG-04"],
    "activation": {"seeds": SEEDS, "ticks": 100, "summary_mean_sd": act_sum, "per_seed": act},
    "market_unit_cap": market, "llm_fraction": llm_fraction,
})
