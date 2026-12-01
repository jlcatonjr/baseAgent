#!/usr/bin/env python3
"""D5 coverage study: do the within-period-speed intervals and bands hold their stated level in markets like
Experiment 1's, at the run counts D5 uses? (D5-PLAN.md section 5; agenticStats D1 revision 31, section 5, item 3.)

Synthetic only. The data-generating process is Experiment 1's own rule-trader simulator (sim/ac_sim02.run_one, under
config/experiment1_v16.json, framework = this checkout); no model is called and no Experiment 1 record is read. The
grid below is final once this file is committed, and it is committed before the study is run (D5-PLAN section 5).

Every statistic is agenticStats' (commit 0a251523, which adds the betting confidence interval on
feat/wps-zero-se-exact; PIN below. Run 1 used 53e11aaf, run 2 22be66b0 and run 3 13a63b9f; their results are kept as
d5-coverage.run1-53e11aaf.*, d5-coverage.run2-22be66b0.* and d5-coverage.run3-13a63b9f.*), imported from a source tree
whose files must match the SHA-256 values pinned here (AS_FILES); nothing here estimates anything itself. The scoring
helpers (rate, flag, chance_of_flag, the by-turn hazard scoring) follow agenticStats' validation/coverage/wps_coverage.py at
the same commit, as D3 pass 2 asked.

Lifecycle: RETAINED FOR PROVENANCE (its SHA-256 is in d5-coverage.provenance.json; never sweep it). Created 2026-11-30.

Designs (D5-PLAN section 5):
  * single settings: ZI-C and GD in each world (symmetric, steep, lopsided) and ZI-U in the symmetric world (7), plus
    ZI-C with a trade cap Q = 5 in the symmetric world (partway stops in the hazard; not used by the analysis);
  * comparisons: ZI-C (at a model's run count) against GD (at 1,000) in each world the constrained cells use, and ZI-U
    against ZI-U (disjoint draws, a null comparison) for LS-U.
  * mixtures (run 2, before any data was read): a population in which a run is a ZI-C run with probability q and a
    ZI-U run otherwise (symmetric world), for q in MIX_Q, at every model run count and 1,000, and each against ZI-U at
    1,000 (disjoint draws). ZI-U's paths are constant from about turn 10, so late turns are constant or nearly
    constant (at most two runs differing) as often as n * q makes them: 0.12 to 50 expected ZI-C runs. One shape of
    near-constancy only (D5-PLAN section 5 lists what it does not cover). They test R1,
    R2 and R5 and the difference band, not the hazard. The true values are the mixture of the two pools' means;
  * T = 20 turns, 15 buyers and 15 sellers, P = 5 periods, grid step 5, no cap except the capped design; the stopping
    rules are the configuration's (turn limit and 8 quiet turns; the cap in the capped design).
Truth: each design's pool of POOL_N runs on seeds SEED_FIRST .. SEED_FIRST + POOL_N - 1 (outside every seed block the
experiment uses); the true value of each estimand is its mean over the whole pool, and the hazard target of a bin is
the pool's events over its traders at risk, summed over the bin's turns (conditional on not stopping during the turn
where a stop can fall partway, as D3 defines it).
Replicates: REPS per design and run count; each draws n runs without replacement from the pool (both settings of a
null comparison come from one draw of n_a + n_b runs, split). B = 2000, beta = gamma = 0.05; each replicate's
bootstrap seed is its index r and each setting's key names the design, run count and statistic.
Run counts: the confirmatory run counts of the five models' approved plans (MODEL_RUNS; checked against the plans and
against the result files at run time, and the study stops on any difference), and 1,000 for a control setting.
Scoring (D1 revision 31, section 5, item 3): per interval, with intervals not reported counted as misses; Monte Carlo
SE sqrt(c (1 - c) / n); a flag when coverage + 2 SE < nominal; every flag counts, reported beside the number expected
by chance at nominal (exact binomial per cell, summed); hazard coverage by turn and by side, each turn scoring the
interval of the bin that contains it, and only at turns where the pool has a trader at risk (where it has none, as after
every period has stopped, there is no hazard to cover; such turns are left blank); a band covers only if it
contains the whole true path (closed, exact containment); widths in every design. The bounded-mean (Bernoulli-KL)
bound of R1 and R2 is scored as a two-sided interval at beta/2 per side on the rescaled range (L from the menus).
Bounds (D2 section 5, "Constant values"): every bootstrap call passes the variable's range from the menus, never from
the sample: [L, 1] for A and the level path, [(T - 1) L / T, (T - 1) / T] for D, and for a comparison the hull of the
two settings' ranges. Regimes: each pointwise cell is also split by the turn's regime in each replicate (constant;
exact, meaning not constant but fewer than 10 runs off the median, where the exact interval is reported; other; in a
difference, constant and exact mean both settings, and "one exact" is added), descriptively; regimes set and clear
no flag. Run 3 also records, for R1, R2 and their differences, the share of replicates whose reported interval is
exact (in a difference, both settings exact) and the coverage of the bootstrap interval shown beside it, and for each
band the mean number of exact turns. These are descriptive and set no flag. Run 4 adds agenticStats' betting
confidence interval (betting_ci, Waudby-Smith and Ramdas 2024) beside every bootstrap statistic except the hazard, as
scored rows of its own: "R1 betting", "R2 betting", "R5 betting pointwise intervals", "R5 betting band", "difference
in A betting", "difference in D betting", "difference path betting pointwise intervals" and "difference betting band".
They use the same replicate draws, seeds and keys as the bootstrap rows, which are computed exactly as in run 3. An
empty betting interval counts as reported and missed, and the share empty and uninformative is recorded per row.

Usage (from the repository root, under the Experiment 1 Python 3.11 environment, which has numpy and scipy):
    EXP1_CONFIG=experiment1_v16.json EXP1_FRAMEWORK=checkout .venv-exp1/bin/python -I \\
        Projects/AgenticCapital/experiment1/exploratory/within-period-speed/coverage/d5_coverage.py \\
        --agenticstats ~/exp1-d5-coverage/agenticstats-0a251523/src --agenticstats-archive ~/exp1-d5-coverage/as-0a251523.tgz \\
        --pool-dir ~/exp1-d5-coverage/pools-run4 [--workers 12]
    --quick: a smoke run (small pools, 20 replicates, two run counts); prints a summary and writes nothing here.
Outputs (next to this file): d5-coverage.json, d5-coverage.md, d5-coverage.provenance.json. Pools go to --pool-dir,
outside every git working tree; their SHA-256 values are in the provenance file.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import multiprocessing as mp
import os
import platform
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[5]
EXP1 = REPO / "Projects" / "AgenticCapital" / "experiment1"
CONFIG = "experiment1_v16.json"
CONFIGS_SAME_RULES = ("experiment1_v16.json", "experiment1_v19.json", "experiment1_v20.json", "experiment1_v22.json")
PIN = "0a251523d607eb7674d4199e293110bfdb055c28"
AS_FILES = {   # SHA-256 of agenticStats' files at PIN (fetched from PIN on 2026-11-30; equal to agenticStats' list)
    "agenticstats/__init__.py": "ddefd432d39f43970450f314cb5c8acc4f3b93e1ae8afe9de22bde2a8794d1ed",
    "agenticstats/inference/__init__.py": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
    "agenticstats/inference/cluster_bootstrap.py": "3af6cf980909d98ac954462310c96fdf7ef7430e8d2770f0a6ebbfba6ddaed84",
    "agenticstats/inference/betting_ci.py": "57ef95b4bfb259e6ee2b580b0c790a4aca65bf018cc5e65f87df4d2941a3c754",
    "agenticstats/inference/bounded_mean.py": "a2a9e07735a72d2311df9cb3a4ac56370c85e35dbf293b9d84927ad123a1d5a8",
    "agenticstats/markets/__init__.py": "c7457aa90a53535e924981256dc4cf7a1ff1907cc65ea08151215cd30cbcbd16",
    "agenticstats/markets/double_auction.py": "ca22ad78934fba8c49b7827e74b39f835e08b819ee032e16a5626f4fc6d00f9a",
    "agenticstats/survival/__init__.py": "0adc3f7dad986d96d351f1b6736a9a1eb6bac3965c757e7ba1ed78990bab7d75",
    "agenticstats/survival/discrete_hazard.py": "48fd0eb088be4cc7d3bfc1fb94e76068510f8f8de650575f459f2435aaa6f8fd",
}
BETA = GAMMA = 0.05
B = 2000
REPS = 1000
SEED = 20261130                     # the replicate draws' seed (with each cell's key)
SEED_FIRST, POOL_N = 800001, 50000  # pool seeds 800001 .. 850000
CONTROL_RUNS = 1000
T, P, NB, NS = 20, 5, 15, 15
THRESHOLDS = (0.5, 0.8, 0.9, 0.95)

DESIGNS = {   # name: (world, arm, Q)
    "ZI-C/symmetric": ("symmetric", "ZI-C", None),
    "ZI-C/steep": ("steep", "ZI-C", None),
    "ZI-C/lopsided": ("lopsided", "ZI-C", None),
    "GD/symmetric": ("symmetric", "GD", None),
    "GD/steep": ("steep", "GD", None),
    "GD/lopsided": ("lopsided", "GD", None),
    "ZI-U/symmetric": ("symmetric", "ZI-U", None),
    "ZI-C-Q5/symmetric": ("symmetric", "ZI-C", 5),
}
LATE = (10, 20)   # turns 10 to 20: the late turns of the matching rule (D5-PLAN section 5)
MIX_Q = (0.002, 0.005, 0.01, 0.02, 0.05)   # share of ZI-C runs in a mixture design (run 2)
MIX = {f"MIX-{q}/symmetric": ("ZI-U/symmetric", "ZI-C/symmetric", q) for q in MIX_Q}   # name: (base, other, q)
CELL_WORLD = {"LS-B": "symmetric", "LT-B": "steep", "LL-B": "lopsided", "LS-A": "symmetric", "LS-U": "symmetric"}
MODEL_PLAN = {   # model folder under results/t51: (plan file, configuration of its comparator block)
    "gpt-4o-mini": ("plan_c1.json", "v16"),
    "jev-1.13": ("plan_c1.json", "v16"),
    "gemini-3.1-flash-lite": ("plan_c3.json", "v20"),
    "gemma-4-31b-it-deepinfra": ("plan_c1.json", "v19"),
    "gpt-6-luna": ("plan_c2.json", "v22"),
}
MODEL_RUNS = {   # confirmatory runs per core cell in each model's approved plan (planned = realised for all five)
    "gpt-4o-mini": {"LS-B": 160, "LT-B": 70, "LL-B": 60, "LS-A": 160, "LS-U": 60},
    "jev-1.13": {"LS-B": 160, "LT-B": 240, "LL-B": 60, "LS-A": 160, "LS-U": 240},
    "gemini-3.1-flash-lite": {"LS-B": 70, "LT-B": 200, "LL-B": 60, "LS-A": 70, "LS-U": 141},
    "gemma-4-31b-it-deepinfra": {"LS-B": 100, "LT-B": 90, "LL-B": 60, "LS-A": 100, "LS-U": 62},
    "gpt-6-luna": {"LS-B": 160, "LT-B": 240, "LL-B": 60, "LS-A": 140, "LS-U": 60},
}


def grid(realised=None):
    """(singles, pairs). singles: {design: sorted run counts}; pairs: sorted (design_a, n_a, design_b, n_b). Each
    model cell contributes its planned count (MODEL_RUNS) and, where it differs, its realised count (D5-PLAN section 5:
    "both are run")."""
    singles = {d: {CONTROL_RUNS} for d in DESIGNS}
    pairs = set()
    counts = [(cell, n) for runs in MODEL_RUNS.values() for cell, n in runs.items()]
    counts += [(cell, n) for runs in (realised or {}).values() for cell, n in runs.items()]
    for cell, n in counts:
        w = CELL_WORLD[cell]
        if cell == "LS-U":
            singles["ZI-U/symmetric"].add(n)
            pairs.add(("ZI-U/symmetric", n, "ZI-U/symmetric", CONTROL_RUNS))
        else:
            singles[f"ZI-C/{w}"].add(n)
            singles[f"GD/{w}"].add(n)
            pairs.add((f"ZI-C/{w}", n, f"GD/{w}", CONTROL_RUNS))
            if w == "symmetric":
                singles["ZI-C-Q5/symmetric"].add(n)
    model_ns = {n for _, n in counts} | {CONTROL_RUNS}
    for m in MIX:
        singles[m] = set(model_ns)
        pairs |= {(m, n, MIX[m][0], CONTROL_RUNS) for n in model_ns}
    return {d: sorted(v) for d, v in singles.items()}, sorted(pairs)


# ----------------------------------------------------------------------------------------------------------------------
# Imports, pinned
# ----------------------------------------------------------------------------------------------------------------------

def sha_file(p) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def load_agenticstats(src: str):
    src = Path(src).resolve()
    for rel, want in AS_FILES.items():
        f = src / rel
        if not f.is_file() or f.is_symlink() or sha_file(f) != want:
            sys.exit(f"d5_coverage: {f} is not agenticStats {PIN[:8]}'s file; nothing was run")
    if str(src) not in sys.path:
        sys.path.insert(0, str(src))
    from agenticstats.inference import bounded_mean as bm, cluster_bootstrap as cb
    from agenticstats.markets import double_auction as da
    from agenticstats.survival import discrete_hazard as dh
    for m in (bm, cb, da, dh):
        if not Path(m.__file__).resolve().is_relative_to(src):
            sys.exit(f"d5_coverage: {m.__name__} was imported from {m.__file__}, not {src}")
    return bm, cb, da, dh


def load_betting(src: str):
    """agenticStats' betting_ci, after load_agenticstats has checked every pinned file (betting_ci.py included)."""
    load_agenticstats(src)
    src = Path(src).resolve()
    from agenticstats.inference import betting_ci as bet
    if not Path(bet.__file__).resolve().is_relative_to(src):
        sys.exit(f"d5_coverage: {bet.__name__} was imported from {bet.__file__}, not {src}")
    return bet


