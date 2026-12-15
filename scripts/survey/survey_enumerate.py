"""``survey-enumerate <project> <enumeration id>`` and, to record a round, ``--date <date>`` with one of
``--candidates <file> --method <text> [--queries <text>]`` or ``--candidates <file> --closed-list``, and ``--note <text>`` (contract section 7, line 939; 4.4, lines 451-465; 6.1, line 797): record an enumeration round
in the enumeration's log and report the stopping rule.

- **The log** is the file the enumeration's ``log`` names (line 456): CSV, every cell quoted, lines ending in LF, the
  columns ``enumeration, round, date, method, queries, candidates, new, new_share, new_ids, note`` (line 453). A log
  that is not exactly in that form, or whose rows do not add up (``round`` 1, 2, ...; ``new`` the number of
  ``new_ids``; ``new_share`` ``new / candidates`` to four decimals; an id new in one round only), is refused
  (``enumeration-log-columns``, ``enumeration-log-form``, ``enumeration-log-row``) and nothing is written.
- **A round** is appended as one row, in the same guarded write as every other survey output (``write_outputs``,
  with the log as its one unrecorded file, as the frame-change log is). The tool supplies ``round``, ``candidates``,
  ``new``, ``new_share`` and ``new_ids``; the author gives ``date`` (rule 1.5: the tool never reads the clock),
  ``method``, ``queries`` and ``note``. A candidate is *new* when no earlier round of this enumeration listed it in
  ``new_ids``. A round with no candidates is refused and not logged (line 458).
- **Gate S0** must let the stage run (6.1, line 797: enumeration refuses without it; ``require_gate``). Reporting
  without recording reads no gate and writes nothing.
- **The stopping rule** is computed from the log's rows only (line 457), and printed: ``saturation`` from the last
  ``rounds_without_new`` rows' ``new_share``; ``exhaustive-corpus`` from a round the query-plan runner
  (``survey-queryplan``) recorded, met when its plan and corpus hashes equal the current plan's and corpus's
  (re-hashed, not re-run: reported as checked for consistency; ``survey-queryplan --verify`` re-runs it);
  ``closed-list`` from a row recorded with ``--closed-list``; ``legacy-unrecorded`` always (line 465).
- ``--closed-list`` records a round whose candidates are exactly the enumeration's
  ``seeds``, with ``method`` ``closed-list``. Neither ``closed-list`` nor a ``method`` beginning ``query-plan`` may be
  given by hand (``enumeration-method-reserved``): a stopping rule cannot be met by assertion (line 457). Reading the
  log, a ``closed-list`` row is refused unless the enumeration declares ``seeds``, its ``candidates`` is the number
  of distinct seeds and every id in its ``new_ids`` is a seed; a row whose method begins ``query-plan`` is refused
  (``enumeration-log-row``) unless it is a round the runner recorded: its method parses in full, and its run record
  exists at the path built from the enumeration's slug and the round number and agrees with it
  (``survey_plan.check_logged_round``, design note R2).
- **The log is not signed.** These checks are of form: a hand edit that keeps the form is not detected, so the log
  is not tamper-evident. What it records is as trustworthy as the repository's history of it.

Exit 0 when the round is written (or when only reporting), 1 when refused, 2 on a usage error.
"""
from __future__ import annotations

import csv
import io
import os
import sys
from decimal import Decimal
from fractions import Fraction
from pathlib import Path
from typing import NamedTuple, Optional, Union

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
sys.dont_write_bytecode = True

from survey_core import (  # noqa: E402
    Finding, ResolvedPath, SurveyUsageError, parse_args, print_findings, q, read_capped, reason, refuse, safe,
    sha256_bytes, split_flags, symlink_components, unsafe_chars, usage_exit,
)
from survey_final import locate_in_study  # noqa: E402
from survey_finalize import write_outputs  # noqa: E402
from survey_gates import REFUSES, require_gate  # noqa: E402
from survey_plan import (  # noqa: E402
    METHOD, QUERY_PLAN, check_logged_round, corpus_listing, listing_sha256, load_plan, read_plan,
)
from survey_provenance import MAX_INPUT_BYTES  # noqa: E402
from survey_spec import Study, load_study  # noqa: E402

