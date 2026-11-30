"""Import Experiment 1's control records and T51 run results as baseagent experiments (metaplan P1, P4, P5, P7).

    python -m baseagent.analytics.adapters.exp1 controls --source controls[_final]_vN.json --root ROOT_REF
                                                         [--release ID] [--events] [--turn-paths FILE]
    python -m baseagent.analytics.adapters.exp1 t51 --source T51_MODEL_FOLDER --root ROOT_REF [--release ID]
                                                         [--turn-paths FILE]
                                                         (the T51 import lives in exp1_t51.py)

ROOT_REF is a registered results root (its id, label or path; see `python -m baseagent.analytics.results roots`).

What it makes. Each import writes NEW experiment folders `<root>/experiments/<UTC time>-<slug>/` (create-only), in
`results record`'s layout: `runs.jsonl.gz` (one `baseagent-run/v1` record per line, gzip with a zero timestamp), then
`experiment.json`, then `manifest.json` last (its presence marks the import finished). The manifest's `runs` is empty
and its `runs_table` names the runs file (metaplan C2), which the pages read eagerly.

  * controls: one experiment per control record (`controls_vN.json` or `controls_final_vN.json`, with its
    `_runs.jsonl.gz` beside it). A
    family is a cell (world|arm|Q[|gN]); a run is one line of the runs file. Its `outputs` are the 39 measures, its
    `periods` the per-period rows inline ({columns, rows}; `time_unit` "period"), its `reference` the line's reference
    values when it has them, its code identity the line's `code_sha` (the manifest's `code` carries the record's
    harness identity and file hashes). The manifest's `checks` carry the record's determinism block and every
    `regression_vX_vN.json` beside it. With `--events`, each run's
    `events_vN/<world>_<arm>_<Q>_g<grid>_<seed>.jsonl.gz` (`events_final_vN/` beside a final record) is copied into `runs/<run_id>/events.jsonl.gz` and listed in the run's `files` with its sha256; without it, event
    files are not read at all. With `--turn-paths FILE` (a `baseagent-turn-paths/v1` or `/v2` file written by
    experiments/harness/exp1_turn_paths.py; a source file like any other, so a release must cover it), each run with an
    entry gets an inline `turn_paths` block: the gains realized by the end of each turn of each period (speed.py). The
    file's config_sha256 must be the record's code.config; each entry must match its run's trace_sha and period count,
    its final gains / M each period's recorded efficiency, and its stop turn the period's recorded turns used; an entry
    naming no run of the record halts the import.
    Runs without an entry get none, and the manifest's `source.turn_paths` counts both.
    The summary's cell keys must include at least one key built from the runs (world|arm|Q[|gN]), else the import halts.
  * t51 (`exp1_t51.py`): one experiment per (phase, tier, cohort) in a model's folder of
    `<cell>_<tier>_<seed>.result.json` files; see that module.

Every run carries `source` {adapter "exp1", path, sha256} naming the file it came from. Fields the run record has no
place for (wealth paths, violation details, sessions, fingerprints, amendments) are left out and listed in the
manifest's `source.dropped`; non-finite numbers become null and are counted in `source.nonfinite_to_null`. The source
records no start or wall time, so a run's `started` is the source file's modification time (the fixture time when
`$BASEAGENT_FIXED_TIME` is set) and its `wall_s` is 0; the manifest's `source.timing` says so.

Gates (`_gate.py`, shared with exp1_t51 and exp1_analysis; fail-closed; metaplan P1 and P2):
  * Every source file read must be covered by a verified release: `releases.covers(path, sha256)` must return a
    verdict that is ok, for the exact bytes read (each file is read once, and those bytes are both hashed and parsed),
    and all files must be covered by one release (`--release ID`, when given, must be that release and must verify).
    The one exception is the synthetic fixtures: when every source file is inside this repository's
    analytics/fixtures/exp1-shapes/ AND listed (path and sha256) in analytics/fixtures/index.json, no release is needed
    and the experiment is marked synthetic (release null). The results server withholds such an experiment all the
    same (it names no release).
  * The results root may not sit inside a git working tree unless the root is gitignored there, or, for synthetic
    sources only, is under this repository's analytics/fixtures/. It may never be inside an `AgenticCapital/experiment1`
    folder.
  * Unknown keys in a source record halt the import with the key and the record named (an allowlist).
Journals are never read.
"""
from __future__ import annotations

