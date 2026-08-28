#!/usr/bin/env python3
"""check-skeleton.py — conformance gate for the baseAgent handbook.

The skeleton (`SKELETON.md`) is the single source of structure + facts. Each edition is a projection
that must carry EXACTLY the skeleton's sections — no missing, no extra, no reordering of the spine.
This script enforces the structural half of that rule so drift is a detectable failure, not a matter
of discipline.

For every section the skeleton assigns a per-edition depth dial (R/D/S/E ∈ Full/Core/Light/Skip). A
section dialed `Skip` for an edition is legitimately absent there; every other section MUST appear,
marked with its stable ID as `{#S6.1}` or `<!-- skeleton:S6.1 -->` (or `[S6.1]`).

Usage:  python3 docs/baseAgentForBeginners/_meta/check-skeleton.py
Exit 0 = conformant (or editions not yet scaffolded); exit 1 = drift found.
"""
from __future__ import annotations
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent          # docs/baseAgentForBeginners/
SKELETON = ROOT / "SKELETON.md"
EDITIONS = {"R": "reference", "D": "for-developers", "S": "for-researchers", "E": "for-everyone"}

SECTION_RE = re.compile(r"^#{3,4}\s+(S\d+(?:\.\d+)?)\b")          # "### S1 —" / "#### S6.1"
SUBSEC_RE = re.compile(r"^\*\*(S\d+\.\d+)\b")                       # "**S6.1 ...**"
DIAL_RE = re.compile(r"\*\*Dial\.\*\*\s*(.+)$")                     # "**Dial.** R Full · D Core · ..."
DIAL_TOKEN = re.compile(r"\b([RDSE])\s+(Full|Core|Light|Skip)\b")


def parse_skeleton(text: str) -> dict[str, dict[str, str]]:
    """Return {section_id: {edition_letter: dial}} in skeleton order."""
    dials: dict[str, dict[str, str]] = {}
    current: str | None = None
    for line in text.splitlines():
        m = SECTION_RE.match(line) or SUBSEC_RE.match(line)
        if m:
            current = m.group(1)
            dials.setdefault(current, {})
            continue
        d = DIAL_RE.search(line)
        if d and current:
            dials[current] = {ed: dial for ed, dial in DIAL_TOKEN.findall(d.group(1))}
    return dials


def id_markers(md: str) -> set[str]:
    """All skeleton IDs referenced in an edition file, via any accepted marker form."""
    found = set()
    for pat in (r"\{#(S\d+(?:\.\d+)?)\}", r"skeleton:(S\d+(?:\.\d+)?)", r"\[(S\d+(?:\.\d+)?)\]"):
        found.update(re.findall(pat, md))
    return found


def main() -> int:
    if not SKELETON.exists():
        print(f"FATAL: {SKELETON} not found")
        return 1
    parsed = parse_skeleton(SKELETON.read_text(encoding="utf-8"))
    # A section is a required LEAF only if it carries a Dial line; parent/container headers (e.g. the
    # bare "S6", whose content lives in S6.0…S6.6) have no dial and are not projected directly.
    dials = {sid: d for sid, d in parsed.items() if d}
    all_ids = list(dials.keys())
    if not all_ids:
        print("FATAL: no section IDs parsed from SKELETON.md")
        return 1
    print(f"skeleton: {len(all_ids)} sections — {', '.join(all_ids)}\n")

    drift = False
    for letter, dirname in EDITIONS.items():
        edir = ROOT / dirname
        required = {sid for sid in all_ids if dials[sid].get(letter, "Full") != "Skip"}
        skipped = {sid for sid in all_ids if dials[sid].get(letter) == "Skip"}
        if not edir.exists() or not any(edir.glob("*.md")):
            print(f"[{letter}] {dirname:16} — not yet scaffolded ({len(required)} sections required)")
            continue
        present = set()
        for f in edir.glob("**/*.md"):
            present |= id_markers(f.read_text(encoding="utf-8"))
        missing = required - present
        extra = present - set(all_ids)
        wrongly_present = present & skipped
        status = "OK" if not (missing or extra or wrongly_present) else "DRIFT"
        if status == "DRIFT":
            drift = True
        print(f"[{letter}] {dirname:16} — {status}  (present {len(present & set(all_ids))}/{len(required)})")
        if missing:
            print(f"     missing: {', '.join(sorted(missing))}")
        if extra:
            print(f"     unknown IDs (not in skeleton): {', '.join(sorted(extra))}")
        if wrongly_present:
            print(f"     present but dialed Skip: {', '.join(sorted(wrongly_present))}")

    print()
    if drift:
        print("RESULT: DRIFT — an edition diverged from the skeleton. Fix the edition, or (if the change")
        print("is intentional) change SKELETON.md first and re-project. See _meta/projection-guide.md.")
        return 1
    print("RESULT: conformant.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
