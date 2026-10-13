"""Probe: Axtell activation regime (E-SCH-01/02/03/06, E-AGT-03/04, E-SPC-04 analogue).

Observes, by monkeypatching AxtellAgent.step inside this process only:
  * per period: number of activations, distinct agents activated, max activations of one agent;
  * whether the activation order is random with replacement (vs the lit review / SPEC addendum);
  * per-activation invariants: every agent in exactly one firm; no empty firm alive; firm ids never
    reused; next_firm_id advances only on a startup; efforts in [0,1];
  * worker moves and firm births/deaths during a tick;
  * what the inherited Model.step() (RandomActivation) would do instead of run_period();
  * fixed (1..n) vs random order outcome comparison.
"""
import json, pathlib, statistics, sys
ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from models import axtell_firms as ax

OUT = ROOT / "Projects/ABMBestPracticesAudit/data/probes/axtell_activation.json"

def snapshot_state(m):
    recs = m.registry._records
    return {aid: (r.firm_id, r.effort) for aid, r in recs.items()}

def run_instrumented(seed=0, n=1000, periods=10):
    m = ax.AxtellModel(seed=seed, params=ax.ModelParams(n_max=n))
    log = []
    orig = ax.AxtellAgent.step
    viol = {"agent_not_in_exactly_one_firm": 0, "empty_firm_alive": 0, "firm_id_reused": 0,
            "next_id_moved_without_startup": 0, "effort_out_of_range": 0, "zombie_step_of_unknown_aid": 0}
    ever_ids = set(r.firm_id for r in m.registry._records.values())
    dead_ids = set()
    stats = {"moves": 0, "startups": 0, "firm_deaths": 0, "stay": 0}
    def wrapped(self):
        log.append(self.aid)
        if self.aid not in m._by_id:
            viol["zombie_step_of_unknown_aid"] += 1
        before_firms = set(r.firm_id for r in m.registry._records.values())
        rec = m.registry._records[self.aid]
        old_fid = rec.firm_id
        nid_before = m.registry.peek_next_firm_id()
        orig(self)
        nid_after = m.registry.peek_next_firm_id()
        new_fid = rec.firm_id
        after_firms = set(r.firm_id for r in m.registry._records.values())
        startup = (new_fid == nid_before and nid_after == nid_before + 1)
        if nid_after != nid_before and not startup:
            viol["next_id_moved_without_startup"] += 1
        if new_fid != old_fid:
            stats["moves"] += 1
        else:
            stats["stay"] += 1
        if startup:
            stats["startups"] += 1
            if new_fid in ever_ids:
                viol["firm_id_reused"] += 1
            ever_ids.add(new_fid)
        died = before_firms - after_firms
        stats["firm_deaths"] += len(died)
        dead_ids.update(died)
        if after_firms & dead_ids:
            viol["firm_id_reused"] += 1
        # membership: firm_members partition the population exactly
        sizes = m.firm_sizes()
        if sum(sizes.values()) != len(m.registry._records):
            viol["agent_not_in_exactly_one_firm"] += 1
        if any(v <= 0 for v in sizes.values()) or set(sizes) != set(m.registry.active_firm_ids()):
            viol["empty_firm_alive"] += 1
        if not (0.0 <= rec.effort <= 1.0):
            viol["effort_out_of_range"] += 1
    ax.AxtellAgent.step = wrapped
    per_period = []
    try:
        for p in range(periods):
            start = len(log)
            m.run_period()
            acts = log[start:]
            counts = {}
            for a in acts:
                counts[a] = counts.get(a, 0) + 1
            per_period.append({"period": p + 1, "activations": len(acts), "distinct_agents": len(counts),
                               "fraction_distinct": len(counts) / n,
                               "max_activations_one_agent": max(counts.values()),
                               "agents_not_activated": n - len(counts)})
    finally:
        ax.AxtellAgent.step = orig
    # order test: is the sequence a permutation per period (no) and is first period sorted (no)?
    first = log[:n]
    return m, {
        "seed": seed, "n": n, "periods": periods,
        "per_period": per_period,
        "mean_fraction_distinct": statistics.mean(p["fraction_distinct"] for p in per_period),
        "expected_fraction_distinct_with_replacement": 1 - (1 - 1 / n) ** n,
        "first_period_is_permutation": len(set(first)) == n,
        "first_20_activated_ids": first[:20],
        "invariant_violations": viol,
        "within_tick_events": stats,
    }

def inherited_step_probe(n=200):
    m = ax.AxtellModel(seed=1, params=ax.ModelParams(n_max=n))
    calls = []
    orig = ax.AxtellAgent.step
    def wrapped(self):
        calls.append(self.aid); orig(self)
    ax.AxtellAgent.step = wrapped
    try:
        err = None
        try:
            m.step()
        except Exception as e:  # noqa: BLE001
            err = repr(e)
    finally:
        ax.AxtellAgent.step = orig
    return {"model_step_callable": err is None, "error": err, "activations": len(calls),
            "distinct": len(set(calls)), "is_permutation": len(set(calls)) == n == len(calls),
            "ticks_after": m.ticks,
            "note": "Model.step() uses the RandomActivation scheduler passed in AxtellModel.__init__ "
                    "(each agent once, shuffled), a different regime from run_period()."}

def summarize(m):
    sizes = sorted(m.firm_sizes().values(), reverse=True)
    return {"n_firms": len(sizes), "largest": sizes[0], "mean_effort": m.mean_effort(),
            "free_rider_share": m.free_rider_share(), "singleton_share": sizes.count(1) / len(sizes)}

def order_comparison(n=500, periods=30, seeds=(0, 1, 2, 3)):
    res = {"random_with_replacement": [], "fixed_order_1_to_n": [], "shuffled_permutation": []}
    for s in seeds:
        m = ax.AxtellModel(seed=s, params=ax.ModelParams(n_max=n))
        for _ in range(periods):
            m.run_period()
        res["random_with_replacement"].append(summarize(m))
        for regime in ("fixed_order_1_to_n", "shuffled_permutation"):
            m = ax.AxtellModel(seed=s, params=ax.ModelParams(n_max=n))
            for _ in range(periods):
                order = list(range(1, n + 1))
                if regime == "shuffled_permutation":
                    m.rng.shuffle(order)
                for aid in order:
                    m._by_id[aid].step()
                m.ticks += 1
            res[regime].append(summarize(m))
    agg = {}
    for k, rows in res.items():
        agg[k] = {f: statistics.mean(r[f] for r in rows) for f in rows[0]}
    return {"n": n, "periods": periods, "seeds": list(seeds), "per_seed": res, "means": agg}

if __name__ == "__main__":
    m, act = run_instrumented()
    out = {"probe": "axtell_activation", "activation": act,
           "inherited_model_step": inherited_step_probe(),
           "order_regime_comparison": order_comparison()}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, indent=2))
    print(json.dumps({k: (v if k != "order_regime_comparison" else v["means"]) for k, v in out.items()
                      if k != "activation"}, indent=1))
    a = act.copy(); a.pop("per_period"); print(json.dumps(a, indent=1))
