"""Faithful CPU replication of Baum (1999) Table 1 (Hayek1 with Curriculum, Rent & Stage-50 Test).

Replicates the experimental structure of:
    Baum, E. B. (1999). "Toward a Model of Intelligence as an Economy of Agents."
    Machine Learning 35(2): 155-185, Section 4.1, Table 1 (p. 171).

Key mechanisms faithful to Baum (1999):
  * Zero pre-seeded solution rules: agents are random conjunctive condition-action rules
    over relational `Topi`-style predicates (`mismatch`, `top2_match`, `top3_match`,
    `d2_le_d3`, `s2_le_s3`, `needed_in2`).
  * Stage curriculum: Stage `i` has `i + 2` blocks (starting at Stage 1 = 3 blocks);
    advances to Stage `i + 1` once the rolling solve rate over the last 200 instances
    reaches >= 95%.
  * Strict Baum property-rights auction: winning bidder pays its bid to `prev_owner`,
    receives external reward (terminal solve + optional intermediate progress), and
    updates its bid toward realized value.
  * Per-episode Rent (`rent in {0.05, 0.5}`) + bankruptcy culling (`wealth < 0`) +
    novel rule insertion (optionally gated by Baum's anti-cherrypicking failure flag).
  * Frozen zero-shot evaluation on **Stage 50 (`n = 52` blocks, `max_moves = 1000`)**
    (exact Baum Table 1 metric) AND on our exact study sizes `n in {7, 11, 15, 21, 27, 33}`
    (`seeds 10001..10075`).
"""
from __future__ import annotations

import argparse
import json
import pathlib
import random
import time
from collections import deque
from dataclasses import dataclass
from typing import Any

from models.blocks_world import BlocksWorldModel, NativeBlocksWorldSolver
from experiments.hayek_teams.non_llm_controls import ALL_MOVES, relational_predicates


@dataclass
class HayekAgent:
    """One symbolic condition-action agent in Baum's (1999) Hayek1 economy."""

    agent_id: int
    pattern: tuple[int, ...]  # -1=wildcard, 0=False, 1=True over 6 relational predicates
    action: tuple[int, int]
    bid: float
    wealth: float
    peak_wealth: float = 0.0

    def matches(self, preds: tuple[bool, ...]) -> bool:
        for pat, val in zip(self.pattern, preds):
            if pat == 0 and val:
                return False
            if pat == 1 and not val:
                return False
        return True


def _make_random_agent(agent_id: int, rng: random.Random, *, p_wild: float = 0.45) -> HayekAgent:
    pat = tuple(-1 if rng.random() < p_wild else rng.choice((0, 1)) for _ in range(6))
    return HayekAgent(
        agent_id=agent_id,
        pattern=pat,
        action=rng.choice(ALL_MOVES),
        bid=rng.uniform(0.5, 4.0),
        wealth=25.0,
        peak_wealth=25.0,
    )


def _mutate_agent(parent: HayekAgent, agent_id: int, rng: random.Random) -> HayekAgent:
    pat = list(parent.pattern)
    idx = rng.randrange(len(pat))
    pat[idx] = rng.choice((-1, 0, 1))
    act = rng.choice(ALL_MOVES) if rng.random() < 0.25 else parent.action
    return HayekAgent(
        agent_id=agent_id,
        pattern=tuple(pat),
        action=act,
        bid=max(0.2, parent.bid * rng.uniform(0.85, 1.15)),
        wealth=20.0,
        peak_wealth=20.0,
    )