PROG = "survey_enumerate.py"
TOOL = "survey-enumerate"
GATE = "S0"
COLUMNS = ("enumeration", "round", "date", "method", "queries", "candidates", "new", "new_share", "new_ids", "note")
CLOSED_LIST = "closed-list"
VALUE_FLAGS = ("--date", "--candidates", "--method", "--queries", "--note")
SWITCHES = ("--closed-list",)


def parse(argv: list) -> tuple:
    """``(root, project, enumeration id, round)``: *round* is None (report only) or the flags given."""
    args = list(argv)
    usage = (f"usage: {PROG} [--root DIR] <project> <enumeration id> [--date <date> (--candidates <file> "
             "(--method <text> [--queries <text>] | --closed-list)) [--note <text>]]")
    args, found = split_flags(args, VALUE_FLAGS, SWITCHES, usage)
    root, project, extra = parse_args(args, PROG, ("enumeration id",))
    if not found:
        return root, project, extra[0], None
    closed, cands = "--closed-list" in found, "--candidates" in found
    ok = "--date" in found and (
        (cands and closed and not ("--method" in found or "--queries" in found))
        or (cands and not closed and "--method" in found))
    if not ok:
        raise SurveyUsageError(usage)
    return root, project, extra[0], found


# --------------------------------------------------------------------------- the log (4.4, lines 451-458)
def share(new: int, candidates: int) -> str:
    """``new / candidates`` to four decimals, rounded half up (line 455; the rounding is this tool's choice)."""
    scaled = Fraction(new, candidates) * 10000
    whole = int(scaled + Fraction(1, 2))
    return f"{whole // 10000}.{whole % 10000:04d}"


def log_bytes(rows: list) -> bytes:
    """The log as written: every cell quoted, LF (line 451)."""
    buf = io.StringIO()
    writer = csv.writer(buf, quoting=csv.QUOTE_ALL, lineterminator="\n")
    writer.writerow(COLUMNS)
    for r in rows:
        writer.writerow([r[c] for c in COLUMNS])
    return buf.getvalue().encode("utf-8")


def _whole(text: str) -> int | None:
    return int(text) if text.isascii() and text.isdigit() and str(int(text)) == text else None


