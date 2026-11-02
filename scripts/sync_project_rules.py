#!/usr/bin/env python3
"""sync_project_rules.py — carry the Project-Specific Rules to every provider, and map where each agent exists.

Project-owned (baseAgent, 2026-11-02); not a researchteam-managed script.

The operator's standing decisions live in one place: the ``## Project-Specific Rules`` region of
``.claude/CLAUDE.md``. Claude loads that file; Copilot loads ``.github/copilot-instructions.md``; Goose loads
``AGENTS.md`` and ``.goosehints``; Codex loads ``AGENTS.override.md`` in place of ``AGENTS.md``. Without a copy or a reference in the others, a rule
(the alignment-branch merge check, the corrected S-10, cross-repository writes) binds a Claude session and no other.

This script projects the region verbatim into a ``## Project-Specific Rules`` region in ``.github/copilot-instructions.md``
and ``.goosehints`` (the root ``AGENTS.md`` is part of the frozen Codex surface, D63, so it is left alone).
For Codex, which reads only 32 KiB of project instructions, it writes a binding reference and the rules' table of
contents at the end of ``AGENTS.override.md``. That heading names the user-owned region agentteams keeps
(``agentteams.user_regions``; ``--merge`` keeps it; agentteams never writes ``AGENTS.override.md``); the region logic below
mirrors ``user_regions.find_region`` for Markdown, re-implemented because CI doesn't install agentteams. It also
writes ``references/agent-surface-matrix.md``, which lists each tracked agent file per provider.

    python3 scripts/sync_project_rules.py --check   # exit 1 and list each drift
    python3 scripts/sync_project_rules.py --write   # rewrite the projections and the matrix

Edit the rules only in ``.claude/CLAUDE.md``, then run ``--write``. CI
(``tests/test_project_rules_projection.py``) enforces the projections only. The matrix changes whenever an
agentteams update adds or removes an agent, and an autosync PR may not touch it, so a stale matrix is reported by
``--check`` but never fails CI; refresh it with ``--write`` after an update.

Stdlib only.
"""

from __future__ import annotations

import argparse
import hashlib
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ".claude/CLAUDE.md"
HEADING = "## Project-Specific Rules"
# The provider instruction files that get a verbatim copy, and the provider each one serves.
# Not AGENTS.md: researchteam treats the root AGENTS.md as part of the frozen Codex surface (D63, `.researchteam`
# frozen_surfaces), and Goose loads .goosehints as well.
TARGETS = {
    ".github/copilot-instructions.md": "GitHub Copilot",
    ".goosehints": "Goose",
}
# Files that get a reference instead of a copy: Codex loads AGENTS.override.md in place of AGENTS.md and reads at most
# 32 KiB of project instructions (Projects/CodexIntegration/01-codex-integration-research.md, section 1, facts 1 and
# 3), so it gets a binding pointer and the rules' table of contents, at the end of its project-owned entry file.
REFERENCE_TARGETS = {
    "AGENTS.override.md": "Codex",
}
# Tool names that write or run, on any provider's front matter.
# Goose's builtin `developer` extension writes files and runs shell commands.
WRITE_OR_RUN_TOOLS = {"edit", "execute", "write", "bash", "notebookedit", "developer"}
MATRIX = "references/agent-surface-matrix.md"
# (provider, agents directory, file suffix). Codex is frozen for 1.0 (D63), so its column is a record, not a promise.
SURFACES = (
    ("Claude", ".claude/agents", ".md"),
    ("Copilot", ".github/agents", ".agent.md"),
    ("Goose", ".goose/recipes", ".yaml"),
    ("Codex", ".codex/agents", ".toml"),
)
NOT_AGENTS = {"SETUP-REQUIRED"}
# Agents whose Project-Specific Notes carry a pointer to the rules, on the providers whose files aren't frozen. A
# delegated subagent may not load its provider's instruction file, so these two are told in their own files.
POINTER_AGENTS = ("security", "orchestrator")
POINTER_SURFACES = ("Claude", "Copilot", "Goose")
NOTES_HEADING = "## Project-Specific Notes"
POINTER_BEGIN = "<!-- PROJECT-RULES-POINTER:BEGIN (scripts/sync_project_rules.py; do not edit inside) -->"
POINTER_END = "<!-- PROJECT-RULES-POINTER:END -->"
# (provider, skills directory). Codex reads .agents/skills (frozen with Codex, D63).
SKILL_DIRS = (("Claude", ".claude/skills"), ("Codex", ".agents/skills"))
_HEADING_RE = re.compile(rf"^{re.escape(HEADING)}[ \t]*$", re.MULTILINE)
_FENCE_RE = re.compile(r"^\s*<!-- AGENTTEAMS")
# Fence lines only: a marker quoted inside prose (AGENTS.override.md does this) is not a fence.
_BEGIN_RE = re.compile(r"^\s*<!-- AGENTTEAMS(?:-BRIDGE)?:BEGIN ", re.MULTILINE)
_END_RE = re.compile(r"^\s*<!-- AGENTTEAMS(?:-BRIDGE)?:END ", re.MULTILINE)
# The source's own "USER-EDITABLE" note: true of the source, false of a projected copy, so it isn't projected.
_EDITABLE_NOTE_RE = re.compile(r"\A\s*(> ⚙️ \*\*USER-EDITABLE\*\*.*\n(?:>.*\n)*)", re.MULTILINE)
# The provenance comment of a projected region; "region sha256" covers everything after the comment, so a hand edit
# or text appended after the region is detected rather than overwritten.
_PROVENANCE_RE = re.compile(r"<!-- PROJECTED[^\n]*\n[^\n]*region sha256 ([0-9a-f]{64})\. -->\n")


