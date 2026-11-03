"""SYNTHETIC batch of LLM-augmented runs for the accounting, families and ensemble pages (metaplan lane L-D; P4, P5).

Writes fixtures/augmented-synthetic/: a `baseagent-manifest/v1` batch whose runs carry the C1 fields:

* `llm`: per-run call accounting (attempts; provider or transport errors; denied before the provider; unknown;
  successes; usable; no_quote; model_calls; cost), with invented counts from a seeded generator. The four outcomes
  add up to the attempts.
* `phase`, `tier` and `cohort`: two phases ("pilot" and "main") in each of two settings, so the pages must refuse to
  mix them.
* `excluded`: two completed runs excluded by an invented rule, so the pages must list them and leave them out of
  means and rates by default.
* `periods`: inline per-period rows (no table files), with `time_unit` "period".

One run of each setting's phases is censored or failed, so the status handling meets the new fields. Every value is
invented; the model is "synthetic-augmented" and describes nothing. Nothing here was read from Experiment 1. The
batch passes `python -m baseagent.checks.runs`.
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import random

MODEL = "synthetic-augmented"
PHASES = [("pilot", "pilot", None), ("main", "confirmatory", 1)]
SEEDS = [1, 2, 3, 4]
ARMS = ["llm-a", "llm-b"]
STARTED = "2026-10-30T00:00:00Z"
CODE = {"package": "baseagent", "version": "synthetic", "commit": None, "ref": None, "dirty": None}
HOST = {"id": "synthetic-host", "system": "synthetic", "machine": "synthetic"}
# (setting index, phase, seed) -> special handling
CENSORED = {(0, "main", 4)}
FAILED = {(1, "pilot", 2)}
EXCLUDED = {(0, "main", 3): ("X1-synthetic", "synthetic: an invented exclusion rule, for testing the display"),
            (1, "main", 1): ("X2-synthetic", "synthetic: a second invented rule, for testing the display")}


def _config_id(params: dict) -> str:
    return hashlib.sha256(json.dumps({"model": MODEL, "params": params}, sort_keys=True).encode()).hexdigest()[:16]


def _llm(rng: random.Random) -> dict:
    attempts = 40
    denied = rng.randint(0, 2)
    errors = rng.randint(0, 4)
    unknown = rng.randint(0, 1)
    successes = attempts - denied - errors - unknown
    return {"attempts": attempts, "denied_before_provider": denied, "provider_or_transport_errors": errors,
            "successes": successes, "unknown": unknown, "usable": successes - rng.randint(0, 3),
            "no_quote": rng.randint(0, 3), "model_calls": successes, "cost_usd": round(rng.uniform(0.01, 0.05), 4),
            "cost_source": "reported", "served_by": [["synthetic-provider", "synthetic-model"]], "unreported": {}}


def _run(rng: random.Random, ci: int, cfg: dict, phase: str, tier: str, cohort, seed: int) -> dict:
    key = (ci, phase, seed)
    n = 2 if key in FAILED else 3 if key in CENSORED else 5
    rows = [[round(rng.uniform(0.6, 0.95), 4), rng.randint(3, 12)] for _ in range(n)]
    status, reason, error = "completed", "ran the requested steps", None
    if key in CENSORED:
        status, reason = "censored", "time limit (60 s) before the requested steps"
    if key in FAILED:
        status, reason = "failed", "the model raised SyntheticError"
        error = {"type": "SyntheticError", "message": "invented failure for testing", "where": None}
    ex = EXCLUDED.get(key)
    return {"schema": "baseagent-run/v1", "run_id": f"c{ci}-{phase}-s{seed}", "model": MODEL, "port": "synthetic",
            "config_id": cfg["config_id"], "config_index": ci, "params": cfg["params"], "seed": seed,
            "steps_requested": 5, "steps_done": n, "every": 1, "max_wall_s": 60.0, "status": status,
            "reason": reason, "error": error, "started": STARTED, "wall_s": 0, "code": CODE, "host": HOST,
            "augmented": True, "outputs": {} if status == "failed" else {"efficiency": rows[-1][0], "trades": rows[-1][1]},
            "files": {}, "phase": phase, "tier": tier, "cohort": cohort,
            "excluded": {"rule": ex[0], "reason": ex[1]} if ex else None, "time_unit": "period",
            "periods": {"columns": ["efficiency", "trades"], "rows": rows}, "llm": _llm(rng)}


def build() -> dict:
    rng = random.Random(51)
    configs = []
    for i, arm in enumerate(ARMS):
        params = {"arm": arm}
        configs.append({"config_index": i, "config_id": _config_id(params), "params": params})
    runs = [_run(rng, ci, cfg, phase, tier, cohort, seed)
            for ci, cfg in enumerate(configs) for phase, tier, cohort in PHASES for seed in SEEDS]
    counts = {s: sum(1 for r in runs if r["status"] == s) for s in ("completed", "censored", "failed")}
    return {"schema": "baseagent-manifest/v1", "model": MODEL,
            "declaration": {"model": MODEL, "augmented": True, "warmup": 0, "reporters": [
                {"name": "efficiency", "level": "model", "unit": None, "description": "synthetic: an invented share"},
                {"name": "trades", "level": "model", "unit": None, "description": "synthetic: an invented count"}]},
            "design": {"steps": 5, "every": 1, "seeds": SEEDS, "kind": "rows", "max_wall_s": 60.0,
                       "params": {"rows": [c["params"] for c in configs]}},
            "configs": configs, "code": CODE, "host": HOST, "counts": counts, "runs": runs}


def generate(fix: pathlib.Path) -> None:
    d = fix / "augmented-synthetic"
    man = build()
    for r in man["runs"]:
        rd = d / "runs" / r["run_id"]
        rd.mkdir(parents=True)
        (rd / "run.json").write_text(json.dumps({k: v for k, v in r.items() if k != "config_index"}, indent=1) + "\n")
    (d / "manifest.json").write_text(json.dumps(man, indent=1) + "\n")
    (d / "README.md").write_text("SYNTHETIC. Invented LLM call accounting, phases and exclusions for testing the "
                                 "analytics pages. Generated by analytics/fixtures_gen/augmented.py; describes no "
                                 "model or experiment.\n")
