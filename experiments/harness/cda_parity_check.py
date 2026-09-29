"""Parity check: `models.cda` (`institution="kevin_cda"`) against Kevin Vallier's Experiment 1 simulation (P4 §5).

Kevin's `ac_sim.py` imports `models.zi_traders` from its nested `experiment1/baseAgent` checkout, hashes the harness
files and asks git for that checkout's HEAD at import time, and shares the package name `models` with this
repository. So the two sides never share a process:

1. **Setup.** In a scratch directory outside any git repository: `git archive <rev> Projects/AgenticCapital/
   experiment1` (Kevin's code, config and results, read-only), and `git archive 7cc1600 baseagent augment models`
   extracted as `experiment1/baseAgent` — a non-git copy of the pinned harness, so Kevin's `_harness_head()`
   returns None (fixture mode). The setup asserts fixture mode (`CODE_ID['harness_head'] is None`) and checks for
   drift in the pinned harness files that `models/cda` actually imports (`DRIFT_CHECKED`: `models/zi_traders.py`
   and `baseagent/{agent,capability,model,scheduler}.py`, established from the import graph of `models.cda` under
   every institution). The `augment/*` files among Kevin's nine pins are not imported by `models/cda`, so they are
   not drift-checked: P2 changes `augment/manager.py` on purpose, and Kevin's side always runs the 7cc1600 copy.
2. **Kevin's side.** A subprocess run in the scratch directory constructs `Run(world, arm, Q, seed)` for every
   cell and seed and writes its quote lifecycle, trades, scheduler orders, per-period efficiency and final wealth
   to JSON.
3. **Our side.** Another subprocess, from this repository, builds `CDAMarketModel(institution="kevin_cda")` with
   the same world, arm, capacity and seed and writes the same fields.
4. **Compare.** Draw-level parity: identical quotes (qid, period, trader, side, price, status, execution price),
   trades, scheduler orders, per-period efficiency and wealth, run by run. For any arm that is not identical the
   statistical fallback compares our mean efficiency over the evaluation seeds with Kevin's `controls_v8.json`
   cell (`world|arm|Q`, mean and descriptive 95% half-width), for uncapped and capped (Q=5) cells. Kevin's own
   per-run checks (`violations`) must total zero, or the check fails.

What parity shows, and what it does not. Identity means our port is faithful to Kevin's code, draw for draw; it is
evidence about the port, not about the correctness of Kevin's strategies or their fidelity to the published ones.
The arms are not equally informative: ZIP, ZIP-posted, ZIP-tuned and GD are **informative** (their learning is
re-implemented here, event-driven through `ShoutFeed`, with random draws interleaved with quotes), while ZI-C, ZI-U
and TAKE are **weak** (they mostly exercise the shared harness `Market`, scheduler and RNG code). Only
`institution="kevin_cda"` is compared; the `harness` institution is covered by the golden test against
`ZIMarketModel` and the `call` institution by rule tests against a brute-force reference, not by this check.

Usage:
    python experiments/harness/cda_parity_check.py [--seeds N] [--first SEED] [--scratch DIR] [--stat-seeds N]
                                                  [--arms ZI-C,ZIP] [--worlds symmetric] [--out report.json]

Exit status 0 when every arm reached draw-level parity (or, for an arm that did not, the statistical check
passed) and Kevin's violations total zero, 1 otherwise. Kevin's files are only read.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import pathlib
import statistics as st
import subprocess
import sys
import tarfile
import tempfile

REPO = pathlib.Path(__file__).resolve().parents[2]
EXP1 = "Projects/AgenticCapital/experiment1"
HARNESS_REV = "7cc1600"
HARNESS_DIRS = ("baseagent", "augment", "models")
KEVIN_COMMIT = "84042e9"
# Of Kevin's nine pinned harness files, the ones models/cda imports (drift between these and 7cc1600 would make the
# comparison meaningless). augment/* is not imported by models/cda.
DRIFT_CHECKED = ("models/zi_traders.py", "baseagent/agent.py", "baseagent/capability.py", "baseagent/model.py",
                 "baseagent/scheduler.py")
ARMS = ("ZI-C", "ZI-U", "TAKE", "ZIP", "ZIP-posted", "ZIP-tuned", "GD")
INFORMATIVE_ARMS = ("ZIP", "ZIP-posted", "ZIP-tuned", "GD")
WEAK_ARMS = ("ZI-C", "ZI-U", "TAKE")
SCOPE_NOTE = ("Parity shows faithfulness of models/cda (institution kevin_cda) to Kevin's code, not correctness of "
              "the strategies. Informative arms: ZIP, ZIP-posted, ZIP-tuned, GD (re-implemented learning, interleaved "
              "draws). Weak arms: ZI-C, ZI-U, TAKE (mostly shared harness/scheduler code). The harness and call "
              "institutions are not covered by this check.")
WORLDS = ("symmetric", "steep", "lopsided")
FLOAT_TOL = 1e-9

# ---------------------------------------------------------------------------------------------
# Kevin's side (runs inside the scratch copy; its own interpreter process)
# ---------------------------------------------------------------------------------------------
KEVIN_RUNNER = r'''
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "sim"))
import ac_sim as S
job = json.load(open(sys.argv[1]))
out = {"harness_head": S.CODE_ID["harness_head"], "harness_files": S.CODE_ID["harness_files"], "runs": []}
for (world, arm, Q, seed) in job["cells"]:
    r = S.Run(world, arm, Q, seed, record=True, fixture=True)
    res = r.run()
    out["runs"].append(dict(
        world=world, arm=arm, Q=Q, seed=seed,
        quotes=[[q["qid"], q["period"], q["aid"], q["side"], q["price"], q["status"], q["exec_price"]] for q in r.quotes],
        trades=[[t["period"], t["standing_qid"], t["crossing_qid"], t["buyer"], t["seller"], t["price"]] for t in r.trades],
        orders=[[e["p"], e["t"], e["order"]] for e in res["events"] if e["k"] == "turn"],
        eff=[p["eff"] for p in res["periods"]], stops=[p["stop"] for p in res["periods"]],
        wealth=res["wealth"], violations=res["violations"]))
json.dump(out, open(sys.argv[2], "w"))
'''

# ---------------------------------------------------------------------------------------------
# Our side (runs from this repository; its own interpreter process)
# ---------------------------------------------------------------------------------------------
OURS_RUNNER = r'''
import json, sys
sys.path.insert(0, sys.argv[3])
from models.cda.model import CDAMarketModel
cfg = json.load(open(sys.argv[4]))
job = json.load(open(sys.argv[1]))
ZIP_ARMS = {"ZIP": ("zip_published", "latent"), "ZIP-posted": ("zip_published", "posted"),
            "ZIP-tuned": ("zip_tuned", "latent")}
out = {"runs": []}
for (world, arm, Q, seed) in job["cells"]:
    w = cfg["worlds"][world]
    strat, params = arm, None
    if arm in ZIP_ARMS:
        key, learning = ZIP_ARMS[arm]
        strat, params = "ZIP", {"ZIP": {"params": cfg["informed_controls"][key]["params"], "learning": learning}}
    m = CDAMarketModel((w["values"], w["costs"]), institution="kevin_cda", strategies=strat, strategy_params=params,
                       seed=seed, c_min=w["c_min"], v_max=w["v_max"], grid_low=cfg["price_grid"]["low"],
                       grid_step=cfg["price_grid"]["step"], turns=cfg["quote_turns_per_period"],
                       quiescence=cfg["quiescence_ticks"], Q=Q, initial_wealth=cfg["initial_wealth"])
    recs = m.run(cfg["periods_per_run"])
    mk = m.market
    run = dict(world=world, arm=arm, Q=Q, seed=seed, eff=[r["efficiency"] for r in recs],
               stops=[r["stop"] for r in recs], wealth=[m.wealth[a] for a in sorted(m.wealth)])
    if not job.get("lite"):
        run.update(
            quotes=[[q["qid"], q["period"], q["aid"], q["side"], q["price"], q["status"], q["exec_price"]] for q in mk.quotes],
            trades=[[t["period"], t["standing_qid"], t["crossing_qid"], t["buyer"], t["seller"], t["price"]] for t in mk.trades],
            orders=[[p, t, o] for (p, t, o) in m.turn_orders])
    out["runs"].append(run)
json.dump(out, open(sys.argv[2], "w"))
'''


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _archive_extract(rev: str, paths, dest: pathlib.Path, strip: str = "") -> None:
    blob = subprocess.run(["git", "-C", str(REPO), "archive", "--format=tar", rev, *paths],
                          check=True, capture_output=True).stdout
    with tarfile.open(fileobj=io.BytesIO(blob)) as tar:
        for m in tar.getmembers():
            if strip:
                if not m.name.startswith(strip):
                    continue
                m.name = m.name[len(strip):].lstrip("/")
                if not m.name:
                    continue
            tar.extract(m, dest, filter="data")


def setup_scratch(scratch: pathlib.Path, rev: str = "HEAD") -> pathlib.Path:
    """Build `scratch/experiment1` (Kevin's code at `rev`) with `experiment1/baseAgent` = harness at 7cc1600."""
    probe = subprocess.run(["git", "-C", str(scratch), "rev-parse", "--show-toplevel"], capture_output=True)
    if probe.returncode == 0:
        raise SystemExit(f"scratch directory {scratch} is inside a git repository; Kevin's pin check would not be "
                         "in fixture mode. Choose a directory outside any repository.")
    exp = scratch / "experiment1"
    if not (exp / "sim" / "ac_sim.py").exists():
        exp.mkdir(parents=True, exist_ok=True)
        _archive_extract(rev, [EXP1], exp, strip=EXP1)
    ba = exp / "baseAgent"
    if not (ba / "models" / "zi_traders.py").exists():
        ba.mkdir(parents=True, exist_ok=True)
        _archive_extract(HARNESS_REV, list(HARNESS_DIRS), ba)
    (exp / "_parity_kevin_runner.py").write_text(KEVIN_RUNNER)
    # The harness files models/cda imports must be byte-identical to the ones Kevin's side runs.
    for f in DRIFT_CHECKED:
        if _sha((ba / f).read_bytes()) != _sha((REPO / f).read_bytes()):
            raise SystemExit(f"harness drift: {f} at {HARNESS_REV} differs from this repository's copy")
    return exp


def _run_side(cmd, cwd, job_cells, workdir: pathlib.Path, tag: str, lite: bool = False) -> dict:
    job = workdir / f"{tag}_job.json"
    out = workdir / f"{tag}_out.json"
    job.write_text(json.dumps({"cells": job_cells, "lite": lite}))
    env = dict(os.environ, PYTHONHASHSEED="0")
    subprocess.run([*cmd[:2], str(job), str(out), *cmd[2:]], cwd=cwd, check=True, env=env)
    return json.loads(out.read_text())


def _cells(worlds, arms, Qs, seeds):
    return [[w, a, q, s] for a in arms for w in worlds for q in Qs for s in seeds]


def compare(kevin: dict, ours: dict) -> dict:
    """Per arm: runs compared, runs identical, and the first difference seen."""
    res: dict = {}
    if len(kevin["runs"]) != len(ours["runs"]):
        raise RuntimeError(f"run counts differ: Kevin {len(kevin['runs'])}, ours {len(ours['runs'])}")
    for k, o in zip(kevin["runs"], ours["runs"]):
        kc, oc = (k["world"], k["arm"], k["Q"], k["seed"]), (o["world"], o["arm"], o["Q"], o["seed"])
        if kc != oc:
            raise RuntimeError(f"cell order differs: {kc} vs {oc}")
        r = res.setdefault(k["arm"], {"class": "informative" if k["arm"] in INFORMATIVE_ARMS else "weak",
                                      "runs": 0, "identical": 0, "first_diff": None, "violations": 0})
        r["runs"] += 1
        r["violations"] += sum(k.get("violations", {}).values())
        diff = [f for f in ("orders", "quotes", "trades", "eff", "stops", "wealth") if k[f] != o[f]]
        if not diff:
            r["identical"] += 1
        elif r["first_diff"] is None:
            r["first_diff"] = {"cell": [k["world"], k["arm"], k["Q"], k["seed"]], "fields": diff}
    return res


def statistical(controls: dict, ours: dict) -> dict:
    """Our mean run efficiency per cell against Kevin's controls_v8 cell (mean +/- desc_ci95)."""
    by: dict = {}
    for o in ours["runs"]:
        by.setdefault((o["world"], o["arm"], o["Q"]), []).append(sum(o["eff"]) / len(o["eff"]))
    out = {}
    for (w, a, q), effs in sorted(by.items(), key=lambda x: str(x[0])):
        cell = controls["cells"].get(f"{w}|{a}|Q{'none' if q is None else q}")
        mean = sum(effs) / len(effs)
        if cell is None:
            out[f"{w}|{a}|{q}"] = {"ours": mean, "kevin": None, "within": None}
            continue
        e = cell["summary"]["eff"]
        # Two independent means: compare against the combined half-width (Kevin's CI and ours, same seed count).
        ours_hw = 1.96 * st.stdev(effs) / len(effs) ** 0.5 if len(effs) > 1 else 0.0
        # FLOAT_TOL absorbs summation-order rounding when a cell has zero spread (e.g. ZI-U in some worlds).
        hw = (e["desc_ci95"] ** 2 + ours_hw ** 2) ** 0.5 + FLOAT_TOL
        out[f"{w}|{a}|{q}"] = {"ours": mean, "kevin": e["mean"], "abs_diff": abs(mean - e["mean"]),
                               "kevin_ci95": e["desc_ci95"], "n_ours": len(effs), "n_kevin": e["n"],
                               "within": abs(mean - e["mean"]) <= hw}
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--seeds", type=int, default=20, help="seeds per cell for draw-level parity")
    ap.add_argument("--first", type=int, default=100001, help="first seed (Kevin's evaluation block)")
    ap.add_argument("--stat-seeds", type=int, default=0,
                    help="seeds per cell for the statistical check (0 = only for arms without draw-level parity, "
                         "using 200 seeds)")
    ap.add_argument("--arms", default=",".join(ARMS))
    ap.add_argument("--worlds", default=",".join(WORLDS))
    ap.add_argument("--scratch", default=None, help="scratch directory outside any git repository")
    ap.add_argument("--out", default=None, help="write the JSON report here")
    args = ap.parse_args(argv)

    scratch = pathlib.Path(args.scratch or tempfile.mkdtemp(prefix="cda_parity_"))
    scratch.mkdir(parents=True, exist_ok=True)
    exp = setup_scratch(scratch)
    cfg_path = exp / "config" / "experiment1_v8.json"
    cfg = json.loads(cfg_path.read_text())
    arms = [a for a in args.arms.split(",") if a]
    worlds = [w for w in args.worlds.split(",") if w]
    Qs = [None, cfg["capacity_Q"]]
    seeds = list(range(args.first, args.first + args.seeds))
    cells = _cells(worlds, arms, Qs, seeds)

    kevin = _run_side([sys.executable, str(exp / "_parity_kevin_runner.py")], exp, cells, scratch, "kevin")
    fixture = kevin["harness_head"] is None
    ours_runner = scratch / "_parity_ours_runner.py"
    ours_runner.write_text(OURS_RUNNER)
    ours = _run_side([sys.executable, str(ours_runner), str(REPO), str(cfg_path)], REPO, cells, scratch, "ours")
    draw = compare(kevin, ours)

    need_stat = [a for a, r in draw.items() if r["identical"] != r["runs"]]
    stat = None
    if args.stat_seeds or need_stat:
        n = args.stat_seeds or 200
        s_arms = arms if args.stat_seeds else need_stat
        s_cells = _cells(worlds, s_arms, Qs, range(args.first, args.first + n))
        ours_s = _run_side([sys.executable, str(ours_runner), str(REPO), str(cfg_path)],
                           REPO, s_cells, scratch, "ours_stat", lite=True)
        controls = json.loads((exp / "results" / "controls_v8.json").read_text())
        stat = statistical(controls, ours_s)

    kevin_sim = exp / "sim" / "ac_sim.py"
    violations = sum(r["violations"] for r in draw.values())
    report = {"scope": SCOPE_NOTE, "kevin_commit": KEVIN_COMMIT, "kevin_ac_sim_sha256": _sha(kevin_sim.read_bytes()),
              "harness_rev": HARNESS_REV, "drift_checked": list(DRIFT_CHECKED), "kevin_fixture_mode": fixture,
              "institution": "kevin_cda", "seeds": [seeds[0], seeds[-1]], "seeds_per_cell": len(seeds),
              "worlds": worlds, "Q": Qs,
              "arm_classes": {"informative": list(INFORMATIVE_ARMS), "weak": list(WEAK_ARMS)},
              "kevin_violations_total": violations, "draw_level": draw, "statistical": stat}
    ok = fixture and violations == 0
    for a, r in draw.items():
        parity = r["identical"] == r["runs"]
        if not parity:
            cells_a = {k: v for k, v in (stat or {}).items() if k.split("|")[1] == a}
            parity = bool(cells_a) and all(v["within"] for v in cells_a.values())
        ok = ok and parity
        print(f"{a:11s} [{r['class']:11s}] draw-level identical {r['identical']:4d}/{r['runs']:<4d}"
              f"  kevin violations {r['violations']}  first diff {r['first_diff']}")
    if stat:
        for k, v in stat.items():
            print(f"  stat {k:28s} ours {v['ours']:.6f}  kevin {v['kevin']}  |diff| {v.get('abs_diff')}"
                  f"  within {v['within']}")
    print(f"Kevin fixture mode (harness HEAD None): {fixture}   Kevin violations total: {violations}")
    print(SCOPE_NOTE)
    print("PARITY", "PASS" if ok else "FAIL")
    if args.out:
        pathlib.Path(args.out).write_text(json.dumps(report, indent=1))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
