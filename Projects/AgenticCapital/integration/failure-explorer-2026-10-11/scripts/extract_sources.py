#!/usr/bin/env python3
"""UTILITY. Extract every source of the failure explorer into data/ (plan tmp/by-week/2026-W41/failure-explorer-externalize.plan.md).

Extraction only: each output keeps one record per source record (row-preserving) and only allowlisted fields. No
statistic, estimate or aggregate across records is computed here; that is done by js/analysis.js in the page. The one
declared lossy step: a battery cell's receipts (up to 400) are reduced to a per-cell histogram provider -> 10-minute
bin -> [calls, finish=length, finish=error], plus the first and last receipt time (t0, t1).

Exposure (@security, 2026-10-11): Kevin's Experiment 1 files (pilot summary, screens) and the probe are copied as
whitelisted projections; an unexpected key stops the run; free text passes scan_free_text. Battery v1 keeps no reply
text (`answer`) and no prompt description (`desc`). The battery's `metric` is never read.

Needs the sources, which are on Jim's machine (experiments/results/** is gitignored). Writes data/*.json(l) and
data/_provenance.json, then runs build_index.py. Python 3.9+, standard library only.

Usage: python3 scripts/extract_sources.py [--repo PATH]
"""
import argparse, glob, hashlib, json, os, re, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
FOLDER = os.path.dirname(HERE)
DATA = os.path.join(FOLDER, "data")
BIN_S = 600
GEN_T = re.compile(r"gen-(?:dec-)?(\d{10})")

PILOT_REF = "origin/agentic-capital-experiment1-spec-v3-6"
PILOT_PATH = "Projects/AgenticCapital/experiment1/results/pilot_20261009/summary.json"
PILOT_TOP = {"what", "as_of", "as_of_text", "started", "restarted_at_one_run_in_parallel", "models", "cost_usd_ledger_total"}
PILOT_MODEL = {"endpoint", "jims_runs_in_parallel", "status", "settled", "infrastructure_failures", "infrastructure_failure_share",
               "other_errors", "runs_published", "runs_planned", "cost_usd_ledger", "finished_at", "seconds", "finished",
               "halts_total", "segments", "failed_attempt_latency_ms_median", "successful_call_latency_ms_median", "stopped_at", "note"}
PILOT_SEGMENT = {"workers", "settled", "infrastructure_failures", "started_at", "stopped_at", "halts", "calls_per_hour", "note"}
SCREEN_TOP = {"what", "as_of", "models", "cost_usd_reported_total"}
SCREEN_MODEL = {"core", "t0", "endpoint", "note", "status"}
SCREEN_COND = {"status", "prompts", "answered", "unusable", "infrastructure_failures", "calls_settled",
               "infrastructure_failure_share", "above_5pct", "cost_usd_reported", "reservations_settled_on_failed_calls_usd"}
BATTERY_FIELDS = ["substrate", "substrate_kind", "model", "seed", "seam", "prompt_regime", "llm_calls", "unsettled",
                  "reliability", "failure_label_counts", "finish_reason_counts", "prompt_tokens_mean"]   # never `metric`
V1_FIELDS = ["model", "seam", "mode", "n", "format_ok", "truncated"]                                       # no answer, no desc
PROBE_FIELDS = ["label", "endpoint", "conc", "i", "t", "ok", "status", "lat_ms", "err_provider"]

OUTCOME_NEAR_NUMBER = re.compile(r"(efficien|surplus|profit|price error|trad(e|es|ed|ing)\b|mean price)[^.;]{0,25}?\d", re.I)
PROV = {}


def scan_free_text(label, text):
    if text and OUTCOME_NEAR_NUMBER.search(text.replace("out_of_range_grid_price", "")):
        sys.exit(f"exposure guard: {label} free text pairs an outcome term with a number; stopping: {text[:80]!r}")
    return text


def sha(b):
    return hashlib.sha256(b).hexdigest()


def rel(p):
    return os.path.relpath(p, REPO)