def load_sim():
    if os.environ.get("EXP1_CONFIG") != CONFIG or os.environ.get("EXP1_FRAMEWORK") != "checkout":
        sys.exit(f"d5_coverage: set EXP1_CONFIG={CONFIG} and EXP1_FRAMEWORK=checkout")
    sys.path.insert(0, str(EXP1 / "sim"))
    sys.path.insert(0, str(REPO))
    import ac_sim02 as S
    from baseagent.analytics import speed
    return S, speed


def check_configs():
    """The four comparator configurations share the rule-trader market this study simulates (v16)."""
    keys = ("worlds", "price_grid", "quote_turns_per_period", "quiescence_ticks", "periods_per_run", "arms",
            "control_arms", "formal_Q_uncapped", "capacity_rule", "settlement", "zi_runs_per_cell")
    ref = None
    for name in CONFIGS_SAME_RULES:
        c = json.loads((EXP1 / "config" / name).read_text())
        sub = {k: c.get(k) for k in keys}
        sub["arms"] = {a: v for a, v in (sub["arms"] or {}).items() if v.get("policy") != "llm"}
        if ref is None:
            ref = sub
        elif sub != ref:
            sys.exit(f"d5_coverage: {name} differs from {CONFIGS_SAME_RULES[0]} in the rule-trader market")
    if ref["quote_turns_per_period"] != T or ref["periods_per_run"] != P or ref["price_grid"]["step"] != 5:
        sys.exit("d5_coverage: the configuration's T, P or grid step is not the design's")


def check_run_counts():
    """MODEL_RUNS must equal each approved plan's confirmatory n per cell (else stop). Returns the realised counts (the
    number of result files: names only, no outcome is read), which grid() adds where they differ from the plan."""
    realised = {}
    for model, (plan, _) in MODEL_PLAN.items():
        folder = EXP1 / "results" / "t51" / model
        cells = json.loads((folder / plan).read_text())["cells"]
        realised[model] = {}
        for cell, n in MODEL_RUNS[model].items():
            if cells[cell]["n"] != n:
                sys.exit(f"d5_coverage: {model} {cell}: the plan says {cells[cell]['n']}, the grid {n}")
            realised[model][cell] = len([f for f in os.listdir(folder)
                                         if f.startswith(f"{cell}_confirmatory_") and f.endswith(".result.json")])
    return realised


# ----------------------------------------------------------------------------------------------------------------------
# Pools (phase 1): every run of a design, reduced to what the statistics need
# ----------------------------------------------------------------------------------------------------------------------

_W = {}


def _init_pool_worker(as_src):
    _W["S"], _W["speed"] = load_sim()
    _W["bm"], _W["cb"], _W["da"], _W["dh"] = load_agenticstats(as_src)


