#!/usr/bin/env python3
"""analyze.py — summarize a battery run's calls.jsonl. v3 (audited).

Reports, per (seam, model, mode): the ACCURACY (matches the script) and, for ZI, RELIABILITY (within the
script's constraints) with 95% Wilson CIs, against the per-context NULL baseline (chance), so a rate can be
read as above/below chance. Truncated calls (finish='length', no answer — a token-budget artifact) are
counted and EXCLUDED from the failure denominators. Robust to a partial/truncated final line.

Honest labels (from the harness audit):
  * Schelling / Sugarscape list only legal actions, so reliability == format-compliance BY CONSTRUCTION;
    ACCURACY vs its per-context null is the live metric. Only Schelling has a genuine arithmetic tool contrast;
    Sugarscape is the comparison control (no arithmetic offloaded → expect ~0 tool effect).
  * ZI embeds a no-loss constraint, so RELIABILITY vs its null is the live metric; accuracy is degenerate
    (== reliability). ZI is constraint-following, not a tool test.

Usage: python3 experiments/battery/analyze.py <run-dir|calls.jsonl>
"""
import argparse, csv, json, math, os, sys
from collections import defaultdict

def load(path):
    if os.path.isdir(path):
        path = os.path.join(path, "calls.jsonl")
    rows, skipped = [], 0
    for l in open(path):
        l = l.strip()
        if not l:
            continue
        try:
            rows.append(json.loads(l))
        except Exception:
            skipped += 1
    return rows, path, skipped

def wilson(k, n, z=1.96):
    if n == 0:
        return (0.0, 0.0)
    p = k / n; d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    m = (z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))) / d
    return (max(0.0, c - m), min(1.0, c + m))

LIVE = {"schelling": "accuracy", "sugarscape": "accuracy", "zi": "reliability"}

def build_cell(rows):
    """Aggregate raw call records into per (seam, model, mode) cells. Shared by main() and run_battery.py."""
    cell = defaultdict(lambda: {"n": 0, "fmt": 0, "comp": 0, "rel": 0, "acc": 0, "trunc": 0,
                                "err": 0, "cost": 0.0, "na": 0.0, "nr": 0.0})
    for r in rows:
        c = cell[(r["seam"], r["model"], r["mode"])]
        c["n"] += 1
        c["trunc"] += r.get("truncated", 0); c["err"] += 1 if "error" in r else 0
        c["cost"] += r.get("cost", 0.0)
        c["na"] += r.get("null_acc", 0.0); c["nr"] += r.get("null_rel", 0.0)
        c["fmt"] += r.get("format_ok", r.get("legal", 0)); c["comp"] += r.get("compliant", 0)
        c["rel"] += r.get("reliability", 0); c["acc"] += r.get("accuracy", r.get("parity", 0))
    return cell, sorted({k[0] for k in cell}), sorted({k[1] for k in cell})


def cell_table(cell, seams, models):
    """Per (seam, tool, model) row: reliability + accuracy (truncation-excluded), 95% Wilson CIs, per-context
    nulls, truncation/error/n/cost. This is the durable, machine-readable summary the program persists."""
    out = []
    for seam in seams:
        for model in models:
            for mode in ("tool", "notool"):
                c = cell.get((seam, model, mode))
                if not c:
                    continue
                den = c["n"] - c["trunc"]
                acc = c["acc"] / den if den else 0.0
                rel = c["rel"] / den if den else 0.0
                la, ha = wilson(c["acc"], den); lr, hr = wilson(c["rel"], den)
                out.append({"seam": seam, "tool": "with-tool" if mode == "tool" else "no-tool",
                            "model": model.split("/")[-1], "model_slug": model, "live_metric": LIVE.get(seam),
                            "reliability": round(rel, 4), "accuracy": round(acc, 4),
                            "format_ok": round(c["fmt"] / den if den else 0.0, 4),
                            "acc_ci_lo": round(la, 4), "acc_ci_hi": round(ha, 4),
                            "rel_ci_lo": round(lr, 4), "rel_ci_hi": round(hr, 4),
                            "null_acc": round(c["na"] / c["n"], 4), "null_rel": round(c["nr"] / c["n"], 4),
                            "truncations": c["trunc"], "errors": c["err"], "n": c["n"],
                            "cost_usd": round(c["cost"], 5)})
    return out


def write_summary(cell, seams, models, run_dir, csv_path=None):
    """Auto-persist the per-cell summary as CSV + JSON in a RELIABLE location (the run dir, co-located with
    config.json + calls.jsonl), or to a user-chosen `csv_path`. Returns the paths written."""
    table = cell_table(cell, seams, models)
    csv_path = csv_path or os.path.join(run_dir, "summary_by_cell.csv")
    os.makedirs(os.path.dirname(os.path.abspath(csv_path)), exist_ok=True)
    with open(csv_path, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(table[0].keys()) if table else [])
        w.writeheader(); w.writerows(table)
    json_path = os.path.splitext(csv_path)[0] + ".json"
    json.dump(table, open(json_path, "w"), indent=2)
    return csv_path, json_path


