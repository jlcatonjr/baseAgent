"""The harness-novelty reports' imported tables (Projects/AgenticCapital/paper/harness-novelty-2026-11-26/).

`build_tables.py` fills marked blocks of the two Markdown reports from features.csv, feature-security.csv and the
project's term register. These tests keep the committed reports equal to their sources, and check that a malformed
block stops the tool before it writes anything.
"""
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
FOLDER = ROOT / "Projects" / "AgenticCapital" / "paper" / "harness-novelty-2026-11-26"
TOOL = FOLDER / "build_tables.py"
REPORTS = ("novel-contributions-report.md", "feature-security-report.md")


def run(*args, cwd=FOLDER):
    return subprocess.run([sys.executable, str(TOOL), *args], cwd=cwd, capture_output=True, text=True)


@pytest.mark.parametrize("report", REPORTS)
def test_committed_tables_match_their_sources(report):
    done = run("--check", report)
    assert done.returncode == 0, done.stdout + done.stderr
    assert "current" in done.stdout


@pytest.fixture()
def copy(tmp_path):
    """A scratch copy of the folder and the register, at the same relative paths, inside a stand-in repository."""
    (tmp_path / ".git").mkdir()
    folder = tmp_path / "Projects" / "AgenticCapital" / "paper" / "harness-novelty-2026-11-26"
    shutil.copytree(FOLDER, folder)
    shutil.copytree(ROOT / "Projects" / "AgenticCapital" / "terminology",
                    tmp_path / "Projects" / "AgenticCapital" / "terminology")
    return folder


def edit(folder, old, new, report="feature-security-report.md"):
    path = folder / report
    text = path.read_text(encoding="utf-8")
    assert text.count(old) >= 1, old
    path.write_text(text.replace(old, new, 1), encoding="utf-8")
    return path


def test_a_stale_table_is_reported_and_rewritten(copy):
    path = edit(copy, "| 1 | Each trader", "| 1 | EDITED BY HAND Each trader")
    assert run("--check", path.name, cwd=copy).returncode == 1
    assert run(path.name, cwd=copy).returncode == 0
    assert "EDITED BY HAND" not in path.read_text(encoding="utf-8")
    assert run("--check", path.name, cwd=copy).returncode == 0


@pytest.mark.parametrize("old,new,message", [
    ("<!-- /import -->", "", "every block needs one opener line and one closer"),      # an unclosed block
    (" | where: integrated=Yes", " | wehre: integrated=Yes", "unknown option 'wehre'"),  # a mistyped key
    ("columns: id,feature,mechanism,pola_role", "columns: id,feature,mechanism,nope", "unknown column nope"),
    ("ids: least-authority,", "ids: no-such-term,", "unknown term no-such-term"),
    ("import: feature-security.csv | columns: id,files", "import: ../../../../../outside.csv | columns: id,files",
     "outside the repository"),
])
def test_a_malformed_block_stops_before_anything_is_written(copy, old, new, message):
    path = edit(copy, old, new)
    before = path.read_text(encoding="utf-8")
    done = run(path.name, cwd=copy)
    assert done.returncode != 0
    assert message in done.stderr
    assert path.read_text(encoding="utf-8") == before
