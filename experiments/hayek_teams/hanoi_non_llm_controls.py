"""Local CPU non-LLM algorithmic control suite for Capability-Partitioned Towers of Hanoi.

Evaluates 6 symbolic, market, and RL baselines at $0.00 API cost across n in {3, 4, 5, 6, 7}
on exact CRN seeds 20001..20075 (5 training seeds for learned methods):
  1. native-rule                 : Exact O(n) shortest-path NativeHanoiSolver (1.000x optimal)
  2. beam-search-w8              : Bounded width-8 heuristic search (exact-free parity/stack heuristic)
  3. baum-hayek-ablation-interm  : TD-calibrated small-disk vs. large-disk Hayek rule market (+interm reward)
  4. baum-hayek-ablation-terminal: TD-calibrated small-disk vs. large-disk Hayek rule market (terminal-only)
  5. td-linear-rl                : First-order linear TD over relational Hanoi features
  6. td-linear-poly2             : Degree-2 conjunctive polynomial TD over relational Hanoi features
"""
from __future__ import annotations

import json
import math
import pathlib
import random
import time
from typing import Any

import numpy as np

from models.hanoi import PEGS, HanoiModel, NativeHanoiSolver, optimal_distance

SIZES = [3, 4, 5, 6, 7]
TEST_SEEDS = list(range(20001, 20076))
TRAIN_SEEDS = [42, 43, 44, 45, 46]


def _hanoi_heuristic(pegs: dict[str, tuple[int, ...]], n_disks: int) -> float:
    """Admissible-style non-oracle heuristic: penalize largest misplaced disk & blockers above it."""
    pos = {}
    for p, stk in pegs.items():
        for idx, d in enumerate(stk):
            pos[d] = (p, len(stk) - 1 - idx)  # (peg, disks_above)
    score = 0.0
    for d in range(n_disks, 0, -1):
        p, above = pos[d]
        if p != "C":
            score += (1 << min(d - 1, 10)) + 0.5 * above
    return score


def _apply_tuple_move(pegs: dict[str, tuple[int, ...]], src: str, dst: str) -> dict[str, tuple[int, ...]]:
    d = pegs[src][-1]
    out = dict(pegs)
    out[src] = pegs[src][:-1]
    out[dst] = pegs[dst] + (d,)
    return out


def _legal_moves_from_pegs(pegs: dict[str, tuple[int, ...]]) -> list[tuple[str, str]]:
    out = []
    for s in PEGS:
        if not pegs[s]:
            continue
        ts = pegs[s][-1]
        for d in PEGS:
            if d == s:
                continue
            if not pegs[d] or pegs[d][-1] > ts:
                out.append((s, d))
    return out


def _beam_next_move(view, width: int = 8, depth: int = 4) -> tuple[str, str]:
    pegs0 = view.pegs()
    n = view.n_disks()
    legal0 = list(view.legal_moves())
    if len(legal0) == 1:
        return legal0[0]
    frontier: list[tuple[float, dict[str, tuple[int, ...]], tuple[str, str]]] = []
    for mv in legal0:
        p1 = _apply_tuple_move(pegs0, mv[0], mv[1])
        if len(p1["C"]) == n:
            return mv
        frontier.append((_hanoi_heuristic(p1, n), p1, mv))
    frontier.sort(key=lambda x: x[0])
    frontier = frontier[:width]
    for _ in range(depth - 1):
        nxt = []
        for _, p_cur, first_mv in frontier:
            for mv in _legal_moves_from_pegs(p_cur):
                p2 = _apply_tuple_move(p_cur, mv[0], mv[1])
                if len(p2["C"]) == n:
                    return first_mv
                nxt.append((_hanoi_heuristic(p2, n), p2, first_mv))
        if not nxt:
            break
        nxt.sort(key=lambda x: x[0])
        frontier = nxt[:width]
    return frontier[0][2]


