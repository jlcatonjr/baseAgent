"""The survey query plan (design note ``docs/design/survey-query-plan-runner.design-note.md``, ruled 2026-12-12): the
plan format version 1, the checked pattern subset, the matching over the local text store (5.4), the run record and
the check of a logged query-plan round (4.4). ``survey-queryplan`` (``survey_queryplan.py``) is the command;
``survey_plan_launch.py`` runs :func:`match` in a child process under the wall-clock limit.

- **The plan** (F1, F2): JSON, ``{"kind": "survey-query-plan", "version": "1", "candidate": "locus"|"work"|"author",
  "queries": [{"id", "language"?, "patterns", "note"?}], "note"?}``; any other key is an error at every level. A
  locus is a hit of a query when any of its patterns matches (Q4 A).
- **Patterns** (P1 B): a checked subset of Python regular expressions, parsed here by this module's own parser (not
  ``sre_parse``). Only a pattern that passes is given to ``re.compile``, and pattern text has no other use. No ``*``,
  no ``+``; ``?`` and ``{m,n}`` (n at most 64) on a single atom only; non-capturing groups of alternatives, not
  nested, never quantified; one-atom lookarounds; a branch product of at most 4096, computed here.
- **Matching** (G1 B): each locus is folded by rule 1.10 (spaces kept) and, as a second reading, by the re-finder's
  wider fold (``survey_core.wide``, the one definition the re-finder uses too); hits found only in the wider reading are counted
  apart (5.4 as amended, operator ruling 2026-12-12). A query with a ``language`` runs only on works stored in it; a
  work with no language is skipped by such a query and counted (L1 A).
- **Reads** (@security condition 7): the text store through ``survey_corpus`` (one file at a time, each released
  before the next, under a total cap), works files from ``corpus.works`` with no symbolic link on the way, regular
  files under a size cap. Nothing here opens a network connection, reads the clock or writes a file.

Choices the note and rulings leave open (not ruled; the tool's choices) are marked where they are made and listed in
the contract, 13.9.
"""
from __future__ import annotations

import json
import os
import re
import sys
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from survey_core import (  # noqa: E402
    MAX_JSON_BYTES, Finding, canonical_json, fold, load_json_strict, q, read_capped, read_contained, reason, sha256_bytes,
    symlink_components, unsafe_chars, wide,
)
from survey_corpus import TEXT_POINTER, Corpus, folder, read_work  # noqa: E402
from survey_evidence import LOCUS  # noqa: E402
from survey_provenance import MAX_INPUT_BYTES  # noqa: E402

PLAN_KIND = "survey-query-plan"
PLAN_VERSION = "1"
RECORD_KIND = "survey-query-plan-run"
CANDIDATES = ("locus", "work", "author")
PLAN_REQUIRED = ("kind", "version", "candidate", "queries")
PLAN_OPTIONAL = ("note",)
QUERY_REQUIRED = ("id", "patterns")
QUERY_OPTIONAL = ("language", "note")
SLUG = re.compile(r"[a-z0-9][a-z0-9_-]*")
#: An ISO 639-3 code, or ``mul``: three lower-case ASCII letters (the check of form is the tool's choice).
LANGUAGE = re.compile(r"[a-z]{3}")
WORKS_POINTER = "/corpus/works"

# Caps (P2, ruled Q3 A). Each is a refusal (``query-plan-cap``), never a truncation.
MAX_PATTERN_CHARS = 256
MAX_PATTERNS = 32
MAX_QUERIES = 128
MAX_BOUND = 64
MAX_BRANCH_PRODUCT = 4096
#: A locus whose text is over 1 MB is refused; read as 1 MiB of UTF-8 (not ruled; the tool's choice).
MAX_LOCUS_BYTES = 1024 * 1024
#: The total bytes of text and works files one run reads (not ruled; the tool's choice: the note names a total cap
#: without a value).
MAX_CORPUS_BYTES = 1024 * 1024 * 1024

#: A logged query-plan round's ``method``, parsed in full: 64 lower-case hex characters per hash (R2).
METHOD = re.compile(r"query-plan plan-sha256:([0-9a-f]{64}) corpus-sha256:([0-9a-f]{64}) "
                    r"record-sha256:([0-9a-f]{64})")
#: The prefix of a query-plan round's method; survey-enumerate reserves it (the one definition).
QUERY_PLAN = "query-plan"
READINGS = ("standard", "wider")

_ASCII_PUNCT = frozenset("!\"#$%&'()*+,-./:;<=>?@[\\]^_`{|}~")
_CLASS_ESCAPES = frozenset("wds")
_QUANT = re.compile(r"\{([0-9]{1,3}),([0-9]{1,3})\}")