def read_log(data: bytes | None, rel: str, enumeration: str, seeds, plan_check=None) -> tuple:
    """``(rows, findings)``. Absent (None) is a log with no rounds (section 3 lets it be absent). *seeds* is the
    enumeration's declared ``seeds`` (None when it declares none): a ``closed-list`` row is accepted only where its
    ``candidates`` is the number of distinct seeds and every id in its ``new_ids`` is a seed. A row whose method
    begins ``query-plan`` is accepted only when *plan_check* ``(row, round, ids new before it)`` returns no message
    (R2); with no *plan_check*, never. The log is not signed, so this is a check of consistency, not of origin."""
    if data is None:
        return [], []
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError as exc:
        return [], [Finding("enumeration-log-form", rel, f"not UTF-8: {reason(exc)}")]
    try:
        parsed = list(csv.reader(io.StringIO(text, newline="")))
    except csv.Error as exc:
        return [], [Finding("enumeration-log-form", rel, f"not CSV: {reason(exc)}")]
    if not parsed or tuple(parsed[0]) != COLUMNS:
        return [], [Finding("enumeration-log-columns", rel, f"the columns are exactly {', '.join(COLUMNS)} (4.4)")]
    if any(len(r) != len(COLUMNS) for r in parsed[1:]):
        return [], [Finding("enumeration-log-columns", rel, "a row does not have the log's ten cells")]
    rows = [dict(zip(COLUMNS, r)) for r in parsed[1:]]
    if log_bytes(rows) != data:
        return [], [Finding("enumeration-log-form", rel, "the log is not in the form this tool writes: every cell "
                            "quoted, lines ending in LF, nothing else (4.4, line 451)")]
    findings, seen = [], set()
    for n, r in enumerate(rows, start=1):
        at = f"{rel}:{n + 1}"
        bad = lambda msg: findings.append(Finding("enumeration-log-row", at, msg))  # noqa: E731
        if r["enumeration"] != enumeration:
            bad(f"the row is for enumeration {q(r['enumeration'])}, not {q(enumeration)}; each enumeration writes "
                "its own log (line 456)")
            continue
        rnd, cand, new = _whole(r["round"]), _whole(r["candidates"]), _whole(r["new"])
        if rnd != n:
            bad(f"round is {q(r['round'])}; rounds are numbered 1, 2, ... in order")
        if cand is None or cand < 1 or new is None or new > cand:
            bad("candidates is a whole number of at least 1 and new a whole number no greater than it (line 458)")
            continue
        if r["new_share"] != share(new, cand):
            bad(f"new_share is {q(r['new_share'])}, not new / candidates to four decimals ({share(new, cand)})")
        ids = r["new_ids"].split(";") if r["new_ids"] else []
        if len(ids) != new or len(set(ids)) != len(ids) or ids != sorted(ids) or "" in ids:
            bad("new_ids lists exactly new distinct ids, in code-point order")
        again = sorted(set(ids) & seen)
        if again:
            bad(f"{q(again)} were new in an earlier round already")
        before = set(seen)
        seen.update(ids)
        if r["date"] == "" or r["method"] == "":
            bad("date and method are given in every row")
        if r["method"].startswith(QUERY_PLAN):
            why = (["a query-plan round is accepted only with its run record (R2)"] if plan_check is None
                   else plan_check(r, n, before))
            for msg in why:
                bad(f"method {q(r['method'][:40])}: {msg}")
        elif r["method"] == CLOSED_LIST:
            listed = set(seeds or [])
            if not listed or cand != len(listed) or not set(ids) <= listed:
                bad("a closed-list round's candidates are exactly the enumeration's seeds (line 464): candidates is "
                    "the number of distinct seeds and every new id is a seed" +
                    ("" if listed else "; the enumeration declares no seeds"))
    return rows, findings


def known_ids(rows: list) -> set:
    """Every id in the ``new_ids`` of *rows*. Shared by ``survey-enumerate`` and ``survey-queryplan``."""
    return {i for r in rows for i in (r["new_ids"].split(";") if r["new_ids"] else [])}


# --------------------------------------------------------------------------- the stopping rule (lines 460-465)
def stopping_rule(enumeration: dict, rows: list, current=None) -> tuple:
    """``(met, explanation)``, from the log's rows only (line 457). For ``exhaustive-corpus``, *current* is a callable
    giving ``(plan sha256, corpus sha256, why not)`` for the plan and corpus as they are now (re-hashed, not re-run;
    R2); the log's query-plan rows were already checked against their run records when the log was read."""
    rule = enumeration["stopping_rule"]
    kind = rule["kind"]
    if kind == "legacy-unrecorded":
        return True, "legacy-unrecorded: met; it records that no log was kept (line 465)"
    if kind == "saturation":
        k, limit = rule["rounds_without_new"], Fraction(Decimal(str(rule["min_new_share"])))
        last = rows[-k:]
        met = len(rows) >= k and all(Fraction(Decimal(r["new_share"])) <= limit for r in last)
        shares = ", ".join(r["new_share"] for r in last) or "none"
        return met, (f"saturation: {'met' if met else 'not met'}; the last {k} round(s) need new_share no greater "
                     f"than {rule['min_new_share']}; {len(rows)} round(s) recorded, the last {min(k, len(rows))}: "
                     f"{shares}")
    if kind == "exhaustive-corpus":
        return exhaustive(rows, current)
    hit = [r["round"] for r in rows if r["method"] == CLOSED_LIST]
    return bool(hit), ("closed-list: " + (f"met by round {hit[0]}, which went through the whole list" if hit else
                       "not met; no round went through the whole list (line 464)"))