def _extract_features(pegs: dict[str, tuple[int, ...]], n: int, src: str, dst: str) -> np.ndarray:
    """14-dim size-invariant relational features for a candidate Hanoi move (src -> dst)."""
    disk = pegs[src][-1]
    after = _apply_tuple_move(pegs, src, dst)
    # Largest misplaced disk before move
    pos = {d: p for p, stk in pegs.items() for d in stk}
    largest_mis = 0
    for d in range(n, 0, -1):
        if pos[d] != "C":
            largest_mis = d
            break
    # Count disks currently correctly seated at bottom of C
    seated_before = 0
    for idx, d in enumerate(pegs["C"]):
        if d == n - idx:
            seated_before += 1
        else:
            break
    seated_after = 0
    for idx, d in enumerate(after["C"]):
        if d == n - idx:
            seated_after += 1
        else:
            break
    # Is moving disk == largest misplaced disk?
    is_lm = 1.0 if disk == largest_mis else 0.0
    to_c = 1.0 if dst == "C" else 0.0
    from_c = 1.0 if src == "C" else 0.0
    is_disk1 = 1.0 if disk == 1 else 0.0
    is_small = 1.0 if disk <= max(1, n // 2) else 0.0
    lm_peg = pos.get(largest_mis, "C")
    uncovers_lm = 1.0 if (largest_mis > 0 and src == lm_peg and disk < largest_mis) else 0.0
    blocks_c_for_lm = 1.0 if (largest_mis > 0 and dst == "C" and disk < largest_mis) else 0.0
    dst_empty = 1.0 if not pegs[dst] else 0.0
    parity_match = 1.0 if (disk % 2 == (n % 2)) else 0.0
    # Recursive sub-target match (top-down exact-parity directional signal without d* oracle)
    cur_t = "C"
    for d in range(n, disk, -1):
        if pos[d] != cur_t:
            cur_t = next(x for x in PEGS if x != pos[d] and x != cur_t)
    moves_to_subtarget = 1.0 if dst == cur_t else 0.0
    leaves_subtarget = 1.0 if src == cur_t else 0.0
    return np.array([
        1.0,
        is_lm,
        to_c,
        from_c,
        is_disk1,
        is_small,
        uncovers_lm,
        blocks_c_for_lm,
        dst_empty,
        parity_match,
        float(seated_after - seated_before),
        moves_to_subtarget,
        leaves_subtarget,
        float(disk) / float(n),
    ], dtype=float)


def _poly2(x: np.ndarray) -> np.ndarray:
    # Select key pairwise interactions (14 + 36 = 50 dims)
    key_idx = [1, 2, 3, 5, 6, 7, 10, 11, 12]
    prods = []
    for i in range(len(key_idx)):
        for j in range(i + 1, len(key_idx)):
            prods.append(x[key_idx[i]] * x[key_idx[j]])
    return np.concatenate([x, np.array(prods, dtype=float)])


def _train_td_linear(train_seed: int, poly2: bool = False, episodes: int = 800) -> np.ndarray:
    rng = random.Random(train_seed)
    dim = 50 if poly2 else 14
    w = np.zeros(dim, dtype=float)
    lr = 0.04
    gamma = 0.95
    for ep in range(episodes):
        n = rng.choice([3, 4])
        model = HanoiModel(n_disks=n, random_start=True, seed=50000 + train_seed * 1000 + ep)
        view = model.read_view()
        eps = max(0.05, 0.35 * (1.0 - ep / episodes))
        last_phi = None
        while not view.is_terminated():
            pegs = view.pegs()
            legal = list(view.legal_moves())
            phis = [(_poly2(_extract_features(pegs, n, s, d)) if poly2 else _extract_features(pegs, n, s, d)) for s, d in legal]
            if rng.random() < eps:
                ci = rng.randrange(len(legal))
            else:
                scores = [float(np.dot(w, p)) for p in phis]
                ci = int(np.argmax(scores))
            s, d = legal[ci]
            phi = phis[ci]
            cap, _ = model.mint_disk_cap(owner="td")
            res = cap.move(s, d)
            r = 10.0 if res.solved else (0.5 * (res.optimal_dist_before - res.optimal_dist_after) - 0.05)
            if last_phi is not None:
                v_next = 0.0 if res.terminated else max(float(np.dot(w, p)) for p in phis)
                td_err = r + gamma * v_next - float(np.dot(w, last_phi))
                w += lr * max(-5.0, min(5.0, td_err)) * last_phi
            last_phi = phi
    return w


def _train_hayek_hanoi(train_seed: int, intermediate_reward: bool, episodes: int = 1000) -> dict[str, float]:
    """TD-calibrated 6-rule small-disk vs. large-disk Hayek market for Hanoi."""
    rng = random.Random(train_seed)
    # 6 candidate rules (2 optimal subtarget rules + 4 distractor rules)
    rules = [
        "small_to_subtarget",
        "large_to_subtarget",
        "small_to_c",
        "large_to_c",
        "small_random",
        "large_random",
    ]
    val = {r: 1.0 for r in rules}
    lr = 0.08
    gamma = 0.95
    for ep in range(episodes):
        n = rng.choice([3, 4])
        split = max(1, n // 2)
        small = frozenset(range(1, split + 1))
        large = frozenset(range(split + 1, n + 1))
        model = HanoiModel(n_disks=n, random_start=True, seed=60000 + train_seed * 1000 + ep)
        view = model.read_view()
        eps = max(0.05, 0.30 * (1.0 - ep / episodes))
        prev_rule = None
        while not view.is_terminated():
            pegs = view.pegs()
            legal = list(view.legal_moves())
            pos = {d: p for p, stk in pegs.items() for d in stk}
            # Compute subtarget for each legal top disk
            cands: list[tuple[str, tuple[str, str]]] = []
            for s, d in legal:
                dk = pegs[s][-1]
                cur_t = "C"
                for dd in range(n, dk, -1):
                    if pos[dd] != cur_t:
                        cur_t = next(x for x in PEGS if x != pos[dd] and x != cur_t)
                is_sm = dk in small
                if d == cur_t:
                    cands.append(("small_to_subtarget" if is_sm else "large_to_subtarget", (s, d)))
                if d == "C":
                    cands.append(("small_to_c" if is_sm else "large_to_c", (s, d)))
                cands.append(("small_random" if is_sm else "large_random", (s, d)))
            if rng.random() < eps:
                rname, mv = rng.choice(cands)
            else:
                rname, mv = max(cands, key=lambda x: val[x[0]] + rng.random() * 1e-6)
            cap, _ = model.mint_disk_cap(allowed_disks=small if rname.startswith("small") else large, owner=rname)
            res = cap.move(mv[0], mv[1])
            rew = (10.0 if res.solved else 0.0) + (
                0.5 * (res.optimal_dist_before - res.optimal_dist_after) if intermediate_reward else 0.0
            )
            if prev_rule is not None:
                v_next = 0.0 if res.terminated else val[rname]
                val[prev_rule] += lr * (rew + gamma * v_next - val[prev_rule])
            prev_rule = rname
    return val


def _eval_episode(method: str, n: int, seed: int, train_seed: int, params: Any) -> dict[str, Any]:
    model = HanoiModel(n_disks=n, random_start=True, seed=seed)
    opt = model.initial_optimal_distance
    view = model.read_view()
    split = max(1, n // 2)
    small = frozenset(range(1, split + 1))
    large = frozenset(range(split + 1, n + 1))

    if method == "native-rule":
        NativeHanoiSolver.solve(model)
    elif method == "beam-search-w8":
        cap, _ = model.mint_disk_cap(owner="beam")
        while not view.is_terminated():
            s, d = _beam_next_move(view, width=8, depth=4)
            cap.move(s, d)
    elif method in ("td-linear-rl", "td-linear-poly2"):
        w = params
        poly2 = (method == "td-linear-poly2")
        cap, _ = model.mint_disk_cap(owner=method)
        while not view.is_terminated():
            pegs = view.pegs()
            legal = list(view.legal_moves())
            phis = [(_poly2(_extract_features(pegs, n, s, d)) if poly2 else _extract_features(pegs, n, s, d)) for s, d in legal]
            ci = int(np.argmax([float(np.dot(w, p)) for p in phis]))
            s, d = legal[ci]
            cap.move(s, d)
    elif method.startswith("baum-hayek-ablation"):
        val = params
        while not view.is_terminated():
            pegs = view.pegs()
            legal = list(view.legal_moves())
            pos = {d: p for p, stk in pegs.items() for d in stk}
            cands = []
            for s, d in legal:
                dk = pegs[s][-1]
                cur_t = "C"
                for dd in range(n, dk, -1):
                    if pos[dd] != cur_t:
                        cur_t = next(x for x in PEGS if x != pos[dd] and x != cur_t)
                is_sm = dk in small
                if d == cur_t:
                    cands.append(("small_to_subtarget" if is_sm else "large_to_subtarget", (s, d)))
                if d == "C":
                    cands.append(("small_to_c" if is_sm else "large_to_c", (s, d)))
                cands.append(("small_random" if is_sm else "large_random", (s, d)))
            rname, mv = max(cands, key=lambda x: val[x[0]])
            cap, _ = model.mint_disk_cap(allowed_disks=small if rname.startswith("small") else large, owner=rname)
            cap.move(mv[0], mv[1])

    f_dist = view.optimal_distance()
    return {
        "domain": "hanoi",
        "model": "non-llm-local",
        "arm": method,
        "train_seed": train_seed,
        "seed": seed,
        "n_size": n,
        "solved": model.solved,
        "moves_used": model.moves_used,
        "optimal_moves": opt,
        "optimality_ratio": (model.moves_used / opt) if (model.solved and opt > 0) else None,
        "final_optimal_dist": f_dist,
        "settled_usd": 0.0,
    }


def main() -> int:
    out_dir = pathlib.Path("tmp/hayek_teams/config2_hanoi_study/non_llm_controls")
    out_dir.mkdir(parents=True, exist_ok=True)
    methods_cfg = [
        ("native-rule", [0], lambda ts: None),
        ("beam-search-w8", [0], lambda ts: None),
        ("baum-hayek-ablation-interm", TRAIN_SEEDS, lambda ts: _train_hayek_hanoi(ts, True)),
        ("baum-hayek-ablation-terminal", TRAIN_SEEDS, lambda ts: _train_hayek_hanoi(ts, False)),
        ("td-linear-rl", TRAIN_SEEDS, lambda ts: _train_td_linear(ts, poly2=False)),
        ("td-linear-poly2", TRAIN_SEEDS, lambda ts: _train_td_linear(ts, poly2=True)),
    ]
    summary: dict[str, Any] = {
        "domain": "hanoi",
        "sizes": SIZES,
        "n_test_seeds": len(TEST_SEEDS),
        "train_seeds": TRAIN_SEEDS,
        "timings_s": {},
        "methods": {},
    }
    for mname, tseeds, trainer in methods_cfg:
        t0 = time.monotonic()
        rows: list[dict[str, Any]] = []
        for ts in tseeds:
            params = trainer(ts)
            for n in SIZES:
                for seed in TEST_SEEDS:
                    rows.append(_eval_episode(mname, n, seed, ts, params))
        elapsed = round(time.monotonic() - t0, 3)
        summary["timings_s"][mname] = elapsed
        (out_dir / f"{mname}.jsonl").write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")

        by_n: dict[str, Any] = {}
        ood_rows = [r for r in rows if r["n_size"] >= 5]
        for n in SIZES:
            sub = [r for r in rows if r["n_size"] == n]
            sol = [r for r in sub if r["solved"]]
            ratios = [r["optimality_ratio"] for r in sol if r["optimality_ratio"] is not None]
            by_n[str(n)] = {
                "episodes": len(sub),
                "solved": len(sol),
                "solve_rate": len(sol) / len(sub),
                "mean_ratio_vs_optimal": (sum(ratios) / len(ratios)) if ratios else None,
            }
        ood_sol = [r for r in ood_rows if r["solved"]]
        ood_ratios = [r["optimality_ratio"] for r in ood_sol if r["optimality_ratio"] is not None]
        summary["methods"][mname] = {
            "ood_episodes": len(ood_rows),
            "ood_solved": len(ood_sol),
            "ood_solve_rate": len(ood_sol) / len(ood_rows),
            "ood_mean_ratio_vs_optimal": (sum(ood_ratios) / len(ood_ratios)) if ood_ratios else None,
            "by_n": by_n,
        }
        print(f"[hanoi non-llm] {mname:30s} OOD(n=5..7)={len(ood_sol)}/{len(ood_rows)} ({100*len(ood_sol)/len(ood_rows):.1f}%) ratio={summary['methods'][mname]['ood_mean_ratio_vs_optimal']} ({elapsed:.2f}s)")

    (out_dir / "SUMMARY.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