# --------------------------------------------------------------------------- the pattern subset (P1 B)
class PatternError(Exception):
    """A pattern outside the subset: ``rule`` is ``query-plan-pattern`` or ``query-plan-cap``."""

    def __init__(self, rule: str, message: str):
        super().__init__(message)
        self.rule = rule


@dataclass(frozen=True)
class Shape:
    """What the parser computed for a pattern: its branch product (P1: an atom or lookaround 1, ``?`` 2, ``{m,n}``
    ``n - m + 1``, a sequence the product, a group the sum) and its *width*, the most atom tests along one path
    (characters consumed plus zero-width elements), which a counting harness uses for the bound on steps."""

    product: int
    width: int


def _folds_to_itself(ch: str) -> bool:
    """A literal must equal its own fold (rule 1.10): no upper case, no combining mark, no character the fold drops.
    Checked between two letters, so a space (which the fold keeps inside a text) passes and a tab does not."""
    return fold(f"a{ch}a") == f"a{ch}a"


class _Parser:
    def __init__(self, text: str):
        self.s, self.i = text, 0

    def peek(self, n: int = 1) -> str:
        return self.s[self.i:self.i + n]

    def fail(self, message: str, rule: str = "query-plan-pattern"):
        raise PatternError(rule, f"at character {self.i + 1}: {message}")

    def literal(self, ch: str) -> None:
        if not _folds_to_itself(ch):
            self.fail(f"{q(ch)} is not equal to its own fold (rule 1.10); patterns are written folded: lower case, "
                      "no accents")

    # atom := literal | '\' punct | '\w' | '\d' | '\s' | '.' | class
    def atom(self) -> bool:
        """Parse one atom at the cursor; True when one was parsed. A ``\\b`` is not an atom (zero width)."""
        c = self.peek()
        if c == ".":
            self.i += 1
            return True
        if c == "[":
            self.char_class()
            return True
        if c == "\\":
            nxt = self.s[self.i + 1:self.i + 2]
            if nxt == "":
                self.fail("a pattern ends with a lone backslash")
            if nxt in _CLASS_ESCAPES:
                self.i += 2
                return True
            if nxt in _ASCII_PUNCT:
                self.i += 2
                return True
            return False
        if c == "" or c in "()|*+?{}^$]":
            return False
        self.literal(c)
        self.i += 1
        return True

    def char_class(self) -> None:
        start = self.i
        self.i += 1
        if self.peek() == "^":
            self.i += 1
        items = 0
        while True:
            c = self.peek()
            if c == "":
                self.i = start
                self.fail("a character class is not closed")
            if c == "]":
                if items == 0:
                    self.fail("an empty character class; write ']' inside a class as '\\]'")
                self.i += 1
                return
            if c == "[":
                self.fail("'[' inside a character class (a nested class or a set operation); write it as '\\['")
            if self.peek(2) in ("&&", "--", "||", "~~"):
                self.fail("a doubled '&', '-', '|' or '~' inside a class (a set operation)")
            lo = self.class_item()
            items += 1
            if self.peek() == "-" and self.s[self.i + 1:self.i + 2] not in ("]", ""):
                self.i += 1
                hi = self.class_item()
                if lo is None or hi is None:
                    self.fail("a range in a class runs between two characters, not a class escape")
                if ord(lo) > ord(hi):
                    self.fail(f"the range {q(lo + '-' + hi)} runs backwards")

    def class_item(self):
        """One member of a class: a character (returned), ``\\`` and a punctuation character (returned), or ``\\w``,
        ``\\d``, ``\\s`` (None)."""
        c = self.peek()
        if c == "\\":
            nxt = self.s[self.i + 1:self.i + 2]
            if nxt in _CLASS_ESCAPES:
                self.i += 2
                return None
            if nxt != "" and nxt in _ASCII_PUNCT:
                self.i += 2
                return nxt
            self.fail(f"the escape {q(c + nxt)} is not in the subset (in a class: \\w, \\d, \\s, or a backslash "
                      "and a punctuation character; write any other character itself)")
        self.literal(c)
        self.i += 1
        return c

    def quantifier(self) -> tuple:
        """``(multiplier, extra width)`` for a quantifier at the cursor after an atom; ``(1, 0)`` when there is none."""
        c = self.peek()
        if c == "?":
            self.i += 1
            mult, extra = 2, 1
        elif c == "{":
            m = _QUANT.match(self.s, self.i)
            if m is None:
                self.fail("a '{' is a quantifier {m,n} with both bounds given; write a literal brace as '\\{'")
            lo, hi = int(m.group(1)), int(m.group(2))
            if lo > hi:
                self.fail(f"the quantifier {q(m.group(0))} has m greater than n")
            if hi > MAX_BOUND:
                self.fail(f"the quantifier {q(m.group(0))} has n over {MAX_BOUND}", "query-plan-cap")
            self.i = m.end()
            mult, extra = hi - lo + 1, hi
        elif c in ("*", "+"):
            self.fail(f"'{c}' is not in the subset: write {{0,n}} or {{1,n}} with n at most {MAX_BOUND}")
        else:
            return 1, 0
        if self.peek() in ("?", "+", "*", "{"):
            self.fail("a quantifier follows a quantifier (a lazy or possessive quantifier, or a repeat); not in the "
                      "subset")
        return mult, extra - (1 if extra else 0)

    def lookaround(self) -> None:
        for opener in ("(?<=", "(?<!", "(?=", "(?!"):
            if self.s.startswith(opener, self.i):
                self.i += len(opener)
                break
        if not self.atom():
            self.fail("a lookaround holds exactly one atom: one character or one class")
        if self.peek() != ")":
            self.fail("a lookaround holds exactly one atom (one character or one class), with no quantifier")
        self.i += 1
        if self.peek() in ("?", "{", "*", "+"):
            self.fail("a quantifier on a lookaround")

    def sequence(self, in_group: bool) -> Shape:
        product, width = 1, 0
        while True:
            c = self.peek()
            if c == "":
                if in_group:
                    self.fail("a group is not closed")
                return Shape(product, width)
            if c == "|":
                if in_group:
                    return Shape(product, width)
                self.fail("'|' outside a group; write the alternatives inside (?:...) or as separate patterns")
            if c == ")":
                if in_group:
                    return Shape(product, width)
                self.fail("an unmatched ')'")
            if c == "(":
                if in_group:
                    self.fail("a group or lookaround inside a group (groups are not nested)")
                if self.s.startswith("(?:", self.i):
                    shape = self.group()
                    product, width = product * shape.product, width + shape.width
                    continue
                if any(self.s.startswith(o, self.i) for o in ("(?<=", "(?<!", "(?=", "(?!")):
                    self.lookaround()
                    width += 1
                    continue
                if self.s.startswith("(?", self.i):
                    self.fail("a named group, inline flag, comment, conditional or atomic group; not in the subset")
                self.fail("a capturing group; write (?:...)")
            if c in ("^", "$"):
                self.fail(f"'{c}' is not in the subset: a locus has no lines")
            if c == "\\" and self.s[self.i + 1:self.i + 2] == "b":
                self.i += 2
                if self.peek() in ("?", "{", "*", "+"):
                    self.fail("a quantifier on \\b")
                width += 1
                continue
            if c in ("?", "{"):
                self.fail("a quantifier with nothing to repeat (a quantifier applies to one atom, never to a group)")
            if c in ("*", "+"):
                self.fail(f"'{c}' is not in the subset: write {{0,n}} or {{1,n}} with n at most {MAX_BOUND}")
            if c in ("]", "}"):
                self.fail(f"an unescaped {q(c)}; write it as '\\{c}'")
            if not self.atom():
                nxt = self.s[self.i:self.i + 2]
                self.fail(f"the escape {q(nxt)} is not in the subset (\\w, \\d, \\s, \\b, or a backslash and a "
                          "punctuation character; write any other character itself)")
            mult, extra = self.quantifier()
            product, width = product * mult, width + 1 + extra

    def group(self) -> Shape:
        self.i += 3
        total, width = 0, 0
        while True:
            alt = self.sequence(in_group=True)
            total, width = total + alt.product, max(width, alt.width)
            c = self.peek()
            self.i += 1
            if c == ")":
                break
        if self.peek() in ("?", "{", "*", "+"):
            self.fail("a quantifier on a group; quantifiers apply to one atom only")
        return Shape(total, width)


