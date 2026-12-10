"""Release records (metaplan C4): which exposure-restricted files are released, to whom, under what terms.

A release record (`baseagent-release/v1`, `baseagent/schemas/release.schema.json`) lives at
`references/releases/<id>.json`. It is valid only when all of these hold:

* it is schema-valid;
* its `signature` is `{"scheme": "ed25519", "key_id", "sig"}`, and `sig` (hex) is an Ed25519 signature over the
  CANONICAL JSON of the record without its `signature` field
  (`json.dumps(sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")`);
* `key_id` names a `<key_id>.pub.pem` file in the pinned key directory
  (`.github/agents/references/authorized-verify-keys/`), and that file is one of the PINNED_KEYS (by name and by the
  sha256 of its bytes), so a key planted in the directory, or a pinned file replaced, verifies nothing;
* it has not expired (`expires`: a date, valid through that UTC day, or an ISO 8601 time with an offset) and is not
  revoked;
* its id is not `TEMPLATE` and does not start with `test`, and its key id does not start with `test`.

Only the operator writes and signs a release (`scripts/operator/sign-release.sh`); an agent never does. Everything
here FAILS CLOSED: any exception, a missing `cryptography` package, an unreadable file or an unexpected shape is a
refusal with a reason, never a pass.

    python -m baseagent.analytics.releases list            every record in references/releases/ and its verdict
    python -m baseagent.analytics.releases check ID        load references/releases/ID.json and verify it
    python -m baseagent.analytics.releases verify FILE     verify a record file anywhere (e.g. a draft)
    python -m baseagent.analytics.releases covers PATH [--sha256 HEX]
                                                           the verified release that covers a repository file

The command is read-only. It prints verdicts and release terms, never the contents of a released file (`covers`
hashes PATH unless --sha256 is given; the bytes are not printed).
"""
from __future__ import annotations

import argparse
import datetime as _dt
import fnmatch
import hashlib
import json
import os
import pathlib
import re
import stat
from typing import NamedTuple, Optional

REPO = pathlib.Path(__file__).resolve().parents[2]
RELEASE_DIR = REPO / "references" / "releases"
KEY_DIR = REPO / ".github" / "agents" / "references" / "authorized-verify-keys"
RELEASE_SCHEMA = "baseagent-release/v1"
# The only keys a release verifies against: key id -> sha256 of its .pub.pem file's bytes. Rotating the key is a
# reviewed change to this table (and to KEY_DIR's file), never a file dropped into KEY_DIR.
# opr-2026-11 (OD10 rotation, 2026-11-22) is the current signing identity. jim-operator-2026-10 is FROZEN under
# OD10 and kept here for VERIFICATION ONLY, so records legitimately signed before the freeze (e.g.
# exp1-defaults-2026-11-12) still verify; it is sign-release.sh, not this table, that stops using it to sign.
PINNED_KEYS = {
    "jim-operator-2026-10": "faed815831e6a0f7e8b6dba81637047cc16efa04760c29075dd7fbb200f997f8",
    "opr-2026-11": "d22faa83b674abe6b1e3207a4f13fc17c5ddd367e35e0c60c69163eddbd9dab7",
}
# Applied when a record has no `excluded` list: journals are never released by default.
DEFAULT_EXCLUDED = ("*journal*",)
SAFE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,127}$")
MAX_RECORD_BYTES = 1 << 20

_NO_CRYPTO = ("the `cryptography` package is not installed, so no release signature can be checked (fail-closed); "
              "install it to use released data")


class Verdict(NamedTuple):
    ok: bool
    reason: str
    record: Optional[dict] = None


def canonical(record: dict) -> bytes:
    """The bytes a release signature covers: the record without `signature`, as canonical JSON."""
    body = {k: v for k, v in record.items() if k != "signature"}
    return json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def _safe_name(s) -> bool:
    return isinstance(s, str) and bool(SAFE_ID.match(s)) and ".." not in s


def _now() -> _dt.datetime:
    return _dt.datetime.now(_dt.timezone.utc)


def _expiry(value) -> _dt.datetime:
    """The instant a release stops being valid. A bare date is valid through that UTC day. Raises ValueError for
    anything else, including a time without an offset (ambiguous)."""
    if not isinstance(value, str):
        raise ValueError("expires is not a string")
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        d = _dt.date.fromisoformat(value)
        return _dt.datetime(d.year, d.month, d.day, tzinfo=_dt.timezone.utc) + _dt.timedelta(days=1)
    t = _dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
    if t.tzinfo is None:
        raise ValueError("expires is a time with no UTC offset")
    return t


def _regular_file(p: pathlib.Path) -> bool:
    try:
        st = os.lstat(p)
    except OSError:
        return False
    return stat.S_ISREG(st.st_mode)


