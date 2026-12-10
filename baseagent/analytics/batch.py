"""The batch and sweep runner (F3): run a design and write a `baseagent-manifest/v1` of its run records.

    python -m baseagent.analytics.batch --spec models.analytics_specs:SCHELLING --design design.json --out DIR
                                        [--rows-csv rows.csv]

A design (JSON) names the steps, the seeds and the parameter configurations:

    {"steps": 50, "every": 1, "max_wall_s": 60, "levels": ["model"],   # levels: which tables to write (default both)
     "seeds": {"base": 1, "replications": 10}            # or {"list": [3, 5, 8]}
     "params": {"base": {"width": 20, "height": 20},
                "factorial": {"threshold": [0.3, 0.5]}}  # or "lhs": {"n": 20, "seed": 7, "ranges": {"threshold": [0.1, 0.9]}}
                                                          # or "rows": [{"threshold": 0.3}, ...]  (or --rows-csv)
    }

Every configuration runs with every seed (the same seeds in each configuration: common random numbers). A rows file is
how a design from SALib or the EMA Workbench is run (report 06 §6.4): one row per configuration, one column per
parameter.

Authority (report 06 §6.1, F3). The runner holds one `OutputDir` on `--out` (a new or empty directory; create-only
writes inside it) and runs Python models IN PROCESS: it starts no process, makes no network call and reads only the
design and rows files it is given, the checkout's `.git` metadata (for the commit) and the files the spec lists in
an optional `code_files` attribute (hashed into `code.files` and `code.identity`; see `record`). The spec
(`module:NAME`, an object with `.factory(params, seed)` and `.declaration`) is imported as Python, so it is code the user chose to run, as with `python -m`.

Augmented models are refused in v1. Report 06 asks for a refusal "unless the user sets an explicit spending budget";
a budget can't be enforced until the runner can meter spending, which needs F7's call record. Until then the runner
refuses any declaration with `augmented=True`, budget or not (fail-closed). The refusal reads what the spec
declares, so it is only as good as that declaration, and `record.run_one` called directly does not check it.
`OutputDir` confines the runner's own writes; the model runs in the same process with ordinary Python authority.

An interrupted batch leaves each finished run's `run.json` but no manifest: the manifest is written once, at the end.
"""
from __future__ import annotations

import argparse
import csv
import importlib
import itertools
import json
import random
import sys
from typing import Optional

from .outdir import OutputDir
from .record import STATUSES, check_params, code_identity, config_id, host_identity, run_one

__all__ = ["run_batch", "configurations", "seeds_of", "lhs", "read_rows_csv", "load_spec", "DesignError",
           "MANIFEST_SCHEMA", "main"]

MANIFEST_SCHEMA = "baseagent-manifest/v1"
MAX_RUNS = 100_000


class DesignError(ValueError):
    """A design the runner refuses (malformed, too large, or augmented)."""


def seeds_of(design: dict) -> list:
    s = design.get("seeds", {"base": 0, "replications": 1})
    if "list" in s:
        seeds = s["list"]
    else:
        base, n = s.get("base", 0), s.get("replications", 1)
        if not isinstance(base, int) or not isinstance(n, int) or n < 1:
            raise DesignError("seeds: base is an int and replications a positive int")
        seeds = list(range(base, base + n))
    if not seeds or any(not isinstance(x, int) or isinstance(x, bool) for x in seeds):
        raise DesignError("seeds: a non-empty list of ints")
    if len(set(seeds)) != len(seeds):
        raise DesignError("seeds: duplicate seeds")
    return seeds


def lhs(n: int, ranges: dict, seed: int) -> list:
    """A Latin hypercube of `n` points over `ranges` {name: [low, high]}: each parameter's range is cut into `n` equal
    strata and each stratum is used once, in an order drawn from `random.Random(seed)`. A range whose two ends are ints
    gives ints (each point rounded to the nearest)."""
    if not isinstance(n, int) or n < 1:
        raise DesignError("lhs: n is a positive int")
    rng = random.Random(seed)
    cols = {}
    for name in sorted(ranges):
        lo, hi = ranges[name]
        if not all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in (lo, hi)) or hi < lo:
            raise DesignError(f"lhs: range of {name!r} must be [low, high] numbers")
        perm = list(range(n))
        rng.shuffle(perm)
        vals = [lo + (perm[i] + rng.random()) / n * (hi - lo) for i in range(n)]
        if isinstance(lo, int) and isinstance(hi, int):
            vals = [int(round(v)) for v in vals]
        cols[name] = vals
    return [{k: cols[k][i] for k in cols} for i in range(n)]


def configurations(design: dict, rows: Optional[list] = None) -> list:
    p = design.get("params", {})
    base = check_params(p.get("base", {}))
    kinds = [k for k in ("factorial", "lhs", "rows") if k in p] + (["rows-csv"] if rows is not None else [])
    if len(kinds) > 1:
        raise DesignError(f"use one of factorial, lhs or rows, not {kinds}")
    if "factorial" in p:
        f = p["factorial"]
        names = sorted(f)
        if any(not isinstance(f[n], list) or not f[n] for n in names):
            raise DesignError("factorial: each parameter lists one or more levels")
        varied = [dict(zip(names, combo)) for combo in itertools.product(*(f[n] for n in names))]
    elif "lhs" in p:
        spec = p["lhs"]
        varied = lhs(spec.get("n"), spec.get("ranges", {}), spec.get("seed", 0))
    elif "rows" in p or rows is not None:
        varied = rows if rows is not None else p["rows"]
        if not isinstance(varied, list) or not varied:
            raise DesignError("rows: a non-empty list of parameter rows")
    else:
        varied = [{}]
    out = []
    for v in varied:
        overlap = set(v) & set(base)
        if overlap:
            raise DesignError(f"parameters both fixed in base and varied: {sorted(overlap)}")
        out.append(check_params({**base, **v}))
    return out


