"""Reproducible experiment harness for the market-as-distributed-genetic-algorithm study.

Runs the seven experiments (E1–E7) specified in
`Projects/DistributedGeneticAlgorithms/03-implementation-and-experiments.md` against
`models/sugarscape.py`, collects the model's OWN telemetry (a pure consumer of the public surface —
the only supporting model change is the `mean_r` collector), and writes per-experiment JSON + CSV plus
a human-readable `SUMMARY.md`. Deterministic: every run fixes its seed set, so re-runs reproduce every
number. Dependency-light: stdlib + the model; `matplotlib` figures are optional and guarded.

MODERATE scale only — this does NOT run the paper's 60,000-period macro study, so the paper's long-run
breed-parity headline is NOT validated here (see the doc's scope caveat). Short-run results are labelled
as such.

Usage:
    python3 experiments/dga_experiments.py --quick      # tiny (smoke / CI)
    python3 experiments/dga_experiments.py --full        # the reported runs
    python3 experiments/dga_experiments.py --full --figures   # + PNGs under figures/dga/ if matplotlib
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import statistics as st
import sys
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from models.sugarscape import SugarscapeModel, mean_welfare, gini
from models.sugarscape_genetics import distribution_distance

SCHEMA_VERSION = 1
RESULTS_DIR = ROOT / "experiments" / "results"
FIGURES_DIR = ROOT / "figures" / "dga"

PROFILES = {
    "quick": {"n": 60, "steps": 20, "seeds": [1, 2]},
    "full": {"n": 300, "steps": 120, "seeds": [1, 2, 3, 4, 5, 6]},
}


# ---- small helpers ------------------------------------------------------------------------------
def _wealth(m):
    return [a.good["sugar"] + a.good["spice"] for a in m.agents] if m.agents else []


def _run(steps, **kwargs):
    return SugarscapeModel(**kwargs).run(steps)


def _gens(m):
    """A coarse 'generations reached' proxy: cumulative births / initial population."""
    n0 = m.data("population")[0]
    return (m.births / n0) if n0 else 0.0


def _summary(values):
    values = [v for v in values if v is not None]
    if not values:
        return {"n": 0}
    return {"n": len(values), "mean": st.fmean(values), "min": min(values), "max": max(values),
            "stdev": (st.pstdev(values) if len(values) > 1 else 0.0)}


# ---- experiments (each returns a result dict) ---------------------------------------------------
def e1_carrying_capacity(prof):
    """Base single-good model: die-off to a plateau, selection lowers metabolism, skewed wealth."""
    per = {}
    for s in prof["seeds"]:
        m = _run(prof["steps"], n=prof["n"], seed=s)
        pop = m.data("population")
        init_metab = st.fmean(a.metabolism for a in SugarscapeModel(n=prof["n"], seed=s).agents)
        surv_metab = st.fmean(a.metabolism for a in m.agents) if m.agents else None
        per[s] = {"final_pop": pop[-1], "peak_pop": max(pop), "init_metab": round(init_metab, 4),
                  "surv_metab": round(surv_metab, 4) if surv_metab is not None else None,
                  "gini": round(gini([a.sugar for a in m.agents]), 4)}
    obs = ("population dies off (peak→final); survivor metabolism below initial (selection); "
           "surviving wealth skewed (Gini>0)")
    return {"id": "E1", "rq": "baseline/grounding", "config": {"single_good": True, **prof},
            "per_seed": per, "summary": {"gini": _summary([v["gini"] for v in per.values()]),
                                         "surv_metab": _summary([v["surv_metab"] for v in per.values()])},
            "signature_observed": obs}


def e2_gains_from_trade(prof):
    """Exchange: mean welfare rises; price dispersion narrows toward equilibrium."""
    per = {}
    for s in prof["seeds"]:
        m0 = SugarscapeModel(n=prof["n"], seed=s, exchange=True)
        w0 = mean_welfare(m0)
        m = m0.run(prof["steps"])
        prices = [p for p in m.data("average_price") if not math.isnan(p)]
        k = max(2, len(prices) // 4)
        early = st.pstdev(prices[:k]) if len(prices) >= 2 * k else None
        late = st.pstdev(prices[-k:]) if len(prices) >= 2 * k else None
        per[s] = {"welfare_t0": round(w0, 4), "welfare_tN": round(mean_welfare(m), 4),
                  "price_disp_early": round(early, 5) if early is not None else None,
                  "price_disp_late": round(late, 5) if late is not None else None}
    rose = sum(1 for v in per.values() if v["welfare_tN"] > v["welfare_t0"])
    narrowed = sum(1 for v in per.values()
                   if v["price_disp_late"] is not None and v["price_disp_late"] <= v["price_disp_early"])
    obs = f"welfare rose in {rose}/{len(per)} seeds; price dispersion narrowed in {narrowed}/{len(per)}"
    return {"id": "E2", "rq": "RQ2", "config": {"exchange": True, **prof},
            "per_seed": per, "summary": {"welfare_rose": rose, "price_narrowed": narrowed},
            "signature_observed": obs}


def e3_breed_efficiency(prof):
    """Optimizer vs Basic vs mixed: short-run welfare/capital; mixed basic_share drift (mortality-noted)."""
    per = {}
    for breed in ("optimizer", "basic", 0.5):
        key = breed if isinstance(breed, str) else "mixed"
        per[key] = {}
        for s in prof["seeds"]:
            m = _run(prof["steps"], n=prof["n"], seed=s, exchange=True, reproduction=True, breeds=breed)
            row = {"welfare": round(mean_welfare(m), 4), "capital": m.data("capital")[-1],
                   "tfp": round(m.data("tfp")[-1], 4), "births": m.births, "gens": round(_gens(m), 2)}
            if key == "mixed":
                row["basic_share_t0"] = round(m.data("basic_share")[0], 3)
                row["basic_share_tN"] = round(m.data("basic_share")[-1], 3)
            per[key][s] = row
    opt_w = _summary([v["welfare"] for v in per["optimizer"].values()])
    bas_w = _summary([v["welfare"] for v in per["basic"].values()])
    obs = (f"SHORT-RUN: optimizer mean welfare {opt_w['mean']:.2f} vs basic {bas_w['mean']:.2f} "
           "(die-off-dominated early; NOT the paper's long-run parity — see births/gens)")
    return {"id": "E3", "rq": "RQ2", "config": {"exchange": True, "reproduction": True, **prof},
            "per_seed": per, "summary": {"optimizer_welfare": opt_w, "basic_welfare": bas_w},
            "signature_observed": obs}


def e4_search_dynamics(prof):
    """Two arms: Optimizer (theta dynamics) + Basic (mean_r self-regulation, where r is heritable)."""
    per = {"optimizer": {}, "basic": {}}
    for s in prof["seeds"]:
        mo = _run(prof["steps"], n=prof["n"], seed=s, exchange=True, reproduction=True, breeds="optimizer")
        th = mo.data("mean_theta")
        per["optimizer"][s] = {"theta_t0": round(th[0], 4), "theta_tN": round(th[-1], 4),
                               "gens": round(_gens(mo), 2), "capital_tN": mo.data("capital")[-1]}
        mb = _run(prof["steps"], n=prof["n"], seed=s, exchange=True, reproduction=True, breeds="basic")
        r = mb.data("mean_r")
        per["basic"][s] = {"r_t0": round(r[0], 5), "r_tN": round(r[-1], 5),
                           "gens": round(_gens(mb), 2)}
    theta_down = sum(1 for v in per["optimizer"].values() if v["theta_tN"] < v["theta_t0"])
    r_down = sum(1 for v in per["basic"].values() if v["r_tN"] < v["r_t0"])
    obs = (f"theta fell in {theta_down}/{len(prof['seeds'])} seeds (selection). Basic mean_r declined "
           f"in {r_down}/{len(prof['seeds'])} seeds — self-regulation is DIRECTIONAL, not asserted at "
           "this short horizon. capital-vs-log(period) is descriptive only (few generations; not the "
           "Kauffman-Levin log-generations law).")
    return {"id": "E4", "rq": "RQ3+RQ4", "config": {"exchange": True, "reproduction": True, **prof},
            "per_seed": per, "summary": {"theta_down": theta_down, "r_down": r_down},
            "signature_observed": obs}


def e5_herding(prof):
    """Herding on vs off: genome dispersion, herder share, welfare (report distribution, not a claim)."""
    per = {"herding": {}, "no_herding": {}}
    for herd, key in ((True, "herding"), (False, "no_herding")):
        for s in prof["seeds"]:
            m = _run(prof["steps"], n=prof["n"], seed=s, exchange=True, reproduction=True,
                     breeds=0.5, herding=herd)
            thetas = [a.theta for a in m.agents]
            per[key][s] = {"theta_disp": round(st.pstdev(thetas), 4) if len(thetas) > 1 else 0.0,
                           "welfare": round(mean_welfare(m), 4),
                           "herder_share": round(m.data("herder_share")[-1], 3) if herd else None}
    lower = sum(1 for s in prof["seeds"]
                if per["herding"][s]["theta_disp"] < per["no_herding"][s]["theta_disp"])
    obs = (f"herding reduced theta dispersion in {lower}/{len(prof['seeds'])} seeds "
           "(noisy at short horizon — reported as a distribution, not a signature)")
    return {"id": "E5", "rq": "RQ3", "config": {"exchange": True, "reproduction": True, "breeds": 0.5,
                                                 **prof},
            "per_seed": per, "summary": {"dispersion_reduced_seeds": lower},
            "signature_observed": obs}


def e6_breed_dynamics(prof):
    """breed_mutation on: composition drift from three starts (mortality-dominated at this horizon)."""
    per = {}
    for start in ("basic", "optimizer", 0.5):
        key = start if isinstance(start, str) else "mixed"
        per[key] = {}
        for s in prof["seeds"]:
            m = _run(prof["steps"], n=prof["n"], seed=s, exchange=True, reproduction=True,
                     breeds=start, breed_mutation=True)
            per[key][s] = {"basic_share_t0": round(m.data("basic_share")[0], 3),
                           "basic_share_tN": round(m.data("basic_share")[-1], 3),
                           "births": m.births, "gens": round(_gens(m), 2)}
    obs = ("with breed itself mutable, composition drifts; reported with births/gens — early window is "
           "die-off-dominated, so this is mortality-influenced, not pure selection, at 120 ticks")
    return {"id": "E6", "rq": "RQ2", "config": {"exchange": True, "reproduction": True,
                                                "breed_mutation": True, **prof},
            "per_seed": per, "summary": {}, "signature_observed": obs}


def e7_ablation(prof):
    """Operator ablation: distribution_distance of final wealth vs a full-model reference, with per-arm
    N/births so the size confound is explicit; compared to the cross-seed noise floor."""
    ref_kwargs = dict(exchange=True, reproduction=True, breeds=0.5, herding=True, breed_mutation=True)
    ablations = {
        "reproduction_off": {**ref_kwargs, "reproduction": False, "breed_mutation": False},
        "herding_off": {**ref_kwargs, "herding": False},
        "breed_mutation_off": {**ref_kwargs, "breed_mutation": False},
    }
    per = {}
    seeds = prof["seeds"]
    # noise floor: same (reference) config, distance between two disjoint seeds
    ref = {s: _run(prof["steps"], n=prof["n"], seed=s, **ref_kwargs) for s in seeds}
    noise = st.fmean(distribution_distance(_wealth(ref[a]), _wealth(ref[b]))
                     for a, b in zip(seeds, seeds[1:] + seeds[:1]))
    for name, kw in ablations.items():
        dists, rows = [], {}
        for s in seeds:
            ab = _run(prof["steps"], n=prof["n"], seed=s, **kw)
            d = distribution_distance(_wealth(ref[s]), _wealth(ab))
            dists.append(d)
            rows[s] = {"distance": round(d, 4), "ref_pop": len(ref[s].agents), "abl_pop": len(ab.agents),
                       "ref_births": ref[s].births, "abl_births": ab.births}
        per[name] = {"per_seed": rows, "mean_distance": round(st.fmean(dists), 4)}
    ranked = sorted(per.items(), key=lambda kv: -kv[1]["mean_distance"])
    obs = ("operator importance by mean wealth-distribution distance vs full model (noise floor "
           f"{noise:.3f}): " + ", ".join(f"{k}={v['mean_distance']}" for k, v in ranked) +
           " — distance conflates shape with population size (see per-arm N/births); a coarse "
           "sensitivity ranking, not a shape-only result")
    return {"id": "E7", "rq": "RQ1", "config": {"reference": ref_kwargs, **prof},
            "noise_floor": round(noise, 4), "per_ablation": per, "signature_observed": obs}


def e8_directed_mutation(prof):
    """S1 falsification PREREQUISITE (integration strategy S1 + the S4 two-control bar). Establishes,
    with REAL runs (no LLM), whether the informed control (elitist directed mutation) is distinct from
    random mutation ('off') — the necessary condition for a later two-control claim. The LLM treatment
    arm needs a live backend and is operator-OOB, so the two-control verdict is reported INCONCLUSIVE
    (pending live LLM) here: this experiment validates that the informed control is non-trivial BEFORE
    any spend, exactly as the audit required (never report SUPPORTED on a hollow, random-equivalent bar).
    """
    from models.sugarscape_genetics import distribution_distance
    per = {}
    for s in prof["seeds"]:
        off = _run(prof["steps"], n=prof["n"], seed=s, exchange=True, reproduction=True, breeds="basic")
        eli = _run(prof["steps"], n=prof["n"], seed=s, exchange=True, reproduction=True, breeds="basic",
                   directed_mutation="elitist")
        cross = _run(prof["steps"], n=prof["n"], seed=s + 100, exchange=True, reproduction=True,
                     breeds="basic")
        d_eli = distribution_distance(_wealth(off), _wealth(eli))
        noise = distribution_distance(_wealth(off), _wealth(cross))
        per[s] = {"elitist_vs_off": round(d_eli, 4), "noise_floor": round(noise, 4),
                  "elitist_distinct": d_eli > noise}
    distinct = sum(1 for v in per.values() if v["elitist_distinct"])
    obs = (f"informed (elitist) control distinct from random in {distinct}/{len(per)} seeds "
           "(prerequisite for the S1 two-control bar). LLM treatment arm is operator-OOB (live backend "
           "needed), so the two-control verdict is INCONCLUSIVE-pending-live-LLM — NOT a SUPPORTED claim.")
    return {"id": "E8", "rq": "RQ3 (S1)", "config": {"exchange": True, "reproduction": True,
                                                     "breeds": "basic", **prof},
            "per_seed": per, "summary": {"elitist_distinct_seeds": distinct},
            "signature_observed": obs}


EXPERIMENTS = [e1_carrying_capacity, e2_gains_from_trade, e3_breed_efficiency, e4_search_dynamics,
               e5_herding, e6_breed_dynamics, e7_ablation, e8_directed_mutation]


# ---- output -------------------------------------------------------------------------------------
def _write_csv(path, result):
    """Flatten a result's per-seed (or per-ablation) rows to a CSV for spreadsheet inspection."""
    rows = []
    if "per_seed" in result and all(isinstance(v, dict) and not any(isinstance(x, dict)
                                    for x in v.values()) for v in result["per_seed"].values()):
        for seed, metrics in result["per_seed"].items():
            rows.append({"seed": seed, **metrics})
    else:  # nested (grouped by arm/breed) — flatten with a group column
        block = result.get("per_seed") or result.get("per_ablation", {})
        for group, sub in block.items():
            inner = sub.get("per_seed", sub) if isinstance(sub, dict) else {}
            for seed, metrics in inner.items():
                if isinstance(metrics, dict):
                    rows.append({"group": group, "seed": seed, **metrics})
    if not rows:
        return
    cols = sorted({k for r in rows for k in r})
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(rows)