def menus(S, world, unconstrained):
    """Each buyer's and seller's menu, from the model's own rule (cda menu_for), in trader order."""
    w = S.CFG["worlds"][world]
    r = S.Run(world, "ZI-U" if unconstrained else "ZI-C", None, SEED_FIRST, record=False)
    ag = sorted(r.model.agents, key=lambda a: a.aid)
    if [a.valuation for a in ag] != list(w["values"]) + list(w["costs"]):
        raise RuntimeError("trader order differs from the world's values and costs")
    bm_ = [r.model.menu_for(a.role, a.valuation, unconstrained) for a in ag[:len(w["values"])]]
    sm_ = [r.model.menu_for(a.role, a.valuation, unconstrained) for a in ag[len(w["values"]):]]
    return bm_, sm_


def _pool_chunk(args):
    design, seeds = args
    S, speed, da, dh = _W["S"], _W["speed"], _W["da"], _W["dh"]
    world, arm, Q = DESIGNS[design]
    w = S.CFG["worlds"][world]
    values, costs = list(w["values"]), list(w["costs"])
    unc = S.resolve_arm(arm)["unconstrained"]
    bmn, smn = menus(S, world, unc)
    ms = da.menu_summary(values, costs, bmn, smn)
    n = len(seeds)
    out = {"A": np.empty(n), "D": np.empty(n), "path": np.empty((n, T)), "bt": np.zeros((n, P, NB), np.int16),
           "st": np.zeros((n, P, NS), np.int16), "Tp": np.zeros((n, P), np.int16), "partway": np.zeros((n, P), bool),
           "nonmono": np.zeros(n, np.int16), "quiet": np.zeros(n, np.int16), "capacity": np.zeros(n, np.int16),
           "kappa_never_09": np.zeros(n, np.int16)}
    for i, seed in enumerate(seeds):
        res = S.run_one(world, arm, Q, int(seed), record=True)
        periods = speed.paths_from_events(res["events"], values, costs, T)
        if len(periods) != P:
            raise RuntimeError(f"{design} seed {seed}: {len(periods)} periods")
        Ap, Dp, E = [], [], []
        for j, p in enumerate(periods):
            if not speed.trades_match_gains(p, values, costs):
                raise RuntimeError(f"{design} seed {seed} period {j + 1}: trades do not reproduce the gains")
            turns = [tr[0] for tr in p["trades"]]
            gains = [values[tr[1]] - costs[tr[2] - NB] for tr in p["trades"]]
            G = da.cumulative_gains(turns, gains, T, p["stop_turn"])
            if [int(g) for g in G] != p["gains"] or any(g.denominator != 1 for g in G):
                raise RuntimeError(f"{design} seed {seed} period {j + 1}: D3's path differs from the recorded one")
            pm = da.period_measures(G, ms.M, THRESHOLDS, M_star=ms.M_star)
            Ap.append(pm.A); Dp.append(pm.D); E.append(da.level_path(G, ms.M))
            out["nonmono"][i] += not pm.monotone
            out["kappa_never_09"][i] += pm.kappa[0.9] is None
            for t_, b, s in p["trades"]:
                out["bt"][i, j, b] = t_
                out["st"][i, j, s - NB] = t_
            out["Tp"][i, j] = p["stop_turn"]
            out["partway"][i, j] = p["stop"] == "capacity"
            out["quiet"][i] += p["stop"] == "quiet"
            out["capacity"][i] += p["stop"] == "capacity"
        out["A"][i] = da.run_mean(Ap)
        out["D"][i] = da.run_mean(Dp)
        out["path"][i] = np.mean(E, axis=0)
    # per-run hazard rows (D3's risk_records on each run's own periods), side by side
    for side, key in (("buyer", "bt"), ("seller", "st")):
        turns, events, run_len = [], [], np.zeros(n, np.int32)
        zeros, left = np.zeros((n, T), np.int32), np.zeros(n, np.int32)
        for i in range(n):
            hp = [dh.HazardPeriod(run=0, feasible=ms.feasible,
                                  buyer_trade_turn=[int(x) or None for x in out["bt"][i, j]],
                                  seller_trade_turn=[int(x) or None for x in out["st"][i, j]],
                                  T_p=int(out["Tp"][i, j]), stopped_partway=bool(out["partway"][i, j]))
                  for j in range(P)]
            rec = dh.risk_records(hp, side, T)
            turns.append(rec.turn.astype(np.int8)); events.append(rec.event.astype(np.int8))
            run_len[i] = rec.turn.size
            zeros[i] = rec.structural_zeros_by_turn
            left[i] = rec.stopping_turns_left_out
        out[f"{side}_turn"] = np.concatenate(turns)
        out[f"{side}_event"] = np.concatenate(events)
        out[f"{side}_len"] = run_len
        out[f"{side}_zeros"] = zeros
        out[f"{side}_left"] = left
    return design, seeds[0], out


def pool_identity():
    """What a pool depends on: this script, the simulator and the path module (by SHA-256), and the framework's code
    identity as the simulator reports it (CODE_ID)."""
    S, speed = load_sim()
    return json.dumps({"script": sha_file(__file__), "ac_sim02": sha_file(S.__file__), "speed": sha_file(speed.__file__),
                       "config": sha_file(S.CONFIG_PATH), "code_id": S.CODE_ID}, sort_keys=True, default=str)


def build_pool(design, pool_dir, as_src, workers, pool_n):
    path = Path(pool_dir) / f"{design.replace('/', '__')}.npz"
    ident = pool_identity()
    if path.exists():
        z = np.load(path)
        if (str(z["identity"]) != ident or
                not np.array_equal(z["seeds"], np.arange(SEED_FIRST, SEED_FIRST + pool_n))):
            sys.exit(f"d5_coverage: {path} was built by other code or seeds; move it away (it is never reused)")
        return path
    seeds = np.arange(SEED_FIRST, SEED_FIRST + pool_n)
    chunks = [(design, seeds[i:i + 500]) for i in range(0, pool_n, 500)]
    with mp.get_context("spawn").Pool(workers, _init_pool_worker, (as_src,)) as pool:
        parts = sorted(pool.map(_pool_chunk, chunks), key=lambda x: x[1])
    merged = {k: np.concatenate([p[2][k] for p in parts]) for k in parts[0][2]}
    merged["seeds"] = seeds
    merged["identity"] = np.array(ident)
    tmp = path.with_suffix(".tmp.npz")
    np.savez(tmp, **merged)
    os.replace(tmp, path)
    return path


# ----------------------------------------------------------------------------------------------------------------------
# Scoring helpers (as agenticStats validation/coverage/wps_coverage.py at PIN)
# ----------------------------------------------------------------------------------------------------------------------

def rate(hits, reported, widths=None):
    hits, reported = np.asarray(hits, bool), np.asarray(reported, bool)
    m = hits.size
    c_all = hits.mean() if m else float("nan")
    mc = int(reported.sum())
    c_cond = hits[reported].mean() if mc else float("nan")
    w = np.asarray(widths if widths is not None else [], float)
    w = w[~np.isnan(w)]
    n_inf = int(np.isinf(w).sum())
    w_fin = w[np.isfinite(w)]
    return {"coverage_misses_counted": float(c_all),
            "mc_se": float(math.sqrt(c_all * (1 - c_all) / m)) if m else None,
            "coverage_conditional": float(c_cond),
            "mc_se_conditional": float(math.sqrt(c_cond * (1 - c_cond) / mc)) if mc else None,
            "share_not_reported": float(1 - reported.mean()) if m else None, "n_scored": int(m),
            "mean_width": float(w_fin.mean()) if w_fin.size else None,
            "share_infinite_width": float(n_inf / w.size) if w.size else None}


def flag(r, nominal):
    return bool(r["coverage_misses_counted"] + 2 * r["mc_se"] < nominal)


def chance_of_flag(n, nominal):
    from scipy.stats import binom
    k = np.arange(n + 1)
    c = k / n
    f = c + 2 * np.sqrt(c * (1 - c) / n) < nominal
    return float(binom.pmf(k[f], n, nominal).sum())


# ----------------------------------------------------------------------------------------------------------------------
# Replicates (phase 2)
# ----------------------------------------------------------------------------------------------------------------------

_POOLS = {}


def _init_rep_worker(as_src, pool_files, truths):
    _W["bm"], _W["cb"], _W["da"], _W["dh"] = load_agenticstats(as_src)
    _W["bet"] = load_betting(as_src)
    _W["files"], _W["truths"] = pool_files, truths