import argparse
import contextlib
import datetime
import gzip
import hashlib
import io
import json
import math
import os
import pathlib
import re
import sys
from typing import Optional

from baseagent.checks._json import NonFinite, strict_loads
from ..outdir import OutputDir
from ..record import RUN_SCHEMA, STATUSES, config_id, fixed_time
from ..results import EXPERIMENT_SCHEMA, ResultsError, find_root, load_registry, restricted
from ._gate import REPO, AdapterRefused, Source, check_root, gate_sources, release_path  # noqa: F401 (re-exported)
from ._gate import importer as _gate_importer
from .. import speed as _speed

ADAPTER = "exp1"
MODEL = "exp1-cda"
MANIFEST_SCHEMA = "baseagent-manifest/v1"
DICTIONARY = REPO / "baseagent" / "analytics" / "dictionaries" / "cda-measures.json"

# -- the allowlists (key names as listed on 2026-10-30 under the exposure rule; see analytics/fixtures_gen/exp1_shapes) --
MEASURES = ("eff", "eff_first", "eff_later", "eff_cap", "trades", "zero_trade_share", "traded", "price", "abs_err",
            "signed_err", "dist_interval", "rms_err", "rmsd_band", "alpha_first", "alpha_last", "convergence",
            "extramarginal_share", "realized_loss_share", "loss_magnitude", "inadmissible_share", "exposure_share",
            "buyer_share", "stop_capacity", "stop_quiet", "stop_turn_limit", "ticks", "resid_continuous",
            "resid_feasible", "opportunities", "quotes", "no_quote_share", "take_rate", "take_null", "claim_gap",
            "wealth_below_start", "wealth_min", "wealth_max", "violations", "late_bookings")
PERIOD_FIELDS = ("eff", "eff_cap", "trades", "stop", "ticks", "mean_price", "spread", "resid_feasible",
                 "resid_continuous", "extramarginal", "loss_trades", "quotes", "opportunities")
SUMMARY_KEYS = {"version", "mode", "seeds", "runs_per_cell", "code", "runtime", "tuning", "analysis_frozen",
                "determinism", "violations_total", "cells"}
CELL_KEYS = {"summary", "runs"}
CODE_KEYS = {"driver", "prompts", "config", "sim_modules", "identity", "framework_version", "framework_files",
             "harness_head"}
RUNTIME_KEYS = {"python", "platform"}
DETERMINISM_KEYS = {"sampled_runs", "replay_mismatches", "record_vs_evaluation_mismatches", "rerun_mismatches"}
REGRESSION_KEYS = {"compared", "largest_difference"}
LINE_KEYS = {"world", "arm", "Q", "seed", "grid_step", "code_sha", "trace_sha", "n_events", "violations",
             "violation_detail", "wealth", "measures", "periods"}
LINE_OPTIONAL = {"status", "reason", "reference"}          # mapped when a record has them ("as the data says")
LINE_DROPPED = ("wealth", "violation_detail")
HEX64 = re.compile(r"^[0-9a-f]{64}$")
HEX40 = re.compile(r"^[0-9a-f]{40}$")
CONTROLS_NAME = re.compile(r"^controls(_final)?_(v[A-Za-z0-9]+)\.json$")


# -- small helpers ------------------------------------------------------------------------------------------------
_COLLECT: Optional[list] = None      # set by collecting(): unknown keys are gathered here instead of halting


@contextlib.contextmanager
def collecting():
    """Within it, an unknown key no longer halts: `_keys` appends (where, [keys]) to the yielded list and goes on, so
    one pass finds every unknown key (`defaults sync --dry-run`). Any other refusal still halts. Only for a build into
    a throwaway root: the experiments it writes are incomplete by construction."""
    global _COLLECT
    prev, _COLLECT = _COLLECT, []
    try:
        yield _COLLECT
    finally:
        _COLLECT = prev


def importer_identity() -> Optional[dict]:
    """This module's import, as `source.importer` records it (see `_gate.importer`)."""
    return _gate_importer(__name__, (DICTIONARY,))