def main():
    ap = argparse.ArgumentParser(description="Summarize a battery run; AUTO-WRITES a per-cell CSV + JSON.")
    ap.add_argument("run", help="run directory or calls.jsonl")
    ap.add_argument("--csv", help="output CSV path/name (default: <run_dir>/summary_by_cell.csv)")
    a = ap.parse_args()
    rows, path, skipped = load(a.run)
    if rows and "reliability" not in rows[0]:
        print("NOTE: pre-v2 calls.jsonl (legal/parity). Re-run with the current harness.")
    cell, seams, models = build_cell(rows)

    def rate(c, key):
        # exclude truncation artifacts from the denominator (they are token-budget, not capability)
        den = c["n"] - c["trunc"]
        return (c[key] / den if den else 0.0), den

    print(f"\nRun: {path}   ({len(rows)} calls" + (f", {skipped} malformed lines skipped" if skipped else "") + ")")
    print("live metric per seam:  " + ", ".join(f"{s}={LIVE.get(s,'?')}" for s in seams))
    print("\n=== LIVE metric vs per-context NULL (chance), 95% Wilson CI, by seam × model × mode ===")
    print(f"{'seam':11s} {'model':30s} {'mode':6s} {'metric':6s} {'rate':>5s} {'[95% CI]':>13s} {'null':>5s} {'lift':>6s} {'trunc':>5s}")
    for seam in seams:
        for model in models:
            for mode in ("tool", "notool"):
                c = cell.get((seam, model, mode))
                if not c: continue
                metric = LIVE.get(seam, "accuracy")
                key = "rel" if metric == "reliability" else "acc"
                r, den = rate(c, key)
                lo, hi = wilson(c[key], den)
                null = (c["nr"] if metric == "reliability" else c["na"]) / c["n"] if c["n"] else 0
                print(f"{seam:11s} {model:30s} {mode:6s} {metric[:6]:6s} {r:>5.2f} [{lo:>4.2f},{hi:>4.2f}] "
                      f"{null:>5.2f} {r-null:>+6.2f} {c['trunc']:>5d}")

    print("\n=== TOOL EFFECT on the live metric (tool − no-tool), by seam × model  [* = CIs disjoint] ===")
    for seam in seams:
        metric = LIVE.get(seam, "accuracy"); key = "rel" if metric == "reliability" else "acc"
        for model in models:
            ct, cn = cell.get((seam, model, "tool")), cell.get((seam, model, "notool"))
            if not ct or not cn: continue
            rt, dt = rate(ct, key); rn, dn = rate(cn, key)
            lot, hit = wilson(ct[key], dt); lon, hin = wilson(cn[key], dn)
            disjoint = "*" if (lot > hin or lon > hit) else " "
            print(f"{seam:11s} {model:30s} {metric[:6]:6s} tool={rt:.2f} notool={rn:.2f} Δ={rt-rn:>+5.2f} {disjoint}")

    print("\n=== HEADLINE: mean over models, per seam × mode (live metric vs null) ===")
    for seam in seams:
        metric = LIVE.get(seam, "accuracy"); key = "rel" if metric == "reliability" else "acc"
        for mode in ("tool", "notool"):
            cs = [cell[(seam, m, mode)] for m in models if (seam, m, mode) in cell]
            if not cs: continue
            r = sum(rate(c, key)[0] for c in cs) / len(cs)
            null = sum((c["nr"] if metric == "reliability" else c["na"]) / c["n"] for c in cs) / len(cs)
            print(f"  {seam:11s} {mode:6s} {metric}={r:.2f}  null={null:.2f}  lift={r-null:+.2f}")

    tot_cost = sum(c["cost"] for c in cell.values()); tot_err = sum(c["err"] for c in cell.values())
    tot_tr = sum(c["trunc"] for c in cell.values())
    print(f"\ntotal calls={len(rows)}  errors={tot_err}  truncations={tot_tr}  spend=${tot_cost:.4f}")

    # ---- AUTO-PERSIST the summary to a RELIABLE location (the run dir), or the user's --csv path ----
    run_dir = os.path.dirname(path) if str(path).endswith(".jsonl") else path
    csv_p, json_p = write_summary(cell, seams, models, run_dir, a.csv)
    print(f"SAVED per-cell summary CSV  -> {csv_p}")
    print(f"SAVED per-cell summary JSON -> {json_p}")
    print("note: Schelling/Sugarscape reliability == format-compliance by construction (accuracy is the live "
          "axis); ZI accuracy == reliability (degenerate). Only Schelling carries a genuine arithmetic tool "
          "contrast; Sugarscape = comparison control; ZI = constraint-following.")

if __name__ == "__main__":
    raise SystemExit(main())
