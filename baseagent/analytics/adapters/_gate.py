"""The gates the Experiment 1 adapters share (`exp1`, `exp1_t51`, `exp1_analysis`; metaplan P1, P2, C4).

  * `Source`: one source file, read ONCE (a regular file, the last path component not a link, opened with O_NOFOLLOW
    and checked with fstat): the bytes hashed for the gate are the bytes parsed.
  * `release_path`: the path a release lists for a file (relative to its git working tree, else absolute), which is
    what `releases.covers` is asked about.
  * `synthetic`: a source counts as synthetic only when it lies under analytics/fixtures/exp1-shapes/ AND its path and
    sha256 are listed in analytics/fixtures/index.json (the committed fixture index), so a file merely copied into that
    folder is not exempt.
  * `gate_sources`: None when every source is synthetic; else the one verified release covering every file's exact
    bytes, as {id, publication}. Anything else refuses.
  * `check_root`: where an adapter may write. Never inside an `AgenticCapital/experiment1` folder; inside a git working
    tree only when the folder is gitignored there, or, for synthetic sources only, under this repository's
    analytics/fixtures/.

  * `importer`: the importing code's identity, which an import records as `source.importer`.

Every refusal is `AdapterRefused` (one class for all adapters); the release gate's refusals are its subclass
`NotReleased`, so a caller can tell "not released yet" from any other refusal. Nothing here writes.
"""
from __future__ import annotations

import functools
import hashlib
import os
import pathlib
import stat
import subprocess
from typing import Optional

from .. import releases
from ..results import restricted
from baseagent.checks._json import strict_loads

REPO = pathlib.Path(__file__).resolve().parents[3]
FIXTURES = REPO / "analytics" / "fixtures"
SYNTHETIC = FIXTURES / "exp1-shapes"
INDEX = FIXTURES / "index.json"


class AdapterRefused(ValueError):
    """A source, path or record an adapter refuses (a gate failed, or a key or value it does not know). FATAL:
    nothing is written."""


class NotReleased(AdapterRefused):
    """The release gate refused: no verified release covers a source file, or the named release does not verify."""


#: The files that decide how a source is mapped (the adapters, the run record, the strict JSON reader): what
#: `format_sha256` covers, so `defaults sync` flags an importer change only when one of them changed.
FORMAT_FILES = ("baseagent/analytics/adapters/*.py", "baseagent/analytics/record.py", "baseagent/checks/_json.py")


def importer(module: str, data_files: tuple = ()) -> Optional[dict]:
    """The importing code, as an import records it (`source.importer`):
    {package_version, closure_sha256, files, format_sha256}.

    Each hash is a sha256 over `<path>\\t<sha256>` lines, sorted. `closure_sha256` (provenance) covers every repository
    module in `module`'s static import closure (`baseagent.production.identity.v02_closure`, which reads files and runs
    no module's code) and `data_files` (repository files the import reads besides its sources, such as the measure
    dictionary). `format_sha256` (what `defaults sync` compares) covers only FORMAT_FILES and `data_files`.
    They tell apart imports made by different code ON DISK, as it was when this process first asked (the result is
    cached for the process: a command-line run); an edit made only in memory cannot be seen. None while
    $BASEAGENT_FIXED_TIME is set: fixtures regenerate byte-identically, as they carry no commit or host either."""
    if os.environ.get("BASEAGENT_FIXED_TIME"):
        return None
    return dict(_importer(module, tuple(str(p) for p in data_files)))


def _digest(files: dict) -> str:
    lines = []
    for rel, path in sorted(files.items()):
        with open(path, "rb") as fh:
            lines.append(f"{rel}\t{hashlib.sha256(fh.read()).hexdigest()}")
    return hashlib.sha256("\n".join(lines).encode()).hexdigest()


@functools.lru_cache(maxsize=None)
def _importer(module: str, data_files: tuple) -> tuple:
    from baseagent import __version__
    from baseagent.production import identity    # stdlib-only; binds no simulation (its package docstring says so)
    data = {os.path.relpath(p, REPO): p for p in data_files}
    fmt = {p.relative_to(REPO).as_posix(): str(p) for g in FORMAT_FILES for p in REPO.glob(g) if p.is_file()}
    out = [("package_version", __version__), ("format_sha256", _digest({**fmt, **data}))]
    try:
        files = {**identity.v02_closure(REPO, roots=(module,)), **data}
    except RuntimeError as x:
        return tuple(out + [("closure_sha256", None), ("files", 0),
                            ("note", f"the import closure could not be resolved: {x}")])
    return tuple(out + [("closure_sha256", _digest(files)), ("files", len(files))])


def inside(p: pathlib.Path, base: pathlib.Path) -> bool:
    try:
        p.relative_to(base)
        return True
    except ValueError:
        return False


def git_top(p: pathlib.Path) -> Optional[pathlib.Path]:
    for d in (p, *p.parents):
        if os.path.lexists(d / ".git"):
            return d
    return None


