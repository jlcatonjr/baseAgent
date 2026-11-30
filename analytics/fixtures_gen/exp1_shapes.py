"""SYNTHETIC files with the SHAPE of Experiment 1's results (metaplan W0.5, contract for lanes L-A and L-C).

Every key name below was listed on 2026-10-30 under the exposure rule's "list a file's keys before reading values";
no value was read. Every VALUE here is invented (seeded random numbers), and every file says so: the version is
"v99-synthetic" and the model "synthetic-model". Nothing here describes Experiment 1's results.

Writes fixtures/exp1-shapes/:
    controls_v99.json, controls_v99_runs.jsonl.gz       a control record: 4 cells x 25 runs
    events_v99/<world>_<arm>_<Q>_g<grid>_<seed>.jsonl.gz  per-run event streams for two runs
    regression_v98_v99.json                             a regression summary
    t51/synthetic-model/<cell>_<tier>_<seed>.result.json  LLM-arm run results (2 cells x 2 tiers x 6 runs)
    t51/synthetic-model/ANALYSIS.json                   an analysis with C1-C8 shaped contrasts
    t51/synthetic-model-v11/<cell>_<tier>_<seed>.result.json  the result writer's full shape as of 2026-11-12 (2 cells x
                                                        3 runs), from the writer's CODE (llm_runner.result_record,
                                                        MANIFEST_KEYS, the configs' profile keys), not from a listing:
                                                        `unconstrained`; manifest world/tier/unconstrained; every
                                                        optional profile key; a budget opt-out; nulls in served_by

`write_controls(dir, cells, runs_per_cell)` is importable, so tests can build large synthetic records (44,000 runs)
on the fly without committing them.
"""
from __future__ import annotations

import gzip
import io
import json
import pathlib
import random

VERSION = "v99-synthetic"
MODEL = "synthetic-model"
MEASURES = ["eff", "eff_first", "eff_later", "eff_cap", "trades", "zero_trade_share", "traded", "price", "abs_err",
            "signed_err", "dist_interval", "rms_err", "rmsd_band", "alpha_first", "alpha_last", "convergence",
            "extramarginal_share", "realized_loss_share", "loss_magnitude", "inadmissible_share", "exposure_share",
            "buyer_share", "stop_capacity", "stop_quiet", "stop_turn_limit", "ticks", "resid_continuous",
            "resid_feasible", "opportunities", "quotes", "no_quote_share", "take_rate", "take_null", "claim_gap",
            "wealth_below_start", "wealth_min", "wealth_max", "violations", "late_bookings"]
PERIOD_FIELDS = ["eff", "eff_cap", "trades", "stop", "ticks", "mean_price", "spread", "resid_feasible",
                 "resid_continuous", "extramarginal", "loss_trades", "quotes", "opportunities"]
CELLS = [("symmetric", "ZI-C", "Q5", 5), ("symmetric", "ZIP", "Q5", 5), ("lopsided", "ZI-C", "Qnone", 5),
         ("lopsided", "ZI-C", "Qnone", 1)]
CODE = {"driver": "0" * 64, "prompts": "1" * 64, "config": "2" * 64,
        "sim_modules": {"screen02.py": "3" * 64, "diagnostics02.py": "4" * 64, "run_controls02.py": "5" * 64},
        "identity": "6" * 64, "framework_version": "synthetic", "framework_files": {"baseagent/model.py": "7" * 64},
        "harness_head": "8" * 40}


def gz_lines(path: pathlib.Path, objs) -> None:
    """Write JSON lines gzipped with a zero timestamp, so the bytes are the same on every run."""
    buf = io.BytesIO()
    with gzip.GzipFile(fileobj=buf, mode="wb", mtime=0) as fh:
        for o in objs:
            fh.write((json.dumps(o) + "\n").encode())
    path.write_bytes(buf.getvalue())


def _measures(rng: random.Random) -> dict:
    out = {}
    for k in MEASURES:
        if k.startswith(("stop_", "violations", "late_", "take_null", "wealth_below")):
            out[k] = rng.randint(0, 5)
        elif k in ("trades", "ticks", "opportunities", "quotes", "wealth_min", "wealth_max"):
            out[k] = rng.randint(1, 200)
        elif k in ("alpha_first", "alpha_last", "price"):
            out[k] = None if rng.random() < 0.05 else round(rng.uniform(0, 100), 4)
        else:
            out[k] = round(rng.random(), 6)
    return out


