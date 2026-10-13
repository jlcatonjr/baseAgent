"""E-RNG-04 / E-LLM-03 / E-VER-05 probe (Sugarscape): parity firewall claims. Each opt-in tier, switched on
with ZERO effect (an always-failing stub backend, so every decision falls back), or switched on as a declared
placebo (minimal harness), is compared with the plain run of the same seed, on every collected series and the
final per-agent state.
"""
from __future__ import annotations

import _model_audit_common as C  # noqa: E402
from models.sugarscape import SugarscapeModel


def state(m):
    st = {name: [repr(v) for v in m.data(name)] for name in m._collectors
          if name not in ("harness_share",)}
    st["agents"] = sorted((a.aid, m.grid.position_of(a), repr(getattr(a, "good", a.sugar)),
                           repr(getattr(a, "theta", None))) for a in m.agents)
    return st


def cmp(base_kw, variant_kw, ticks, seeds):
    out = []
    for s in seeds:
        b = SugarscapeModel(seed=s, **base_kw).run(ticks)
        v = SugarscapeModel(seed=s, **variant_kw)
        try:
            v.run(ticks)
        except Exception as e:  # noqa: BLE001 - record a crash as a finding, do not hide it
            import traceback
            tb = traceback.extract_tb(e.__traceback__)[-1]
            out.append({"seed": s, "identical": False, "crashed": f"{type(e).__name__}: {e}",
                        "crash_site": f"{tb.filename.split('baseAgent/')[-1]}:{tb.lineno}", "at_tick": v.ticks})
            continue
        sb, sv = state(b), state(v)
        tele = {k: getattr(v, k) for k in ("llm_decisions", "fallback_decisions", "trade_backend_decisions",
                                           "trade_fallback_decisions", "controller_decisions",
                                           "controller_fallbacks", "param_controller_decisions",
                                           "param_controller_fallbacks", "directed_mut_decisions",
                                           "directed_mut_fallbacks")}
        common = sorted(set(sb) & set(sv))
        out.append({"seed": s, "identical": all(sb[k] == sv[k] for k in common),
                    "compared_keys": common, "variant_only_series": sorted(set(sv) - set(sb)),
                    "series_identical": {k: sb[k] == sv[k] for k in sb if k != "agents"},
                    "final_pop_base": len(b.agents), "final_pop_variant": len(v.agents), "telemetry": tele})
    return out


SEEDS = [0, 1, 2]
single = dict(n=300)
ga = dict(n=200, exchange=True, reproduction=True, breeds="basic")
F = C.FailingBackend
cases = {
    "single:harness_p0.5": cmp(single, dict(single, agentic_harness=True, harness_prob=0.5), 60, SEEDS),
    "single:llm_True_failing": cmp(single, dict(single, llm_agents=True, backend=F()), 60, SEEDS),
    "single:llm_0.5_failing": cmp(single, dict(single, llm_agents=0.5, backend=F()), 60, SEEDS),
    "exchange:decisions_llm_failing": cmp(dict(n=200, exchange=True),
                                          dict(n=200, exchange=True, decisions="llm", backend=F()), 40, SEEDS),
    "exchange:llm_movement_True_failing": cmp(dict(n=200, exchange=True),
                                              dict(n=200, exchange=True, llm_agents=True, backend=F()), 40, SEEDS),
    "ga:harness_p0.5": cmp(ga, dict(ga, agentic_harness=True, harness_prob=0.5), 40, SEEDS),
    "ga:operator_controller_failing": cmp(ga, dict(ga, operator_controller=F(), controller_period=5), 40, SEEDS),
    "ga:param_controller_failing": cmp(ga, dict(ga, param_controller=F()), 40, SEEDS),
    "ga:directed_mutation_llm_failing": cmp(ga, dict(ga, directed_mutation="llm", mutation_controller=F()),
                                            40, SEEDS),
    "ga:reproduction_False_vs_exchange_only": cmp(dict(n=200, exchange=True),
                                                  dict(n=200, exchange=True, reproduction=False), 40, SEEDS),
}
summary = {k: sum(1 for r in v if r["identical"]) for k, v in cases.items()}

C.write("sugarscape_parity", {
    "target": "model-sugarscape", "errors": ["E-RNG-04", "E-LLM-03", "E-VER-05"],
    "seeds": SEEDS, "identical_count_of_3": summary, "cases": cases,
})
