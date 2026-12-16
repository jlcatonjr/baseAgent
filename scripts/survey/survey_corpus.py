"""The project's text store, read from disk only (contract 5.4, lines 768-778): the folder ``corpus.text`` names,
which the quote re-finder reads.

- **Text:** one JSON Lines file per work, ``<text>/<work slug>.jsonl``; each line an object with ``locus_id``
  (``<work slug>#p<N>``) and ``text``; other fields are ignored (line 775).

The tools read only what the specification lists, and refuse when the corpus is not declared (lines 771-772). Every
file is read through ``read_capped`` (a regular file, no final symbolic link), from a folder with no symbolic link
on its way; what this module reads is returned with its SHA-256. Nothing here opens a network connection, reads the
clock or writes a file.

Choices this module makes where 5.4 is silent (not ruled; the tool's choices): a blank line in a text file is an
error; a ``locus_id`` given twice in one file is an error; a line ending in CR LF is read as LF.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from survey_core import (
    Finding, load_json_strict, q, read_capped, reason, sha256_bytes, symlink_components,
)
from survey_evidence import LOCUS  # a text-store locus, <work slug>#p<N> (5.4, line 775)
from survey_provenance import MAX_INPUT_BYTES

TEXT_POINTER = "/corpus/text"


@dataclass
class Corpus:
    """What was read: per work, its loci in file order (``{locus_id: text}``), and every file read with its hash."""

    loci: dict = field(default_factory=dict)  # work slug -> {locus_id: text}
    read: list = field(default_factory=list)  # [(repo_rel, sha256)] in the order read
    data: dict = field(default_factory=dict)  # repo_rel -> bytes, so a caller can guard what it parsed
    findings: list = field(default_factory=list)


def folder(study, pointer: str) -> tuple:
    """The corpus folder at *pointer*: ``(ResolvedPath, [])`` or ``(None, findings)``. Refused when not declared
    (``corpus-undeclared``, 5.4 lines 771-772), when a component of its path is a symbolic link, or when it is not a
    folder (``corpus-file``)."""
    rp = study.paths.get(pointer)
    where = f"{study.spec_rel}#{pointer}"
    if rp is None:
        return None, [Finding("corpus-undeclared", where, f"{pointer[1:].replace('/', '.')} is not declared; a tool "
                              "that needs the corpus refuses to run, and there is no default location (5.4)")]
    links = symlink_components(study.repo_root, rp.repo_rel)
    if links:
        return None, [Finding("corpus-file", where, f"a component of {q(rp.repo_rel)} is a symbolic link "
                              f"({', '.join(map(q, links))})")]
    if not os.path.isdir(rp.real):
        return None, [Finding("corpus-file", where, f"{q(rp.repo_rel)} is not a folder")]
    return rp, []


def _read(corpus: Corpus, root: Path, rel: str) -> bytes | None:
    path = root.joinpath(*rel.split("/"))
    try:
        data = read_capped(path, MAX_INPUT_BYTES)
    except OSError as exc:
        corpus.findings.append(Finding("corpus-file", rel, f"cannot be read: {reason(exc)}"))
        return None
    if data is None:
        corpus.findings.append(Finding("corpus-file", rel, f"larger than {MAX_INPUT_BYTES} bytes; not read"))
        return None
    corpus.read.append((rel, sha256_bytes(data)))
    corpus.data[rel] = data
    return data


def read_work(corpus: Corpus, study, text_rp, slug: str) -> None:
    """Read ``<text>/<slug>.jsonl`` into *corpus*: each line a JSON object with a ``locus_id`` of this work and a
    string ``text``. A missing file is ``corpus-work-missing``; anything malformed is ``corpus-line``,
    ``corpus-locus`` or ``corpus-locus-duplicate``."""
    rel = f"{text_rp.repo_rel}/{slug}.jsonl"
    path = study.repo_root.joinpath(*rel.split("/"))
    if not os.path.lexists(path):
        corpus.findings.append(Finding("corpus-work-missing", rel, f"no text file for the work {q(slug)} (5.4)"))
        return
    data = _read(corpus, study.repo_root, rel)
    if data is None:
        return
    loci: dict = {}
    corpus.loci[slug] = loci
    lines = data.split(b"\n")
    if lines and lines[-1] == b"":
        lines.pop()
    for n, raw in enumerate(lines, start=1):
        at = f"{rel}:{n}"
        if raw.endswith(b"\r"):
            raw = raw[:-1]
        doc, errs = load_json_strict(raw, at)
        if errs or not isinstance(doc, dict):
            corpus.findings.append(Finding("corpus-line", at, "each line is a JSON object (5.4, line 774)"))
            continue
        locus, text = doc.get("locus_id"), doc.get("text")
        if not isinstance(locus, str) or not isinstance(text, str):
            corpus.findings.append(Finding("corpus-line", at, "a line has a string locus_id and a string text "
                                           "(5.4, lines 774-775)"))
            continue
        m = LOCUS.fullmatch(locus)
        if m is None or locus.split("#")[0] != slug:
            corpus.findings.append(Finding("corpus-locus", at, f"{q(locus)} is not a locus <work slug>#p<N> of the "
                                           f"work {q(slug)} (5.4, line 775)"))
            continue
        if locus in loci:
            corpus.findings.append(Finding("corpus-locus-duplicate", at, f"the locus {q(locus)} is given twice"))
            continue
        loci[locus] = text

