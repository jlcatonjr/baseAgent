"""Results roots, experiment tracking and the read-only results server (EXPERIMENTAL; see `STABILITY.md`).

    python -m baseagent.analytics.results roots list
    python -m baseagent.analytics.results roots add PATH [--label TEXT]
    python -m baseagent.analytics.results roots remove ID
    python -m baseagent.analytics.results roots select ID
    python -m baseagent.analytics.results record --root ID|PATH --name TEXT --spec module:NAME --design design.json
                                                 [--question TEXT] [--tag T ...] [--notes TEXT] [--rows-csv rows.csv]
                                                 [--study NAME] [--supersedes EXPERIMENT_ID]
    python -m baseagent.analytics.results list [--root ID]
    python -m baseagent.analytics.results serve [--port N]

How results are organised:

  * An EXECUTION is one run (`baseagent-run/v1`). A FAMILY is the runs of one configuration (one `config_id`) within
    one experiment. An EXPERIMENT is one batch (`baseagent-manifest/v1`) and, when it was recorded through `record`,
    an `experiment.json` (`baseagent-experiment/v1`: name, question, tags, notes, what was run and when).
  * A RESULTS ROOT is any folder holding experiments. `record` lays them out as
        <root>/experiments/<YYYYMMDD-HHMMSS>-<slug>/experiment.json   (written first)
                                                     manifest.json     (written last: its presence means finished)
                                                     runs/<run_id>/...
    Discovery also finds any folder with a `manifest.json` up to four levels down, so batch folders made with
    `python -m baseagent.analytics.batch` count as experiments without moving them.
  * The REGISTRY lists the known roots and the selected one: `~/.baseagent/results-roots.json`, or the file named by
    `$BASEAGENT_RESULTS_REGISTRY`. Only the `roots` commands change it; nothing else writes outside a root.

Authority. `record` writes only inside its root: `experiments/` and a new experiment folder in it (`OutputDir`,
create-only). No folder inside an `AgenticCapital/experiment1` folder may be registered, recorded into, listed or
served (Experiment 1's exposure rule; a path-name guard, see `restricted`). `serve` binds
127.0.0.1 only, answers GET only, checks the Host header (against DNS rebinding), reads the registry on each request,
and serves only: the files of `analytics/` (pages, scripts, styles, fixtures), and an experiment's own `.json`, `.csv`
and `.jsonl.gz` files (its `manifest.json`, `experiment.json`, `runs.jsonl.gz` and what is under its `runs/`) in a
registered root, reached without passing through a symbolic link or a hidden name, opened without following links, and
at most 256 MB. An experiment imported from Experiment 1 (`source.adapter` "exp1") is withheld unless the release it
names verifies, re-checked on every request: its files are refused, and `/api/experiments` lists it with its name,
folder and the reason only, no counts, checks, phase, configurations, seeds or model (so a synthetic import, which
names no release, is withheld too). It refuses cross-site requests. It writes nothing and starts no process. It is not per-user: any
local process or user on this machine can reach 127.0.0.1, so serve only on a machine whose users may read your
results.
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import http.server
import json
import os
import pathlib
import re
import stat
import sys
import tempfile
import time
import urllib.parse
from typing import Optional

from .outdir import OutputDir
from .record import code_identity, host_identity

REGISTRY_SCHEMA = "baseagent-results-roots/v1"
EXPERIMENT_SCHEMA = "baseagent-experiment/v1"
MAX_DEPTH = 4
SERVED_EXT = (".json", ".csv", ".jsonl.gz")
OWN_FILES = ("manifest.json", "experiment.json", "runs.jsonl.gz")   # plus everything under runs/
APP_DIR = pathlib.Path(__file__).resolve().parents[2] / "analytics"


class ResultsError(ValueError):
    """A request the results tools refuse (an unknown root, a bad path, a malformed registry)."""


# Experiment 1's data is exposure-restricted until John and Kevin release it (the exposure rule, .claude/CLAUDE.md):
# no folder inside an `AgenticCapital/experiment1` folder may be registered, recorded into, discovered or served. This
# guard is by path name only; data copied elsewhere is still bound by the rule, which the tools cannot see.
RESTRICTED = (("AgenticCapital", "experiment1"),)


def restricted(path) -> bool:
    parts = pathlib.Path(path).resolve().parts
    return any(parts[i:i + len(seq)] == seq for seq in RESTRICTED for i in range(len(parts) - len(seq) + 1))


# -- the registry of roots ------------------------------------------------------------------------------------------
def registry_path() -> pathlib.Path:
    env = os.environ.get("BASEAGENT_RESULTS_REGISTRY")
    return pathlib.Path(env) if env else pathlib.Path.home() / ".baseagent" / "results-roots.json"


def root_id(path: str) -> str:
    return hashlib.sha256(str(pathlib.Path(path).resolve()).encode()).hexdigest()[:12]


def load_registry(path: Optional[pathlib.Path] = None) -> dict:
    p = path or registry_path()
    if not p.exists():
        return {"schema": REGISTRY_SCHEMA, "roots": [], "selected": None}
    try:
        reg = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise ResultsError(f"the registry {p} is not readable JSON") from None
    if not isinstance(reg, dict) or reg.get("schema") != REGISTRY_SCHEMA or not isinstance(reg.get("roots"), list):
        raise ResultsError(f"the registry {p} is not a {REGISTRY_SCHEMA} file")
    return reg


def save_registry(reg: dict, path: Optional[pathlib.Path] = None) -> None:
    """Write the registry atomically (a temporary file in the same folder, then a rename)."""
    p = path or registry_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=p.parent, prefix=".results-roots.", suffix=".tmp")
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        json.dump(reg, fh, indent=1)
        fh.write("\n")
    os.replace(tmp, p)


def find_root(reg: dict, ref: str) -> dict:
    """A registered root by id, by label, or by path."""
    for r in reg["roots"]:
        if ref in (r["id"], r.get("label")) or (os.path.isabs(ref) and root_id(ref) == r["id"]):
            return r
    raise ResultsError(f"no registered results root {ref!r} (see `roots list`)")


def add_root(path: str, label: Optional[str] = None) -> dict:
    p = pathlib.Path(path).expanduser().resolve()
    if not p.is_dir():
        raise ResultsError(f"not a folder: {p}")
    if restricted(p):
        raise ResultsError("refused: Experiment 1's data is exposure-restricted and may not be registered")
    reg = load_registry()
    rid = root_id(str(p))
    if any(r["id"] == rid for r in reg["roots"]):
        raise ResultsError(f"already registered as {rid}")
    if label and any(r.get("label") == label for r in reg["roots"]):
        raise ResultsError(f"the label {label!r} is taken")
    entry = {"id": rid, "path": str(p), "label": label or p.name,
             "added": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")}
    reg["roots"].append(entry)
    if reg.get("selected") is None:
        reg["selected"] = rid
    save_registry(reg)
    return entry


def remove_root(ref: str) -> dict:
    """Forget a root. Its files are left untouched."""
    reg = load_registry()
    r = find_root(reg, ref)
    reg["roots"] = [x for x in reg["roots"] if x["id"] != r["id"]]
    if reg.get("selected") == r["id"]:
        reg["selected"] = reg["roots"][0]["id"] if reg["roots"] else None
    save_registry(reg)
    return r


def select_root(ref: str) -> dict:
    reg = load_registry()
    r = find_root(reg, ref)
    reg["selected"] = r["id"]
    save_registry(reg)
    return r


# -- discovery ------------------------------------------------------------------------------------------------------
def _is_plain_dir(p: pathlib.Path) -> bool:
    try:
        return stat.S_ISDIR(os.lstat(p).st_mode)
    except OSError:
        return False


def _read_json(p: pathlib.Path):
    try:
        if not stat.S_ISREG(os.lstat(p).st_mode):
            return None
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def discover(root: str) -> list:
    """Every experiment folder under `root` (a folder with `manifest.json` or `experiment.json`), at most MAX_DEPTH
    levels down, never following a symbolic link and never descending into an experiment. Sorted newest first."""
    base = pathlib.Path(root)
    found = []

    def walk(d: pathlib.Path, depth: int) -> None:
        if restricted(d):                                   # never list or serve Experiment 1's data
            return
        if (d / "manifest.json").exists() or (d / "experiment.json").exists():
            found.append(summarise(base, d))
            return
        if depth >= MAX_DEPTH:
            return
        try:
            kids = sorted(os.scandir(d), key=lambda e: e.name)
        except OSError:
            return
        for e in kids:
            if e.is_dir(follow_symlinks=False) and not e.name.startswith("."):
                walk(pathlib.Path(e.path), depth + 1)

    if _is_plain_dir(base):
        walk(base, 0)
    return sorted(found, key=lambda x: (x.get("started") or "", x["rel"]), reverse=True)


def summarise(base: pathlib.Path, d: pathlib.Path) -> dict:
    rel = d.relative_to(base).as_posix() or "."
    exp = _read_json(d / "experiment.json") or {}
    man = _read_json(d / "manifest.json")
    s = {"rel": rel, "id": exp.get("id") or (d.name if rel != "." else base.name),
         "name": exp.get("name") or (d.name if rel != "." else base.name),
         "question": exp.get("question"), "tags": exp.get("tags") or [], "notes": exp.get("notes"),
         "study": exp.get("study"), "supersedes": exp.get("supersedes"),
         "recorded": bool(exp), "started": exp.get("started"), "finished": man is not None}
    if isinstance(man, dict) and man.get("schema") == "baseagent-manifest/v1":
        runs = man.get("runs") or []
        rel_info = man.get("release") or exp.get("release")
        s.update(phase=man.get("phase"), checks=man.get("checks"), release=rel_info,
                 source_adapter=(man.get("source") or exp.get("source") or {}).get("adapter"))
        if not isinstance(man.get("runs"), list) or not man.get("runs"):
            s["runs_in_table"] = (man.get("runs_table") or {}).get("rows")
        s.update(model=man.get("model"), counts=man.get("counts"), configs=len(man.get("configs") or []),
                 runs=len(runs), seeds=len((man.get("design") or {}).get("seeds") or []),
                 design_kind=(man.get("design") or {}).get("kind"),
                 commit=(man.get("code") or {}).get("commit"),
                 code_identity=(man.get("code") or {}).get("identity"),
                 code_files=len((man.get("code") or {}).get("files") or {}),
                 started=s["started"] or (min((r.get("started") for r in runs if r.get("started")), default=None)))
        if s.get("runs_in_table") is not None:
            s["runs"] = s["runs_in_table"]
        s["status"] = "finished"
    elif man is not None:
        s["status"] = "unreadable manifest"
    else:
        s["status"] = "incomplete"
        s["status_note"] = "no manifest: the batch was interrupted, failed before it ended, or is still running"
        s["model"] = (exp.get("spec") or {}).get("model")
    return s


# -- recording an experiment ----------------------------------------------------------------------------------------
def slug(name: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:40].strip("-")
    return s or "experiment"


def record(root_path: str, *, name: str, spec_target: str, design: dict, question: Optional[str] = None,
           tags: tuple = (), notes: Optional[str] = None, rows: Optional[list] = None, progress=None,
           study: Optional[str] = None, supersedes: Optional[str] = None) -> dict:
    """Run `design` as a named experiment in `<root>/experiments/<UTC time>-<slug>/`: `experiment.json` first, then the
    batch (whose `manifest.json`, written last, marks it finished). Returns the experiment's summary."""
    from .batch import load_spec, run_batch
    if not isinstance(name, str) or not name.strip():
        raise ResultsError("an experiment needs a name")
    if restricted(root_path):
        raise ResultsError("refused: Experiment 1's data is exposure-restricted; record elsewhere")
    spec = load_spec(spec_target)
    from .record import fixed_time
    ft = fixed_time()
    now = (datetime.datetime.fromisoformat(ft.replace("Z", "+00:00")) if ft
           else datetime.datetime.now(datetime.timezone.utc))
    exp_id = f"{now.strftime('%Y%m%d-%H%M%S')}-{slug(name)}"
    root = pathlib.Path(root_path)
    if not _is_plain_dir(root):
        raise ResultsError(f"the results root is not a plain folder: {root}")
    exps = root / "experiments"
    if os.path.lexists(exps) and not _is_plain_dir(exps):   # a link here would carry the new experiment elsewhere
        raise ResultsError(f"{exps} is not a plain folder (a link or a file)")
    out = OutputDir(root / "experiments" / exp_id)
    doc = {"schema": EXPERIMENT_SCHEMA, "id": exp_id, "name": name, "question": question, "tags": list(tags),
           "notes": notes, "study": study, "supersedes": supersedes, "started": now.isoformat(timespec="seconds").replace("+00:00", "Z"),
           "spec": {"target": spec_target, "model": spec.declaration.model}, "design": design,
           "rows_csv": rows is not None, "code": code_identity(), "host": host_identity()}
    out.write_text("experiment.json", json.dumps(doc, indent=1, allow_nan=False))
    run_batch(spec, design, out, rows=rows, progress=progress)
    return summarise(root, root / "experiments" / exp_id)