def check_pattern(text) -> Shape:
    """The shape of *text* when it is in the subset; raises PatternError otherwise. The caps on length and on the
    branch product are ``query-plan-cap``."""
    if not isinstance(text, str) or text == "":
        raise PatternError("query-plan-pattern", "a pattern is a non-empty string")
    if len(text) > MAX_PATTERN_CHARS:
        raise PatternError("query-plan-cap", f"a pattern is at most {MAX_PATTERN_CHARS} characters; this one has "
                           f"{len(text)}")
    if unsafe_chars(text):
        raise PatternError("query-plan-pattern", "a pattern holds a control, format or line-separator character")
    shape = _Parser(text).sequence(in_group=False)
    if shape.product > MAX_BRANCH_PRODUCT:
        raise PatternError("query-plan-cap", f"the branch product is {shape.product}, over {MAX_BRANCH_PRODUCT}")
    return shape


# --------------------------------------------------------------------------- the plan (F1, F2)
@dataclass(frozen=True)
class Query:
    id: str
    language: str | None
    patterns: tuple


@dataclass(frozen=True)
class Plan:
    candidate: str
    queries: tuple

    @property
    def needs_works(self) -> bool:
        """``corpus.works`` is read when a query has a language (F3) or the candidate is an author."""
        return self.candidate == "author" or any(qy.language for qy in self.queries)


