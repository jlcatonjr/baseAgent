#!/usr/bin/env python3
"""Axis-by-axis significance analysis of the two-regime LLM battery (report #16).

Recomputes every figure in report #16 from per-cell results, using the SAME source mapping, dedupe and
usability rule as the dashboard aggregator (refresh_dashboard.py), so the report and the dashboard
cannot drift apart.

Axes analysed: seam, prompt regime (contentless vs informed), model, language, tooling (native vs WASM).

Statistics
  - pooled format_ok  = sum(fok_i * llm_calls_i) / sum(llm_calls_i)   (per-call rate, as the dashboard)
  - 95% CI            = cell-level percentile bootstrap (cells are the independent unit; calls within a
                        cell share a seed/world and are not independent)
  - axis effect tests = permutation tests on cell-level format_ok (label shuffles within a block/model)
  - multiplicity      = Benjamini-Hochberg within each test family (substrate, language, tooling, regime)
  - accuracy          = pooled sum(acc_agree_i) / sum(acc_n_i) over cells that carry the 2026-10-02 accuracy fields
                        (wasm/demo/decision-accuracy.mjs), with the chance baseline and a cell bootstrap CI. Computed
                        last, from its own RNG, so adding it leaves every format_ok figure unchanged. Rows written
                        before those fields existed carry a legacy `accuracy` (schelling = format_ok, others null)
                        and are not counted.
  - reanalysis_r17    = report #17 §8.2: the six WASM substrates drive ONE host-side JavaScript simulation, so they
                        are collapsed into one implementation ("js-world"; per seed, their calls and accepted picks
                        pooled), giving 6 implementations (5 native ports + js-world). The tests permute labels
                        within each seed (blocked). The within-WASM spread is reported as the noise floor. Also
                        computed last, from its own RNG (20261004), so every figure above is unchanged.

Usage: python3 experiments/battery/battery_significance.py [--repo PATH] [--boot N] [--perm N]
Writes: Projects/LLMWorkflowReliabilityABM/data/battery-significance-analysis.json
"""
import argparse
import json
import os
from collections import defaultdict

import numpy as np

SEAMS = ["schelling", "zi", "dga", "sugarscape"]
REGIMES = ["contentless", "informed"]
MODELS = ["gpt-5-nano", "qwen-2.5-7b", "llama-3.1-8b", "mistral-nemo", "jev-1.13"]
LANGS = ["python", "c", "cpp", "rust", "julia", "endojs"]
PAIRED_LANGS = ["c", "cpp", "rust", "julia", "endojs"]   # python has no node-native substrate

# The single source mapping, imported by refresh_dashboard.py. The first directory listed claims each model it
# contains; later directories fill only the remaining models.
# 2026-10-02 reruns (tmp/by-week/2026-W40/battery-reruns.plan.md):
#   - schelling informed: the non-llama models move from paid-schelling-rich (pre-v1 parser, temperature 0.7,
#     coverage gaps) to paid-schelling-clean-rich-t0.
#   - schelling contentless: qwen and mistral move to paid-schelling-clean-minimal-t0 (temperature 0); gpt and
#     jev stay in paid-schelling-clean-minimal-v1 (temperature does not apply to them).
SOURCES = {
    ("schelling", "contentless"): ["paid-schelling-llama-t0-minimal", "paid-schelling-clean-minimal-t0",
                                   "paid-schelling-clean-minimal-v1"],
    ("schelling", "informed"): ["paid-schelling-llama-t0-rich", "paid-schelling-clean-rich-t0"],
    ("zi", "contentless"): ["paid-zi-v1"],
    ("zi", "informed"): ["paid-zi-nodeup"],
    ("dga", "contentless"): ["paid-dga-v1"],
    ("dga", "informed"): ["paid-dga-nodeup"],
    ("sugarscape", "contentless"): ["paid-sugarscape-contentless"],
    ("sugarscape", "informed"): ["paid-sugarscape-nodeup"],
}


# A "substrate" is language x tooling x HOST PATH. paid_cell.mjs routes substrates to three different hosts,
# and the host decides which decision states are offered to the LLM (and, for dga, the ports simulate
# differently). Grouping by host path is what makes cross-substrate comparisons interpretable.
HOST_PATH = {
    "python-wasm": "wasm-host", "c-wasm": "wasm-host", "cpp-wasm": "wasm-host", "rust-wasm": "wasm-host",
    "endojs-wasm": "wasm-host",                      # model-hosts.mjs (in-process, transpiled guests)
    "julia-wasm": "julia-wasm-host",                 # julia_wasm_host.mjs
    "c-native": "native-host", "cpp-native": "native-host", "rust-native": "native-host",
    "julia-native": "native-host", "endojs-native": "native-host",   # native_augmented_host.mjs (stdio)
}

# P0-NAMES (2026-10-02; experiments/battery/substrate_keys.mjs is the source table, mirrored here). These substrates
# are NOT part of report #16: usable() drops their rows (substrate_kind wasm-cmd / wasm-inguest, and python-askline),
# so they can never enter a report-16 figure even if a row lands in a SOURCES directory. P0-PAID output must be
# written to NEW directories outside SOURCES and analysed separately; this map is for that analysis.
P0_HOST_PATH = {
    "python-askline": "native-host",                 # CPython ask_entry.py over the same stdio host
    "c-wasm-cmd": "native-host", "cpp-wasm-cmd": "native-host", "rust-wasm-cmd": "native-host",   # stdio host, wasip1
    "c-wasm-inguest": "inguest-host", "cpp-wasm-inguest": "inguest-host", "rust-wasm-inguest": "inguest-host",
    "julia-wasm-inguest": "inguest-host", "python-wasm-inguest": "inguest-host", "js-guest": "inguest-host",
    "endojs-guest": "inguest-host",                  # inguest_cell.mjs (typed decider -> the shared mediation)
}

