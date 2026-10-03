#!/usr/bin/env python3
"""Render a CSV of decisions into a Markdown document, between marker comments.

Usage: python3 render_decisions_table.py harness-a12-v3-decisions.csv letter-to-kevin-2026-10-03.md

The CSV is the source: its first row is the header and every cell is written as-is (Markdown inline formatting is
kept). The document must contain the two marker lines below; everything between them is replaced. Run it again after
editing the CSV. Stdlib only.
"""
import csv
import pathlib
import sys

BEGIN = "<!-- BEGIN decisions table: generated from {name} by render_decisions_table.py; edit the CSV, not this -->"
END = "<!-- END decisions table -->"


def table(rows):
    def line(cells):
        return "| " + " | ".join(c.replace("|", "\\|").replace("\n", " ") for c in cells) + " |"
    head, body = rows[0], rows[1:]
    if any(len(r) != len(head) for r in body):
        raise SystemExit("every CSV row must have as many cells as the header")
    return "\n".join([line(head), "|" + "---|" * len(head)] + [line(r) for r in body])


def main(csv_path, doc_path):
    csv_path, doc_path = pathlib.Path(csv_path), pathlib.Path(doc_path)
    rows = list(csv.reader(csv_path.open(newline="")))
    begin = BEGIN.format(name=csv_path.name)
    text = doc_path.read_text()
    lines = text.splitlines()
    try:
        i = next(k for k, l in enumerate(lines) if l.startswith("<!-- BEGIN decisions table"))
        j = lines.index(END, i)
    except (StopIteration, ValueError):
        raise SystemExit(f"{doc_path.name} lacks the BEGIN/END decisions-table markers")
    out = lines[:i] + [begin, "", table(rows), "", END] + lines[j + 1:]
    doc_path.write_text("\n".join(out) + ("\n" if text.endswith("\n") else ""))
    print(f"rendered {len(rows) - 1} rows from {csv_path.name} into {doc_path.name}")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    main(*sys.argv[1:])
