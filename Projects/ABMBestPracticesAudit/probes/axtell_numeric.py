"""Probe: Axtell float comparisons in utility maximization (E-NUM-01/02, E-PAR-03).

* Counts, per activation, how many candidates fall within utility_tolerance of the max (exact ties
  resolved by the private draw) and how many near-ties lie in (1e-12, 1e-9] - candidates whose ranking
  could flip on rounding noise.
* Re-runs with utility_tolerance in {0, 1e-12 (default), 1e-9} and optimization_tolerance in
  {1e-10 (default), 1e-8, 1e-6}, and compares end states and summary statistics.
* Compares naive sum() vs math.fsum() for every candidate's others_effort (order-dependent accumulation).
"""
import json, math, pathlib, statistics, sys
ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from models import axtell_firms as ax
OUT = ROOT / "Projects/ABMBestPracticesAudit/data/probes/axtell_numeric.json"

def run(params, seed=0, periods=20, instrument=False):
    m = ax.AxtellModel(seed=seed, params=params)
    stats = {"activations": 0, "tied_gt1": 0, "near_tie_1e12_1e9": 0, "max_sum_vs_fsum": 0.0,
             "startup_vs_current_singleton_exact_tie": 0}
    orig_cond = ax.FirmView.conditions
    if instrument:
        orig_step = ax.AxtellAgent.step
        def step(self):
            view = self.cap("firm"); p = self.params
            alts = []
            for c in view.candidate_firms():
                o, s = view.conditions(c)
                e = ax.optimal_effort(self.theta, o, s, p)
                alts.append((c, ax.utility(self.theta, e, o, s, p)))
                if not c.startup:
                    members = view._registry.firm_members(c.firm_id)
                    vals = [view._registry.record(x).effort for x in members if x != self.aid]
                    stats["max_sum_vs_fsum"] = max(stats["max_sum_vs_fsum"], abs(sum(vals) - math.fsum(vals)))
            mx = max(w for _, w in alts)
            gaps = [mx - w for _, w in alts]
            stats["activations"] += 1
            if sum(1 for g in gaps if g <= p.utility_tolerance) > 1:
                stats["tied_gt1"] += 1
            if any(1e-12 < g <= 1e-9 for g in gaps):
                stats["near_tie_1e12_1e9"] += 1
            orig_step(self)
        ax.AxtellAgent.step = step
    try:
        for _ in range(periods):
            m.run_period()
    finally:
        if instrument:
            ax.AxtellAgent.step = orig_step
    sizes = sorted(m.firm_sizes().values(), reverse=True)
    st = sorted((a, r.firm_id) for a, r in m.registry._records.items())
    return m, stats, {"n_firms": len(sizes), "largest": sizes[0], "mean_effort": round(m.mean_effort(), 6),
                      "free_rider_share": m.free_rider_share()}, st

if __name__ == "__main__":
    base = ax.ModelParams(n_max=500)
    _, stats, summ, st0 = run(base, instrument=True)
    variants = {}
    for name, p in {
        "utility_tolerance_0": ax.ModelParams(n_max=500, utility_tolerance=0.0),
        "utility_tolerance_1e-9": ax.ModelParams(n_max=500, utility_tolerance=1e-9),
        "optimization_tolerance_1e-8": ax.ModelParams(n_max=500, optimization_tolerance=1e-8),
        "optimization_tolerance_1e-6": ax.ModelParams(n_max=500, optimization_tolerance=1e-6),
    }.items():
        _, _, s, st = run(p)
        variants[name] = {"summary": s, "membership_identical_to_default": st == st0,
                          "agents_in_different_firm_id": sum(1 for a, b in zip(st, st0) if a != b)}
    # the free_rider_share threshold literal 0.05 sensitivity (a reporting constant)
    m, _, _, _ = run(base)
    fr = {str(t): m.free_rider_share(t) for t in (0.0, 1e-6, 0.01, 0.05, 0.1)}
    out = {"probe": "axtell_numeric", "n_max": 500, "periods": 20, "seed": 0,
           "default_tolerances": {"utility_tolerance": base.utility_tolerance,
                                  "optimization_tolerance": base.optimization_tolerance},
           "tie_stats_default": stats, "default_summary": summ, "variants": variants,
           "free_rider_share_by_threshold": fr}
    OUT.write_text(json.dumps(out, indent=2))
    print(json.dumps(out, indent=1))
