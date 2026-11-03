"""The run record (F2), `baseagent-run/v1`: one record per run, for every run, including the ones that failed.

A record says what produced a run's outputs (E-PAR-04) and keeps failed and cut-short runs in the record instead of
dropping them (E-OUT-08): the model and its declaration, the port, the code identity, the parameters and seed, the
host, the status and its reason, the final outputs and the files written, each with its sha256.

Status: "completed" (the requested steps ran and the model declares no stop condition, or its stop condition held), "censored" (a step or time
limit cut the run short) or "failed" (the model, or the declaration's facets and reporters, raised; the exception's
type and first line are kept, and the reason says which side failed). A time limit depends on the host, so a run
censored by time on one machine may complete on another; the reason says so. The limit is checked between steps, so a
step that never returns is not cut off.

Code identity is read from the checkout's `.git` directory without starting a process (the runners hold no process
authority in v1). Whether the working tree has uncommitted changes cannot be known that way, so `dirty` is recorded
as null ("unknown"), never as false.

Code files (P7, metaplan C1). A spec may list the files that make up its model (`code_files`, repository-relative
paths, e.g. the model module and its spec). Each is hashed into `code.files` {path: sha256}, and `code.identity` is the
sha256 of that map as canonical JSON (keys sorted, no spaces), so two runs with the same identity ran the same bytes of
those files, whatever the commit says and whether or not the tree was dirty. Only the listed files are covered: an
unlisted import can still differ. With no list, neither field is written and the record is as before. A listed path
must be plain names inside the checkout, reached through no symbolic link, and a regular file; anything else is
refused (ValueError), never skipped. The hashes do not depend on the time or the host, so they are kept under
`BASEAGENT_FIXED_TIME`.
"""
from __future__ import annotations

import datetime
import hashlib
import json
import os
import pathlib
import platform
import re
import time
import traceback
from typing import Callable, Optional

from baseagent._version import __version__

from .collect import Collector
from .declare import SCALAR_TYPES, Declaration, DeclarationError
from .outdir import OutputDir

RUN_SCHEMA = "baseagent-run/v1"
STATUSES = ("completed", "censored", "failed")
_REPO = pathlib.Path(__file__).resolve().parents[2]


def _git_dir(repo: pathlib.Path) -> Optional[pathlib.Path]:
    g = repo / ".git"
    if g.is_dir():
        return g
    if g.is_file():                                   # a worktree: "gitdir: <path>"
        line = g.read_text(encoding="utf-8").strip()
        if line.startswith("gitdir:"):
            p = pathlib.Path(line.split(":", 1)[1].strip())
            return p if p.is_absolute() else (repo / p).resolve()
    return None


def _common_dir(gd: pathlib.Path) -> pathlib.Path:
    c = gd / "commondir"
    if c.is_file():
        p = pathlib.Path(c.read_text(encoding="utf-8").strip())
        return p if p.is_absolute() else (gd / p).resolve()
    return gd


def fixed_time() -> Optional[str]:
    """`$BASEAGENT_FIXED_TIME` (an ISO UTC time such as 2026-10-30T00:00:00Z), set only when generating fixtures. With it
    set, records carry that time, zero wall time, no commit and a fixed host, so fixtures regenerate byte-identically on
    any branch and machine. Never set it for real runs."""
    return os.environ.get("BASEAGENT_FIXED_TIME") or None


# plain names joined by "/": no empty part and no part starting with "." (so no "..", and no hidden name)
_PLAIN_REL = re.compile(r"^[A-Za-z0-9_\-][A-Za-z0-9_.\-]*(?:/[A-Za-z0-9_\-][A-Za-z0-9_.\-]*)*$")


def hash_code_files(files, repo: pathlib.Path = _REPO) -> dict:
    """{path: sha256} for each listed repository-relative file, sorted by path. Refuses (ValueError) a path that is
    not plain names, passes through a symbolic link, or is not a regular file in `repo`."""
    if isinstance(files, (str, bytes)):
        raise ValueError("code_files is a list of paths, not one string")
    out = {}
    for rel in files:
        if not isinstance(rel, str) or not _PLAIN_REL.match(rel):
            raise ValueError(f"code file {rel!r}: a repository-relative path of plain names")
        p = pathlib.Path(repo)
        for name in rel.split("/"):
            p = p / name
            if p.is_symlink():
                raise ValueError(f"code file {rel!r}: passes through a symbolic link")
        if not p.is_file():
            raise ValueError(f"code file {rel!r}: not a regular file in the checkout")
        out[rel] = hashlib.sha256(p.read_bytes()).hexdigest()
    return dict(sorted(out.items()))