# -- the read-only server -------------------------------------------------------------------------------------------
# plain names only: no empty part, and no part that starts with "." (so no "..", and no hidden file or folder)
SAFE_REL = re.compile(r"^[A-Za-z0-9_\-][A-Za-z0-9_.\-]*(?:/[A-Za-z0-9_\-][A-Za-z0-9_.\-]*)*$")
MAX_FILE_BYTES = 256 * 1024 * 1024
CSP = ("default-src 'self'; script-src 'self'; style-src 'self'; connect-src 'self'; img-src 'self' blob: data:; "
       "object-src 'none'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'")
TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8",
         ".json": "application/json", ".csv": "text/csv; charset=utf-8", ".svg": "image/svg+xml", ".gz": "application/gzip"}


def confined_file(base: pathlib.Path, rel: str) -> Optional[pathlib.Path]:
    """`base/rel` if `rel` is plain names, no component is a link, and the last is a regular file; else None. A cheap
    pre-check; `read_confined` is what the server uses to open a file."""
    if not SAFE_REL.match(rel):
        return None
    p = base
    for name in rel.split("/"):
        p = p / name
        try:
            mode = os.lstat(p).st_mode
        except OSError:
            return None
        if stat.S_ISLNK(mode):
            return None
    return p if stat.S_ISREG(mode) else None