def _keys(obj, required, optional, where, what) -> list:
    if not isinstance(obj, dict):
        return [Finding("query-plan-shape", where, f"{what} is a JSON object")]
    out = [Finding("query-plan-shape", f"{where}/{k}", f"{what} has no key {q(k)}; any other key is an error")
           for k in sorted(set(obj) - set(required) - set(optional))]
    out += [Finding("query-plan-shape", f"{where}/{k}", f"{what} needs {q(k)}") for k in required if k not in obj]
    return out


def load_plan(data: bytes, where: str) -> tuple:
    """The strict loader: ``(Plan, [])`` or ``(None, findings)``. Notes are never read; nothing in the plan runs."""
    doc, errs = load_json_strict(data, where)
    if errs:
        return None, [Finding("query-plan-shape", f.where, f.message) for f in errs]
    findings = _keys(doc, PLAN_REQUIRED, PLAN_OPTIONAL, f"{where}#", "a query plan")
    if findings:
        return None, findings
    if doc["kind"] != PLAN_KIND or doc["version"] != PLAN_VERSION:
        findings.append(Finding("query-plan-shape", f"{where}#/kind", f"kind is {PLAN_KIND!r} and version is "
                                f"{PLAN_VERSION!r} (format version 1)"))
    if doc["candidate"] not in CANDIDATES:
        findings.append(Finding("query-plan-shape", f"{where}#/candidate", f"candidate is one of "
                                f"{', '.join(CANDIDATES)}"))
    if "note" in doc and not isinstance(doc["note"], str):
        findings.append(Finding("query-plan-shape", f"{where}#/note", "a note is one string"))
    queries = doc["queries"]
    if not isinstance(queries, list) or not queries:
        return None, findings + [Finding("query-plan-shape", f"{where}#/queries", "queries is a list of at least "
                                         "one query")]
    if len(queries) > MAX_QUERIES:
        return None, findings + [Finding("query-plan-cap", f"{where}#/queries", f"at most {MAX_QUERIES} queries; "
                                         f"the plan has {len(queries)}")]
    out, seen = [], set()
    for i, query in enumerate(queries):
        at = f"{where}#/queries/{i}"
        errs = _keys(query, QUERY_REQUIRED, QUERY_OPTIONAL, at, "a query")
        if errs:
            findings += errs
            continue
        qid, lang, patterns = query["id"], query.get("language"), query["patterns"]
        if not isinstance(qid, str) or not SLUG.fullmatch(qid):
            findings.append(Finding("query-plan-shape", f"{at}/id", "a query's id is a slug ^[a-z0-9][a-z0-9_-]*$"))
        elif qid in seen:
            findings.append(Finding("query-plan-id-duplicate", f"{at}/id", f"the query id {q(qid)} is used twice"))
        else:
            seen.add(qid)
        if "language" in query and (not isinstance(lang, str) or not LANGUAGE.fullmatch(lang)):
            findings.append(Finding("query-plan-shape", f"{at}/language", "a language is an ISO 639-3 code or mul "
                                    "(three lower-case letters)"))
        if "note" in query and not isinstance(query["note"], str):
            findings.append(Finding("query-plan-shape", f"{at}/note", "a note is one string"))
        if not isinstance(patterns, list) or not patterns:
            findings.append(Finding("query-plan-shape", f"{at}/patterns", "patterns is a list of at least one "
                                    "pattern"))
            continue
        if len(patterns) > MAX_PATTERNS:
            findings.append(Finding("query-plan-cap", f"{at}/patterns", f"at most {MAX_PATTERNS} patterns per "
                                    f"query; this one has {len(patterns)}"))
            continue
        for j, pattern in enumerate(patterns):
            try:
                check_pattern(pattern)
            except PatternError as exc:
                findings.append(Finding(exc.rule, f"{at}/patterns/{j}", str(exc)))
        out.append(Query(qid, lang, tuple(patterns)))
    if findings:
        return None, findings
    return Plan(doc["candidate"], tuple(out)), []


def compile_plan(plan: Plan) -> list:
    """Each query's patterns compiled. Called only on a plan :func:`load_plan` accepted, so every pattern has passed
    the subset check; this is the one use made of pattern text."""
    return [[re.compile(p) for p in qy.patterns] for qy in plan.queries]


