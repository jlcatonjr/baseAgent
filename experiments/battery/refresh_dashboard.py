#!/usr/bin/env python3
"""
refresh_dashboard.py -- reusable dashboard-refresh pipeline for the
LLMWorkflowReliabilityABM battery.

Regenerates, from the CURRENT on-disk battery results under
experiments/results/inloop/<run>/runs.jsonl:

  1. Projects/LLMWorkflowReliabilityABM/dashboard/data/reliability-two-regime.json
  2. Projects/LLMWorkflowReliabilityABM/dashboard/data/token-usage.json
  3. Projects/LLMWorkflowReliabilityABM/dashboard/battery-reliability-dashboard.html
     (self-contained; the two JSON objects are injected inline)
  4. experiments/results/inloop/battery_reliability.html   (working mirror copy of #3)

Everything else is read-only. This script never touches git and never touches
any running process. It only WRITES the four output files above (+ optional
verification print).

--------------------------------------------------------------------------------
REVERSE-ENGINEERED CANONICAL SOURCE MAPPING  (run dir -> (seam, regime))
--------------------------------------------------------------------------------
Regime is determined by the RUN, not by the per-row `prompt_mode` field
(paid-dga-v1 and paid-dga-nodeup are both prompt_mode="rich" yet map to
contentless and informed respectively). The `llama-3.1-8b` column has its own
dedicated temperature-0 runs for schelling, which override the llama column of
the main schelling runs (the main schelling runs deliberately omit llama, except
paid-schelling-rich which carries a non-t0 llama we ignore). Every source dir
below is a single (seam, regime); within a block, a model is taken from the FIRST
listed dir that supplies it ("first claim wins"), so the llama-t0 dirs (listed
first) own the llama column.

  schelling|contentless : paid-schelling-llama-t0-minimal (llama)
                          + paid-schelling-clean-minimal-v1 (gpt/qwen/mistral/jev)
  schelling|informed    : paid-schelling-llama-t0-rich (llama)
                          + paid-schelling-rich (gpt/qwen/mistral/jev)
  zi|contentless        : paid-zi-v1
  zi|informed           : paid-zi-nodeup            (LIVE)
  dga|contentless       : paid-dga-v1
  dga|informed          : paid-dga-nodeup           (LIVE)
  sugarscape|contentless: paid-sugarscape-contentless (LIVE)
  sugarscape|informed   : paid-sugarscape-nodeup    (LIVE)

Aggregation per (seam, regime, model):
  * a cell is a per-row record; a cell is USABLE when format_ok is not None,
    llm_calls > 0, and substrate != "python-native" (python-native is the
    reference column and is always null in the committed heatmap).
  * pooled fok = sum(format_ok_i * llm_calls_i) / sum(llm_calls_i)
  * n          = number of usable cells for that model
  * heat[substrate][model] = same pooled fok over the (substrate,model) cells,
    or null when there are none.
  * pooled[model] is null when the model has no usable cells.
  * block "cells" = total usable cells across all models & substrates.
  * accuracy (2026-10-02; wasm/demo/decision-accuracy.mjs), over the SAME usable cells, counting only
    rows that carry the accuracy fields (acc_fields in battery_significance.py):
      pooled[model].acc    = sum(acc_agree) / sum(acc_n);  .acc_n = decisions;  .acc_cells = cells
      pooled[model].chance = acc_n-weighted mean accuracy_chance (uniform-random valid pick)
      heat_acc[substrate][model] = the same pooled accuracy, or null
      block "acc_cells" = cells carrying accuracy; top-level "acc_kind" = rule | take per seam.
      block "acc_basis" / "acc_sources" = sorted accuracy_basis / accuracy_source values over scored cells (rows
      from the lean wave on); "acc_provisional" = any basis marked provisional (the dashboard labels it);
      "anomaly_cells" = usable rows carrying an `anomaly` field (e.g. more than one END line).
    Every accuracy field is null / 0 until the battery is rerun with the accuracy-scoring hosts.

token-usage.json:
  * windows / input_tokens / context_fraction come from the committed
    data/context-bloat-backfill.json (prompt-token backfill).
    input_tokens[family][model] = backfill[family_key][full_model][0]
    context_fraction            = round(input_tokens / window, 6)
  * live[model] = {cells, total} is summed live from the token-instrumented rows
    of the four token-bearing live dirs (paid-zi-nodeup, paid-dga-nodeup,
    paid-sugarscape-nodeup, paid-sugarscape-contentless):
      cells = # rows carrying token instrumentation (a prompt_tokens_n key)
      total = sum of per-row total tokens, using total_tokens when present, else
              prompt_tokens_sum + completion_tokens_sum, else
              round(prompt_tokens_mean * prompt_tokens_n).

Usage:
  python3 refresh_dashboard.py            # regenerate the 4 files
  python3 refresh_dashboard.py --verify   # also print committed-vs-regenerated
                                          # pooled fok/cells for the stable arms
  python3 refresh_dashboard.py --repo /path/to/baseAgent   # override repo root
"""
import argparse
import collections
import json
import os
import re
import sys

