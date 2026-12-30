"""Local CPU/GPU non-LLM algorithmic controls for Baum's 4-Stack Blocks World.

Evaluates zero-API-cost ($0.00) algorithmic controls on the exact same paired test seeds
(`10001..10075` across `n in {7, 11, 15, 21, 27, 33}`) as the live LLM scaling study:

Symbolic / Search Controls (zero training):
  * `native-rule`                  : Deterministic O(n) greedy baseline (`Move Ratio = 1.00x`).
  * `beam-search-w8`               : Width-8 heuristic beam search (CPU).

Learned Controls (trained exclusively on `n in {4, 5, 6, 7}`, disjoint seeds `50000+`,
multi-seed across 5 training seeds; `n = 7` is in-distribution, `n in {11..33}` is OOD):
  * `baum-hayek-ablation-terminal` : 18-rule fixed-pool Hayek credit-assignment ablation
                                     with Baum's terminal-only reward (+100 on solve).
  * `baum-hayek-ablation-interm`   : Same 18-rule pool with +10 intermediate prefix reward
                                     (replicates Baum 1999 reward-hacking cycle).
  * `baum-hayek-evo`               : Evolutionary Hayek rule economy starting from random
                                     conjunctive condition-action rules (zero pre-seeded
                                     solution rules) with living tax, bankruptcy culling,
                                     and mutation/reproduction of wealthy rules.
  * `td-linear-rl`                 : First-order linear TD Q-learning (24 relational dims).
  * `td-linear-poly2`              : Pairwise-interaction linear TD Q-learning (56 dims).
  * `dqn-stabilized`               : Target-network 2-layer MLP DQN (Huber loss, replay).

All learned controls use size-invariant relational features (distinct from the raw text
stacks provided to LLM arms); outputs are written in the same JSONL schema under
`<out-root>/non_llm_controls/` for side-by-side reporting in `analyze_config1.py`.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import random
import time
from dataclasses import dataclass
from typing import Any, Callable

import numpy as np

from models.blocks_world import BlocksWorldModel, NativeBlocksWorldSolver

ALL_MOVES: tuple[tuple[int, int], ...] = (
    (1, 2),
    (1, 3),
    (2, 1),
    (2, 3),
    (3, 1),
    (3, 2),
)
DEFAULT_SIZES: tuple[int, ...] = (7, 11, 15, 21, 27, 33)
DEFAULT_TEST_SEEDS: tuple[int, ...] = tuple(range(10001, 10076))
DEFAULT_TRAIN_SEEDS: tuple[int, ...] = (42, 43, 44, 45, 46)


# ---------------------------------------------------------------------------
# Size-invariant relational feature extractors
# ---------------------------------------------------------------------------

def relational_predicates(m: BlocksWorldModel) -> tuple[bool, bool, bool, bool, bool, bool]:
    """Six core boolean predicates capturing Blocks World relational structure:
      0: mismatch   (len(s1) > matched_prefix)
      1: top2_match (needed block is on top of Stack 2)
      2: top3_match (needed block is on top of Stack 3)
      3: d2_le_d3   (needed block is shallower or equal in Stack 2 vs Stack 3)
      4: s2_le_s3   (len(Stack 2) <= len(Stack 3))
      5: needed_in2 (needed block exists anywhere in Stack 2)
    """
    s0, s1, s2, s3 = m._stacks[0], m._stacks[1], m._stacks[2], m._stacks[3]
    k = m.matched_prefix_len()
    n = m.n_blocks
    mismatch = len(s1) > k
    needed = s0[k] if k < n else None
    top2 = bool(needed and s2 and s2[-1] == needed)
    top3 = bool(needed and s3 and s3[-1] == needed)
    d2 = next((d for d, b in enumerate(reversed(s2)) if b == needed), 999) if needed else 999
    d3 = next((d for d, b in enumerate(reversed(s3)) if b == needed), 999) if needed else 999
    return (mismatch, top2, top3, d2 <= d3, len(s2) <= len(s3), d2 < 999)


def state_features_24(m: BlocksWorldModel) -> np.ndarray:
    """24-dim size-invariant relational feature vector."""
    s0, s1, s2, s3 = m._stacks[0], m._stacks[1], m._stacks[2], m._stacks[3]
    k = m.matched_prefix_len()
    n = m.n_blocks
    mismatch = 1.0 if len(s1) > k else 0.0
    needed = s0[k] if k < n else None
    top2_match = 1.0 if (needed and s2 and s2[-1] == needed) else 0.0
    top3_match = 1.0 if (needed and s3 and s3[-1] == needed) else 0.0

    def _depth(stk: list[str]) -> float:
        if not needed:
            return 1.0
        for d, b in enumerate(reversed(stk)):
            if b == needed:
                return d / max(1, len(stk))
        return 1.0

    d2, d3 = _depth(s2), _depth(s3)
    in2 = 1.0 if (needed and needed in s2) else 0.0
    in3 = 1.0 if (needed and needed in s3) else 0.0
    s2_shorter = 1.0 if len(s2) <= len(s3) else 0.0
    legal = [1.0 if m._stacks[s] else 0.0 for s, _ in ALL_MOVES]
    return np.array(
        [
            mismatch,
            top2_match,
            top3_match,
            d2,
            d3,
            in2,
            in3,
            s2_shorter,
            1.0 if (in2 and (not in3 or d2 <= d3)) else 0.0,
            1.0 if (in3 and (not in2 or d3 < d2)) else 0.0,
            k / n,
            len(s1) / n,
            len(s2) / n,
            len(s3) / n,
            1.0 if (not mismatch and top2_match) else 0.0,
            1.0 if (not mismatch and top3_match) else 0.0,
            *legal,
            1.0,
            0.0,
        ],
        dtype=np.float32,
    )


def poly2_features_56(phi24: np.ndarray) -> np.ndarray:
    """10 core relational features + all 45 pairwise products + bias = 56 dims."""
    core = phi24[:10]
    prods = [core[i] * core[j] for i in range(10) for j in range(i + 1, 10)]
    return np.concatenate([core, prods, [1.0]]).astype(np.float64)


# ---------------------------------------------------------------------------
# 1. Beam Search (width = 8, zero training)
# ---------------------------------------------------------------------------

def solve_beam_search(n_blocks: int, seed: int, width: int = 8) -> tuple[bool, int, int]:
    """Heuristic beam search on (matched_prefix, -mismatch, -balance)."""
    m = BlocksWorldModel(n_blocks=n_blocks, seed=seed)
    target = tuple(m._stacks[0])

    def _score(stks: tuple[tuple[str, ...], tuple[str, ...], tuple[str, ...]]) -> tuple[int, int]:
        s1, s2, s3 = stks
        k = 0
        for a, b in zip(target, s1):
            if a == b:
                k += 1
            else:
                break
        mismatch = len(s1) - k
        return (k * 100 - mismatch * 15, -abs(len(s2) - len(s3)))

    init = (tuple(m._stacks[1]), tuple(m._stacks[2]), tuple(m._stacks[3]))
    beam: list[tuple[tuple[int, int], int, tuple[tuple[str, ...], tuple[str, ...], tuple[str, ...]]]] = [
        (_score(init), 0, init)
    ]
    seen = {init}
    best_pref = m.matched_prefix_len()
    for step in range(1, m.max_moves + 1):
        nxt = []
        for _, _, stks in beam:
            for s, d in ALL_MOVES:
                if not stks[s - 1]:
                    continue
                ls = [list(x) for x in stks]
                blk = ls[s - 1].pop()
                ls[d - 1].append(blk)
                ns = (tuple(ls[0]), tuple(ls[1]), tuple(ls[2]))
                if ns[0] == target:
                    return True, step, n_blocks
                if ns not in seen:
                    seen.add(ns)
                    sc = _score(ns)
                    best_pref = max(best_pref, sc[0] // 100)
                    nxt.append((sc, step, ns))
        if not nxt:
            return False, step, best_pref
        nxt.sort(key=lambda x: x[0], reverse=True)
        beam = nxt[:width]
    return False, m.max_moves, best_pref


# ---------------------------------------------------------------------------
# 2. Fixed-Pool Baum (1999) Credit-Assignment Ablation (Terminal vs. Interm.)
# ---------------------------------------------------------------------------

def _fixed_pool_rules(m: BlocksWorldModel) -> list[tuple[str, bool, tuple[int, int]]]:
    s0, s1, s2, s3 = m._stacks[0], m._stacks[1], m._stacks[2], m._stacks[3]
    k = m.matched_prefix_len()
    needed = s0[k] if k < m.n_blocks else None
    mismatch = len(s1) > k
    d2 = next((d for d, b in enumerate(reversed(s2)) if b == needed), 999) if needed else 999
    d3 = next((d for d, b in enumerate(reversed(s3)) if b == needed), 999) if needed else 999
    return [
        ("place_2_1_exact", (not mismatch) and d2 == 0, (2, 1)),
        ("place_3_1_exact", (not mismatch) and d3 == 0, (3, 1)),
        ("clear_1_2_short", mismatch and len(s2) <= len(s3), (1, 2)),
        ("clear_1_3_short", mismatch and len(s3) < len(s2), (1, 3)),
        ("excav_2_3_shallow", (not mismatch) and 0 < d2 <= d3 and len(s2) > 0, (2, 3)),
        ("excav_3_2_shallow", (not mismatch) and 0 < d3 < d2 and len(s3) > 0, (3, 2)),
        ("bad_place_2_1_any", len(s2) > 0, (2, 1)),
        ("bad_place_3_1_any", len(s3) > 0, (3, 1)),
        ("bad_clear_1_2_any", len(s1) > 0, (1, 2)),
        ("bad_clear_1_3_any", len(s1) > 0, (1, 3)),
        ("bad_shuffle_2_3", len(s2) > 0, (2, 3)),
        ("bad_shuffle_3_2", len(s3) > 0, (3, 2)),
        ("bad_place_2_1_mismatch", mismatch and len(s2) > 0, (2, 1)),
        ("bad_place_3_1_mismatch", mismatch and len(s3) > 0, (3, 1)),
        ("bad_deep_2_3", (not mismatch) and d2 > d3 and len(s2) > 0, (2, 3)),
        ("bad_deep_3_2", (not mismatch) and d3 > d2 and len(s3) > 0, (3, 2)),
        ("bad_unmatched_2_1", (not mismatch) and d2 > 0 and len(s2) > 0, (2, 1)),
        ("bad_unmatched_3_1", (not mismatch) and d3 > 0 and len(s3) > 0, (3, 1)),
    ]


def train_baum_fixed_pool(
    train_seed: int,
    *,
    intermediate_reward: bool,
    episodes: int = 2000,
) -> Callable[[BlocksWorldModel], tuple[int, int] | None]:
    rng = random.Random(train_seed)
    n_rules = 18
    wealth = [100.0] * n_rules
    bid_val = [rng.uniform(1.0, 5.0) for _ in range(n_rules)]
    alive = [True] * n_rules
    lr = 0.08
    for ep in range(episodes):
        m = BlocksWorldModel(n_blocks=rng.choice([4, 5, 6, 7]), seed=50000 + train_seed * 10000 + ep)
        prev: int | None = None
        prev_bid = 0.0
        prev_rew = 0.0
        eps_ex = max(0.02, 0.30 * (1.0 - ep / episodes))
        while not m.terminated:
            conds = _fixed_pool_rules(m)
            elig = [
                (i, mv)
                for i, (_, fires, mv) in enumerate(conds)
                if alive[i] and fires and m._stacks[mv[0]] and wealth[i] >= 0.5
            ]
            if not elig:
                break
            if rng.random() < eps_ex:
                best_i, best_mv = rng.choice(elig)
            else:
                best_i, best_mv = max(elig, key=lambda x: bid_val[x[0]])
            b = min(wealth[best_i], max(0.1, bid_val[best_i]))
            wealth[best_i] -= b
            if prev is not None:
                wealth[prev] += b
                profit_prev = (prev_rew + 0.95 * b) - prev_bid
                bid_val[prev] = max(0.1, bid_val[prev] + lr * profit_prev)
            res = m._apply_move(*best_mv)
            rew = (100.0 if res.solved else 0.0) + (
                10.0 * max(0, res.prefix_after - res.prefix_before) if intermediate_reward else 0.0
            )
            wealth[best_i] += rew
            if m.terminated:
                bid_val[best_i] = max(0.1, bid_val[best_i] + lr * (rew - b))
            prev, prev_bid, prev_rew = best_i, b, rew
        for i in range(n_rules):
            if alive[i]:
                wealth[i] -= 0.1
                if wealth[i] < 1.0:
                    alive[i] = False

    frozen_bids = list(bid_val)
    frozen_alive = list(alive)

    def _policy(m: BlocksWorldModel) -> tuple[int, int] | None:
        conds = _fixed_pool_rules(m)
        elig = [(i, mv) for i, (_, fires, mv) in enumerate(conds) if frozen_alive[i] and fires and m._stacks[mv[0]]]
        if not elig:
            return None
        return max(elig, key=lambda x: frozen_bids[x[0]])[1]

    return _policy


# ---------------------------------------------------------------------------
# 3. True Evolutionary Hayek Economy (Zero Pre-Seeded Optimal Rules)
# ---------------------------------------------------------------------------

@dataclass
class EvoRule:
    """Ternary conjunctive condition over 6 relational predicates + action + economic state.
    pattern[i] in {-1 (don't care), 0 (must be False), 1 (must be True)}.
    """

    pattern: tuple[int, ...]
    action: tuple[int, int]
    bid: float
    wealth: float

    def matches(self, preds: tuple[bool, ...]) -> bool:
        for pat, val in zip(self.pattern, preds):
            if pat == 0 and val:
                return False
            if pat == 1 and not val:
                return False
        return True


def _random_evo_rule(rng: random.Random) -> EvoRule:
    pat = tuple(rng.choice((-1, -1, 0, 1)) for _ in range(6))
    return EvoRule(pattern=pat, action=rng.choice(ALL_MOVES), bid=rng.uniform(1.0, 4.0), wealth=60.0)


def _mutate_evo_rule(parent: EvoRule, rng: random.Random) -> EvoRule:
    pat = list(parent.pattern)
    idx = rng.randrange(len(pat))
    pat[idx] = rng.choice((-1, 0, 1))
    act = rng.choice(ALL_MOVES) if rng.random() < 0.20 else parent.action
    return EvoRule(
        pattern=tuple(pat),
        action=act,
        bid=max(0.5, parent.bid * rng.uniform(0.85, 1.15)),
        wealth=50.0,
    )


def train_baum_evolutionary(
    train_seed: int,
    *,
    episodes: int = 3000,
    pop_size: int = 40,
) -> Callable[[BlocksWorldModel], tuple[int, int] | None]:
    """Baum (1999) / Hayek4-style evolutionary rule synthesis with culling & reproduction."""
    rng = random.Random(train_seed)
    pop: list[EvoRule] = [_random_evo_rule(rng) for _ in range(pop_size)]
    lr = 0.08
    for ep in range(episodes):
        m = BlocksWorldModel(n_blocks=rng.choice([4, 5, 6, 7]), seed=80000 + train_seed * 10000 + ep)
        prev: EvoRule | None = None
        prev_bid = 0.0
        eps_ex = max(0.03, 0.25 * (1.0 - ep / episodes))
        while not m.terminated:
            preds = relational_predicates(m)
            elig = [r for r in pop if r.wealth >= 0.5 and r.matches(preds) and m._stacks[r.action[0]]]
            if not elig:
                break
            winner = rng.choice(elig) if rng.random() < eps_ex else max(elig, key=lambda r: r.bid)
            b = min(winner.wealth, max(0.1, winner.bid))
            winner.wealth -= b
            if prev is not None:
                prev.wealth += b
                prev.bid = max(0.1, prev.bid + lr * (0.95 * b - prev_bid))
            res = m._apply_move(*winner.action)
            rew = 100.0 if res.solved else 0.0
            winner.wealth += rew
            if m.terminated:
                winner.bid = max(0.1, winner.bid + lr * (rew - b))
            prev, prev_bid = winner, b
        # Living tax + bankruptcy culling + wealthy-rule reproduction every 20 episodes
        for r in pop:
            r.wealth -= 0.4
        if (ep + 1) % 20 == 0:
            pop = [r for r in pop if r.wealth >= 5.0]
            pop.sort(key=lambda r: r.wealth, reverse=True)
            while len(pop) < pop_size:
                if pop and rng.random() < 0.75:
                    parent = rng.choice(pop[: max(1, len(pop) // 3)])
                    if parent.wealth > 80.0:
                        parent.wealth -= 40.0
                    pop.append(_mutate_evo_rule(parent, rng))
                else:
                    pop.append(_random_evo_rule(rng))

    frozen_pop = [EvoRule(r.pattern, r.action, r.bid, r.wealth) for r in pop if r.wealth >= 10.0]

    def _policy(m: BlocksWorldModel) -> tuple[int, int] | None:
        preds = relational_predicates(m)
        elig = [r for r in frozen_pop if r.matches(preds) and m._stacks[r.action[0]]]
        if not elig:
            return None
        return max(elig, key=lambda r: r.bid).action

    return _policy


# ---------------------------------------------------------------------------
# 4. Linear TD Q-Learning (1st-order 24-dim & pairwise-interaction 56-dim)
# ---------------------------------------------------------------------------

def train_td_linear(
    train_seed: int,
    *,
    poly2: bool = False,
    episodes: int = 1500,
) -> Callable[[BlocksWorldModel], tuple[int, int] | None]:
    rng = random.Random(train_seed)
    dim = 56 if poly2 else 24
    W = np.zeros((6, dim), dtype=np.float64)
    alpha = 0.02 if poly2 else 0.05

    def _feat(m: BlocksWorldModel) -> np.ndarray:
        p24 = state_features_24(m)
        return poly2_features_56(p24) if poly2 else p24.astype(np.float64)

    for ep in range(episodes):
        m = BlocksWorldModel(n_blocks=rng.choice([4, 5, 6, 7]), seed=60000 + train_seed * 10000 + ep)
        phi = _feat(m)
        eps_t = max(0.05, 0.25 * (1.0 - ep / episodes))
        while not m.terminated:
            legal_idx = [i for i, (s, _) in enumerate(ALL_MOVES) if m._stacks[s]]
            a = rng.choice(legal_idx) if rng.random() < eps_t else max(legal_idx, key=lambda i: float(W[i] @ phi))
            res = m._apply_move(*ALL_MOVES[a])
            r = (res.prefix_after - res.prefix_before) + (10.0 if res.solved else -0.05)
            phi_next = _feat(m)
            if m.terminated:
                tgt = r
            else:
                legal_n = [i for i, (s, _) in enumerate(ALL_MOVES) if m._stacks[s]]
                tgt = r + 0.95 * max(float(W[i] @ phi_next) for i in legal_n)
            td = float(np.clip(tgt - float(W[a] @ phi), -5.0, 5.0))
            W[a] += alpha * td * phi
            phi = phi_next

    W_frozen = W.copy()

    def _policy(m: BlocksWorldModel) -> tuple[int, int] | None:
        phi = _feat(m)
        legal_idx = [i for i, (s, _) in enumerate(ALL_MOVES) if m._stacks[s]]
        if not legal_idx:
            return None
        return ALL_MOVES[max(legal_idx, key=lambda i: float(W_frozen[i] @ phi))]

    return _policy


# ---------------------------------------------------------------------------
# 5. Stabilized Target-Network DQN (CPU for single-env speed)
# ---------------------------------------------------------------------------

def train_dqn_stabilized(
    train_seed: int,
    *,
    episodes: int = 500,
    device: str = "cpu",
) -> Callable[[BlocksWorldModel], tuple[int, int] | None]:
    import torch
    import torch.nn as nn

    torch.manual_seed(train_seed)
    rng = random.Random(train_seed)
    dev = torch.device(device)

    def _make_net() -> nn.Module:
        return nn.Sequential(
            nn.Linear(24, 128),
            nn.ReLU(),
            nn.Linear(128, 128),
            nn.ReLU(),
            nn.Linear(128, 6),
        ).to(dev)

    qnet = _make_net()
    tnet = _make_net()
    tnet.load_state_dict(qnet.state_dict())
    opt = torch.optim.Adam(qnet.parameters(), lr=1.5e-3)
    loss_fn = nn.SmoothL1Loss()

    buf_s: list[np.ndarray] = []
    buf_a: list[int] = []
    buf_r: list[float] = []
    buf_ns: list[np.ndarray] = []
    buf_d: list[float] = []

    for ep in range(episodes):
        m = BlocksWorldModel(n_blocks=rng.choice([4, 5, 6, 7]), seed=70000 + train_seed * 10000 + ep)
        phi = state_features_24(m)
        eps_q = max(0.05, 0.35 * (1.0 - ep / episodes))
        while not m.terminated:
            legal_idx = [i for i, (s, _) in enumerate(ALL_MOVES) if m._stacks[s]]
            if rng.random() < eps_q:
                a = rng.choice(legal_idx)
            else:
                with torch.no_grad():
                    qs = qnet(torch.from_numpy(phi).to(dev)).cpu().numpy()
                a = max(legal_idx, key=lambda i: qs[i])
            res = m._apply_move(*ALL_MOVES[a])
            r = (res.prefix_after - res.prefix_before) + (10.0 if res.solved else -0.05)
            phi_next = state_features_24(m)
            buf_s.append(phi)
            buf_a.append(a)
            buf_r.append(r)
            buf_ns.append(phi_next)
            buf_d.append(1.0 if m.terminated else 0.0)
            if len(buf_s) > 15000:
                buf_s.pop(0)
                buf_a.pop(0)
                buf_r.pop(0)
                buf_ns.pop(0)
                buf_d.pop(0)
            phi = phi_next
        if len(buf_s) >= 128:
            for _ in range(4):
                idxs = rng.sample(range(len(buf_s)), 128)
                bs = torch.tensor(np.array([buf_s[i] for i in idxs]), device=dev)
                ba = torch.tensor([buf_a[i] for i in idxs], dtype=torch.long, device=dev)
                br = torch.tensor([buf_r[i] for i in idxs], dtype=torch.float32, device=dev)
                bns = torch.tensor(np.array([buf_ns[i] for i in idxs]), device=dev)
                bd = torch.tensor([buf_d[i] for i in idxs], dtype=torch.float32, device=dev)
                q_val = qnet(bs).gather(1, ba.unsqueeze(1)).squeeze(1)
                with torch.no_grad():
                    q_next = tnet(bns).max(1).values
                    tgt = br + 0.95 * (1.0 - bd) * q_next
                loss = loss_fn(q_val, tgt)
                opt.zero_grad()
                loss.backward()
                torch.nn.utils.clip_grad_norm_(qnet.parameters(), 5.0)
                opt.step()
        if (ep + 1) % 25 == 0:
            tnet.load_state_dict(qnet.state_dict())

    qnet.eval()

    def _policy(m: BlocksWorldModel) -> tuple[int, int] | None:
        phi = state_features_24(m)
        legal_idx = [i for i, (s, _) in enumerate(ALL_MOVES) if m._stacks[s]]
        if not legal_idx:
            return None
        with torch.no_grad():
            qs = qnet(torch.from_numpy(phi).to(dev)).cpu().numpy()
        return ALL_MOVES[max(legal_idx, key=lambda i: qs[i])]

    return _policy


# ---------------------------------------------------------------------------
# Evaluation Harness & JSONL Export
# ---------------------------------------------------------------------------

def _eval_policy(
    policy: Callable[[BlocksWorldModel], tuple[int, int] | None],
    method: str,
    train_seed: int,
    sizes: tuple[int, ...],
    test_seeds: tuple[int, ...],
    ref_moves: dict[tuple[int, int], int],
    *,
    feature_regime: str,
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for n in sizes:
        for s in test_seeds:
            m = BlocksWorldModel(n_blocks=n, seed=s)
            while not m.terminated:
                mv = policy(m)
                if mv is None:
                    break
                m._apply_move(*mv)
            opt_m = ref_moves[(n, s)]
            max_pref = max([m.matched_prefix_len()] + [max(r.prefix_before, r.prefix_after) for r in m.history])
            rows.append(
                {
                    "domain": "blocks_world",
                    "model": "non-llm-local",
                    "arm": method,
                    "train_seed": train_seed,
                    "seed": s,
                    "n_size": n,
                    "solved": m.solved,
                    "moves_used": m.moves_used,
                    "optimal_moves": opt_m,
                    "optimality_ratio": (m.moves_used / opt_m) if (m.solved and opt_m > 0) else None,
                    "max_prefix_reached": max_pref,
                    "final_prefix": m.matched_prefix_len(),
                    "feature_regime": feature_regime,
                    "settled_usd": 0.0,
                }
            )
    return rows


def run_all_controls(
    out_dir: pathlib.Path,
    *,
    sizes: tuple[int, ...] = DEFAULT_SIZES,
    test_seeds: tuple[int, ...] = DEFAULT_TEST_SEEDS,
    train_seeds: tuple[int, ...] = DEFAULT_TRAIN_SEEDS,
) -> dict[str, Any]:
    out_dir.mkdir(parents=True, exist_ok=True)
    # Precompute native-rule reference moves once for exact paired move ratios.
    ref_moves: dict[tuple[int, int], int] = {}
    native_rows: list[dict[str, Any]] = []
    for n in sizes:
        for s in test_seeds:
            m = BlocksWorldModel(n_blocks=n, seed=s)
            res = NativeBlocksWorldSolver.solve(m)
            ref_moves[(n, s)] = res.moves_used
            native_rows.append(
                {
                    "domain": "blocks_world",
                    "model": "non-llm-local",
                    "arm": "native-rule",
                    "train_seed": 0,
                    "seed": s,
                    "n_size": n,
                    "solved": res.solved,
                    "moves_used": res.moves_used,
                    "optimal_moves": res.moves_used,
                    "optimality_ratio": 1.0 if res.solved else None,
                    "max_prefix_reached": n if res.solved else m.matched_prefix_len(),
                    "final_prefix": m.matched_prefix_len(),
                    "feature_regime": "symbolic-exact",
                    "settled_usd": 0.0,
                }
            )
    (out_dir / "native-rule.jsonl").write_text(
        "\n".join(json.dumps(r) for r in native_rows) + "\n", encoding="utf-8"
    )

    # Beam search (width = 8)
    t0 = time.perf_counter()
    beam_rows: list[dict[str, Any]] = []
    for n in sizes:
        for s in test_seeds:
            ok, mv, pref = solve_beam_search(n, s, width=8)
            opt_m = ref_moves[(n, s)]
            beam_rows.append(
                {
                    "domain": "blocks_world",
                    "model": "non-llm-local",
                    "arm": "beam-search-w8",
                    "train_seed": 0,
                    "seed": s,
                    "n_size": n,
                    "solved": ok,
                    "moves_used": mv,
                    "optimal_moves": opt_m,
                    "optimality_ratio": (mv / opt_m) if (ok and opt_m > 0) else None,
                    "max_prefix_reached": pref,
                    "final_prefix": pref,
                    "feature_regime": "symbolic-search",
                    "settled_usd": 0.0,
                }
            )
    beam_s = time.perf_counter() - t0
    (out_dir / "beam-search-w8.jsonl").write_text(
        "\n".join(json.dumps(r) for r in beam_rows) + "\n", encoding="utf-8"
    )

    learned_specs: list[tuple[str, str, Callable[[int], Callable[[BlocksWorldModel], tuple[int, int] | None]]]] = [
        (
            "baum-hayek-ablation-terminal",
            "fixed-pool-relational",
            lambda ts: train_baum_fixed_pool(ts, intermediate_reward=False, episodes=2000),
        ),
        (
            "baum-hayek-ablation-interm",
            "fixed-pool-relational",
            lambda ts: train_baum_fixed_pool(ts, intermediate_reward=True, episodes=2000),
        ),
        (
            "baum-hayek-evo",
            "evo-relational-predicates",
            lambda ts: train_baum_evolutionary(ts, episodes=3000, pop_size=40),
        ),
        (
            "td-linear-rl",
            "relational-24d",
            lambda ts: train_td_linear(ts, poly2=False, episodes=1500),
        ),
        (
            "td-linear-poly2",
            "relational-poly2-56d",
            lambda ts: train_td_linear(ts, poly2=True, episodes=1500),
        ),
        (
            "dqn-stabilized",
            "relational-24d-mlp",
            lambda ts: train_dqn_stabilized(ts, episodes=500, device="cpu"),
        ),
    ]

    summary: dict[str, Any] = {
        "sizes": list(sizes),
        "n_test_seeds": len(test_seeds),
        "train_seeds": list(train_seeds),
        "timings_s": {"beam-search-w8": round(beam_s, 3)},
        "methods": {},
    }

    def _summarize(name: str, rows: list[dict[str, Any]]) -> dict[str, Any]:
        by_n: dict[str, Any] = {}
        for n in sizes:
            sub = [r for r in rows if r["n_size"] == n]
            ok = sum(1 for r in sub if r["solved"])
            ratios = [r["optimality_ratio"] for r in sub if r["optimality_ratio"] is not None]
            by_n[str(n)] = {
                "episodes": len(sub),
                "solved": ok,
                "solve_rate": round(ok / max(1, len(sub)), 4),
                "mean_ratio_vs_native": round(sum(ratios) / len(ratios), 3) if ratios else None,
            }
        ood = [r for r in rows if r["n_size"] > 7]
        ood_ok = sum(1 for r in ood if r["solved"])
        ood_ratios = [r["optimality_ratio"] for r in ood if r["optimality_ratio"] is not None]
        return {
            "by_n": by_n,
            "ood_episodes": len(ood),
            "ood_solved": ood_ok,
            "ood_solve_rate": round(ood_ok / max(1, len(ood)), 4),
            "ood_mean_ratio_vs_native": round(sum(ood_ratios) / len(ood_ratios), 3) if ood_ratios else None,
        }

    summary["methods"]["native-rule"] = _summarize("native-rule", native_rows)
    summary["methods"]["beam-search-w8"] = _summarize("beam-search-w8", beam_rows)

    for name, regime, trainer in learned_specs:
        t0 = time.perf_counter()
        all_rows: list[dict[str, Any]] = []
        for ts in train_seeds:
            pol = trainer(ts)
            all_rows.extend(_eval_policy(pol, name, ts, sizes, test_seeds, ref_moves, feature_regime=regime))
        dt = time.perf_counter() - t0
        summary["timings_s"][name] = round(dt, 3)
        summary["methods"][name] = _summarize(name, all_rows)
        (out_dir / f"{name}.jsonl").write_text(
            "\n".join(json.dumps(r) for r in all_rows) + "\n", encoding="utf-8"
        )
        m_sum = summary["methods"][name]
        print(
            f"[non-llm] {name:28s} ({dt:5.2f}s, {len(train_seeds)} train seeds): "
            f"n=7 {m_sum['by_n']['7']['solve_rate']*100:5.1f}% | "
            f"OOD(11..33) {m_sum['ood_solve_rate']*100:5.1f}% "
            f"(ratio={m_sum['ood_mean_ratio_vs_native']})",
            flush=True,
        )

    (out_dir / "SUMMARY.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return summary


def main() -> None:
    ap = argparse.ArgumentParser(description="Run local CPU/GPU non-LLM controls on study seeds.")
    ap.add_argument(
        "--out-dir",
        type=pathlib.Path,
        default=pathlib.Path("tmp/hayek_teams/config1_study/non_llm_controls"),
    )
    args = ap.parse_args()
    run_all_controls(args.out_dir)


if __name__ == "__main__":
    main()