def exhaustive(rows: list, current) -> tuple:
    """``exhaustive-corpus`` (4.4, line 463; R2): met by a runner's round whose plan and corpus hashes are the current
    ones."""
    runs = [(r["round"], METHOD.fullmatch(r["method"])) for r in rows if r["method"].startswith(QUERY_PLAN)]
    runs = [(rnd, m.group(1), m.group(2)) for rnd, m in runs if m is not None]
    if not runs:
        return False, ("exhaustive-corpus: not met; no round recorded by the query-plan runner (survey-queryplan) "
                       "ran the whole query plan over the corpus (line 463)")
    plan_sha, corpus_sha, why = current() if current is not None else (None, None, "not computed")
    if why:
        return False, f"exhaustive-corpus: not met; the current plan and corpus cannot be re-hashed: {why}"
    hit = [rnd for rnd, p, c in runs if p == plan_sha and c == corpus_sha]
    if hit:
        return True, (f"exhaustive-corpus: met by round {hit[-1]}, which ran the current query plan over the current "
                      "corpus; checked for consistency, not re-run (the plan and corpus were re-hashed; "
                      "survey-queryplan --verify re-runs it)")
    return False, (f"exhaustive-corpus: not met; round(s) {', '.join(r for r, _p, _c in runs)} ran an earlier plan "
                   "or corpus")


def current_hashes(study, index: int):
    """A callable for :func:`stopping_rule`: the current plan's SHA-256 and the corpus listing's (R2)."""
    def compute():
        _rp, data, errs = read_plan(study, index)
        if errs:
            return None, None, errs[0].message
        plan, errs = load_plan(data, "plan")
        if errs:
            return None, None, "the plan does not load: " + errs[0].message
        listing, errs = corpus_listing(study, plan.needs_works)
        if errs:
            return None, None, errs[0].message
        return sha256_bytes(data), listing_sha256(listing), ""
    return compute


def plan_checker(study, index: int, log_rel: str, pending: dict | None = None):
    """The *plan_check* of :func:`read_log` for enumeration *index* (R2)."""
    return lambda row, n, before: check_logged_round(study, index, log_rel, row, n, before, pending)


# --------------------------------------------------------------------------- candidates
def read_candidates(study, declared: str) -> tuple:
    """``(rel, data, ids, findings)`` from a file inside the study's folder: one id per line (CR LF read as LF), blank
    lines skipped. An id is not empty, has no ``;`` (the separator of ``new_ids``), no white space at either end and
    no control, format or line-separator character, and is listed once."""
    rp, errors = locate_in_study(study, declared, "candidates")
    if errors:
        return None, None, [], errors
    try:
        data = read_capped(study.repo_root.joinpath(*rp.repo_rel.split("/")), MAX_INPUT_BYTES)
    except OSError as exc:
        return None, None, [], [Finding("enumeration-candidates", rp.repo_rel, f"cannot be read: {reason(exc)}")]
    if data is None:
        return None, None, [], [Finding("enumeration-candidates", rp.repo_rel, f"larger than {MAX_INPUT_BYTES} bytes")]
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError as exc:
        return None, None, [], [Finding("enumeration-candidates", rp.repo_rel, f"not UTF-8: {reason(exc)}")]
    ids, findings, seen = [], [], set()
    for n, line in enumerate(text.split("\n"), start=1):
        line = line[:-1] if line.endswith("\r") else line
        if line == "":
            continue
        at = f"{rp.repo_rel}:{n}"
        if ";" in line or line != line.strip() or unsafe_chars(line):
            findings.append(Finding("enumeration-candidate-id", at, f"{q(line)} is not a candidate id: no ';', no "
                                    "white space at either end, no control or format character"))
        elif line in seen:
            findings.append(Finding("enumeration-candidate-duplicate", at, f"{q(line)} is listed twice"))
        else:
            seen.add(line)
            ids.append(line)
    return rp.repo_rel, data, sorted(ids), findings