# P0-NAMES aliases: the six report-#16 WASM keys were renamed <lang>-wasm-actuator; the OLD key stays the analysis id
# (historical rows keep their names), and a row written under the new name is read as its old key, so both pool.
SUBSTRATE_ALIASES = {"python-wasm": "python-wasm-actuator", "c-wasm": "c-wasm-actuator", "cpp-wasm": "cpp-wasm-actuator",
                     "rust-wasm": "rust-wasm-actuator", "endojs-wasm": "endojs-wasm-actuator",
                     "julia-wasm": "julia-wasm-actuator"}
LEGACY_ANALYSIS_ID = {new: old for old, new in SUBSTRATE_ALIASES.items()}
# (lang, tool) for keys whose name is not "<lang>-<tool>"; tool "wasm-cmd"/"wasm-inguest" keeps them out of the
# native-vs-wasm tooling test and the js-world collapse (both select tool == "wasm" / WASM_SUBS).
LANG_TOOL = {"python-askline": ("python", "askline"),
             "c-wasm-cmd": ("c", "wasm-cmd"), "cpp-wasm-cmd": ("cpp", "wasm-cmd"), "rust-wasm-cmd": ("rust", "wasm-cmd"),
             "c-wasm-inguest": ("c", "wasm-inguest"), "cpp-wasm-inguest": ("cpp", "wasm-inguest"),
             "rust-wasm-inguest": ("rust", "wasm-inguest"), "julia-wasm-inguest": ("julia", "wasm-inguest"),
             "python-wasm-inguest": ("python", "wasm-inguest"), "js-guest": ("js", "wasm-inguest"),
             "endojs-guest": ("endojs", "wasm-inguest")}
NEW_SUBSTRATES = list(LANG_TOOL)


def analysis_id(sub):
    """The id a row's substrate is aggregated under (a <lang>-wasm-actuator row -> its historical key)."""
    return LEGACY_ANALYSIS_ID.get(sub, sub)


def lang_tool(sub):
    return LANG_TOOL.get(sub) or tuple(sub.rsplit("-", 1))

# Known-contaminated (seam, regime) -> substrates, excluded from every figure.
# Empty since 2026-10-01: the julia-wasm sugarscape-contentless cells that received the informed prompt (I-1)
# were fixed (27f7c24), quarantined to runs.quarantine-20261001.jsonl and rerun; a julia-native bridge showed
# no date drift. Add an entry here if a new contamination is found.
CONTAMINATED = {}


# Report #16 analyses only these kinds (historical rows carry no substrate_kind: they are native or wasm-actuator).
REPORT16_KINDS = {None, "native", "wasm-actuator"}


def in_report16(r):
    return r.get("substrate_kind") in REPORT16_KINDS and analysis_id(r.get("substrate")) not in NEW_SUBSTRATES


def usable(r):
    return (r.get("format_ok") is not None and bool(r.get("llm_calls"))
            and r.get("substrate") != "python-native"
            and not r.get("stub_backend")           # a zero-spend stub row (stub_backend.mjs) never enters a figure
            and in_report16(r))                     # P0-NAMES wasm-cmd / wasm-inguest / python-askline rows never do


# ---- the lean wave (2026-10): a SEPARATE block set, never pooled with report #16 ---------------------------------
# Layout from the wave launcher (baseagent-26): <inloop>/wave-lean-2026-10/<pool>/runs.jsonl, plus an optional SIBLING
# <inloop>/wave-lean-2026-10/<pool>.charges-fallback.jsonl, written only when the runs.jsonl append failed (so the two
# never overlap). Spend follows experiments/battery/prior_spend.mjs exactly (wave_spend below).
# main/*: qwen, llama, mistral, jev x seeds 0-24 x 16 substrates; r1min/*: gpt-5-nano x seeds 0-9 x 12 substrates.
WAVE_LEAN_ROOT = "wave-lean-2026-10"
WAVE_LEAN_POOLS = {
    ("schelling", "contentless"): ["main/schelling-contentless"],
    ("schelling", "informed"): ["main/schelling-informed"],
    ("sugarscape", "contentless"): ["main/sugarscape-contentless"],
    ("sugarscape", "informed"): ["main/sugarscape-informed", "r1min/sugarscape-informed"],
    ("zi", "informed"): ["main/zi-informed", "r1min/zi-informed"],
}
WAVE_LEAN_SUBSTRATES = ["c-native", "cpp-native", "rust-native", "julia-native", "endojs-native",
                        "c-wasm-cmd", "cpp-wasm-cmd", "rust-wasm-cmd",
                        "c-wasm-inguest", "cpp-wasm-inguest", "rust-wasm-inguest", "julia-wasm-inguest",
                        "python-wasm-inguest", "js-guest", "endojs-guest", "python-askline"]


def usable_wave(r):
    """A lean-wave cell counts iff it has a real format_ok and >0 provider calls and is not a stub row. Unlike
    usable(), every substrate kind is admitted: that is the point of the wave."""
    return r.get("format_ok") is not None and bool(r.get("llm_calls")) and not r.get("stub_backend")


def _num(v):
    try:
        x = float(v)
    except (TypeError, ValueError):
        return 0.0
    return x if x > 0 and x == x and x != float("inf") else 0.0


