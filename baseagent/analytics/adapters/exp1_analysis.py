"""Convert an Experiment 1 `ANALYSIS.json`-shaped file to `baseagent-analysis/v2` (DRAFT; EXPERIMENTAL, see `STABILITY.md`).

    python -m baseagent.analytics.adapters.exp1_analysis FILE --out OUT.json [--release ID]

The comparison panel (`analytics/compare/`) displays the result and computes nothing; this adapter computes nothing
either. It MOVES fields, one to one:

  * one comparison per contrast `C1`..`C8`, in that order;
  * `intervals`: one per interval key the contrast has (`directional_interval`, `equivalence_interval`,
    `welch_directional_interval`, `interval`), with `kind` = that key's name and `level` = null and `method` = null.
    No key in the known set states a level or a method for one interval; the contrast's single `level` and `method`
    are copied into `details`, never onto the intervals (nothing is inferred). An interval key whose value is null is
    kept in `details` as null and drawn as nothing;
  * `estimate` = `diff`, `n` = `n_llm`, else `runs` (`details` says which), `verdict` = `classification` verbatim;
  * every other key of the contrast goes into the comparison's `details` verbatim;
  * `qualifiers`: the contrast's `collapse_sensitivity` entries, one string per key, e.g.
    "collapse sensitivity: sensitive = no" (strings verbatim, other values as JSON);
  * every top-level key except `contrasts` (labels, lower_tail, interaction, robustness, collapse_sensitivity, ...)
    goes into the file-wide `details` verbatim.

Fail-closed. A key outside the known key set (top level, a contrast, a collapse-sensitivity entry) or a contrast id
outside C1..C8 halts with an error naming it: an unknown key may carry a meaning this mapping would drop or misplace.
The known set is Experiment 1's ANALYSIS.json key list (keys only, listed under the exposure rule, 2026-10-30), the
same set `analytics/fixtures_gen/exp1_shapes.py` builds its synthetic file from. Keys INSIDE a verbatim block (for
example `lower_tail`'s cells or `per_control`'s controls) are not checked: they are copied, never interpreted.

Exposure gate (`_gate.py`, shared with exp1). The source is read ONCE (a regular file, not a link), and the bytes
hashed are the bytes parsed (strictly: a bare NaN/Infinity token refuses). It is converted only when it lies under
`analytics/fixtures/exp1-shapes/` and is listed (path and sha256) in analytics/fixtures/index.json (synthetic, made by
`exp1_shapes.py`), or when `baseagent.analytics.releases.covers(path, sha256)` returns a verified release for its
repository-relative path and exact bytes (metaplan C4; `--release ID` additionally requires it to be that release).
Only a release signed by the operator verifies, so without one only the synthetic fixtures convert. The output is
checked against `baseagent/schemas/analysis.schema.json` before it is written. `--out` must not exist (create-only),
and its folder follows exp1's root rule: never inside an `AgenticCapital/experiment1` folder, and inside a git working
tree only when gitignored there, or, for a synthetic source only, under this repository's analytics/fixtures/.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import sys
from typing import Optional

from baseagent.checks._json import strict_loads
from ._gate import REPO, AdapterRefused, Source, check_root, gate_sources

SCHEMA = "baseagent-analysis/v2"
TOOL = "baseagent.analytics.adapters.exp1_analysis"
VERSION = "1"

CONTRAST_IDS = tuple(f"C{i}" for i in range(1, 9))
INTERVAL_KEYS = ("directional_interval", "equivalence_interval", "welch_directional_interval", "interval")
N_KEYS = ("n_llm", "runs")      # n is the first of these present
# The known key set (keys only). Top level: every key here except `contrasts` goes to the file-wide details.
TOP_KEYS = frozenset({
    "analysis_code", "cohort", "contrasts", "collapse_sensitivity", "expected_service", "exploratory",
    "final_comparator_block", "incomplete_cells", "inference", "interaction", "labels", "lower_tail", "model",
    "pilot_runs_excluded", "plan_sha", "robustness", "runs_of_other_cohorts_excluded", "runtime", "side_runs",
    "departure", "decisions_only_argmax"})
CONTRAST_KEYS = frozenset({
    "classification", "delta", "diff", "directional_interval", "equivalence_interval", "kind", "level", "method",
    "n_comparator", "n_llm", "n_llm_undefined", "se", "welch_directional_interval", "activity_safeguard",
    "dispersion_safeguard", "interval", "material", "runs", "runs_trading", "rates", "tau", "direction",
    "per_control"})
COLLAPSE_KEYS = frozenset({"probability_unseen", "sensitive", "tipping_share"})
N_NOTE = "n taken from (adapter)"   # the one details key the adapter adds; it says which source key `n` is


def _is_num(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def gate(path: pathlib.Path, release: Optional[str] = None) -> tuple:
    """Read `path` once and decide whether the adapter may convert it: (Source, {synthetic, release, sha256}); raises
    AdapterRefused if not."""
    src = Source(pathlib.Path(path), REPO)
    rel = gate_sources([src], release)
    return src, {"synthetic": rel is None, "release": rel["id"] if rel else None, "sha256": src.sha256}


def _unknown(keys, known, where: str) -> None:
    extra = sorted(set(keys) - known)
    if extra:
        raise AdapterRefused(f"unknown key {extra[0]!r} in {where}" + (f" (and {len(extra) - 1} more)" if len(extra) > 1 else "")
                           + "; the mapping is defined only for the known key set, so nothing was written")


def _qualifier_value(v) -> str:
    return v if isinstance(v, str) else json.dumps(v)


def _comparison(cid: str, c: dict, collapse: Optional[dict]) -> dict:
    if not isinstance(c, dict):
        raise AdapterRefused(f"contrasts.{cid} is not an object")
    _unknown(c.keys(), CONTRAST_KEYS, f"contrasts.{cid}")
    details, intervals = {}, []
    for k, v in c.items():
        if k in INTERVAL_KEYS:
            if v is None:
                details[k] = None
                continue
            if not (isinstance(v, list) and len(v) == 2 and all(_is_num(x) for x in v)):
                raise AdapterRefused(f"contrasts.{cid}.{k} is not a [lo, hi] pair of numbers")
            intervals.append({"kind": k, "level": None, "lo": v[0], "hi": v[1], "method": None})
        elif k == "diff" and (v is None or _is_num(v)):
            continue
        elif k == "classification" and (v is None or isinstance(v, str)):
            continue
        else:
            details[k] = v
    n_key = next((k for k in N_KEYS if isinstance(c.get(k), int) and not isinstance(c.get(k), bool) and c[k] >= 0), None)
    if n_key:
        details.pop(n_key)
        details[N_NOTE] = n_key
    qualifiers = []
    if collapse is not None:
        if not isinstance(collapse, dict):
            raise AdapterRefused(f"collapse_sensitivity.{cid} is not an object")
        _unknown(collapse.keys(), COLLAPSE_KEYS, f"collapse_sensitivity.{cid}")
        qualifiers = [f"collapse sensitivity: {k} = {_qualifier_value(v)}" for k, v in collapse.items()]
    return {"id": cid, "label": None, "band": None, "unit": None, "estimate": c.get("diff") if _is_num(c.get("diff")) else None,
            "interval": None, "n": c[n_key] if n_key else None,
            "verdict": c.get("classification") if isinstance(c.get("classification"), str) else None,
            "intervals": intervals, "details": details, "qualifiers": qualifiers}


def convert(src: dict, *, source_path: str, sha256: str, synthetic: bool, release: Optional[str] = None) -> dict:
    """The `baseagent-analysis/v2` document for an ANALYSIS.json-shaped object. Raises AdapterRefused on unknown keys."""
    if not isinstance(src, dict):
        raise AdapterRefused("the source is not a JSON object")
    _unknown(src.keys(), TOP_KEYS, "the top level")
    contrasts = src.get("contrasts")
    if not isinstance(contrasts, dict):
        raise AdapterRefused("the source has no contrasts object")
    _unknown(contrasts.keys(), frozenset(CONTRAST_IDS), "contrasts")
    collapse = src.get("collapse_sensitivity") or {}
    if not isinstance(collapse, dict):
        raise AdapterRefused("collapse_sensitivity is not an object")
    _unknown(collapse.keys(), frozenset(contrasts), "collapse_sensitivity (a contrast the file does not report)")
    model = src.get("model")
    title = f"ANALYSIS.json ({model})" if isinstance(model, str) and model else "ANALYSIS.json"
    out = {
        "schema": SCHEMA,
        "title": f"Synthetic {title}: layout test only" if synthetic else title,
        "synthetic": synthetic,
        "note": ("Invented values in the shape of Experiment 1's ANALYSIS.json (analytics/fixtures_gen/exp1_shapes.py). "
                 "They describe no model, run or experiment." if synthetic else None),
        "produced_by": {"tool": TOOL, "version": VERSION},
        "declared_at": None, "data_at": None, "preregistered": None,
        "method": {"interval": None, "level": None},
        "sources": [{"path": source_path, "sha256": sha256, "release": release}],
        "comparisons": [_comparison(cid, contrasts[cid], collapse.get(cid)) for cid in CONTRAST_IDS if cid in contrasts],
        "details": {k: v for k, v in src.items() if k != "contrasts"},
    }
    from baseagent.checks import _schema
    errs = list(_schema.iter_errors(out, _schema.load_schema("analysis")))
    if errs:
        raise AdapterRefused(f"the output does not match analysis.schema.json: {errs[0]}")
    return out


def convert_file(path: pathlib.Path, release: Optional[str] = None) -> dict:
    """Gate, read and convert one file (the gated bytes are the parsed bytes)."""
    path = pathlib.Path(path)
    src, g = gate(path, release)
    try:
        doc = strict_loads(src.data)
    except ValueError as exc:
        raise AdapterRefused(f"{path} is not strict JSON: {exc}") from None
    shown = src.path.relative_to(REPO).as_posix() if src.path.is_relative_to(REPO) else str(path)
    return convert(doc, source_path=shown, sha256=g["sha256"], synthetic=g["synthetic"], release=g["release"])


def main(argv: Optional[list] = None) -> int:
    ap = argparse.ArgumentParser(prog=f"python -m {TOOL}", description="ANALYSIS.json -> baseagent-analysis/v2 (DRAFT)")
    ap.add_argument("file")
    ap.add_argument("--out", required=True, help="the v2 file to write (must not exist)")
    ap.add_argument("--release", help="require the source to be covered by this release id")
    a = ap.parse_args(argv)
    out = pathlib.Path(a.out)
    try:
        doc = convert_file(pathlib.Path(a.file), a.release)
        check_root(out.parent if str(out.parent) else pathlib.Path("."), synthetic=doc["synthetic"])
        with out.open("x", encoding="utf-8") as fh:
            fh.write(json.dumps(doc, indent=1) + "\n")
    except (AdapterRefused, FileExistsError, OSError) as exc:
        print(f"exp1_analysis: {exc}", file=sys.stderr)
        return 2
    print(json.dumps({"out": str(out), "comparisons": len(doc["comparisons"]),
                      "intervals": sum(len(c["intervals"]) for c in doc["comparisons"])}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