# --------------------------------------------------------------------------- reading the plan (section 6, 7)
def read_plan(study, index: int) -> tuple:
    """The bytes of enumeration *index*'s plan, read once: ``(ResolvedPath, bytes, [])`` or ``(None, None,
    findings)``. Inside the study or the repository (rule 1.6, no ``..``), no symbolic link in any component, a
    regular ``.json`` file under the cap."""
    ptr = f"/enumerations/{index}/query_plan"
    where = f"{study.spec_rel}#{ptr}"
    rp = study.paths.get(ptr)
    if rp is None:
        return None, None, [Finding("query-plan-undeclared", where, "the enumeration declares no query_plan, so "
                                    "there is no plan to run (section 3)")]
    if not rp.repo_rel.endswith(".json"):
        return None, None, [Finding("query-plan-format", where, f"{q(rp.declared)} is not a .json file; a query "
                                    "plan is JSON (format version 1)")]
    data, errs = read_contained(study, rp.repo_rel, MAX_JSON_BYTES, "query-plan-read")
    return (rp, data, []) if not errs else (None, None, errs)


# --------------------------------------------------------------------------- the corpus
def text_works(study, text_rp) -> tuple:
    """The work slugs of the text store, in code-point order: every ``<slug>.jsonl`` in the text folder. A ``.jsonl``
    whose stem is not a slug is a finding; other names are not read (not ruled; the tool's choice)."""
    try:
        names = sorted(os.listdir(text_rp.real))
    except OSError as exc:
        return [], [Finding("query-plan-corpus", text_rp.repo_rel, f"cannot be listed: {reason(exc)}")]
    slugs, findings = [], []
    for name in names:
        if not name.endswith(".jsonl"):
            continue
        stem = name[:-len(".jsonl")]
        if not SLUG.fullmatch(stem):
            findings.append(Finding("query-plan-corpus", f"{text_rp.repo_rel}/{name}", "a text file is named "
                                    "<work slug>.jsonl with a slug ^[a-z0-9][a-z0-9_-]*$ (5.4)"))
            continue
        slugs.append(stem)
    return slugs, findings


@dataclass
class WorkInfo:
    language: str | None
    author: str | None


def read_works_file(study, works_rp, slug: str) -> tuple:
    """``(WorkInfo, bytes, [])`` or ``(None, None, findings)`` for ``<works>/<slug>.json`` (5.4): a JSON object; its
    ``stored_language``, or ``language`` when that is absent (a string, or absent); its ``author`` (a string, or
    absent). A missing works file is refused, not read as a work with no language (not ruled; the tool's choice)."""
    rel = f"{works_rp.repo_rel}/{slug}.json"
    data, errs = read_contained(study, rel, MAX_JSON_BYTES, "query-plan-works")
    if errs:
        return None, None, errs
    doc, errs = load_json_strict(data, rel)
    if errs or not isinstance(doc, dict):
        return None, None, [Finding("query-plan-works", rel, "a works file is a JSON object (5.4)")]
    lang = doc.get("stored_language", doc.get("language"))
    author = doc.get("author")
    if lang is not None and not isinstance(lang, str) or author is not None and not isinstance(author, str):
        return None, None, [Finding("query-plan-works", rel, "stored_language, language and author are strings "
                                    "(5.4)")]
    return WorkInfo(lang or None, author), data, []


def listing_sha256(files: list) -> str:
    """The corpus hash: the SHA-256 of the listing's canonical JSON (R1), every ``[repo path, SHA-256]`` in code-point
    order."""
    return sha256_bytes(canonical_json(sorted([list(f) for f in files])))


@dataclass
class Tally:
    loci: int = 0
    wider_only: int = 0
    works: set = field(default_factory=set)

    def as_json(self) -> dict:
        return {"loci": self.loci, "wider_only": self.wider_only, "works": len(self.works)}


