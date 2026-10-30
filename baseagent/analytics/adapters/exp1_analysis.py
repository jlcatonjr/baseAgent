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

Exposure gate. The adapter reads a source only when it lies under `analytics/fixtures/exp1-shapes/` (synthetic, made
by `exp1_shapes.py`), or when `baseagent.analytics.releases.covers(path, sha256)` returns a verified release for it
(metaplan C4; `--release ID` additionally requires it to be that release). Until lane L-B's verification lands the
stub refuses every file, so only the synthetic fixtures convert. The output is checked against
`baseagent/schemas/analysis.schema.json` before it is written; `--out` must not exist (create-only).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import sys
from typing import Optional

from baseagent.analytics import releases

REPO = pathlib.Path(__file__).resolve().parents[3]
FIXTURE_ROOT = REPO / "analytics" / "fixtures" / "exp1-shapes"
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


class AdapterError(Exception):
    """The source cannot be converted as written (an unknown key, a malformed interval) or may not be read (the
    exposure gate). FATAL: nothing is written."""


def _sha256(p: pathlib.Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _is_num(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def gate(path: pathlib.Path, release: Optional[str] = None) -> dict:
    """Whether the adapter may read `path`. Returns {synthetic, release, sha256}; raises AdapterError if not."""
    p = path.resolve()
    sha = _sha256(p)
    if p.is_relative_to(FIXTURE_ROOT.resolve()):
        return {"synthetic": True, "release": None, "sha256": sha}
    v = releases.covers(str(p), sha)
    if v is None or not v.ok:
        raise AdapterError(f"refused: {path} is not under {FIXTURE_ROOT.relative_to(REPO)}/ and no verified release "
                           f"covers it with sha256 {sha}" + (f" ({v.reason})" if v is not None else ""))
    rid = (v.record or {}).get("id")
    if release is not None and rid != release:
        raise AdapterError(f"refused: {path} is covered by release {rid!r}, not {release!r}")
    return {"synthetic": False, "release": rid, "sha256": sha}


def _unknown(keys, known, where: str) -> None:
    extra = sorted(set(keys) - known)
    if extra:
        raise AdapterError(f"unknown key {extra[0]!r} in {where}" + (f" (and {len(extra) - 1} more)" if len(extra) > 1 else "")
                           + "; the mapping is defined only for the known key set, so nothing was written")


def _qualifier_value(v) -> str:
    return v if isinstance(v, str) else json.dumps(v)


def _comparison(cid: str, c: dict, collapse: Optional[dict]) -> dict:
    if not isinstance(c, dict):
        raise AdapterError(f"contrasts.{cid} is not an object")
    _unknown(c.keys(), CONTRAST_KEYS, f"contrasts.{cid}")
    details, intervals = {}, []
    for k, v in c.items():
        if k in INTERVAL_KEYS:
            if v is None:
                details[k] = None
                continue
            if not (isinstance(v, list) and len(v) == 2 and all(_is_num(x) for x in v)):
                raise AdapterError(f"contrasts.{cid}.{k} is not a [lo, hi] pair of numbers")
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
            raise AdapterError(f"collapse_sensitivity.{cid} is not an object")
        _unknown(collapse.keys(), COLLAPSE_KEYS, f"collapse_sensitivity.{cid}")
        qualifiers = [f"collapse sensitivity: {k} = {_qualifier_value(v)}" for k, v in collapse.items()]
    return {"id": cid, "label": None, "band": None, "unit": None, "estimate": c.get("diff") if _is_num(c.get("diff")) else None,
            "interval": None, "n": c[n_key] if n_key else None,
            "verdict": c.get("classification") if isinstance(c.get("classification"), str) else None,
            "intervals": intervals, "details": details, "qualifiers": qualifiers}


def convert(src: dict, *, source_path: str, sha256: str, synthetic: bool, release: Optional[str] = None) -> dict:
    """The `baseagent-analysis/v2` document for an ANALYSIS.json-shaped object. Raises AdapterError on unknown keys."""
    if not isinstance(src, dict):
        raise AdapterError("the source is not a JSON object")
    _unknown(src.keys(), TOP_KEYS, "the top level")
    contrasts = src.get("contrasts")
    if not isinstance(contrasts, dict):
        raise AdapterError("the source has no contrasts object")
    _unknown(contrasts.keys(), frozenset(CONTRAST_IDS), "contrasts")
    collapse = src.get("collapse_sensitivity") or {}
    if not isinstance(collapse, dict):
        raise AdapterError("collapse_sensitivity is not an object")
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
        raise AdapterError(f"the output does not match analysis.schema.json: {errs[0]}")
    return out


def convert_file(path: pathlib.Path, release: Optional[str] = None) -> dict:
    """Gate, read and convert one file."""
    path = pathlib.Path(path)
    g = gate(path, release)
    try:
        src = json.loads(path.read_bytes())
    except ValueError as exc:
        raise AdapterError(f"{path} is not JSON: {exc}") from None
    p = path.resolve()
    shown = p.relative_to(REPO).as_posix() if p.is_relative_to(REPO) else str(path)
    return convert(src, source_path=shown, sha256=g["sha256"], synthetic=g["synthetic"], release=g["release"])


def main(argv: Optional[list] = None) -> int:
    ap = argparse.ArgumentParser(prog=f"python -m {TOOL}", description="ANALYSIS.json -> baseagent-analysis/v2 (DRAFT)")
    ap.add_argument("file")
    ap.add_argument("--out", required=True, help="the v2 file to write (must not exist)")
    ap.add_argument("--release", help="require the source to be covered by this release id")
    a = ap.parse_args(argv)
    out = pathlib.Path(a.out)
    try:
        doc = convert_file(pathlib.Path(a.file), a.release)
        with out.open("x", encoding="utf-8") as fh:
            fh.write(json.dumps(doc, indent=1) + "\n")
    except (AdapterError, FileExistsError, OSError) as exc:
        print(f"exp1_analysis: {exc}", file=sys.stderr)
        return 2
    print(json.dumps({"out": str(out), "comparisons": len(doc["comparisons"]),
                      "intervals": sum(len(c["intervals"]) for c in doc["comparisons"])}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