def read_confined(base: pathlib.Path, rel: str) -> Optional[bytes]:
    """The bytes of `base/rel`, opened one component at a time relative to its parent's descriptor with O_NOFOLLOW (so
    a link swapped in after a check is refused, not followed), then checked with fstat to be a regular file no larger
    than MAX_FILE_BYTES (so a FIFO or device can't block the server). None when any of that fails."""
    if not SAFE_REL.match(rel):
        return None
    nofollow = getattr(os, "O_NOFOLLOW", 0)
    dflags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | nofollow
    parts = rel.split("/")
    try:
        fd = os.open(base, dflags)
    except OSError:
        return None
    try:
        for name in parts[:-1]:
            nfd = os.open(name, dflags, dir_fd=fd)
            os.close(fd)
            fd = nfd
        ffd = os.open(parts[-1], os.O_RDONLY | nofollow | getattr(os, "O_NONBLOCK", 0), dir_fd=fd)
    except OSError:
        os.close(fd)
        return None
    os.close(fd)
    try:
        st = os.fstat(ffd)
        if not stat.S_ISREG(st.st_mode) or st.st_size > MAX_FILE_BYTES:
            return None
        with os.fdopen(ffd, "rb") as fh:
            ffd = None
            return fh.read(MAX_FILE_BYTES + 1)
    finally:
        if ffd is not None:
            os.close(ffd)