def _periods(rng: random.Random) -> list:
    return [{"eff": round(rng.random(), 6), "eff_cap": None, "trades": rng.randint(0, 15),
             "stop": rng.choice(["quiet", "capacity", "turn_limit"]), "ticks": rng.randint(5, 60),
             "mean_price": rng.randint(40, 160), "spread": rng.randint(0, 30), "resid_feasible": rng.randint(0, 5),
             "resid_continuous": rng.randint(0, 5), "extramarginal": rng.randint(0, 3), "loss_trades": rng.randint(0, 2),
             "quotes": rng.randint(5, 80), "opportunities": rng.randint(5, 30)} for _ in range(5)]


def run_line(rng: random.Random, world: str, arm: str, q: str, grid: int, seed: int) -> dict:
    return {"world": world, "arm": arm, "Q": None if q == "Qnone" else int(q[1:]), "seed": seed, "grid_step": grid,
            "code_sha": "9" * 64, "trace_sha": f"{rng.getrandbits(256):064x}", "n_events": rng.randint(50, 400),
            "violations": {}, "violation_detail": [], "wealth": [rng.randint(-20, 200) for _ in range(30)],
            "measures": _measures(rng), "periods": _periods(rng)}


def write_controls(d: pathlib.Path, cells=CELLS, runs_per_cell: int = 25, seed: int = 7) -> pathlib.Path:
    """Write controls_v99.json and controls_v99_runs.jsonl.gz into `d`; returns the summary file's path."""
    rng = random.Random(seed)
    d.mkdir(parents=True, exist_ok=True)
    keys = {}
    lines = []
    for world, arm, q, g in cells:
        key = f"{world}|{arm}|{q}" + ("" if g == 5 else f"|g{g}")
        keys[key] = {"summary": {m: round(rng.random(), 4) for m in MEASURES[:6]}, "runs": runs_per_cell}
        lines += [run_line(rng, world, arm, q, g, 100001 + i) for i in range(runs_per_cell)]
    gz_lines(d / "controls_v99_runs.jsonl.gz", lines)
    summary = {"version": VERSION, "mode": "synthetic", "seeds": "100001..", "runs_per_cell": runs_per_cell,
               "code": CODE, "runtime": {"python": "synthetic", "platform": "synthetic"}, "tuning": None,
               "analysis_frozen": None,
               "determinism": {"sampled_runs": 10, "replay_mismatches": 0, "record_vs_evaluation_mismatches": 0,
                               "rerun_mismatches": 0}, "violations_total": 0, "cells": keys}
    (d / "controls_v99.json").write_text(json.dumps(summary, indent=1) + "\n")
    return d / "controls_v99.json"


def _events(rng: random.Random, world: str, arm: str, q: str, g: int, seed: int) -> list:
    lines = [{"Q": None if q == "Qnone" else int(q[1:]), "arm": {"label": arm, "policy": arm, "unconstrained": False},
              "code": CODE, "descending": False, "e": 0, "grid_step": g, "k": "header", "periods": 5, "seed": seed,
              "world": world}]
    e = 1
    for p in range(1, 6):
        lines.append({"e": e, "k": "period_start", "p": p}); e += 1
        for t in range(1, rng.randint(6, 12)):
            side = rng.choice(["B", "S"])
            lines.append({"a": rng.randint(0, 29), "bk": [[rng.randint(40, 100), rng.randint(100, 160)]], "d": 0,
                          "e": e, "k": "quote", "n": 1, "o": side, "oid": e, "p": p, "q": 1, "r": None,
                          "s": rng.randint(40, 160), "st": {}, "t": t, "who": f"{side}{rng.randint(0, 14)}", "x": None})
            e += 1
            if rng.random() < 0.4:
                lines.append({"a": rng.randint(0, 29), "e": e, "k": "trade", "p": p,
                              "price": rng.randint(60, 140), "s": None, "t": None, "when": "now"}); e += 1
        lines.append({"bk": [], "e": e, "expired": [], "k": "period_end", "p": p, "stop": "quiet",
                      "ticks": rng.randint(5, 60), "trades": rng.randint(0, 15)}); e += 1
    return lines


