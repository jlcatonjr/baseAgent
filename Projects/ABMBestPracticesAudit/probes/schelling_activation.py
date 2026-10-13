"""E-SCH-01 probe (Schelling): RandomActivation (the model's hard-coded scheduler) vs a fixed and a reversed
activation order over 20 seeds. Also measures whether early movers gain under a fixed order (share of agents
happy at tick 40 by aid quartile)."""
from __future__ import annotations

import _model_audit_common as C  # noqa: E402  (sets sys.path)
from baseagent import RandomActivation
from models.schelling import SchellingModel

SEEDS = list(range(20))
TICKS = 40


def run(seed, sched):
    m = SchellingModel(seed=seed)
    if sched is not None:
        m.scheduler = sched
    assert isinstance(SchellingModel(seed=seed).scheduler, RandomActivation)
    m.run(TICKS)
    seg, unh = m.data("segregation"), m.data("unhappy")
    n = len(m.agents)
    q = n // 4
    by_q = []
    for k in range(4):
        grp = [a for a in m.agents if k * q <= a.aid < (k + 1) * q]
        by_q.append(sum(1 for a in grp if a.happy()) / len(grp))
    t0 = next((t for t, u in enumerate(unh) if u == 0), None)
    return {"final_seg": seg[-1], "final_unhappy": unh[-1], "first_tick_zero_unhappy": t0,
            "happy_share_by_aid_quartile": by_q}


res = {}
for label, mk in (("random", lambda: None), ("fixed", C.FixedOrder), ("reverse", C.ReverseOrder)):
    res[label] = [run(s, mk()) for s in SEEDS]

summary = {}
for label, rows in res.items():
    fs = [r["final_seg"] for r in rows]
    fu = [r["final_unhappy"] for r in rows]
    m, sd = C.mean_sd(fs)
    mu, sdu = C.mean_sd(fu)
    q1 = C.mean_sd([r["happy_share_by_aid_quartile"][0] for r in rows])[0]
    q4 = C.mean_sd([r["happy_share_by_aid_quartile"][3] for r in rows])[0]
    summary[label] = {"final_seg_mean": m, "final_seg_sd": sd, "final_unhappy_mean": mu,
                      "final_unhappy_sd": sdu, "happy_share_q1_lowest_aids": q1,
                      "happy_share_q4_highest_aids": q4}
summary["welch_t_final_seg_random_vs_fixed"] = C.welch_t([r["final_seg"] for r in res["random"]],
                                                         [r["final_seg"] for r in res["fixed"]])
summary["welch_t_final_unhappy_random_vs_fixed"] = C.welch_t(
    [r["final_unhappy"] for r in res["random"]], [r["final_unhappy"] for r in res["fixed"]])

C.write("schelling_activation", {
    "target": "model-schelling", "errors": ["E-SCH-01", "E-SCH-04"],
    "config": {"seeds": SEEDS, "ticks": TICKS, "model": "SchellingModel defaults (30x30, density .8, threshold .55)"},
    "model_scheduler_is_RandomActivation": True,
    "summary": summary, "per_seed": res,
})