class Source:
    """One source file, read ONCE: the bytes that are hashed for the gate are the bytes that are parsed."""

    def __init__(self, path: pathlib.Path, base: pathlib.Path) -> None:
        path = pathlib.Path(path)
        if path.is_symlink():
            raise AdapterRefused(f"{path.name}: not a plain file (a link)")
        try:
            fd = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0))
        except OSError:
            raise AdapterRefused(f"{path.name}: not a plain file (missing or unreadable)") from None
        try:
            st = os.fstat(fd)
            if not stat.S_ISREG(st.st_mode):
                raise AdapterRefused(f"{path.name}: not a plain file (a folder or a device)")
            with os.fdopen(fd, "rb", closefd=False) as fh:
                self.data = fh.read()
        finally:
            os.close(fd)
        self.path = path.resolve()
        self.rel = path.relative_to(base).as_posix() if inside(path, base) else path.name
        self.sha256 = hashlib.sha256(self.data).hexdigest()
        self.mtime = st.st_mtime

    def entry(self) -> dict:
        return {"path": self.rel, "sha256": self.sha256, "bytes": len(self.data)}


def release_path(p: pathlib.Path) -> str:
    """The path a release lists for `p`: relative to its git working tree when it is in one, else absolute."""
    top = git_top(p)
    return p.relative_to(top).as_posix() if top else str(p)


def _fixture_index() -> set:
    """{(path under analytics/fixtures/, sha256)} from the committed index; empty when it is missing or malformed."""
    try:
        if not stat.S_ISREG(os.lstat(INDEX).st_mode):
            return set()
        doc = strict_loads(INDEX.read_bytes())
    except (OSError, ValueError):
        return set()
    files = doc.get("files") if isinstance(doc, dict) and doc.get("schema") == "baseagent-fixture-index/v1" else None
    return {(f["path"], f["sha256"]) for f in files or [] if isinstance(f, dict)
            and isinstance(f.get("path"), str) and isinstance(f.get("sha256"), str)}


def synthetic(sources: list) -> bool:
    """Whether every source is a listed synthetic fixture (under exp1-shapes/, its path and sha256 in the index)."""
    if not sources:
        return False
    syn, fix, listed = SYNTHETIC.resolve(), FIXTURES.resolve(), _fixture_index()
    return all(inside(s.path, syn) and (s.path.relative_to(fix).as_posix(), s.sha256) in listed for s in sources)


def gate_sources(sources: list, release: Optional[str]) -> Optional[dict]:
    """None when every source file is a listed synthetic fixture; otherwise the one verified release that covers every
    file's exact bytes, as {id, publication}. Raises AdapterRefused on anything else."""
    if synthetic(sources):
        if release:
            raise AdapterRefused("the synthetic fixtures carry no release; drop --release")
        return None
    if release:
        v = releases.check(release)
        if not getattr(v, "ok", False):
            raise NotReleased(f"release {release!r} does not verify: {getattr(v, 'reason', 'no verdict')}")
    found = {}
    for s in sources:
        v = releases.covers(release_path(s.path), s.sha256)
        if v is None or not getattr(v, "ok", False):
            raise NotReleased(f"refused: {s.rel}: no verified release covers this file with sha256 {s.sha256[:16]}…"
                                 + (f" ({v.reason})" if v is not None else "")
                                 + " (metaplan C4: only released files are read; a synthetic fixture must be listed in "
                                 "analytics/fixtures/index.json)")
        rec = v.record if isinstance(getattr(v, "record", None), dict) else {}
        rid = rec.get("id")
        if not isinstance(rid, str) or not rid:
            raise AdapterRefused(f"{s.rel}: the covering release has no id")
        if release and rid != release:
            raise AdapterRefused(f"{s.rel}: covered by release {rid!r}, not by --release {release!r}")
        found[rid] = rec
    if len(found) != 1:
        raise AdapterRefused(f"the source files are covered by {len(found)} different releases {sorted(found)}; "
                             "import them under one release")
    rid, rec = next(iter(found.items()))
    pub = rec.get("publication")
    return {"id": rid, "publication": pub if isinstance(pub, str) else None}


def check_root(root: pathlib.Path, *, synthetic: bool) -> pathlib.Path:
    """The folder `root`, resolved, if an adapter may write there; else AdapterRefused. Inside a git working tree it
    must be gitignored there; this repository's analytics/fixtures/ is allowed only when `synthetic` (every source a
    listed synthetic fixture)."""
    root = pathlib.Path(root)
    if root.is_symlink() or not root.is_dir():
        raise AdapterRefused(f"the output folder is not a plain folder: {root}")
    root = root.resolve()
    if restricted(root):
        raise AdapterRefused("refused: nothing is written inside an AgenticCapital/experiment1 folder")
    top = git_top(root)
    if top is None or (synthetic and inside(root, FIXTURES.resolve())):
        return root
    try:
        r = subprocess.run(["git", "-C", str(top), "check-ignore", "-q", "--", str(root)],
                           capture_output=True, timeout=30)
        ignored = r.returncode == 0
    except (OSError, subprocess.SubprocessError):
        ignored = False
    if not ignored:
        raise AdapterRefused(f"the output folder is inside the git working tree {top.name}/ and is not gitignored "
                             "there; imported or converted data must stay out of version control (choose a folder "
                             "outside the repository or a gitignored one"
                             + ("" if synthetic else "; analytics/fixtures/ takes synthetic sources only") + ")")
    return root
