#!/usr/bin/env python3
# Lifecycle: UTILITY. Created: 2026-10-07. Vendored verbatim from mathAgents v0.2.7 (05a7f37)
# (scripts/lib/agentteams_provenance.py); the mathagents wheel does not ship it, and scripts/lib/
# mirrors its upstream path. Re-copy on each mathagents pin bump (docs/mathagents-integration-startup.md). In baseAgent
# it guards `mathagents sync` (the docstring's refresh_agent_surfaces.sh is mathAgents' own render script). A local
# agentteams snapshot is refused unless MATHAGENTS_ALLOW_AGENTTEAMS_SNAPSHOT=1 (CA-034).
"""Print, and check, the agentteams code a render is about to run (refresh_agent_surfaces.sh, before step 1).

researchteam drives the first `agentteams` on PATH. Which code that is depends on how it was installed (PEP 610
direct_url.json): an EDITABLE install runs a source checkout, which on this workspace is shared and switched
between branches by other sessions; a VCS install is pinned to a commit; a non-editable install from a local folder
is a frozen snapshot of whatever that folder held at install time. A render must run reviewed code, so:
  editable          refused unless the checkout's HEAD is on its origin/main and the imported package directory has no
                    uncommitted or untracked sources (bytecode caches excepted);
  vcs / released    passes, naming the source and commit or version;
  local snapshot    refused unless MATHAGENTS_ALLOW_AGENTTEAMS_SNAPSHOT=1: it cannot be verified after the fact, and
                    a stale snapshot (researchteam/.venv at 5090eb0, from before agentteams PR #106) is what dropped
                    the adopted routing rows in v0.2.6's render (CA-033, reproduced by agentteams-a9).

Two stages: run by any Python, it finds the interpreter the `agentteams` launcher uses (a direct shebang, an
`#!/usr/bin/env python3` shebang, or pip's `#!/bin/sh` trampoline for long interpreter paths) and re-runs itself
there with --inner, so the install it inspects is the one the launcher imports.
Exit 0 = OK to render; 1 = refused; 127 = agentteams not installed.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

TAG = "agentteams_provenance"


def launcher_interpreter(exe: str) -> str | None:
    """The interpreter `exe` runs under, from its shebang (direct, env-style) or pip's /bin/sh trampoline."""
    try:
        head = Path(exe).read_text(encoding="utf-8", errors="replace").splitlines()[:3]
    except OSError:
        return None
    if not head or not head[0].startswith("#!"):
        return None
    parts = head[0][2:].strip().split()
    if not parts:
        return None
    if Path(parts[0]).name == "env":
        args = [a for a in parts[1:] if not a.startswith("-")]
        return shutil.which(args[0]) if args else None
    if Path(parts[0]).name in ("sh", "bash") and len(head) > 1:  # pip: '''exec' "/long/path/python" "$0" "$@"
        # a quoted interpreter path may contain spaces; an unquoted one stops at the first space (and then fails
        # the os.access check below: a refusal, never a wrong interpreter)
        m = re.search(r"exec'?\s+(?:\"([^\"]+)\"|(\S+))\s+\"\$0\"", head[1])
        return (m.group(1) or m.group(2)) if m else None
    return parts[0]


def git(repo: Path, *args: str) -> subprocess.CompletedProcess:
    try:
        return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True)
    except OSError as exc:  # git missing: a failure the caller refuses on, never a pass
        return subprocess.CompletedProcess(["git", *args], 127, "", str(exc))


def refuse(msg: str) -> int:
    print(f"{TAG}: REFUSED: {msg}", file=sys.stderr)
    return 1


