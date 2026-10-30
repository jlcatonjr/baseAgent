"""Import Experiment 1's control records and T51 run results as baseagent experiments (metaplan P1, P4, P5, P7).

    python -m baseagent.analytics.adapters.exp1 controls --source controls_vN.json --root ROOT_REF
                                                         [--release ID] [--events]
    python -m baseagent.analytics.adapters.exp1 t51 --source T51_MODEL_FOLDER --root ROOT_REF [--release ID]

ROOT_REF is a registered results root (its id, label or path; see `python -m baseagent.analytics.results roots`).

What it makes. Each import writes NEW experiment folders `<root>/experiments/<UTC time>-<slug>/` (create-only), in
`results record`'s layout: `runs.jsonl.gz` (one `baseagent-run/v1` record per line, gzip with a zero timestamp), then
`experiment.json`, then `manifest.json` last (its presence marks the import finished). The manifest's `runs` is empty
and its `runs_table` names the runs file (metaplan C2), which the pages read eagerly.

  * controls: one experiment per control record (`controls_vN.json` with `controls_vN_runs.jsonl.gz` beside it). A
    family is a cell (world|arm|Q[|gN]); a run is one line of the runs file. Its `outputs` are the 39 measures, its
    `periods` the per-period rows inline ({columns, rows}; `time_unit` "period"), its `reference` the line's reference
    values when it has them, its code identity the line's `code_sha` (the manifest's `code` carries the record's
    harness identity and file hashes). The manifest's `checks` carry the record's determinism block and every
    `regression_vX_vN.json` beside it. With `--events`, each run's `events_vN/<world>_<arm>_<Q>_g<grid>_<seed>.jsonl.gz`
    is copied into `runs/<run_id>/events.jsonl.gz` and listed in the run's `files` with its sha256; without it, event
    files are not read at all.
  * t51: one experiment per (phase, tier) in a model's folder of `<cell>_<tier>_<seed>.result.json` files. A family is
    a cell; a run is one result file, with `phase`, `tier` and `cohort`, the 39 measures as outputs, and `llm` (F7) from
    the study's call accounting: attempts, denied_before_provider, provider_or_transport_errors, successes and unknown;
    usable, no_quote and model_calls; cost_usd (the sum over cost_by_source) and cost_source; served_by; unreported.
    The folder's ANALYSIS.json is not read here (lane L-C's adapter imports analyses).

Every run carries `source` {adapter "exp1", path, sha256} naming the file it came from. Fields the run record has no
place for (wealth paths, violation details, sessions, fingerprints, amendments) are left out and listed in the
manifest's `source.dropped`; non-finite numbers become null and are counted in `source.nonfinite_to_null`. The source
records no start or wall time, so a run's `started` is the source file's modification time (the fixture time when
`$BASEAGENT_FIXED_TIME` is set) and its `wall_s` is 0; the manifest's `source.timing` says so.

Gates (enforced here, fail-closed; metaplan P1 and P2):
  * Every source file read must be covered by a verified release: `releases.covers(path, sha256)` must return a
    verdict that is ok, for the exact bytes read (each file is read once, and those bytes are both hashed and parsed),
    and all files must be covered by one release (`--release ID`, when given, must be that release and must verify).
    The one exception is the synthetic fixtures: when every source file is inside this repository's
    analytics/fixtures/exp1-shapes/, no release is needed and the experiment is marked synthetic (release null).
  * The results root may not sit inside a git working tree unless the root is gitignored there, or is under this
    repository's analytics/fixtures/. It may never be inside an `AgenticCapital/experiment1` folder.
  * Unknown keys in a source record halt the import with the key and the record named (an allowlist).
Journals are never read.
"""
from __future__ import annotations

import argparse
import datetime
import gzip
import hashlib
import io
import json
import math
import os
import pathlib
import re
import subprocess
import sys
from typing import Optional

from .. import releases
from ..outdir import OutputDir
from ..record import RUN_SCHEMA, STATUSES, config_id, fixed_time
from ..results import EXPERIMENT_SCHEMA, ResultsError, find_root, load_registry, restricted

