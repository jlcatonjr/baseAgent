#!/usr/bin/env python3
"""Build prototype 3 (per-cell unusable replies and failures): data/runs.json, data/_provenance.json and index.json.

Plan B2, prototype 3. Example data only: Jim's LLM reliability battery and in-loop runs (wave lean-2026-10 and its zi
rerun), screened CLEAR for Experiment 1 exposure. NOT Experiment 1 results.

Reads ONLY the failure explorer's committed extract, never its sources and never anything of Experiment 1:
  <explorer>/index.json            (catalogue: the sha256 each dataset must have)
  <explorer>/data/_provenance.json (the upstream runs.jsonl paths and sha256, carried into this build's provenance)
  <explorer>/data/battery_cells.jsonl and <explorer>/data/models.json, each hash-checked against index.json BEFORE
  it is parsed.
Halts on: a path under experiment1/results, any ANALYSIS.json or *result.json; a hash mismatch; an unknown key in a
record; an unknown model, block, substrate, wave, failure label, finish reason or error message; a block that
disagrees with its seam / prompt regime; failure-label counts that do not add up to llm_calls x (1 - reliability).

Row-preserving: one output row per battery runs.jsonl line, grouped under its model. Nothing is summed here, and
nothing is ever computed across models (the page computes per model, per cell). Dropped: the per-call histogram
(`hist`), `reliability` (replaced by the exact label counts it implies), seam and prompt regime (implied by block).
No prompt or reply text exists in the source; only counts (calls, prompt tokens) are kept.

    python3 -I scripts/extract.py [--explorer /abs/path/to/failure-explorer-2026-10-11]
"""
import argparse
import hashlib
import json
import math
import re
import sys
from pathlib import Path

PROTO = Path(__file__).resolve().parents[1]
DEFAULT_EXPLORER = PROTO.parents[2] / "failure-explorer-2026-10-11"
EXPLORER_TAIL = ("Projects", "AgenticCapital", "integration", "failure-explorer-2026-10-11")
PAGE_FILES = ["index.html", "css/page.css", "js/load.js", "js/beta.js", "js/cells.js", "js/charts.js", "js/app.js",
              "scripts/extract.py"]
DENY = re.compile(r"experiment1/results|t51_index_price_misreads|ANALYSIS\.json|result\.json", re.I)

IN_KEYS = {"wave", "part", "block", "line", "error", "substrate", "substrate_kind", "model", "seed", "seam",
           "prompt_regime", "llm_calls", "unsettled", "reliability", "failure_label_counts", "finish_reason_counts",
           "prompt_tokens_mean", "t0", "t1", "hist"}
MODEL_KEYS = {"slug", "ppM", "cpM", "jev", "maxTokens"}
WAVES = {"lean-2026-10", "lean-2026-10-zi-rerun"}
PARTS = {"main", "r1min"}
BLOCKS = ["schelling-contentless", "schelling-informed", "sugarscape-contentless", "sugarscape-informed", "zi-informed"]
SUBSTRATE_KINDS = {"native", "wasm-inguest", "wasm-cmd", None}
LABELS = ["out_of_range_other", "visible_reasoning_cut", "prose_complete", "reasoning_leak", "echoed_option_line",
          "index_with_punctuation"]
FINISH = {"stop", "length", "error"}
ERRORS = [("operator-SIGINT", re.compile(r"^pool interrupted \(SIGINT\); cell killed \(no result\)$")),
          ("operator-SIGTERM", re.compile(r"^pool interrupted \(SIGTERM\); cell killed \(no result\)$")),
          ("cell-watchdog-3600s", re.compile(r"^watchdog: killed after 3600s \(no result\)$")),
          ("cell-exit-1", re.compile(r"^no result \(exit 1\)$"))]
ERROR_TEXT = {"operator-SIGINT": "the operator interrupted the pool (SIGINT); the cell was killed with no result",
              "operator-SIGTERM": "the pool was terminated (SIGTERM); the cell was killed with no result",
              "cell-watchdog-3600s": "the 3,600 s cell watchdog killed the cell; no result",
              "cell-exit-1": "the cell exited with status 1; no result"}
# The failure explorer's definition (README, "Unusable reply, battery"): jev-1.13 on zi is left out.
UNDEFINED = {("jev-1.13", "zi-informed"): "jev-1.13's draws on the battery's zi block are not zi options, so an "
                                          "unusable reply is not defined there (the failure explorer's definition)."}
FIELDS = ["wave", "part", "block", "substrate", "substrate_kind", "seed", "line", "error_kind", "calls", "unusable",
          "length", "fin_error", "unsettled", "ptok", "t0", "t1"]