def run_baum_hayek1_run(
    run_id: int,
    *,
    rent: float = 0.5,
    anti_cherrypick: bool = False,
    intermediate_reward: bool = True,
    max_instances: int = 25000,
    max_pop: int = 120,
    stage50_eval_eps: int = 100,
) -> dict[str, Any]:
    """Run one full Baum (1999) curriculum run and evaluate frozen on Stage 50 (n=52) + study sizes."""
    t0 = time.perf_counter()
    rng = random.Random(1000 + run_id * 37)
    next_id = 0

    pop: list[HayekAgent] = []
    for _ in range(40):
        pop.append(_make_random_agent(next_id, rng))
        next_id += 1

    stage = 1  # Stage i -> n = i + 2 blocks (Stage 1 = 3 blocks)
    rolling = deque(maxlen=200)
    insert_flag = 1  # Baum footnote 13 anti-cherrypicking flag
    best_stage = 1
    best_snapshot: list[HayekAgent] = []
    lr = 0.08

    for inst in range(1, max_instances + 1):
        n_blocks = stage + 2
        m = BlocksWorldModel(n_blocks=n_blocks, max_moves=min(300, max(100, 6 * n_blocks)), seed=900000 + run_id * 100000 + inst)
        prev: HayekAgent | None = None
        prev_bid = 0.0
        prev_rew = 0.0
        eps_ex = 0.03

        while not m.terminated:
            preds = relational_predicates(m)
            elig = [a for a in pop if a.wealth > 0.0 and a.matches(preds) and m._stacks[a.action[0]]]
            if not elig:
                break
            winner = rng.choice(elig) if rng.random() < eps_ex else max(elig, key=lambda a: a.bid)
            b = min(winner.wealth, max(0.05, winner.bid))
            winner.wealth -= b
            if prev is not None:
                prev.wealth += b
                prev.peak_wealth = max(prev.peak_wealth, prev.wealth)
                # Modified Holland / Baum bid calibration toward realized value
                prev.bid = max(0.05, prev.bid + lr * ((prev_rew + 0.95 * b) - prev_bid))
            res = m._apply_move(*winner.action)
            rew = (100.0 if res.solved else 0.0) + (
                8.0 * (res.prefix_after - res.prefix_before) if intermediate_reward else 0.0
            )
            winner.wealth += rew
            winner.peak_wealth = max(winner.peak_wealth, winner.wealth)
            if m.terminated:
                winner.bid = max(0.05, winner.bid + lr * (rew - b))
            prev, prev_bid, prev_rew = winner, b, rew

        rolling.append(1 if m.solved else 0)

        # Rent deduction & bankruptcy culling
        established_died = False
        survivors: list[HayekAgent] = []
        for a in pop:
            a.wealth -= rent
            if a.wealth >= 0.0:
                survivors.append(a)
            elif a.peak_wealth > 50.0:
                established_died = True
        pop = survivors

        # Anti-cherrypicking flag (Baum 1999 footnote 13)
        if not m.solved and not established_died:
            insert_flag = 200

        # Periodic novel agent insertion (mutation of wealthy agents + fresh random rules)
        can_insert = (not anti_cherrypick) or (insert_flag > 0)
        if inst % 10 == 0 and can_insert and len(pop) < max_pop:
            pop.sort(key=lambda a: a.wealth, reverse=True)
            for _ in range(2):
                if len(pop) >= max_pop:
                    break
                if pop and rng.random() < 0.65:
                    parent = rng.choice(pop[: max(1, min(15, len(pop)))])
                    pop.append(_mutate_agent(parent, next_id, rng))
                else:
                    pop.append(_make_random_agent(next_id, rng))
                next_id += 1
            if anti_cherrypick and insert_flag > 0:
                insert_flag -= 1

        # Keep economy alive if everyone goes bankrupt early
        if len(pop) < 12:
            while len(pop) < 30:
                pop.append(_make_random_agent(next_id, rng))
                next_id += 1

        # Stage advancement (>= 95% over last 200 instances)
        if len(rolling) == 200 and sum(rolling) >= 190:
            if stage >= best_stage:
                best_stage = stage
                best_snapshot = [
                    HayekAgent(a.agent_id, a.pattern, a.action, a.bid, a.wealth, a.peak_wealth)
                    for a in pop
                    if a.wealth > 0.0
                ]
            stage += 1
            rolling.clear()
            if stage >= 50:
                break

    if not best_snapshot:
        best_snapshot = [
            HayekAgent(a.agent_id, a.pattern, a.action, a.bid, a.wealth, a.peak_wealth)
            for a in pop
            if a.wealth > 0.0
        ]

    # Frozen zero-shot evaluation on Stage 50 (n = 52 blocks, max_moves = 1000) — exact Baum Table 1!
    s50_solved = 0
    s50_steps: list[int] = []
    active_ids: set[int] = set()
    for ev in range(stage50_eval_eps):
        m50 = BlocksWorldModel(n_blocks=52, max_moves=1000, seed=770000 + ev)
        while not m50.terminated:
            preds = relational_predicates(m50)
            elig = [a for a in best_snapshot if a.matches(preds) and m50._stacks[a.action[0]]]
            if not elig:
                break
            w = max(elig, key=lambda a: a.bid)
            active_ids.add(w.agent_id)
            m50._apply_move(*w.action)
        if m50.solved:
            s50_solved += 1
            s50_steps.append(m50.moves_used)

    # Also evaluate frozen on exact study seeds (10001..10075, n in {7, 11, 15, 21, 27, 33})
    study_rates: dict[str, float] = {}
    for n in (7, 11, 15, 21, 27, 33):
        ok = 0
        for s in range(10001, 10076):
            ms = BlocksWorldModel(n_blocks=n, seed=s)
            while not ms.terminated:
                preds = relational_predicates(ms)
                elig = [a for a in best_snapshot if a.matches(preds) and ms._stacks[a.action[0]]]
                if not elig:
                    break
                w = max(elig, key=lambda a: a.bid)
                ms._apply_move(*w.action)
            ok += int(ms.solved)
        study_rates[str(n)] = round(ok / 75.0, 4)

    return {
        "run_id": run_id,
        "rent": rent,
        "anti_cherrypick": anti_cherrypick,
        "intermediate_reward": intermediate_reward,
        "final_stage": stage,
        "stage50_solve_pct": round(100.0 * s50_solved / stage50_eval_eps, 1),
        "stage50_mean_steps": round(sum(s50_steps) / len(s50_steps), 1) if s50_steps else None,
        "active_agents": len(active_ids),
        "training_instances": inst,
        "elapsed_s": round(time.perf_counter() - t0, 2),
        "study_solve_rates": study_rates,
    }