def _read_bytes(p: pathlib.Path, limit: int = MAX_RECORD_BYTES) -> bytes:
    """A regular file's bytes, refusing links, fifos, devices and anything over `limit`."""
    fd = os.open(p, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0))
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode):
            raise ValueError("not a regular file")
        if st.st_size > limit:
            raise ValueError(f"larger than {limit} bytes")
        with os.fdopen(fd, "rb", closefd=False) as fh:
            return fh.read(limit + 1)
    finally:
        os.close(fd)


def _public_key(key_id: str):
    """The pinned Ed25519 public key named `key_id`, or a refusal reason (str)."""
    if not _safe_name(key_id):
        return "the signature's key_id is not a plain key name"
    if key_id.lower().startswith("test"):
        return "a test key never signs a release"
    want = PINNED_KEYS.get(key_id)
    if not want:
        return f"key {key_id!r} is not a pinned release key"
    key_dir = pathlib.Path(KEY_DIR)
    p = key_dir / f"{key_id}.pub.pem"
    if p.parent.resolve() != key_dir.resolve() or not _regular_file(p):
        return f"key {key_id!r} has no regular .pub.pem file in the pinned key directory"
    pem = _read_bytes(p, 16384)
    if hashlib.sha256(pem).hexdigest() != want:
        return f"key file {p.name} does not match its pinned sha256"
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
    key = serialization.load_pem_public_key(pem)
    if not isinstance(key, Ed25519PublicKey):
        return f"key {key_id!r} is not an Ed25519 key"
    return key


def _verify(record, now: Optional[_dt.datetime]) -> Verdict:
    if not isinstance(record, dict):
        return Verdict(False, "a release record must be a JSON object")
    rid = record.get("id")
    if isinstance(rid, str) and (rid.upper() == "TEMPLATE" or rid.lower().startswith("test")):
        return Verdict(False, f"release {rid!r} is a template or test record, never a release")
    sig = record.get("signature")
    if not isinstance(sig, dict) or not sig.get("sig"):
        return Verdict(False, "the record is unsigned")
    from baseagent.checks._schema import iter_errors, load_schema
    errs = list(iter_errors(record, load_schema("release")))
    if errs:
        loc, msg = errs[0]
        return Verdict(False, f"not a valid {RELEASE_SCHEMA} record ({loc or '/'}: {msg}; {len(errs)} error(s))")
    if not _safe_name(rid):
        return Verdict(False, "the release id is not a plain name")
    try:
        import cryptography  # noqa: F401  (lazy: the base install has no dependencies)
    except ImportError:
        return Verdict(False, _NO_CRYPTO)
    from cryptography.exceptions import InvalidSignature
    key = _public_key(sig["key_id"])
    if isinstance(key, str):
        return Verdict(False, key)
    try:
        key.verify(bytes.fromhex(sig["sig"]), canonical(record))
    except (InvalidSignature, ValueError):
        return Verdict(False, f"the signature does not verify against pinned key {sig['key_id']!r}")
    if record.get("revoked") is True:
        return Verdict(False, f"release {rid!r} is revoked")
    if record.get("expires") is not None:
        try:
            end = _expiry(record["expires"])
        except ValueError as exc:
            return Verdict(False, f"release {rid!r} has an unreadable expiry ({exc})")
        if (now or _now()) >= end:
            return Verdict(False, f"release {rid!r} expired ({record['expires']})")
    return Verdict(True, f"release {rid!r} verifies (key {sig['key_id']})", record)


def verify(record: dict, now: Optional[_dt.datetime] = None) -> Verdict:
    """Whether `record` is a valid, signed, unexpired and unrevoked release. Never raises: any error is a refusal."""
    try:
        return _verify(record, now)
    except Exception as exc:   # fail closed on anything unexpected
        return Verdict(False, f"release verification failed ({type(exc).__name__}); refused")


def load(path) -> dict:
    """A record file's JSON (a regular file, not a link, at most 1 MiB). Raises ValueError/OSError."""
    rec = json.loads(_read_bytes(pathlib.Path(path)).decode("utf-8"))
    if not isinstance(rec, dict):
        raise ValueError("not a JSON object")
    return rec


def check(release_id: str, now: Optional[_dt.datetime] = None) -> Verdict:
    """Load `references/releases/<release_id>.json` and verify it; its `id` must equal `release_id`."""
    try:
        if not _safe_name(release_id):
            return Verdict(False, "the release id is not a plain name")
        rel_dir = pathlib.Path(RELEASE_DIR)
        p = rel_dir / f"{release_id}.json"
        if p.parent.resolve() != rel_dir.resolve() or not _regular_file(p):
            return Verdict(False, f"no release record {release_id!r}")
        rec = load(p)
        if rec.get("id") != release_id:
            return Verdict(False, f"the record in {p.name} names a different id")
        return verify(rec, now)
    except Exception as exc:
        return Verdict(False, f"release {release_id!r} could not be read ({type(exc).__name__}); refused")