def _result(rng: random.Random, cell: str, tier: str, seed: int) -> dict:
    # NOTE (2026-11-12): this shape is the 2026-10-30 listing and predates keys the writer records; it is kept
    # byte-identical. The writer's full shape is _result_v11 (t51/synthetic-model-v11).
    # the record's own flags, varied so the importer's `excluded` mapping meets each case: pilot runs are fixtures (and
    # unverified); confirmatory runs are not, and one of them is unverified
    fixture = tier == "pilot"
    verified = not fixture and seed != 500006
    return {"Q": None, "amendments": [], "arm": cell.split("-")[0], "cell": cell, "code_sha": "9" * 64, "cohort": 1,
            "call_accounting": {"attempts": 160, "denied_before_provider": 0, "provider_or_transport_errors": rng.randint(0, 4),
                                "successes": 150 + rng.randint(0, 10), "unknown": 0},
            "cost_by_source": {"reported": {"receipts": 150, "usd": round(rng.uniform(0.01, 0.2), 4)}},
            "fingerprints": [f"fp{i}" for i in range(3)], "fixture": fixture, "grid_step": 5, "harness_verified": verified,
            "journal": "synthetic.journal", "journal_sha": "a" * 64,
            "limits": {"fixture": fixture, "harness_verified": verified, "max_calls": 400, "trader_budget": 20},
            "manifest": {"Q": None, "arm": cell.split("-")[0], "cell": cell, "grid_step": 5,
                         "model": {"slug": MODEL, "provider": "synthetic", "temperature": 1.0, "top_p": 1,
                                   "max_tokens": 16, "frequency_penalty": 0, "presence_penalty": 0,
                                   "seed_policy": {"rule": "none"}}, "periods": 5, "phase": tier, "seed": seed},
            "measures": _measures(rng),
            "model": {"slug": MODEL, "provider": "synthetic", "temperature": 1.0, "top_p": 1, "max_tokens": 16,
                      "frequency_penalty": 0, "presence_penalty": 0, "seed_policy": {"rule": "none"}},
            "model_calls": 150, "n_events": 300, "no_quote": rng.randint(0, 6), "opportunities": 150, "periods": 5,
            "phase": tier, "published": 0.0, "replay": "synthetic", "seed": seed,
            "served_by": [["synthetic-provider", MODEL]], "sessions": [{"j": "s1", "kind": "run", "runtime": {"a": 1, "b": 2}, "wall": 1.0}],
            "tier": tier, "trace_sha": "b" * 64,
            "unreported": {"identity_missing": 0, "model": 0, "provider": 0, "receipts_with_meta": 0, "successful_receipts": 0},
            "usable": 140 + rng.randint(0, 10), "version": VERSION, "violation_detail": [], "violations": 0,
            "wealth": [rng.randint(-20, 200) for _ in range(30)], "world": "symmetric", "writer_sha": "c" * 64}


def _result_v11(rng: random.Random, cell: str, tier: str, seed: int, i: int) -> dict:
    """_result plus what the writer adds (llm_runner.result_record over MANIFEST_KEYS; the profile keys of the configs;
    decider.started's opt-out; _served_pairs' nulls), varied over the runs so each case is met."""
    r = _result(rng, cell, tier, seed)
    r["unconstrained"] = cell == "LS-A"
    r["manifest"].update(world=r["world"], tier=r["tier"], unconstrained=r["unconstrained"])
    extra = {"min_p": 0.05, "top_k": 40, "reasoning": {"effort": "low", "exclude": True},   # one profile per folder,
             "jev_instruction": "synthetic instruction"}                                  # as a model folder has
    r["model"].update(extra)
    r["manifest"]["model"].update(extra)
    if i == 2:
        r["limits"].update(trader_budget=None, trader_budget_opt_out="synthetic reason")
        r["served_by"] = [[None, MODEL], ["synthetic-provider", None]]
    return r


def _interval(rng: random.Random) -> list:
    a = round(rng.uniform(-0.1, 0.05), 4)
    return [a, round(a + rng.uniform(0.02, 0.1), 4)]