def _keys(obj, allowed: set, where: str, required: tuple = (), home: str = "exp1.py") -> dict:
    if not isinstance(obj, dict):
        raise AdapterRefused(f"{where}: expected an object, found {type(obj).__name__}")
    unknown = sorted(set(obj) - set(allowed))
    if unknown and _COLLECT is not None:
        _COLLECT.append((where, unknown))
    elif unknown:
        raise AdapterRefused(f"{where}: unknown key(s) {unknown}. The adapter maps only the keys it knows (an "
                            f"allowlist); extend it in baseagent/analytics/adapters/{home} before importing this record")
    missing = [k for k in required if k not in obj]
    if missing:
        raise AdapterRefused(f"{where}: missing key(s) {missing}")
    return obj


class _Counter:
    def __init__(self) -> None:
        self.nonfinite = 0

    def scalar(self, v, where: str):
        """A scalar value for a record (non-finite floats become null and are counted); anything else halts."""
        if isinstance(v, float) and not math.isfinite(v):
            self.nonfinite += 1
            return None
        if v is None or isinstance(v, (str, int, float, bool)):
            return v
        raise AdapterRefused(f"{where}: expected a scalar, found {type(v).__name__}")

    def clean(self, v):
        """`v` with every non-finite float replaced by null (counted)."""
        if isinstance(v, float) and not math.isfinite(v):
            self.nonfinite += 1
            return None
        if isinstance(v, dict):
            return {k: self.clean(x) for k, x in v.items()}
        if isinstance(v, list):
            return [self.clean(x) for x in v]
        return v


def _utc(ts: float) -> str:
    return datetime.datetime.fromtimestamp(ts, datetime.timezone.utc).isoformat(timespec="seconds").replace(
        "+00:00", "Z")


def _slug(text: str) -> str:
    """Like `results.slug`, but up to 80 characters, so a model name and a phase both fit."""
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:80].strip("-") or "import"


def _now() -> datetime.datetime:
    ft = fixed_time()
    return (datetime.datetime.fromisoformat(ft.replace("Z", "+00:00")) if ft
            else datetime.datetime.now(datetime.timezone.utc))


def _loads(data: bytes, where: str):
    """`strict_loads`, with one departure: a bare NaN/Infinity token (Python's json.dumps writes them) is parsed as a
    float, which the mapping then turns into null and counts (`_Counter`, the manifest's `source.nonfinite_to_null`)."""
    try:
        return strict_loads(data)
    except NonFinite:
        pass
    except ValueError:
        raise AdapterRefused(f"{where} is not JSON") from None
    try:
        return json.loads(data)
    except ValueError:
        raise AdapterRefused(f"{where} is not JSON") from None


def _experiment_dir(root: pathlib.Path, exp_id: str) -> OutputDir:
    exps = root / "experiments"
    if os.path.lexists(exps) and (exps.is_symlink() or not exps.is_dir()):
        raise AdapterRefused(f"{exps} is not a plain folder (a link or a file)")
    target = exps / exp_id
    if os.path.lexists(target):
        raise AdapterRefused(f"the experiment folder {exp_id} exists already; nothing is overwritten")
    if restricted(target):
        raise AdapterRefused("refused: nothing is written inside an AgenticCapital/experiment1 folder")
    return OutputDir(target)


# -- declaration (the measure dictionary when lane L-E's file exists) --------------------------------------------
def _dictionary() -> dict:
    """The measure dictionary keyed by (name, level): eight names (eff, trades, ...) are both a run-level measure and a
    per-period field, with different units and definitions, so the name alone is not a key."""
    try:
        doc = strict_loads(DICTIONARY.read_bytes())
    except (OSError, ValueError):
        return {}
    if not isinstance(doc, dict) or doc.get("schema") != "baseagent-measures/v1":
        return {}
    return {(m["name"], m.get("level")): m for m in doc.get("measures", [])
            if isinstance(m, dict) and isinstance(m.get("name"), str)}


def declaration(augmented: bool, period_only: tuple = ()) -> dict:
    """The 39 measures as model-level reporters (unit and definition from the measure dictionary's RUN-level entry when
    it exists, the name alone otherwise), then any per-period field that is not a measure (its PERIOD-level entry)."""
    d = _dictionary()
    reps = []
    for name in MEASURES + tuple(period_only):
        m = d.get((name, "run" if name in MEASURES else "period"), {})
        rep = {"name": name, "level": "model", "unit": m.get("unit") if isinstance(m.get("unit"), str) else None}
        desc = m.get("definition") if isinstance(m.get("definition"), str) else None
        if name not in MEASURES:
            desc = (desc + " " if desc else "") + "(a per-period field: no run-level value)"
        if desc:
            rep["description"] = desc
        reps.append(rep)
    return {"model": MODEL, "augmented": augmented, "warmup": None, "reporters": reps}


