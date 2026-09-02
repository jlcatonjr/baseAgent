"""Live-LLM integration experiment runner (operator-OOB) — backend-agnostic, budget-bounded.

Runs each LLM-integration tier (S10 operator-rate controller, S3 born-child param one-shot, S1 directed
mutation, S2 policy weight-proposal) with an injected BACKEND FACTORY and a run-level call BUDGET that is
split ACROSS seeds (so `--budget` is a true per-tier cap, not per-seed), then applies the S4
mechanism-validity harness (`augment.validity`) so no result is trusted that (a) did not actually run the
tier (H4 — and the process EXITS NON-ZERO if a configured tier silently fell back), (b) did not move the
outcome beyond seed noise, or (c) for S1, did not beat BOTH the random and the elitist controls on a
PAIRED per-seed comparison. Writes JSON + a SUMMARY.md.

Backend-agnostic ON PURPOSE: the runner takes a zero-argument `backend_factory` returning a
`ModelBackend`, validated in-sandbox with a STUB at zero spend and driven live by the `.sh` wrapper with
`augment.augmented_goose_backend`. Live runs are NON-DETERMINISTIC — the runner reports distributions +
the S4 verdicts, never a single number as a result.

Safe-by-default even when invoked directly: `--backend goose` REQUIRES `--confirm` and an explicit
`--budget` (there is no default spend path). Prefer experiments/live/run-live.sh, which adds the egress
and S2-clearance gates this module cannot enforce (netns, decisions log).

Usage:
    python3 experiments/live/run_live.py --backend stub --tiers s10,s3,s1,s2 --budget 200
    python3 experiments/live/run_live.py --check-s2-row     # gate check only, no run, exit 0/1
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import statistics as st
import subprocess
import sys
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from models.sugarscape import SugarscapeModel, mean_welfare          # noqa: E402
from models.sugarscape_genetics import distribution_distance         # noqa: E402
from augment import validity as V                                    # noqa: E402

OUT_DIR = ROOT / "experiments" / "results" / "live"
LOG_PATH = ROOT / "references" / "security-decisions.log.csv"
DEGRADED_FALLBACK_SHARE = 0.5   # a tier that fell back on a majority of decisions is flagged degraded


def _wealth(m):
    return [a.good["sugar"] + a.good["spice"] for a in m.agents] if m.agents else []


def _base_kwargs(n, seed):
    return dict(n=n, seed=seed, exchange=True, reproduction=True, breeds="basic")


def _per_seed_budget(budget, seeds):
    """Split the run-level (per-tier) budget across seeds so total tier spend <= budget."""
    return max(1, budget // max(1, len(seeds)))


def _fell_back(m, attr):
    return int(getattr(m, attr, 0) or 0)


def _tier_verdict(decided, fell_back, **mr_kwargs):
    """mechanism_report verdict, annotated DEGRADED when a majority of decisions fell back."""
    rep = V.mechanism_report(decided=decided, configured=True, **mr_kwargs)
    share = V.fallback_share(decided, fell_back)
    verdict = rep.verdict
    if rep.ran and share > DEGRADED_FALLBACK_SHARE:
        verdict += f" [DEGRADED: fallback_share={share:.2f}]"
    return verdict, share


# ---- per-tier live runs -------------------------------------------------------------------------
def run_s10(bf, seeds, n, steps, budget):
    per, decided, fb = {}, 0, 0
    b = _per_seed_budget(budget, seeds)
    for s in seeds:
        m = SugarscapeModel(operator_controller=bf(), controller_period=10, llm_budget=b,
                            **_base_kwargs(n, s)).run(steps)
        decided += m.controller_decisions; fb += _fell_back(m, "controller_fallbacks")
        per[s] = {"controller_decisions": m.controller_decisions,
                  "controller_fallbacks": _fell_back(m, "controller_fallbacks"),
                  "r_scale_final": round(m.data("r_scale")[-1], 3), "pop_final": m.data("population")[-1]}
    verdict, share = _tier_verdict(decided, fb, tier="S10")
    return {"tier": "S10", "per_seed": per, "decided": decided, "fallback_share": round(share, 3),
            "report": verdict}


def run_s3(bf, seeds, n, steps, budget):
    per, decided, fb = {}, 0, 0
    b = _per_seed_budget(budget, seeds)
    for s in seeds:
        m = SugarscapeModel(param_controller=bf(), param_controller_budget=b,
                            **_base_kwargs(n, s)).run(steps)
        decided += m.param_controller_decisions; fb += _fell_back(m, "param_controller_fallbacks")
        per[s] = {"decisions": m.param_controller_decisions,
                  "fallbacks": _fell_back(m, "param_controller_fallbacks"),
                  "pop_final": m.data("population")[-1], "welfare": round(mean_welfare(m), 3)}
    verdict, share = _tier_verdict(decided, fb, tier="S3")
    return {"tier": "S3", "per_seed": per, "decided": decided, "fallback_share": round(share, 3),
            "report": verdict}


def run_s1(bf, seeds, n, steps, budget):
    """S1 two-control, PAIRED per seed. llm vs random ('off') vs elitist at matched seeds; the MOVED gate
    uses llm-vs-own-seed-rule distance against a cross-seed noise floor; the contamination bar is the
    FRACTION of seeds in which the llm arm beats each control (strict majority), not a means-of-means."""
    per = {}
    off_w, eli_w, llm_w = [], [], []
    shift, noise, eli_off = [], [], []
    decided, fb = 0, 0
    b = _per_seed_budget(budget, seeds)
    for s in seeds:
        off = SugarscapeModel(directed_mutation="off", **_base_kwargs(n, s)).run(steps)
        eli = SugarscapeModel(directed_mutation="elitist", **_base_kwargs(n, s)).run(steps)
        llm = SugarscapeModel(directed_mutation="llm", mutation_controller=bf(), mutation_budget=b,
                              **_base_kwargs(n, s)).run(steps)
        cross = SugarscapeModel(directed_mutation="off", **_base_kwargs(n, s + 1000)).run(steps)
        decided += llm.directed_mut_decisions; fb += _fell_back(llm, "directed_mut_fallbacks")
        off_w.append(mean_welfare(off)); eli_w.append(mean_welfare(eli)); llm_w.append(mean_welfare(llm))
        shift.append(distribution_distance(_wealth(off), _wealth(llm)))
        noise.append(distribution_distance(_wealth(off), _wealth(cross)))
        eli_off.append(distribution_distance(_wealth(off), _wealth(eli)))
        per[s] = {"welfare_off": round(mean_welfare(off), 3), "welfare_elitist": round(mean_welfare(eli), 3),
                  "welfare_llm": round(mean_welfare(llm), 3), "llm_decisions": llm.directed_mut_decisions,
                  "llm_fallbacks": _fell_back(llm, "directed_mut_fallbacks"),
                  "elitist_vs_off_dist": round(eli_off[-1], 4)}
    k = len(seeds)
    win_vs_random = sum(1 for i in range(k) if llm_w[i] > off_w[i]) / k
    win_vs_elitist = sum(1 for i in range(k) if llm_w[i] > eli_w[i]) / k
    beats_random = win_vs_random > 0.5
    beats_informed = win_vs_elitist > 0.5
    mean_shift, mean_noise = st.fmean(shift), st.fmean(noise)
    elitist_distinct = st.fmean(eli_off) > mean_noise      # hollow-control prerequisite
    moved = V.exceeds_noise(mean_shift, mean_noise)
    ran = decided > 0
    share = V.fallback_share(decided, fb)
    if not ran:
        verdict = "FAIL-did-not-run (H4)"
    elif not elitist_distinct:
        verdict = "INCONCLUSIVE-elitist~random (hollow control)"
    elif not moved:
        verdict = "FAIL-no-change-beyond-noise"
    elif not (beats_random and beats_informed):
        verdict = "FAIL-controls (paired contamination bar not cleared)"
    else:
        verdict = "SUPPORTED-necessary-not-sufficient"
    if ran and share > DEGRADED_FALLBACK_SHARE:
        verdict += f" [DEGRADED: fallback_share={share:.2f}]"
    return {"tier": "S1", "per_seed": per, "decided": decided, "fallback_share": round(share, 3),
            "elitist_distinct_from_random": elitist_distinct, "moved_beyond_noise": moved,
            "win_fraction_vs_random": round(win_vs_random, 3),
            "win_fraction_vs_elitist": round(win_vs_elitist, 3),
            "mean_shift": round(mean_shift, 4), "mean_noise_floor": round(mean_noise, 4),
            "beats_random": beats_random, "beats_informed": beats_informed, "report": verdict}


def run_s2(bf, seeds, n, steps, budget):
    per, decided, fb = {}, 0, 0
    b = _per_seed_budget(budget, seeds)
    for s in seeds:
        m = SugarscapeModel(policy=True, policy_controller=bf(), policy_budget=b,
                            n=n, seed=s, exchange=True, reproduction=True).run(steps)
        decided += m.policy_proposal_decisions; fb += _fell_back(m, "policy_proposal_fallbacks")
        per[s] = {"decisions": m.policy_proposal_decisions,
                  "fallbacks": _fell_back(m, "policy_proposal_fallbacks"),
                  "pop_final": m.data("population")[-1], "welfare": round(mean_welfare(m), 3)}
    verdict, share = _tier_verdict(decided, fb, tier="S2")
    return {"tier": "S2", "per_seed": per, "decided": decided, "fallback_share": round(share, 3),
            "report": verdict}


TIERS = {"s10": run_s10, "s3": run_s3, "s1": run_s1, "s2": run_s2}


# ---- S2 decisions-row gate (proper CSV parse + optional signature verification) ------------------
def s2_row_cleared(log_path=LOG_PATH, *, require_signature=True):
    """True only if the decisions log has an S2/policy row with a PASS-family verdict AND
    conditions_verified truthy. When AGENTTEAMS_DECISION_SIGNING_KEY is set (operator context), the
    ledger's signatures are additionally verified via scripts/verify_decision_signing.py — fail-closed:
    if verification is required and the key is absent, the gate does NOT open. Returns (ok, reason)."""
    p = pathlib.Path(log_path)
    if not p.exists():
        return False, f"no decisions log at {p}"
    row = None
    with p.open(newline="") as fh:
        for r in csv.DictReader(fh):
            action = (r.get("action_reviewed") or "").lower()
            if "s2" in action or "policy breed" in action or "policy-breed" in action:
                row = r
    if row is None:
        return False, "no S2/policy-breed row in decisions log"
    verdict = (row.get("verdict") or "").upper()
    if "PASS" not in verdict or "REJECT" in verdict or "HALT" in verdict:
        return False, f"S2 row verdict is not PASS-family ({verdict!r})"
    if (row.get("conditions_verified") or "").strip().lower() not in ("yes", "true", "1", "verified"):
        return False, "S2 row conditions_verified is not yes"
    if require_signature:
        if not os.environ.get("AGENTTEAMS_DECISION_SIGNING_KEY"):
            return False, ("S2 row present but signature UNVERIFIED (AGENTTEAMS_DECISION_SIGNING_KEY "
                           "not set — inject it from custody to verify, or pass --no-verify-signature)")
        try:
            subprocess.run([sys.executable, str(ROOT / "scripts" / "verify_decision_signing.py")],
                           check=True, capture_output=True)
        except Exception as e:  # noqa: BLE001
            return False, f"decisions-log signature verification failed: {e}"
    return True, f"S2 cleared (verdict={verdict}, conditions_verified=yes)"


# ---- backends ------------------------------------------------------------------------------------
def stub_backend_factory():
    """Zero-spend deterministic stub (ModelBackend.answer -> str). For the in-sandbox self-test only."""
    class _Stub:
        def answer(self, prompt: str) -> str:
            return "2"
    return _Stub


def goose_backend_factory(confine_egress: str):
    """LIVE backend factory — imported lazily so the stub path never pulls the goose transport."""
    from augment import augmented_goose_backend
    def _factory():
        return augmented_goose_backend(confine="auto", confine_egress=confine_egress,
                                       provider_key_env="OPENROUTER_API_KEY")
    return _factory


# ---- orchestration -------------------------------------------------------------------------------
def run(tiers, backend_factory, seeds, n, steps, budget, out_dir=OUT_DIR):
    out_dir.mkdir(parents=True, exist_ok=True)
    results = []
    for name in tiers:
        res = TIERS[name](backend_factory, seeds, n, steps, budget)
        results.append(res)
        (out_dir / f"{res['tier']}.json").write_text(json.dumps(res, indent=2, default=str))
    lines = ["# Live-LLM integration results", "",
             "NON-DETERMINISTIC (live backend). Each tier's `report` is the S4 mechanism-validity verdict "
             "(necessary-not-sufficient). S1 requires elitist != random, MOVED beyond noise, AND a paired "
             "majority win over both controls.", ""]
    for r in results:
        lines.append(f"## {r['tier']} — {r['report']}  (decided={r.get('decided')}, "
                     f"fallback_share={r.get('fallback_share')})")
    (out_dir / "SUMMARY.md").write_text("\n".join(lines) + "\n")
    return results


def _h4_failures(results):
    return [r["tier"] for r in results if str(r["report"]).startswith("FAIL-did-not-run")]


def main(argv=None):
    p = argparse.ArgumentParser(description="Run the live LLM-integration experiments (budget-bounded).")
    p.add_argument("--backend", choices=["stub", "goose"], default="stub")
    p.add_argument("--tiers", default="s10,s3,s1,s2")
    p.add_argument("--n", type=int, default=120)
    p.add_argument("--steps", type=int, default=40)
    p.add_argument("--seeds", default="1,2,3,4,5,6", help=">=6 seeds recommended for a reportable dist")
    p.add_argument("--budget", type=int, default=None,
                   help="run-level LLM call budget PER TIER (split across seeds); REQUIRED for --backend goose")
    p.add_argument("--egress", choices=["proxy", "host"], default="proxy",
                   help="goose backend confine_egress; 'host' leaves egress OPEN (explicit opt-in)")
    p.add_argument("--confirm", action="store_true", help="required for --backend goose (this SPENDS money)")
    p.add_argument("--check-s2-row", action="store_true", help="only check the S2 decisions-row gate; exit 0/1")
    p.add_argument("--no-verify-signature", action="store_true",
                   help="S2 gate: skip ledger signature verification (semantic row check only)")
    args = p.parse_args(argv)

    if args.check_s2_row:
        ok, reason = s2_row_cleared(require_signature=not args.no_verify_signature)
        print(("S2 GATE OPEN: " if ok else "S2 GATE CLOSED: ") + reason)
        return 0 if ok else 1

    tiers = [t.strip() for t in args.tiers.split(",") if t.strip()]
    seeds = [int(x) for x in args.seeds.split(",")]

    if args.backend == "stub":
        budget = args.budget if args.budget is not None else 200
        bf = stub_backend_factory()
    else:  # goose — safe-by-default even here: explicit confirm + explicit budget, no default spend
        if not args.confirm:
            print("ABORT: --backend goose SPENDS money; pass --confirm (prefer experiments/live/run-live.sh).",
                  file=sys.stderr)
            return 2
        if args.budget is None:
            print("ABORT: --backend goose requires an explicit --budget (no default spend path).",
                  file=sys.stderr)
            return 2
        budget = args.budget
        bf = goose_backend_factory(args.egress)

    results = run(tiers, bf, seeds, args.n, args.steps, budget)
    print(f"Wrote {len(results)} tier results to {OUT_DIR} (backend={args.backend}, "
          f"budget/tier={budget}, seeds={len(seeds)}).")
    for r in results:
        print(f"  {r['tier']}: {r['report']}")
    failures = _h4_failures(results)
    if failures:
        print(f"H4: configured tier(s) silently fell back to the rule: {failures} — NOT a working live run.",
              file=sys.stderr)
        return 3
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