def _analysis(rng: random.Random) -> dict:
    pair = lambda: {"classification": rng.choice(["synthetic label A", "synthetic label B"]), "delta": 0.05,
                    "diff": round(rng.uniform(-0.05, 0.05), 4), "directional_interval": _interval(rng),
                    "equivalence_interval": _interval(rng), "kind": "pair", "level": 0.99, "method": "synthetic",
                    "n_comparator": 1000, "n_llm": 120, "n_llm_undefined": 0, "se": 0.01,
                    "welch_directional_interval": _interval(rng)}
    contrasts = {f"C{i}": pair() for i in (1, 2, 3, 4)}
    contrasts["C5"] = {"activity_safeguard": True, "classification": "synthetic label C", "diff": 0.01,
                       "dispersion_safeguard": False, "interval": _interval(rng), "kind": "centering", "level": 0.99,
                       "material": 0.05, "method": "synthetic", "runs": 120, "runs_trading": 110, "se": 0.01}
    contrasts["C6"] = {"classification": "synthetic label D", "kind": "discipline", "level": 0.99,
                       "rates": {"llm": 0.1, "zi_u": 0.3}, "runs": 120, "runs_trading": 118, "tau": 0.1}
    contrasts["C7"] = {**pair(), "direction": "synthetic"}
    contrasts["C8"] = {"classification": "synthetic label E", "kind": "per-control", "level": 0.99,
                       "per_control": {"ZIP": {"diff": 0.01}, "GD": {"diff": -0.02}}}
    return {"analysis_code": "d" * 64, "cohort": 1, "contrasts": contrasts,
            "collapse_sensitivity": {"C1": {"probability_unseen": 0.1, "sensitive": "no", "tipping_share": 0.2}},
            "expected_service": {"model": MODEL, "model_aliases": [], "provider": "synthetic", "provider_aliases": []},
            "exploratory": False, "final_comparator_block": {"code_sha": "e" * 64, "runs": "synthetic",
                                                             "runs_per_cell": 1000, "runs_sha256": "f" * 64,
                                                             "seeds": "100001..", "summary": "synthetic",
                                                             "summary_sha256": "0" * 64},
            "incomplete_cells": {}, "inference": "synthetic", "interaction": {"ci95": [-0.1, 0.1], "estimate": 0.0,
                                                                              "note": "synthetic"},
            "labels": {"LS-B": "synthetic label A"}, "lower_tail": {"LS-B": {"mean": 0.5, "minimum": 0.1, "n": 120,
                                                                            "runs_below_comparator_1st_percentile": 2}},
            "model": MODEL, "pilot_runs_excluded": 40, "plan_sha": "1" * 64, "robustness": {},
            "runs_of_other_cohorts_excluded": 0, "runtime": {"python": "synthetic"}, "side_runs": {}}


def generate(fix: pathlib.Path) -> None:
    d = fix / "exp1-shapes"
    rng = random.Random(11)
    write_controls(d)
    ev = d / "events_v99"
    ev.mkdir()
    for world, arm, q, g in CELLS[:2]:
        for seed in (100001,):
            gz_lines(ev / f"{world}_{arm}_{q}_g{g}_{seed}.jsonl.gz", _events(rng, world, arm, q, g, seed))
    (d / "regression_v98_v99.json").write_text(json.dumps({"compared": 100, "largest_difference": 0.0}) + "\n")
    t = d / "t51" / MODEL
    t.mkdir(parents=True)
    for cell in ("LS-B", "LS-A"):
        for tier in ("confirmatory", "pilot"):
            for i in range(6):
                seed = 500001 + i
                (t / f"{cell}_{tier}_{seed}.result.json").write_text(json.dumps(_result(rng, cell, tier, seed)) + "\n")
    (t / "ANALYSIS.json").write_text(json.dumps(_analysis(rng), indent=1) + "\n")
    t11, rng11 = d / "t51" / f"{MODEL}-v11", random.Random(13)    # its own generator: the files above are unchanged
    t11.mkdir()
    for cell in ("LS-B", "LS-A"):
        for i in range(3):
            seed = 510001 + i
            (t11 / f"{cell}_confirmatory_{seed}.result.json").write_text(
                json.dumps(_result_v11(rng11, cell, "confirmatory", seed, i)) + "\n")
    (d / "README.md").write_text("SYNTHETIC. Invented values in the shape of Experiment 1's files (key names only). "
                                 "Generated by analytics/fixtures_gen/exp1_shapes.py.\n")
    write_turn_paths(d)