PERIOD_ONLY = tuple(f for f in PERIOD_FIELDS if f not in MEASURES and f != "stop")


# -- shared record parts ------------------------------------------------------------------------------------------
def _cell_key(world, arm, q, grid) -> str:
    return f"{world}|{arm}|" + ("Qnone" if q is None else f"Q{q}") + ("" if grid == 5 else f"|g{grid}")


def _code(raw: dict, where: str) -> dict:
    _keys(raw, CODE_KEYS, where)
    files = {}
    for k in ("driver", "prompts", "config"):
        if raw.get(k) is not None:
            files[k] = raw[k]
    for k in ("sim_modules", "framework_files"):
        sub = raw.get(k) or {}
        if not isinstance(sub, dict):
            raise AdapterRefused(f"{where}.{k}: expected an object of file hashes")
        files.update(sub)
    bad = [k for k, v in files.items() if not isinstance(v, str) or not HEX64.match(v)]
    if bad:
        raise AdapterRefused(f"{where}: not sha256 hashes: {sorted(bad)}")
    head = raw.get("harness_head")
    ident = raw.get("identity")
    return {"package": "exp1-harness", "version": str(raw.get("framework_version") or "unknown"),
            "commit": head if isinstance(head, str) and HEX40.match(head) else None, "ref": None, "dirty": None,
            "identity": ident if isinstance(ident, str) else None, "files": files}


def _run_code(base: dict, identity) -> dict:
    return {"package": base["package"], "version": base["version"], "commit": base["commit"], "ref": None,
            "dirty": None, "identity": identity if isinstance(identity, str) else None}


def _outputs(raw, where: str, c: _Counter) -> dict:
    _keys(raw, set(MEASURES), where)
    return {m: c.scalar(raw.get(m), f"{where}.{m}") for m in MEASURES}


def _manifest(*, decl: dict, steps: int, seeds: set, configs: dict, code: dict, host: dict, counts: dict,
              table: dict, rows: int, release, checks, phase, source: dict) -> dict:
    return {"schema": MANIFEST_SCHEMA, "model": MODEL, "declaration": decl,
            "design": {"steps": steps, "every": 1, "max_wall_s": None, "seeds": sorted(seeds) or [0],
                       "kind": "rows", "levels": ["model"], "params": {}},
            "configs": [{"config_index": i, "config_id": cid, "params": p} for i, (cid, p) in enumerate(configs.items())],
            "code": code, "host": host, "counts": counts, "runs": [],
            "runs_table": {**table, "rows": rows}, "release": release, "checks": checks, "phase": phase,
            "source": source}


def supersedes_key(source: dict) -> tuple:
    """What a re-import must share with an earlier experiment to supersede it: (kind, phase, tier, cohort) of its
    `source` (unique among the experiments one import writes)."""
    return tuple(source.get(k) for k in ("kind", "phase", "tier", "cohort"))


def _experiment(exp_id: str, name: str, *, kind: str, release, source: dict, code: dict, host: dict, design: dict,
                synthetic: bool, question: Optional[str] = None, supersedes: Optional[dict] = None) -> dict:
    """`supersedes`: {supersedes_key: earlier experiment id} (defaults.sync); the matching id, if any, is recorded."""
    return {"schema": EXPERIMENT_SCHEMA, "id": exp_id, "name": name, "question": question,
            "tags": ["imported", "exp1", kind] + (["synthetic"] if synthetic else []),
            "notes": ("SYNTHETIC: invented values in the shape of Experiment 1's files; they describe no result. "
                      if synthetic else "") + f"Imported by python -m baseagent.analytics.adapters.exp1 {kind}.",
            "study": "exp1-synthetic" if synthetic else "exp1",
            "supersedes": (supersedes or {}).get(supersedes_key(source)),
            "started": _now().isoformat(timespec="seconds").replace("+00:00", "Z"),
            "spec": {"target": f"adapter:exp1:{kind}", "model": MODEL}, "design": design, "code": code, "host": host,
            "release": release, "source": source}


