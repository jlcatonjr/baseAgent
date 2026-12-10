"""KF-04 follow-up (adversarial review RA-adv-1): is the negative slope of growth-rate dispersion on firm size robust
to the small-sample bias of log(sample sd) in sparse large-size groups?

Re-uses axtell_stopping.py's simulation and growth extraction unchanged, then fits log sd on log size four ways:
  ols_n3        the original: unweighted OLS, groups with n >= 3 (biased toward negative when groups thin with size)
  wls_n         weighted least squares, weight = n per group
  ols_n30       unweighted OLS, only groups with n >= 30 (bias of log sd < ~0.02)
  logbin_n30    sizes pooled into log2 bins [2,3],[4,7],[8,15],...; one sd per bin; bins with n >= 30; OLS on log mid
Per seed (8 seeds x 50 periods, burn-in 10; the docs' sweep) and pooled across seeds; also Schuler's 20 seeds x 40.
"""
import json, math, pathlib, statistics, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import axtell_stopping as A  # noqa: E402

OUT = A.ROOT / "Projects/ABMBestPracticesAudit/data/probes/axtell_scaling_robust.json"

def ols(x, y, w=None):
    w = w or [1.0] * len(x)
    sw = sum(w); xm = sum(a * b for a, b in zip(w, x)) / sw; ym = sum(a * b for a, b in zip(w, y)) / sw
    sxx = sum(wi * (a - xm) ** 2 for wi, a in zip(w, x))
    return sum(wi * (a - xm) * (b - ym) for wi, a, b in zip(w, x, y)) / sxx if sxx else None

def fits(g):
    groups = [(s, v) for s, v in g.items() if s >= 2 and A.sd(v) > 0]
    res = {}
    p3 = [(s, v) for s, v in groups if len(v) >= 3]
    res["ols_n3"] = ols([math.log(s) for s, _ in p3], [math.log(A.sd(v)) for _, v in p3]) if len(p3) > 1 else None
    res["wls_n"] = ols([math.log(s) for s, _ in p3], [math.log(A.sd(v)) for _, v in p3], [len(v) for _, v in p3]) if len(p3) > 1 else None
    p30 = [(s, v) for s, v in groups if len(v) >= 30]
    res["ols_n30"] = ols([math.log(s) for s, _ in p30], [math.log(A.sd(v)) for _, v in p30]) if len(p30) > 1 else None
    res["n30_size_range"] = [min(s for s, _ in p30), max(s for s, _ in p30)] if p30 else None
    bins = {}
    for s, v in g.items():
        if s >= 2:
            bins.setdefault(int(math.log2(s)), []).extend(v)
    b30 = [(k, v) for k, v in bins.items() if len(v) >= 30 and A.sd(v) > 0]
    res["logbin_n30"] = ols([k + 0.5 for k, _ in b30], [math.log(A.sd(v)) / math.log(2) for _, v in b30]) if len(b30) > 1 else None
    res["logbin_table"] = {f"{2**k}-{2**(k+1)-1}": {"sd": round(A.sd(v), 3), "n": len(v)} for k, v in sorted(bins.items())}
    return res

def sweep(seeds, periods, burn):
    runs = {s: A.simulate(s, periods)[0] for s in seeds}
    per = {s: fits(A.size_growth(runs[s], burn)) for s in seeds}
    keys = ["ols_n3", "wls_n", "ols_n30", "logbin_n30"]
    summary = {k: {"negative": sum(1 for s in seeds if per[s][k] is not None and per[s][k] < 0),
                   "fitted": sum(1 for s in seeds if per[s][k] is not None),
                   "median": statistics.median([per[s][k] for s in seeds if per[s][k] is not None])} for k in keys}
    pooled = fits(A.merge(A.size_growth(runs[s], burn) for s in seeds))
    return {"seeds": seeds, "periods": periods, "burn_in": burn, "summary": summary, "pooled": pooled,
            "per_seed": {str(s): {k: per[s][k] for k in keys} for s in seeds}}

out = {"probe": "axtell_scaling_robust", "doc_sweep_8x50": sweep(list(range(8)), 50, 10),
       "schuler_20x40": sweep(list(range(101, 121)), 40, 10)}
OUT.write_text(json.dumps(out, indent=1))
for k in ("doc_sweep_8x50", "schuler_20x40"):
    print(k, json.dumps(out[k]["summary"]))
    print("  pooled", {kk: out[k]["pooled"][kk] for kk in ("ols_n3", "wls_n", "ols_n30", "logbin_n30", "n30_size_range")})
    print("  bins", out[k]["pooled"]["logbin_table"])
