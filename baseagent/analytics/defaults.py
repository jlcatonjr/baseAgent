"""The analytics app's default results: a tracked catalogue of sources, imported in one command (EXPERIMENTAL).

    python -m baseagent.analytics.defaults list   [--catalogue FILE] [--root PATH]
    python -m baseagent.analytics.defaults sync   [--catalogue FILE] [--root PATH] [--events] [--only ID ...]
                                                  [--dry-run | --reimport ID ...]
    python -m baseagent.analytics.defaults release-files [--catalogue FILE] [--events] [--only ID ...]

The catalogue (`catalogs/default-results.json`, `baseagent-default-results/v1`) lists entries `{id, label, study,
adapter, source}`. `source` is a path relative to this repository's working tree; the adapter reads it there, in place,
and writes the imported experiments into the DEFAULT ROOT: `~/.baseagent/results/defaults`, or `--root`. `sync`
registers that root under the label `defaults` (and selects it, the first time only), so the results server and its
pages offer it with no further step; open `results/index.html#root=defaults`.

Each entry goes through its adapter's own gates (`adapters/_gate.py`), unchanged:
  * an entry is imported only while one verified release (references/releases/) covers every file it reads, for the
    exact bytes read; otherwise it is reported as not released and skipped, and the others go on;
  * the root may not be inside an `AgenticCapital/experiment1` folder, nor inside a git working tree unless ignored
    there.
The server then withholds anything whose release stops verifying. Nothing here weakens either rule.

An entry already imported from the same bytes is not imported again: the root's `.defaults-state.json` keeps each
entry's fingerprint (sha256 over its files' paths and hashes), the importer that made it (`format_sha256`: the
adapters, the run record and the JSON reader; see `adapters/_gate.importer`) and the experiments made from it. When the source changes, `sync` imports it again and keeps
the earlier experiments; each new experiment's `supersedes`, written with it, names the earlier one it replaces (the
one earlier experiment of the same kind, phase, tier and cohort), and `sync` names any earlier experiment nothing
superseded. When only the importer changed, `sync` imports nothing and says so (as `list` does); `--reimport ID`
imports that entry anew in the same way. Re-importing adds copies, so use it when an importer change matters to
you, not routinely. Nothing is ever deleted. An entry imported before the
importer was recorded is not reported as changed.

`sync --dry-run` checks every entry without importing it: it reads and gates the sources as `sync` does, builds into
a temporary folder outside the repository that is deleted afterwards, and reports unknown keys as key paths (file
names, line numbers and bracketed names masked) with the number of files each occurs in, instead of stopping at the
first. For T51 entries every key check of every file runs before any value check, so all unknown keys are listed.
For control records a value refusal (a wrong type, a bad cell key) stops that entry's check: the keys found before it
are listed, and the refusal is printed with its quoted values masked. The dry run exits 1 unless every entry is
clean (an unreleased entry counts). It writes nothing to the default root, the state file or the registry; it reads
the same files `sync` reads, so the same operator-only rule applies. It is for the command line only: the key
collection it switches on is process-wide.

Later experiments follow the same path: add an adapter to ADAPTERS (a function that reads the sources once and returns
them with a build step, like `exp1.read_controls`) and the experiment's rows to the catalogue. The sources resolve
against a repository checkout (`_gate.REPO`), so `sync` and `release-files` run from one, not from an installed wheel.
If another root already holds the label `defaults`, the default root is registered under its folder name instead.

`release-files` prints, for the operator writing a release record (references/releases/README.md), the `files` list
covering the chosen entries: each file `sync` would read, with its sha256, as a release lists it (repository-relative
inside a git working tree, else absolute). It prints paths and
hashes only, and refuses a path matching `*journal*`. It reads the real files to hash them, so under Experiment 1's
exposure rule the operator runs it, never an agent; the same holds for `sync` on the tracked catalogue.

Authority: reads the catalogue and the sources it names; writes only inside the default root (new experiment folders,
create-only, and the state file) and the results registry (`results roots`). `list` reads no source file;
`release-files` writes nothing.
"""
from __future__ import annotations

import argparse
import collections
import datetime
import hashlib
import json
import os
import pathlib
import re
import sys
import tempfile
from typing import Optional

from . import results
from .adapters import _gate, exp1, exp1_t51
from .adapters._gate import AdapterRefused, NotReleased