def check_facts(found: dict) -> list:
    out = []
    for flag in ("--date", "--method", "--queries", "--note"):
        value = found.get(flag)
        if value is None:
            continue
        if flag in ("--date", "--method") and value == "":
            out.append(Finding("enumeration-fact", flag, f"{flag} is empty; the author gives it (rule 1.5)"))
        elif unsafe_chars(value):
            out.append(Finding("enumeration-fact", flag, f"{flag} holds a control, format or line-separator "
                               "character; a log row is one line"))
    method = found.get("--method", "")
    if method == CLOSED_LIST or method.startswith(QUERY_PLAN):
        out.append(Finding("enumeration-method-reserved", "--method", f"{q(method)} is written by the tool only "
                           "(--closed-list; a query-plan round only by survey-queryplan, with its run record): a "
                           "stopping rule is not met by assertion (line 457)"))
    return out


# --------------------------------------------------------------------------- the command
class Located(NamedTuple):
    """The enumeration ``locate_enumeration`` found: its index in the specification, the enumeration, its log's
    repository path and the log's path on disk."""
    index: int
    enumeration: dict
    log_rp: ResolvedPath
    log_path: Path


def locate_enumeration(root: Path, study: Study, enum_id: str) -> Union[Located, str]:
    """A ``Located``, or a refusal message (a ``str``). Prints any findings itself: the specification's findings
    when it is malformed, ``enumeration-unknown`` when it declares no *enum_id*. Checks that the study is well
    formed, declares *enum_id*, and that no component of its log path is a symbolic link. Shared by
    ``survey-enumerate`` and ``survey-queryplan``."""
    if study.spec is None or not study.ok:
        print_findings(study.findings)
        return f"{study.spec_rel} is malformed; nothing was written"
    index = next((i for i, e in enumerate(study.spec["enumerations"]) if e["id"] == enum_id), None)
    if index is None:
        print_findings([Finding("enumeration-unknown", f"{study.spec_rel}#/enumerations",
                                f"the study declares no enumeration {q(enum_id)}")])
        return "no such enumeration; nothing was written"
    log_rp = study.paths[f"/enumerations/{index}/log"]
    if symlink_components(root, log_rp.repo_rel):
        return f"a component of {q(log_rp.repo_rel)} is a symbolic link; nothing was written"
    return Located(index, study.spec["enumerations"][index], log_rp, root.joinpath(*log_rp.repo_rel.split("/")))


def refuse_legacy_unrecorded(study: Study, index: int, enumeration: dict) -> Optional[int]:
    """Exit code 1, with the finding printed, when *enumeration*'s stopping rule is ``legacy-unrecorded`` (no round
    is recorded for it); otherwise None. Shared by ``survey-enumerate`` and ``survey-queryplan``."""
    if enumeration["stopping_rule"]["kind"] != "legacy-unrecorded":
        return None
    print_findings([Finding("enumeration-legacy-unrecorded", f"{study.spec_rel}#/enumerations/{index}",
                            "the stopping rule legacy-unrecorded records that no log was kept (line 465); a "
                            "round is not recorded for it")])
    return refuse("nothing was written")