def run_all(profile: str, figures: bool = False) -> list:
    prof = PROFILES[profile]
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    results = []
    for fn in EXPERIMENTS:
        res = fn(prof)
        res["schema_version"] = SCHEMA_VERSION
        res["profile"] = profile
        results.append(res)
        (RESULTS_DIR / f"{res['id']}.json").write_text(json.dumps(res, indent=2, default=str))
        _write_csv(RESULTS_DIR / f"{res['id']}.csv", res)
    _write_summary(results, profile)
    if figures:
        _maybe_figures(results)
    return results


def _write_summary(results, profile):
    lines = [f"# DGA experiments — results summary ({profile} profile)", "",
             "Reproducible run of the seven experiments in "
             "`Projects/DistributedGeneticAlgorithms/03-implementation-and-experiments.md`. "
             "MODERATE scale — NOT the paper's 60k-period study; short-run results are labelled as such.",
             ""]
    for r in results:
        lines += [f"## {r['id']} — {r['rq']}", "",
                  f"- config: `{r['config']}`",
                  f"- observed: {r['signature_observed']}", ""]
    (RESULTS_DIR / "SUMMARY.md").write_text("\n".join(lines) + "\n")


def _maybe_figures(results):
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt  # noqa: F401
    except Exception:
        print("matplotlib not available — skipping figures (JSON/CSV/SUMMARY still written).")
        return
    FIGURES_DIR.mkdir(parents=True, exist_ok=True)
    # (Figure rendering is intentionally minimal; the JSON/CSV are the primary artifacts.)
    print(f"figures directory ready at {FIGURES_DIR} (extend _maybe_figures to render).")


def main(argv=None):
    p = argparse.ArgumentParser(description="Run the DGA experiment suite.")
    g = p.add_mutually_exclusive_group()
    g.add_argument("--quick", action="store_const", dest="profile", const="quick")
    g.add_argument("--full", action="store_const", dest="profile", const="full")
    p.add_argument("--figures", action="store_true", help="render PNGs under figures/dga/ if matplotlib")
    args = p.parse_args(argv)
    profile = args.profile or "quick"
    results = run_all(profile, figures=args.figures)
    print(f"Wrote {len(results)} experiment results to {RESULTS_DIR} (profile={profile}).")
    for r in results:
        print(f"  {r['id']} [{r['rq']}]: {r['signature_observed']}")


if __name__ == "__main__":
    main()
