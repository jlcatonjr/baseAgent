#!/usr/bin/env python3
# Purpose: fill the import blocks of this folder's Markdown reports from the CSV or term register each block names.
# Lifecycle: RECURRING (run after any edit to features.csv, feature-security.csv or the term register).
# Created: 2026-11-26.
"""Fill the import blocks of a Markdown report from the CSV or term register each block names.

A block is opened by one HTML comment and closed by another:

    <!-- import: feature-security.csv | columns: id,feature | headers: #,Feature | where: integrated=Yes | code: files -->
    ...the table; everything here is replaced...
    <!-- /import -->

    <!-- import: ../../terminology/terms.json | view: meaning | ids: grant,handle -->
    <!-- /import -->

CSV blocks: `columns` (required), `headers` (optional, same count), `where` (optional, column=value, exact),
`code` (optional, columns whose entries are set in code type, split on "; ").
Register blocks: `view` is `meaning` (term, general meaning, meaning in baseAgent) or `forms` (also written, not
used, notes); `ids` (required) picks and orders the terms.

Usage:  python3 build_tables.py REPORT.md           rewrite the blocks in place
        python3 build_tables.py --check REPORT.md   exit 1 if a block differs from its source; write nothing
Reads only the named sources, which must lie inside the repository; writes only REPORT.md. Any malformed block, unknown
or repeated key, unknown column or term, or unclosed block stops the run before anything is written. Standard library
only. Tested by tests/test_harness_novelty_tables.py.
"""
import csv
import json
import re
import sys
from pathlib import Path

OPEN, CLOSE = "<!-- import:", "<!-- /import -->"
# The body may not contain another opener, so an unclosed block cannot swallow the text that follows it.
BLOCK = re.compile(r"(<!-- import: (?P<spec>[^\n]*?) -->\n)(?P<body>(?:(?!<!-- import:).)*?)(<!-- /import -->)", re.S)
MEANING = re.compile(r"^General meaning: (.*) In baseAgent: (.*)$", re.S)
KEYS = {".csv": {"columns", "headers", "where", "code"}, ".json": {"view", "ids"}}
REQUIRED = {".csv": {"columns"}, ".json": {"view", "ids"}}


def stop(message):
    raise SystemExit(f"build_tables: {message}")


def table(headers, rows, spec):
    for row in rows:
        for cell in row:
            if "|" in cell or "\n" in cell:
                stop(f"a cell holds a pipe or a line break ({cell[:60]!r}) in block: {spec}")
    lines = ["| " + " | ".join(headers) + " |", "|" + "---|" * len(headers)]
    return "\n".join(lines + ["| " + " | ".join(r) + " |" for r in rows]) + "\n"


def code(cell):
    """Set each '; '-separated entry in code type, keeping a trailing note in parentheses as prose."""
    return "; ".join(re.sub(r"^(\S+)", r"`\1`", part) for part in cell.split("; ") if part)


def parse(spec):
    parts = [p.strip() for p in spec.split(" | ")]
    source, opts = parts[0], {}
    suffix = Path(source).suffix
    if suffix not in KEYS:
        stop(f"the source must be a .csv or .json file, in block: {spec}")
    for part in parts[1:]:
        if ": " not in part:
            stop(f"an option needs the form 'key: value' ({part!r}) in block: {spec}")
        key, value = part.split(": ", 1)
        if key not in KEYS[suffix]:
            stop(f"unknown option {key!r} (allowed: {', '.join(sorted(KEYS[suffix]))}) in block: {spec}")
        if key in opts:
            stop(f"option {key!r} is given twice in block: {spec}")
        opts[key] = value
    missing = REQUIRED[suffix] - set(opts)
    if missing:
        stop(f"missing option {', '.join(sorted(missing))} in block: {spec}")
    return source, suffix, opts


def repo_root(start):
    for d in [start, *start.parents]:
        if (d / ".git").exists():
            return d
    stop(f"{start} is not inside a git repository")


def render(base, root, spec):
    source, suffix, opts = parse(spec)
    path = (base / source).resolve()
    if not path.is_relative_to(root):
        stop(f"the source lies outside the repository in block: {spec}")
    if not path.is_file():
        stop(f"no such source file {source!r} in block: {spec}")
    if suffix == ".csv":
        with open(path, newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            rows, fields = list(reader), set(reader.fieldnames or [])
        cols = opts["columns"].split(",")
        coded = set(opts.get("code", "").split(",")) - {""}
        where = opts.get("where")
        if where is not None and "=" not in where:
            stop(f"'where' needs the form column=value in block: {spec}")
        named = set(cols) | coded | ({where.split("=", 1)[0]} if where else set())
        if named - fields:
            stop(f"unknown column {', '.join(sorted(named - fields))} in block: {spec}")
        if where:
            key, want = where.split("=", 1)
            rows = [r for r in rows if r[key] == want]
        if not rows:
            stop(f"no rows for block: {spec}")
        headers = opts["headers"].split(",") if "headers" in opts else cols
        if len(headers) != len(cols):
            stop(f"headers and columns differ in number in block: {spec}")
        return table(headers, [[code(r[c]) if c in coded else r[c] for c in cols] for r in rows], spec)
    terms = {t["id"]: t for t in json.loads(path.read_text(encoding="utf-8"))["terms"]}
    ids = opts["ids"].split(",")
    if set(ids) - set(terms):
        stop(f"unknown term {', '.join(sorted(set(ids) - set(terms)))} in block: {spec}")
    picked = [terms[i] for i in ids]
    if opts["view"] == "meaning":
        rows = []
        for t in picked:
            m = MEANING.match(t["definition"])
            if m is None:
                stop(f"term {t['id']!r} lacks the 'General meaning: ... In baseAgent: ...' form, in block: {spec}")
            rows.append([t["label"], *m.groups()])
        return table(["Term", "General meaning", "In baseAgent"], rows, spec)
    if opts["view"] == "forms":
        return table(["Term", "Also written", "Not used", "Notes"],
                     [[t["label"], "; ".join(t.get("variants", [])),
                       "; ".join(f"`{d}`" for d in t.get("discouraged", [])), t.get("notes", "")] for t in picked], spec)
    stop(f"'view' must be meaning or forms in block: {spec}")


def main(argv):
    check = "--check" in argv
    files = [a for a in argv if a != "--check"]
    if len(files) != 1:
        raise SystemExit(__doc__)
    report = Path(files[0]).resolve()
    text = report.read_text(encoding="utf-8")
    blocks = BLOCK.findall(text)
    if not blocks:
        stop("no import block found")
    if not (text.count(OPEN) == text.count(CLOSE) == len(blocks)):
        stop(f"{report.name}: {text.count(OPEN)} openers, {text.count(CLOSE)} closers and {len(blocks)} well-formed "
             "blocks; every block needs one opener line and one closer")
    root = repo_root(report.parent)
    new = BLOCK.sub(lambda m: m.group(1) + render(report.parent, root, m.group("spec")) + m.group(4), text)
    if check:
        print(f"{report.name}: {len(blocks)} import blocks, " + ("current" if new == text else "OUT OF DATE"))
        return 0 if new == text else 1
    report.write_text(new, encoding="utf-8")
    print(f"{report.name}: {len(blocks)} import blocks written")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