class _Discovery:
    """Discovery results per root, kept for a few seconds so a page's many file requests don't rescan the root."""

    def __init__(self, ttl: float = 5.0) -> None:
        self.ttl, self.cache = ttl, {}

    def get(self, path: str) -> list:
        hit = self.cache.get(path)
        if hit and time.monotonic() - hit[0] < self.ttl:
            return hit[1]
        exps = discover(path)
        self.cache[path] = (time.monotonic(), exps)
        return exps


def withheld(e: dict) -> Optional[str]:
    """Why an experiment's data may not be served now (its release is re-checked on every call), or None. Only
    experiments imported from Experiment 1 (`source_adapter` "exp1") are gated."""
    if e.get("source_adapter") != "exp1":
        return None
    from . import releases
    rid = (e.get("release") or {}).get("id") if isinstance(e.get("release"), dict) else None
    v = releases.check(rid) if isinstance(rid, str) and rid else releases.Verdict(False, "no release named")
    return None if v.ok else v.reason


def listed(e: dict) -> dict:
    """An experiment as `/api/experiments` lists it: whole, or, when withheld, its name and folder and the reason only
    (no value-bearing field: counts, checks, runs, phase, configurations, seeds, model)."""
    why = withheld(e)
    if why is None:
        return e
    return {"rel": e["rel"], "name": e.get("name"), "recorded": e.get("recorded"), "status": f"withheld: {why}",
            "finished": False, "status_note": "Experiment 1 data is served only while the release it names verifies"}