def main(argv=None, verifier=None) -> int:
    try:
        root, project, enum_id, found = parse(sys.argv[1:] if argv is None else argv)
        study = load_study(project, root)
    except SurveyUsageError as exc:
        return usage_exit(exc)
    located = locate_enumeration(root, study, enum_id)
    if isinstance(located, str):
        return refuse(located)
    index, enumeration, log_rp, log_path = located
    try:
        log_data = read_capped(log_path, MAX_INPUT_BYTES) if os.path.lexists(log_path) else None
    except OSError as exc:
        return refuse(f"{q(log_rp.repo_rel)} cannot be read: {reason(exc)}; nothing was written")
    if log_data is None and os.path.lexists(log_path):
        return refuse(f"{q(log_rp.repo_rel)} is larger than {MAX_INPUT_BYTES} bytes; nothing was written")
    check = plan_checker(study, index, log_rp.repo_rel)
    rows, findings = read_log(log_data, log_rp.repo_rel, enum_id, enumeration.get("seeds"), check)
    if findings:
        print_findings(findings)
        return refuse("the enumeration log is malformed (4.4, lines 451-458); correct it first; nothing was written")

    current = current_hashes(study, index)
    if found is None:
        return report(enumeration, rows, current)

    legacy = refuse_legacy_unrecorded(study, index, enumeration)
    if legacy is not None:
        return legacy
    facts = check_facts(found)
    if facts:
        print_findings(facts)
        return refuse("the round's facts are not usable; nothing was written")
    # The gate before anything is read or run (6.1, line 797; the note on require_gate).
    decision, gate_record, _status = require_gate(study, GATE, verifier=verifier)
    if decision == REFUSES:
        print_findings([Finding("enumeration-gate", f"gate {GATE}", f"gate {GATE} is {gate_record['state']} "
                                f"({gate_record.get('enforce') or 'not declared'}); the enumeration stage refuses "
                                "without it (6.1, line 797)")])
        return refuse("nothing was written")
    guards = {study.spec_rel: sha256_bytes(study.spec_bytes),
              log_rp.repo_rel: sha256_bytes(log_data) if log_data is not None else None}
    queries, note = found.get("--queries", ""), found.get("--note", "")
    rel, data, candidates, cand_findings = read_candidates(study, found["--candidates"])
    if cand_findings:
        print_findings(cand_findings)
        return refuse("the candidates file is not usable; nothing was written")
    guards[rel] = sha256_bytes(data)
    method = found.get("--method", "")
    if "--closed-list" in found:
        seeds = enumeration.get("seeds")
        if not seeds or sorted(set(seeds)) != candidates:
            print_findings([Finding("enumeration-closed-list", rel, "a closed-list round's candidates are "
                                    "exactly the enumeration's seeds, the declared list (line 464)" +
                                    ("" if seeds else "; the enumeration declares no seeds"))])
            return refuse("nothing was written")
        method = CLOSED_LIST
    if not candidates:
        print_findings([Finding("enumeration-empty-round", "candidates", "a round with no candidates is refused and "
                                "not logged: it found nothing, so it cannot count towards a stopping rule (line 458)")])
        return refuse("nothing was written")
    new_ids = sorted(set(candidates) - known_ids(rows))
    row = {"enumeration": enum_id, "round": str(len(rows) + 1), "date": found["--date"], "method": method,
           "queries": queries, "candidates": str(len(candidates)), "new": str(len(new_ids)),
           "new_share": share(len(new_ids), len(candidates)), "new_ids": ";".join(new_ids), "note": note}
    new_log = log_bytes(rows + [row])
    grown, again = read_log(new_log, log_rp.repo_rel, enum_id, enumeration.get("seeds"), check)
    if again or len(grown) != len(rows) + 1:
        print_findings(again)
        return refuse("the round does not make a well-formed log; nothing was written")
    code = write_outputs(root, study, [], guards, TOOL,
                         unrecorded=(log_rp.repo_rel, new_log, f"/enumerations/{index}/log"))
    if code == 0:
        print(safe(f"round {row['round']}: {row['candidates']} candidate(s), {row['new']} new, new_share "
                   f"{row['new_share']}; gate {GATE} {gate_record['state']}"))
        report_rule(enumeration, grown, current)
    return code


def report_rule(enumeration: dict, rows: list, current=None) -> bool:
    met, text = stopping_rule(enumeration, rows, current)
    print(safe(f"stopping rule {text}"))
    return met


def report(enumeration: dict, rows: list, current=None) -> int:
    print(safe(f"enumeration {q(enumeration['id'])}: {len(rows)} round(s), {len(known_ids(rows))} distinct new id(s)"))
    report_rule(enumeration, rows, current)
    return 0


if __name__ == "__main__":
    sys.exit(main())