class RegionError(Exception):
    """A rules region that can't be read or replaced safely."""


def _inside_fence(text: str, pos: int) -> bool:
    before = text[:pos]
    return len(_BEGIN_RE.findall(before)) > len(_END_RE.findall(before))


def find_region(text: str, rel: str) -> tuple[int, int] | None:
    """Return the ``(start, end)`` offsets of the rules region, or None when the heading is absent.

    The region runs from the heading line to the first later ``<!-- AGENTTEAMS`` fence line or the end of the text.

    Raises:
        RegionError: the heading appears more than once, or inside a fence.
    """
    hits = list(_HEADING_RE.finditer(text))
    if not hits:
        return None
    if len(hits) > 1:
        raise RegionError(f"{rel}: {len(hits)} '{HEADING}' headings (an update may have added a second); "
                          "merge them by hand into one")
    m = hits[0]
    if _inside_fence(text, m.start()):
        raise RegionError(f"{rel}: '{HEADING}' sits inside an AGENTTEAMS fence")
    pos = m.end()
    for line in re.finditer(r"^.*$", text[pos:], re.MULTILINE):
        if _FENCE_RE.match(line.group(0)):
            return m.start(), pos + line.start()
    return m.start(), len(text)


def _read(root: Path, rel: str) -> str:
    path = root / rel
    if not path.is_file():
        raise RegionError(f"{rel}: missing")
    return path.read_text(encoding="utf-8")


def source_body(root: Path) -> str:
    """The canonical region's rules: everything after its heading and its USER-EDITABLE note."""
    text = _read(root, SOURCE)
    span = find_region(text, SOURCE)
    if span is None:
        raise RegionError(f"{SOURCE}: no '{HEADING}' region")
    body = text[span[0]:span[1]].partition("\n")[2]
    return _EDITABLE_NOTE_RE.sub("", body, count=1).strip("\n") + "\n"


def rule_titles(body: str) -> list[str]:
    """The titles of the rules (the region's ### headings)."""
    return [m.group(1).strip() for m in re.finditer(r"^### (.+)$", body, re.MULTILINE)]


def _digest(text: str) -> str:
    return hashlib.sha256(text.rstrip("\n").encode("utf-8")).hexdigest()