def match(study, plan: Plan) -> dict:
    """Run *plan* over the whole text store. Returns ``{"findings": [[rule, where, message]], "files": [[rel, sha]],
    "counts": {...}, "skipped_works": [...], "candidates": [...]}``. Any finding means no candidate is to be used.

    Each text file is read, matched and released before the next; works files are read for every work when the
    plan needs them (F3; reading all of them, not only matched works, is the tool's choice, so the listing does not
    depend on the hits)."""
    out = {"findings": [], "files": [], "counts": {}, "skipped_works": [], "candidates": []}
    bad = lambda f: out["findings"].append([f.rule, f.where, f.message])  # noqa: E731
    text_rp, errs = folder(study, TEXT_POINTER)
    works_rp = None
    if not errs and plan.needs_works:
        if WORKS_POINTER not in study.paths:
            errs = [Finding("query-plan-works-missing", f"{study.spec_rel}#{WORKS_POINTER}", "the plan has a query "
                            "with a language, or its candidate is an author, so corpus.works is needed (F3)")]
        else:
            works_rp, errs = folder(study, WORKS_POINTER)
    if errs:
        for f in errs:
            bad(f)
        return out
    slugs, errs = text_works(study, text_rp)
    for f in errs:
        bad(f)
    compiled = compile_plan(plan)
    tallies = {qy.id: (Tally(), [Tally() for _ in qy.patterns]) for qy in plan.queries}
    found, skipped, total = set(), set(), 0
    for slug in slugs:
        info = WorkInfo(None, None)
        if works_rp is not None:
            info_or_none, data, errs = read_works_file(study, works_rp, slug)
            if errs:
                for f in errs:
                    bad(f)
                continue
            info = info_or_none
            if info.language is None and any(qy.language for qy in plan.queries):
                skipped.add(slug)  # L1 A: skipped by every query with a language, and counted
            total += len(data)
            out["files"].append([f"{works_rp.repo_rel}/{slug}.json", sha256_bytes(data)])
        corpus = Corpus()
        read_work(corpus, study, text_rp, slug)
        for f in corpus.findings:
            bad(f)
        out["files"] += [list(r) for r in corpus.read]
        total += sum(len(d) for d in corpus.data.values())
        if total > MAX_CORPUS_BYTES:
            bad(Finding("query-plan-cap", text_rp.repo_rel, f"the run read more than {MAX_CORPUS_BYTES} bytes of "
                        "text and works files; refused, not truncated"))
            return out
        loci = corpus.loci.get(slug, {})
        corpus = None  # released before the next file
        for locus, text in loci.items():
            if len(text.encode("utf-8")) > MAX_LOCUS_BYTES:
                bad(Finding("query-plan-cap", locus, f"the locus text is over {MAX_LOCUS_BYTES} bytes; refused"))
                continue
            plain = fold(text)
            wider = wide(text)
            hit = False
            for qy, pats in zip(plan.queries, compiled):
                if qy.language is not None and info.language != qy.language:
                    continue
                q_plain = q_wide = False
                q_tally, p_tallies = tallies[qy.id]
                for rx, tally in zip(pats, p_tallies):
                    hp = rx.search(plain) is not None
                    hw = not hp and wider != plain and rx.search(wider) is not None
                    if hp or hw:
                        tally.loci += 1
                        tally.wider_only += hw
                        tally.works.add(slug)
                    q_plain, q_wide = q_plain or hp, q_wide or hw
                if q_plain or q_wide:
                    hit = True
                    q_tally.loci += 1
                    q_tally.wider_only += not q_plain
                    q_tally.works.add(slug)
            if hit:
                if plan.candidate == "locus":
                    found.add(locus)
                elif plan.candidate == "work":
                    found.add(slug)
                else:
                    if not isinstance(info.author, str) or not SLUG.fullmatch(info.author):
                        bad(Finding("query-plan-candidate", f"{works_rp.repo_rel}/{slug}.json", "a matched work's "
                                    "author is a candidate id, and must be a slug ^[a-z0-9][a-z0-9_-]*$ (C-4)"))
                        continue
                    found.add(info.author)
    out["counts"] = {qid: dict(t.as_json(), patterns=[p.as_json() for p in ps]) for qid, (t, ps) in tallies.items()}
    out["skipped_works"] = sorted(skipped)
    out["files"] = sorted(out["files"])
    out["candidates"] = sorted(found)
    return out


def corpus_listing(study, needs_works: bool) -> tuple:
    """``(listing, findings)``: the files a run would read now, with their hashes, without matching (the
    re-hash of R2). Read one at a time under the same caps."""
    text_rp, errs = folder(study, TEXT_POINTER)
    works_rp = None
    if not errs and needs_works:
        works_rp, errs = folder(study, WORKS_POINTER) if WORKS_POINTER in study.paths else (None, [Finding(
            "query-plan-works-missing", f"{study.spec_rel}#{WORKS_POINTER}", "corpus.works is not declared")])
    if errs:
        return [], errs
    slugs, findings = text_works(study, text_rp)
    files, total = [], 0
    for slug in slugs:
        rels = [(f"{text_rp.repo_rel}/{slug}.jsonl", MAX_INPUT_BYTES)]
        if works_rp is not None:
            rels.append((f"{works_rp.repo_rel}/{slug}.json", MAX_JSON_BYTES))
        for rel, cap in rels:
            data, errs = read_contained(study, rel, cap, "query-plan-corpus")
            if errs:
                findings += errs
                continue
            total += len(data)
            if total > MAX_CORPUS_BYTES:
                return [], findings + [Finding("query-plan-cap", text_rp.repo_rel, "the corpus is over its total cap")]
            files.append([rel, sha256_bytes(data)])
    return sorted(files), findings