def _pool(design):
    if design not in _POOLS:
        while len(_POOLS) >= 2:                       # memory: at most two pools per worker
            _POOLS.pop(next(iter(_POOLS)))
        z = np.load(_W["files"][design])
        d = {k: z[k] for k in z.files}
        for side in ("buyer", "seller"):
            d[f"{side}_off"] = np.concatenate([[0], np.cumsum(d[f"{side}_len"])])
        _POOLS[design] = d
    return _POOLS[design]


def _records(pool, idx, side):
    dh = _W["dh"]
    off, ln = pool[f"{side}_off"], pool[f"{side}_len"]
    sel = [np.arange(off[i], off[i] + ln[i]) for i in idx]
    rows = np.concatenate(sel) if sel else np.empty(0, int)
    run = np.repeat(np.arange(len(idx)), ln[idx]).astype(object)
    return dh.RiskRecords(run=run, turn=pool[f"{side}_turn"][rows].astype(int),
                          event=pool[f"{side}_event"][rows].astype(int),
                          structural_zeros_by_turn=pool[f"{side}_zeros"][idx].sum(0),
                          stopping_turns_left_out=int(pool[f"{side}_left"][idx].sum()), T=T,
                          runs=tuple(range(len(idx))))


def _iv(mr, truth):
    iv = mr.interval
    if iv is None:
        return (False, False, float("nan"))
    return (bool(iv.lo <= truth <= iv.hi), True, iv.hi - iv.lo)


def _ex(mr, truth):
    """(exact, bootstrap-beside hit or None): whether the reported interval is the exact one (fewer than 10 runs off
    the median, D2 "exact sets"), and whether the percentile interval shown beside it covers (descriptive only)."""
    bi = mr.bootstrap_interval
    return (bool(mr.exact), None if bi is None else bool(bi.lo <= truth <= bi.hi))


def _kl(x, L, kind, truth):
    bm, da = _W["bm"], _W["da"]
    if kind == "A":
        y = np.array([da.rescale_A(v, L) for v in x])
        back = lambda b: da.back_transform_A(b, L)
    else:
        y = np.array([da.rescale_D(v, L, T) for v in x])
        back = lambda b: da.back_transform_D(b, L, T)
    if y.min() < -1e-12 or y.max() > 1 + 1e-12:
        raise RuntimeError(f"rescaled {kind} outside [0, 1]")
    y = np.clip(y, 0.0, 1.0)
    lo = back(bm.bounded_mean_bound(y, BETA / 2, "lower"))
    hi = back(bm.bounded_mean_bound(y, BETA / 2, "upper"))
    return (bool(lo <= truth <= hi), True, hi - lo)


DESC_B = 200   # B for the bootstrap that betting_ci computes beside its interval; D5 scores the run-3 bootstrap rows
               # (computed separately at B) and ignores this one, and B does not affect the betting interval.


def _bet_iv(iv, truth):
    """A betting interval scored like the others: an empty interval is reported and misses; width NaN when empty."""
    if iv is None:
        return (False, False, float("nan"))
    if iv.empty or iv.lo is None:
        return (False, True, float("nan"))
    return (bool(iv.lo <= truth <= iv.hi), True, iv.hi - iv.lo)


def _bet_path(bp, truth):
    """(band triple, pointwise triples, empty turns, band-empty turns) for a BettingPath."""
    pw = []
    for t in range(T):
        lo, hi = bp.pointwise_lo[t], bp.pointwise_hi[t]
        ok = not (np.isnan(lo) or np.isnan(hi))
        pw.append((bool(ok and lo <= truth[t] <= hi), True, (hi - lo) if ok else float("nan")))
    blo, bhi = bp.band_lo, bp.band_hi
    okb = ~(np.isnan(blo) | np.isnan(bhi))
    band = (bool(okb.all() and np.all((blo <= truth) & (truth <= bhi))), True,
            float(np.nanmean(bhi - blo)) if okb.any() else float("nan"))
    return band, pw, int(np.sum(bp.pointwise_empty)), int(np.sum(bp.band_empty))


def _regime(b, t):
    """The turn's regime in this replicate: constant (every run equal), exact (not constant, but fewer than 10 runs off
    the median: the exact interval is reported), or other; a difference adds "one exact" (one setting exact, not both).
    In a difference, "constant" and "exact" mean both settings."""
    if b.constant_turns[t]:
        return "constant"
    if b.exact_turns[t]:
        return "exact"
    if b.exact_turns_a is not None and (b.exact_turns_a[t] or b.exact_turns_b[t]):
        return "one exact"
    return "other"


def _band(b, truth):
    ok = b.pointwise_lo is not None
    pw = [((ok and bool(b.pointwise_lo[t] <= truth[t] <= b.pointwise_hi[t])), ok,
           (b.pointwise_hi[t] - b.pointwise_lo[t]) if ok else float("nan")) for t in range(T)]
    band = (bool(b.band_reported and np.all((b.band_lo <= truth) & (truth <= b.band_hi))), bool(b.band_reported),
            float(np.mean(b.band_hi - b.band_lo)) if b.band_reported else float("nan"))
    rec = {"all_constant": bool(b.all_constant), "constant_turns": int(np.sum(b.constant_turns)),
           "exact_turns": int(np.sum(b.exact_turns)), "all_exact": bool(b.all_exact),
           "late_deviants": float(np.median(b.deviant_counts[LATE[0] - 1:LATE[1]]))}   # D5-PLAN section 5, matching
    return band, pw, [_regime(b, t) for t in range(T)], rec


def _hazard(bt, ev_t, at_t):
    """By turn: (bootstrap (hit, reported, width), GEE (hit, reported, width)), each bin's interval scored at every turn
    it contains against the bin's target (wps_coverage._score_hazard)."""
    from scipy.special import logit
    from scipy.stats import norm
    z = norm.ppf(1 - BETA / 2)
    out = [None] * T
    for j, bins in enumerate(bt.fit.bins):
        b = np.array(bins) - 1
        tgt = ev_t[b].sum() / at_t[b].sum() if at_t[b].sum() > 0 else float("nan")
        lt = logit(tgt) if 0 < tgt < 1 else (np.inf if tgt >= 1 else -np.inf)
        has_b = not np.isnan(bt.lo[j])
        cover_b = bool(has_b and bt.logit_lo[j] <= lt <= bt.logit_hi[j])
        if has_b:
            wb = np.inf if (np.isinf(bt.logit_lo[j]) or np.isinf(bt.logit_hi[j])) else bt.logit_hi[j] - bt.logit_lo[j]
        else:
            wb = float("nan")
        se = bt.fit.se_gee[j]
        has_g = bool(np.isfinite(bt.fit.coef[j]) and np.isfinite(se))
        cover_g = bool(has_g and abs(bt.fit.coef[j] - lt) <= z * se)
        for t in bins:
            if at_t[t - 1] > 0:     # a turn at which no trader is ever at risk in the pool has no hazard to cover
                out[t - 1] = ((cover_b, has_b, wb), (cover_g, has_g, 2 * z * se if has_g else float("nan")))
    return out


def bounds(L, kind):
    """The variable's range by its definition (D2 section 5), from the menus' L: [L, 1] for A and the level path,
    [(T - 1) L / T, (T - 1) / T] for D. A comparison passes the hull, min of the two settings' L."""
    return ((T - 1) * L / T, (T - 1) / T) if kind == "D" else (L, 1.0)


def _draw(design, n, rng, avoid=None):
    """n runs of a design: (A, D, path, pool indices or None). A mixture draws k ~ Binomial(n, q) runs from its other
    pool and n - k from its base pool, without replacement in each; ``avoid`` (base-pool indices) keeps a comparison's
    base-pool runs disjoint."""
    if design not in MIX:
        pool = _pool(design)
        idx = np.sort(rng.choice(pool["A"].size, n, replace=False))
        return pool["A"][idx], pool["D"][idx], pool["path"][idx], idx
    base, other, q = MIX[design]
    pb, po = _pool(base), _pool(other)
    k = int(rng.binomial(n, q))
    free = np.setdiff1d(np.arange(pb["A"].size), avoid) if avoid is not None else pb["A"].size
    ib = np.sort(rng.choice(free, n - k, replace=False))
    io = np.sort(rng.choice(po["A"].size, k, replace=False))
    cat = lambda key: np.concatenate([pb[key][ib], po[key][io]])
    return cat("A"), cat("D"), cat("path"), None