def _with_provenance(kind: str, body: str, after: str) -> str:
    return (
        f"{HEADING}\n\n"
        f"<!-- PROJECTED{kind} by scripts/sync_project_rules.py from {SOURCE} ({HEADING}), source sha256 {_digest(body)}.\n"
        f"     Do not edit here: edit the source, then run `python3 scripts/sync_project_rules.py --write`; region sha256 {_digest(after)}. -->\n"
        f"{after}"
    )


def projected_region(body: str, provider: str) -> str:
    """The region a target file carries: the heading, a provenance note, then the source's rules verbatim."""
    after = (
        f"\n> **Projected copy for {provider}.** The canonical text is `{SOURCE}`, {HEADING}; this region repeats its\n"
        f"> rules verbatim so that they bind on this provider too. Where a rule says \"this runtime\", it means Claude\n"
        f"> Code. Where a rule names a Claude runtime file (`.claude/agents/<name>.md`), this provider's copy of that\n"
        f"> agent, or its absence, is listed in `{MATRIX}`; a role a rule calls read-only makes no writes here, whatever\n"
        f"> tools this session holds. Like the source, these rules may extend the Constitutional Rules but never weaken the\n"
        f"> Constitutional Core (C-1 to C-5). `tests/test_project_rules_projection.py` fails when this copy drifts.\n"
        f"\n{body}"
    )
    return _with_provenance("", body, after)


def reference_region(body: str, provider: str) -> str:
    """The region a reference target carries: a binding pointer to the source and its rules' table of contents."""
    after = (
        f"\n> **These rules bind {provider} sessions too.** They are kept in `{SOURCE}`, section {HEADING}, and are\n"
        f"> referenced here rather than copied, because a full copy would exceed {provider}'s 32 KiB budget for\n"
        f"> project instructions. **Before your first action in a session, read that section in full.** Its rules are\n"
        f"> listed below. They may extend the Constitutional Rules but never weaken the Constitutional Core (C-1 to C-5).\n"
        f"> Agent availability by provider is in `{MATRIX}`.\n\n"
        + "".join(f"- {t}\n" for t in rule_titles(body))
    )
    return _with_provenance(" (reference)", body, after)


def project_into(text: str, region: str, rel: str = "<text>") -> str:
    """Replace the target's rules region with *region*, or append it at the end when the target has none.

    Raises:
        RegionError: the existing region isn't an untouched projection (edited by hand, or text was added after it).
    """
    span = find_region(text, rel)
    if span is None:
        return text.rstrip("\n") + "\n\n---\n\n" + region
    start, end = span
    old = text[start:end]
    if old.rstrip("\n") != region.rstrip("\n"):
        m = _PROVENANCE_RE.search(old)
        if m is None or _digest(old[m.end():]) != m.group(1):
            raise RegionError(f"{rel}: its '{HEADING}' region was edited by hand or has text after it; move that "
                              f"text into {SOURCE} (or out of the region), then delete the region and re-run --write")
    tail = text[end:]
    return text[:start] + region + ("\n" + tail if tail else "")


def pointer_block(body: str, agent: str, provider: str, indent: str) -> str:
    """The pointer kept in an agent's Project-Specific Notes, indented to the region's heading."""
    lines = [
        POINTER_BEGIN,
        "### The repository's Project-Specific Rules bind this agent",
        "",
        f"They are in `{SOURCE}` (copied into `.github/copilot-instructions.md` and `.goosehints`; referenced from",
        "`AGENTS.override.md` for Codex). They bind this agent on every provider, including when it runs as a delegated",
        "subagent that didn't load its provider's instruction file: read them before acting. Where they correct text",
        "rendered elsewhere in this file, they govern, within the Constitutional Core: they may extend C-1 to C-5,",
        "never weaken them. The rules:",
        "",
        *[f"- {t}" for t in rule_titles(body)],
    ]
    if agent == "orchestrator" and provider != "Copilot":
        lines += [
            "",
            "The Copilot copy, `.github/agents/orchestrator.agent.md`, carries Project-Specific Notes that this copy",
            "lacks; read them too. If they conflict with this copy's notes, raise it with `@conflict-auditor` before",
            "acting.",
        ]
    lines.append(POINTER_END)
    return "".join((indent + ln if ln else "") + "\n" for ln in lines)


