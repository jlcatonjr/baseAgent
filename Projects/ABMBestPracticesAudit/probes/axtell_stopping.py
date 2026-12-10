"""Probe: Axtell stopping horizon, burn-in and the growth-scaling 'honest negative' (E-SCH-05, E-OUT-02,
E-OUT-03/04, E-VAL-01/04).

1. Horizon sensitivity: n_firms / largest / mean effort / free-rider share at periods 10..80, 5 seeds.
2. Growth dispersion vs size on the Python oracle measured two ways:
   (a) the baseAgent table (sd of same-id log output growth by begin size 1..10, all periods pooled,
       no burn-in) - the method axtell-emergent-findings.md section 4 describes;
   (b) Schuler's Validation.jl method (burn-in, sizes >= 2 with >= 3 obs, OLS of log sd on log size),
       per seed and pooled.
   Run for 8 seeds x 50 periods (the doc's sweep) and for Schuler's 20 seeds (101..120) x 40 periods,
   burn-in 10.
"""
import json, math, pathlib, statistics, sys
ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from models.axtell_firms import AxtellModel, ModelParams, production
OUT = ROOT / "Projects/ABMBestPracticesAudit/data/probes/axtell_stopping.json"

def snap(m):
    sizes = m.firm_sizes()
    eff = {}
    for r in m.registry._records.values():
        eff[r.firm_id] = eff.get(r.firm_id, 0.0) + r.effort
    out = {f: production(e, m.params) for f, e in eff.items()}
    return sizes, out

def simulate(seed, periods, n=1000):
    m = AxtellModel(seed=seed, params=ModelParams(n_max=n))
    states = [snap(m)]
    summ = {}
    for t in range(1, periods + 1):
        m.run_period()
        states.append(snap(m))
        if t % 10 == 0:
            s = sorted(states[-1][0].values(), reverse=True)
            summ[t] = {"n_firms": len(s), "largest": s[0], "mean_effort": m.mean_effort(),
                       "free_rider_share": m.free_rider_share()}
    return states, summ

def sd(v):
    if len(v) < 2: return 0.0
    mu = sum(v) / len(v)
    return math.sqrt(sum((x - mu) ** 2 for x in v) / (len(v) - 1))

def size_growth(states, burn_in):
    """states[0] is the initial state; period_states = states[1:]; Schuler samples period_states[burn_in:]."""
    sampled = states[1:][burn_in:]
    g = {}
    for prev, cur in zip(sampled, sampled[1:]):
        (ps, po), (_, co) = prev, cur
        for f in set(po) & set(co):
            if po[f] > 0 and co[f] > 0:
                g.setdefault(ps[f], []).append(math.log(co[f] / po[f]))
    return g

def fit(g):
    pairs = sorted((s, sd(v)) for s, v in g.items() if s >= 2 and len(v) >= 3 and sd(v) > 0)
    if len(pairs) < 2: return {"slope": None, "groups": len(pairs)}
    x = [math.log(s) for s, _ in pairs]; y = [math.log(d) for _, d in pairs]
    xm, ym = statistics.mean(x), statistics.mean(y)
    sxx = sum((a - xm) ** 2 for a in x)
    slope = sum((a - xm) * (b - ym) for a, b in zip(x, y)) / sxx
    return {"slope": slope, "groups": len(pairs)}

def table(g):
    return {s: {"sd": round(sd(g[s]), 3), "n": len(g[s])} for s in sorted(g) if s <= 10}

def merge(gs):
    out = {}
    for g in gs:
        for k, v in g.items():
            out.setdefault(k, []).extend(v)
    return out

def sweep(seeds, periods, burn_ins):
    runs = {s: simulate(s, periods) for s in seeds}
    res = {"seeds": list(seeds), "periods": periods, "by_burn_in": {}}
    for b in burn_ins:
        per_seed = {s: fit(size_growth(runs[s][0], b)) for s in seeds}
        slopes = [v["slope"] for v in per_seed.values() if v["slope"] is not None]
        pooled = merge(size_growth(runs[s][0], b) for s in seeds)
        res["by_burn_in"][b] = {
            "per_seed_slope": {str(k): v["slope"] for k, v in per_seed.items()},
            "n_negative_slopes": sum(1 for x in slopes if x < 0), "n_seeds": len(slopes),
            "median_slope": statistics.median(slopes) if slopes else None,
            "pooled_fit_sizes_ge2": fit(pooled),
            "pooled_table_sizes_1_to_10": table(pooled),
        }
    res["horizon_summary_means"] = {
        t: {f: statistics.mean(runs[s][1][t][f] for s in seeds) for f in runs[seeds[0]][1][t]}
        for t in runs[seeds[0]][1]}
    return res

if __name__ == "__main__":
    out = {"probe": "axtell_stopping", "n_max": 1000,
           "doc_sweep_8x50": sweep(list(range(8)), 50, [0, 10, 20]),
           "schuler_protocol_20x40": sweep(list(range(101, 121)), 40, [0, 10]),
           "long_horizon_5x80": {"note": "summary stats only", **{k: v for k, v in
                                  sweep(list(range(5)), 80, [20]).items() if k == "horizon_summary_means"}}}
    OUT.write_text(json.dumps(out, indent=2))
    for k in ("doc_sweep_8x50", "schuler_protocol_20x40"):
        for b, r in out[k]["by_burn_in"].items():
            print(k, "burn_in", b, "neg", r["n_negative_slopes"], "/", r["n_seeds"], "median", r["median_slope"],
                  "pooled", r["pooled_fit_sizes_ge2"])
            print("   table", r["pooled_table_sizes_1_to_10"])
    print(json.dumps(out["long_horizon_5x80"], indent=1))