def make_handler(port_ref: dict, registry: Optional[pathlib.Path] = None, app_dir: pathlib.Path = APP_DIR):
    disc = _Discovery()

    class Handler(http.server.BaseHTTPRequestHandler):
        server_version = "baseagent-results"
        sys_version = ""

        def log_message(self, fmt, *args):   # quiet: one line per error only
            pass

        def _send(self, code: int, body: bytes, ctype: str = "application/json") -> None:
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Security-Policy", CSP)
            self.send_header("Referrer-Policy", "no-referrer")
            self.end_headers()
            self.wfile.write(body)

        def _json(self, code: int, obj) -> None:
            self._send(code, json.dumps(obj).encode())

        def _refuse(self, code: int, msg: str) -> None:
            self._json(code, {"error": msg})

        def do_POST(self):
            self._refuse(405, "read-only")
        do_PUT = do_DELETE = do_PATCH = do_POST

        def do_GET(self):
            host = self.headers.get("Host", "")
            if host not in (f"127.0.0.1:{port_ref['port']}", f"localhost:{port_ref['port']}"):
                return self._refuse(403, "unexpected Host header")
            if self.headers.get("Sec-Fetch-Site") == "cross-site":      # a page on another site asking the browser
                return self._refuse(403, "cross-site request")
            url = urllib.parse.urlsplit(self.path)
            path = urllib.parse.unquote(url.path)
            q = urllib.parse.parse_qs(url.query)
            try:
                if path == "/api/roots":
                    reg = load_registry(registry)
                    roots = [{"id": r["id"], "label": r.get("label"), "path": r["path"], "added": r.get("added"),
                              "available": _is_plain_dir(pathlib.Path(r["path"]))} for r in reg["roots"]]
                    return self._json(200, {"roots": roots, "selected": reg.get("selected")})
                if path == "/api/experiments":
                    r = find_root(load_registry(registry), (q.get("root") or [""])[0])
                    return self._json(200, {"root": r["id"], "experiments": [listed(e) for e in disc.get(r["path"])]})
                if path.startswith("/api/file/"):
                    rid, _, rel = path[len("/api/file/"):].partition("/")
                    r = find_root(load_registry(registry), rid)
                    if not rel.endswith(SERVED_EXT):
                        return self._refuse(403, "only .json, .csv and .jsonl.gz files are served")
                    # only an experiment's own files: its manifest and record, and what is under its runs/ folder
                    exps = [e["rel"] for e in disc.get(r["path"])]
                    inner = [rel if e == "." else rel[len(e) + 1:] for e in exps if e == "." or rel.startswith(e + "/")]
                    if not any(i in OWN_FILES or i.startswith("runs/") for i in inner):
                        return self._refuse(403, "not an experiment's own file")
                    # Imported Experiment 1 data is served only while its release verifies (metaplan C4, A4).
                    owner = max((e for e in disc.get(r["path"]) if e["rel"] == "." or rel.startswith(e["rel"] + "/")),
                                key=lambda e: len(e["rel"]), default=None)
                    why = withheld(owner) if owner else None
                    if why is not None:
                        return self._refuse(403, f"withheld: {why}")
                    data = read_confined(pathlib.Path(r["path"]), rel)
                    if data is None:
                        return self._refuse(404, "no such plain file")
                    return self._send(200, data, TYPES[".gz" if rel.endswith(".gz") else pathlib.PurePosixPath(rel).suffix])
                if path.startswith("/api/"):
                    return self._refuse(404, "unknown API path")
                rel = path.lstrip("/") or "index.html"
                if rel.endswith("/"):
                    rel += "index.html"
                suffix = pathlib.PurePosixPath(rel).suffix
                data = read_confined(app_dir, rel) if suffix in TYPES else None
                if data is None:
                    return self._refuse(404, "not found")
                return self._send(200, data, TYPES[suffix])
            except ResultsError as exc:
                return self._refuse(404, str(exc))

    return Handler