def wave_spend(path):
    """Spend recorded in one file, as prior_spend.mjs readSpendFile: per LIVE row (stub rows skipped),
    actual = cost and charged = charged_upper_bound + unsettled (a killed/crashed cell's bound; it is never usable,
    so this is the only place its spend appears). An unparseable line is counted: its spend is unknown."""
    t = {"actual": 0.0, "charged": 0.0, "live_rows": 0, "stub_rows": 0, "unparsed": 0}
    if not os.path.exists(path):
        return t
    with open(path) as fh:
        for line in fh:
            if not line.strip():
                continue
            try:
                r = json.loads(line)
            except json.JSONDecodeError:
                t["unparsed"] += 1
                continue
            if not isinstance(r, dict):
                t["unparsed"] += 1
                continue
            if r.get("stub_backend"):
                t["stub_rows"] += 1
                continue
            t["live_rows"] += 1
            t["actual"] += _num(r.get("cost"))
            t["charged"] += _num(r.get("charged_upper_bound")) + _num(r.get("unsettled"))
    return t


def load_wave_lean(inloop):
    """-> (blocks {(seam, regime): [cell]}, info). The latest usable row per (substrate, model, seed) within a pool
    (a resumed pool can re-emit a cell). info: per pool, rows read / usable cells / duplicates dropped, and the
    charges-fallback rows (count and cost; spend only)."""
    root = os.path.join(inloop, WAVE_LEAN_ROOT)
    blocks, info = {}, {"root": os.path.relpath(root, os.path.dirname(os.path.dirname(inloop))), "pools": {}}
    for (seam, regime), pools in WAVE_LEAN_POOLS.items():
        cells = []
        for pool in pools:
            rows = read_rows(os.path.join(root, pool, "runs.jsonl"))
            latest = {}
            for r in rows:
                if usable_wave(r):
                    latest[(r.get("substrate"), r.get("model"), r.get("seed"))] = r
            sr = wave_spend(os.path.join(root, pool, "runs.jsonl"))
            sf = wave_spend(os.path.join(root, pool + ".charges-fallback.jsonl"))
            actual, charged = sr["actual"] + sf["actual"], sr["charged"] + sf["charged"]
            info["pools"][pool] = {"rows": len(rows), "cells": len(latest),
                                   "duplicates_dropped": sum(1 for r in rows if usable_wave(r)) - len(latest),
                                   "spend_usd": {"actual": round(actual, 4), "charged_upper_bound_and_unsettled":
                                                 round(charged, 4), "total": round(actual + charged, 4)},
                                   "charges_fallback_rows": sf["live_rows"],
                                   "unparsed_lines": sr["unparsed"] + sf["unparsed"]}
            for (sub, model, seed), r in latest.items():
                cells.append({"substrate": sub, "kind": r.get("substrate_kind"), "model": model, "seed": seed,
                              "pool": pool, "fok": float(r["format_ok"]), "calls": int(r["llm_calls"]),
                              "cost": float(r.get("cost") or 0.0), "anomaly": bool(r.get("anomaly")),
                              **acc_fields(r)})
        blocks[(seam, regime)] = cells
    return blocks, info


def wave_lean_summary(blocks, info, rng, B):
    """The lean wave's own figures: per block x model, format_ok and accuracy, with the accuracy basis carried."""
    if not any(blocks.values()):
        return {"status": "no data", "root": info["root"], "pools": info["pools"]}
    out = {"status": "data", "root": info["root"], "pools": info["pools"], "substrates": WAVE_LEAN_SUBSTRATES,
           "spend_usd_total": round(sum(p["spend_usd"]["total"] for p in info["pools"].values()), 4),
           "blocks": {}}
    for (s, g), cells in blocks.items():
        blk = {"cells": len(cells), "calls": sum(c["calls"] for c in cells),
               "cost_usd": round(sum(c["cost"] for c in cells), 4),
               "anomaly_cells": sum(1 for c in cells if c["anomaly"]), "models": {}}
        for m in MODELS:
            cs = [c for c in cells if c["model"] == m]
            if not cs:
                blk["models"][m] = None
                continue
            a, ch, n, k = pooled_acc(cs)
            bases, sources, prov = acc_basis_summary(cs)
            kinds = sorted({c["kind"] or "unknown" for c in cs})
            blk["models"][m] = {
                "fok": r4(pooled(cs)), "ci95": [r4(x) for x in boot_ci(cs, rng, B) or []] or None,
                "n_cells": len(cs), "calls": sum(c["calls"] for c in cs),
                "seeds": sorted({c["seed"] for c in cs}), "pools": sorted({c["pool"] for c in cs}),
                "accuracy": None if a is None else {"accuracy": r4(a), "chance": r4(ch), "lift": r4(a - ch),
                                                    "decisions": n, "n_cells": k,
                                                    "basis": bases, "source": sources, "provisional": prov},
                "by_kind": {kd: {"fok": r4(pooled([c for c in cs if (c["kind"] or "unknown") == kd])),
                                 "n": sum(1 for c in cs if (c["kind"] or "unknown") == kd)} for kd in kinds},
            }
        out["blocks"][f"{s}|{g}"] = blk
    return out


def read_rows(path):
    if not os.path.exists(path):
        return []
    out = []
    with open(path) as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    return out