def _single_rep(args):
    design, n, r = args
    cb, da, dh = _W["cb"], _W["da"], _W["dh"]
    tr = _W["truths"][design]
    rng = cb.setting_rng(SEED, f"sample|{design}|{n}|{r}")
    A, D, path, idx = _draw(design, n, rng)
    key = f"{design}|{n}"
    L = tr["L"]
    mA = cb.bootstrap_mean(A, B, BETA, seed=r, key=key + "|A", lower=bounds(L, "A")[0], upper=bounds(L, "A")[1])
    mD = cb.bootstrap_mean(D, B, BETA, seed=r, key=key + "|D", lower=bounds(L, "D")[0], upper=bounds(L, "D")[1])
    ex = {"R1 interval": _ex(mA, tr["A"]), "R2 interval": _ex(mD, tr["D"])}
    res = {"R1 interval": _iv(mA, tr["A"]),
           "R2 interval": _iv(mD, tr["D"]),
           "R1 bounded-mean": _kl(A, L, "A", tr["A"]),
           "R2 bounded-mean": _kl(D, L, "D", tr["D"])}
    band, pw, regime, rec = _band(cb.mean_path_band(path, B, BETA, GAMMA, seed=r, key=key + "|path",
                                                    lower=bounds(L, "path")[0], upper=bounds(L, "path")[1]),
                                  np.array(tr["path"]))
    res["R5 sup-t band"] = band
    bet = _W["bet"]
    lA, uA = bounds(L, "A"); lD, uD = bounds(L, "D"); lP, uP = bounds(L, "path")
    gA = bet.betting_mean(A, BETA, lower=lA, upper=uA, seed=r, key=key + "|A", B=DESC_B)
    gD = bet.betting_mean(D, BETA, lower=lD, upper=uD, seed=r, key=key + "|D", B=DESC_B)
    gP = bet.betting_path(path, BETA, GAMMA, lower=lP, upper=uP, seed=r, key=key + "|path", B=DESC_B)
    res["R1 betting"] = _bet_iv(gA.interval, tr["A"])
    res["R2 betting"] = _bet_iv(gD.interval, tr["D"])
    res["R5 betting band"], bpw, pe, be = _bet_path(gP, np.array(tr["path"]))
    rec["bet"] = {"R1 betting": (bool(gA.interval.empty), bool(gA.interval.uninformative)),
                  "R2 betting": (bool(gD.interval.empty), bool(gD.interval.uninformative)),
                  "R5 betting band": (be > 0, None), "pointwise_empty_turns": pe}
    rec["bpw"] = bpw
    haz = {}
    for side in (() if idx is None else ("buyer", "seller")):
        pool = _pool(design)
        bt = dh.bootstrap_hazard(_records(pool, idx, side), B, BETA, seed=r, key=f"{key}|hazard|{side}")
        haz[side] = _hazard(bt, np.array(tr[f"{side}_ev"]), np.array(tr[f"{side}_at"]))
    rec["ex"] = ex
    return design, n, r, res, pw, regime, haz, rec


def _pair_rep(args):
    da_, na, db_, nb, r = args
    cb = _W["cb"]
    rng = cb.setting_rng(SEED, f"pair|{da_}|{na}|{db_}|{nb}|{r}")
    if da_ == db_:
        pa = _pool(da_)
        both = rng.choice(pa["A"].size, na + nb, replace=False)
        ia, ib = np.sort(both[:na]), np.sort(both[na:])
        xa = (pa["A"][ia], pa["D"][ia], pa["path"][ia])
        xb = (pa["A"][ib], pa["D"][ib], pa["path"][ib])
    elif da_ in MIX and MIX[da_][0] == db_:          # a mixture against its base: the base-pool runs are disjoint
        pb = _pool(db_)
        ib = np.sort(rng.choice(pb["A"].size, nb, replace=False))
        xb = (pb["A"][ib], pb["D"][ib], pb["path"][ib])
        xa = _draw(da_, na, rng, avoid=ib)[:3]
    else:
        xa, xb = _draw(da_, na, rng)[:3], _draw(db_, nb, rng)[:3]
    ta, tb = _W["truths"][da_], _W["truths"][db_]
    L = min(ta["L"], tb["L"])                        # the hull of the two settings' ranges
    ka, kb = f"a|{da_}|{na}", f"b|{db_}|{nb}"
    dA = cb.bootstrap_mean_difference(xa[0], xb[0], B, BETA, seed=r, key_a=ka + "|A", key_b=kb + "|A",
                                      lower=bounds(L, "A")[0], upper=bounds(L, "A")[1])
    dD = cb.bootstrap_mean_difference(xa[1], xb[1], B, BETA, seed=r, key_a=ka + "|D", key_b=kb + "|D",
                                      lower=bounds(L, "D")[0], upper=bounds(L, "D")[1])
    ex = {"difference in A": _ex(dA, ta["A"] - tb["A"]), "difference in D": _ex(dD, ta["D"] - tb["D"])}
    res = {"difference in A": _iv(dA, ta["A"] - tb["A"]), "difference in D": _iv(dD, ta["D"] - tb["D"])}
    band, pw, regime, rec = _band(cb.difference_band(xa[2], xb[2], B, BETA, GAMMA, seed=r, key_a=ka + "|path",
                                                     key_b=kb + "|path", lower=bounds(L, "path")[0],
                                                     upper=bounds(L, "path")[1]),
                                  np.array(ta["path"]) - np.array(tb["path"]))
    res["difference band"] = band
    rec["ex"] = ex
    bet = _W["bet"]
    lA, uA = bounds(L, "A"); lD, uD = bounds(L, "D"); lP, uP = bounds(L, "path")
    gA = bet.betting_mean_difference(xa[0], xb[0], BETA, lower=lA, upper=uA, seed=r, key_a=ka + "|A", key_b=kb + "|A",
                                     B=DESC_B)
    gD = bet.betting_mean_difference(xa[1], xb[1], BETA, lower=lD, upper=uD, seed=r, key_a=ka + "|D", key_b=kb + "|D",
                                     B=DESC_B)
    gP = bet.betting_difference_path(xa[2], xb[2], BETA, GAMMA, lower=lP, upper=uP, seed=r, key_a=ka + "|path",
                                     key_b=kb + "|path", B=DESC_B)
    res["difference in A betting"] = _bet_iv(gA.interval, ta["A"] - tb["A"])
    res["difference in D betting"] = _bet_iv(gD.interval, ta["D"] - tb["D"])
    res["difference betting band"], bpw, pe, be = _bet_path(gP, np.array(ta["path"]) - np.array(tb["path"]))
    rec["bet"] = {"difference in A betting": (bool(gA.interval.empty), bool(gA.interval.uninformative)),
                  "difference in D betting": (bool(gD.interval.empty), bool(gD.interval.uninformative)),
                  "difference betting band": (be > 0, None), "pointwise_empty_turns": pe}
    rec["bpw"] = bpw
    return (da_, na, db_, nb), r, res, pw, regime, rec


def truths_of(pool_files, as_src):
    """Each design's true values, from its whole pool (computed once in the parent)."""
    bm, cb, da, dh = load_agenticstats(as_src)
    S, _ = load_sim()
    out = {}
    for design, f in pool_files.items():
        z = np.load(f)
        world, arm, _ = DESIGNS[design]
        w = S.CFG["worlds"][world]
        bmn, smn = menus(S, world, S.resolve_arm(arm)["unconstrained"])
        ms = da.menu_summary(list(w["values"]), list(w["costs"]), bmn, smn)
        t = {"A": float(z["A"].mean()), "D": float(z["D"].mean()), "path": z["path"].mean(0).tolist(),
             "L": ms.L, "M": ms.M, "M_star": ms.M_star, "E_star": ms.E_star, "pool_runs": int(z["A"].size),
             "periods_non_monotone": int(z["nonmono"].sum()), "periods_quiet_stop": int(z["quiet"].sum()),
             "periods_capacity_stop": int(z["capacity"].sum()), "periods_kappa_0.9_never": int(z["kappa_never_09"].sum())}
        for side in ("buyer", "seller"):
            tt, ee = z[f"{side}_turn"].astype(int), z[f"{side}_event"].astype(int)
            t[f"{side}_ev"] = np.bincount(tt, weights=ee, minlength=T + 1)[1:].tolist()
            t[f"{side}_at"] = np.bincount(tt, minlength=T + 1)[1:].astype(float).tolist()
            t[f"{side}_stopping_turns_left_out"] = int(z[f"{side}_left"].sum())
        out[design] = t
    for m, (base, other, q) in MIX.items():           # the population mixture of the two pools
        tb, to = out[base], out[other]
        mix = lambda k: (1 - q) * np.asarray(tb[k]) + q * np.asarray(to[k])
        out[m] = {"A": float(mix("A")), "D": float(mix("D")), "path": mix("path").tolist(), "L": min(tb["L"], to["L"]),
                  "M": None, "M_star": None, "E_star": None, "pool_runs": None, "mixture": [base, other, q],
                  "periods_non_monotone": None, "periods_quiet_stop": None, "periods_capacity_stop": None,
                  "periods_kappa_0.9_never": None}
    return out