class _RunsWriter:
    """runs.jsonl.gz built in memory, one record at a time (gzip with a zero timestamp, so bytes are reproducible)."""

    def __init__(self) -> None:
        self.buf = io.BytesIO()
        self.gz = gzip.GzipFile(fileobj=self.buf, mode="wb", mtime=0, compresslevel=6)
        self.rows = 0
        self.counts = {s: 0 for s in STATUSES}

    def add(self, rec: dict) -> None:
        self.gz.write((json.dumps(rec, allow_nan=False, separators=(",", ":")) + "\n").encode())
        self.rows += 1
        self.counts[rec["status"]] += 1

    def finish(self, out: OutputDir) -> dict:
        self.gz.close()
        return out.write_bytes("runs.jsonl.gz", self.buf.getvalue())

    def __del__(self) -> None:
        # a refused build drops the writer unfinished: close the gzip stream while its buffer is still alive, so the
        # collector doesn't finalize it after the buffer ("I/O operation on closed file")
        with contextlib.suppress(Exception):
            self.gz.close()


def _gunzip_lines(src: Source) -> tuple:
    """(number of non-empty lines, an iterator of (line number, parsed line)): lines are parsed one at a time, so a
    44,000-run record is never held as parsed objects all at once."""
    try:
        text = gzip.decompress(src.data).decode("utf-8")
    except (OSError, EOFError, UnicodeDecodeError):
        raise AdapterRefused(f"{src.rel} is not gzip-compressed UTF-8") from None
    lines = text.splitlines()
    n = sum(1 for x in lines if x.strip())

    def it():
        for i, line in enumerate(lines, 1):
            if line.strip():
                yield i, _loads(line, f"{src.rel} line {i}")
    return n, it()


# -- turn paths (shared by the controls and T51 imports; speed.py) ---------------------------------------------------
def turn_paths_source(path) -> Optional[Source]:
    """The turn-paths file as a gated source (read once), or None when none is given."""
    if path is None:
        return None
    p = pathlib.Path(path)
    return Source(p, p.parent)


def load_turn_paths(src: Optional[Source], kind: str) -> Optional[dict]:
    """The validated turn-paths document of `src` (of the given kind), keyed by run key; None when there is none."""
    if src is None:
        return None
    try:
        doc = _speed.validate(_loads(src.data, src.rel))
    except _speed.PathError as exc:
        raise AdapterRefused(f"{src.rel}: {exc}") from None
    if doc["kind"] != kind:
        raise AdapterRefused(f"{src.rel}: a {doc['kind']} turn-paths file, not a {kind} one")
    return {"doc": doc, "by_key": {r["key"]: r for r in doc["runs"]}, "used": set(), "src": src}


def attach_turn_paths(tp: Optional[dict], key: str, rec: dict, *, trace_sha, effs: list, stops: Optional[list] = None) -> None:
    """Set rec["turn_paths"] from the entry for `key`, after speed.attach's checks; nothing when there is no entry."""
    if tp is None or key not in tp["by_key"]:
        return
    try:
        rec["turn_paths"] = _speed.attach(tp["by_key"][key], trace_sha=trace_sha, effs=effs, turns=tp["doc"]["turns"],
                                          stops=stops)
    except _speed.PathError as exc:
        raise AdapterRefused(f"{tp['src'].rel}: {exc}") from None
    tp["used"].add(key)


def finish_turn_paths(tp: Optional[dict], runs: int) -> Optional[dict]:
    """The manifest's source.turn_paths summary; refuses when an entry named no run of the import."""
    if tp is None:
        return None
    orphans = sorted(set(tp["by_key"]) - tp["used"])
    if orphans:
        raise AdapterRefused(f"{tp['src'].rel}: {len(orphans)} entries name no run of this import (e.g. {orphans[0]!r}); "
                             "the file is not this record's, so nothing was written")
    return turn_paths_summary(tp, len(tp["used"]), runs - len(tp["used"]))


def turn_paths_summary(tp: dict, with_paths: int, without: int) -> dict:
    """The manifest's source.turn_paths entry: the file, its turns, how many runs got a path, and its configuration."""
    return {**tp["src"].entry(), "turns": tp["doc"]["turns"], "runs_with_paths": with_paths,
            "runs_without_paths": without, "config_sha256": tp["doc"]["config_sha256"]}


