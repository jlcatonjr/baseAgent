#!/usr/bin/env python3
# Purpose: retained Bayesian replication utility (prepare_inputs.py).
# Lifecycle: UTILITY
# Created: 2026-11-06
"""LLM-generated; pending author review. Verify and prepare fresh unweighted fits.

Uses only current-cohort, exact approved confirmatory seeds and hash-verified final
comparators. Does not fit models or change frozen files. No network or dependencies.
"""
import csv
import gzip
import hashlib
import json
import math
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE
while not (ROOT / "Projects/AgenticCapital/experiment1/results/t51").is_dir():
    if ROOT == ROOT.parent:
        raise RuntimeError("Cannot locate repository")
    ROOT = ROOT.parent
T51 = ROOT / "Projects/AgenticCapital/experiment1/results/t51"
MODELS = ("gpt-4o-mini", "gemma-4-31b-it-deepinfra", "gemini-3.1-flash-lite", "jev-1.13")
EXPECTED = (510, 412, 541, 860)
CONTROLS = {"ZI-C", "TAKE", "ZIP", "ZIP-posted", "ZIP-tuned", "GD"}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_rows(path):
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt") as stream:
        return [json.loads(line) for line in stream if line.strip()]


def fail(message):
    raise RuntimeError(message)


def write_new(path, text):
    if path.is_symlink() or path.exists():
        fail(f"Refusing existing or symlink destination {path.name}")
    with path.open("x") as stream:
        stream.write(text)


rows_out = []
provenance = []
for model, expected in zip(MODELS, EXPECTED):
    folder = T51 / model
    analysis_path = folder / "ANALYSIS.json"
    analysis = json.loads(analysis_path.read_text())
    plan_paths = [p for p in folder.glob("plan_c*.json") if ".args." not in p.name]
    matching = [(p, json.loads(p.read_text())) for p in plan_paths]
    matching = [(p, d) for p, d in matching if d.get("plan_sha") == analysis["plan_sha"]]
    if len(matching) != 1:
        fail(f"Expected unique matching plan for {model}")
    plan_path, plan = matching[0]
    plan_digest = hashlib.sha256(json.dumps({k: v for k, v in plan.items() if k != "plan_sha"},
                                          sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    assert plan_digest == analysis["plan_sha"] and plan.get("frozen")
    assert plan["cohort"] == analysis["cohort"] and not analysis["incomplete_cells"]
    comparator = analysis["final_comparator_block"]
    ctrl_path = ROOT / comparator["runs"]
    summary_path = ROOT / comparator["summary"]
    assert digest(ctrl_path) == comparator["runs_sha256"]
    assert digest(summary_path) == comparator["summary_sha256"]
    controls = read_rows(ctrl_path)
    seen = set()
    for r in controls:
        key = (r["world"], r["arm"], r.get("Q"), r["grid_step"], r["seed"])
        assert key not in seen, (model, key)
        seen.add(key)
        assert r["code_sha"] == comparator["code_sha"] and not r["violations"]
    all_llm = read_rows(folder / "runs.jsonl")
    llm = [r for r in all_llm if r.get("cohort") == analysis["cohort"] and r.get("phase") == "confirmatory"]
    assert len(llm) == expected, (model, len(llm), expected)
    expected_pairs = {(cell, seed) for cell, spec in plan["cells"].items() for seed in spec["seeds"]}
    actual_pairs = [(r["cell"], r["seed"]) for r in llm]
    assert len(actual_pairs) == len(set(actual_pairs)) and set(actual_pairs) == expected_pairs
    for cell, spec in plan["cells"].items():
        assert len(spec["seeds"]) == spec["n"] == sum(r["cell"] == cell for r in llm)
    for r in llm:
        assert r.get("replay") == "ok" and r.get("published") and not r.get("fixture")
        assert r.get("harness_verified") and not r["violations"]
        assert r["code_sha"] == plan["simulation_code"] and r["grid_step"] == 5 and r.get("Q") is None
        assert r["manifest"]["cell"] == r["cell"] and r["manifest"]["seed"] == r["seed"]
        assert r["manifest"]["phase"] == "confirmatory"
    for outcome in ("eff", "abs_err"):
        selected_llm = {"LS-B", "LT-B", "LS-A"} if outcome == "eff" else {"LS-B", "LT-B", "LL-B"}
        selected_ctrl = {("symmetric", arm) for arm in CONTROLS} | {("steep", "ZI-C")} if outcome == "eff" else {(w, "ZI-C") for w in ("symmetric", "steep", "lopsided")}
        for source, source_rows in (("LLM", llm), ("control", controls)):
            chosen = [r for r in source_rows if (r["cell"] in selected_llm if source == "LLM" else (r["world"], r["arm"]) in selected_ctrl and r.get("Q") is None and r["grid_step"] == 5)]
            if source == "control":
                for world, arm in selected_ctrl:
                    group = [r for r in chosen if r["world"] == world and r["arm"] == arm]
                    assert len(group) == 1000 and {r["seed"] for r in group} == set(range(300001, 301001))
            for r in chosen:
                value = r["measures"].get(outcome)
                cell = "LLM:" + r["cell"] if source == "LLM" else r["world"] + ":" + r["arm"]
                traded = r["measures"].get("traded")
                if outcome == "abs_err" and not traded:
                    assert value is None, (model, cell, r["seed"], "nontrading abs_err defined")
                    continue
                assert value is not None and math.isfinite(value)
                assert 0 <= value <= 1 if outcome == "eff" else value >= 0
                rows_out.append({"model": model, "outcome": outcome, "cell": cell,
                                 "source": source, "seed": r["seed"], "value": value})
    provenance.append({"model": model, "cohort": analysis["cohort"], "confirmatory_runs": len(llm),
                       "analysis_sha256": digest(analysis_path), "plan_file": str(plan_path.relative_to(ROOT)),
                       "plan_sha": plan_digest, "llm_runs_sha256": digest(folder / "runs.jsonl"),
                       "comparator": comparator})

out = HERE / "inputs"
if out.exists() or out.is_symlink():
    fail("Refusing existing inputs directory")
out.mkdir()
rows_out.sort(key=lambda r: (r["model"], r["outcome"], r["cell"], r["seed"]))
with (out / "selected_runs.csv").open("x", newline="") as stream:
    writer = csv.DictWriter(stream, fieldnames=("model", "outcome", "cell", "source", "seed", "value"))
    writer.writeheader()
    writer.writerows(rows_out)
write_new(out / "input_manifest.json", json.dumps({"status": "LLM-generated preparation, pending author review",
          "models": provenance, "selected_runs_sha256": digest(out / "selected_runs.csv"),
          "outcome_specific_cell_selection": "post-data, retained from November 1 selected analysis; no structural-loss modeling",
          "row_count": len(rows_out)}, indent=2) + "\n")
print(f"Verified four model inputs; wrote {len(rows_out)} outcome rows.")
