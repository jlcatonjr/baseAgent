"""The public documentation site names no people, internal paths or decision ids (P09; @security 2026-11-16T21:40:02Z).

The site is built from `docs_src/`, files it includes verbatim and docstrings. This gate scans EVERY text file of the
built site (HTML, the search index, `explorer/api.json`, JavaScript, `references.bib`, ...) for:

- first names behind rulings: `Jim`, `John`, and `Kevin` not followed by `Vallier` (scholarly citations stay);
- internal paths: `Projects/`, `tmp/`, `.claude/`, `references/handoffs`, `workSummaries/`;
- decision ids (`D9`, `D63`, ...);
- home directories (`/Users/<name>/`, `/home/<name>/`) and the current OS user name, read at run time with
  `getpass.getuser()` (Rule S-8: no tracked file names a user; generic CI accounts such as `runner` are not names).

Exceptions are exact strings in `docs_hooks/public_exposure_allow.txt`, each scoped to files and citing the
`references/security-decisions.log.csv` row that approved it; a hit is excused only inside such a string.

Fail-closed: a failed build fails the test (never a skip), and so does a scan of zero files or one that did not cover
`search/search_index.json` and the generated public changelog page.

Two ways to run it:

- `pytest tests/test_public_site_exposure.py` builds the site with `mkdocs build --strict` into a temporary folder.
  mkdocs comes from this interpreter, `mkdocs` on PATH, or `BASEAGENT_MKDOCS_PYTHON` (an interpreter that has it).
  Only when none has mkdocs is the build test skipped (tests.yml's environment), unless
  `BASEAGENT_REQUIRE_SITE_BUILD=1`, which turns that skip into a failure. The other tests need no mkdocs.
- `python tests/test_public_site_exposure.py <site_dir>` scans an already-built site and exits 1 on any finding.
  `.github/workflows/docs.yml` runs this on the exact `_site` it deploys (stdlib only, so the hash-locked docs
  requirements need no pytest).
"""
from __future__ import annotations

import csv
import fnmatch
import getpass
import importlib.util
import os
import pathlib
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass

try:
    import pytest
except ImportError:          # script mode in docs.yml: no pytest there
    pytest = None

ROOT = pathlib.Path(__file__).resolve().parents[1]
ALLOW_FILE = ROOT / "docs_hooks" / "public_exposure_allow.txt"
SECURITY_LOG = ROOT / "references" / "security-decisions.log.csv"

PATTERNS = {
    "name: Jim": r"\bJim\b",
    "name: John": r"\bJohn\b",
    "name: Kevin": r"\bKevin\b(?!\s+Vallier)",
    "path: Projects/": r"Projects/",
    "path: tmp/": r"(?<![\w-])tmp/",
    "path: .claude/": r"\.claude/",
    "path: references/handoffs": r"references/handoffs",
    "path: workSummaries/": r"workSummaries/",
    "decision id": r"\bD\d{1,3}\b",
    "home directory": r"/(?:Users|home)/[^/\s\"'<>]+/",
}
# Service accounts CI runs as: not a person's name, and common words ("runner") the site uses.
GENERIC_ACCOUNTS = {"runner", "root", "ubuntu", "user", "admin", "vscode", "codespace", "nobody", "github", "ci"}
# Files every scan must have covered (the search index carries every page's text; the changelog page is generated).
REQUIRED = ("search/search_index.json", "changelog/index.html")
CHANGELOG_MARKER = "public edition of the repository"


def patterns() -> dict[str, re.Pattern]:
    pats = {k: re.compile(v) for k, v in PATTERNS.items()}
    user = getpass.getuser()
    if user and len(user) >= 3 and user.lower() not in GENERIC_ACCOUNTS:
        pats["OS user name"] = re.compile(rf"\b{re.escape(user)}\b")
    return pats


@dataclass(frozen=True)
class Allow:
    globs: tuple[str, ...]
    text: str
    row: str
    reason: str


def load_allow(path: pathlib.Path = ALLOW_FILE) -> list[Allow]:
    """Parse the exception list; a malformed entry (or one with no row or reason) raises ValueError."""
    out = []
    for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        parts = [p.strip() for p in line.split(" | ")]
        if len(parts) != 4 or not all(parts):
            raise ValueError(f"{path.name}:{n}: expected '<files> | <exact string> | <security-log row> | <reason>'")
        globs = tuple(g.strip() for g in parts[0].split(",") if g.strip())
        out.append(Allow(globs, parts[1], parts[2], parts[3]))
    return out


def security_rows(path: pathlib.Path = SECURITY_LOG) -> set[str]:
    with path.open(encoding="utf-8", newline="") as fh:
        return {row["timestamp"] for row in csv.DictReader(fh) if row.get("timestamp")}