# -- controls -----------------------------------------------------------------------------------------------------
def _controls_sources(summary_path: pathlib.Path, events: bool) -> tuple:
    m = CONTROLS_NAME.match(summary_path.name)
    if not m:
        raise AdapterRefused(f"{summary_path.name}: expected controls_vN.json or controls_final_vN.json")
    folder = summary_path.parent
    version = m.group(2)
    stem = summary_path.name[:-len(".json")]
    summary = Source(summary_path, folder)
    runs = Source(folder / f"{stem}_runs.jsonl.gz", folder)
    regs = [Source(p, folder) for p in sorted(folder.glob(f"regression_v*_{version}.json"))]
    evdir = folder / f"events{m.group(1) or ''}_{version}"     # events_vN, or events_final_vN beside a final record
    evs = {}
    if events and evdir.is_dir() and not evdir.is_symlink():
        for p in sorted(evdir.glob("*.jsonl.gz")):
            evs[p.name] = Source(p, folder)
    return version, summary, runs, regs, evs


def read_controls(source, *, events: bool = False, turn_paths=None) -> tuple:
    """Read one control record's files once. Returns (sources, build): `build(root, release=None, supersedes=None)`
    gates them, then imports them into a new experiment under `root`, and returns [the experiment's summary]."""
    version, summary, runs, regs, evs = _controls_sources(pathlib.Path(source), events)
    tps = turn_paths_source(turn_paths)
    srcs = [summary, runs, *regs, *evs.values(), *([tps] if tps else [])]

    def build(root, release: Optional[str] = None, supersedes: Optional[dict] = None) -> list:
        rel = gate_sources(srcs, release)
        return [_build_controls(version, summary, runs, regs, evs, check_root(pathlib.Path(root), synthetic=rel is None),
                                rel, supersedes, tps)]
    return srcs, build


def import_controls(source, root, *, release: Optional[str] = None, events: bool = False, turn_paths=None) -> dict:
    """Gate, then import one control record into a new experiment under `root`. Returns the experiment's summary."""
    return read_controls(source, events=events, turn_paths=turn_paths)[1](root, release)[0]


