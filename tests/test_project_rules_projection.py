"""The Project-Specific Rules reach every provider.

`.claude/CLAUDE.md` holds the canonical rules. `scripts/sync_project_rules.py` copies them into
`.github/copilot-instructions.md` (Copilot) and `.goosehints` (Goose), and writes a binding reference into
`AGENTS.override.md` (Codex). A rule edited in one place and not carried over binds one provider only. The agent-surface
matrix is reported by the script's `--check` but not enforced here, because an agentteams update may change the agents
in a pull request that can't touch it.
"""

import importlib.util
import shutil
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location("sync_project_rules", ROOT / "scripts" / "sync_project_rules.py")
SPR = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(SPR)


def test_projections_are_current():
    problems = SPR.check(ROOT)
    assert not problems, "run `python3 scripts/sync_project_rules.py --write`: " + "; ".join(problems)


def test_reference_lists_every_rule():
    body = SPR.source_body(ROOT)
    for rel in SPR.REFERENCE_TARGETS:
        text = (ROOT / rel).read_text(encoding="utf-8")
        for line in body.splitlines():
            if line.startswith("### "):
                assert f"- {line[4:].strip()}\n" in text, (rel, line)


def test_security_and_orchestrator_carry_the_pointer():
    targets = SPR.pointer_targets(ROOT)
    assert {a for a, _ in targets.values()} == set(SPR.POINTER_AGENTS)
    for rel in targets:
        text = (ROOT / rel).read_text(encoding="utf-8")
        notes = text.index(SPR.NOTES_HEADING)
        assert notes < text.index(SPR.POINTER_BEGIN) < text.index(SPR.POINTER_END), rel


def _copy_managed(tmp_path):
    for rel in (SPR.SOURCE, *SPR.TARGETS, *SPR.REFERENCE_TARGETS):
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(ROOT / rel, tmp_path / rel)
    return tmp_path


@pytest.mark.parametrize("edit", ["in_region", "after_region"])
def test_write_refuses_to_overwrite_a_hand_edit(tmp_path, edit):
    region = SPR.projected_region("- rule\n", "Test")
    text = SPR.project_into("# T\n", region)
    text = text.replace("- rule", "- rule, amended by hand") if edit == "in_region" else text + "\nA note added later.\n"
    with pytest.raises(SPR.RegionError, match="edited by hand"):
        SPR.project_into(text, SPR.projected_region("- rule\n- new rule\n", "Test"))


def test_a_tampered_copy_is_reported(tmp_path):
    root = _copy_managed(tmp_path)
    rel = next(iter(SPR.TARGETS))
    text = (root / rel).read_text(encoding="utf-8")
    (root / rel).write_text(text.replace("Jim and Kevin", "Jim alone", 1), encoding="utf-8")
    problems = SPR.check(root)
    assert len(problems) == 1 and problems[0].startswith(f"{rel}: ") and "edited by hand" in problems[0]


def test_a_second_heading_is_refused(tmp_path):
    root = _copy_managed(tmp_path)
    rel = next(iter(SPR.TARGETS))
    text = (root / rel).read_text(encoding="utf-8")
    (root / rel).write_text("## Project-Specific Rules  \n\nstub\n\n" + text, encoding="utf-8")
    assert "2 '## Project-Specific Rules' headings" in SPR.check(root)[0]
    with pytest.raises(SPR.RegionError):
        SPR.write(root)


def test_a_heading_inside_a_fence_is_refused():
    text = "<!-- AGENTTEAMS:BEGIN a v=1 -->\n## Project-Specific Rules\nx\n<!-- AGENTTEAMS:END a -->\n"
    with pytest.raises(SPR.RegionError):
        SPR.find_region(text, "t")


def test_a_quoted_marker_is_not_a_fence():
    text = "Never edit inside `<!-- AGENTTEAMS:BEGIN … -->` fences.\n\n## Project-Specific Rules\n- x\n"
    assert SPR.find_region(text, "t") == (text.index("## Project"), len(text))


def test_append_replace_and_fences():
    text = "# T\n\n<!-- AGENTTEAMS:BEGIN a v=1 -->\nx\n<!-- AGENTTEAMS:END a -->\n"
    region = SPR.projected_region("- rule\n", "Test")
    once = SPR.project_into(text, region)
    assert once.startswith(text.rstrip("\n")) and once.endswith(region)
    assert SPR.project_into(once, region) == once
    # A region placed before a fence ends at that fence, and the fence survives a re-projection.
    before = "# T\n\n" + SPR.projected_region("- old\n", "Test") + "\n<!-- AGENTTEAMS:BEGIN b v=1 -->\ny\n"
    after = SPR.project_into(before, region)
    assert "- old" not in after and "- rule" in after and "<!-- AGENTTEAMS:BEGIN b v=1 -->\ny\n" in after