def load_block(inloop, seam, regime, exclude_contaminated=True):
    """Return (cells, provenance). cells: list of dicts, one per distinct (substrate, model, seed).
    Contaminated substrates (CONTAMINATED) are dropped unless exclude_contaminated=False."""
    cells, prov, claimed = [], {}, set()
    bad = CONTAMINATED.get((seam, regime), set()) if exclude_contaminated else set()
    for dname in SOURCES[(seam, regime)]:
        latest = {}
        for r in read_rows(os.path.join(inloop, dname, "runs.jsonl")):
            if usable(r):
                latest[(analysis_id(r["substrate"]), r["model"], r.get("seed"))] = r
        take = {k[1] for k in latest} - claimed
        for (sub, model, seed), r in latest.items():
            if model not in take or sub in bad:
                continue
            lang, tool = lang_tool(sub)
            cells.append({
                "substrate": sub, "lang": lang, "tool": tool, "model": model, "seed": seed,
                "fok": float(r["format_ok"]), "calls": int(r["llm_calls"]),
                "cost": float(r.get("cost") or 0.0),
                "total_tokens": r.get("total_tokens"),
                "prompt_tokens_mean": r.get("prompt_tokens_mean"),
                "completion_tokens_sum": r.get("completion_tokens_sum"),
                "parser_version": r.get("parser_version"),
                **acc_fields(r),
            })
        for m in take:
            prov[m] = dname
        claimed |= take
    return cells, prov


def acc_fields(r):
    """The accuracy counts of one row, or zeros when the row predates them (see the module docstring)."""
    n = r.get("acc_n")
    if not isinstance(n, int) or n <= 0:
        return {"acc_n": 0, "acc_agree": 0, "acc_chance": None, "acc_basis": None, "acc_source": None}
    agree = r.get("acc_agree")
    if not isinstance(agree, int):
        agree = int(round((r.get("accuracy") or 0.0) * n))
    # accuracy_basis / accuracy_source (rows from the lean wave on; absent = None): what the score is measured
    # against (e.g. schelling "rule-agreement (provisional; ...)") and who computed it (host / port / guest).
    return {"acc_n": n, "acc_agree": agree, "acc_chance": r.get("accuracy_chance"),
            "acc_basis": r.get("accuracy_basis"), "acc_source": r.get("accuracy_source")}


def acc_basis_summary(cs):
    """-> (sorted bases, sorted sources, provisional?) over the cells that carry accuracy."""
    scored = [c for c in cs if c["acc_n"] > 0]
    bases = sorted({c["acc_basis"] for c in scored if c.get("acc_basis")})
    sources = sorted({c["acc_source"] for c in scored if c.get("acc_source")})
    return bases, sources, any("provisional" in b for b in bases)


def pooled_acc(cs):
    """-> (accuracy, chance, decisions, cells) over the cells that carry accuracy, or Nones when none do."""
    cs = [c for c in cs if c["acc_n"] > 0]
    n = sum(c["acc_n"] for c in cs)
    if not n:
        return None, None, 0, 0
    chance = sum(c["acc_chance"] * c["acc_n"] for c in cs if c["acc_chance"] is not None) / n
    return sum(c["acc_agree"] for c in cs) / n, chance, n, len(cs)


def boot_ci_acc(cs, rng, B):
    cs = [c for c in cs if c["acc_n"] > 0]
    if len(cs) < 2:
        return None
    agree = np.array([c["acc_agree"] for c in cs], dtype=float)
    n = np.array([c["acc_n"] for c in cs], dtype=float)
    idx = rng.integers(0, len(cs), size=(B, len(cs)))
    est = agree[idx].sum(1) / n[idx].sum(1)
    return [float(np.percentile(est, 2.5)), float(np.percentile(est, 97.5))]


def pooled(cs):
    w = sum(c["fok"] * c["calls"] for c in cs)
    n = sum(c["calls"] for c in cs)
    return w / n if n else None


def boot_ci(cs, rng, B):
    if len(cs) < 2:
        return None
    fok = np.array([c["fok"] for c in cs])
    calls = np.array([c["calls"] for c in cs], dtype=float)
    idx = rng.integers(0, len(cs), size=(B, len(cs)))
    est = (fok[idx] * calls[idx]).sum(1) / calls[idx].sum(1)
    return [float(np.percentile(est, 2.5)), float(np.percentile(est, 97.5))]


def boot_diff(a, b, rng, B):
    """Bootstrap CI for pooled(a) - pooled(b), resampling cells within each group."""
    if len(a) < 2 or len(b) < 2:
        return None
    def arr(cs):
        return np.array([c["fok"] for c in cs]), np.array([c["calls"] for c in cs], dtype=float)
    fa, ca = arr(a)
    fb, cb = arr(b)
    ia = rng.integers(0, len(a), size=(B, len(a)))
    ib = rng.integers(0, len(b), size=(B, len(b)))
    ea = (fa[ia] * ca[ia]).sum(1) / ca[ia].sum(1)
    eb = (fb[ib] * cb[ib]).sum(1) / cb[ib].sum(1)
    d = ea - eb
    return [float(np.percentile(d, 2.5)), float(np.percentile(d, 97.5))]


def between_ss(values, labels):
    grand = values.mean()
    ss = 0.0
    for g in np.unique(labels):
        v = values[labels == g]
        ss += len(v) * (v.mean() - grand) ** 2
    return ss


def perm_test(values, labels, rng, P):
    """Permutation p-value for heterogeneity of group means (between-group sum of squares)."""
    values = np.asarray(values, dtype=float)
    labels = np.asarray(labels)
    if len(np.unique(labels)) < 2 or values.std() == 0:
        return 1.0
    obs = between_ss(values, labels)
    hits = 0
    for _ in range(P):
        if between_ss(values, rng.permutation(labels)) >= obs - 1e-12:
            hits += 1
    return (hits + 1) / (P + 1)