def _build_controls(version, summary: Source, runs: Source, regs: list, evs: dict, root: pathlib.Path,
                    release, supersedes: Optional[dict] = None, tps: Optional[Source] = None) -> dict:
    """Write the experiment (no gate here: `import_controls` gates; this is its second half)."""
    synthetic = release is None          # gate_sources returns no release only when every source is synthetic
    c = _Counter()
    doc = _keys(_loads(summary.data, summary.rel), SUMMARY_KEYS, summary.rel, required=("code", "cells"))
    code = _code(doc["code"], f"{summary.rel}.code")
    tp = load_turn_paths(tps, "controls")
    if tp is not None and tp["doc"]["config_sha256"] != code["files"].get("config"):
        raise AdapterRefused(f"{tps.rel}: made under configuration {tp['doc']['config_sha256'][:16]}…, not the record's "
                             f"{str(code['files'].get('config'))[:16]}…")
    runtime = _keys(doc.get("runtime") or {}, RUNTIME_KEYS, f"{summary.rel}.runtime")
    host = {"id": "exp1-" + hashlib.sha256(json.dumps(runtime, sort_keys=True).encode()).hexdigest()[:12],
            "system": str(runtime.get("platform") or "unknown"), "machine": "unknown",
            "python": runtime.get("python")}
    cells = doc["cells"] if isinstance(doc["cells"], dict) else {}
    for k, v in cells.items():
        _keys(v, CELL_KEYS, f"{summary.rel}.cells[{k!r}]")
    checks = {}
    if doc.get("determinism") is not None:
        checks["determinism"] = c.clean(_keys(doc["determinism"], DETERMINISM_KEYS, f"{summary.rel}.determinism"))
    if regs:
        checks["regression"] = {s.rel: c.clean(_keys(_loads(s.data, s.rel), REGRESSION_KEYS, s.rel)) for s in regs}
    ft = fixed_time()
    started = ft or _utc(runs.mtime)
    stem = "controls_final" if summary.rel.startswith("controls_final") else "controls"
    exp_id = f"{_now().strftime('%Y%m%d-%H%M%S')}-{_slug(('synthetic ' if synthetic else '') + f'exp1 {stem} {version}')}"

    # one pass: each line becomes a record and goes straight into the gzip stream; nothing is written until every line
    # has been mapped, so a halt (an unknown key) leaves no partial experiment behind
    writer = _RunsWriter()
    configs, seeds, steps = {}, set(), None
    found = {}
    total, lines = _gunzip_lines(runs)
    width = max(5, len(str(total)))
    used_events = {}
    for n, (i, line) in enumerate(lines, 1):
        where = f"{runs.rel} line {i}"
        _keys(line, LINE_KEYS | LINE_OPTIONAL, where, required=("world", "arm", "seed", "grid_step", "measures"))
        q, grid = line.get("Q"), line.get("grid_step")
        key = _cell_key(line["world"], line["arm"], q, grid)
        found[key] = found.get(key, 0) + 1
        params = {"cell": key, "world": line["world"], "arm": line["arm"], "Q": q, "grid_step": grid}
        for k, v in params.items():
            c.scalar(v, f"{where}.{k}")
        prows = line.get("periods") or []
        if not isinstance(prows, list):
            raise AdapterRefused(f"{where}.periods: expected a list of period rows")
        if steps is None:
            steps = len(prows)
        cid = config_id(MODEL, params, steps, 1, None)
        configs.setdefault(cid, params)
        seed = line["seed"]
        if not isinstance(seed, int) or isinstance(seed, bool):
            raise AdapterRefused(f"{where}.seed: expected an integer")
        seeds.add(seed)
        rows = []
        for j, p in enumerate(prows):
            _keys(p, set(PERIOD_FIELDS), f"{where}.periods[{j}]")
            rows.append([c.scalar(p.get(f), f"{where}.periods[{j}].{f}") for f in PERIOD_FIELDS])
        status = line.get("status", "completed")
        if status not in STATUSES:
            raise AdapterRefused(f"{where}.status: {status!r} is not one of {list(STATUSES)}")
        reason = line.get("reason")
        run_id = f"r{n:0{width}d}"
        src = {"adapter": ADAPTER, "path": runs.rel, "sha256": runs.sha256, "line": i}
        for k in ("trace_sha", "n_events"):
            if line.get(k) is not None:
                src[k] = c.scalar(line[k], f"{where}.{k}")
        if line.get("violations"):
            src["violations"] = c.clean(line["violations"])
        rec = {"schema": RUN_SCHEMA, "run_id": run_id, "model": MODEL, "port": "python",
               "config_id": cid, "config_index": list(configs).index(cid), "params": params, "seed": seed,
               "steps_requested": steps, "steps_done": len(prows), "every": 1, "max_wall_s": None,
               "status": status, "reason": str(reason) if reason is not None else
               ("" if status == "completed" else "as recorded by the study"),
               "error": None, "started": started, "wall_s": 0.0, "code": _run_code(code, line.get("code_sha")),
               "host": host, "augmented": False, "outputs": _outputs(line["measures"], f"{where}.measures", c),
               "files": {}, "time_unit": "period",
               "periods": {"columns": list(PERIOD_FIELDS), "rows": rows}, "source": src}
        if isinstance(line.get("reference"), dict):
            rec["reference"] = c.clean(line["reference"])
        attach_turn_paths(tp, _speed.control_key(line["world"], line["arm"], q, grid, seed), rec,
                          trace_sha=line.get("trace_sha"), effs=[r[PERIOD_FIELDS.index("eff")] for r in rows],
                          stops=[r[PERIOD_FIELDS.index("ticks")] for r in rows])
        ev_name = f"{line['world']}_{line['arm']}_{'Qnone' if q is None else f'Q{q}'}_g{grid}_{seed}.jsonl.gz"
        ev = evs.get(ev_name)
        if ev is not None:
            rec["files"]["events"] = {**ev.entry(), "path": f"runs/{run_id}/events.jsonl.gz"}
            used_events[run_id] = ev
        writer.add(rec)
    if not writer.rows:
        raise AdapterRefused(f"{runs.rel} has no runs")
    tp_summary = finish_turn_paths(tp, writer.rows)
    # The summary's cell keys are the study's; the run keys are built here (world|arm|Q[|gN], a guessed format). When
    # none matches, the runs-per-cell check would compare nothing with nothing, so the import halts instead.
    declared = {k: v.get("runs") for k, v in cells.items()}
    if declared and not set(declared) & set(found):
        raise AdapterRefused(f"{summary.rel}: none of its {len(declared)} cell keys (e.g. {sorted(declared)[0]!r}) matches a "
                             f"cell key built from the runs (e.g. {sorted(found)[0]!r}, world|arm|Q[|gN]); the cell-key "
                             "format has changed, so nothing was written")
    out = _experiment_dir(root, exp_id)
    for run_id, ev in used_events.items():
        out.write_bytes(f"runs/{run_id}/events.jsonl.gz", ev.data)
    table = writer.finish(out)
    checks["runs_per_cell"] = {k: {"declared": declared.get(k), "found": found.get(k, 0)}
                               for k in sorted(set(declared) | set(found))}
    files = [summary.entry(), runs.entry(), *(s.entry() for s in regs),
             *(ev.entry() for ev in used_events.values()), *([tps.entry()] if tps else [])]
    imp = importer_identity()                 # None when generating fixtures: the key is then left out
    source = {"adapter": ADAPTER, "kind": "controls", "version": doc.get("version", version), "synthetic": synthetic,
              **({"importer": imp} if imp else {}), "files": files, "dropped": list(LINE_DROPPED), "nonfinite_to_null": c.nonfinite,
              "timing": "the source records no start or wall time: started is the runs file's modification time, "
                        "wall_s is 0",
              "summary": c.clean({k: doc.get(k) for k in ("mode", "seeds", "runs_per_cell", "tuning",
                                                            "analysis_frozen", "violations_total")}),
              **({"turn_paths": tp_summary} if tp_summary else {})}
    decl = declaration(False, PERIOD_ONLY)
    man = _manifest(decl=decl, steps=steps or 0, seeds=seeds, configs=configs, code=code, host=host,
                    counts=writer.counts, table=table, rows=writer.rows, release=release, checks=checks, phase=None,
                    source=source)
    exp = _experiment(exp_id, f"{'SYNTHETIC ' if synthetic else ''}Experiment 1 {stem} {source['version']}",
                      kind="controls", release=release, source=source, code=code, host=host,
                      design=man["design"], synthetic=synthetic, supersedes=supersedes)
    out.write_text("experiment.json", json.dumps(exp, indent=1, allow_nan=False))
    out.write_text("manifest.json", json.dumps(man, indent=1, allow_nan=False))
    return {"experiment": f"experiments/{exp_id}", "runs": writer.rows, "counts": writer.counts,
            "supersedes": exp["supersedes"]}


