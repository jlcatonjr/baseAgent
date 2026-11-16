#!/usr/bin/env python3
"""Fail when a path given is in the set of files Experiment 1's code identity hashes.

Usage: check_exp1_identity_paths.py ROOT [PATH ...]. Exit 0 with no hits, 1 with any. The set comes from
baseagent/production/identity.py's own functions, for both drivers, plus the science files beside them. It is a manual
check: nothing in CI runs it. dev-main-guard ran it on what a dev/main head added beyond main while main was frozen for
Experiment 1 (2026-11-04 to 2026-11-16); both were retired at the merge-back (#360). The whole of the production package, the harness directories, sim/ and config/ count by
prefix, so a file deleted from them (absent from this tree) is still a hit. A deleted file elsewhere in the driver's
closure is not caught: the closure is computed from the tree being checked.
"""
from __future__ import annotations

import json
import os
import sys


def identity_paths(root: str) -> set[str]:
    from baseagent.production import identity as ID
    if not os.path.realpath(ID.__file__).startswith(root + os.sep):
        raise SystemExit(f"identity.py loaded from outside {root}: {ID.__file__}")
    sim = os.path.join(root, "Projects/AgenticCapital/experiment1/sim")
    entry = tuple(f"baseagent.production.{m}" for m in ("journal", "llm_runner", "calllog"))
    found = set(ID.v02_closure(root, start_files=(os.path.join(sim, "ac_sim02.py"),), roots=entry))
    found |= {k for k, _ in ID.v02_data_files(root)}
    found |= set(ID.HARNESS_FILES) | set(ID._dir_files(root, ID.HARNESS_DIRS))
    for d, _, files in os.walk(os.path.join(root, ID.PRODUCTION_DIR)):
        if "__pycache__" not in d:
            found |= {os.path.relpath(os.path.join(d, f), root) for f in files}
    found |= {os.path.relpath(os.path.join(sim, f), root) for f in os.listdir(sim) if f.endswith(".py")}
    return found


def identity_dirs() -> tuple[str, ...]:
    from baseagent.production import identity as ID
    exp1 = "Projects/AgenticCapital/experiment1"
    return (ID.PRODUCTION_DIR, *ID.HARNESS_DIRS, f"{exp1}/sim", f"{exp1}/config")


def main(argv: list[str]) -> int:
    root = os.path.realpath(argv[1])
    sys.path.insert(0, root)   # run with python -I: the repository's own baseagent, nothing from the current directory
    found = identity_paths(root)
    paths = argv[2:]
    dirs = {d.rstrip("/") + "/" for d in identity_dirs()}
    hits = sorted(p for p in paths if p in found or any(p.startswith(d) for d in dirs))
    print(json.dumps({"identity_files": len(found), "checked": len(paths), "hits": hits}, indent=1))
    return 1 if hits else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