# ---- fixed schema (must match committed ordering) --------------------------
SEAMS = ["schelling", "zi", "dga", "sugarscape"]
MODELS = ["gpt-5-nano", "qwen-2.5-7b", "llama-3.1-8b", "mistral-nemo", "jev-1.13"]
LANGS = ["python", "c", "cpp", "rust", "julia", "endojs"]
SUBSTRATES = ["python-native", "python-wasm", "c-native", "c-wasm", "cpp-native",
              "cpp-wasm", "rust-native", "rust-wasm", "julia-native", "julia-wasm",
              "endojs-native", "endojs-wasm"]
REGIMES = ["contentless", "informed"]
# python-native is the reference column (never in the pooled/heat matrix)
HEAT_SUBSTRATES = [s for s in SUBSTRATES if s != "python-native"]

# ---- canonical source mapping: (seam, regime) -> ordered list of run dirs ---
# first dir that supplies a model claims it (llama-t0 dirs listed first).
# Source mapping and known-contaminated substrates are shared with battery_significance.py, so the
# dashboard and report #16 always aggregate the same cells.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from battery_significance import SOURCES, CONTAMINATED, acc_fields, analysis_id, in_report16  # noqa: E402
from battery_significance import load_wave_lean, WAVE_LEAN_SUBSTRATES, WAVE_LEAN_ROOT  # noqa: E402

# token-bearing live dirs feeding the token-usage "live" cumulative totals
TOKEN_LIVE_DIRS = ["paid-zi-nodeup", "paid-dga-nodeup",
                   "paid-sugarscape-nodeup", "paid-sugarscape-contentless",
                   "paid-schelling-clean-rich-t0", "paid-schelling-clean-minimal-t0"]

# backfill family key -> token-usage family name
FAMILY_KEY = {
    "contentless (all seams)": "contentless",
    "schelling informed(rich)": "schelling-informed",
    "zi informed(role-frame)": "zi-informed",
    "dga informed(described)": "dga-informed",
}
TOKEN_FAMILIES = ["contentless", "schelling-informed", "zi-informed", "dga-informed"]
# backfill full model name -> short model name
FULL2SHORT = {
    "openai/gpt-5-nano": "gpt-5-nano",
    "qwen/qwen-2.5-7b-instruct": "qwen-2.5-7b",
    "meta-llama/llama-3.1-8b-instruct": "llama-3.1-8b",
    "mistralai/mistral-nemo": "mistral-nemo",
}
TOKEN_MODELS = ["gpt-5-nano", "qwen-2.5-7b", "llama-3.1-8b", "mistral-nemo"]


def read_rows(path):
    if not os.path.exists(path):
        return
    with open(path) as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                yield json.loads(line)
            except json.JSONDecodeError:
                continue