def halt(msg):
    sys.exit("HALT: " + msg)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def safe_read(p, root):
    if p.is_symlink() or not p.is_file():
        halt(f"{p}: not a regular file")
    r = p.resolve()
    if root not in r.parents:
        halt(f"{p}: outside {root}")
    if DENY.search(r.as_posix()):
        halt(f"{p}: matches the exposure denylist; never read here")
    return r.read_bytes()


def main():
    ap = argparse.ArgumentParser(description="Build prototype 3 from the failure explorer's battery extract only.")
    ap.add_argument("--explorer", default=str(DEFAULT_EXPLORER))
    ex = Path(ap.parse_args().explorer).resolve()
    if ex.parts[-4:] != EXPLORER_TAIL:
        halt(f"--explorer must end in {'/'.join(EXPLORER_TAIL)}: {ex}")
    rel = "/".join(EXPLORER_TAIL)
    reads = {}

    def read(name):
        b = safe_read(ex / name, ex)
        reads[f"{rel}/{name}"] = sha(b)
        return b

    idx = json.loads(read("index.json"))
    want = {d["file"]: d["sha256"] for d in idx.get("datasets", [])}
    prov = json.loads(read("data/_provenance.json"))

    def checked(name):
        b = read(name)
        if name not in want:
            halt(f"{name} is not catalogued in the explorer's index.json")
        if sha(b) != want[name]:                       # checked before the file is parsed
            halt(f"{name} sha256 {sha(b)[:12]} differs from the explorer's index.json {want[name][:12]}")
        return b

    models_doc = json.loads(checked("data/models.json"))
    for m, v in models_doc.items():
        if set(v) - MODEL_KEYS:
            halt(f"models.json {m}: unknown key(s) {sorted(set(v) - MODEL_KEYS)}")
    raw = checked("data/battery_cells.jsonl").decode("utf-8")
    upstream = prov.get("datasets", {}).get("battery_cells", {}).get("sources", [])
    for s in upstream:
        if DENY.search(s.get("path", "")):
            halt(f"upstream source matches the exposure denylist: {s.get('path')}")

    order = list(models_doc)
    out = {m: [] for m in order}
    substrates = set()
    for i, line in enumerate(raw.splitlines()):
        if not line.strip():
            continue
        r = json.loads(line)
        extra = set(r) - IN_KEYS
        if extra:
            halt(f"battery_cells line {i}: unknown key(s) {sorted(extra)}; extend the allowlist only after review")
        m = r["model"]
        if m not in out:
            halt(f"line {i}: model {m!r} not in models.json")
        if r["wave"] not in WAVES or r["part"] not in PARTS or r["block"] not in BLOCKS:
            halt(f"line {i}: unknown wave/part/block {r['wave']!r}/{r['part']!r}/{r['block']!r}")
        if r["substrate_kind"] not in SUBSTRATE_KINDS or not re.fullmatch(r"[a-z]+(-[a-z]+)*", r["substrate"] or ""):
            halt(f"line {i}: unexpected substrate {r['substrate']!r} / kind {r['substrate_kind']!r}")
        substrates.add(r["substrate"])
        ek = None
        if r["error"] is not None:
            ek = next((k for k, p in ERRORS if p.fullmatch(str(r["error"]))), None)
            if ek is None:
                halt(f"line {i}: unrecognised error message (add it to ERRORS after review)")
            if r["llm_calls"] is not None:
                halt(f"line {i}: an error row with llm_calls")
            row = dict(wave=r["wave"], part=r["part"], block=r["block"], substrate=r["substrate"],
                       substrate_kind=r["substrate_kind"], seed=r["seed"], line=r["line"], error_kind=ek, calls=None,
                       unusable=None, length=None, fin_error=None, unsettled=None, ptok=None, t0=None, t1=None)
        else:
            seam, regime = r["block"].split("-")
            if r["seam"] != seam or r["prompt_regime"] != regime:
                halt(f"line {i}: block {r['block']} disagrees with seam/regime {r['seam']}/{r['prompt_regime']}")
            for k in ("llm_calls", "unsettled", "reliability", "prompt_tokens_mean", "t0", "t1", "seed", "line"):
                if not num(r[k]):
                    halt(f"line {i}: {k} is not a finite number")
            labs = r["failure_label_counts"] or {}
            fin = r["finish_reason_counts"] or {}
            if set(labs) - set(LABELS) or set(fin) - FINISH:
                halt(f"line {i}: unknown failure label or finish reason {sorted(set(labs) - set(LABELS))} "
                     f"{sorted(set(fin) - FINISH)}")
            if not all(isinstance(v, int) and v >= 0 for v in [*labs.values(), *fin.values()]):
                halt(f"line {i}: a count is not a non-negative integer")
            implied = round(r["llm_calls"] * (1 - r["reliability"]))
            total = 0
            for v in labs.values():
                total += v
            if total != implied:
                halt(f"line {i}: failure labels add to {total}, llm_calls x (1 - reliability) gives {implied}")
            row = dict(wave=r["wave"], part=r["part"], block=r["block"], substrate=r["substrate"],
                       substrate_kind=r["substrate_kind"], seed=r["seed"], line=r["line"], error_kind=None,
                       calls=r["llm_calls"], unusable={k: labs[k] for k in LABELS if labs.get(k)},
                       length=fin.get("length", 0), fin_error=fin.get("error", 0), unsettled=r["unsettled"],
                       ptok=r["prompt_tokens_mean"], t0=r["t0"], t1=r["t1"])
        out[m].append([row[f] for f in FIELDS])

    src = f"{rel}/data/battery_cells.jsonl"
    banner = "Example data: Jim's LLM reliability battery runs; not Experiment 1 results"
    data = {
        "schema": "unusable-replies/v1", "example_data": True, "banner": banner, "source_path": src,
        "fields": FIELDS, "blocks": BLOCKS, "substrates": sorted(substrates), "waves": sorted(WAVES),
        "label_kinds": LABELS, "error_kinds": ERROR_TEXT,
        "definitions": {
            "cell": "one block (task seam and prompt regime) on one substrate, within one model; seeds and reruns "
                    "of the battery cell are its runs",
            "wave": "one launch of the battery under its own wave manifest (planned cells, calls per cell, cells run "
                    "in parallel, cell timeout): lean-2026-10 ran 4-6 Oct 2026, and lean-2026-10-zi-rerun is its R1-min "
                    "rerun of the battery's zi block, 10-11 Oct 2026 (the failure explorer's README)",
            "unusable": "an answered call whose reply the parser could not use, counted per failure label; the "
                        "default rule decides that opportunity",
            "failed_attempt": "a call that failed in the network; the battery does not retry it and the default rule "
                              "decides that opportunity. It is not recorded as a count: it is estimated per run from "
                              "the unsettled reservation, as in the failure explorer",
            "interval": "equal-tailed 95% interval of the Beta(1 + k, 1 + n - k) posterior (a uniform Beta(1,1) "
                        "prior); calls cluster within runs, so the interval is narrower than the runs justify",
        },
        "models": [{"model": m, "slug": models_doc[m]["slug"], "jev": bool(models_doc[m]["jev"]),
                    "undefined_blocks": {b: t for (mm, b), t in UNDEFINED.items() if mm == m},
                    "runs": out[m]} for m in order],
    }
    for m in data["models"]:
        if not m["runs"]:
            halt(f"{m['model']}: no runs")

    def write(rel_path, obj, compact=False):
        p = PROTO / rel_path
        p.parent.mkdir(parents=True, exist_ok=True)
        txt = json.dumps(obj, separators=(",", ":"), ensure_ascii=False) if compact else json.dumps(obj, indent=1, ensure_ascii=False)
        p.write_text(txt + "\n", encoding="utf-8")

    write("data/runs.json", data, compact=True)
    write("data/_provenance.json", {"built_by": "scripts/extract.py", "build_sha256": sha(Path(__file__).read_bytes()),
                                    "inputs": reads, "source_path": src, "upstream_sources": upstream,
                                    "upstream_extractor": f"{rel}/scripts/extract_sources.py",
                                    "exposure": "Jim's battery and in-loop runs, screened CLEAR for Experiment 1 "
                                                "exposure; not Experiment 1 results; no prompt or reply text"})
    for f in PAGE_FILES:
        if not (PROTO / f).is_file():
            halt(f"{f} missing: write the page files before building the index")

    def entry(rel_path, **kw):
        return {"file": rel_path, "sha256": sha((PROTO / rel_path).read_bytes()), **kw}

    write("index.json", {
        "schema": "explorer-index/v1", "page": "index.html",
        "regenerate": "python3 -I scripts/extract.py --explorer <abs path to " + rel + ">",
        "datasets": [entry("data/runs.json", owner="jlcatonjr (battery wave lean-2026-10 and its zi rerun)",
                           unit="one battery run (runs.jsonl line), grouped by model",
                           rows={m["model"]: len(m["runs"]) for m in data["models"]},
                           sources=[{"path": p, "sha256": s} for p, s in reads.items()],
                           whitelist="IN_KEYS / LABELS / FINISH / ERRORS in scripts/extract.py"),
                     entry("data/_provenance.json", owner="scripts/extract.py", unit="build record")],
        "reports": [],
        "scripts": [entry(f) for f in PAGE_FILES]})
    counts = ", ".join("%s %d" % (m["model"], len(m["runs"])) for m in data["models"])
    print(f"wrote data/runs.json ({counts}), data/_provenance.json, index.json")


if __name__ == "__main__":
    main()