CATALOGUE = pathlib.Path(__file__).resolve().parent / "catalogs" / "default-results.json"
CATALOGUE_SCHEMA = "baseagent-default-results/v1"
STATE_SCHEMA = "baseagent-default-state/v1"
STATE_FILE = ".defaults-state.json"
LABEL = "defaults"
ID = re.compile(r"^[a-z0-9][a-z0-9._-]{0,79}$")


def default_root() -> pathlib.Path:
    return pathlib.Path.home() / ".baseagent" / "results" / "defaults"


# -- adapters: name -> read(path, events) -> (sources read once, build(root) -> made experiments' summaries) ---------
ADAPTERS = {"exp1-controls": lambda path, events: exp1.read_controls(path, events=events),
            "exp1-t51": lambda path, events: exp1_t51.read_t51(path)}
# name -> the importer's identity (`source.importer`); its closure_sha256 is what the state file compares
IMPORTERS = {"exp1-controls": exp1.importer_identity, "exp1-t51": exp1_t51.importer_identity}


# -- the catalogue --------------------------------------------------------------------------------------------------
def load_catalogue(path: Optional[pathlib.Path] = None) -> list:
    p = pathlib.Path(path or CATALOGUE)
    try:
        doc = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise results.ResultsError(f"the catalogue {p.name} is not readable JSON") from None
    if not isinstance(doc, dict) or doc.get("schema") != CATALOGUE_SCHEMA or not isinstance(doc.get("entries"), list):
        raise results.ResultsError(f"the catalogue {p.name} is not a {CATALOGUE_SCHEMA} file")
    seen, out = set(), []
    for e in doc["entries"]:
        if not isinstance(e, dict) or set(e) - {"id", "label", "study", "adapter", "source"}:
            raise results.ResultsError(f"a catalogue entry has unknown keys: {e!r}")
        eid, src = e.get("id"), e.get("source")
        if not isinstance(eid, str) or not ID.match(eid) or eid in seen:
            raise results.ResultsError(f"a catalogue entry has a bad or repeated id: {eid!r}")
        if e.get("adapter") not in ADAPTERS:
            raise results.ResultsError(f"{eid}: unknown adapter {e.get('adapter')!r} (known: {sorted(ADAPTERS)})")
        if (not isinstance(src, str) or not src or src.startswith("/") or "\\" in src
                or ".." in pathlib.PurePosixPath(src).parts):
            raise results.ResultsError(f"{eid}: source must be a repository-relative path")
        seen.add(eid)
        out.append({"id": eid, "label": e.get("label") or eid, "study": e.get("study"), "adapter": e["adapter"],
                    "source": src})
    return out


# -- the state file -------------------------------------------------------------------------------------------------
def _load_state(root: pathlib.Path) -> dict:
    p = root / STATE_FILE
    try:
        doc = json.loads(p.read_text(encoding="utf-8"))
        if isinstance(doc, dict) and doc.get("schema") == STATE_SCHEMA and isinstance(doc.get("entries"), dict):
            return doc
    except (OSError, ValueError):
        pass
    return {"schema": STATE_SCHEMA, "entries": {}}


def _save_state(root: pathlib.Path, state: dict) -> None:
    fd, tmp = tempfile.mkstemp(dir=root, prefix=".defaults-state.", suffix=".tmp")
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        json.dump(state, fh, indent=1, sort_keys=True)
        fh.write("\n")
    os.replace(tmp, root / STATE_FILE)


def fingerprint(sources: list) -> str:
    lines = sorted(f"{s.rel}\t{s.sha256}" for s in sources)
    return hashlib.sha256("\n".join(lines).encode()).hexdigest()


def _current(root: pathlib.Path, rec: Optional[dict], fp: str) -> bool:
    return bool(rec) and rec.get("fingerprint") == fp and all(
        (root / x / "manifest.json").is_file() for x in rec.get("experiments") or [])


def _format(adapter: str) -> Optional[str]:
    """The importer's format_sha256 (see `adapters/_gate.importer`), or None when it isn't recorded."""
    imp = IMPORTERS[adapter]()
    return imp.get("format_sha256") if imp else None


def _importer_changed(rec: dict, now: Optional[str]) -> bool:
    """Only when both are recorded and differ: an import made before the importer was recorded is not flagged."""
    was = rec.get("importer")
    return bool(was) and bool(now) and was != now