def usable(r):
    """A cell contributes iff it has a real format_ok, >0 llm_calls, and is not
    the python-native reference substrate."""
    if r.get("format_ok") is None:
        return False
    if not r.get("llm_calls"):
        return False
    if r.get("substrate") == "python-native":
        return False
    if r.get("stub_backend"):                 # zero-spend stub row (stub_backend.mjs)
        return False
    if not in_report16(r):                    # P0-NAMES wasm-cmd / wasm-inguest / python-askline: not report #16
        return False
    return True


def pooled(acc):
    """acc = [weighted_sum, calls_sum, cells]; -> (fok_rounded_or_None, cells)."""
    w, c, n = acc
    if c <= 0 or n <= 0:
        return None, 0
    return round(w / c, 4), n


# accuracy kind per seam (wasm/demo/decision-accuracy.mjs ACCURACY_KIND)
ACC_KIND = {"schelling": "rule", "sugarscape": "rule", "dga": "rule", "zi": "take"}


def acc_summary(a):
    """a = [agree, acc_n, chance*acc_n, cells] -> the pooled accuracy fields (null when no scored decision)."""
    agree, n, chance_w, cells = a
    if n <= 0:
        return {"acc": None, "acc_n": 0, "acc_cells": 0, "chance": None}
    return {"acc": round(agree / n, 4), "acc_n": n, "acc_cells": cells, "chance": round(chance_w / n, 4)}


def build_reliability(inloop):
    d = {}
    for seam in SEAMS:
        for regime in REGIMES:
            key = f"{seam}|{regime}"
            dirs = SOURCES.get((seam, regime), [])
            # per model accumulator and per (substrate,model) accumulator
            bym = {m: [0.0, 0, 0] for m in MODELS}
            heat = {s: {m: [0.0, 0, 0] for m in MODELS} for s in HEAT_SUBSTRATES}
            # accuracy accumulators: [agree, acc_n, chance * acc_n, cells]
            accm = {m: [0, 0, 0.0, 0] for m in MODELS}
            acch = {s: {m: [0, 0, 0.0, 0] for m in MODELS} for s in HEAT_SUBSTRATES}
            claimed = set()           # models already sourced from an earlier dir
            bases, sources, anomalies = set(), set(), 0
            for dname in dirs:
                path = os.path.join(inloop, dname, "runs.jsonl")
                seen_here = set()
                # One cell per (substrate, model, seed): a crashed-then-resumed run can re-emit
                # cells it already wrote. Keep the most recent usable row so a duplicate never
                # double-weights the pooled fok or inflates the cell count.
                latest = {}
                bad = CONTAMINATED.get((seam, regime), set())
                for r in read_rows(path):
                    if usable(r) and analysis_id(r.get("substrate")) not in bad:
                        latest[(analysis_id(r.get("substrate")), r.get("model"), r.get("seed"))] = r
                rows = list(latest.values())
                # which models does this dir actually supply (usable rows)?
                supplies = {r.get("model") for r in rows if usable(r)}
                take = {m for m in supplies if m not in claimed}
                for r in rows:
                    m = r.get("model")
                    if m not in take or not usable(r):
                        continue
                    s = analysis_id(r.get("substrate"))   # a <lang>-wasm-actuator row pools under its old key
                    fok = r["format_ok"]
                    lc = r["llm_calls"]
                    bym[m][0] += fok * lc
                    bym[m][1] += lc
                    bym[m][2] += 1
                    if s in heat:
                        heat[s][m][0] += fok * lc
                        heat[s][m][1] += lc
                        heat[s][m][2] += 1
                    a = acc_fields(r)
                    if r.get("anomaly"):
                        anomalies += 1
                    if a["acc_n"] > 0:
                        if a["acc_basis"]:
                            bases.add(a["acc_basis"])
                        if a["acc_source"]:
                            sources.add(a["acc_source"])
                        for acc_acc in [accm[m]] + ([acch[s][m]] if s in acch else []):
                            acc_acc[0] += a["acc_agree"]
                            acc_acc[1] += a["acc_n"]
                            acc_acc[2] += (a["acc_chance"] or 0.0) * a["acc_n"]
                            acc_acc[3] += 1
                    seen_here.add(m)
                claimed |= take
            # emit
            pooled_out = {}
            total_cells = 0
            for m in MODELS:
                fok, n = pooled(bym[m])
                pooled_out[m] = None if fok is None else {"fok": fok, "n": n, **acc_summary(accm[m])}
                total_cells += bym[m][2]
            heat_out = {}
            for s in SUBSTRATES:
                heat_out[s] = {}
                for m in MODELS:
                    if s == "python-native":
                        heat_out[s][m] = None
                    else:
                        fok, _ = pooled(heat[s][m])
                        heat_out[s][m] = fok
            heat_acc = {s: {m: (None if s == "python-native" else acc_summary(acch[s][m])["acc"])
                            for m in MODELS} for s in SUBSTRATES}
            d[key] = {"pooled": pooled_out, "heat": heat_out, "cells": total_cells,
                      "heat_acc": heat_acc, "acc_cells": sum(accm[m][3] for m in MODELS),
                      "acc_basis": sorted(bases), "acc_sources": sorted(sources),
                      "acc_provisional": any("provisional" in b for b in bases), "anomaly_cells": anomalies}
    return {"seams": SEAMS, "models": MODELS, "langs": LANGS,
            "substrates": SUBSTRATES, "acc_kind": ACC_KIND, "d": d}


