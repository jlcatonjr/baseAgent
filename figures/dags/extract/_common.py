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
