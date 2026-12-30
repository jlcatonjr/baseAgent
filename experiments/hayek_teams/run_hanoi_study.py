"""Resumable, per-cell-capped launcher for Configuration 2 Towers of Hanoi Scaling Batteries.

Study Configuration 2 (Approved 2026-12-26):
  * Battery 1 (core):
      - Models  : `deepseek/deepseek-v4.1-flash-1214`, `qwen/qwen4-35b-a3b`, `mistralai/mistral-5-nano`
      - Ladder  : n in {3, 4, 5, 6} disks (random_start=True, exact shortest-path d*)
      - Arms    : solo, flat-team, agentteams-auto, agentteams-auto-double-audit, hayek-auction
      - Seeds   : 20001..20075 (75 paired seeds/cell, 4,500 episodes across 60 cells)
  * Battery 2 (ablation):
      - Models  : `qwen/qwen4-35b-a3b`, `deepseek/deepseek-v4.1-flash-1214`
      - Ladder  : n in {5, 6} disks
      - Arms    : solo-det-retry, agentteams-1move, hayek-auction-learned
      - Seeds   : 20001..20075 (75 paired seeds/cell, 900 episodes across 12 cells)
  * Setting : reasoning=low, max_tokens=4096 (configurable via --max-tokens), WritePrivilegePolicy(runtime_sandbox='wasm', secure_auto=True)
  * Pinned  : single frozen hanoi_n4 team_spec.json across all sizes + post-revision @security gate (H-1)
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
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
CORE_SIZES: tuple[int, ...] = (3, 4, 5, 6)
ABLATION_SIZES: tuple[int, ...] = (5, 6)
CORE_ARMS: tuple[str, ...] = (
    "solo",
    "flat-team",
    "agentteams-auto",
    "agentteams-auto-double-audit",
    "hayek-auction",
)
ABLATION_ARMS: tuple[str, ...] = (
    "solo-det-retry",
    "agentteams-1move",
    "hayek-auction-learned",
)
SEEDS: list[int] = list(range(20001, 20076))

# Empirical USD per episode at n=4 (max_tokens=4096, mean d* ~ 7.5), scaling ~2.2x per disk.
BASE_USD_N4: dict[str, dict[str, float]] = {
    "deepseek/deepseek-v4.1-flash-1214": {
        "solo": 0.0025,
        "solo-det-retry": 0.0032,
        "flat-team": 0.0050,
        "agentteams-auto": 0.0110,
        "agentteams-auto-double-audit": 0.0140,
        "agentteams-1move": 0.0150,
        "hayek-auction": 0.0060,
        "hayek-auction-learned": 0.0065,
    },
    "qwen/qwen4-35b-a3b": {
        "solo": 0.0095,
        "solo-det-retry": 0.0110,
        "flat-team": 0.0105,
        "agentteams-auto": 0.0105,
        "agentteams-auto-double-audit": 0.0120,
        "agentteams-1move": 0.0140,
        "hayek-auction": 0.0120,
        "hayek-auction-learned": 0.0120,
    },
    "mistralai/mistral-5-nano": {
        "solo": 0.0045,
        "solo-det-retry": 0.0055,
        "flat-team": 0.0060,
        "agentteams-auto": 0.0080,
        "agentteams-auto-double-audit": 0.0095,
        "agentteams-1move": 0.0110,
        "hayek-auction": 0.0060,
        "hayek-auction-learned": 0.0065,
    },
}

CAP_MULTIPLIER = 1.75


def cell_cap_usd(model: str, arm: str, n_size: int, n_seeds: int = 75) -> float:
    scale = 2.25 ** (n_size - 4)
    expected = BASE_USD_N4[model][arm] * scale * n_seeds
    return round(max(1.50, expected * CAP_MULTIPLIER), 2)


def _sha256(p: pathlib.Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def write_manifest_and_pin(out_root: pathlib.Path, *, max_tokens: int = 4096) -> pathlib.Path:
    out_root.mkdir(parents=True, exist_ok=True)
    spec_path = pathlib.Path(__file__).with_name("generated_teams") / "hanoi_n4" / "team_spec.json"
    spec = load_frozen_team_spec(spec_path)
    cells: list[dict[str, Any]] = []
    for model in MODELS:
        for n_size in CORE_SIZES:
            for arm in CORE_ARMS:
                cells.append({
                    "battery": "core",
                    "model": model,
                    "n_size": n_size,
                    "arm": arm,
                    "n_seeds": len(SEEDS),
                    "hard_cap_usd": cell_cap_usd(model, arm, n_size, len(SEEDS)),
                })
    for model in ("qwen/qwen4-35b-a3b", "deepseek/deepseek-v4.1-flash-1214"):
        for n_size in ABLATION_SIZES:
            for arm in ABLATION_ARMS:
                cells.append({
                    "battery": "ablation",
                    "model": model,
                    "n_size": n_size,
                    "arm": arm,
                    "n_seeds": len(SEEDS),
                    "hard_cap_usd": cell_cap_usd(model, arm, n_size, len(SEEDS)),
                })

    manifest = {
        "study_id": "config2-hanoi-scaling-n3-6-3model",
        "created_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "models": list(MODELS),
        "core_sizes": list(CORE_SIZES),
        "core_arms": list(CORE_ARMS),
        "ablation_sizes": list(ABLATION_SIZES),
        "ablation_arms": list(ABLATION_ARMS),
        "seed_range": [SEEDS[0], SEEDS[-1]],
        "random_start": True,
        "reasoning_effort": "low",
        "max_tokens": max_tokens,
        "write_policy": {
            "runtime_sandbox": "wasm",
            "secure_auto": True,
            "orchestrator_only_writes": False,
        },
        "frozen_team_spec_digest": spec.spec_digest,
        "cells": cells,
    }
    mp = out_root / "STUDY_MANIFEST.json"
    mp.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")

    here = pathlib.Path(__file__).resolve().parent
    pin = {
        "pinned_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "study_id": "config2-hanoi-scaling-n3-6-3model",
        "frozen_team_spec_digest": spec.spec_digest,
        "file_sha256": {
            "models/hanoi.py": _sha256(here.parents[1] / "models/hanoi.py"),
            "experiments/hayek_teams/arms.py": _sha256(here / "arms.py"),
            "experiments/hayek_teams/live_runner.py": _sha256(here / "live_runner.py"),
            "experiments/hayek_teams/run_hanoi_study.py": _sha256(here / "run_hanoi_study.py"),
            "experiments/hayek_teams/generated_teams/hanoi_n4/team_spec.json": _sha256(spec_path),
        },
        "note": "All Hanoi shards run post-BG4 under agentteams 1.7.11 with post-revision @security gate (H-1), final_optimal_dist logging (H-2), HANOI_HAYEK_ADDENDUM, and unified frozen hanoi_n4 spec_digest.",
    }
    (out_root / "HARNESS_PIN.json").write_text(json.dumps(pin, indent=2) + "\n", encoding="utf-8")
    return mp


def run_model_study(
    model: str,
    *,
    out_root: pathlib.Path,
    workers: int = 25,
    sizes: tuple[int, ...] = CORE_SIZES,
    arms: tuple[str, ...] = CORE_ARMS,
    model_cap_usd: float | None = None,
    max_tokens: int = 4096,
    learned_seeds: int = 25,
) -> None:
    model_slug = model.replace("/", "__")
    model_dir = out_root / model_slug
    model_dir.mkdir(parents=True, exist_ok=True)

    for n_size in sizes:
        for arm in arms:
            arm_seeds = SEEDS[:learned_seeds] if arm == "hayek-auction-learned" else SEEDS
            cap = cell_cap_usd(model, arm, n_size, len(arm_seeds))
            if model_cap_usd is not None:
                # Track cumulative spend across all existing shards for this model
                spent = 0.0
                for jf in model_dir.glob("n*.jsonl"):
                    for ln in jf.read_text(encoding="utf-8").splitlines():
                        if ln.strip():
                            try:
                                spent += float(json.loads(ln).get("settled_usd", 0.0) or 0.0)
                            except Exception:
                                pass
                rem = max(0.0, model_cap_usd - spent)
                if rem <= 0.01:
                    print(f"!!! MODEL CAP REACHED ({model} spent=${spent:.2f} >= ${model_cap_usd:.2f})", flush=True)
                    return
                cap = min(cap, round(rem, 2))

            shard = model_dir / f"n{n_size:02d}_{arm}.jsonl"
            msg_out = model_dir / f"n{n_size:02d}_{arm}_sample_messages.json"
            arm_workers = 1 if arm == "hayek-auction-learned" else workers
            print(
                f"\n=== HANOI CELL START: model={model} n={n_size} arm={arm} seeds={len(arm_seeds)} cap=${cap:.2f} workers={arm_workers} ===",
                flush=True,
            )
            try:
                run_calibration_or_poc(
                    model=model,
                    domain="hanoi",
                    arms=[arm],  # type: ignore[list-item]
                    sizes=[n_size],
                    seeds=arm_seeds[:5],
                    budget_cap_usd=cap,
                    out_path=shard,
                    messages_out=msg_out if not msg_out.exists() else None,
                    reasoning_effort="low",
                    max_tokens=max_tokens,
                    workers=min(arm_workers, 5),
                )
                run_calibration_or_poc(
                    model=model,
                    domain="hanoi",
                    arms=[arm],  # type: ignore[list-item]
                    sizes=[n_size],
                    seeds=arm_seeds,
                    budget_cap_usd=cap,
                    out_path=shard,
                    messages_out=None,
                    reasoning_effort="low",
                    max_tokens=max_tokens,
                    workers=arm_workers,
                )
            except BudgetExceededError as exc:
                print(f"!!! HANOI CELL CAP REACHED ({model} n={n_size} {arm}): {exc}", flush=True)


def main() -> None:
    ap = argparse.ArgumentParser(description="Run Configuration 2 Towers of Hanoi scaling batteries.")
    ap.add_argument("--model", choices=list(MODELS), required=True)
    ap.add_argument("--battery", choices=["core", "ablation"], default="core")
    ap.add_argument("--out-root", type=pathlib.Path, default=pathlib.Path("tmp/hayek_teams/config2_hanoi_study"))
    ap.add_argument("--workers", type=int, default=25)
    ap.add_argument("--sizes", type=str, default=None, help="Comma-separated disk counts.")
    ap.add_argument("--arms", type=str, default=None, help="Comma-separated arm names.")
    ap.add_argument("--model-cap-usd", type=float, default=None, help="Hard cumulative USD cap for this model.")
    ap.add_argument("--max-tokens", type=int, default=4096, help="Per-call max_tokens ceiling (default 4096).")
    ap.add_argument("--learned-seeds", type=int, default=25, help="Sequential episodes for hayek-auction-learned (default 25).")
    args = ap.parse_args()

    default_sizes = CORE_SIZES if args.battery == "core" else ABLATION_SIZES
    default_arms = CORE_ARMS if args.battery == "core" else ABLATION_ARMS
    sizes = tuple(int(x.strip()) for x in args.sizes.split(",") if x.strip()) if args.sizes else default_sizes
    arms = tuple(x.strip() for x in args.arms.split(",") if x.strip()) if args.arms else default_arms

    write_manifest_and_pin(args.out_root, max_tokens=args.max_tokens)
    run_model_study(
        args.model,
        out_root=args.out_root,
        workers=args.workers,
        sizes=sizes,
        arms=arms,
        model_cap_usd=args.model_cap_usd,
        max_tokens=args.max_tokens,
        learned_seeds=args.learned_seeds,
    )


if __name__ == "__main__":
    main()