def pointer_targets(root: Path) -> dict[str, tuple[str, str]]:
    """{file: (agent, provider)} for each pointer that should exist."""
    found = agents_by_surface(root)
    return {found[a][p]: (a, p) for a in POINTER_AGENTS for p in POINTER_SURFACES if p in found.get(a, {})}


def with_pointer(text: str, block_for, rel: str) -> str:
    """Put the pointer block right after the Project-Specific Notes heading's USER-EDITABLE note, or replace it."""
    m = re.search(rf"^([ \t]*){re.escape(NOTES_HEADING)}[ \t]*$", text, re.MULTILINE)
    if m is None:
        raise RegionError(f"{rel}: no '{NOTES_HEADING}' region")
    indent = m.group(1)
    block = block_for(indent)
    b = text.find(indent + POINTER_BEGIN)
    if b != -1:
        e = text.find(POINTER_END, b)
        if e == -1 or b < m.start():
            raise RegionError(f"{rel}: a damaged or misplaced pointer block")
        e = text.index("\n", e) + 1
        return text[:b] + block + text[e:]
    pos = m.end() + 1
    note = re.match(rf"(?:[ \t]*\n)*(?:{re.escape(indent)}>.*\n)+", text[pos:])
    if note:
        pos += note.end()
    return text[:pos] + "\n" + block + text[pos:]


def _notes_sections(text: str) -> int:
    """How many ### sections an agent file's Project-Specific Notes hold, not counting the pointer block."""
    m = re.search(rf"^([ \t]*){re.escape(NOTES_HEADING)}[ \t]*$", text, re.MULTILINE)
    if m is None:
        return 0
    indent, rest = m.group(1), text[m.end():]
    # The region ends where agentteams ends it: a fence line, a TOML string terminator, or a YAML dedent.
    for line in re.finditer(r"^.*$", rest, re.MULTILINE):
        raw = line.group(0)
        if raw.strip() and (_FENCE_RE.match(raw) or raw.strip() == "'''"
                            or (indent and len(raw) - len(raw.lstrip()) < len(indent))):
            rest = rest[:line.start()]
            break
    rest = re.sub(rf"{re.escape(POINTER_BEGIN)}.*?{re.escape(POINTER_END)}", "", rest, flags=re.DOTALL)
    return len(re.findall(rf"^{re.escape(indent)}### ", rest, re.MULTILINE))


def _tracked(root: Path, folder: str) -> list[str] | None:
    """Tracked file names directly in *folder*, or None outside a git checkout (the folder is then listed)."""
    try:
        out = subprocess.run(["git", "-C", str(root), "ls-files", "-z", "--", folder], capture_output=True,
                             check=True).stdout.decode("utf-8")
    except (OSError, subprocess.CalledProcessError):
        return None
    prefix = folder.rstrip("/") + "/"
    return sorted(p[len(prefix):] for p in out.split("\0") if p.startswith(prefix) and "/" not in p[len(prefix):])


def _tracked_tree(root: Path, folder: str) -> list[str]:
    """Every tracked path under *folder*, relative to it (the folder is walked outside a git checkout)."""
    try:
        out = subprocess.run(["git", "-C", str(root), "ls-files", "-z", "--", folder], capture_output=True,
                             check=True).stdout.decode("utf-8")
        prefix = folder.rstrip("/") + "/"
        return sorted(p[len(prefix):] for p in out.split("\0") if p.startswith(prefix))
    except (OSError, subprocess.CalledProcessError):
        d = root / folder
        return sorted(str(p.relative_to(d)) for p in d.rglob("*") if p.is_file()) if d.is_dir() else []


def agents_by_surface(root: Path) -> dict[str, dict[str, str]]:
    """Map each agent name to {provider: repository-relative file} for the providers that track it."""
    found: dict[str, dict[str, str]] = {}
    for provider, folder, suffix in SURFACES:
        names = _tracked(root, folder)
        if names is None:
            d = root / folder
            names = sorted(p.name for p in d.iterdir() if p.is_file()) if d.is_dir() else []
        for fname in names:
            if not fname.endswith(suffix) or fname[: -len(suffix)] in NOT_AGENTS:
                continue
            found.setdefault(fname[: -len(suffix)], {})[provider] = f"{folder}/{fname}"
    return found


