"""``survey-quotecheck <project>`` (contract section 7, line 945; 5.4, lines 779-789; rule 1.10, lines 59-62; rule
1.9): re-find each quotation of the evidence file at its locus in the local text store, or against its fetch receipt,
and print what was found. Writes nothing; opens no network connection.

- **A text-store locus** (a ``locator`` of the form ``<work slug>#p<N>``): the quotation is looked for in that line's
  ``text`` of ``<corpus.text>/<work slug>.jsonl`` (line 779). The corpus must be declared when any row needs it
  (``corpus-undeclared``, lines 771-772).
- **Any other locator**: the row is checked against its fetch receipt (4.4, lines 484-493), as it is already in the
  repository. Where there is no receipt to read (``evidence.receipts`` not declared, no ``url``, no receipt file) the
  row is marked as needing one and nothing is fetched: a receipt is written by a fetch, and this step fetches
  nothing (operator ruling, 2026-12-12). Such a row is not re-found, so in a counted tier of a ``draft`` or
  ``active`` study it is a ``quote-not-found`` error and the run exits 1 (not ruled; the tool's choice: fail closed). A receipt re-finds the quotation when its ``found`` is ``true`` and the
  quotation occurs in its ``context``. The fetched page cached in an ignored folder is not read: the contract gives
  that folder no declared place.
- **The comparison.** Rule 1.10's fold first; where that does not match, the wider fold of 5.4's paragraph of
  2026-12-12 (rule 1.10's fold, then the long s made ``s``, the operator's ruling, and the ligatures æ, œ and U+FB00 to U+FB06 expanded). Each
  quotation's line says whether the match needed the wider fold. Rule 1.10's fold itself is unchanged.
- **A quotation is re-found only when it is a substring at its locus** (line 789), under one of the two folds. A
  suspected column splice is reported beside a quotation that was found (the matched span crosses a line break in the
  stored text); it never makes a quotation found, and never makes one not found.
- **What fails** (line 782-784): a row in a counted tier whose quotation is not re-found, in a ``draft`` or ``active``
  study (``quote-not-found``). In a ``legacy`` study it is reported and counted. A row in a tier that is not counted
  is reported only. A malformed receipt (``receipt-malformed``) or text store (``corpus-*``) fails the run.

Exit 0 when nothing fails, 1 otherwise, 2 on a usage error.
"""
from __future__ import annotations

import os
import re
import sys
import unicodedata
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
sys.dont_write_bytecode = True

from survey_core import (  # noqa: E402
    SOFT_HYPHEN, WIDER, Finding, SurveyUsageError, fold, parse_args, print_findings, q, read_capped, reason, refuse,
    safe, usage_exit, wide,
)
from survey_corpus import TEXT_POINTER, Corpus, folder, read_work  # noqa: E402
from survey_evidence import COLUMNS as EVIDENCE_COLUMNS, LOCUS, receipt_problem  # noqa: E402
from survey_provenance import MAX_INPUT_BYTES  # noqa: E402
from survey_spec import load_study  # noqa: E402
from survey_tables import rows_from_bytes  # noqa: E402

PROG = "survey_quotecheck.py"
#: The receipt problems that mean there is no receipt to read: the row needs a fetch, which this step does not make.
NEEDS_RECEIPT = ("receipts-undeclared", "receipt-url", "receipt-missing")
_SPACE = re.compile(r"\s")


def folded_with_map(text: str, wider: bool) -> tuple:
    """``(folded text, [index in *text* of each folded character])``, folding character by character as rule 1.10
    does, or ``None`` where the result is not exactly ``fold(text)`` (lower-casing a final sigma depends on its
    neighbours): the map serves only the splice note, which is then not made."""
    chars, where = [], []  # the folded characters and, beside them, the index in *text* of each (two flat lists)
    for i, ch in enumerate(text):
        for c in unicodedata.normalize("NFD", ch):
            if unicodedata.category(c).startswith("M"):
                continue
            for low in c.lower():
                if low != SOFT_HYPHEN:
                    chars.append(low)
                    where.append(i)
    out_c, out_i, n = [], [], 0
    while n < len(chars):  # a hyphen followed by white space goes, with that white space
        if chars[n] == "-" and n + 1 < len(chars) and _SPACE.match(chars[n + 1]):
            n += 1
            while n < len(chars) and _SPACE.match(chars[n]):
                n += 1
            continue
        out_c.append(chars[n])
        out_i.append(where[n])
        n += 1
    col_c, col_i = [], []
    for c, i in zip(out_c, out_i):  # each run of white space one space, none at either end
        if _SPACE.match(c):
            if col_c and col_c[-1] != " ":
                col_c.append(" ")
                col_i.append(i)
            continue
        col_c.append(c)
        col_i.append(i)
    if col_c and col_c[-1] == " ":
        col_c.pop()
        col_i.pop()
    if wider:
        wc, wi = [], []
        for c, i in zip(col_c, col_i):
            for x in c.translate(WIDER):
                wc.append(x)
                wi.append(i)
        col_c, col_i = wc, wi
    folded = "".join(col_c)
    if folded != (wide(text) if wider else fold(text)):
        return None
    return folded, col_i


def refind(quote: str, text: str) -> tuple:
    """``(found, needed the wider fold, splice suspected)`` for *quote* in *text*. A quotation that folds to nothing
    is never found: it would be a substring of anything."""
    for wider, f in ((False, fold), (True, wide)):
        needle, hay = f(quote), f(text)
        if needle and needle in hay:
            return True, wider, splice(needle, text, wider)
        if not needle:
            return False, False, False
    return False, False, False