def bh(pvals):
    """Benjamini-Hochberg adjusted p-values (dict key -> q)."""
    items = sorted(pvals.items(), key=lambda kv: kv[1])
    m = len(items)
    q, prev = {}, 1.0
    for rank in range(m, 0, -1):
        k, p = items[rank - 1]
        prev = min(prev, p * m / rank)
        q[k] = prev
    return q


WASM_SUBS = ["python-wasm", "c-wasm", "cpp-wasm", "rust-wasm", "endojs-wasm", "julia-wasm"]
NATIVE_SUBS = ["c-native", "cpp-native", "rust-native", "julia-native", "endojs-native"]
IMPLS = NATIVE_SUBS + ["js-world"]


def collapse_wasm(cs):
    """Per seed, pool the WASM cells into one js-world cell (calls-weighted format_ok); native cells pass through.
    Returns cells {impl, seed, fok, calls}."""
    out, by_seed = [], defaultdict(list)
    for c in cs:
        if c["substrate"] in WASM_SUBS:
            by_seed[c["seed"]].append(c)
        elif c["substrate"] in NATIVE_SUBS:
            out.append({"impl": c["substrate"], "seed": c["seed"], "fok": c["fok"], "calls": c["calls"]})
    for seed, g in by_seed.items():
        n = sum(c["calls"] for c in g)
        if n:
            out.append({"impl": "js-world", "seed": seed, "fok": sum(c["fok"] * c["calls"] for c in g) / n, "calls": n})
    return out


def perm_test_blocked(values, labels, blocks, rng, P):
    """Permutation p for heterogeneity of label means, shuffling labels only within each block (seed)."""
    values = np.asarray(values, dtype=float)
    labels = np.asarray(labels)
    blocks = np.asarray(blocks)
    if len(np.unique(labels)) < 2 or values.std() == 0:
        return 1.0
    idx = [np.flatnonzero(blocks == b) for b in np.unique(blocks)]
    obs = between_ss(values, labels)
    hits = 0
    for _ in range(P):
        lab = labels.copy()
        for ix in idx:
            lab[ix] = rng.permutation(lab[ix])
        if between_ss(values, lab) >= obs - 1e-12:
            hits += 1
    return (hits + 1) / (P + 1)


def pooled_by(cs, key, k):
    sel = [c for c in cs if c[key] == k]
    n = sum(c["calls"] for c in sel)
    return sum(c["fok"] * c["calls"] for c in sel) / n if n else None


def r4(x):
    return None if x is None else round(x, 4)