def read_rows_csv(text: str) -> list:
    """Rows of a CSV with a header; each cell is read as an int, else a float, else kept as a string."""
    def cell(s: str):
        for kind in (int, float):
            try:
                return kind(s)
            except ValueError:
                pass
        return s
    rows = [{k: cell(v) for k, v in r.items()} for r in csv.DictReader(text.splitlines())]
    if not rows:
        raise DesignError("the rows file has no rows")
    return rows


def run_batch(spec, design: dict, out: OutputDir, *, rows: Optional[list] = None, progress=None) -> dict:
    """Run every configuration with every seed; write each run under `runs/<run_id>/` and `manifest.json` at the
    root. Returns the manifest."""
    decl = spec.declaration
    if decl.augmented:
        raise DesignError("this model declares augmented agents; the v1 batch runner refuses augmented designs until "
                          "it can meter spending (F7), with or without a budget")
    steps, every = design.get("steps"), design.get("every", 1)
    if not isinstance(steps, int) or steps < 0:
        raise DesignError("steps is a non-negative int")
    max_wall_s = design.get("max_wall_s")
    if max_wall_s is not None and (not isinstance(max_wall_s, (int, float)) or max_wall_s <= 0):
        raise DesignError("max_wall_s is a positive number of seconds")
    levels = design.get("levels", ["model", "agent"])
    if not isinstance(levels, list) or not levels or not set(levels) <= {"model", "agent"}:
        raise DesignError("levels lists 'model' and/or 'agent'")
    configs = configurations(design, rows)
    ids = [config_id(decl.model, c, steps, every, max_wall_s) for c in configs]
    if len(set(ids)) != len(ids):   # e.g. a rows file repeating a row, or an integer Latin hypercube that rounds together
        raise DesignError(f"{len(ids) - len(set(ids))} configuration(s) repeat another; their runs would be counted as "
                          "extra replications. Remove the duplicates, or add seeds instead")
    seeds = seeds_of(design)
    if len(configs) * len(seeds) > MAX_RUNS:
        raise DesignError(f"{len(configs) * len(seeds)} runs exceed the limit of {MAX_RUNS}")
    code, host = code_identity(files=tuple(getattr(spec, "code_files", None) or ())), host_identity()
    width = len(str(len(configs) * len(seeds)))
    records = []
    for ci, params in enumerate(configs):
        for seed in seeds:
            run_id = f"r{len(records) + 1:0{width}d}"
            rec = run_one(spec.factory, decl, params=params, seed=seed, steps=steps, every=every,
                          max_wall_s=max_wall_s, levels=tuple(levels), run_id=run_id, out=out.sub(f"runs/{run_id}"),
                          prefix=f"runs/{run_id}/", code=code, host=host)
            rec["config_index"] = ci
            records.append(rec)
            if progress is not None:
                progress(rec)
    counts = {s: sum(1 for r in records if r["status"] == s) for s in STATUSES}
    manifest = {
        "schema": MANIFEST_SCHEMA, "model": decl.model, "declaration": decl.to_dict(),
        "design": {"steps": steps, "every": every, "max_wall_s": max_wall_s, "seeds": seeds, "levels": levels,
                   "kind": next((k for k in ("factorial", "lhs", "rows") if k in design.get("params", {})),
                                "rows-csv" if rows is not None else "single"),
                   "params": design.get("params", {})},
        "configs": [{"config_index": i, "config_id": ids[i], "params": c} for i, c in enumerate(configs)],
        "code": code, "host": host, "counts": counts, "runs": records,
    }
    out.write_text("manifest.json", json.dumps(manifest, indent=1, allow_nan=False))
    return manifest


def load_spec(target: str):
    mod, _, name = target.partition(":")
    if not mod or not name:
        raise DesignError("--spec is module:NAME")
    spec = getattr(importlib.import_module(mod), name)
    if not callable(getattr(spec, "factory", None)) or getattr(spec, "declaration", None) is None:
        raise DesignError(f"{target} has no .factory and .declaration")
    return spec


def main(argv: Optional[list] = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m baseagent.analytics.batch", description=__doc__.split("\n\n")[0])
    ap.add_argument("--spec", required=True, help="module:NAME of an object with .factory and .declaration")
    ap.add_argument("--design", required=True, help="the design JSON file")
    ap.add_argument("--out", required=True, help="a new or empty output directory")
    ap.add_argument("--rows-csv", help="parameter rows (one configuration per row), e.g. from SALib")
    a = ap.parse_args(argv)
    try:
        with open(a.design, encoding="utf-8") as fh:
            design = json.load(fh)
        rows = None
        if a.rows_csv:
            with open(a.rows_csv, encoding="utf-8") as fh:
                rows = read_rows_csv(fh.read())
        spec = load_spec(a.spec)
        out = OutputDir(a.out)

        def progress(r):
            print(f"{r['run_id']} seed={r['seed']} {r['status']}: {r['reason']}", file=sys.stderr)
        m = run_batch(spec, design, out, rows=rows, progress=progress)
    except (DesignError, OSError, ValueError, TypeError) as exc:
        print(f"batch refused: {exc}", file=sys.stderr)
        return 1
    print(json.dumps({"manifest": out.root + "/manifest.json", "counts": m["counts"]}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

