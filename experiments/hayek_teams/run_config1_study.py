"""Resumable, per-cell-capped launcher for Configuration 1 Blocks World Scaling Study (v2, unconfounded).

Study Configuration 1-v2 (Approved 2026-12-24):
  * Models  : `deepseek/deepseek-v4.1-flash-1214`, `qwen/qwen4-35b-a3b`
  * Ladder  : n in {7, 11, 15, 21, 27, 33}
  * Arms    : solo, flat-team, agentteams-auto, agentteams-auto-double-audit, hayek-auction
              (plus native-rule optimal reference computed per seed)
  * Seeds   : 10001..10075 (75 paired seeds/cell, 4,500 total episodes)
  * Setting : reasoning=low, max_tokens=2048, WritePrivilegePolicy(runtime_sandbox='wasm', secure_auto=True)
  * Budget  : ~$144 expected, ~$180 hard ceiling enforced via per-cell USD caps.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import pathlib
from typing import Any

from experiments.hayek_teams.agentteams_builder import load_frozen_team_spec
from experiments.hayek_teams.live_runner import BudgetExceededError, run_calibration_or_poc

MODELS: tuple[str, ...] = (
    "deepseek/deepseek-v4.1-flash-1214",
    "qwen/qwen4-35b-a3b",
    "mistralai/mistral-5-nano",
)
SIZES: tuple[int, ...] = (7, 11, 15, 21, 27, 33)
ARMS: tuple[str, ...] = (
    "solo",
    "flat-team",
    "agentteams-auto",
    "agentteams-auto-double-audit",
    "hayek-auction",
)
SEEDS: list[int] = list(range(10001, 10076))

# Empirical USD/n slopes measured at max_tokens=2048 across n in {15, 21, 25, 29}.
SLOPES: dict[str, dict[str, float]] = {
    "deepseek/deepseek-v4.1-flash-1214": {
        "solo": 0.00038,
        "flat-team": 0.00138,
        "agentteams-auto": 0.00159,
        "agentteams-auto-double-audit": 0.00189,
        "hayek-auction": 0.00202,
    },
    "qwen/qwen4-35b-a3b": {
        "solo": 0.00100,
        "flat-team": 0.00145,
        "agentteams-auto": 0.00205,
        "agentteams-auto-double-audit": 0.00275,
        "hayek-auction": 0.00259,
    },
    # Projected from empirical Qwen 4 / DeepSeek token volumes priced at $0.042/M in, $0.120/M out.
    "mistralai/mistral-5-nano": {
        "solo": 0.00034,
        "flat-team": 0.00074,
        "agentteams-auto": 0.00083,
        "agentteams-auto-double-audit": 0.00094,
        "hayek-auction": 0.00111,
    },
}

CAP_MULTIPLIER = 1.25  # 25% safety headroom per cell for DeepSeek/Qwen
MODEL_CAP_MULTIPLIERS: dict[str, float] = {
    "mistralai/mistral-5-nano": 1.65,  # ~$33.86 expected, ~$55.87 sum of per-cell hard caps (<= $60 max)
}


def cell_cap_usd(model: str, arm: str, n_size: int, n_seeds: int = 75) -> float:
    expected = SLOPES[model][arm] * n_size * n_seeds
    mult = MODEL_CAP_MULTIPLIERS.get(model, CAP_MULTIPLIER)
    return round(expected * mult, 2)


def write_manifest(out_root: pathlib.Path) -> pathlib.Path:
    out_root.mkdir(parents=True, exist_ok=True)
    spec_path = pathlib.Path(__file__).with_name("generated_teams") / "blocks_world_n5" / "team_spec.json"
    spec = load_frozen_team_spec(spec_path)
    cells: list[dict[str, Any]] = []
    total_expected = 0.0
    total_cap = 0.0
    for model in MODELS:
        for n_size in SIZES:
            for arm in ARMS:
                exp_usd = round(SLOPES[model][arm] * n_size * len(SEEDS), 2)
                cap_usd = cell_cap_usd(model, arm, n_size, len(SEEDS))
                total_expected += exp_usd
                total_cap += cap_usd
                cells.append(
                    {
                        "model": model,
                        "n_size": n_size,
                        "arm": arm,
                        "n_seeds": len(SEEDS),
                        "expected_usd": exp_usd,
                        "hard_cap_usd": cap_usd,
                    }
                )
    manifest = {
        "study_id": "config1-blocks-world-scaling-n7-33",
        "created_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "models": list(MODELS),
        "sizes": list(SIZES),
        "arms": list(ARMS),
        "seed_range": [SEEDS[0], SEEDS[-1]],
        "reasoning_effort": "low",
        "write_policy": {
            "runtime_sandbox": "wasm",
            "secure_auto": True,
            "orchestrator_only_writes": False,
        },
        "frozen_team_spec_digest": spec.spec_digest,
        "total_expected_usd": round(total_expected, 2),
        "total_hard_cap_usd": round(total_cap, 2),
        "cells": cells,
    }
    p = out_root / "STUDY_MANIFEST.json"
    p.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return p


def run_model_study(
    model: str,
    *,
    out_root: pathlib.Path,
    workers: int = 10,
    sizes: tuple[int, ...] = SIZES,
    arms: tuple[str, ...] = ARMS,
) -> None:
    model_slug = model.replace("/", "__")
    model_dir = out_root / model_slug
    model_dir.mkdir(parents=True, exist_ok=True)
    for n_size in sizes:
        for arm in arms:
            cap = cell_cap_usd(model, arm, n_size, len(SEEDS))
            shard = model_dir / f"n{n_size:02d}_{arm}.jsonl"
            msg_out = model_dir / f"n{n_size:02d}_{arm}_sample_messages.json"
            print(
                f"\n=== CELL START: model={model} n={n_size} arm={arm} seeds={len(SEEDS)} cap=${cap:.2f} ===",
                flush=True,
            )
            try:
                # Run first 5 seeds with message export so explorer bundles stay compact,
                # then resume remaining 145 seeds into the same JSONL shard.
                run_calibration_or_poc(
                    model=model,
                    domain="blocks_world",
                    arms=[arm],  # type: ignore[list-item]
                    sizes=[n_size],
                    seeds=SEEDS[:5],
                    budget_cap_usd=cap,
                    out_path=shard,
                    messages_out=msg_out if not msg_out.exists() else None,
                    reasoning_effort="low",
                    workers=min(workers, 5),
                )
                run_calibration_or_poc(
                    model=model,
                    domain="blocks_world",
                    arms=[arm],  # type: ignore[list-item]
                    sizes=[n_size],
                    seeds=SEEDS,
                    budget_cap_usd=cap,
                    out_path=shard,
                    messages_out=None,
                    reasoning_effort="low",
                    workers=workers,
                )
            except BudgetExceededError as exc:
                print(f"!!! CELL CAP REACHED ({model} n={n_size} {arm}): {exc}", flush=True)


def main() -> None:
    ap = argparse.ArgumentParser(description="Run Configuration 1 Blocks World scaling study.")
    ap.add_argument("--model", choices=list(MODELS), required=True)
    ap.add_argument("--out-root", type=pathlib.Path, default=pathlib.Path("tmp/hayek_teams/config1_study"))
    ap.add_argument("--workers", type=int, default=10)
    ap.add_argument(
        "--sizes",
        type=str,
        default=",".join(str(s) for s in SIZES),
        help="Comma-separated subset of block counts to run (default: 7,11,15,21,27,33).",
    )
    args = ap.parse_args()
    sizes = tuple(int(x.strip()) for x in args.sizes.split(",") if x.strip())
    write_manifest(args.out_root)
    run_model_study(args.model, out_root=args.out_root, workers=args.workers, sizes=sizes)


if __name__ == "__main__":
    main()
