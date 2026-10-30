"""python -m baseagent.checks.runs DIR — check a batch directory written by `baseagent.analytics.batch`. Offline.

1. `DIR/manifest.json` must be strict JSON and validate against `baseagent/schemas/manifest.schema.json`
   (HIGH `schema`).
2. The manifest's `counts` must equal the runs' statuses                                  -> HIGH `counts`
   and each run's `config_id` must be one of the manifest's configurations               -> HIGH `config`
3. Every file a run lists must stay inside DIR, exist, and match its sha256 and size       -> HIGH `file`
   (a path with `..`, an absolute path or a symbolic link is refused, never followed).
4. Each `*_table_json` file must validate against `table.schema.json`, and each `trace`
   file against `trace.schema.json`                                                       -> HIGH `schema`
   and each run's own `run.json` must equal its record in the manifest                    -> HIGH `run-record`
   (a run directory without `run.json` is a MEDIUM `run-record` finding).
5. A manifest whose runs live in a runs table (`runs` empty, `runs_table` set; metaplan C2) has that file checked
   against its sha256, size and row count (HIGH `file`, `counts`) and each line validated against run.schema.json
   (HIGH `schema`); checks 2-4 then apply to those records, and no `run.json` is expected (the table is the record).

Only the first five findings of each code are listed; `details.further_occurrences` counts the rest. Exit: 0 PASS,
1 HALT or an error, 2 usage error, 3 CONDITIONAL_PASS. Outside SemVer (see STABILITY.md).
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import os
import pathlib
import stat
from typing import Optional

from baseagent.analytics.record import STATUSES
from baseagent.checks._json import strict_loads
from baseagent.checks._report import CheckFinding, emit, note
from baseagent.checks._schema import iter_errors, load_schema
from baseagent.errors import CheckInputError, SchemaError

_SHOWN = 5   # findings listed per code (a batch has many files; stream.py lists the first of each code)


def _inside(root: pathlib.Path, rel: str) -> Optional[pathlib.Path]:
    """`root/rel` when every part of `rel` is a plain name, no component is a symbolic link and the last is a regular
    file (or missing); else None. A FIFO or device in the directory is refused, so it cannot hang the check."""
    parts = rel.split("/")
    if rel.startswith("/") or "\\" in rel or any(p in ("", ".", "..") for p in parts):
        return None
    p = root
    for name in parts:
        p = p / name
        try:
            mode = os.lstat(p).st_mode
        except FileNotFoundError:
            return p
        if stat.S_ISLNK(mode):
            return None
    return p if stat.S_ISREG(mode) else None


def _table_runs(root: pathlib.Path, ref: dict, findings: list) -> list:
    """The run records of a manifest's `runs_table` (gzip JSON lines), checked against its sha256, size and row count,
    each validated against run.schema.json. Records that fail validation are reported and left out."""
    where = f"manifest.json/runs_table ({ref['path']})"
    p = _inside(root, ref["path"])
    if p is None or not p.is_file():
        findings.append(CheckFinding("file", "high", "the runs table is missing, a link, or leaves the directory", where))
        return []
    data = p.read_bytes()
    if hashlib.sha256(data).hexdigest() != ref["sha256"] or len(data) != ref["bytes"]:
        findings.append(CheckFinding("file", "high", "the runs table differs from its sha256 or size", where))
        return []
    try:
        lines = [x for x in gzip.decompress(data).decode("utf-8").splitlines() if x.strip()]
    except (OSError, EOFError, UnicodeDecodeError):
        findings.append(CheckFinding("schema", "high", "the runs table is not gzip-compressed UTF-8", where))
        return []
    if len(lines) != ref["rows"]:
        findings.append(CheckFinding("counts", "high", f"the runs table has {len(lines)} rows; the manifest says "
                                     f"{ref['rows']}", where))
    schema, out = load_schema("run"), []
    for i, line in enumerate(lines, 1):
        try:
            rec = strict_loads(line)
        except ValueError:
            findings.append(CheckFinding("schema", "high", "not strict JSON", f"{ref['path']} line {i}"))
            continue
        errs = list(iter_errors(rec, schema))
        for loc, m in errs:
            findings.append(CheckFinding("schema", "high", m, f"{ref['path']} line {i}{loc}"))
        if not errs:
            out.append(rec)
    return out


def check_dir(root: pathlib.Path) -> tuple:
    """(findings, details) for the batch directory `root`."""
    findings: list = []
    details: dict = {"dir": str(root)}
    mpath = _inside(root, "manifest.json")
    if mpath is None:
        raise CheckInputError("manifest.json is a link or not a regular file")
    try:
        raw = mpath.read_bytes()
    except OSError as exc:
        raise CheckInputError(f"manifest unreadable: {type(exc).__name__}") from None
    details["manifest_sha256"] = hashlib.sha256(raw).hexdigest()
    try:
        man = strict_loads(raw)
    except ValueError:
        raise CheckInputError("manifest.json is not strict JSON") from None
    errs = list(iter_errors(man, load_schema("manifest")))
    if errs:
        return [CheckFinding("schema", "high", m, f"manifest.json{loc}") for loc, m in errs], details
    runs = man["runs"]
    in_table = not runs and isinstance(man.get("runs_table"), dict)
    if in_table:                                       # metaplan C2: the run records live in runs.jsonl.gz
        runs = _table_runs(root, man["runs_table"], findings)
        details["runs_table"] = {"path": man["runs_table"]["path"], "rows": len(runs)}
    details.update(model=man["model"], runs=len(runs), counts=man["counts"])
    actual = {s: sum(1 for r in runs if r["status"] == s) for s in STATUSES}
    if actual != man["counts"]:
        findings.append(CheckFinding("counts", "high", f"counts {man['counts']} but the runs give {actual}",
                                     "manifest.json/counts"))
    ids = {c["config_id"] for c in man["configs"]}
    table_schema, trace_schema = load_schema("table"), load_schema("trace")
    for i, r in enumerate(runs):
        where = f"runs/{i} ({r['run_id']})"
        if r["config_id"] not in ids:
            findings.append(CheckFinding("config", "high", f"config_id {r['config_id']} is not in configs", where))
        for key, f in r["files"].items():
            p = _inside(root, f["path"])
            if p is None:
                findings.append(CheckFinding("file", "high", f"{key}: path {f['path']!r} leaves the directory, "
                                             "passes through a link or is not a regular file", where))
                continue
            try:
                data = p.read_bytes()
            except OSError:
                findings.append(CheckFinding("file", "high", f"{key}: {f['path']} is missing", where))
                continue
            if hashlib.sha256(data).hexdigest() != f["sha256"] or len(data) != f["bytes"]:
                findings.append(CheckFinding("file", "high", f"{key}: {f['path']} differs from its sha256 or size",
                                             where))
                continue
            schema = table_schema if key.endswith("_table_json") else trace_schema if key == "trace" else None
            if schema is not None:
                try:
                    doc = strict_loads(data)
                except ValueError:
                    findings.append(CheckFinding("schema", "high", f"{key}: not strict JSON", f["path"]))
                    continue
                for loc, m in iter_errors(doc, schema):
                    findings.append(CheckFinding("schema", "high", m, f"{f['path']}{loc}"))
        if in_table:                                   # the runs table is the record; there is no run.json to match
            continue
        own = _inside(root, f"runs/{r['run_id']}/run.json")
        if own is None or not own.is_file():
            findings.append(CheckFinding("run-record", "medium", "no run.json beside the run's files", where))
            continue
        try:
            own_doc = strict_loads(own.read_bytes())
        except ValueError:
            findings.append(CheckFinding("run-record", "high", "run.json is not strict JSON", where))
            continue
        expect = {k: v for k, v in r.items() if k != "config_index"}
        if own_doc != expect:
            findings.append(CheckFinding("run-record", "high", "run.json differs from the manifest's record", where))
    return findings, details


def _cap(findings: list, details: dict) -> list:
    shown: dict = {}
    out = []
    for f in findings:
        shown[f.code] = shown.get(f.code, 0) + 1
        if shown[f.code] <= _SHOWN:
            out.append(f)
    extra = {c: n - _SHOWN for c, n in shown.items() if n > _SHOWN}
    if extra:
        details["further_occurrences"] = extra
    return out


def run(path: str) -> int:
    root = pathlib.Path(path)
    if root.name == "manifest.json":
        root = root.parent
    findings, details = check_dir(root)
    return emit("runs", _cap(findings, details), details)


def main(argv: Optional[list] = None) -> int:
    p = argparse.ArgumentParser(prog="python -m baseagent.checks.runs",
                                description="Validate a batch directory (manifest, run records, tables, traces).")
    p.add_argument("path", help="the batch directory, or its manifest.json")
    args = p.parse_args(argv)
    note("runs check (offline)")
    try:
        return run(args.path)
    except (CheckInputError, SchemaError) as exc:
        return emit("runs", [CheckFinding(type(exc).__name__, "high", str(exc), "")], {"dir": args.path})


if __name__ == "__main__":
    raise SystemExit(main())