def reanalysis_r17(blocks, args):
    """Report #17 §8.2 (see the module docstring)."""
    rrng = np.random.default_rng(20261004)
    res = {"method": "6 implementations = 5 native ports + js-world (the 6 WASM cells of each seed pooled); "
                     "permutation tests shuffle labels within seed; noise floor = spread among the WASM substrates "
                     "(the same JavaScript simulation); host contrast = mean over seeds of (native-pooled - js-world), "
                     "bootstrap CI over seeds, sign-flip p",
           "wasm_substrates": WASM_SUBS, "native_substrates": NATIVE_SUBS,
           "noise_floor": {}, "implementation": {}, "host_contrast": {}, "power_sugarscape_contentless": {}}
    fam = {}
    for (s, g), cells in blocks.items():
        key = f"{s}|{g}"
        for m in MODELS:
            cs = [c for c in cells if c["model"] == m]
            if not cs:
                continue
            # noise floor: the WASM substrates run one simulation, so their spread is LLM/provider noise (+ driver)
            nf = {}
            for label, subs in (("wasm_host_5", WASM_SUBS[:5]), ("all_wasm_6", WASM_SUBS)):
                w = [c for c in cs if c["substrate"] in subs]
                per = [pooled([c for c in w if c["substrate"] == u]) for u in subs]
                per = [x for x in per if x is not None]
                nf[label] = None if len(per) < 2 else {
                    "range": r4(max(per) - min(per)), "n_substrates": len(per),
                    "p_blocked": r4(perm_test_blocked([c["fok"] for c in w], [c["substrate"] for c in w],
                                                      [c["seed"] for c in w], rrng, args.perm))}
            res["noise_floor"][f"{key}|{m}"] = nf
            # implementation test over 6 implementations
            ic = collapse_wasm(cs)
            per = {i: pooled_by(ic, "impl", i) for i in IMPLS}
            vals = [v for v in per.values() if v is not None]
            if len(vals) >= 2:
                p = perm_test_blocked([c["fok"] for c in ic], [c["impl"] for c in ic], [c["seed"] for c in ic],
                                      rrng, args.perm)
                fam[f"{key}|{m}"] = p
                res["implementation"][f"{key}|{m}"] = {
                    "by_impl": {i: r4(v) for i, v in per.items()}, "range": r4(max(vals) - min(vals)),
                    "noise_floor_range": (nf["wasm_host_5"] or {}).get("range"), "p_blocked": p,
                    "n_cells": len(ic)}
            # host contrast: per seed, the 5 native implementations pooled vs js-world (paired over seeds)
            seeds = sorted({c["seed"] for c in ic})
            diffs = []
            for sd in seeds:
                nat = [c for c in ic if c["seed"] == sd and c["impl"] != "js-world"]
                js = [c for c in ic if c["seed"] == sd and c["impl"] == "js-world"]
                if nat and js:
                    nn = sum(c["calls"] for c in nat)
                    diffs.append(sum(c["fok"] * c["calls"] for c in nat) / nn - js[0]["fok"])
            if len(diffs) >= 2:
                d = np.array(diffs)
                boot = d[rrng.integers(0, len(d), size=(args.boot, len(d)))].mean(1)
                flips = rrng.choice([-1.0, 1.0], size=(args.perm, len(d)))
                p_sf = ((np.abs((flips * d).mean(1)) >= abs(d.mean()) - 1e-12).sum() + 1) / (args.perm + 1)
                res["host_contrast"][f"{key}|{m}"] = {
                    "native_minus_jsworld": r4(float(d.mean())),
                    "ci95": [r4(float(np.percentile(boot, 2.5))), r4(float(np.percentile(boot, 97.5)))],
                    "p_signflip": r4(float(p_sf)), "n_seeds": len(d)}
    q = bh(fam) if fam else {}
    for k, v in res["implementation"].items():
        v["q_bh"] = r4(q.get(k))
        v["p_blocked"] = r4(v["p_blocked"])
    # power over 6 implementations (report #16 §4.4 restated): shift one random implementation by d
    prng = np.random.default_rng(20261005)
    for m in ("llama-3.1-8b", "gpt-5-nano"):
        ic = collapse_wasm([c for c in blocks[("sugarscape", "contentless")] if c["model"] == m])
        if not ic:
            continue
        f = np.array([c["fok"] for c in ic])
        lab = np.array([c["impl"] for c in ic])
        blk = np.array([c["seed"] for c in ic])
        res["power_sugarscape_contentless"][m] = {}
        for dd in (0.02, 0.04, 0.06):
            hits, R = 0, 300
            for _ in range(R):
                g0 = prng.choice(np.unique(lab))
                ff = f.copy()
                ff[lab == g0] = np.clip(ff[lab == g0] - dd, 0, 1)
                hits += perm_test_blocked(ff, lab, blk, prng, 300) < 0.05
            res["power_sugarscape_contentless"][m][f"{dd:.2f}"] = r4(hits / R)
    res["power_method"] = ("shift one random implementation (of 6) by d; seed-blocked permutation test (300 perms); "
                           "p<0.05; 300 replicates; seed 20261005")
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", default=os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    ap.add_argument("--boot", type=int, default=2000)
    ap.add_argument("--perm", type=int, default=2000)
    args = ap.parse_args()
    rng = np.random.default_rng(20261001)
    inloop = os.path.join(args.repo, "experiments", "results", "inloop")

    blocks, provenance = {}, {}
    for s in SEAMS:
        for g in REGIMES:
            blocks[(s, g)], provenance[f"{s}|{g}"] = load_block(inloop, s, g)

    out = {"meta": {"boot": args.boot, "perm": args.perm, "seed": 20261001,
                    "sources": {f"{s}|{g}": v for (s, g), v in SOURCES.items()},
                    "model_provenance": provenance},
           "blocks": {}, "tests": {}}

    fam = {"substrate": {}, "language": {}, "tooling": {}, "regime": {}}
    tooling, language, substrate_detail, regime = {}, {}, {}, {}

    for (s, g), cells in blocks.items():
        key = f"{s}|{g}"
        blk = {"cells": len(cells), "calls": sum(c["calls"] for c in cells),
               "cost_usd": round(sum(c["cost"] for c in cells), 4), "models": {}}
        for m in MODELS:
            cs = [c for c in cells if c["model"] == m]
            if not cs:
                blk["models"][m] = None
                continue
            foks = np.array([c["fok"] for c in cs])
            tok = [c["total_tokens"] for c in cs if c["total_tokens"] is not None]
            ptm = [c["prompt_tokens_mean"] for c in cs if c["prompt_tokens_mean"] is not None]
            blk["models"][m] = {
                "fok": r4(pooled(cs)), "ci95": [r4(x) for x in boot_ci(cs, rng, args.boot) or []] or None,
                "n_cells": len(cs), "calls": sum(c["calls"] for c in cs),
                "cell_fok_quantiles": {q: r4(float(np.quantile(foks, q / 100))) for q in (5, 25, 50, 75, 95)},
                "share_cells_fok_1": r4(float((foks == 1.0).mean())),
                "share_cells_fok_0": r4(float((foks == 0.0).mean())),
                "parser_versions": sorted({str(c["parser_version"]) for c in cs}),
                "cost_usd": round(sum(c["cost"] for c in cs), 4),
                "total_tokens": int(sum(tok)) if tok else None,
                "token_cells": len(tok),
                "prompt_tokens_mean": r4(float(np.mean(ptm))) if ptm else None,
                "by_substrate": {sub: {"fok": r4(pooled([c for c in cs if c["substrate"] == sub])),
                                       "n": sum(1 for c in cs if c["substrate"] == sub)}
                                 for sub in sorted({c["substrate"] for c in cs})},
            }

            # --- substrate heterogeneity (11 substrates) ---
            p = perm_test(foks, [c["substrate"] for c in cs], rng, args.perm)
            subs = [v["fok"] for v in blk["models"][m]["by_substrate"].values() if v["fok"] is not None]
            fam["substrate"][f"{key}|{m}"] = p
            substrate_detail[f"{key}|{m}"] = {"p": p, "range": r4(max(subs) - min(subs)) if subs else None,
                                              "min": r4(min(subs)) if subs else None,
                                              "max": r4(max(subs)) if subs else None}

            # --- language heterogeneity (native+wasm pooled per language) ---
            p = perm_test(foks, [c["lang"] for c in cs], rng, args.perm)
            fam["language"][f"{key}|{m}"] = p
            language[f"{key}|{m}"] = {"p": p, "by_lang": {L: r4(pooled([c for c in cs if c["lang"] == L]))
                                                         for L in LANGS}}

            # --- tooling: native vs wasm over the 5 languages that have both ---
            nat = [c for c in cs if c["lang"] in PAIRED_LANGS and c["tool"] == "native"]
            was = [c for c in cs if c["lang"] in PAIRED_LANGS and c["tool"] == "wasm"]
            if nat and was:
                sub = [c for c in cs if c["lang"] in PAIRED_LANGS]
                p = perm_test(np.array([c["fok"] for c in sub]), [c["tool"] for c in sub], rng, args.perm)
                fam["tooling"][f"{key}|{m}"] = p
                tooling[f"{key}|{m}"] = {
                    "native": r4(pooled(nat)), "wasm": r4(pooled(was)),
                    "diff_wasm_minus_native": r4(pooled(was) - pooled(nat)),
                    "ci95": [r4(x) for x in boot_diff(was, nat, rng, args.boot) or []] or None,
                    "n_native": len(nat), "n_wasm": len(was), "p": p,
                    "per_lang": {L: {"native": r4(pooled([c for c in nat if c["lang"] == L])),
                                     "wasm": r4(pooled([c for c in was if c["lang"] == L]))}
                                 for L in PAIRED_LANGS},
                }
        out["blocks"][key] = blk

    # --- regime: informed - contentless, same path, per seam x model ---
    for s in SEAMS:
        for m in MODELS:
            a = [c for c in blocks[(s, "informed")] if c["model"] == m]
            b = [c for c in blocks[(s, "contentless")] if c["model"] == m]
            if not a or not b:
                continue
            fa = np.array([c["fok"] for c in a] + [c["fok"] for c in b])
            lab = ["i"] * len(a) + ["c"] * len(b)
            p = perm_test(fa, lab, rng, args.perm)
            fam["regime"][f"{s}|{m}"] = p
            regime[f"{s}|{m}"] = {"contentless": r4(pooled(b)), "informed": r4(pooled(a)),
                                  "delta": r4(pooled(a) - pooled(b)),
                                  "ci95": [r4(x) for x in boot_diff(a, b, rng, args.boot) or []] or None,
                                  "n_informed": len(a), "n_contentless": len(b), "p": p}

    for name, table in (("substrate", substrate_detail), ("language", language),
                        ("tooling", tooling), ("regime", regime)):
        q = bh(fam[name]) if fam[name] else {}
        for k, v in table.items():
            v["q_bh"] = r4(q.get(k))
            v["p"] = r4(v["p"])
        out["tests"][name] = table

    # --- integrity: port equivalence (ABM outcome + decisions per cell) per substrate, qwen as a near-noiseless probe ---
    integ = {"port_equivalence": {}, "corrected": {}, "regime_by_host": {}}
    for (s, g) in SOURCES:
        rows = []
        for d in SOURCES[(s, g)]:
            rows += [r for r in read_rows(os.path.join(inloop, d, "runs.jsonl"))
                     if r.get("model") == "qwen-2.5-7b" and isinstance(r.get("metric"), (int, float))]
        table = {}
        for sub in HOST_PATH:
            v = [r for r in rows if analysis_id(r.get("substrate")) == sub and not r.get("stub_backend") and in_report16(r)]
            if v:
                table[sub] = {"host": HOST_PATH[sub], "metric_mean": r4(float(np.mean([r["metric"] for r in v]))),
                              "decisions_mean": int(np.mean([r.get("calls") or 0 for r in v])),
                              "prompt_tokens_mean": r4(float(np.mean([r["prompt_tokens_mean"] for r in v
                                                                     if r.get("prompt_tokens_mean") is not None])))
                              if any(r.get("prompt_tokens_mean") is not None for r in v) else None}
        integ["port_equivalence"][f"{s}|{g}"] = table

    # --- corrected sugarscape: drop the contaminated julia-wasm contentless cells everywhere it matters ---
    for (s, g), bad in CONTAMINATED.items():
        raw, _ = load_block(inloop, s, g, exclude_contaminated=False)
        clean = [c for c in raw if c["substrate"] not in bad]
        integ["corrected"][f"{s}|{g}"] = {"excluded_substrates": sorted(bad), "excluded_cells": len(raw) - len(clean),
                                          "uncorrected_fok": {m: r4(pooled([c for c in raw if c["model"] == m]))
                                                              for m in MODELS}, "models": {}}
        for m in MODELS:
            cs = [c for c in clean if c["model"] == m]
            if not cs:
                continue
            foks = np.array([c["fok"] for c in cs])
            p = perm_test(foks, [c["substrate"] for c in cs], rng, args.perm)
            subs = [pooled([c for c in cs if c["substrate"] == u]) for u in sorted({c["substrate"] for c in cs})]
            ia = [c for c in blocks[(s, "informed")] if c["model"] == m and c["substrate"] not in bad]
            integ["corrected"][f"{s}|{g}"]["models"][m] = {
                "fok": r4(pooled(cs)), "ci95": [r4(x) for x in boot_ci(cs, rng, args.boot) or []] or None,
                "n_cells": len(cs), "substrate_range": r4(max(subs) - min(subs)), "substrate_p": r4(p),
                "regime_delta_informed_minus_this": r4(pooled(ia) - pooled(cs)) if ia else None,
                "regime_delta_ci95": [r4(x) for x in boot_diff(ia, cs, rng, args.boot) or []] or None,
            }

    # --- regime delta within each host path (a port is compared only with itself across regimes) ---
    for s in SEAMS:
        for m in MODELS:
            per = {}
            for hp in ("native-host", "wasm-host", "julia-wasm-host"):
                bad = CONTAMINATED.get((s, "contentless"), set())
                a = [c for c in blocks[(s, "informed")] if c["model"] == m and HOST_PATH.get(c["substrate"]) == hp
                     and c["substrate"] not in bad]
                b = [c for c in blocks[(s, "contentless")] if c["model"] == m and HOST_PATH.get(c["substrate"]) == hp
                     and c["substrate"] not in bad]
                if a and b:
                    per[hp] = {"contentless": r4(pooled(b)), "informed": r4(pooled(a)),
                               "delta": r4(pooled(a) - pooled(b)), "n": [len(b), len(a)]}
            if per:
                integ["regime_by_host"][f"{s}|{m}"] = per
    out["integrity"] = integ

    # --- power of the sugarscape substrate test (report #16 §4.4): shift one random substrate's cells down by d
    # and count how often the permutation test detects heterogeneity at p < 0.05. Fixed seed, so traceable.
    prng = np.random.default_rng(20261002)
    power = {}
    for m in ("llama-3.1-8b", "gpt-5-nano"):
        cs = [c for c in blocks[("sugarscape", "contentless")] if c["model"] == m]
        if not cs:   # a partial results tree (e.g. a smoke run) may lack this model
            continue
        f = np.array([c["fok"] for c in cs])
        lab = np.array([c["substrate"] for c in cs])
        power[m] = {}
        for d in (0.02, 0.04, 0.06):
            hits, R = 0, 300
            for _ in range(R):
                g = prng.choice(np.unique(lab))
                ff = f.copy()
                ff[lab == g] = np.clip(ff[lab == g] - d, 0, 1)
                hits += perm_test(ff, lab, prng, 300) < 0.05
            power[m][f"{d:.2f}"] = r4(hits / R)
    out["power_sugarscape_contentless_substrate"] = {
        "method": "shift one random substrate by d; permutation test (300 perms); p<0.05; 300 replicates; seed 20261002",
        "power": power}

    # --- accuracy (2026-10-02 definition; wasm/demo/decision-accuracy.mjs). Own RNG, computed last: see docstring.
    arng = np.random.default_rng(20261003)
    acc_out = {"definition": "share of valid picks inside the decision's optimal set; schelling/sugarscape/dga = "
                             "the rule's optimal set, zi = TAKE agreement (only when a strictly profitable quote "
                             "stands); chance = mean |optimal|/n over the same decisions",
               "kind": {"schelling": "rule", "sugarscape": "rule", "dga": "rule", "zi": "take"},
               "blocks": {}, "regime": {}}
    for (s, g), cells in blocks.items():
        key = f"{s}|{g}"
        acc_out["blocks"][key] = {}
        for m in MODELS:
            cs = [c for c in cells if c["model"] == m]
            a, ch, n, k = pooled_acc(cs)
            bases, sources, prov = acc_basis_summary(cs)
            acc_out["blocks"][key][m] = None if a is None else {
                "accuracy": r4(a), "chance": r4(ch), "lift": r4(a - ch),
                "ci95": [r4(x) for x in boot_ci_acc(cs, arng, args.boot) or []] or None,
                "decisions": n, "n_cells": k, "cells_without_accuracy": len(cs) - k,
                "basis": bases, "source": sources, "provisional": prov}
    for s in SEAMS:
        for m in MODELS:
            ai, chi, ni, _ = pooled_acc([c for c in blocks[(s, "informed")] if c["model"] == m])
            ac, chc, nc, _ = pooled_acc([c for c in blocks[(s, "contentless")] if c["model"] == m])
            if ai is not None and ac is not None:
                acc_out["regime"][f"{s}|{m}"] = {"contentless": r4(ac), "informed": r4(ai), "delta": r4(ai - ac),
                                                 "chance_contentless": r4(chc), "chance_informed": r4(chi)}
    acc_out["cells_with_accuracy"] = sum(1 for cells in blocks.values() for c in cells if c["acc_n"] > 0)
    out["accuracy"] = acc_out

    out["reanalysis_r17"] = reanalysis_r17(blocks, args)

    run_cells = sum(len(load_block(inloop, s, g, exclude_contaminated=False)[0]) for (s, g) in SOURCES)
    out["totals"] = {
        "cells_run": run_cells,
        "cells": sum(b["cells"] for b in out["blocks"].values()),
        "calls": sum(b["calls"] for b in out["blocks"].values()),
        "cost_usd_canonical_cells": round(sum(b["cost_usd"] for b in out["blocks"].values()), 2),
    }

    # The lean wave: its own section, never pooled into any figure above.
    wb, winfo = load_wave_lean(inloop)
    out["lean_wave"] = wave_lean_summary(wb, winfo, np.random.default_rng(20261004), args.boot)

    dst = os.path.join(args.repo, "Projects", "LLMWorkflowReliabilityABM", "data",
                       "battery-significance-analysis.json")
    with open(dst, "w") as fh:
        json.dump(out, fh, indent=1, sort_keys=False)
    print("wrote", dst)
    print("totals", out["totals"])


if __name__ == "__main__":
    main()