# -- turn paths (baseagent-turn-paths/v1; the Within-period speed page) -----------------------------------------------
# Invented paths consistent with the invented records above: each path's final gains / M is its period's recorded
# efficiency (controls: every period; T51: eff_first and the mean of the later periods' eff_later), its stop turn the
# period's recorded ticks (controls), and its trace_sha the run's. Their own generator (random.Random(17)), drawn after
# every file above is written, so those files are byte-identical to before. Controls: every run of the first three
# cells' first ten seeds has a path (the other runs of those cells none), the fourth cell none (a family without paths).
# T51: the confirmatory runs only.
TP_TURNS_CONTROLS = 60    # the invented records' ticks run to 60; Experiment 1's own periods allow 20 turns
TP_TURNS_T51 = 20
TP_MAX_GAINS = {"symmetric": 408, "lopsided": 606}


def _tp_path(rng: random.Random, final: float, stop: int, turns: int) -> dict:
    """A cumulative-gains path that ends at `final` by turn `stop` and stays there."""
    k = rng.randint(1, 8) if final else 0
    at = sorted(rng.randint(1, stop) for _ in range(k))
    w = [rng.random() + 0.05 for _ in range(k)]
    tot = sum(w)
    by = [0.0] * turns
    for t, x in zip(at, w):
        by[t - 1] += final * x / tot
    cum, g = [], 0.0
    for t in range(turns):
        g += by[t]
        cum.append(min(round(g, 4), final) if final >= 0 else round(g, 4))
    if k:
        last = max(at)
        for t in range(last - 1, turns):
            cum[t] = final          # exact, so final / M is the recorded efficiency
    return {"gains": cum, "stop_turn": stop}


def write_turn_paths(d: pathlib.Path) -> None:
    from baseagent.analytics.speed import control_key   # noqa: E402 (the key format the importer reads)
    rng = random.Random(17)
    lines = [json.loads(x) for x in gzip.decompress((d / "controls_v99_runs.jsonl.gz").read_bytes()).decode().splitlines() if x.strip()]
    first3 = {(w, a, None if q == "Qnone" else int(q[1:]), g) for w, a, q, g in CELLS[:3]}
    runs = []
    for ln in lines:
        if (ln["world"], ln["arm"], ln["Q"], ln["grid_step"]) not in first3 or ln["seed"] > 100010:
            continue
        m = TP_MAX_GAINS[ln["world"]]
        runs.append({"key": control_key(ln["world"], ln["arm"], ln["Q"], ln["grid_step"], ln["seed"]),
                     "trace_sha": ln["trace_sha"], "max_gains": m,
                     "periods": [_tp_path(rng, p["eff"] * m, p["ticks"], TP_TURNS_CONTROLS) for p in ln["periods"]]})
    doc = {"schema": "baseagent-turn-paths/v1", "kind": "controls", "turns": TP_TURNS_CONTROLS,
           "source": {"record": "controls_v99.json", "note": "SYNTHETIC"}, "config_sha256": CODE["config"],
           "made_by": {"tool": "analytics/fixtures_gen/exp1_shapes.py", "note": "SYNTHETIC: invented paths"}, "runs": runs}
    (d / "turn_paths_v99.json").write_text(json.dumps(doc, separators=(",", ":")) + "\n")
    t = d / "t51" / MODEL
    runs = []
    for f in sorted(t.glob("*_confirmatory_*.result.json")):
        r = json.loads(f.read_text())
        m, ms = TP_MAX_GAINS[r["world"]], r["measures"]
        later, dev = ms["eff_later"], rng.uniform(0, min(ms["eff_later"], 1 - ms["eff_later"], 0.1))
        effs = [ms["eff_first"], later + dev, later - dev, later + dev / 2, later - dev / 2]
        runs.append({"key": f.name[:-len(".result.json")], "trace_sha": r["trace_sha"], "max_gains": m,
                     "periods": [_tp_path(rng, e * m, rng.randint(5, TP_TURNS_T51), TP_TURNS_T51) for e in effs]})
    doc = {"schema": "baseagent-turn-paths/v1", "kind": "t51", "turns": TP_TURNS_T51,
           "source": {"folder": MODEL, "note": "SYNTHETIC"}, "config_sha256": CODE["config"],
           "made_by": {"tool": "analytics/fixtures_gen/exp1_shapes.py", "note": "SYNTHETIC: invented paths"}, "runs": runs}
    (d / "t51" / f"turn_paths_{MODEL}.json").write_text(json.dumps(doc, separators=(",", ":")) + "\n")