def _earlier(root: pathlib.Path, earlier: list) -> dict:
    """{supersedes_key: earlier experiment id} for each key exactly one readable earlier experiment has. The ids go to
    the adapter's build, which records them in the new experiments' `supersedes` as it first writes them (an
    experiment's id is its folder's name); `sync` names the earlier experiments nothing superseded."""
    by = collections.defaultdict(list)
    for rel in earlier:
        try:
            src = json.loads((root / rel / "experiment.json").read_text(encoding="utf-8")).get("source") or {}
        except (OSError, ValueError, AttributeError):
            continue
        by[exp1.supersedes_key(src)].append(rel)
    return {k: pathlib.PurePosixPath(rels[0]).name for k, rels in by.items() if len(rels) == 1}


_FILE = re.compile(r"^(\S+?\.(?:jsonl\.gz|jsonl|json|gz))(?P<line> line \d+)?")
_BRACKETS = re.compile(r"""\[(?:'(?:[^'\\]|\\.)*'|"(?:[^"\\]|\\.)*"|[^\]'"])*\]""")
_QUOTED = re.compile(r"""'(?:[^'\\]|\\.)*'|"(?:[^"\\]|\\.)*\"""")


def key_path(where: str) -> tuple:
    """(masked key path, the file it was found in) for a `where` string of an adapter's key check: the file name becomes
    <file>, a line number `line *`, and anything in brackets (cell names, cost sources, period indexes; a quoted name
    may itself hold `]`) `[*]`, so the report names key paths, not values."""
    m = _FILE.match(where)
    f = m.group(1) if m else ""
    rest = where[m.end():] if m else where
    path = ("<file>" if m else "") + (" line *" if m and m.group("line") else "") + rest
    return _BRACKETS.sub("[*]", path), f


def masked_refusal(msg: str) -> str:
    """A refusal message as the dry run prints it: its location masked as key_path does, and every quoted value in
    the rest replaced by '...' (a refusal may quote a status, a cell key or a file's value)."""
    loc, sep, rest = msg.partition(": ")
    return (key_path(loc)[0] if sep else "") + sep + _QUOTED.sub("'...'", _BRACKETS.sub("[*]", rest if sep else msg))


def _dry_run(e: dict, src: pathlib.Path, events: bool, out) -> tuple:
    """One entry, checked without importing it (see the module docstring)."""
    eid = e["id"]
    found, refusal, sources = [], None, []
    try:
        sources, build = ADAPTERS[e["adapter"]](src, events)
        with tempfile.TemporaryDirectory(prefix="baseagent-dry-run-") as tmp, exp1.collecting() as found:
            try:
                build(pathlib.Path(tmp))
            except AdapterRefused as x:
                refusal = x
    except AdapterRefused as x:
        refusal = x
    except Exception as x:                         # a check: one entry's failure doesn't end the others' checks
        refusal = x
    if isinstance(refusal, NotReleased):
        out(f"  {eid}: not released yet, skipped: {masked_refusal(str(refusal))}")
        return "not-released", str(refusal)
    paths = collections.defaultdict(lambda: [set(), set()])        # path -> [keys, files]
    for where, keys in found:
        p, f = key_path(where)
        paths[p][0].update(keys)
        paths[p][1].add(f)
    for p in sorted(paths):
        keys, files = paths[p]
        out(f"  {eid}: unknown key(s) {sorted(keys)} at {p} (in {len(files)} file{'s' if len(files) != 1 else ''})")
    if refusal is not None:
        what = "REFUSED" if isinstance(refusal, AdapterRefused) else f"ERROR ({type(refusal).__name__})"
        out(f"  {eid}: {what}, other than an unknown key; the check of this entry stopped here: "
            f"{masked_refusal(str(refusal))}")
        return "refused", str(refusal)
    if paths:
        return "unknown-keys", {p: sorted(v[0]) for p, v in paths.items()}
    out(f"  {eid}: clean ({len(sources)} files)")
    return "clean", len(sources)


