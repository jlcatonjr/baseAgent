#!/usr/bin/env python3
"""scaffold.py — project the skeleton into an edition's heading tree (the mechanical "import").

Reads `SKELETON.md` and, for a given edition, writes/refreshes:
  * `<edition>/README.md` — a table of contents mapping every section to its skeleton ID + this
    edition's dial (Full/Core/Light/Skip);
  * `<edition>/<part>.md` — one file per Part, each rendered section a heading marked with `{#Sx}`
    and the section's canonical facts inlined as an author comment to project from.

Non-destructive: a section stub is written only if that ID's marker is not already present in the
edition (so authored prose is never clobbered). `--force` rewrites stubs anyway.

Usage:
  python3 _meta/scaffold.py reference
  python3 _meta/scaffold.py for-everyone --force
  python3 _meta/scaffold.py --all
"""
from __future__ import annotations
import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKELETON = ROOT / "SKELETON.md"
EDITIONS = {"reference": "R", "for-developers": "D", "for-researchers": "S", "for-everyone": "E"}
PART_RE = re.compile(r"^##\s+(Part\s+[IVX]+\b.*)$")
SECTION_RE = re.compile(r"^#{3,4}\s+(S\d+(?:\.\d+)?)\s+—\s+(.+?)\s*$")
SUBSEC_RE = re.compile(r"^\*\*(S\d+\.\d+)\s+(.+?)\.?\*\*")
DIAL_RE = re.compile(r"\*\*Dial\.\*\*\s*(.+)$")
DIAL_TOKEN = re.compile(r"\b([RDSE])\s+(Full|Core|Light|Skip)\b")
FACT_RE = re.compile(r"^\d+\.\s+(.+)$")


def parse():
    """Yield sections in order: dicts with id, title, part, dials, facts[]."""
    part = "Part"
    cur = None
    out = []
    for line in SKELETON.read_text(encoding="utf-8").splitlines():
        mp = PART_RE.match(line)
        if mp:
            part = mp.group(1).strip()
            continue
        m = SECTION_RE.match(line) or SUBSEC_RE.match(line)
        if m:
            cur = {"id": m.group(1), "title": m.group(2).strip(), "part": part, "dials": {}, "facts": []}
            out.append(cur)
            continue
        if cur is None:
            continue
        d = DIAL_RE.search(line)
        if d:
            cur["dials"] = {e: v for e, v in DIAL_TOKEN.findall(d.group(1))}
            continue
        mf = FACT_RE.match(line.strip())
        if mf and len(cur["facts"]) < 12:
            cur["facts"].append(mf.group(1))
    return [s for s in out if s["dials"]]          # leaves only (container headers have no dial)


def slug(part: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", part.lower()).strip("-") or "part"


def scaffold(edition_dir: str, force: bool) -> None:
    letter = EDITIONS[edition_dir]
    edir = ROOT / edition_dir
    edir.mkdir(parents=True, exist_ok=True)
    sections = parse()
    existing = ""
    for f in edir.glob("**/*.md"):
        existing += f.read_text(encoding="utf-8")

    # group by part, skipping this edition's Skip sections
    parts: dict[str, list] = {}
    toc = []
    for s in sections:
        dial = s["dials"].get(letter, "Full")
        if dial == "Skip":
            toc.append(f"| {s['id']} | {s['title']} | _Skip_ |")
            continue
        parts.setdefault(s["part"], []).append((s, dial))
        toc.append(f"| [{s['id']}]({slug(s['part'])}.md#{s['id']}) | {s['title']} | {dial} |")

    for part, items in parts.items():
        path = edir / f"{slug(part)}.md"
        blocks = []
        for s, dial in items:
            if f"{{#{s['id']}}}" in existing and not force:
                continue                            # already authored — leave it
            facts = "\n".join(f"  {i+1}. {t}" for i, t in enumerate(s["facts"]))
            blocks.append(
                f"## {s['title']} {{#{s['id']}}}\n"
                f"<!-- dial: {letter}={dial} — render per audience-profiles.md; do not add facts not in SKELETON {s['id']} -->\n"
                f"<!-- canonical facts to project:\n{facts}\n-->\n\n"
                f"_(to be authored — Edition {letter}, depth {dial})_\n"
            )
        if blocks and (not path.exists() or force):
            path.write_text(f"# {part}\n\n" + "\n".join(blocks), encoding="utf-8")
        elif blocks:
            with path.open("a", encoding="utf-8") as fh:
                fh.write("\n" + "\n".join(blocks))

    readme = edir / "README.md"
    if not readme.exists() or force:
        rows = "\n".join(toc)
        readme.write_text(
            f"# baseAgent Handbook — Edition {letter} (`{edition_dir}`)\n\n"
            f"A projection of [`../SKELETON.md`](../SKELETON.md); see [`../audience-profiles.md`]"
            f"(../audience-profiles.md) for how this edition renders each section.\n\n"
            f"| Section | Title | Depth |\n|---|---|---|\n{rows}\n",
            encoding="utf-8",
        )
    print(f"scaffolded {edition_dir} ({letter}): {sum(len(v) for v in parts.values())} sections + README")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("edition", nargs="?", choices=list(EDITIONS), help="edition dir to scaffold")
    ap.add_argument("--all", action="store_true", help="scaffold all four editions")
    ap.add_argument("--force", action="store_true", help="rewrite stubs (destroys unauthored stubs)")
    a = ap.parse_args()
    if not SKELETON.exists():
        print("FATAL: SKELETON.md not found"); return 1
    targets = list(EDITIONS) if a.all else ([a.edition] if a.edition else [])
    if not targets:
        ap.print_help(); return 1
    for ed in targets:
        scaffold(ed, a.force)
    return 0


if __name__ == "__main__":
    sys.exit(main())