def files_identity(files: dict) -> str:
    """sha256 of the {path: sha256} map as canonical JSON (keys sorted, no spaces)."""
    return hashlib.sha256(json.dumps(files, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def code_identity(repo: pathlib.Path = _REPO, files=()) -> dict:
    """{"package": "baseagent", "version": ..., "commit": sha | None, "ref": name | None, "dirty": None}, plus
    "files" and "identity" when `files` lists code files (see the module's docstring)."""
    out = {"package": "baseagent", "version": __version__, "commit": None, "ref": None, "dirty": None}
    if files:
        out["files"] = hash_code_files(files, repo)
        out["identity"] = files_identity(out["files"])
    if fixed_time():
        return out
    try:
        gd = _git_dir(repo)
        if gd is None:
            return out
        head = (gd / "HEAD").read_text(encoding="utf-8").strip()
        if not head.startswith("ref:"):
            out["commit"] = head if len(head) == 40 else None
            return out
        ref = head.split(":", 1)[1].strip()
        out["ref"] = ref
        common = _common_dir(gd)
        for base in (gd, common):
            f = base / ref
            if f.is_file():
                out["commit"] = f.read_text(encoding="utf-8").strip()
                return out
        packed = common / "packed-refs"
        if packed.is_file():
            for line in packed.read_text(encoding="utf-8").splitlines():
                if line.endswith(" " + ref):
                    out["commit"] = line.split(" ", 1)[0]
                    return out
    except OSError:
        pass
    return out


def host_identity() -> dict:
    """The host, coarsely, so that compute times are compared only within one kind of host (B4). The machine's name
    is never recorded or hashed (a hash of a guessable name can be reversed; @security, 2026-10-30): `id` is a short
    hash of the hardware and platform fields, so two machines of the same kind share it."""
    if fixed_time():
        return {"system": "fixture", "machine": "fixture", "processor": None, "cpu_count": None, "python": "fixture",
                "implementation": "fixture", "id": "fixture"}
    fields = {"system": platform.system(), "machine": platform.machine(), "processor": platform.processor() or None,
              "cpu_count": os.cpu_count(), "python": platform.python_version(),
              "implementation": platform.python_implementation()}
    fp = json.dumps([fields["system"], fields["machine"], fields["processor"], fields["cpu_count"],
                     platform.release()])
    fields["id"] = hashlib.sha256(fp.encode()).hexdigest()[:12]
    return fields


def check_params(params: dict) -> dict:
    if not isinstance(params, dict):
        raise TypeError("params must be a dict")
    for k, v in params.items():
        if not isinstance(k, str) or not isinstance(v, SCALAR_TYPES):
            raise TypeError(f"param {k!r}: parameters are str-keyed scalars")
    return dict(params)


def config_id(model: str, params: dict, steps: int, every: int, max_wall_s: Optional[float] = None) -> str:
    """The configuration a run belongs to: model, parameters, steps, sampling interval and time limit, i.e. everything
    but the seed. Runs that share it WITHIN ONE MANIFEST are replications (one manifest has one code identity); across
    manifests, compare the code commit too. It does not cover the declaration's code or the factory's defaults."""
    doc = json.dumps({"model": model, "params": params, "steps": steps, "every": every, "max_wall_s": max_wall_s},
                     sort_keys=True,
                     separators=(",", ":"))
    return hashlib.sha256(doc.encode()).hexdigest()[:16]


def _utc(ts: float) -> str:
    return datetime.datetime.fromtimestamp(ts, datetime.timezone.utc).isoformat(timespec="seconds").replace(
        "+00:00", "Z")


_PATH = re.compile(r"(?:[A-Za-z]:)?(?:[\\/][^\s'\"\\/:]+)+[\\/]?")


def _first_line(exc: BaseException) -> str:
    """The message's first line, at most 300 characters, with every absolute path reduced to `.../<basename>`, so a
    record never carries a user name or a directory layout (@security, 2026-10-30)."""
    msg = str(exc).strip().splitlines()
    line = msg[0] if msg else ""
    line = _PATH.sub(lambda m: ".../" + re.split(r"[\\/]", m.group(0).rstrip("/\\"))[-1], line)
    return line[:300]


def run_one(factory: Callable, declaration: Declaration, *, params: dict, seed: int, steps: int, every: int = 1,
            max_wall_s: Optional[float] = None, levels=("model", "agent"), run_id: str = "run", out: Optional[OutputDir] = None,
            prefix: str = "", code: Optional[dict] = None, host: Optional[dict] = None, code_files=()) -> dict:
    """Build the model with `factory(params, seed)`, drive it, and return its `baseagent-run/v1` record.

    `code_files` lists the repository-relative files whose hashes go into `code.files` and `code.identity`; it is used
    only when `code` is not given (a batch computes the code identity once and passes it as `code`).

    With `out`, the tables (JSON and CSV), the trace (when declared) and `run.json` are written there and listed in
    `files` with their paths prefixed by `prefix` (the run directory's path relative to the manifest). Any exception
    from the factory or the model is caught and recorded as a failed run; the samples taken before it are kept."""
    params = check_params(params)
    if code is not None and code_files:
        raise ValueError("pass code (already computed) or code_files, not both")
    if code is None:
        code = code_identity(files=code_files)
    if not isinstance(seed, int) or isinstance(seed, bool):
        raise TypeError("seed must be an int")
    started = time.time()
    t0 = time.perf_counter()
    collector = Collector(declaration, every=every, levels=levels)
    status, reason, steps_done, error = "failed", "", 0, None
    model = None
    try:
        model = factory(dict(params), seed)
        outcome = collector.drive(model, steps, max_wall_s=max_wall_s)
        status, reason, steps_done = outcome["status"], outcome["reason"], outcome["steps_done"]
    except Exception as exc:                          # noqa: BLE001 - every model failure becomes a failed record
        frame = traceback.extract_tb(exc.__traceback__)[-1] if exc.__traceback__ else None
        error = {"type": type(exc).__name__, "message": _first_line(exc),
                 "where": f"{pathlib.Path(frame.filename).name}:{frame.lineno}" if frame else None}
        where = " while building the model" if model is None else f" at t={int(getattr(model, 'ticks', 0))}"
        if isinstance(exc, DeclarationError):           # the analysis side failed, not the model
            reason = f"declaration error (a facet or reporter, not the model){where}"
        else:
            reason = f"{type(exc).__name__} raised{where}"
        steps_done = int(getattr(model, "ticks", 0)) if model is not None else 0
    wall = time.perf_counter() - t0
    rec = {
        "schema": RUN_SCHEMA, "run_id": run_id, "model": declaration.model, "port": "python",
        "config_id": config_id(declaration.model, params, steps, every, max_wall_s), "params": params, "seed": seed,
        "steps_requested": steps, "steps_done": steps_done, "every": every, "max_wall_s": max_wall_s,
        "status": status, "reason": reason, "error": error,
        "started": fixed_time() or _utc(started), "wall_s": 0.0 if fixed_time() else round(wall, 6),
        "code": code, "host": host if host is not None else host_identity(),
        "augmented": bool(declaration.augmented), "outputs": collector.last(), "files": {},
        "time_unit": declaration.time_unit,
    }
    if declaration.run_meta is not None and model is not None and status != "failed":
        meta = declaration.run_meta(model)
        ref = meta.get("reference") if isinstance(meta, dict) else None
        if isinstance(ref, dict):
            rec["reference"] = {k: v for k, v in ref.items() if isinstance(k, str)}
    if out is not None:
        for level, table in collector.tables.items():
            for ext, text in (("json", table.to_json()), ("csv", table.to_csv())):
                f = out.write_text(f"{level}.table.{ext}", text)
                rec["files"][f"{level}_table_{ext}"] = {**f, "path": prefix + f["path"]}
        if collector.trace is not None:               # a failed run keeps the frames recorded before it failed
            f = out.write_text("trace.json", collector.trace.to_json())
            rec["files"]["trace"] = {**f, "path": prefix + f["path"]}
        out.write_text("run.json", json.dumps(rec, indent=1, allow_nan=False))
    return rec