# -- the root -------------------------------------------------------------------------------------------------------
def ensure_root(root: Optional[pathlib.Path] = None) -> tuple:
    """Make the default root if needed and register it under LABEL. Returns (path, registry entry, newly registered)."""
    p = pathlib.Path(root or default_root()).expanduser()
    if results.restricted(p):
        raise results.ResultsError("refused: the default root may not be inside an AgenticCapital/experiment1 folder")
    if os.path.lexists(p) and (p.is_symlink() or not p.is_dir()):
        raise results.ResultsError(f"the default root is not a plain folder: {p}")
    p.mkdir(parents=True, exist_ok=True)
    try:
        p = _gate.check_root(p, synthetic=False)   # the adapters' own root rule, before anything is registered
    except AdapterRefused as x:
        raise results.ResultsError(str(x)) from None
    reg = results.load_registry()
    rid = results.root_id(str(p))
    for r in reg["roots"]:
        if r["id"] == rid:
            return p, r, False
    taken = any(r.get("label") == LABEL for r in reg["roots"])
    entry = results.add_root(str(p), label=None if taken else LABEL)
    results.select_root(entry["id"])        # newly registered: the app opens on the default results
    return p, entry, True


# -- commands -------------------------------------------------------------------------------------------------------
def _chosen(catalogue: Optional[pathlib.Path], only: Optional[list]) -> list:
    entries = load_catalogue(catalogue)
    if not only:
        return entries
    unknown = sorted(set(only) - {e["id"] for e in entries})
    if unknown:
        raise results.ResultsError(f"not in the catalogue: {unknown}")
    return [e for e in entries if e["id"] in only]


def sync(*, catalogue: Optional[pathlib.Path] = None, root: Optional[pathlib.Path] = None, events: bool = False,
         only: Optional[list] = None, repo: Optional[pathlib.Path] = None, out=print, dry_run: bool = False,
         reimport: Optional[list] = None) -> dict:
    """Import every catalogue entry that a release covers and that is not already imported. Returns {id: outcome}.
    `dry_run`: check every entry without importing (see the module docstring). `reimport`: entry ids to import anew even
    when up to date; the earlier experiments are kept and superseded. `repo`: default `_gate.REPO`, read at call time."""
    repo = repo or _gate.REPO
    entries = _chosen(catalogue, only)
    reimport = set(reimport or ())
    unknown = sorted(reimport - {e["id"] for e in entries})
    if unknown:
        raise results.ResultsError(f"--reimport names entries not being synced: {unknown}")
    if dry_run:
        if reimport:
            raise results.ResultsError("--dry-run and --reimport don't go together")
        out("dry run: nothing is imported; every unknown key is listed")
        return {e["id"]: _dry_run(e, repo / e["source"], events, out) for e in entries}
    rootp, reg_entry, new = ensure_root(root)
    out(f"default root {reg_entry['label']} ({reg_entry['id']}){' — registered and selected' if new else ''}")
    state = _load_state(rootp)
    outcome = {}
    for e in entries:
        eid, src = e["id"], repo / e["source"]
        try:
            sources, build = ADAPTERS[e["adapter"]](src, events)
            fp = fingerprint(sources)
            rec = state["entries"].get(eid)
            now = _format(e["adapter"])
            if _current(rootp, rec, fp) and eid not in reimport:
                if _importer_changed(rec, now):
                    outcome[eid] = ("importer-changed", rec["experiments"])
                    out(f"  {eid}: up to date with its source, but the importer has changed since it was imported "
                        f"({len(rec['experiments'])} experiments); `sync --reimport {eid}` imports it anew")
                else:
                    outcome[eid] = ("current", rec["experiments"])
                    out(f"  {eid}: up to date ({len(rec['experiments'])} experiments)")
                continue
            earlier = [x for x in (rec or {}).get("experiments") or []]
            links = _earlier(rootp, earlier) if earlier else {}
            made = build(rootp, None, links)
        except AdapterRefused as x:
            kind = "not-released" if isinstance(x, NotReleased) else "refused"
            outcome[eid] = (kind, str(x))
            out(f"  {eid}: {'not released yet, skipped' if kind == 'not-released' else 'REFUSED'}: {x}")
            continue
        exps = [m["experiment"] for m in made]
        replaced = {m.get("supersedes") for m in made} - {None}
        kept = [x for x in earlier if pathlib.PurePosixPath(x).name not in replaced]
        state["entries"][eid] = {"fingerprint": fp, "importer": now, "experiments": exps, "source": e["source"],
                                 "imported": datetime.datetime.now(datetime.timezone.utc)
                                 .isoformat(timespec="seconds").replace("+00:00", "Z")}
        _save_state(rootp, state)
        outcome[eid] = ("imported", exps)
        why = "reimported" if eid in reimport else "the source changed"
        out(f"  {eid}: imported {len(exps)} experiments" +
            (f"; {why}, earlier imports kept, {len(replaced)} of {len(earlier)} superseded" if earlier else "") +
            (f"; not superseded (no single new experiment of the same kind, phase, tier and cohort): "
             f"{', '.join(kept)}" if kept else ""))
    return outcome