def serve(port: int = 8765, registry: Optional[pathlib.Path] = None, ready=None, app_dir: pathlib.Path = APP_DIR) -> None:
    port_ref = {"port": port}
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", port), make_handler(port_ref, registry, pathlib.Path(app_dir)))
    port_ref["port"] = httpd.server_address[1]
    msg = f"serving http://127.0.0.1:{port_ref['port']}/results/ (read-only; Ctrl-C to stop)"
    print(msg, flush=True)
    if ready:
        ready(httpd)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()


# -- CLI -------------------------------------------------------------------------------------------------------------
def main(argv: Optional[list] = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m baseagent.analytics.results",
                                 description="Results roots, experiments and the read-only results server.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    roots = sub.add_parser("roots", help="list, add, remove or select results roots")
    rs = roots.add_subparsers(dest="action", required=True)
    rs.add_parser("list")
    a = rs.add_parser("add")
    a.add_argument("path")
    a.add_argument("--label")
    for name in ("remove", "select"):
        rs.add_parser(name).add_argument("ref", help="the root's id, label or path")
    rec = sub.add_parser("record", help="run a design as a named experiment in a root")
    rec.add_argument("--root", required=True, help="a registered root (id, label or path)")
    rec.add_argument("--name", required=True)
    rec.add_argument("--spec", required=True)
    rec.add_argument("--design", required=True)
    rec.add_argument("--question")
    rec.add_argument("--tag", action="append", default=[])
    rec.add_argument("--notes")
    rec.add_argument("--study", help="a name grouping experiments that belong to one study")
    rec.add_argument("--supersedes", help="the id of an experiment this one reruns or replaces")
    rec.add_argument("--rows-csv")
    ls = sub.add_parser("list", help="the experiments in a root")
    ls.add_argument("--root", help="default: the selected root")
    sv = sub.add_parser("serve", help="serve the pages and the registered roots, read-only, on 127.0.0.1")
    sv.add_argument("--port", type=int, default=8765, help="0 picks a free port")
    sv.add_argument("--app-dir", default=str(APP_DIR), help=argparse.SUPPRESS)   # tests serve a mutated copy
    args = ap.parse_args(argv)
    try:
        if args.cmd == "roots":
            if args.action == "list":
                reg = load_registry()
                for r in reg["roots"]:
                    mark = "*" if r["id"] == reg.get("selected") else " "
                    print(f"{mark} {r['id']}  {r.get('label', '')}  {r['path']}")
                if not reg["roots"]:
                    print(f"no roots registered (registry: {registry_path()})")
            elif args.action == "add":
                r = add_root(args.path, args.label)
                print(f"added {r['id']}  {r['label']}  {r['path']}")
            elif args.action == "remove":
                r = remove_root(args.ref)
                print(f"removed {r['id']} (its files are untouched)")
            else:
                r = select_root(args.ref)
                print(f"selected {r['id']}  {r.get('label')}")
        elif args.cmd == "record":
            from .batch import read_rows_csv
            r = find_root(load_registry(), args.root)
            with open(args.design, encoding="utf-8") as fh:
                design = json.load(fh)
            rows = None
            if args.rows_csv:
                with open(args.rows_csv, encoding="utf-8") as fh:
                    rows = read_rows_csv(fh.read())
            s = record(r["path"], name=args.name, spec_target=args.spec, design=design, question=args.question,
                       tags=tuple(args.tag), notes=args.notes, rows=rows, study=args.study, supersedes=args.supersedes,
                       progress=lambda x: print(f"{x['run_id']} seed={x['seed']} {x['status']}", file=sys.stderr))
            print(json.dumps({"experiment": s["rel"], "counts": s.get("counts")}))
        elif args.cmd == "list":
            reg = load_registry()
            r = find_root(reg, args.root) if args.root else find_root(reg, reg.get("selected") or "")
            for e in discover(r["path"]):
                c = e.get("counts") or {}
                print(f"{e['rel']}\t{e['name']}\t{e.get('model')}\t{e['status']}\t"
                      f"{c.get('completed', '-')}/{c.get('censored', '-')}/{c.get('failed', '-')}")
        else:
            serve(args.port, app_dir=pathlib.Path(args.app_dir))
    except (ResultsError, OSError, ValueError, TypeError) as exc:
        print(f"refused: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