# ----------------------------------------------------------------------------------------------------------------------
# Main
# ----------------------------------------------------------------------------------------------------------------------

def collect(singles, pairs, pool_files, truths, as_src, workers, reps):
    jobs_s = [(d, n, r) for d, ns in singles.items() for n in ns for r in range(reps)]
    jobs_p = [(a, na, b, nb, r) for (a, na, b, nb) in pairs for r in range(reps)]
    acc_s, acc_p = {}, {}
    with mp.get_context("spawn").Pool(workers, _init_rep_worker, (as_src, pool_files, truths)) as pool:
        for design, n, r, res, pw, regime, haz, rec in pool.imap_unordered(_single_rep, jobs_s, chunksize=8):
            a = acc_s.setdefault((design, n), {"iv": {}, "pw": [[] for _ in range(T)], "rg": [[] for _ in range(T)],
                                               "haz": {(s, k): [[] for _ in range(T)] for s in ("buyer", "seller")
                                                       for k in ("bootstrap", "GEE")} if design not in MIX else {},
                                               "rec": []})
            for k, v in res.items():
                a["iv"].setdefault(k, []).append(v)
            for t in range(T):
                a["pw"][t].append(pw[t])
                a["rg"][t].append(regime[t])
            for side, by_turn in haz.items():
                for t, x in enumerate(by_turn):
                    if x is not None:
                        a["haz"][(side, "bootstrap")][t].append(x[0])
                        a["haz"][(side, "GEE")][t].append(x[1])
            a["rec"].append(rec)
            bp = a.setdefault("bpw", [[] for _ in range(T)])
            for t in range(T):
                bp[t].append(rec["bpw"][t])
        for key, r, res, pw, regime, rec in pool.imap_unordered(_pair_rep, jobs_p, chunksize=8):
            a = acc_p.setdefault(key, {"iv": {}, "pw": [[] for _ in range(T)], "rg": [[] for _ in range(T)], "rec": []})
            for k, v in res.items():
                a["iv"].setdefault(k, []).append(v)
            for t in range(T):
                a["pw"][t].append(pw[t])
                a["rg"][t].append(regime[t])
            a["rec"].append(rec)
            bp = a.setdefault("bpw", [[] for _ in range(T)])
            for t in range(T):
                bp[t].append(rec["bpw"][t])
    return acc_s, acc_p


def _rate3(triples):
    if not triples:
        return rate([], [], [])
    h, rep, w = zip(*triples)
    return rate(h, rep, w)


def _by_regime(triples, regimes):
    """One turn's coverage split by its regime in each replicate (descriptive; sets and clears no flag)."""
    out = {}
    for g in ("constant", "exact", "one exact", "other"):
        sel = [x for x, rg in zip(triples, regimes) if rg == g]
        if sel:
            out[g] = _rate3(sel)
    return out


def _pointwise(a):
    by = [_rate3(a["pw"][t]) for t in range(T)]
    for t in range(T):
        by[t]["by_regime"] = _by_regime(a["pw"][t], a["rg"][t])
    return by


def _band_record(recs):
    return {"median_late_deviants": float(np.median([x["late_deviants"] for x in recs])),
            "replicates_all_constant": sum(x["all_constant"] for x in recs),
            "mean_constant_turns": float(np.mean([x["constant_turns"] for x in recs])),
            "mean_exact_turns": float(np.mean([x["exact_turns"] for x in recs])),
            "replicates_all_exact": sum(x["all_exact"] for x in recs)}


def _exact_record(recs, k):
    """Share of replicates whose reported interval for statistic k is the exact one, and, over those replicates only,
    the coverage of the bootstrap interval shown beside it (descriptive; sets and clears no flag). Where the set is
    not exact, the bootstrap interval is the reported one, so it is not "beside" anything and is not counted here. In
    a difference "exact" means both settings; where only one is, the reported interval is a hybrid and those replicates
    are not counted either. A constant set has no bootstrap interval, so it adds to the exact share only."""
    e = [x["ex"][k] for x in recs]
    beside = [b for ex, b in e if ex and b is not None]
    return {"exact_share": float(np.mean([a for a, _ in e])),
            "bootstrap_beside_coverage": float(np.mean(beside)) if beside else None,
            "bootstrap_beside_n": len(beside)}


def _bet_record(recs, k):
    """Share of replicates whose betting interval was empty, and uninformative (the whole range). For a band, "empty"
    means at least one turn's band interval was empty, and the uninformative share is not measured (None)."""
    e = [x["bet"][k] for x in recs]
    u = [b for _, b in e if b is not None]
    return {"empty_share": float(np.mean([a for a, _ in e])),
            "uninformative_share": float(np.mean(u)) if u else None}


def _bet_pointwise_row(design, stat, runs, a):
    by = [_rate3(a["bpw"][t]) for t in range(T)]
    return {"design": design, "statistic": stat, "runs": runs, "nominal": 1 - BETA, "by_turn": by,
            "flag_turns": [t + 1 for t in range(T) if by[t]["n_scored"] and flag(by[t], 1 - BETA)],
            "mean_pointwise_empty_turns": float(np.mean([x["bet"]["pointwise_empty_turns"] for x in a["rec"]]))}


def results(acc_s, acc_p):
    out = []
    for (design, n), a in sorted(acc_s.items()):
        for k, v in a["iv"].items():
            nom = 1 - GAMMA if "band" in k else 1 - BETA
            x = _rate3(v)
            x.update(design=design, statistic=k, runs=n, nominal=nom, flag=flag(x, nom))
            if k == "R5 sup-t band":
                x.update(_band_record(a["rec"]))
            if k in ("R1 interval", "R2 interval"):
                x.update(_exact_record(a["rec"], k))
            if k in ("R1 betting", "R2 betting", "R5 betting band"):
                x.update(_bet_record(a["rec"], k))
            out.append(x)
        by = _pointwise(a)
        out.append({"design": design, "statistic": "R5 pointwise intervals", "runs": n, "nominal": 1 - BETA,
                    "by_turn": by, "flag_turns": [t + 1 for t in range(T) if by[t]["n_scored"] and flag(by[t], 1 - BETA)]})
        out.append(_bet_pointwise_row(design, "R5 betting pointwise intervals", n, a))
        for (side, kind), turns in a["haz"].items():
            by = [_rate3(turns[t]) for t in range(T)]
            out.append({"design": design, "statistic": f"R6 hazard logit interval ({kind}), {side}s", "runs": n,
                        "nominal": 1 - BETA, "by_turn": by,
                        "flag_turns": [t + 1 for t in range(T) if by[t]["n_scored"] and flag(by[t], 1 - BETA)]})
    for (da_, na, db_, nb), a in sorted(acc_p.items()):
        label = f"{da_} minus {db_}" + (" (disjoint draws; null)" if da_ == db_ else "")
        for k, v in a["iv"].items():
            nom = 1 - GAMMA if "band" in k else 1 - BETA
            x = _rate3(v)
            x.update(design=label, statistic=k, runs=[na, nb], nominal=nom, flag=flag(x, nom))
            if k == "difference band":   # the pair's deviant counts are the larger setting's: not the matching statistic
                br = _band_record(a["rec"])
                br["median_late_deviants_larger_setting"] = br.pop("median_late_deviants")
                x.update(br)
            if k in ("difference in A", "difference in D"):
                x.update(_exact_record(a["rec"], k))
            if k in ("difference in A betting", "difference in D betting", "difference betting band"):
                x.update(_bet_record(a["rec"], k))
            out.append(x)
        by = _pointwise(a)
        out.append({"design": label, "statistic": "difference path pointwise intervals", "runs": [na, nb],
                    "nominal": 1 - BETA, "by_turn": by,
                    "flag_turns": [t + 1 for t in range(T) if by[t]["n_scored"] and flag(by[t], 1 - BETA)]})
        out.append(_bet_pointwise_row(label, "difference path betting pointwise intervals", [na, nb], a))
    return out