# --------------------------------------------------------------------------- the run record and the log row (R1, R2)
def record_rel(log_rel: str, enumeration: str, round_no: int) -> str:
    """``<log stem>.<enumeration>.r<round>.query-plan.json`` beside the log: from the enumeration's slug in the
    specification and the round number, never from text in a log row."""
    folder_rel, _, name = log_rel.rpartition("/")
    stem = name.rsplit(".", 1)[0] if "." in name else name
    out = f"{stem}.{enumeration}.r{int(round_no)}.query-plan.json"
    return f"{folder_rel}/{out}" if folder_rel else out


def build_record(*, enumeration: str, round_no: int, plan_rel: str, plan_sha: str, candidate: str, result: dict,
                 s0: str, unicode_version: str | None = None) -> bytes:
    """The run record (R1): canonical JSON, keys sorted, no timestamp; hashes, counts and slugs only (never locus text
    or a note). ``kind``, ``version``, ``enumeration``, ``round`` and ``candidate`` are added to the note's fields
    so that a record names the round it belongs to (not ruled; the tool's choice)."""
    return canonical_json({
        "kind": RECORD_KIND, "version": PLAN_VERSION, "enumeration": enumeration, "round": int(round_no),
        "plan": {"path": plan_rel, "sha256": plan_sha},
        "corpus": {"sha256": listing_sha256(result["files"]), "files": sorted(result["files"])},
        "fold": {"readings": list(READINGS),
                 "unicodedata": unicode_version or unicodedata.unidata_version},
        "candidate": candidate,
        "counts": result["counts"],
        "skipped_works": {"count": len(result["skipped_works"]), "works": result["skipped_works"]},
        "candidates": result["candidates"],
        "s0": s0,
    })


def method_of(plan_sha: str, corpus_sha: str, record_sha: str) -> str:
    return f"{QUERY_PLAN} plan-sha256:{plan_sha} corpus-sha256:{corpus_sha} record-sha256:{record_sha}"


def candidate_ok(candidate: str, value) -> bool:
    """A candidate id checked before it reaches a record or a log (C-4): a locus ``<slug>#p<N>`` or a slug."""
    if not isinstance(value, str):
        return False
    return bool((LOCUS if candidate == "locus" else SLUG).fullmatch(value))


RECORD_KEYS = {"kind", "version", "enumeration", "round", "plan", "corpus", "fold", "candidate", "counts",
               "skipped_works", "candidates", "s0"}


HEX64 = re.compile(r"[0-9a-f]{64}")
TALLY_KEYS = {"loci", "wider_only", "works"}


def _count(v) -> bool:
    return isinstance(v, int) and not isinstance(v, bool) and v >= 0


def _hex(v) -> bool:
    return isinstance(v, str) and HEX64.fullmatch(v) is not None


def _tally(t, patterns: bool) -> bool:
    keys = TALLY_KEYS | ({"patterns"} if patterns else set())
    if not isinstance(t, dict) or set(t) != keys or not all(_count(t[k]) for k in TALLY_KEYS):
        return False
    return not patterns or (isinstance(t["patterns"], list) and bool(t["patterns"])
                            and all(_tally(x, False) for x in t["patterns"]))


def check_record_doc(doc, enumeration: str, round_no: int) -> str:
    """Why *doc* is not a well-formed run record of this round, or ''. Every field is type-checked, so a forged or
    damaged record is a finding, never a crash (C-4)."""
    if not isinstance(doc, dict) or set(doc) != RECORD_KEYS:
        return "the run record does not have exactly the record's fields"
    if doc["kind"] != RECORD_KIND or doc["version"] != PLAN_VERSION:
        return "the run record's kind or version is not this runner's"
    rnd = doc["round"]
    if doc["enumeration"] != enumeration or isinstance(rnd, bool) or not isinstance(rnd, int) or rnd != round_no:
        return "the run record is for another enumeration or round"
    plan, corpus = doc["plan"], doc["corpus"]
    if not (isinstance(plan, dict) and set(plan) == {"path", "sha256"} and isinstance(plan["path"], str)
            and _hex(plan["sha256"]) and isinstance(corpus, dict) and set(corpus) == {"sha256", "files"}
            and _hex(corpus["sha256"]) and isinstance(corpus["files"], list)
            and all(isinstance(f, list) and len(f) == 2 and isinstance(f[0], str) and _hex(f[1])
                    for f in corpus["files"])):
        return "the run record's plan or corpus is malformed"
    if listing_sha256(corpus["files"]) != corpus["sha256"]:
        return "the run record's corpus hash is not the hash of its own listing"
    if not _hex(doc["s0"]):
        return "the run record's s0 is not a SHA-256 (64 lower-case hex characters)"
    fold_doc = doc["fold"]
    if not (isinstance(fold_doc, dict) and set(fold_doc) == {"readings", "unicodedata"}
            and fold_doc["readings"] == list(READINGS) and isinstance(fold_doc["unicodedata"], str)):
        return "the run record's fold is malformed"
    counts = doc["counts"]
    if not (isinstance(counts, dict) and all(SLUG.fullmatch(k) and _tally(v, True) for k, v in counts.items())):
        return "the run record's counts are malformed"
    skipped = doc["skipped_works"]
    if not (isinstance(skipped, dict) and set(skipped) == {"count", "works"} and isinstance(skipped["works"], list)
            and all(isinstance(w, str) and SLUG.fullmatch(w) for w in skipped["works"])
            and skipped["works"] == sorted(set(skipped["works"])) and skipped["count"] == len(skipped["works"])
            and _count(skipped["count"])):
        return "the run record's skipped_works is malformed"
    cands = doc["candidates"]
    if doc["candidate"] not in CANDIDATES or not isinstance(cands, list) \
            or not all(candidate_ok(doc["candidate"], c) for c in cands) or cands != sorted(set(cands)):
        return "the run record's candidates are not sorted, distinct, well-formed ids"
    return ""