ADAPTER = "exp1"
MODEL = "exp1-cda"
MANIFEST_SCHEMA = "baseagent-manifest/v1"
REPO = pathlib.Path(__file__).resolve().parents[3]
FIXTURES = REPO / "analytics" / "fixtures"
SYNTHETIC = FIXTURES / "exp1-shapes"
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
RESULT_KEYS = {"Q", "amendments", "arm", "cell", "code_sha", "cohort", "call_accounting", "cost_by_source",
               "fingerprints", "fixture", "grid_step", "harness_verified", "journal", "journal_sha", "limits",
               "manifest", "measures", "model", "model_calls", "n_events", "no_quote", "opportunities", "periods",
               "phase", "published", "replay", "seed", "served_by", "sessions", "tier", "trace_sha", "unreported",
               "usable", "version", "violation_detail", "violations", "wealth", "world", "writer_sha"}
RESULT_DROPPED = ("amendments", "fingerprints", "journal", "limits", "manifest", "published", "replay", "sessions",
                  "violation_detail", "wealth")
CALL_KEYS = {"attempts", "denied_before_provider", "provider_or_transport_errors", "successes", "unknown"}
UNREPORTED_KEYS = {"identity_missing", "model", "provider", "receipts_with_meta", "successful_receipts"}
COST_KEYS = {"receipts", "usd"}
LLM_MODEL_KEYS = {"slug", "provider", "temperature", "top_p", "max_tokens", "frequency_penalty", "presence_penalty",
                  "seed_policy"}
LIMIT_KEYS = {"fixture", "harness_verified", "max_calls", "trader_budget"}
RESULT_MANIFEST_KEYS = {"Q", "arm", "cell", "grid_step", "model", "periods", "phase", "seed"}
HEX64 = re.compile(r"^[0-9a-f]{64}$")
HEX40 = re.compile(r"^[0-9a-f]{40}$")
CONTROLS_NAME = re.compile(r"^controls(_final)?_(v[A-Za-z0-9]+)\.json$")
RESULT_NAME = re.compile(r"^[A-Za-z0-9_.\-]+\.result\.json$")


class ImportRefused(ValueError):
    """An import the adapter refuses: a gate failed, or a source record has a key or value it does not know."""


# -- small helpers ------------------------------------------------------------------------------------------------
def _keys(obj, allowed: set, where: str, required: tuple = ()) -> dict:
    if not isinstance(obj, dict):
        raise ImportRefused(f"{where}: expected an object, found {type(obj).__name__}")
    unknown = sorted(set(obj) - set(allowed))
    if unknown:
        raise ImportRefused(f"{where}: unknown key(s) {unknown}. The adapter maps only the keys it knows (an "
                            "allowlist); extend it in baseagent/analytics/adapters/exp1.py before importing this record")
    missing = [k for k in required if k not in obj]
    if missing:
        raise ImportRefused(f"{where}: missing key(s) {missing}")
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
        raise ImportRefused(f"{where}: expected a scalar, found {type(v).__name__}")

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


def _inside(p: pathlib.Path, base: pathlib.Path) -> bool:
    try:
        p.relative_to(base)
        return True
    except ValueError:
        return False


def _git_top(p: pathlib.Path) -> Optional[pathlib.Path]:
    for d in (p, *p.parents):
        if os.path.lexists(d / ".git"):
            return d
    return None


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
    try:
        return json.loads(data)
    except ValueError:
        raise ImportRefused(f"{where} is not JSON") from None


class Source:
    """One source file, read ONCE: the bytes that are hashed for the gate are the bytes that are parsed."""

    def __init__(self, path: pathlib.Path, base: pathlib.Path) -> None:
        if path.is_symlink() or not path.is_file():
            raise ImportRefused(f"{path.name}: not a plain file (a link, a folder or missing)")
        self.path = path.resolve()
        self.rel = path.relative_to(base).as_posix() if _inside(path, base) else path.name
        self.data = self.path.read_bytes()
        self.sha256 = hashlib.sha256(self.data).hexdigest()
        self.mtime = self.path.stat().st_mtime

    def entry(self) -> dict:
        return {"path": self.rel, "sha256": self.sha256, "bytes": len(self.data)}