MAX_SPLICE_CHECKS = 10_000


def splice(needle: str, text: str, wider: bool, *, max_checks: int = MAX_SPLICE_CHECKS) -> bool:
    """Whether every place the quotation matches crosses a line break in the stored text (a suspected splice across
    interleaved columns, 5.4 lines 785-789). A report only. It stops at the first match that crosses no line break,
    and caps the number of match checks at *max_checks* so repetitive text stays bounded in time as well as memory."""
    mapped = folded_with_map(text, wider)
    if mapped is None:
        return False
    hay, index = mapped
    start = hay.find(needle)
    if start == -1:
        return False
    checks = 0
    while start != -1 and checks < max_checks:
        checks += 1
        if text.find("\n", index[start], index[start + len(needle) - 1] + 1) == -1:
            return False
        start = hay.find(needle, start + 1)
    return True


def main(argv=None) -> int:
    try:
        root, project, _extra = parse_args(sys.argv[1:] if argv is None else argv, PROG)
        study = load_study(project, root)
    except SurveyUsageError as exc:
        return usage_exit(exc)
    if study.spec is None or not study.ok:
        print_findings(study.findings)
        return refuse(f"{study.spec_rel} is malformed")
    spec = study.spec
    if spec["evidence"]["format"] != "survey-evidence-0":
        return refuse("the evidence is in a plug-in format, which this version does not load")
    ev_rp = study.paths["/evidence/file"]
    try:
        data = read_capped(root.joinpath(*ev_rp.repo_rel.split("/")), MAX_INPUT_BYTES) \
            if os.path.lexists(ev_rp.real) else b""
    except OSError as exc:
        return refuse(f"{q(ev_rp.repo_rel)} cannot be read: {reason(exc)}")
    if data is None:
        return refuse(f"{q(ev_rp.repo_rel)} is larger than {MAX_INPUT_BYTES} bytes")
    rows, _sha = rows_from_bytes(data, ev_rp.repo_rel, EVIDENCE_COLUMNS, "columns")
    if rows.findings:
        print_findings(rows.findings)
        return refuse("the evidence file cannot be read")
    quoted = [(n, r) for n, r in rows.rows if r["quote"] != ""]
    slugs = sorted({LOCUS.fullmatch(r["locator"]).group(0).split("#")[0] for _n, r in quoted
                    if LOCUS.fullmatch(r["locator"])})
    corpus = Corpus()
    if slugs:
        text_rp, errs = folder(study, TEXT_POINTER)
        if errs:
            print_findings(errs)
            return refuse("rows cite text-store loci, and the text store cannot be read (5.4)")
        for slug in slugs:
            read_work(corpus, study, text_rp, slug)
        problems = [f for f in corpus.findings if f.rule != "corpus-work-missing"]
        if problems:
            print_findings(problems)
            return refuse("the text store is malformed (5.4)")

    counted, legacy = set(spec["evidence"]["counted_tiers"]), spec["status"] == "legacy"
    errors, reported = [], []
    tally = {"found": 0, "wider": 0, "not": 0, "receipt": 0, "splice": 0}
    for n, r in quoted:
        at = f"evidence row {n} ({q(r['id'])})"
        found, wider, spliced, status = False, False, False, ""
        locus = LOCUS.fullmatch(r["locator"])
        if r["locator"] == "":
            status = "not re-found: no locator"
        elif locus:
            text = corpus.loci.get(locus.group(0).split("#")[0], {}).get(r["locator"])
            if text is None:
                status = f"not re-found: no locus {r['locator']} in the text store"
            else:
                found, wider, spliced = refind(r["quote"], text)
                status = f"{'found' if found else 'NOT FOUND'} at {r['locator']}"
        else:
            problem, receipt = receipt_problem(study, r)
            if problem is not None and problem[0] in NEEDS_RECEIPT:
                status = f"needs a receipt ({problem[0]}); nothing was fetched"
                tally["receipt"] += 1
            elif problem is not None:
                errors.append(Finding(problem[0], at, problem[1]))
                status = f"not re-found: {problem[0]}"
            elif receipt["found"] is not True:
                status = "not re-found: the receipt says the quotation was not found"
            elif not isinstance(receipt.get("context"), str):
                status = "not re-found: the receipt has no context to re-find the quotation in"
            else:
                found, wider, _s = refind(r["quote"], receipt["context"])
                status = f"{'found' if found else 'NOT FOUND'} in the receipt's context"
        if found:
            tally["found"] += 1
            tally["wider"] += wider
            tally["splice"] += spliced
            status += " (needed the wider fold)" if wider else " (rule 1.10 fold)"
            if spliced:
                status += "; splice suspected: the match crosses a line break in the stored text (not checked " \
                          "further; read it at the locus)"
        else:
            tally["not"] += 1
            message = f"the quotation is not re-found ({status})"
            if r["tier"] in counted and not legacy:
                errors.append(Finding("quote-not-found", at, message + " (5.4)"))
            else:
                why = "a legacy study" if r["tier"] in counted else "a tier that is not counted"
                reported.append(Finding("quote-not-found", at, f"{message}; reported: {why} (5.4)"))
        print(safe(f"{r['id']}: {status}"))
    for f in reported:
        print(safe(f.line("REPORTED")))
    print_findings(errors)
    print(safe(f"quotecheck: {len(quoted)} quotation(s): {tally['found']} found ({tally['wider']} needed the wider "
               f"fold), {tally['not']} not re-found ({tally['receipt']} need a receipt); {tally['splice']} suspected "
               "splice(s). A re-found quotation is a string at its locus, no more (rule 1.9, 5.4)"))
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