def build_wave_reliability(inloop):
    """The lean wave (2026-10) as its own dashboard dataset, in the SAME block shape as build_reliability so the
    views can switch between the two. Loaded by battery_significance.load_wave_lean (one definition of the pools,
    the usable rule and the dedupe). Never pooled with report #16."""
    blocks, info = load_wave_lean(inloop)
    d = {}
    for seam in SEAMS:
        for regime in REGIMES:
            cells = blocks.get((seam, regime), [])
            bym = {m: [0.0, 0, 0] for m in MODELS}
            accm = {m: [0, 0, 0.0, 0] for m in MODELS}
            heat = {s: {m: [0.0, 0, 0] for m in MODELS} for s in WAVE_LEAN_SUBSTRATES}
            acch = {s: {m: [0, 0, 0.0, 0] for m in MODELS} for s in WAVE_LEAN_SUBSTRATES}
            bases, sources = set(), set()
            for c in cells:
                m, s = c["model"], c["substrate"]
                if m not in bym:
                    continue
                for acc in [bym[m]] + ([heat[s][m]] if s in heat else []):
                    acc[0] += c["fok"] * c["calls"]; acc[1] += c["calls"]; acc[2] += 1
                if c["acc_n"] > 0:
                    if c["acc_basis"]:
                        bases.add(c["acc_basis"])
                    if c["acc_source"]:
                        sources.add(c["acc_source"])
                    for a in [accm[m]] + ([acch[s][m]] if s in acch else []):
                        a[0] += c["acc_agree"]; a[1] += c["acc_n"]; a[2] += (c["acc_chance"] or 0.0) * c["acc_n"]; a[3] += 1
            pooled_out = {}
            for m in MODELS:
                fok, n = pooled(bym[m])
                pooled_out[m] = None if fok is None else {"fok": fok, "n": n, **acc_summary(accm[m])}
            d[f"{seam}|{regime}"] = {
                "pooled": pooled_out, "cells": len(cells),
                "heat": {s: {m: pooled(heat[s][m])[0] for m in MODELS} for s in WAVE_LEAN_SUBSTRATES},
                "heat_acc": {s: {m: acc_summary(acch[s][m])["acc"] for m in MODELS} for s in WAVE_LEAN_SUBSTRATES},
                "acc_cells": sum(accm[m][3] for m in MODELS), "acc_basis": sorted(bases),
                "acc_sources": sorted(sources), "acc_provisional": any("provisional" in b for b in bases),
                "anomaly_cells": sum(1 for c in cells if c["anomaly"])}
    return {"seams": SEAMS, "models": MODELS, "substrates": WAVE_LEAN_SUBSTRATES, "acc_kind": ACC_KIND,
            "root": f"experiments/results/inloop/{WAVE_LEAN_ROOT}",
            "status": "data" if any(blocks.values()) else "no data", "pools": info["pools"], "d": d}


