"""python -m baseagent.checks.trace PATH — check a `baseagent-trace/v1` file (viz/trace-schema.md). Offline.

1. The file must be strict JSON: a bare `NaN`/`Infinity` token is a HIGH `non-finite` finding (the schema document
   requires non-finite scalars as `null`, because `JSON.parse` rejects those tokens).
2. It must validate against `baseagent/schemas/trace.schema.json` (each violation is a HIGH `schema` finding).
3. Invariants the schema cannot express (only checked when the schema passes):
   * `frames[].t` strictly increasing                                      -> MEDIUM `frame-order`
   * with `grid`, every `cells`/`agents` coordinate inside it              -> MEDIUM `grid-bounds`
   * categorical with a `legend`, every cell value is a legend key         -> MEDIUM `legend-key`
   * with frames present, every `series` array has one value per frame     -> LOW `series-alignment` (rule 3; a
     standalone series of another length is allowed by "or standalone", so this is advisory)

Exit: 0 PASS, 1 HALT or an error, 2 usage error, 3 CONDITIONAL_PASS. Outside SemVer (see STABILITY.md).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
from typing import Optional

from baseagent.checks._report import CheckFinding, emit, note
from baseagent.checks._schema import iter_errors, load_schema
from baseagent.errors import CheckInputError, SchemaError


class _NonFinite(ValueError):
    pass


def _refuse_constant(name):
    raise _NonFinite(name)


def invariants(doc: dict) -> list:
    """The findings for the invariants of viz/trace-schema.md that the JSON Schema cannot express. Pure."""
    out: list = []
    frames = doc.get("frames", [])
    for i in range(1, len(frames)):
        if frames[i]["t"] <= frames[i - 1]["t"]:
            out.append(CheckFinding("frame-order", "medium", f"frame t={frames[i]['t']} does not follow "
                                    f"t={frames[i - 1]['t']}", f"/frames/{i}/t"))
            break
    grid = doc.get("grid")
    legend = doc.get("legend")
    categorical = doc.get("cell_kind") == "categorical" and legend is not None
    oob = bad_key = None
    for i, fr in enumerate(frames):
        for layer in ("cells", "agents"):
            for j, c in enumerate(fr.get(layer, [])):
                if grid and oob is None and not (0 <= c[0] < grid["width"] and 0 <= c[1] < grid["height"]):
                    oob = (f"/frames/{i}/{layer}/{j}", c[0], c[1])
                if layer == "cells" and categorical and bad_key is None and _legend_key(c[2]) not in legend:
                    bad_key = (f"/frames/{i}/cells/{j}", c[2])
    if oob:
        out.append(CheckFinding("grid-bounds", "medium", f"({oob[1]}, {oob[2]}) is outside the "
                                f"{grid['width']}x{grid['height']} grid (first occurrence)", oob[0]))
    if bad_key:
        out.append(CheckFinding("legend-key", "medium", f"cell value {bad_key[1]!r} is not a legend key "
                                "(first occurrence)", bad_key[0]))
    if frames:
        for name, values in sorted(doc.get("series", {}).items()):
            if len(values) != len(frames):
                out.append(CheckFinding("series-alignment", "low", f"series {name!r} has {len(values)} value(s) "
                                        f"for {len(frames)} frame(s)", f"/series/{name}"))
    return out


def _legend_key(v) -> str:
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    return str(v)


def run(path: str) -> int:
    p = pathlib.Path(path)
    details: dict = {"trace": str(p)}
    try:
        raw = p.read_bytes()
    except OSError as exc:
        raise CheckInputError(f"trace unreadable: {type(exc).__name__}") from None
    details["sha256"] = hashlib.sha256(raw).hexdigest()
    try:
        doc = json.loads(raw, parse_constant=_refuse_constant)
    except _NonFinite as exc:
        return emit("trace", [CheckFinding("non-finite", "high", f"bare {exc} token (emit null instead)", "")],
                    details)
    except ValueError as exc:
        raise CheckInputError(f"trace is not JSON: {type(exc).__name__}") from None
    findings = [CheckFinding("schema", "high", msg, loc) for loc, msg in iter_errors(doc, load_schema("trace"))]
    if not findings:
        findings = invariants(doc)
        details.update(model=doc.get("model"), frames=len(doc.get("frames", [])),
                       series=len(doc.get("series", {})), events=len(doc.get("events", [])))
    return emit("trace", findings, details)


def main(argv: Optional[list] = None) -> int:
    p = argparse.ArgumentParser(prog="python -m baseagent.checks.trace",
                                description="Validate a baseagent-trace/v1 file (schema, then invariants).")
    p.add_argument("path", help="the *.trace.json file")
    args = p.parse_args(argv)
    note("trace check (offline)")
    try:
        return run(args.path)
    except (CheckInputError, SchemaError) as exc:
        return emit("trace", [CheckFinding(type(exc).__name__, "high", str(exc), "")], {"trace": args.path})


if __name__ == "__main__":
    raise SystemExit(main())