# -- the gates ----------------------------------------------------------------------------------------------------
def release_path(p: pathlib.Path) -> str:
    """The path a release lists for `p`: relative to its git working tree when it is in one, else absolute."""
    top = _git_top(p)
    return p.relative_to(top).as_posix() if top else str(p)


def gate_sources(sources: list, release: Optional[str]) -> Optional[dict]:
    """None when every source file is a synthetic fixture (analytics/fixtures/exp1-shapes/); otherwise the one verified
    release that covers every file's exact bytes, as {id, publication}. Raises ImportRefused on anything else."""
    syn = SYNTHETIC.resolve()
    if sources and all(_inside(s.path, syn) for s in sources):
        if release:
            raise ImportRefused("the synthetic fixtures carry no release; drop --release")
        return None
    if release:
        v = releases.check(release)
        if not getattr(v, "ok", False):
            raise ImportRefused(f"release {release!r} does not verify: {getattr(v, 'reason', 'no verdict')}")
    found = {}
    for s in sources:
        v = releases.covers(release_path(s.path), s.sha256)
        if v is None or not getattr(v, "ok", False):
            raise ImportRefused(f"{s.rel}: no verified release covers this file with sha256 {s.sha256[:16]}… "
                                "(metaplan C4: only released files are imported)")
        rec = v.record if isinstance(getattr(v, "record", None), dict) else {}
        rid = rec.get("id")
        if not isinstance(rid, str) or not rid:
            raise ImportRefused(f"{s.rel}: the covering release has no id")
        if release and rid != release:
            raise ImportRefused(f"{s.rel}: covered by release {rid!r}, not by --release {release!r}")
        found[rid] = rec
    if len(found) != 1:
        raise ImportRefused(f"the source files are covered by {len(found)} different releases {sorted(found)}; "
                            "import them under one release")
    rid, rec = next(iter(found.items()))
    pub = rec.get("publication")
    return {"id": rid, "publication": pub if isinstance(pub, str) else None}


def check_root(root: pathlib.Path) -> pathlib.Path:
    """The results root, resolved, if imports may be written there; else ImportRefused."""
    if root.is_symlink() or not root.is_dir():
        raise ImportRefused(f"the results root is not a plain folder: {root}")
    root = root.resolve()
    if restricted(root):
        raise ImportRefused("refused: nothing is written inside an AgenticCapital/experiment1 folder")
    top = _git_top(root)
    if top is None or _inside(root, FIXTURES.resolve()):
        return root
    try:
        r = subprocess.run(["git", "-C", str(top), "check-ignore", "-q", "--", str(root)],
                           capture_output=True, timeout=30)
        ignored = r.returncode == 0
    except (OSError, subprocess.SubprocessError):
        ignored = False
    if not ignored:
        raise ImportRefused(f"the results root is inside the git working tree {top.name}/ and is not gitignored there; "
                            "imported results must stay out of version control (choose a root outside the repository "
                            "or in a gitignored folder)")
    return root


def _experiment_dir(root: pathlib.Path, exp_id: str) -> OutputDir:
    exps = root / "experiments"
    if os.path.lexists(exps) and (exps.is_symlink() or not exps.is_dir()):
        raise ImportRefused(f"{exps} is not a plain folder (a link or a file)")
    target = exps / exp_id
    if os.path.lexists(target):
        raise ImportRefused(f"the experiment folder {exp_id} exists already; nothing is overwritten")
    if restricted(target):
        raise ImportRefused("refused: nothing is written inside an AgenticCapital/experiment1 folder")
    return OutputDir(target)


