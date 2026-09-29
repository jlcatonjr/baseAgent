"""P5 step 6: Python (models/cda) vs JS (the wasm `cda` host world) side by side on one shared schedule fixture.

For ZI-C and ZIP under the `harness` institution, each side runs `--seeds` seeds for `--periods` periods on
`experiments/harness/fixtures/cda_symmetric_schedule.json`. Per seed: the mean per-period efficiency and the
mean transaction price. Across seeds: mean, standard deviation and a 95% interval (mean +/- t(0.975, n-1) *
sd / sqrt(n)). The JS side is `wasm/experiments/cda-stats.mjs` (the cda world driven by the real Endo.js
actuator in node).

REPORTED, NOT ASSERTED: the Python and JS random generators (random.Random substreams vs mulberry32) and the
activation orders differ, so the two sides agree only in distribution, never draw for draw.

    python3 experiments/harness/wasm_cda_side_by_side.py [--seeds 30] [--periods 10] [--out <json>]
"""
from __future__ import annotations

import argparse
import json
import math
import pathlib
import statistics
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from models.cda.model import CDAMarketModel  # noqa: E402

FIXTURE = ROOT / "experiments/harness/fixtures/cda_symmetric_schedule.json"
DEFAULT_OUT = ROOT / "experiments/harness/evidence/wasm_cda_side_by_side_2026-09-29.json"
STRATEGIES = ("ZI-C", "ZIP")
# t(0.975, df) for the df this script uses by default (n = 30 -> df 29); others fall back to the normal 1.96.
T975 = {29: 2.045229642132703}


def summarize(xs: list[float]) -> dict:
    n = len(xs)
    m = statistics.fmean(xs)
    sd = statistics.stdev(xs) if n > 1 else 0.0
    half = T975.get(n - 1, 1.959963984540054) * sd / math.sqrt(n) if n > 1 else 0.0
    return {"n": n, "mean": round(m, 6), "sd": round(sd, 6), "ci95": [round(m - half, 6), round(m + half, 6)]}


def python_side(fx: dict, strategy: str, seeds: int, periods: int) -> list[dict]:
    out = []
    for seed in range(seeds):
        m = CDAMarketModel((fx["values"], fx["costs"]), institution="harness", strategies=strategy, seed=seed,
                           ceiling=fx["ceiling"], quiescence=fx["quiescence"], max_ticks=fx["max_ticks"])
        recs = m.run(periods)
        prices = [p for r in recs for p in r["prices"]]
        out.append({"seed": seed, "efficiency": statistics.fmean(r["efficiency"] for r in recs),
                    "mean_price": statistics.fmean(prices) if prices else None, "trades": len(prices)})
    return out


def js_side(strategy: str, seeds: int, periods: int) -> dict:
    cmd = ["node", str(ROOT / "wasm/experiments/cda-stats.mjs"), "--fixture", str(FIXTURE),
           "--strategy", strategy, "--seeds", str(seeds), "--periods", str(periods)]
    r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, check=True)
    return json.loads(r.stdout.strip().splitlines()[-1])


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--seeds", type=int, default=30)
    ap.add_argument("--periods", type=int, default=10)
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    a = ap.parse_args()
    fx = json.loads(FIXTURE.read_text())
    rows = []
    for s in STRATEGIES:
        py = python_side(fx, s, a.seeds, a.periods)
        js = js_side(s, a.seeds, a.periods)["per_seed"]
        for metric in ("efficiency", "mean_price"):
            pv = [r[metric] for r in py if r[metric] is not None]
            jv = [r[metric] for r in js if r[metric] is not None]
            rows.append({"strategy": s, "metric": metric, "python": summarize(pv), "js": summarize(jv),
                         "difference_js_minus_python": round(statistics.fmean(jv) - statistics.fmean(pv), 6)})
    commit = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip() or None
    doc = {
        "schema": "baseagent-evidence/v1",
        "what": "P5 step 6: Python models/cda vs the JS wasm `cda` host world, side by side (reported, not asserted)",
        "commit": commit,
        "scope": "cda world, harness institution, strategies ZI-C and ZIP only (not cda-mix, not call)",
        "primary_evidence": "experiments/harness/evidence/wasm_cda_draw_parity_2026-09-29.json (draw-level equality "
                            "with the JS streams injected into Python); this file is the secondary, in-distribution view",
        "fixture": str(FIXTURE.relative_to(ROOT)),
        "institution": "harness", "seeds": list(range(a.seeds)), "periods_per_seed": a.periods,
        "per_seed_statistic": {"efficiency": "mean of the per-period efficiency over the periods",
                               "mean_price": "mean of every transaction price over the periods"},
        "interval": "mean +/- t(0.975, n-1) * sd / sqrt(n) across seeds",
        "python_side": "models.cda.model.CDAMarketModel(institution='harness'); random.Random substreams; RandomActivation",
        "js_side": "wasm/demo/model-hosts.mjs cda world driven by wasm/endojs/guest.mjs makeGuest in node "
                   "(wasm/experiments/cda-stats.mjs); mulberry32 streams; a separate activation-order stream",
        "caveat": "The random generators and activation orders differ, so the sides agree in distribution only. "
                  "Differences are reported, not tested.",
        "rows": rows,
    }
    pathlib.Path(a.out).write_text(json.dumps(doc, indent=1) + "\n")
    for r in rows:
        p, j = r["python"], r["js"]
        print(f"{r['strategy']:5} {r['metric']:10}  python {p['mean']:.4f} [{p['ci95'][0]:.4f}, {p['ci95'][1]:.4f}]"
              f"   js {j['mean']:.4f} [{j['ci95'][0]:.4f}, {j['ci95'][1]:.4f}]")
    print(f"-> {a.out}")


if __name__ == "__main__":
    main()