# -- CLI ----------------------------------------------------------------------------------------------------------
def main(argv: Optional[list] = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m baseagent.analytics.adapters.exp1",
                                 description="Import Experiment 1's control records or T51 run results (gated).")
    sub = ap.add_subparsers(dest="kind", required=True)
    for kind, help_ in (("controls", "a controls_vN.json (its runs file beside it)"),
                        ("t51", "a T51 model folder of <cell>_<tier>_<seed>.result.json files")):
        p = sub.add_parser(kind)
        p.add_argument("--source", required=True, help=help_)
        p.add_argument("--root", required=True, help="a registered results root (id, label or path)")
        p.add_argument("--release", help="the release that must cover every source file")
        if kind == "controls":
            p.add_argument("--events", action="store_true", help="also copy each run's events file (needs coverage)")
        p.add_argument("--turn-paths", help="a baseagent-turn-paths/v1 or /v2 file for these runs (needs coverage)")
    a = ap.parse_args(argv)
    try:
        r = find_root(load_registry(), a.root)
        if a.kind == "controls":
            made = [import_controls(a.source, r["path"], release=a.release, events=a.events, turn_paths=a.turn_paths)]
        else:
            from .exp1_t51 import import_t51      # here, not at the top: exp1_t51 imports this module
            made = import_t51(a.source, r["path"], release=a.release, turn_paths=a.turn_paths)
    except (AdapterRefused, ResultsError, OSError) as exc:
        print(f"import refused: {exc}", file=sys.stderr)
        return 1
    print(json.dumps({"root": r["id"], "experiments": made}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