def build_tokens(inloop, backfill):
    windows_full = backfill["context_windows"]
    ptbf = backfill["prompt_tokens_by_family"]
    windows = {FULL2SHORT[f]: w for f, w in windows_full.items()}
    windows["jev-1.13"] = None

    input_tokens = {fam: {} for fam in TOKEN_FAMILIES}
    context_fraction = {fam: {} for fam in TOKEN_FAMILIES}
    for bf_key, fam in FAMILY_KEY.items():
        fam_bf = ptbf[bf_key]
        for full, short in FULL2SHORT.items():
            val = fam_bf[full][0]
            input_tokens[fam][short] = val
            w = windows.get(short)
            context_fraction[fam][short] = round(val / w, 6) if w else None

    # live cumulative token totals from token-instrumented rows
    live = {m: {"cells": 0, "total": 0} for m in MODELS}
    for dname in TOKEN_LIVE_DIRS:
        path = os.path.join(inloop, dname, "runs.jsonl")
        for r in read_rows(path):
            if "prompt_tokens_n" not in r:
                continue  # not token-instrumented
            m = r.get("model")
            if m not in live:
                continue
            live[m]["cells"] += 1
            tt = r.get("total_tokens")
            if tt is not None:
                tot = tt
            elif r.get("completion_tokens_sum") is not None or r.get("prompt_tokens_sum") is not None:
                tot = (r.get("prompt_tokens_sum") or 0) + (r.get("completion_tokens_sum") or 0)
            elif r.get("prompt_tokens_mean") is not None:
                tot = int(round(r["prompt_tokens_mean"] * (r.get("prompt_tokens_n") or 0)))
            else:
                tot = 0
            live[m]["total"] += tot

    return {"models": MODELS, "windows": windows, "families": TOKEN_FAMILIES,
            "input_tokens": input_tokens, "context_fraction": context_fraction,
            "live": live}


