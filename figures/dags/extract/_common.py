"""Shared helpers for the extractors: repository paths, input hashing and spec writing (deterministic output)."""
import hashlib
import json
import pathlib

HERE = pathlib.Path(__file__).resolve().parent
DAGS = HERE.parent
REPO = DAGS.parents[1]
EXTRACTED = DAGS / "out" / "extracted"


def sha(paths):
    h = hashlib.sha256()
    for p in sorted(paths):
        h.update(str(pathlib.Path(p).relative_to(REPO)).encode())
        h.update(pathlib.Path(p).read_bytes())
    return h.hexdigest()


def write_spec(spec, generator, inputs, findings=None):
    inputs = list(inputs) + [HERE / generator, HERE / "_common.py"]   # a changed generator makes the graph stale too
    spec["schema"] = "baseagent-dag/v1"
    spec["provenance"] = {"kind": "extracted", "generator": f"figures/dags/extract/{generator}",
                          "inputs": sorted(str(pathlib.Path(p).relative_to(REPO)) for p in inputs),
                          "inputs_sha256": sha(inputs), "findings": findings or []}
    spec["nodes"] = sorted(spec["nodes"], key=lambda n: n["id"])
    spec["edges"] = sorted(spec["edges"], key=lambda e: (e["from"], e["to"], e["rel"]))
    EXTRACTED.mkdir(parents=True, exist_ok=True)
    (EXTRACTED / f"{spec['id']}.json").write_text(json.dumps(spec, indent=1, sort_keys=True) + "\n")
    return spec


# Plan item T2-8 moved the market and the production layer into the package. Evidence recorded before the move (the
# integration review's matrix, 2026-10-12) cites the old paths and lines; `relocate` maps them to the moved files.
# Per old path: (new path, [(after old line, line delta), ...]) — the moved files lost their sys.path lines.
T28_MOVES = {
    "models/zi_traders.py": ("baseagent/markets/zi_traders.py", [(45, -2), (47, -1)]),
    "models/cda/capabilities.py": ("baseagent/markets/cda/capabilities.py", [(13, -2), (16, -1)]),
    "models/cda/information.py": ("baseagent/markets/cda/information.py", [(62, -2), (65, -1)]),
    "models/cda/market.py": ("baseagent/markets/cda/market.py", [(29, -2), (33, -1)]),
    "models/cda/model.py": ("baseagent/markets/cda/model.py", [(50, -2), (55, -1)]),
    "models/cda/strategies.py": ("baseagent/markets/cda/strategies.py", [(41, -2), (43, -1)]),
    "experiments/agenticcapital_production/identity.py": ("baseagent/production/identity.py", [(31, 4)]),
}
T28_DIRS = {"models/cda/": "baseagent/markets/cda/", "experiments/agenticcapital_production/": "baseagent/production/"}


def _shift(n, shifts):
    return n + sum(d for after, d in shifts if n > after)


def relocate(path, lines=None):
    """(path, lines) of a pre-T2-8 citation in the moved files; anything else unchanged. `lines` is "a", "a-b" or a
    comma-separated list of those."""
    if path in T28_MOVES:
        new, shifts = T28_MOVES[path]
    else:
        old = next((d for d in T28_DIRS if path.startswith(d)), None)
        if old is None:
            return path, lines
        new, shifts = T28_DIRS[old] + path[len(old):], []
    if lines:
        parts = []
        for part in str(lines).split(","):
            ends = [str(_shift(int(x), shifts)) for x in part.strip().split("-")]
            parts.append("-".join(ends))
        lines = ", ".join(parts) if "," in str(lines) else parts[0]
    return new, lines
