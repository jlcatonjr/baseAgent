"""Cross-language conformance evidence -> `baseagent-conformance/v1` (metaplan C6, P9; EXPERIMENTAL, STABILITY.md).

    python -m baseagent.analytics.adapters.conformance --out FILE [EVIDENCE.json ...]

Reads the committed CDA v15 port evidence files, `experiments/harness/evidence/cda_v15_port_<port>_<date>.json`, and
writes one summary for the conformance page (`analytics/conformance/`). With no file named it reads every such file;
a named file must be one of them.

What it carries, and what it does not decide. Each port's `verdict`, its draw-level and replay counts and first
mismatches, its RNG check, errors, commit, date, spec, harness Python and record hash are copied VERBATIM from its
evidence file; the adapter computes no verdict and no count. It adds the source file's repository-relative path and
sha256, so a reader can check the summary against the committed evidence.

Authority. It reads only files in that one folder whose names match `cda_v15_port_*.json` (any other path is refused:
metaplan A10; @security cleared these files for display, W0) and whose `schema` is `cda-v15-port-conformance/v1`, and
it writes only `--out`, which must not exist yet (create-only). It starts no process and makes no network call.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import pathlib
import re
import stat
import sys
from typing import Iterable, Optional

SCHEMA = "baseagent-conformance/v1"
SOURCE_SCHEMA = "cda-v15-port-conformance/v1"
REPO = pathlib.Path(__file__).resolve().parents[3]
EVIDENCE_DIR = ("experiments", "harness", "evidence")
NAME = re.compile(r"^cda_v15_port_[a-z0-9][a-z0-9-]*_\d{4}-\d{2}-\d{2}\.json$")
# copied verbatim when present; nothing else from the evidence file is carried
CARRIED = ("port", "verdict", "commit", "date", "spec", "draw_level", "replay", "rng_check", "errors", "harness_python",
           "record_sha256")


class ConformanceError(ValueError):
    """An evidence path or file the adapter refuses."""


def evidence_dir(repo: pathlib.Path = REPO) -> pathlib.Path:
    return pathlib.Path(repo).joinpath(*EVIDENCE_DIR)


def _check_path(path, repo: pathlib.Path) -> pathlib.Path:
    """`path` if it names a regular file, reached through no link, directly in the evidence folder, and named
    cda_v15_port_<port>_<date>.json; else ConformanceError."""
    p = pathlib.Path(path)
    if not p.is_absolute():
        p = pathlib.Path(os.path.abspath(p))
    folder = evidence_dir(repo)
    if p.parent != folder and os.path.realpath(p.parent) != os.path.realpath(folder):
        raise ConformanceError(f"refused: {p.name} is not in {'/'.join(EVIDENCE_DIR)}/")
    if not NAME.match(p.name):
        raise ConformanceError(f"refused: {p.name} is not a cda_v15_port_<port>_<date>.json evidence file")
    q, c = folder / p.name, pathlib.Path(repo)
    for name in (*EVIDENCE_DIR, p.name):              # no symbolic link from the checkout down to the file
        c = c / name
        if c.is_symlink():
            raise ConformanceError(f"refused: {'/'.join(c.relative_to(repo).parts)} is a symbolic link")
    try:
        mode = os.lstat(q).st_mode
    except OSError:
        raise ConformanceError(f"refused: {p.name} does not exist") from None
    if not stat.S_ISREG(mode):
        raise ConformanceError(f"refused: {p.name} is not a regular file")
    return q


def default_paths(repo: pathlib.Path = REPO) -> list:
    d = evidence_dir(repo)
    return sorted(d / n for n in os.listdir(d) if NAME.match(n))


def summarise(paths: Optional[Iterable] = None, repo: pathlib.Path = REPO) -> dict:
    """The `baseagent-conformance/v1` summary of the named evidence files (default: all of them), sorted by port and
    date."""
    repo = pathlib.Path(repo)
    files = [_check_path(p, repo) for p in (default_paths(repo) if paths is None else paths)]
    if not files:
        raise ConformanceError("no cda_v15_port_*.json evidence files found")
    ports = []
    for f in files:
        raw = f.read_bytes()
        try:
            doc = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, ValueError):
            raise ConformanceError(f"{f.name} is not UTF-8 JSON") from None
        if not isinstance(doc, dict) or doc.get("schema") != SOURCE_SCHEMA:
            raise ConformanceError(f"{f.name} is not a {SOURCE_SCHEMA} file")
        if not isinstance(doc.get("port"), str) or not isinstance(doc.get("verdict"), str):
            raise ConformanceError(f"{f.name} lacks a port or a verdict")
        entry = {k: doc[k] for k in CARRIED if k in doc}
        entry["source"] = {"path": "/".join((*EVIDENCE_DIR, f.name)), "sha256": hashlib.sha256(raw).hexdigest()}
        ports.append(entry)
    ports.sort(key=lambda e: (e["port"], str(e.get("date") or ""), e["source"]["path"]))
    specs = sorted({e["spec"] for e in ports if isinstance(e.get("spec"), str)})
    return {"schema": SCHEMA, "spec": "; ".join(specs) or "not stated",
            "produced_by": {"tool": "baseagent.analytics.adapters.conformance", "source_schema": SOURCE_SCHEMA},
            "note": "Verdicts and counts are copied verbatim from the committed evidence files; nothing is recomputed.",
            "ports": ports}


def write(summary: dict, out) -> pathlib.Path:
    """Write `summary` to `out`, which must not exist yet."""
    p = pathlib.Path(out)
    with open(p, "x", encoding="utf-8") as fh:
        fh.write(json.dumps(summary, indent=1, allow_nan=False) + "\n")
    return p


def main(argv: Optional[list] = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m baseagent.analytics.adapters.conformance",
                                 description=__doc__.split("\n\n")[0])
    ap.add_argument("--out", required=True, help="the summary file to write (must not exist)")
    ap.add_argument("evidence", nargs="*", help="cda_v15_port_*.json files in experiments/harness/evidence/ "
                                                "(default: all of them)")
    a = ap.parse_args(argv)
    try:
        s = summarise(a.evidence or None)
        write(s, a.out)
    except (ConformanceError, OSError) as exc:
        print(f"conformance refused: {exc}", file=sys.stderr)
        return 1
    print(json.dumps({"out": a.out, "ports": [e["port"] for e in s["ports"]]}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