def check_logged_round(study, index: int, log_rel: str, row: dict, round_no: int, seen: set,
                       pending: dict | None = None) -> list:
    """Why a log row whose ``method`` begins ``query-plan`` is not a round the runner recorded (R2), as messages; an
    empty list accepts it. The record's path is built from the enumeration's slug and *round_no*. *pending* maps a
    record path to bytes not yet written (the runner checks its new row against its record before the write)."""
    enumeration = study.spec["enumerations"][index]
    m = METHOD.fullmatch(row["method"])
    if m is None:
        return ["a query-plan round's method is exactly 'query-plan plan-sha256:<64 hex> corpus-sha256:<64 hex> "
                "record-sha256:<64 hex>', lower-case hex; a query-plan method is written by survey-queryplan only"]
    plan_sha, corpus_sha, record_sha = m.groups()
    plan_rp = study.paths.get(f"/enumerations/{index}/query_plan")
    if plan_rp is None:
        return ["the enumeration declares no query_plan, so no query-plan round can be in its log"]
    rel = record_rel(log_rel, enumeration["id"], round_no)
    if pending and rel in pending:
        data = pending[rel]
    else:
        data, errs = read_contained(study, rel, MAX_INPUT_BYTES, "query-plan-record")
        if errs:
            return [f"its run record cannot be used: {errs[0].message}"]
    if sha256_bytes(data) != record_sha:
        return [f"the run record {q(rel)} does not have the SHA-256 the method names"]
    doc, errs = load_json_strict(data, rel)
    why = errs[0].message if errs else check_record_doc(doc, enumeration["id"], round_no)
    if why:
        return [why]
    if canonical_json(doc) != data:
        return ["the run record is not canonical JSON"]
    if doc["plan"]["path"] != plan_rp.repo_rel:
        return [f"the run record's plan path {q(doc['plan']['path'])} is not the enumeration's query_plan "
                f"{q(plan_rp.repo_rel)}"]
    if doc["plan"]["sha256"] != plan_sha or doc["corpus"]["sha256"] != corpus_sha:
        return ["the run record's plan or corpus hash is not the one the method names"]
    cands = doc["candidates"]
    new_ids = sorted(set(cands) - seen)
    if row["candidates"] != str(len(cands)) or row["new_ids"] != ";".join(new_ids):
        return ["the row's candidates and new_ids do not agree with its run record's candidates and the earlier "
                "rounds"]
    return []


# --------------------------------------------------------------------------- the child (survey_plan_launch.py)
def child_main() -> int:
    """Run :func:`match` for the parent: stdin is canonical JSON ``{root, project, spec_sha256, plan, plan_sha256}``,
    stdout the result as canonical JSON. The specification and the plan are the bytes the parent checked."""
    from survey_spec import load_study  # imported here: the parent's own import of this module does not need it

    payload = json.loads(sys.stdin.buffer.read().decode("utf-8"))
    study = load_study(payload["project"], Path(payload["root"]))
    plan_bytes = payload["plan"].encode("utf-8")
    if (study.spec is None or not study.ok or sha256_bytes(study.spec_bytes) != payload["spec_sha256"]
            or sha256_bytes(plan_bytes) != payload["plan_sha256"]):
        result = {"findings": [["query-plan-child", study.spec_rel, "the specification or plan changed after it "
                                "was checked; nothing is run"]]}
    else:
        plan, errs = load_plan(plan_bytes, "plan")
        result = match(study, plan) if plan is not None else {
            "findings": [[f.rule, f.where, f.message] for f in errs]}
    sys.stdout.buffer.write(canonical_json(result))
    return 0


if __name__ == "__main__":
    sys.dont_write_bytecode = True
    if sys.argv[1:] != ["--child"]:
        print("survey_plan.py is run by survey_queryplan.py; use survey-queryplan", file=sys.stderr)
        sys.exit(2)
    sys.exit(child_main())