def inject_html(template_html, rel, tok, wave=None):
    """Replace the `const DATA = ...;`, `const TOKENS = ...;` and `const WAVE = ...;` lines with the
    freshly aggregated objects (compact JSON, matching the committed inline style)."""
    data_js = "const DATA = " + json.dumps(rel, separators=(",", ":")) + ";"
    tok_js = "const TOKENS = " + json.dumps(tok, separators=(",", ":")) + ";"
    if wave is not None:
        wave_js = "const WAVE = " + json.dumps(wave, separators=(",", ":")) + ";"
        template_html, n3 = re.subn(r"(?m)^const WAVE = .*$", lambda _m: wave_js, template_html, count=1)
        if n3 != 1:
            raise SystemExit("HTML injection marker not found: expected exactly one 'const WAVE = ...;' line.")
    out, n1 = re.subn(r"(?m)^const DATA = .*$",
                      lambda _m: data_js, template_html, count=1)
    out, n2 = re.subn(r"(?m)^const TOKENS = .*$",
                      lambda _m: tok_js, out, count=1)
    if n1 != 1 or n2 != 1:
        raise SystemExit(f"HTML injection markers not found "
                         f"(DATA replaced={n1}, TOKENS replaced={n2}); "
                         f"expected exactly one 'const DATA = ...;' and one "
                         f"'const TOKENS = ...;' line in the template.")
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", default=None, help="baseAgent repo root")
    ap.add_argument("--template", default=None,
                    help="dashboard HTML template (default: committed dashboard html)")
    ap.add_argument("--verify", action="store_true",
                    help="print committed-vs-regenerated stable-arm comparison")
    args = ap.parse_args()

    repo = args.repo or os.environ.get("BASEAGENT_REPO") or \
        os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    proj = os.path.join(repo, "Projects", "LLMWorkflowReliabilityABM")
    inloop = os.path.join(repo, "experiments", "results", "inloop")
    dash = os.path.join(proj, "dashboard")
    data_dir = os.path.join(dash, "data")
    rel_path = os.path.join(data_dir, "reliability-two-regime.json")
    tok_path = os.path.join(data_dir, "token-usage.json")
    html_path = os.path.join(dash, "battery-reliability-dashboard.html")
    mirror_path = os.path.join(inloop, "battery_reliability.html")
    backfill_path = os.path.join(proj, "data", "context-bloat-backfill.json")
    template_path = args.template or html_path

    with open(backfill_path) as fh:
        backfill = json.load(fh)

    # keep the committed JSON for the verification comparison BEFORE overwrite
    committed_rel = None
    if args.verify and os.path.exists(rel_path):
        with open(rel_path) as fh:
            committed_rel = json.load(fh)

    rel = build_reliability(inloop)
    tok = build_tokens(inloop, backfill)
    wave = build_wave_reliability(inloop)

    with open(template_path) as fh:
        template_html = fh.read()
    html = inject_html(template_html, rel, tok, wave)

    # write outputs (default json.dumps separators -> matches committed .json style)
    with open(rel_path, "w") as fh:
        fh.write(json.dumps(rel))
    with open(tok_path, "w") as fh:
        fh.write(json.dumps(tok))
    with open(html_path, "w") as fh:
        fh.write(html)
    with open(mirror_path, "w") as fh:
        fh.write(html)

    print("wrote:")
    for p in (rel_path, tok_path, html_path, mirror_path):
        print("  " + p)

    # per-(seam,regime,model) current pooled fok + cells
    print("\ncurrent per-(seam,regime,model) pooled fok / cells:")
    live_arms = {("zi", "informed"), ("dga", "informed"),
                 ("sugarscape", "informed"), ("sugarscape", "contentless")}
    for seam in SEAMS:
        for regime in REGIMES:
            key = f"{seam}|{regime}"
            blk = rel["d"][key]
            tag = "  [LIVE/partial]" if (seam, regime) in live_arms else ""
            parts = []
            for m in MODELS:
                v = blk["pooled"][m]
                parts.append(f"{m.split('-')[0]}=" + ("--" if v is None
                             else f"{v['fok']}/{v['n']}"))
            print(f"  {key:26s} cells={blk['cells']:5d}  " + " ".join(parts) + tag)

    if args.verify and committed_rel is not None:
        stable = [("schelling", "contentless"), ("schelling", "informed"),
                  ("zi", "contentless"), ("dga", "contentless")]
        print("\nVERIFY stable arms (committed vs regenerated):")
        allok = True
        for seam, regime in stable:
            key = f"{seam}|{regime}"
            cj = committed_rel["d"][key]
            nj = rel["d"][key]
            cok = cj["cells"] == nj["cells"]
            print(f"  {key}: cells committed={cj['cells']} regen={nj['cells']} "
                  f"{'OK' if cok else 'MISMATCH'}")
            allok &= cok
            for m in MODELS:
                cv, nv = cj["pooled"][m], nj["pooled"][m]
                cf = cv["fok"] if cv else None
                nf = nv["fok"] if nv else None
                cn = cv["n"] if cv else None
                nn = nv["n"] if nv else None
                ok = (cf == nf and cn == nn)
                allok &= ok
                flag = "" if ok else "   <-- MISMATCH"
                print(f"      {m:14s} committed fok={cf}/{cn}  regen fok={nf}/{nn}{flag}")
        print("  ALL STABLE ARMS MATCH" if allok else "  !! STABLE ARM MISMATCH")


if __name__ == "__main__":
    main()