def release_ids() -> list:
    """The ids of the record files in RELEASE_DIR (sorted; links and odd names skipped)."""
    rel_dir = pathlib.Path(RELEASE_DIR)
    if not rel_dir.is_dir() or rel_dir.is_symlink():
        return []
    return sorted(p.stem for p in rel_dir.glob("*.json") if _safe_name(p.stem) and _regular_file(p))


def _plain_path(path) -> Optional[str]:
    """`path` as a repository-relative POSIX path, or None when it is absolute, escapes, or is not normalised."""
    if not isinstance(path, str) or not path or "\\" in path or "\0" in path:
        return None
    pp = pathlib.PurePosixPath(path)
    if pp.is_absolute() or any(part in ("", ".", "..") for part in path.split("/")):
        return None
    return pp.as_posix()


def excluded_by(record: dict, path: str) -> Optional[str]:
    """The `excluded` glob (or the default journal glob) that matches `path`, matched against the whole path and its
    file name (so `*` also crosses folders: over-matching withholds, it never releases)."""
    globs = record.get("excluded")
    if not isinstance(globs, list):
        globs = list(DEFAULT_EXCLUDED)
    name = path.rsplit("/", 1)[-1]
    for g in globs:
        if isinstance(g, str) and (fnmatch.fnmatchcase(path, g) or fnmatch.fnmatchcase(name, g)):
            return g
    return None


def covers(path: str, sha256: str, now: Optional[_dt.datetime] = None) -> Optional[Verdict]:
    """The verified release whose `files` list `path` (repository-relative, POSIX) with exactly this `sha256` and
    whose `excluded` globs don't match it, or None."""
    try:
        p = _plain_path(path)
        if p is None or not isinstance(sha256, str) or not re.fullmatch(r"[0-9a-f]{64}", sha256):
            return None
        for rid in release_ids():
            v = check(rid, now)
            if not v.ok:
                continue
            listed = any(isinstance(f, dict) and f.get("path") == p and f.get("sha256") == sha256
                         for f in v.record["files"])
            if listed and excluded_by(v.record, p) is None:
                return v
        return None
    except Exception:
        return None


# -- the command ------------------------------------------------------------------------------------------------------
def _terms(rec: dict) -> str:
    return (f"recipients={len(rec.get('recipients') or [])} publication={rec.get('publication')!r} "
            f"expires={rec.get('expires')} files={len(rec.get('files') or [])}")


def _print(v: Verdict, label: str) -> None:
    print(f"{'VERIFIED' if v.ok else 'REFUSED '}  {label}  {v.reason}")
    if v.ok:
        print(f"          {_terms(v.record)}")


def main(argv: Optional[list] = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m baseagent.analytics.releases",
                                 description="Check release records (read-only; prints verdicts, never file contents).")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list", help="every record in references/releases/ and its verdict")
    sub.add_parser("check", help="verify references/releases/ID.json").add_argument("id")
    sub.add_parser("verify", help="verify a record file").add_argument("file")
    cv = sub.add_parser("covers", help="the verified release that covers a repository file")
    cv.add_argument("path", help="repository-relative path")
    cv.add_argument("--sha256", help="the file's sha256 (default: hash the file; its bytes are not printed)")
    args = ap.parse_args(argv)
    if args.cmd == "list":
        ids = release_ids()
        for rid in ids:
            _print(check(rid), rid)
        if not ids:
            print(f"no release records in {RELEASE_DIR}")
        return 0
    if args.cmd == "check":
        v = check(args.id)
        _print(v, args.id)
        return 0 if v.ok else 1
    if args.cmd == "verify":
        try:
            v = verify(load(args.file))
        except (OSError, ValueError) as exc:
            v = Verdict(False, f"unreadable record file ({type(exc).__name__})")
        _print(v, args.file)
        return 0 if v.ok else 1
    rel = _plain_path(args.path)
    if rel is None:
        print("REFUSED   the path must be repository-relative and normalised (no '..', no leading '/')")
        return 1
    digest = (args.sha256 or "").lower()
    if not digest:
        target = REPO / rel
        if not _regular_file(target):
            print(f"REFUSED   {rel} is not a regular file in the repository")
            return 1
        h = hashlib.sha256()
        with open(target, "rb") as fh:
            for chunk in iter(lambda: fh.read(1 << 20), b""):
                h.update(chunk)
        digest = h.hexdigest()
    v = covers(rel, digest)
    if v is None:
        print(f"NOT COVERED  {rel}  sha256={digest}")
        return 1
    print(f"COVERED   {rel}  sha256={digest}  by release {v.record['id']!r}")
    print(f"          {_terms(v.record)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