# -- declaration (the measure dictionary when lane L-E's file exists) --------------------------------------------
def _dictionary() -> dict:
    try:
        doc = json.loads(DICTIONARY.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(doc, dict) or doc.get("schema") != "baseagent-measures/v1":
        return {}
    return {m["name"]: m for m in doc.get("measures", []) if isinstance(m, dict) and isinstance(m.get("name"), str)}


def declaration(augmented: bool, period_only: tuple = ()) -> dict:
    """The 39 measures as model-level reporters (unit and definition from the measure dictionary when it exists, the
    name alone otherwise), then any per-period field that is not a measure."""
    d = _dictionary()
    reps = []
    for name in MEASURES + tuple(period_only):
        m = d.get(name, {})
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
            raise ImportRefused(f"{where}.{k}: expected an object of file hashes")
        files.update(sub)
    bad = [k for k, v in files.items() if not isinstance(v, str) or not HEX64.match(v)]
    if bad:
        raise ImportRefused(f"{where}: not sha256 hashes: {sorted(bad)}")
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


def _experiment(exp_id: str, name: str, *, kind: str, release, source: dict, code: dict, host: dict, design: dict,
                synthetic: bool, question: Optional[str] = None) -> dict:
    return {"schema": EXPERIMENT_SCHEMA, "id": exp_id, "name": name, "question": question,
            "tags": ["imported", "exp1", kind] + (["synthetic"] if synthetic else []),
            "notes": ("SYNTHETIC: invented values in the shape of Experiment 1's files; they describe no result. "
                      if synthetic else "") + f"Imported by python -m baseagent.analytics.adapters.exp1 {kind}.",
            "study": "exp1-synthetic" if synthetic else "exp1", "supersedes": None,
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


def _gunzip_lines(src: Source) -> tuple:
    """(number of non-empty lines, an iterator of (line number, parsed line)): lines are parsed one at a time, so a
    44,000-run record is never held as parsed objects all at once."""
    try:
        text = gzip.decompress(src.data).decode("utf-8")
    except (OSError, EOFError, UnicodeDecodeError):
        raise ImportRefused(f"{src.rel} is not gzip-compressed UTF-8") from None
    lines = text.splitlines()
    n = sum(1 for x in lines if x.strip())

    def it():
        for i, line in enumerate(lines, 1):
            if line.strip():
                yield i, _loads(line, f"{src.rel} line {i}")
    return n, it()


# -- controls -----------------------------------------------------------------------------------------------------
def _controls_sources(summary_path: pathlib.Path, events: bool) -> tuple:
    m = CONTROLS_NAME.match(summary_path.name)
    if not m:
        raise ImportRefused(f"{summary_path.name}: expected controls_vN.json or controls_final_vN.json")
    folder = summary_path.parent
    version = m.group(2)
    stem = summary_path.name[:-len(".json")]
    summary = Source(summary_path, folder)
    runs = Source(folder / f"{stem}_runs.jsonl.gz", folder)
    regs = [Source(p, folder) for p in sorted(folder.glob(f"regression_v*_{version}.json"))]
    evdir = folder / f"events_{version}"
    evs = {}
    if events and evdir.is_dir() and not evdir.is_symlink():
        for p in sorted(evdir.glob("*.jsonl.gz")):
            evs[p.name] = Source(p, folder)
    return version, summary, runs, regs, evs


def import_controls(source, root, *, release: Optional[str] = None, events: bool = False) -> dict:
    """Gate, then import one control record into a new experiment under `root`. Returns the experiment's summary."""
    root = check_root(pathlib.Path(root))
    version, summary, runs, regs, evs = _controls_sources(pathlib.Path(source), events)
    rel = gate_sources([summary, runs, *regs, *evs.values()], release)
    return _build_controls(version, summary, runs, regs, evs, root, rel)


def _build_controls(version, summary: Source, runs: Source, regs: list, evs: dict, root: pathlib.Path,
                    release) -> dict:
    """Write the experiment (no gate here: `import_controls` gates; this is its second half)."""
    synthetic = release is None and all(_inside(s.path, SYNTHETIC.resolve()) for s in (summary, runs))
    c = _Counter()
    doc = _keys(_loads(summary.data, summary.rel), SUMMARY_KEYS, summary.rel, required=("code", "cells"))
    code = _code(doc["code"], f"{summary.rel}.code")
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
            raise ImportRefused(f"{where}.periods: expected a list of period rows")
        if steps is None:
            steps = len(prows)
        cid = config_id(MODEL, params, steps, 1, None)
        configs.setdefault(cid, params)
        seed = line["seed"]
        if not isinstance(seed, int) or isinstance(seed, bool):
            raise ImportRefused(f"{where}.seed: expected an integer")
        seeds.add(seed)
        rows = []
        for j, p in enumerate(prows):
            _keys(p, set(PERIOD_FIELDS), f"{where}.periods[{j}]")
            rows.append([c.scalar(p.get(f), f"{where}.periods[{j}].{f}") for f in PERIOD_FIELDS])
        status = line.get("status", "completed")
        if status not in STATUSES:
            raise ImportRefused(f"{where}.status: {status!r} is not one of {list(STATUSES)}")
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
        ev_name = f"{line['world']}_{line['arm']}_{'Qnone' if q is None else f'Q{q}'}_g{grid}_{seed}.jsonl.gz"
        ev = evs.get(ev_name)
        if ev is not None:
            rec["files"]["events"] = {**ev.entry(), "path": f"runs/{run_id}/events.jsonl.gz"}
            used_events[run_id] = ev
        writer.add(rec)
    if not writer.rows:
        raise ImportRefused(f"{runs.rel} has no runs")
    out = _experiment_dir(root, exp_id)
    for run_id, ev in used_events.items():
        out.write_bytes(f"runs/{run_id}/events.jsonl.gz", ev.data)
    table = writer.finish(out)
    declared = {k: v.get("runs") for k, v in cells.items()}
    checks["runs_per_cell"] = {k: {"declared": declared.get(k), "found": found.get(k, 0)}
                               for k in sorted(set(declared) | set(found))}
    files = [summary.entry(), runs.entry(), *(s.entry() for s in regs),
             *(ev.entry() for ev in used_events.values())]
    source = {"adapter": ADAPTER, "kind": "controls", "version": doc.get("version", version), "synthetic": synthetic,
              "files": files, "dropped": list(LINE_DROPPED), "nonfinite_to_null": c.nonfinite,
              "timing": "the source records no start or wall time: started is the runs file's modification time, "
                        "wall_s is 0",
              "summary": c.clean({k: doc.get(k) for k in ("mode", "seeds", "runs_per_cell", "tuning",
                                                            "analysis_frozen", "violations_total")})}
    decl = declaration(False, PERIOD_ONLY)
    man = _manifest(decl=decl, steps=steps or 0, seeds=seeds, configs=configs, code=code, host=host,
                    counts=writer.counts, table=table, rows=writer.rows, release=release, checks=checks, phase=None,
                    source=source)
    exp = _experiment(exp_id, f"{'SYNTHETIC ' if synthetic else ''}Experiment 1 {stem} {source['version']}",
                      kind="controls", release=release, source=source, code=code, host=host,
                      design=man["design"], synthetic=synthetic)
    out.write_text("experiment.json", json.dumps(exp, indent=1, allow_nan=False))
    out.write_text("manifest.json", json.dumps(man, indent=1, allow_nan=False))
    return {"experiment": f"experiments/{exp_id}", "runs": writer.rows, "counts": writer.counts}


# -- T51 ----------------------------------------------------------------------------------------------------------
def _t51_sources(folder: pathlib.Path) -> list:
    if folder.is_symlink() or not folder.is_dir():
        raise ImportRefused(f"{folder.name}: not a plain folder")
    files = sorted(p for p in folder.iterdir() if RESULT_NAME.match(p.name))
    if not files:
        raise ImportRefused(f"{folder.name}: no <cell>_<tier>_<seed>.result.json files")
    return [Source(p, folder.parent) for p in files]


def import_t51(source, root, *, release: Optional[str] = None) -> list:
    """Gate, then import a T51 model folder as one experiment per (phase, tier). Returns the experiments' summaries."""
    root = check_root(pathlib.Path(root))
    srcs = _t51_sources(pathlib.Path(source))
    rel = gate_sources(srcs, release)
    return _build_t51(srcs, root, rel)


def _llm(r: dict, where: str, c: _Counter) -> dict:
    calls = _keys(r.get("call_accounting") or {}, CALL_KEYS, f"{where}.call_accounting")
    unrep = _keys(r.get("unreported") or {}, UNREPORTED_KEYS, f"{where}.unreported")
    costs = r.get("cost_by_source") or {}
    if not isinstance(costs, dict):
        raise ImportRefused(f"{where}.cost_by_source: expected an object")
    usd = []
    for k, v in costs.items():
        _keys(v, COST_KEYS, f"{where}.cost_by_source[{k!r}]")
        x = c.scalar(v.get("usd"), f"{where}.cost_by_source[{k!r}].usd")
        if isinstance(x, (int, float)) and not isinstance(x, bool):
            usd.append(x)
    served = r.get("served_by") or []
    if not isinstance(served, list) or not all(isinstance(s, list) and all(isinstance(x, str) for x in s) for s in served):
        raise ImportRefused(f"{where}.served_by: expected a list of lists of names")

    def count(v, k):
        v = c.scalar(v, f"{where}.{k}")
        if v is None or (isinstance(v, int) and not isinstance(v, bool) and v >= 0):
            return v
        raise ImportRefused(f"{where}.{k}: expected a count (a non-negative integer or null)")
    out = {k: count(calls.get(k), f"call_accounting.{k}") for k in sorted(CALL_KEYS)}
    out.update({k: count(r.get(k), k) for k in ("usable", "no_quote", "model_calls")})
    out.update(cost_usd=round(sum(usd), 10) if usd else None, cost_source="+".join(sorted(costs)) or None,
               served_by=served, unreported=c.clean(dict(unrep)))
    return out


def _build_t51(srcs: list, root: pathlib.Path, release) -> list:
    """Write one experiment per (phase, tier) (no gate here: `import_t51` gates; this is its second half)."""
    synthetic = release is None and all(_inside(s.path, SYNTHETIC.resolve()) for s in srcs)
    c = _Counter()
    groups = {}
    for s in srcs:
        r = _keys(_loads(s.data, s.rel), RESULT_KEYS, s.rel, required=("cell", "seed", "measures"))
        for k, allowed in (("limits", LIMIT_KEYS), ("manifest", RESULT_MANIFEST_KEYS), ("model", LLM_MODEL_KEYS)):
            if r.get(k) is not None:
                _keys(r[k], allowed, f"{s.rel}.{k}")
        if isinstance((r.get("manifest") or {}).get("model"), dict):
            _keys(r["manifest"]["model"], LLM_MODEL_KEYS, f"{s.rel}.manifest.model")
        phase = r.get("phase") if isinstance(r.get("phase"), str) else None
        tier = r.get("tier") if isinstance(r.get("tier"), str) else None
        groups.setdefault((phase, tier), []).append((s, r))
    made = []
    for (phase, tier), items in sorted(groups.items(), key=lambda kv: (str(kv[0][0]), str(kv[0][1]))):
        made.append(_t51_experiment(phase, tier, items, root, release, synthetic, c))
    return made


def _t51_experiment(phase, tier, items, root, release, synthetic, c: _Counter) -> dict:
    first = items[0][1]
    llm_model = first.get("model") or {}
    slug_model = str(llm_model.get("slug") or "unknown-model")
    ident = {r.get("code_sha") for _, r in items}
    code = {"package": "exp1-harness", "version": str(first.get("version") or "unknown"), "commit": None,
            "ref": None, "dirty": None, "identity": next(iter(ident)) if len(ident) == 1 else None}
    host = {"id": "unknown", "system": "unknown", "machine": "unknown"}
    label = phase if phase == tier or tier is None else f"{phase}-{tier}"
    exp_id = f"{_now().strftime('%Y%m%d-%H%M%S')}-{_slug(('synthetic ' if synthetic else '') + f'exp1 t51 {slug_model} {label}')}"
    writer = _RunsWriter()
    configs, seeds, steps = {}, set(), None
    ft = fixed_time()
    for s, r in sorted(items, key=lambda x: x[0].rel):
        where = s.rel
        q, grid = r.get("Q"), r.get("grid_step")
        params = {"cell": str(r["cell"]), "world": r.get("world"), "arm": r.get("arm"), "Q": q, "grid_step": grid,
                  "llm_model": slug_model}
        for k, v in params.items():
            c.scalar(v, f"{where}.{k}")
        n_periods = r.get("periods") if isinstance(r.get("periods"), int) else 0
        if steps is None:
            steps = n_periods
        cid = config_id(MODEL, params, steps, 1, None)
        configs.setdefault(cid, params)
        if not isinstance(r["seed"], int) or isinstance(r["seed"], bool):
            raise ImportRefused(f"{where}.seed: expected an integer")
        seeds.add(r["seed"])
        cohort = r.get("cohort")
        src = {"adapter": ADAPTER, "path": s.rel, "sha256": s.sha256, "model": c.clean(llm_model)}
        for k in ("trace_sha", "journal_sha", "writer_sha", "n_events", "opportunities", "fixture", "harness_verified",
                  "violations"):
            if r.get(k) is not None:
                src[k] = c.scalar(r[k], f"{where}.{k}")
        run_id = s.path.name[:-len(".result.json")]
        if not re.match(r"^[A-Za-z0-9_.\-]+$", run_id):
            raise ImportRefused(f"{where}: the file name is not a usable run id")
        rec = {"schema": RUN_SCHEMA, "run_id": run_id, "model": MODEL, "port": "python", "config_id": cid,
               "config_index": list(configs).index(cid), "params": params, "seed": r["seed"],
               "steps_requested": steps, "steps_done": n_periods, "every": 1, "max_wall_s": None,
               "status": "completed", "reason": "", "error": None, "started": ft or _utc(s.mtime), "wall_s": 0.0,
               "code": _run_code(code, r.get("code_sha")), "host": host, "augmented": True,
               "outputs": _outputs(r["measures"], f"{where}.measures", c), "files": {},
               "phase": phase, "tier": tier,
               "cohort": cohort if isinstance(cohort, int) and not isinstance(cohort, bool) else None,
               "time_unit": "period", "periods": None, "llm": _llm(r, where, c), "source": src}
        writer.add(rec)
    out = _experiment_dir(root, exp_id)
    table = writer.finish(out)
    source = {"adapter": ADAPTER, "kind": "t51", "model": c.clean(llm_model), "phase": phase, "tier": tier,
              "synthetic": synthetic, "files": [s.entry() for s, _ in sorted(items, key=lambda x: x[0].rel)],
              "dropped": list(RESULT_DROPPED), "nonfinite_to_null": c.nonfinite,
              "timing": "the source records no start or wall time: started is each result file's modification time, "
                        "wall_s is 0"}
    man = _manifest(decl=declaration(True), steps=steps or 0, seeds=seeds, configs=configs, code=code, host=host,
                    counts=writer.counts, table=table, rows=writer.rows, release=release, checks=None, phase=phase,
                    source=source)
    exp = _experiment(exp_id, f"{'SYNTHETIC ' if synthetic else ''}Experiment 1 T51 {slug_model} {label}",
                      kind="t51", release=release, source=source, code=code, host=host, design=man["design"],
                      synthetic=synthetic)
    out.write_text("experiment.json", json.dumps(exp, indent=1, allow_nan=False))
    out.write_text("manifest.json", json.dumps(man, indent=1, allow_nan=False))
    return {"experiment": f"experiments/{exp_id}", "runs": writer.rows, "counts": writer.counts, "phase": phase,
            "tier": tier}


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
    a = ap.parse_args(argv)
    try:
        r = find_root(load_registry(), a.root)
        if a.kind == "controls":
            made = [import_controls(a.source, r["path"], release=a.release, events=a.events)]
        else:
            made = import_t51(a.source, r["path"], release=a.release)
    except (ImportRefused, ResultsError, OSError) as exc:
        print(f"import refused: {exc}", file=sys.stderr)
        return 1
    print(json.dumps({"root": r["id"], "experiments": made}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
