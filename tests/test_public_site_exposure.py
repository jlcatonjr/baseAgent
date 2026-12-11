"""The public documentation site names no people, internal paths or decision ids (P09; @security 2026-11-16T21:40:02Z).

The site is built from `docs_src/`, files it includes verbatim and docstrings. This gate scans EVERY text file of the
built site (HTML, the search index, `explorer/api.json`, JavaScript, `references.bib`, ...) for:

- the names of the people behind rulings and code, first names and surnames alike: `Jim`, `John`, `Kevin`, `Vallier`,
  `Schuler` (roles only, everywhere: operator ruling of 2026-11-17);
- internal paths: `Projects/`, `tmp/`, `.claude/`, `references/handoffs`, `workSummaries/`;
- decision ids (`D9`, `D63`, ...);
- home directories (`/Users/<name>/`, `/home/<name>/`) and the current OS user name, read at run time with
  `getpass.getuser()` (Rule S-8: no tracked file names a user; generic CI accounts such as `runner` are not names).

Exceptions are exact strings in `docs_hooks/public_exposure_allow.txt`, each scoped to files and citing the
`references/security-decisions.log.csv` row that approved it; a hit is excused only inside such a string.

Fail-closed: a failed build fails the test (never a skip), and so does a scan of zero files, a text file that does not
decode, or a scan that did not cover `search/search_index.json` and the generated public changelog page.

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

# KEEP IN STEP with _ROLES, _INTERNAL and _DECISION in scripts/build_api_site.py, which write the public changelog
# edition: every name denied here has a role there (test_changelog_roles_cover_every_denied_name checks it).
PATTERNS = {
    "name: Jim": r"\bJim\b",
    "name: John": r"\bJohn\b",
    "name: Kevin": r"\bKevin\b",
    "name: Vallier": r"\bVallier\b",
    "name: Schuler": r"\bSchuler\b",
    "path: Projects-private/": r"Projects-private/",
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
# Only the generated public changelog carries this (scripts/build_api_site.py PUBLIC_CHANGELOG_MARKER; checked equal).
CHANGELOG_MARKER = "<!-- baseagent-public-changelog-edition (P09) -->"
# Text files the site ships: one that does not decode as UTF-8 is a finding, never a silent skip.
TEXT_SUFFIXES = {".html", ".htm", ".json", ".js", ".mjs", ".bib", ".txt", ".xml", ".css", ".md", ".wit", ".svg",
                 ".map", ".csv", ".py"}


def os_user() -> str | None:
    """The OS user name read at run time, or None when it is a generic service account (not a person's name)."""
    user = getpass.getuser()
    return user if user and len(user) >= 3 and user.lower() not in GENERIC_ACCOUNTS else None


def patterns() -> dict[str, re.Pattern]:
    pats = {k: re.compile(v) for k, v in PATTERNS.items()}
    if os_user():
        pats["OS user name"] = re.compile(rf"\b{re.escape(os_user())}\b")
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
        rel = p.relative_to(site).as_posix()
        try:
            text = p.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            if p.suffix.lower() in TEXT_SUFFIXES:     # a text file the gate cannot read is not a pass
                findings.append(f"undecodable text file (not scanned): {rel}")
            continue                                 # true binaries: images, fonts, sitemap.xml.gz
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
    return check_scanned(site, allow)[1]


def check_scanned(site: pathlib.Path, allow: list[Allow] | None = None) -> tuple[set[str], list[str]]:
    """The files scanned and all problems, from one scan."""
    allow = load_allow() if allow is None else allow
    scanned, findings = scan(site, allow)
    problems = []
    if not scanned:
        problems.append(f"scanned zero files under {site}: the build produced nothing to check")
    problems += [f"not scanned (missing from the build): {r}" for r in REQUIRED if r not in scanned]
    log = site / "changelog" / "index.html"
    if log.is_file() and CHANGELOG_MARKER not in log.read_text(encoding="utf-8"):
        problems.append("changelog/index.html is not the generated public edition")
    return scanned, problems + findings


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
    (root / "changelog" / "index.html").write_text(f"{CHANGELOG_MARKER}<p>changes</p>", encoding="utf-8")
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
    ("<p>Kevin Vallier (2021) argues</p>", True),
    ("<p>ported from Vallier's simulation</p>", True),
    ("<p>Schuler's continuous-effort baseline</p>", True),
    ("<p>the Experiment 1 PI's renderer</p>", False),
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
    if os_user():
        site = _fake_site(tmp_path / "user", page=f"<p>run by {os_user()} today</p>")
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
    if os_user():
        for f in (pathlib.Path(__file__), ALLOW_FILE):
            assert os_user() not in f.read_text(encoding="utf-8"), f"{f.name} names the OS user"


def test_an_undecodable_text_file_is_a_finding_and_a_binary_is_skipped(tmp_path):
    site = _fake_site(tmp_path / "site")
    (site / "logo.png").write_bytes(b"\x89PNG\r\n\x1a\n\xff\xfe")
    assert check(site, allow=[]) == []
    (site / "page.html").write_bytes(b"<p>caf\xe9 Jim</p>")       # Latin-1, not UTF-8: unreadable, so not passed
    problems = check(site, allow=[])
    assert problems == ["undecodable text file (not scanned): page.html"]


def _build_api_site():
    sys.path.insert(0, str(ROOT / "scripts"))
    try:
        import build_api_site
    finally:
        sys.path.pop(0)
    return build_api_site


def test_changelog_roles_cover_every_denied_name():
    """The public changelog's name-to-role table and this gate's denylist stay in step."""
    b = _build_api_site()
    assert b.PUBLIC_CHANGELOG_MARKER == CHANGELOG_MARKER
    assert CHANGELOG_MARKER in b.render_public_changelog()
    for label, rx in PATTERNS.items():
        if not label.startswith("name: "):
            continue
        name = label.removeprefix("name: ")
        for text in (f"decided by {name} on 1 May.", f"{name}'s rule holds.", f"(Kevin and {name})"):
            for pat, repl in b._ROLES:
                text = b._sub(pat, repl, text)
            assert not re.search(rx, text), f"{name}: the public changelog would keep it: {text!r}"


def test_public_changelog_keeps_no_internal_path():
    """Every internal path the site-wide denylist names, and every repository `references/` path (pin evidence,
    releases, bridges, handoffs), is stripped from the public changelog; `_INTERNAL` covers at least the denylist."""
    b = _build_api_site()
    text = b.render_public_changelog()
    for label, rx in PATTERNS.items():
        if label.startswith("path: "):
            assert not re.search(rx, text), f"the public changelog keeps a {label} path"
    left = re.findall(r"[\w./-]*references/[\w./*{},-]*", text)
    assert not left, f"the public changelog keeps repository references/ paths: {sorted(set(left))[:5]}"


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
    allow = load_allow()
    unapproved = unapproved_entries(allow, security_rows())
    scanned, problems = check_scanned(site, allow) if site.is_dir() else (set(), [f"no built site at {site}"])
    problems = unapproved + problems
    for p in problems:
        print(p, file=sys.stderr)
    if problems:
        print(f"public-site exposure gate: FAIL ({len(problems)} problems)", file=sys.stderr)
        return 1
    print(f"public-site exposure gate: PASS ({len(scanned)} files scanned)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