def inner(exe: str) -> int:
    """Run under the launcher's interpreter: classify the install and check an editable checkout."""
    from importlib import metadata
    from urllib.parse import unquote, urlparse
    try:
        dist = metadata.distribution("agentteams")
        direct = json.loads(dist.read_text("direct_url.json") or "{}")
    except metadata.PackageNotFoundError:
        dist, direct = None, {"dir_info": {"editable": True}}  # a bare source tree on sys.path: check it as editable
    except (OSError, ValueError) as exc:
        return refuse(f"cannot read the agentteams install record ({exc})")
    if not isinstance(direct, dict):
        return refuse("the agentteams install record (direct_url.json) is not an object")
    url = direct.get("url", "")
    try:
        import agentteams
    except ImportError as exc:
        return refuse(f"agentteams cannot be imported ({exc})")
    imported = Path(agentteams.__file__).resolve()
    editable = bool(direct.get("dir_info", {}).get("editable"))
    if dist is not None and not editable:  # the code that runs must be the install judged, not a shadowing copy
        owned = {Path(str(dist.locate_file(f))).resolve() for f in (dist.files or [])}
        if imported not in owned:
            return refuse(f"the agentteams that Python imports ({imported.parent}) is not the installed copy the record "
                          "describes (a checkout earlier on sys.path shadows it)")
    if direct.get("vcs_info", {}).get("commit_id"):
        print(f"{TAG}: agentteams ({exe}) is a VCS install of {url} @ {direct['vcs_info']['commit_id'][:12]}")
        return 0
    if not editable:
        if url.startswith("file:"):
            print(f"{TAG}: agentteams ({exe}) is a non-editable snapshot of {unquote(urlparse(url).path)}")
            if os.environ.get("MATHAGENTS_ALLOW_AGENTTEAMS_SNAPSHOT") != "1":
                return refuse("a local-folder snapshot cannot be verified (a stale one dropped the adopted routing rows "
                              "in v0.2.6, CA-033); use an editable checkout on main or a VCS install pinned to a commit "
                              "on main, or set MATHAGENTS_ALLOW_AGENTTEAMS_SNAPSHOT=1 to accept it knowingly")
            print(f"{TAG}: WARNING: accepting an unverifiable local snapshot (MATHAGENTS_ALLOW_AGENTTEAMS_SNAPSHOT=1)",
                  file=sys.stderr)
        else:
            print(f"{TAG}: agentteams ({exe}) is a released package, version {dist.version if dist else '?'}")
        return 0
    pkg = imported.parent  # the directory actually imported (handles a src/ layout)
    if url.startswith("file:"):
        src = Path(unquote(urlparse(url).path)).resolve()
        if src != pkg and src not in pkg.parents:
            return refuse(f"the agentteams that Python imports ({pkg}) is outside the editable checkout {src}")
    top = git(pkg, "rev-parse", "--show-toplevel")
    if top.returncode != 0:
        return refuse(f"the editable agentteams at {pkg} is not in a git checkout")
    repo = Path(top.stdout.strip())
    head, branch = git(repo, "rev-parse", "HEAD"), git(repo, "rev-parse", "--abbrev-ref", "HEAD")
    if head.returncode != 0:
        return refuse(f"cannot read HEAD of {repo}")
    sha, name = head.stdout.strip(), branch.stdout.strip() or "?"
    print(f"{TAG}: agentteams ({exe}) is an editable checkout {repo}, branch {name}, commit {sha[:12]}")
    anc = git(repo, "merge-base", "--is-ancestor", sha, "origin/main")
    if anc.returncode != 0:
        return refuse(f"commit {sha[:12]} (branch {name}) is not on origin/main (or origin/main is missing); render only "
                      "merged agentteams: check out main there, or fetch if origin/main is stale")
    status = git(repo, "status", "--porcelain", "--", str(pkg))
    if status.returncode != 0:
        return refuse(f"git status failed in {repo}: {status.stderr.strip()[:200]}")
    dirty = [ln for ln in status.stdout.splitlines() if not re.search(r"(__pycache__/|\.pyc$)", ln)]
    if dirty:
        return refuse(f"uncommitted or untracked agentteams sources in {pkg}: {', '.join(d[3:] for d in dirty[:5])}")
    return 0


def main(argv: list[str]) -> int:
    if len(argv) == 2 and argv[0] == "--inner":
        return inner(argv[1])
    if len(argv) == 2 and argv[0] == "--interpreter-of":
        # The interpreter a CLI's launcher runs under, so a caller imports the same install the CLI runs
        # (a bare `python3` on PATH may be another environment without it).
        exe = shutil.which(argv[1])
        py = launcher_interpreter(exe) if exe else None
        if not py or not os.access(py, os.X_OK):
            print(f"{TAG}: cannot determine the interpreter of {argv[1]}", file=sys.stderr)
            return 127
        print(py)
        return 0
    exe = shutil.which("agentteams")
    if not exe:
        print(f"{TAG}: agentteams is not installed", file=sys.stderr)
        return 127
    py = launcher_interpreter(exe)
    if not py or not os.access(py, os.X_OK):
        return refuse(f"cannot determine the interpreter of {exe} (shebang not understood)")
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    return subprocess.run([py, str(Path(__file__).resolve()), "--inner", exe], env=env).returncode


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