def unapproved_entries(allow: list[Allow], rows: set[str]) -> list[str]:
    return [f"{a.text!r} cites {a.row!r}, which is not a row of {SECURITY_LOG.name}" for a in allow if a.row not in rows]


def scan(site: pathlib.Path, allow: list[Allow]) -> tuple[set[str], list[str]]:
    """Every text file under `site`: (the files scanned, the findings not excused by `allow`)."""
    pats, scanned, findings = patterns(), set(), []
    for p in sorted(site.rglob("*")):
        if not p.is_file():
            continue
        try:
            text = p.read_text(encoding="utf-8")
        except UnicodeDecodeError:          # images, fonts, sitemap.xml.gz
            continue
        rel = p.relative_to(site).as_posix()
        scanned.add(rel)
        spans = [(m.start(), m.end()) for a in allow if any(fnmatch.fnmatch(rel, g) for g in a.globs)
                 for m in re.finditer(re.escape(a.text), text)]
        for label, rx in pats.items():
            for m in rx.finditer(text):
                if any(s <= m.start() and m.end() <= e for s, e in spans):
                    continue
                ctx = text[max(0, m.start() - 50):m.end() + 50].replace("\n", " ")
                findings.append(f"{label}: {rel}: ...{ctx}...")
    return scanned, findings


def check(site: pathlib.Path, allow: list[Allow] | None = None) -> list[str]:
    """All problems with a built site; empty means the gate passes."""
    allow = load_allow() if allow is None else allow
    scanned, findings = scan(site, allow)
    problems = []
    if not scanned:
        problems.append(f"scanned zero files under {site}: the build produced nothing to check")
    problems += [f"not scanned (missing from the build): {r}" for r in REQUIRED if r not in scanned]
    log = site / "changelog" / "index.html"
    if log.is_file() and CHANGELOG_MARKER not in log.read_text(encoding="utf-8"):
        problems.append("changelog/index.html is not the generated public edition")
    return problems + findings


def _mkdocs() -> list[str] | None:
    if os.environ.get("BASEAGENT_MKDOCS_PYTHON"):
        return [os.environ["BASEAGENT_MKDOCS_PYTHON"], "-m", "mkdocs"]
    if importlib.util.find_spec("mkdocs") is not None:
        return [sys.executable, "-m", "mkdocs"]
    exe = shutil.which("mkdocs")
    return [exe] if exe else None


# ---------------------------------------------------------------------------------------------------------------
# pytest
# ---------------------------------------------------------------------------------------------------------------

def _fake_site(root: pathlib.Path, page: str = "<p>nothing to see</p>") -> pathlib.Path:
    (root / "search").mkdir(parents=True)
    (root / "changelog").mkdir()
    (root / "search" / "search_index.json").write_text('{"docs": []}', encoding="utf-8")
    (root / "changelog" / "index.html").write_text(f"<p>The {CHANGELOG_MARKER}'s file.</p>", encoding="utf-8")
    (root / "index.html").write_text(page, encoding="utf-8")
    return root


def test_built_site_has_no_exposure(tmp_path):
    cmd = _mkdocs()
    if cmd is None:
        if os.environ.get("BASEAGENT_REQUIRE_SITE_BUILD"):
            pytest.fail("BASEAGENT_REQUIRE_SITE_BUILD is set but no interpreter here has mkdocs")
        pytest.skip("mkdocs is not installed here; docs.yml runs this gate fail-closed on the site it deploys")
    site = tmp_path / "site"
    r = subprocess.run(cmd + ["build", "--strict", "--site-dir", str(site)], cwd=ROOT, capture_output=True, text=True)
    assert r.returncode == 0, f"mkdocs build --strict failed, so the gate fails:\n{r.stdout}\n{r.stderr}"
    problems = check(site)
    assert not problems, "the public site exposes:\n" + "\n".join(problems)


def test_scanning_zero_files_fails(tmp_path):
    problems = check(tmp_path, allow=[])
    assert any("scanned zero files" in p for p in problems)


def test_a_site_without_the_search_index_or_the_public_changelog_fails(tmp_path):
    site = _fake_site(tmp_path / "site")
    assert check(site, allow=[]) == []
    (site / "search" / "search_index.json").unlink()
    (site / "changelog" / "index.html").write_text("<p>the raw changelog</p>", encoding="utf-8")
    problems = check(site, allow=[])
    assert any("search/search_index.json" in p for p in problems)
    assert any("not the generated public edition" in p for p in problems)