def declared_tools(root: Path, files: dict[str, str]) -> str:
    """The agent's declared tools: the Markdown front matter's `tools:` line (Claude first, then Copilot), else a
    Goose recipe's extension names. '' when neither declares any."""
    for provider in ("Claude", "Copilot"):
        rel = files.get(provider)
        if not rel:
            continue
        m = re.search(r"^tools:[ \t]*(.+)$", (root / rel).read_text(encoding="utf-8"), re.MULTILINE)
        if m:
            return m.group(1).strip()
    rel = files.get("Goose")
    if rel:
        text = (root / rel).read_text(encoding="utf-8")
        block = re.search(r"^extensions:\n((?:[ \t-].*\n?)*)", text, re.MULTILINE)
        names = re.findall(r"^[ \t-]+name:[ \t]*(\S+)", block.group(1), re.MULTILINE) if block else []
        if names:
            return "Goose extensions: " + ", ".join(names)
    return ""


def matrix_text(root: Path) -> str:
    """The generated agent-surface matrix."""
    found = agents_by_surface(root)
    providers = [s[0] for s in SURFACES]
    gaps = sorted(n for n in found if len(found[n]) < len(providers))
    tools = {n: declared_tools(root, found[n]) for n in gaps}
    writers = ", ".join(f"`{n}`" for n in gaps
                        if {t.lower() for t in re.split(r"[^A-Za-z0-9_-]+", tools[n]) if t}
                        & WRITE_OR_RUN_TOOLS) or "none"
    lines = [
        "# Agent availability by provider",
        "",
        "<!-- GENERATED by scripts/sync_project_rules.py from the tracked agent files. Do not edit: run",
        "     `python3 scripts/sync_project_rules.py --write` (also after every agentteams update). -->",
        "",
        "Every provider's instruction file points here from its `## Project-Specific Rules` region.",
        "",
        "- **When an agent is missing on your provider,** its file on another provider describes the role; it is never",
        "  a grant. Work within the narrower of your own session's tools and the tools that file declares (C-3). Writes",
        "  and commands still go through `@orchestrator` and the usual clearances. This is advisory, not adoption: it",
        "  adds no agent to any roster and grants no routing (adoption stays Jim's signed decision).",
        f"- **Agents with a gap that hold a tool which writes or runs:** {writers}. Their role on another provider is",
        "  advisory until `@orchestrator` performs the write.",
        "- **This does not apply where a rule confines an agent to certain providers.** For example, the nine mathAgents",
        "  pipeline agents are not operational on Goose or Codex (`.claude/CLAUDE.md`, mathAgents proof pipeline).",
        "- **Codex is frozen for 1.0** (D63): its files stay as committed and aren't regenerated.",
        "",
        f"## Agents missing on at least one provider ({len(gaps)} of {len(found)})",
        "",
        "| Agent | Declared tools | Missing on |",
        "|---|---|---|",
    ]
    for name in gaps:
        missing = ", ".join(p for p in providers if p not in found[name])
        lines.append(f"| `{name}` | {tools[name] or '(not declared in Markdown front matter)'} | {missing} |")
    lines += [
        "",
        "## Every agent",
        "",
        "| Agent | " + " | ".join(providers) + " |",
        "|---|" + "---|" * len(providers),
    ]
    for name in sorted(found):
        cells = [f"`{found[name][p]}`" if p in found[name] else "—" for p in providers]
        lines.append(f"| `{name}` | " + " | ".join(cells) + " |")
    counts = [str(sum(1 for n in found if p in found[n])) for p in providers]
    lines.append("| **Total** | " + " | ".join(counts) + " |")
    lines += [
        "",
        "## Project-Specific Notes that differ by provider",
        "",
        "Count of `###` sections in each agent's Project-Specific Notes (the rules pointer not counted), for the agents",
        "whose counts differ. Notes are user-owned and kept per file, so they drift; where your provider's copy has",
        "fewer, read the fullest copy too. Each Codex file adds Codex-only sections (its tool limit, reading on Codex,",
        "hand-offs), so a Codex count two or three higher than the others is expected.",
        "",
        "| Agent | " + " | ".join(providers) + " |",
        "|---|" + "---|" * len(providers),
    ]
    for name in sorted(found):
        n = {p: _notes_sections((root / found[name][p]).read_text(encoding="utf-8")) for p in found[name]}
        if len(set(n.values())) > 1:
            lines.append(f"| `{name}` | " + " | ".join(str(n[p]) if p in n else "—" for p in providers) + " |")
    skills: dict[str, set[str]] = {}
    for provider, folder in SKILL_DIRS:
        for path in _tracked_tree(root, folder):
            if path.endswith("/SKILL.md"):
                skills.setdefault(path.split("/")[0], set()).add(provider)
    sk = [s[0] for s in SKILL_DIRS]
    lines += [
        "",
        "## Skills by provider",
        "",
        "Copilot and Goose have no skills folder here. A skill missing on your provider is still readable as a file:",
        "its `SKILL.md` describes a method, and grants nothing.",
        "",
        "| Skill | " + " | ".join(f"{p} (`{f}`)" for p, f in SKILL_DIRS) + " |",
        "|---|" + "---|" * len(sk),
    ]
    for name in sorted(skills):
        lines.append(f"| `{name}` | " + " | ".join("yes" if p in skills[name] else "—" for p in sk) + " |")
    lines.append("")
    return "\n".join(lines)


