"""``check_manifest_archive.py [--base <git ref>]``: the S0 manifest archive is append-only (contract 13.12;
@security condition 6 on plan row S2qa).

Compares the tracked files between *base* (default ``HEAD^1``: on a pull request's merge commit, the base branch;
on a push to ``main``, the previous ``main``) and ``HEAD``. Exit 1 when any file under a ``manifests/S0/`` folder
was modified, deleted, renamed or had its type changed, or when an added file there is not named
``sha256-<64 lower-case hex>.json`` or its bytes do not hash to that name. Exit 0 otherwise, 2 on a usage error or
when git cannot answer. Read-only.
"""
from __future__ import annotations

import hashlib
import re
import subprocess
import sys

ARCHIVE_DIR = re.compile(r"(?:^|/)manifests/S0/")
# The SHA-256 pattern repeats survey_gates.ARCHIVE_SHA on purpose: CI runs this file with python -I, standalone,
# so it imports nothing from the survey toolkit.
ARCHIVE_NAME = re.compile(r"(?:.*/)?manifests/S0/sha256-([0-9a-f]{64})\.json")
USAGE = "usage: check_manifest_archive.py [--base <git ref>]"


def _git(*args: str) -> bytes:
    return subprocess.run(["git", *args], check=True, capture_output=True).stdout


def changes(base: str) -> list:
    """``[(status letter, path)]`` of the tracked changes from *base* to HEAD; a rename gives its old path as a
    deletion and its new path as an addition."""
    out = _git("diff", "--no-renames", "--name-status", "-z", base, "HEAD", "--")
    parts = out.split(b"\0")
    found = []
    for i in range(0, len(parts) - 1, 2):
        found.append((parts[i].decode("ascii")[:1], parts[i + 1].decode("utf-8", "surrogateescape")))
    return found


def problems(base: str) -> list:
    bad = []
    for status, path in changes(base):
        if not ARCHIVE_DIR.search(path):
            continue
        if status != "A":
            bad.append(f"{path}: {status} (an archive file is never modified or deleted)")
            continue
        m = ARCHIVE_NAME.fullmatch(path)
        if m is None:
            bad.append(f"{path}: not named sha256-<64 lower-case hex>.json")
            continue
        if hashlib.sha256(_git("show", f"HEAD:{path}")).hexdigest() != m.group(1):
            bad.append(f"{path}: its bytes do not hash to its name")
    return bad


def main(argv=None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    base = "HEAD^1"
    if args:
        if len(args) != 2 or args[0] != "--base" or not args[1] or args[1].startswith("-"):
            print(USAGE, file=sys.stderr)
            return 2
        base = args[1]
    try:
        bad = problems(base)
    except (subprocess.CalledProcessError, OSError) as exc:
        print(f"error: git cannot compare {base} with HEAD: {type(exc).__name__}", file=sys.stderr)
        return 2
    for line in bad:
        print(f"[manifest-archive] {line}")
    if bad:
        print("REFUSED: the S0 manifest archive is append-only (13.12)")
        return 1
    print("manifest archive: append-only")
    return 0


if __name__ == "__main__":
    sys.exit(main())