@pytest.mark.parametrize("text, caught", [
    ("<p>decided by Jim on 16 November</p>", True),
    ("<p>John and Kevin release the results</p>", True),
    ("<p>Kevin's design</p>", True),
    ("<p>Kevin Vallier (2021) argues</p>", False),
    ("<code>Projects/AgenticCapital/x.md</code>", True),
    ("plan tmp/by-week/2026-W47/x.md", True),
    ("the skill .claude/skills/x", True),
    ("see references/handoffs/to-x", True),
    ("workSummaries/daily/x.md", True),
    ("(decision D25)", True),
    ("the D3 template", True),
    ("<p>a plain sentence about agents and markets</p>", False),
]) if pytest else (lambda f: f)
def test_the_scan_catches_each_pattern(tmp_path, text, caught):
    site = _fake_site(tmp_path / "site", page=text)
    assert bool(check(site, allow=[])) is caught, check(site, allow=[])


def test_the_scan_catches_home_directories_and_the_os_user(tmp_path):
    name = "x" + "q" * 6     # built at run time: no literal user name in this file (Rule S-8)
    for page in (f"/Users/{name}/src/a.py", f"/home/{name}/a.py"):
        site = _fake_site(tmp_path / name / str(len(page)), page=page)
        assert any(p.startswith("home directory") for p in check(site, allow=[])), page
    user = getpass.getuser()
    if user and len(user) >= 3 and user.lower() not in GENERIC_ACCOUNTS:
        site = _fake_site(tmp_path / "user", page=f"<p>run by {user} today</p>")
        assert any(p.startswith("OS user name") for p in check(site, allow=[]))


def test_an_exception_excuses_only_its_exact_string_in_its_files(tmp_path):
    site = _fake_site(tmp_path / "site", page="<p>the D3 template</p><p>decision D25</p>")
    allow = [Allow(("index.html",), "D3 template", "row", "library")]
    problems = check(site, allow=allow)
    assert len(problems) == 1 and "D25" in problems[0]
    assert len(check(site, allow=[Allow(("other.html",), "D3 template", "row", "library")])) == 2


def test_every_exception_cites_an_existing_security_log_row(tmp_path):
    allow = load_allow()
    assert allow, "the exception list parsed to nothing: the format is broken"
    assert not unapproved_entries(allow, security_rows())
    bad = tmp_path / "allow.txt"
    bad.write_text("index.html | D3 template | 2000-01-01T00:00:00Z | library\n", encoding="utf-8")
    assert unapproved_entries(load_allow(bad), security_rows())
    bad.write_text("index.html | D3 template |  | library\n", encoding="utf-8")
    with pytest.raises(ValueError):
        load_allow(bad)


def test_this_gate_names_no_user_and_no_home_directory():
    """Rule S-8 for the gate's own tracked files: patterns and run-time values only."""
    own = pathlib.Path(__file__).read_text(encoding="utf-8")
    assert not re.search(r"/(?:Users|home)/[A-Za-z0-9._-]+/", own)
    user = getpass.getuser()
    if user and len(user) >= 3 and user.lower() not in GENERIC_ACCOUNTS:
        for f in (pathlib.Path(__file__), ALLOW_FILE):
            assert user not in f.read_text(encoding="utf-8"), f"{f.name} names the OS user"


def test_the_hook_strips_bib_source_lines_after_the_build(tmp_path):
    spec = importlib.util.spec_from_file_location("strip_hook", ROOT / "docs_hooks" / "strip_source_comments.py")
    hook = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(hook)
    (tmp_path / "references.bib").write_text("% source: x/references/bibliography.bib\n@book{k, title={T}}\n",
                                             encoding="utf-8")
    hook.on_post_build({"site_dir": str(tmp_path)})
    assert (tmp_path / "references.bib").read_text(encoding="utf-8") == "@book{k, title={T}}\n"
    assert hook.on_page_content("a <!-- source: Jim, x -->b", None, None, None) == "ab"


# ---------------------------------------------------------------------------------------------------------------
# script mode (docs.yml)
# ---------------------------------------------------------------------------------------------------------------

def main(argv: list[str]) -> int:
    if len(argv) != 1:
        print("usage: python tests/test_public_site_exposure.py <built site dir>", file=sys.stderr)
        return 2
    site = pathlib.Path(argv[0])
    unapproved = unapproved_entries(load_allow(), security_rows())
    problems = unapproved + (check(site) if site.is_dir() else [f"no built site at {site}"])
    for p in problems:
        print(p, file=sys.stderr)
    if problems:
        print(f"public-site exposure gate: FAIL ({len(problems)} problems)", file=sys.stderr)
        return 1
    print(f"public-site exposure gate: PASS ({len(scan(site, load_allow())[0])} files scanned)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