def listing(*, catalogue: Optional[pathlib.Path] = None, root: Optional[pathlib.Path] = None,
            repo: Optional[pathlib.Path] = None, out=print) -> list:
    """The entries, whether each is imported, and whether the importer has changed since. Reads no source file."""
    repo = repo or _gate.REPO
    entries = load_catalogue(catalogue)
    rootp = pathlib.Path(root or default_root()).expanduser()
    state = _load_state(rootp) if rootp.is_dir() else {"entries": {}}
    for e in entries:
        rec = state["entries"].get(e["id"])
        here = (repo / e["source"]).exists()
        e["imported"] = rec["experiments"] if rec else []
        e["importer_changed"] = bool(rec) and _importer_changed(rec, _format(e["adapter"]))
        out(f"{e['id']}\t{e['adapter']}\t{'present' if here else 'MISSING'}\t"
            f"{len(e['imported'])} experiments imported"
            f"{' (by an older importer: sync --reimport ' + e['id'] + ')' if e['importer_changed'] else ''}"
            f"\t{e['label']}")
    return entries


def release_files(*, catalogue: Optional[pathlib.Path] = None, events: bool = False, only: Optional[list] = None,
                  repo: Optional[pathlib.Path] = None) -> list:
    """The `files` list for a release record covering the entries: each file `sync` would read, as the release lists
    it (repository-relative path, sha256). For the operator writing a release; it prints paths and hashes only."""
    repo = repo or _gate.REPO
    entries = _chosen(catalogue, only)
    files, seen = [], set()
    for e in entries:
        try:
            sources, _ = ADAPTERS[e["adapter"]](repo / e["source"], events)
        except AdapterRefused as x:
            raise results.ResultsError(f"{e['id']}: {x}") from None
        for s in sources:
            path = _gate.release_path(s.path)
            if "journal" in path.lower():
                raise results.ResultsError(f"{e['id']}: {path} matches the default exclusion *journal*")
            if path not in seen:
                seen.add(path)
                files.append({"path": path, "sha256": s.sha256})
    return files


def main(argv: Optional[list] = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m baseagent.analytics.defaults", description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("list", "sync", "release-files"):
        p = sub.add_parser(name)
        p.add_argument("--catalogue", type=pathlib.Path, help="default: the tracked catalogue")
        if name != "release-files":
            p.add_argument("--root", type=pathlib.Path, help="default: ~/.baseagent/results/defaults")
        if name != "list":
            p.add_argument("--events", action="store_true", help="also the control runs' event files")
            p.add_argument("--only", nargs="+", metavar="ID", help="only these catalogue entries")
        if name == "sync":
            g = p.add_mutually_exclusive_group()
            g.add_argument("--dry-run", action="store_true",
                           help="check every entry and list every unknown key; import nothing")
            g.add_argument("--reimport", nargs="+", metavar="ID",
                           help="import these entries anew even when up to date (earlier imports kept, superseded)")
    a = ap.parse_args(argv)
    try:
        if a.cmd == "list":
            listing(catalogue=a.catalogue, root=a.root)
            return 0
        if a.cmd == "release-files":
            files = release_files(catalogue=a.catalogue, events=a.events, only=a.only)
            print(json.dumps(files, indent=1))
            print(f"{len(files)} files", file=sys.stderr)
            return 0
        res = sync(catalogue=a.catalogue, root=a.root, events=a.events, only=a.only, dry_run=a.dry_run,
                   reimport=a.reimport)
    except results.ResultsError as x:
        print(f"error: {x}", file=sys.stderr)
        return 2
    bad = ("refused", "unknown-keys") + (("not-released",) if a.dry_run else ())   # a dry run must be clean throughout
    return 1 if any(k in bad for k, _ in res.values()) else 0


if __name__ == "__main__":
    sys.exit(main())