def main() -> None:
    ap = argparse.ArgumentParser(description="Replicate Baum (1999) Table 1 on local CPU.")
    ap.add_argument("--out", type=pathlib.Path, default=pathlib.Path("tmp/hayek_teams/config1_study/non_llm_controls/baum_1999_table1.json"))
    ap.add_argument("--max-instances", type=int, default=20000)
    args = ap.parse_args()

    configs = [
        ("Rent = 0.05", 0.05, False, True, [1, 2, 3]),
        ("Rent = 0.50", 0.50, False, True, [4, 5, 6]),
        ("Rent = 0.50 + Anti-Cherrypick", 0.50, True, True, [7, 8, 9]),
        ("Rent = 0.05 (Terminal-Only, No Interm.)", 0.05, False, False, [10, 11, 12]),
    ]
    results: list[dict[str, Any]] = []
    for label, rent, acp, interm, rids in configs:
        print(f"\n=== {label} ===", flush=True)
        for rid in rids:
            rec = run_baum_hayek1_run(
                rid,
                rent=rent,
                anti_cherrypick=acp,
                intermediate_reward=interm,
                max_instances=args.max_instances,
            )
            rec["regime"] = label
            results.append(rec)
            print(
                f"  Run {rid:2d}: stage={rec['final_stage']:2d} | stage50={rec['stage50_solve_pct']:5.1f}% "
                f"(steps={str(rec['stage50_mean_steps']):>5s}) | active={rec['active_agents']:2d} | "
                f"inst={rec['training_instances']:5d} ({rec['elapsed_s']:.1f}s) | "
                f"study n=33: {rec['study_solve_rates']['33']*100:5.1f}%",
                flush=True,
            )

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps({"results": results}, indent=2) + "\n", encoding="utf-8")
    print(f"\nSaved Baum (1999) Table 1 replication -> {args.out}")


if __name__ == "__main__":
    main()