def expected_projections(root: Path) -> dict[str, str]:
    """The content each target instruction file should have."""
    body = source_body(root)
    out = {rel: project_into(_read(root, rel), projected_region(body, provider), rel)
           for rel, provider in TARGETS.items()}
    out.update({rel: project_into(_read(root, rel), reference_region(body, provider), rel)
                for rel, provider in REFERENCE_TARGETS.items()})
    for rel, (agent, provider) in pointer_targets(root).items():
        out[rel] = with_pointer(_read(root, rel), lambda ind, a=agent, p=provider: pointer_block(body, a, p, ind), rel)
    return out


def check(root: Path = ROOT) -> list[str]:
    """One message per stale projection (what CI enforces); empty when every projection is current."""
    try:
        want = expected_projections(root)
    except RegionError as e:
        return [str(e)]
    return [f"{rel}: out of date with {SOURCE}" for rel, text in want.items() if _read(root, rel) != text]


def check_matrix(root: Path = ROOT) -> list[str]:
    """A message when the matrix is stale (reported, never enforced in CI)."""
    path = root / MATRIX
    if not path.is_file() or path.read_text(encoding="utf-8") != matrix_text(root):
        return [f"{MATRIX}: out of date with the tracked agent files"]
    return []


def write(root: Path = ROOT) -> list[str]:
    """Rewrite every stale file; return the paths written. Raises RegionError rather than guess."""
    want = expected_projections(root)
    want[MATRIX] = matrix_text(root)
    written = []
    for rel, text in want.items():
        path = root / rel
        if not path.is_file() or path.read_text(encoding="utf-8") != text:
            path.write_text(text, encoding="utf-8", newline="\n")
            written.append(rel)
    return written


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    mode = ap.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", action="store_true", help="exit 1 when a projection or the matrix is stale")
    mode.add_argument("--write", action="store_true", help="rewrite the stale projections and the matrix")
    args = ap.parse_args(argv)
    if args.write:
        try:
            for rel in write():
                print(f"wrote {rel}")
        except RegionError as e:
            print(f"REFUSED: {e}", file=sys.stderr)
            return 1
        return 0
    problems = check() + check_matrix()
    for p in problems:
        print(f"DRIFT: {p}", file=sys.stderr)
    if problems:
        print("Run: python3 scripts/sync_project_rules.py --write", file=sys.stderr)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