def cells(res):
    for r in res:
        if "by_turn" in r:
            for t, x in enumerate(r["by_turn"], 1):
                yield x, r["nominal"]
        else:
            yield r, r["nominal"]


def summary(res, kind=None):
    """Flags over every scored cell; kind "bootstrap" or "betting" restricts to rows without or with "betting" in the
    statistic's name (D5-PLAN section 5: the two are reported separately and never pooled)."""
    if kind is not None:
        res = [r for r in res if ("betting" in r["statistic"]) == (kind == "betting")]
    n_flag = expected = 0.0
    n_cells = 0
    for x, nom in cells(res):
        if not x["n_scored"]:
            continue
        n_cells += 1
        n_flag += flag(x, nom)
        expected += chance_of_flag(x["n_scored"], nom)
    return {"cells": n_cells, "flags": int(n_flag), "expected_by_chance_at_nominal": expected}


def _f(v, d=3):
    return "" if v is None or (isinstance(v, float) and math.isnan(v)) else f"{v:.{d}f}"


def write_md(res, meta, truths, path):
    sb, sg = meta["flag_summary_bootstrap"], meta["flag_summary_betting"]
    L = ["# D5 coverage study: the within-period-speed intervals in Experiment 1's markets", "",
         "Generated by `d5_coverage.py` (this folder) under D5-PLAN.md section 5 and the scoring of agenticStats D1",
         "revision 31, section 5, item 3. Synthetic: Experiment 1's rule-trader simulator under "
         f"`{CONFIG}`; no model and no Experiment 1 record. Statistics: agenticStats `{PIN[:8]}`.", "",
         f"Replicates per design and run count: {meta['reps']}; B = {B}; beta = gamma = 0.05; T = {T}, {NB} buyers and "
         f"{NS} sellers, P = {P}. Pools of {meta['pool_n']} runs per design (seeds {SEED_FIRST} to "
         f"{SEED_FIRST + meta['pool_n'] - 1}); replicates draw without replacement (finite-population factor in "
         f"variance 1 - n/{meta['pool_n']}, at most {1 - 1000 / meta['pool_n']:.2f}). Run time {meta['seconds']:.0f} s.", "",
         "A cell is flagged (FLAG) when its coverage with unreported intervals counted as misses, plus 2 Monte Carlo SE,",
         "is below nominal. Overcoverage is not flagged; conditional coverage never clears a flag. "
         f"**Non-betting rows (bootstrap rows, the bounded-mean bound and the hazard): {sb['flags']} of {sb['cells']} "
         "cells flagged; "
         f"expected by chance at nominal coverage: {sb['expected_by_chance_at_nominal']:.1f}. Betting rows: "
         f"{sg['flags']} of {sg['cells']} cells flagged; expected by chance: {sg['expected_by_chance_at_nominal']:.1f}.** "
         "The two are reported separately and never pooled (D5-PLAN section 5). The betting interval is the reported "
         "one wherever it exists; the bootstrap, constant-turn and exact-set intervals are shown beside it (D5-PLAN "
         "section 8). Expectations only: cells are correlated. No flag is set "
         "aside as chance. A flag at an application's run count is reported with that application's results as a "
         "limitation (D2 section 3.2); no interval is dropped and no setting is excluded because of one.", "",
         "## The designs' true values (pool means)", "",
         "| design | A | D | E* | L | periods non-monotone | quiet stops | capacity stops | kappa_0.9 never |",
         "|---|---|---|---|---|---|---|---|---|"]
    for d, t in truths.items():
        nz = lambda v: "" if v is None else v
        L.append(f"| {d} | {_f(t['A'], 4)} | {_f(t['D'], 4)} | {_f(t['E_star'], 4)} | {_f(t['L'], 4)} | "
                 f"{nz(t['periods_non_monotone'])} | {nz(t['periods_quiet_stop'])} | "
                 f"{nz(t['periods_capacity_stop'])} | "
                 f"{nz(t['periods_kappa_0.9_never'])} |")
    L += ["", "Mixture designs (MIX-q): a run is a ZI-C run with probability q and a ZI-U run otherwise; their true",
          "values are (1 - q) times ZI-U's plus q times ZI-C's, and L is the smaller of the two. They test R1, R2, R5",
          "and the difference band, not the hazard."]
    L += ["", "## Intervals and bands", "",
          "| design | statistic | runs | coverage (misses counted) | MC SE | conditional | not reported | mean width | flag |",
          "|---|---|---|---|---|---|---|---|---|"]
    for r in res:
        if "by_turn" in r:
            continue
        L.append(f"| {r['design']} | {r['statistic']} | {r['runs']} | {_f(r['coverage_misses_counted'])} | "
                 f"{_f(r['mc_se'])} | {_f(r['coverage_conditional'])} | {_f(r['share_not_reported'])} | "
                 f"{_f(r['mean_width'], 4)} | {'FLAG' if r['flag'] else ''} |")
    L += ["", "## By turn: pointwise intervals and hazard intervals", "",
          "Coverage with misses counted, turns 1 to 20 (blank: no interval scored at that turn, for example after every",
          "period has stopped). Hazard cells score the interval of the bin containing the turn against that bin's",
          "target; they are never pooled over bins. Per-turn MC SEs, conditional coverage and widths are in",
          "d5-coverage.json.", "",
          "| design | statistic | runs | " + " | ".join(f"t{t}" for t in range(1, T + 1)) + " | flagged turns |",
          "|---|---|---|" + "---|" * T + "---|"]
    for r in res:
        if "by_turn" not in r:
            continue
        cs = " | ".join(_f(x["coverage_misses_counted"]) if x["n_scored"] else "" for x in r["by_turn"])
        L.append(f"| {r['design']} | {r['statistic']} | {r['runs']} | {cs} | {r['flag_turns'] or ''} |")
    L += ["", "## By regime: R5 and difference-path pointwise intervals", "",
          "Each turn's replicates split by the turn's regime in that replicate: constant (every run equal within the",
          "tolerance), exact (not constant, but fewer than 10 runs off the median; the exact interval is reported), one",
          "exact (a difference with one setting exact) and other. Descriptive: regime cells set and clear no flag, and",
          "figures from a handful of replicates are noisy. Only turns with a constant, exact or one-exact replicate are",
          "listed.", "",
          "| design | runs | turn | constant: coverage (n) | exact: coverage (n) | one exact: coverage (n) | "
          "other: coverage (n) |", "|---|---|---|---|---|---|---|"]
    for r in res:
        if r["statistic"] not in ("R5 pointwise intervals", "difference path pointwise intervals"):
            continue
        for t, x in enumerate(r["by_turn"], 1):
            g = x.get("by_regime", {})
            if not set(g) - {"other"}:
                continue
            cell = lambda k: f"{_f(g[k]['coverage_misses_counted'])} ({g[k]['n_scored']})" if k in g else ""
            L.append(f"| {r['design']} | {r['runs']} | {t} | {cell('constant')} | {cell('exact')} | "
                     f"{cell('one exact')} | {cell('other')} |")
    L += ["", "## Exact sets: R1, R2 and their differences", "",
          "The share of replicates whose reported interval is the exact one (fewer than 10 runs off the median; in a",
          "difference, both settings), and, over those replicates only, the coverage of the bootstrap interval shown",
          "beside it. Descriptive: these columns set and clear no flag.", "",
          "| design | statistic | runs | coverage (reported) | mean width | exact share | bootstrap beside: coverage |",
          "|---|---|---|---|---|---|---|"]
    for r in res:
        if "exact_share" in r:
            L.append(f"| {r['design']} | {r['statistic']} | {r['runs']} | {_f(r['coverage_misses_counted'])} | "
                     f"{_f(r['mean_width'], 4)} | {_f(r['exact_share'])} | {_f(r['bootstrap_beside_coverage'])} |")
    pairs_bb = (("R1 interval", "R1 betting"), ("R2 interval", "R2 betting"), ("R5 sup-t band", "R5 betting band"),
                ("difference in A", "difference in A betting"), ("difference in D", "difference in D betting"),
                ("difference band", "difference betting band"))
    idx = {(r["design"], json.dumps(r["runs"]), r["statistic"]): r for r in res if "by_turn" not in r}
    L += ["", "## Betting intervals beside the bootstrap", "",
          "Coverage (misses counted) and mean width of the bootstrap row and the betting row for the same design, run",
          "count and statistic, with the shares of betting intervals empty (counted as misses) and uninformative (the",
          "whole range, which covers trivially and counts as covered). For a band, empty means at least one turn's",
          "interval was empty, and the uninformative share is not measured. Both rows are scored; their flags are in",
          "the tables above.", "",
          "| design | runs | statistic | bootstrap: coverage | bootstrap: width | betting: coverage | betting: width | "
          "width ratio | betting empty | betting uninformative |", "|---|---|---|---|---|---|---|---|---|---|"]
    for (d, rn, st), r in sorted(idx.items(), key=lambda kv: (kv[0][0], kv[0][2], kv[0][1])):
        for bs, bt in pairs_bb:
            if st == bs and (d, rn, bt) in idx:
                g = idx[(d, rn, bt)]
                ratio = (g["mean_width"] / r["mean_width"]) if (g.get("mean_width") and r.get("mean_width")) else None
                L.append(f"| {d} | {r['runs']} | {bs} | {_f(r['coverage_misses_counted'])} | {_f(r['mean_width'], 4)} | "
                         f"{_f(g['coverage_misses_counted'])} | {_f(g['mean_width'], 4)} | {_f(ratio, 2)} | "
                         f"{_f(g.get('empty_share'))} | {_f(g.get('uninformative_share'))} |")
    L += ["", "## Betting pointwise rows: empty turns", "",
          "The mean number of turns per replicate (of 20) at which the betting pointwise interval was empty; an empty",
          "interval counts as a miss at its turn.", "", "| design | statistic | runs | mean empty turns |", "|---|---|---|---|"]
    for r in res:
        if "mean_pointwise_empty_turns" in r:
            L.append(f"| {r['design']} | {r['statistic']} | {r['runs']} | {_f(r['mean_pointwise_empty_turns'], 3)} |")
    L += ["", "## Exact turns: R5 and difference bands", "",
          "| design | statistic | runs | coverage | mean exact turns (of 20) | replicates with every turn exact |",
          "|---|---|---|---|---|---|"]
    for r in res:
        if "mean_exact_turns" in r:
            L.append(f"| {r['design']} | {r['statistic']} | {r['runs']} | {_f(r['coverage_misses_counted'])} | "
                     f"{_f(r['mean_exact_turns'], 2)} | {r['replicates_all_exact']} |")
    Path(path).write_text("\n".join(L) + "\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--agenticstats", required=True, help="agenticStats' src/ at PIN (files checked by SHA-256)")
    ap.add_argument("--pool-dir", required=True, help="where the pools are written (outside every git working tree)")
    ap.add_argument("--workers", type=int, default=min(8, max(1, (os.cpu_count() or 2) - 2)),
                    help="worker processes (each needs up to about 1 GB at n = 1000)")
    ap.add_argument("--agenticstats-archive", help="the source archive of PIN (outside the repository); its SHA-256 "
                    "goes into the provenance file (required unless --quick)")
    ap.add_argument("--quick", action="store_true", help="smoke run: pools of 2000, 20 replicates; writes nothing here")
    a = ap.parse_args()
    started = time.strftime("%Y-%m-%dT%H:%M:%S%z")
    t0 = time.time()
    load_agenticstats(a.agenticstats)
    if not a.quick and not (a.agenticstats_archive and Path(os.path.expanduser(a.agenticstats_archive)).is_file()):
        sys.exit("d5_coverage: --agenticstats-archive (the source archive of PIN) is required for a full run")
    check_configs()
    realised = check_run_counts()
    pool_dir = Path(os.path.expanduser(a.pool_dir)).resolve() / ("quick" if a.quick else "full")
    pool_dir.mkdir(parents=True, exist_ok=True)
    g = subprocess.run(["git", "-C", str(pool_dir), "rev-parse", "--show-toplevel"], capture_output=True, text=True)
    if not (g.returncode != 0 and "not a git repository" in g.stderr):
        sys.exit(f"d5_coverage: {pool_dir} must lie outside every git working tree")
    singles, pairs = grid(realised)
    pool_n, reps = (2000, 20) if a.quick else (POOL_N, REPS)
    if a.quick:
        singles = {d: [ns[0], CONTROL_RUNS] for d, ns in singles.items()}
        pairs = ([p for p in pairs if p[0] not in MIX and p[1] in {singles[p[0]][0]}][:4]
                 + [p for p in pairs if p[0] in MIX and p[1] == singles[p[0]][0]][-2:])   # the two largest q
    pool_files = {}
    for d in DESIGNS:
        pool_files[d] = str(build_pool(d, pool_dir, a.agenticstats, a.workers, pool_n))
        print(f"pool {d}: {pool_files[d]}", flush=True)
    truths = truths_of(pool_files, a.agenticstats)
    acc_s, acc_p = collect(singles, pairs, pool_files, truths, a.agenticstats, a.workers, reps)
    res = results(acc_s, acc_p)
    meta = {"reps": reps, "B": B, "beta": BETA, "gamma": GAMMA, "seed": SEED, "pool_n": pool_n,
            "pool_seeds": [SEED_FIRST, SEED_FIRST + pool_n - 1], "config": CONFIG, "agenticstats": PIN,
            "singles": singles, "pairs": [list(p) for p in pairs], "model_runs": MODEL_RUNS, "realised_runs": realised,
            "mixtures": {m: list(v) for m, v in MIX.items()},
            "shared_pool_seeds": "every design's pool uses the same seeds; a comparison's two settings can share a few "
                                 "seeds (about n_a * n_b / pool runs per replicate)",
            "seconds": time.time() - t0, "quick": a.quick,
            "flag_summary_bootstrap": summary(res, "bootstrap"), "flag_summary_betting": summary(res, "betting")}
    print(json.dumps({"bootstrap": meta["flag_summary_bootstrap"], "betting": meta["flag_summary_betting"]}), flush=True)
    if a.quick:
        from collections import Counter
        c = Counter()
        for r in res:
            for x, nom in cells([r]):
                if x["n_scored"] and flag(x, nom):
                    c[(r["statistic"], str(r["runs"]))] += 1
        for k, v in sorted(c.items()):
            print("  flagged cells:", k, v)
        rg = Counter()
        for r in res:
            for x in r.get("by_turn", []):
                for g, y in x.get("by_regime", {}).items():
                    rg[(r["design"].split(" ")[0], g)] += y["n_scored"]
        for k, v in sorted(rg.items()):
            print("  replicate-turns by regime:", k, v)
        print("quick run (not a result); nothing written here")
        return
    rep = HERE / "d5-coverage.json"
    rep.write_text(json.dumps({"meta": meta, "truths": truths, "results": res}, indent=1) + "\n")
    write_md(res, meta, truths, HERE / "d5-coverage.md")
    git = lambda *x: subprocess.run(["git", "-C", str(REPO), *x], capture_output=True, text=True).stdout.strip()
    import scipy
    rel = str(Path(__file__).resolve().relative_to(REPO))
    hashed = [rel, "baseagent/analytics/speed.py", "Projects/AgenticCapital/experiment1/sim/ac_sim02.py",
              f"Projects/AgenticCapital/experiment1/config/{CONFIG}"]
    S, _ = load_sim()
    prov = {"files": {f: sha_file(REPO / f) for f in hashed}, "simulator_code_id": json.loads(json.dumps(S.CODE_ID, default=str)),
            "baseagent_clean_at_end": not git("status", "--porcelain", "--", "baseagent"),
            "agenticstats": {"commit": PIN, "files": AS_FILES,
                             "archive_sha256": sha_file(os.path.expanduser(a.agenticstats_archive))},
            "pools": {d: sha_file(f) for d, f in pool_files.items()},
            "report_sha256": sha_file(rep), "markdown_sha256": sha_file(HERE / "d5-coverage.md"),
            "command": " ".join(["EXP1_CONFIG=" + CONFIG, "EXP1_FRAMEWORK=checkout", "python", "-I", rel]
                                + [x.replace(os.path.expanduser("~"), "~") for x in sys.argv[1:]]),   # S-8: no home path
            "started": started, "seconds": round(meta["seconds"]), "head": git("rev-parse", "HEAD"),
            "hashed_files_clean_at_start": not git("status", "--porcelain", "--", *hashed),
            "versions": {"python": platform.python_version(), "numpy": np.__version__, "scipy": scipy.__version__}}
    (HERE / "d5-coverage.provenance.json").write_text(json.dumps(prov, indent=1) + "\n")


if __name__ == "__main__":
    main()