def write(name, obj, jsonl=False):
    path = os.path.join(DATA, name)
    with open(path, "w") as f:
        if jsonl:
            for r in obj: f.write(json.dumps(r, separators=(",", ":")) + "\n")
        else:
            json.dump(obj, f, separators=(",", ":"), indent=None)
    return path


def git(*a):
    return subprocess.run(["git", "-C", REPO, *a], capture_output=True, text=True, check=True).stdout


def record(ds_id, out_name, sources, rows, fields, exposure, owner, title, note=None):
    PROV[ds_id] = dict(id=ds_id, title=title, owner=owner, file=f"data/{out_name}", rows=rows, fields=fields,
                       exposure=exposure, sources=sources, extractor="scripts/extract_sources.py", note=note)


def extract_battery():
    files = sorted(glob.glob(os.path.join(REPO, "experiments/results/inloop/wave-lean-2026-10*/*/*/runs.jsonl")))
    out, srcs = [], []
    for f in files:
        parts = f.split(os.sep); wave = parts[-4].replace("wave-", ""); part = parts[-3]; block = parts[-2]
        raw = open(f, "rb").read(); n = 0
        for line_no, l in enumerate(raw.decode().splitlines()):
            r = json.loads(l); n += 1
            row = dict(wave=wave, part=part, block=block, line=line_no, error=(str(r["error"])[:200] if r.get("error") else None))
            for k in BATTERY_FIELDS: row[k] = r.get(k)
            ts, hist = [], {}
            for rc in r.get("receipts") or []:
                m = GEN_T.match(rc.get("generation_id") or "")
                t = int(m.group(1)) if m else None
                if t: ts.append(t)
                b = str(t // BIN_S * BIN_S) if t else "null"
                h = hist.setdefault(rc.get("provider") or "?", {}).setdefault(b, [0, 0, 0])
                h[0] += 1; h[1] += rc.get("finish_reason") == "length"; h[2] += rc.get("finish_reason") == "error"
            row["t0"] = min(ts) if ts else None; row["t1"] = max(ts) if ts else None; row["hist"] = hist
            out.append(row)
        srcs.append(dict(path=rel(f), sha256=sha(raw), rows=n))
    record("battery_cells", "battery_cells.jsonl", srcs, len(out), ["wave", "part", "block", "line", "error"] + BATTERY_FIELDS + ["t0", "t1", "hist"],
           "open (Jim's battery; no market metric)", "jlcatonjr", "Battery wave lean-2026-10 and its zi rerun: one row per runs.jsonl line",
           note="declared reduction: receipts -> per-cell histogram provider x 10-min bin -> [calls, length, error], and t0/t1")
    write("battery_cells.jsonl", out, jsonl=True)


def extract_v1():
    files = sorted(glob.glob(os.path.join(REPO, "experiments/results/battery/*/calls.jsonl")))
    out, srcs = [], []
    for f in files:
        run = f.split(os.sep)[-2]; raw = open(f, "rb").read(); n = 0
        for l in raw.decode().splitlines():
            r = json.loads(l); n += 1
            row = dict(run=run, error=(str(r["error"])[:200] if r.get("error") else None))
            for k in V1_FIELDS: row[k] = r.get(k)
            out.append(row)
        srcs.append(dict(path=rel(f), sha256=sha(raw), rows=n))
    record("battery_v1_calls", "battery_v1_calls.jsonl", srcs, len(out), ["run", "error"] + V1_FIELDS, "open (Jim's battery v1; no reply text)",
           "jlcatonjr", "Battery v1 (20-21 Sept): one row per calls.jsonl record")
    write("battery_v1_calls.jsonl", out, jsonl=True)


def extract_probe():
    f = os.path.join(REPO, "experiments/harness/evidence/gemma-parasail-2026-10-09/probe_records.jsonl")
    raw = open(f, "rb").read(); out = []
    for l in raw.decode().splitlines():
        r = json.loads(l); row = {k: r.get(k) for k in PROBE_FIELDS}
        row["err"] = (r.get("err_raw") or r.get("err_msg") or "")[:90] if not r.get("ok") else None
        out.append(row)
    record("probe_records", "probe_records.jsonl", [dict(path=rel(f), sha256=sha(raw), rows=len(out))], len(out), PROBE_FIELDS + ["err"],
           "open (Jim's probe, his key)", "jlcatonjr", "gemma-3-27b endpoint probe, 9 Oct: one row per call")
    write("probe_records.jsonl", out, jsonl=True)


def extract_pilot():
    raw = git("show", f"{PILOT_REF}:{PILOT_PATH}"); commit = git("rev-parse", PILOT_REF).strip()
    d = json.loads(raw)
    if set(d) - PILOT_TOP: sys.exit(f"exposure whitelist: pilot top-level keys {sorted(set(d) - PILOT_TOP)}; stopping")
    proj = {k: d[k] for k in PILOT_TOP if k in d and k != "models"}; proj["models"] = {}
    scan_free_text("pilot.what", d.get("what"))
    for m, v in d["models"].items():
        if set(v) - PILOT_MODEL: sys.exit(f"exposure whitelist: pilot model {m} keys {sorted(set(v) - PILOT_MODEL)}; stopping")
        scan_free_text(f"pilot.{m}.note", v.get("note"))
        pm = {k: v[k] for k in PILOT_MODEL if k in v and k != "segments"}
        if "segments" in v:
            pm["segments"] = []
            for s in v["segments"]:
                if set(s) - PILOT_SEGMENT: sys.exit(f"exposure whitelist: pilot segment keys {sorted(set(s) - PILOT_SEGMENT)}; stopping")
                scan_free_text(f"pilot.{m}.segment.note", s.get("note"))
                pm["segments"].append({k: s[k] for k in PILOT_SEGMENT if k in s})
        proj["models"][m] = pm
    path = write("pilot_summary.json", proj)
    record("pilot_summary", "pilot_summary.json", [dict(path=f"{PILOT_REF}:{PILOT_PATH}", commit=commit, sha256=sha(raw.encode()), rows=len(d["models"]))],
           len(d["models"]), sorted(PILOT_TOP), "Experiment 1 call accounting only (whitelisted projection; halt on unknown keys)",
           "Kevin", "Experiment 1 planning pilots, 9-10 Oct (Kevin's key): per model and segment")


def extract_screens():
    for f in sorted(glob.glob(os.path.join(REPO, "Projects/AgenticCapital/experiment1/results/screens_2026100[56]*/summary.json"))):
        ver = f.split(os.sep)[-2]; raw = open(f, "rb").read(); d = json.loads(raw)
        if set(d) - SCREEN_TOP: sys.exit(f"exposure whitelist: {ver} top-level keys {sorted(set(d) - SCREEN_TOP)}; stopping")
        scan_free_text(f"{ver}.what", d.get("what"))
        proj = {k: d[k] for k in SCREEN_TOP if k in d and k != "models"}; proj["screen"] = ver; proj["models"] = {}
        for m, v in d["models"].items():
            if set(v) - SCREEN_MODEL: sys.exit(f"exposure whitelist: {ver} model {m} keys {sorted(set(v) - SCREEN_MODEL)}; stopping")
            scan_free_text(f"{ver}.{m}.note", v.get("note"))
            pm = {k: v[k] for k in SCREEN_MODEL if k in v and k not in ("core", "t0")}
            for c in ("core", "t0"):
                if isinstance(v.get(c), dict):
                    if set(v[c]) - SCREEN_COND: sys.exit(f"exposure whitelist: {ver} {m}.{c} keys {sorted(set(v[c]) - SCREEN_COND)}; stopping")
                    pm[c] = {k: v[c][k] for k in SCREEN_COND if k in v[c]}
            proj["models"][m] = pm
        name = f"screens_{ver.split('_')[-1]}.json"
        write(name, proj)
        record(f"screens_{ver.split('_')[-1]}", name, [dict(path=rel(f), sha256=sha(raw), rows=len(d["models"]))], len(d["models"]),
               sorted(SCREEN_TOP), "Experiment 1 call accounting only (whitelisted projection; halt on unknown keys)", "Kevin",
               f"Experiment 1 reliability screen {ver.split('_')[-1]} ({ver.split('_')[1][6:8]} Oct): per model and condition")


def extract_endpoints():
    f = os.path.join(REPO, "Projects/AgenticCapital/experiment1/README.md"); raw = open(f, "rb").read(); text = raw.decode()
    m = re.search(r"moves the open-weights models\s+from (\w+) \((gemma-[\w.-]+) to ([^,]+?), (llama-[\w.-]+) to ([^)]+?)\)", text.replace("\n", " "))
    if not m: sys.exit("endpoint sentence not found in experiment1/README.md; update the extractor")
    ver = re.search(r"This is version (\d+)", text)
    out = dict(quote=m.group(0), pre_v5_endpoint=m.group(1), models=[m.group(2), m.group(4)], readme_version=int(ver.group(1)) if ver else None,
               note="Screens v3 and v4 record no endpoint; this README sentence names the endpoint before the v5 re-pin.")
    write("experiment1_endpoints.json", out)
    record("experiment1_endpoints", "experiment1_endpoints.json", [dict(path=rel(f), sha256=sha(raw), rows=1)], 1, list(out),
           "open (spec text)", "Kevin", "Endpoint before the v5 re-pin, quoted from the experiment README")


def extract_waves_models():
    waves, srcs = {}, []
    for w in ("lean-2026-10", "lean-2026-10-zi-rerun"):
        f = os.path.join(REPO, "experiments/battery/waves", w + ".json"); raw = open(f, "rb").read(); d = json.loads(raw)
        waves[w] = {k: d.get(k) for k in ("wave_id", "expected_cells", "percell", "concurrency", "cell_timeout_s")}
        srcs.append(dict(path=rel(f), sha256=sha(raw), rows=1))
    write("waves.json", waves)
    record("waves", "waves.json", srcs, len(waves), ["wave_id", "expected_cells", "percell", "concurrency", "cell_timeout_s"], "open",
           "jlcatonjr", "Battery wave manifests: planned cells, calls per cell, cells in parallel")
    f = os.path.join(REPO, "experiments/battery/openrouter_backend.mjs"); raw = open(f, "rb").read(); text = raw.decode()
    block = re.search(r"export const BATTERY_MODELS = \[(.*?)\];", text, re.S).group(1)
    models = {}
    for line in re.findall(r"\{[^}]*\}", block):
        g = lambda k: (re.search(rf"{k}:\s*([^,}}]+)", line) or [None, None])[1]
        key = g("key").strip().strip('"')
        num = lambda v: None if v is None else (float(v) if re.match(r"^[\d.]+$", v.strip()) else (v.strip() == "true" if v.strip() in ("true", "false") else v.strip().strip('"')))
        models[key] = dict(slug=num(g("slug")), ppM=num(g("ppM")), cpM=num(g("cpM")), jev=num(g("jev")), maxTokens=num(g("maxTokens")))
    write("models.json", models)
    record("models", "models.json", [dict(path=rel(f), sha256=sha(raw), rows=len(models))], len(models), ["slug", "ppM", "cpM", "jev", "maxTokens"],
           "open", "jlcatonjr", "Battery model profiles, parsed from openrouter_backend.mjs BATTERY_MODELS")


def main():
    global REPO
    ap = argparse.ArgumentParser(); ap.add_argument("--repo", default=os.path.abspath(os.path.join(FOLDER, "../../../.."))); a = ap.parse_args()
    REPO = a.repo; os.makedirs(DATA, exist_ok=True)
    extract_battery(); extract_v1(); extract_probe(); extract_pilot(); extract_screens(); extract_endpoints(); extract_waves_models()
    head = git("rev-parse", "HEAD").strip()
    json.dump(dict(schema="failure-explorer-provenance/1", repo_head=head, extractor="scripts/extract_sources.py", datasets=PROV),
              open(os.path.join(DATA, "_provenance.json"), "w"), indent=1)
    print(f"extracted {len(PROV)} datasets into {rel(DATA)}")
    subprocess.run([sys.executable, os.path.join(HERE, "build_index.py")], check=True)


if __name__ == "__main__":
    main()
