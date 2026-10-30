"""python -m baseagent.checks.stream PATH — check a `baseagent-stream/v1` NDJSON file (`viz/stream_model.py`). Offline.

1. Every non-empty line must be strict JSON: a bare `NaN`/`Infinity` token is a HIGH `non-finite` finding, and a line
   that is not JSON is a HIGH `not-json` finding.
2. Every line must validate against `baseagent/schemas/stream.schema.json` (each violation is a HIGH `schema`
   finding, located as `line N` plus its JSON pointer).
3. The order, checked only when every line passes 1 and 2:
   * exactly one `meta` line, and it is the first                          -> HIGH `order`
   * at most one `done` line, and nothing after it                         -> HIGH `order`
   * no `done` line (a stream cut off before it ended)                     -> MEDIUM `truncated`
   * `frame.t` strictly increasing (INFERRED, not stated by the protocol)  -> LOW `frame-order`
   `done.ticks` is not compared with the frame count: the Python streams differ (Schelling sends a tick-0 frame and
   one per step; ZI sends one frame per period from t=0, so `ticks` equals the frame count).

Only the first of each finding code is reported, with the number of further occurrences in `details`. Exit: 0 PASS,
1 HALT or an error, 2 usage error, 3 CONDITIONAL_PASS. Outside SemVer (see STABILITY.md).
"""
from __future__ import annotations

import argparse
import hashlib
import pathlib
from typing import Optional

from baseagent.checks._json import NonFinite, strict_loads
from baseagent.checks._report import CheckFinding, emit, note
from baseagent.checks._schema import iter_errors, load_schema
from baseagent.errors import CheckInputError, SchemaError


def order_findings(lines: list) -> list:
    """The findings for the stream's order (rule 3 above), over already-validated line objects. Pure."""
    out: list = []
    kinds = [o["kind"] for o in lines]
    if kinds.count("meta") != 1 or kinds[:1] != ["meta"]:
        out.append(CheckFinding("order", "high", f"expected one meta line first; found {kinds.count('meta')} "
                                "meta line(s)" + ("" if kinds[:1] == ["meta"] else ", not first"), "line 1"))
    if "done" in kinds:
        last = len(kinds) - 1 - kinds[::-1].index("done")
        if kinds.count("done") > 1 or last != len(kinds) - 1:
            out.append(CheckFinding("order", "high", "a done line must be the last line, once", f"line {last + 1}"))
    else:
        out.append(CheckFinding("truncated", "medium", "no done line: the stream ended before the model finished",
                                f"line {len(kinds)}"))
    frames = [(i, o) for i, o in enumerate(lines) if o["kind"] == "frame"]
    for (i0, a), (i1, b) in zip(frames, frames[1:]):
        if b["t"] <= a["t"]:
            out.append(CheckFinding("frame-order", "low", f"frame t={b['t']} does not follow t={a['t']} (inferred "
                                    "check)", f"line {i1 + 1}"))
            break
    return out


def run(path: str) -> int:
    p = pathlib.Path(path)
    details: dict = {"stream": str(p)}
    try:
        raw = p.read_bytes()
    except OSError as exc:
        raise CheckInputError(f"stream unreadable: {type(exc).__name__}") from None
    details["sha256"] = hashlib.sha256(raw).hexdigest()
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        raise CheckInputError("stream is not UTF-8") from None
    schema = load_schema("stream")
    first: dict = {}
    extra: dict = {}

    def add(f: CheckFinding) -> None:
        if f.code in first:
            extra[f.code] = extra.get(f.code, 0) + 1
        else:
            first[f.code] = f

    lines: list = []
    for n, line in enumerate(text.splitlines(), start=1):
        if not line.strip():
            continue
        try:
            obj = strict_loads(line)
        except NonFinite as exc:
            add(CheckFinding("non-finite", "high", f"bare {exc} token (emit null instead)", f"line {n}"))
            continue
        except ValueError:
            add(CheckFinding("not-json", "high", "line is not JSON", f"line {n}"))
            continue
        errs = list(iter_errors(obj, schema))
        for loc, msg in errs:
            add(CheckFinding("schema", "high", msg, f"line {n} {loc}".rstrip()))
        if not errs:
            lines.append(obj)
    if not lines and not first:
        raise CheckInputError("stream is empty")
    if not first:
        for f in order_findings(lines):
            add(f)
        details.update(model=lines[0].get("model") if lines[0]["kind"] == "meta" else None,
                       frames=sum(1 for o in lines if o["kind"] == "frame"))
    if extra:
        details["further_occurrences"] = extra
    return emit("stream", list(first.values()), details)


def main(argv: Optional[list] = None) -> int:
    p = argparse.ArgumentParser(prog="python -m baseagent.checks.stream",
                                description="Validate a baseagent-stream/v1 NDJSON file (each line, then the order).")
    p.add_argument("path", help="the NDJSON stream file")
    args = p.parse_args(argv)
    note("stream check (offline)")
    try:
        return run(args.path)
    except (CheckInputError, SchemaError) as exc:
        return emit("stream", [CheckFinding(type(exc).__name__, "high", str(exc), "")], {"stream": args.path})


if __name__ == "__main__":
    raise SystemExit(main())
