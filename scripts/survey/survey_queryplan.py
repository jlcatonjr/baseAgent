"""``survey-queryplan <project> <enumeration id> --date <date> [--note <text>] [--time-limit <seconds>]`` and
``survey-queryplan <project> <enumeration id> --verify [--strict] [--time-limit <seconds>]``: the query-plan runner (design note
``docs/design/survey-query-plan-runner.design-note.md``, ruled 2026-12-12; contract 4.4, 5.4, section 7).

**A run** records one round of the enumeration from its JSON query plan (format version 1, ``survey_plan``) run over
the local text store, and writes exactly two files: the run record ``<log stem>.<enumeration>.r<round>.query-plan.json``
beside the log, and one log row whose ``method`` is ``query-plan plan-sha256:<hex> corpus-sha256:<hex>
record-sha256:<hex>``. In order, refusing (exit 1, nothing written) at the first failure:

1. The specification loads; the enumeration exists, declares a ``query_plan`` and is not ``legacy-unrecorded``; the
   date and note are one line each.
2. Gate S0 is declared, its ``covers`` lists the plan (resolved, rule 1.6) and it is ``CLEARED``, in every study
   version (section 6 B). This is stricter than ``require_gate``: a ``build-only`` S0 and an undeclared S0 in a
   legacy study are refused too.
3. The plan's bytes are read once (inside the study or the repository, no symbolic link in any component, a regular
   ``.json`` file under the cap), their hash checked against S0's cleared manifest (``gate-bytes``), and those same
   bytes parsed. The plan file is never opened again.
4. The log is read and checked as ``survey-enumerate`` reads it, each earlier query-plan round against its record.
5. The matching runs in a child process under the wall-clock limit (``survey_plan_launch``); a killed run writes
   nothing.
6. Candidate ids are checked as a locus or a slug before they reach the record or the log; a run with no candidates
   is refused, its counts printed only (4.4).
7. The record and the row are written in one guarded write (``write_all``), every file read guarded by its hash.

**--verify** re-runs the plan over the corpus and compares the result with every query-plan round of the log whose
plan and corpus hashes are the current ones (R2 C; CI runs it with --strict before any freeze). It writes nothing and does not require S0 to run (not ruled; the tool's choice). Where S0's state
can be computed and is ``CLEARED``, each record's ``s0`` must be S0's current manifest hash and that manifest must
list the plan's bytes; otherwise the output says "S0 not checked" and no round is reported as a plain match. Exit 0
when every such round matches, 1 when one does not or the check cannot be made, 2 on a usage error.

**--verify --strict** (for CI; the S2qv wiring in ``.github/workflows/tests.yml``) also exits 1 when S0 is not
checked, and when a query-plan round of the log is not re-run because it ran an earlier plan or an earlier corpus:
a round that was not re-checked against S0 and re-run is not counted as verified. A log with no query-plan round
still exits 0.

**An earlier S0** (contract 13.12; design note ``docs/design/survey-s0-manifest-archive.design-note.md``, ruled
2026-12-13): a round whose ``s0`` is not S0's current hash still verifies, under ``--strict`` too, when the archived
manifest ``<ledger>/manifests/S0/sha256-<s0>.json`` hashes to its name, lists the specification first and the plan's
bytes, its sign-off verifies now (``survey_gates.verify_archived``), and no HALT binds it or the gate. Such a round
is always printed with its own label, "verified under earlier S0 sha256-<s0>". An ``UNAVAILABLE`` sign-off check is
"S0 not checked" for that round.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
sys.dont_write_bytecode = True

import survey_ledger  # noqa: E402
import survey_plan_launch  # noqa: E402
from survey_core import (  # noqa: E402
    Finding, SurveyUsageError, canonical_json, load_json_strict, parse_args, print_findings, q, refuse, safe,
    sha256_bytes, split_flags, symlink_components, usage_exit,
)
from survey_enumerate import (  # noqa: E402
    QUERY_PLAN, check_facts, current_hashes, known_ids, locate_enumeration, log_bytes, plan_checker, read_log,
    refuse_legacy_unrecorded, report_rule, share,
)
from survey_gates import (  # noqa: E402
    CLEARED, RUNS, UNAVAILABLE, cleared_bytes, manifest_rel, require_gate, verify_archived,
)
from survey_plan import (  # noqa: E402
    METHOD, build_record, check_record_doc, candidate_ok, listing_sha256, load_plan, method_of, read_contained,
    read_plan, record_rel,
)
from survey_provenance import MAX_INPUT_BYTES, WriteRefused, check_output_target, write_all  # noqa: E402
from survey_spec import load_study  # noqa: E402

PROG = "survey_queryplan.py"
GATE = "S0"
VALUE_FLAGS = ("--date", "--note", "--time-limit")
SWITCHES = ("--verify", "--strict")
MAX_LIMIT = 7 * 24 * 3600


def parse(argv: list) -> tuple:
    args = list(argv)
    usage = (f"usage: {PROG} [--root DIR] <project> <enumeration id> (--date <date> [--note <text>] | --verify [--strict]) "
             "[--time-limit <seconds>]")
    args, found = split_flags(args, VALUE_FLAGS, SWITCHES, usage)
    root, project, extra = parse_args(args, PROG, ("enumeration id",))
    verify = "--verify" in found
    if verify == ("--date" in found) or (verify and "--note" in found) or ("--strict" in found and not verify):
        raise SurveyUsageError(usage)
    if "--time-limit" in found:
        text = found["--time-limit"]
        if not (text.isascii() and text.isdigit() and 1 <= int(text) <= MAX_LIMIT):
            raise SurveyUsageError(f"--time-limit is a whole number of seconds from 1 to {MAX_LIMIT}")
    return root, project, extra[0], found


def counts_lines(result: dict, plan) -> list:
    out = []
    for qy in plan.queries:
        c = result["counts"].get(qy.id, {})
        out.append(f"query {qy.id}: {c.get('loci', 0)} loci in {c.get('works', 0)} work(s), "
                   f"{c.get('wider_only', 0)} only in the wider reading")
        for j, p in enumerate(c.get("patterns", [])):
            out.append(f"  pattern {j}: {p['loci']} loci in {p['works']} work(s), {p['wider_only']} only in the "
                       "wider reading")
    skipped = result.get("skipped_works", [])
    out.append(f"works skipped for want of a language: {len(skipped)}")
    return out


def run_child(root: Path, study, plan_data: bytes, limit: float, launcher) -> tuple:
    """``(result, findings)`` from the matching child. Its output is data: parsed strictly and checked."""
    payload = canonical_json({"root": str(root), "project": study.project,
                              "spec_sha256": sha256_bytes(study.spec_bytes), "plan": plan_data.decode("utf-8"),
                              "plan_sha256": sha256_bytes(plan_data)})
    status, out, why = launcher(payload, limit)
    if status != survey_plan_launch.FINISHED or out is None:
        rule = "query-plan-time-limit" if status == survey_plan_launch.KILLED else "query-plan-child"
        return None, [Finding(rule, "the run", why + "; nothing was written")]
    doc, errs = load_json_strict(out, "the run's result")
    if errs or not isinstance(doc, dict) or not isinstance(doc.get("findings"), list) or not all(
            isinstance(f, list) and len(f) == 3 for f in doc["findings"]):
        return None, [Finding("query-plan-child", "the run", "the matching process gave no usable result")]
    if doc["findings"]:
        return None, [Finding(str(f[0]), str(f[1]), str(f[2])) for f in doc["findings"]]
    if set(doc) != {"findings", "files", "counts", "skipped_works", "candidates"}:
        return None, [Finding("query-plan-child", "the run", "the matching process gave no usable result")]
    return doc, []


def _setup(root, project, enum_id):
    """``(setup, code)``: *setup* is ``(study, index, enumeration, log_rp, log_data, rows)`` and *code* None when all
    is well; otherwise *setup* is None and *code* the exit code of the refusal, already printed."""
    study = load_study(project, root)
    located = locate_enumeration(root, study, enum_id)
    if isinstance(located, str):
        return None, refuse(located)
    index, enumeration, log_rp, log_path = located
    log_data = None
    if os.path.lexists(log_path):
        log_data, errs = read_contained(study, log_rp.repo_rel, MAX_INPUT_BYTES, "enumeration-log-form")
        if errs:
            print_findings(errs)
            return None, refuse("the enumeration log cannot be read; nothing was written")
    rows, findings = read_log(log_data, log_rp.repo_rel, enum_id, enumeration.get("seeds"),
                              plan_checker(study, index, log_rp.repo_rel))
    if findings:
        print_findings(findings)
        return None, refuse("the enumeration log is malformed (4.4); correct it first; nothing was written")
    return (study, index, enumeration, log_rp, log_data, rows), None


def main(argv=None, verifier=None, time_limit=None, launcher=None) -> int:
    """*verifier*, *time_limit* (seconds, overriding ``--time-limit``) and *launcher* are for tests."""
    try:
        root, project, enum_id, found = parse(sys.argv[1:] if argv is None else argv)
        setup, code = _setup(root, project, enum_id)
    except SurveyUsageError as exc:
        return usage_exit(exc)
    if setup is None:
        return code
    limit = time_limit if time_limit is not None else int(found.get("--time-limit", survey_plan_launch.DEFAULT_LIMIT))
    launcher = launcher or survey_plan_launch.launch
    if "--verify" in found:
        return verify(root, setup, limit, launcher, verifier, strict="--strict" in found)
    return record_round(root, setup, found, limit, launcher, verifier)


def record_round(root, setup, found, limit, launcher, verifier) -> int:
    study, index, enumeration, log_rp, log_data, rows = setup
    legacy = refuse_legacy_unrecorded(study, index, enumeration)
    if legacy is not None:
        return legacy
    facts = check_facts({k: v for k, v in found.items() if k in ("--date", "--note")})
    if facts:
        print_findings(facts)
        return refuse("the round's facts are not usable; nothing was written")
    plan_rp, plan_data, errs = read_plan(study, index)
    if errs:
        print_findings(errs)
        return refuse("there is no plan this runner can read; nothing was written")
    gates = study.spec["signoffs"]["gates"]
    if GATE not in gates:
        print_findings([Finding("query-plan-gate", f"{study.spec_rel}#/signoffs/gates", f"gate {GATE} is not "
                                "declared; the runner needs S0 to cover and clear the plan in every study version, "
                                "a legacy study included (design note, section 6 B)")])
        return refuse("nothing was written")
    if plan_rp.identity not in study.covered(GATE):
        print_findings([Finding("query-plan-not-covered", f"{study.spec_rel}#/signoffs/gates/{GATE}/covers",
                                f"gate {GATE} does not cover the query plan {q(plan_rp.repo_rel)}; the runner runs "
                                "only a plan S0 covers, in every study version (section 6 B)")])
        return refuse("nothing was written")
    ledger = survey_ledger.check_ledger(study)
    guards = {}
    if ledger.rel is not None:
        m_rel = manifest_rel(ledger.rel, study.spec["id"], GATE)
        links = symlink_components(root, m_rel)
        if links:
            return refuse(f"a component of {q(m_rel)} is a symbolic link; nothing was written")
    decision, _record, status = require_gate(study, GATE, ledger, verifier=verifier)
    if decision != RUNS or status.state != CLEARED:
        print_findings([Finding("query-plan-gate", f"gate {GATE}", f"gate {GATE} is {status.state} "
                                f"({status.enforce or 'not declared'}); the runner runs only when S0 is CLEARED, "
                                "whatever its enforce value (section 6 B)")])
        return refuse("nothing was written")
    if ledger.rel is not None and status.request_sha256:
        guards[manifest_rel(ledger.rel, study.spec["id"], GATE)] = status.request_sha256
    # The plan's bytes, read once above, are the bytes S0's cleared manifest lists (@security condition 5).
    bytes_findings = cleared_bytes(study, GATE, status, [(plan_rp.repo_rel, plan_data)])
    if bytes_findings:
        print_findings(bytes_findings)
        return refuse("the plan is not the plan gate S0 cleared; nothing was written")
    plan, errs = load_plan(plan_data, plan_rp.repo_rel)
    if errs:
        print_findings(errs)
        return refuse("the query plan is malformed; nothing was written")
    result, errs = run_child(root, study, plan_data, limit, launcher)
    if errs:
        print_findings(errs)
        return refuse("the plan did not run; nothing was written")
    cands = result["candidates"]
    bad = [c for c in cands if not candidate_ok(plan.candidate, c)] if isinstance(cands, list) else [cands]
    if bad:
        print_findings([Finding("query-plan-candidate", "the run", f"{q(bad[:5])} are not {plan.candidate} ids "
                                "(a locus <work slug>#p<N>, or a slug); nothing reaches the record or the log (C-4)")])
        return refuse("nothing was written")
    if cands != sorted(set(cands)):
        print_findings([Finding("query-plan-candidate", "the run", "the candidates are not sorted and distinct; "
                                "nothing reaches the record or the log")])
        return refuse("nothing was written")
    for line in counts_lines(result, plan):
        print(safe(line))
    if not result["candidates"]:
        print_findings([Finding("query-plan-empty-round", "the run", "the plan found no candidate: a round with no "
                                "candidates is refused and not logged, and no run record is written (4.4, line 458; "
                                "operator ruling 2026-12-12); the counts above are printed only")])
        return refuse("nothing was written")
    round_no = len(rows) + 1
    plan_sha = sha256_bytes(plan_data)
    rec_rel = record_rel(log_rp.repo_rel, enumeration["id"], round_no)
    record = build_record(enumeration=enumeration["id"], round_no=round_no, plan_rel=plan_rp.repo_rel,
                          plan_sha=plan_sha, candidate=plan.candidate, result=result, s0=status.manifest_sha256)
    corpus_sha = listing_sha256(result["files"])
    new_ids = sorted(set(result["candidates"]) - known_ids(rows))
    n_cand = len(result["candidates"])
    row = {"enumeration": enumeration["id"], "round": str(round_no), "date": found["--date"],
           "method": method_of(plan_sha, corpus_sha, sha256_bytes(record)), "queries": str(len(plan.queries)),
           "candidates": str(n_cand), "new": str(len(new_ids)), "new_share": share(len(new_ids), n_cand),
           "new_ids": ";".join(new_ids), "note": found.get("--note", "")}
    new_log = log_bytes(rows + [row])
    # The new row is checked against the record in memory before anything is written (rule 1.2).
    pending = {rec_rel: record}
    grown, again = read_log(new_log, log_rp.repo_rel, enumeration["id"], enumeration.get("seeds"),
                            plan_checker(study, index, log_rp.repo_rel, pending))
    if again or len(grown) != len(rows) + 1:
        print_findings(again)
        return refuse("the round does not make a well-formed log with its record; nothing was written")
    rec_path = root.joinpath(*rec_rel.split("/"))
    existing = None
    if os.path.lexists(rec_path):
        existing, errs = read_contained(study, rec_rel, MAX_INPUT_BYTES, "query-plan-record")
        if errs or existing != record:
            print_findings([Finding("query-plan-record", rec_rel, "a file is already at this round's run record "
                                    "path and is not this run's record; it is never written over")])
            return refuse("nothing was written")
    log_pointer = f"/enumerations/{index}/log"
    try:
        check_output_target(study, rec_rel)
        check_output_target(study, log_rp.repo_rel, own_pointer=log_pointer)
    except WriteRefused as exc:
        return refuse(f"{exc}; nothing was written")
    guards.update({study.spec_rel: sha256_bytes(study.spec_bytes), plan_rp.repo_rel: plan_sha,
                   log_rp.repo_rel: sha256_bytes(log_data) if log_data is not None else None,
                   rec_rel: sha256_bytes(existing) if existing is not None else None})
    for rel, sha in result["files"]:
        guards[rel] = sha
    # The record before the row: interrupted between them, a record with no row is left, which the next run with
    # the same inputs writes again with the same bytes.
    try:
        write_all(root, [(rec_rel, record), (log_rp.repo_rel, new_log)], guards)
    except WriteRefused as exc:
        return refuse(f"{exc}; nothing was written")
    except OSError as exc:
        return refuse(f"the write did not complete: {exc.strerror or type(exc).__name__}")
    # Read back as an assertion only: the same check passed on the bytes in memory before the write.
    assert not read_log(new_log, log_rp.repo_rel, enumeration["id"], enumeration.get("seeds"),
                        plan_checker(study, index, log_rp.repo_rel))[1]
    print(safe(f"wrote: {rec_rel}"))
    print(safe(f"appended one entry: {log_rp.repo_rel}"))
    print(safe(f"round {row['round']}: {row['candidates']} candidate(s), {row['new']} new, new_share "
               f"{row['new_share']}; gate {GATE} {status.state}"))
    report_rule(enumeration, grown, current_hashes(study, index))
    return 0


def s0_check(study, plan_rel: str, plan_data: bytes, verifier, ledger=None) -> tuple:
    """``(manifest sha256 or None, why not)`` for ``--verify``: S0's current cleared manifest hash, when S0 is declared
    and ``CLEARED`` and its manifest lists the plan's bytes; else None and the reason S0 is not checked."""
    if GATE not in study.spec["signoffs"]["gates"]:
        return None, f"gate {GATE} is not declared"
    try:
        _decision, _record, status = require_gate(study, GATE, ledger, verifier=verifier)
    except OSError as exc:
        return None, f"gate {GATE} cannot be read: {exc.strerror or type(exc).__name__}"
    if status.state != CLEARED:
        return None, f"gate {GATE} is {status.state}"
    if cleared_bytes(study, GATE, status, [(plan_rel, plan_data)]):
        return "", f"gate {GATE}'s cleared manifest does not list the plan's current bytes"
    return status.manifest_sha256, ""


def verify(root, setup, limit, launcher, verifier=None, strict=False) -> int:
    """Re-run the plan and compare (R2 C). Nothing is written. *strict*: a round not re-run, or S0 not checked, fails."""
    study, index, enumeration, log_rp, _log_data, rows = setup
    runs = [r for r in rows if r["method"].startswith(QUERY_PLAN)]
    if not runs:
        print(safe(f"enumeration {q(enumeration['id'])}: no query-plan round to verify"))
        return 0
    plan_rp, plan_data, errs = read_plan(study, index)
    if errs:
        print_findings(errs)
        return refuse("the plan cannot be read; the rounds cannot be verified")
    plan, errs = load_plan(plan_data, plan_rp.repo_rel)
    if errs:
        print_findings(errs)
        return refuse("the query plan is malformed; the rounds cannot be verified")
    plan_sha = sha256_bytes(plan_data)
    current = [r for r in runs if METHOD.fullmatch(r["method"]).group(1) == plan_sha]
    unchecked = []
    for r in runs:
        if r not in current:
            print(safe(f"round {r['round']}: ran an earlier plan; not re-run"))
            unchecked.append(Finding("query-plan-verify", f"round {r['round']}", "ran an earlier plan; not re-run"))
    if not current:
        return strict_end(unchecked) if strict else 0
    try:
        ledger = survey_ledger.check_ledger(study)
    except OSError as exc:
        return refuse(f"the ledger folder cannot be read: {exc.strerror or type(exc).__name__}")
    s0_now, s0_why = s0_check(study, plan_rp.repo_rel, plan_data, verifier, ledger)
    if s0_now == "":
        print_findings([Finding("query-plan-verify", f"gate {GATE}", s0_why)])
        return refuse("the plan is not the plan gate S0 cleared; the rounds cannot be verified")
    if s0_now is None:
        print(safe(f"S0 not checked: {s0_why}"))
        unchecked.append(Finding("query-plan-verify", f"gate {GATE}", f"S0 not checked: {s0_why}"))
    result, errs = run_child(root, study, plan_data, limit, launcher)
    if errs:
        print_findings(errs)
        return refuse("the plan did not run; the rounds cannot be verified")
    corpus_sha = listing_sha256(result["files"])
    failed = []
    for r in current:
        m = METHOD.fullmatch(r["method"])
        if m.group(2) != corpus_sha:
            print(safe(f"round {r['round']}: ran an earlier corpus; not re-run"))
            unchecked.append(Finding("query-plan-verify", f"round {r['round']}", "ran an earlier corpus; not re-run"))
            continue
        rec_rel = record_rel(log_rp.repo_rel, enumeration["id"], int(r["round"]))
        stored, errs = read_contained(study, rec_rel, MAX_INPUT_BYTES, "query-plan-record")
        doc, json_errs = load_json_strict(stored, rec_rel) if stored is not None else (None, errs)
        why = (errs or json_errs) and "its run record cannot be read again" or check_record_doc(
            doc, enumeration["id"], int(r["round"]))
        if why:
            failed.append(Finding("query-plan-verify", rec_rel, f"round {r['round']}: {why}"))
            continue
        earlier = ""
        if s0_now is not None and doc["s0"] != s0_now:
            # 13.12: a round under an earlier S0 manifest, from the archive, re-checked now (@security, S2qa).
            state, why = verify_archived(study, GATE, doc["s0"], ledger, verifier, [(plan_rp.repo_rel, plan_data)])
            if state == UNAVAILABLE:
                print(safe(f"round {r['round']}: S0 not checked for earlier S0 sha256-{doc['s0']}: {why}"))
                unchecked.append(Finding("query-plan-verify", rec_rel, f"round {r['round']}: S0 not checked for "
                                         f"earlier S0 sha256-{doc['s0']}: {why}"))
                continue
            if state != CLEARED:
                failed.append(Finding("query-plan-verify", rec_rel, f"round {r['round']}: the record's s0 is not gate "
                                      f"{GATE}'s current cleared manifest hash, and it is not an earlier S0 that "
                                      f"verifies now (13.12): {why}"))
                continue
            earlier = f" (verified under earlier S0 sha256-{doc['s0']})"
        fresh = build_record(enumeration=enumeration["id"], round_no=int(r["round"]), plan_rel=plan_rp.repo_rel,
                             plan_sha=plan_sha, candidate=plan.candidate, result=result, s0=doc["s0"],
                             unicode_version=doc["fold"]["unicodedata"])
        if fresh != stored:
            failed.append(Finding("query-plan-verify", rec_rel, f"round {r['round']}: re-running the plan over the "
                                  "same plan and corpus does not give this record; the record and its row were not "
                                  "written by this run of the plan"))
        else:
            note = "" if doc["fold"]["unicodedata"] == _unicode() else (
                f" (recorded under Unicode {doc['fold']['unicodedata']}, re-run under {_unicode()})")
            caveat = "" if s0_now is not None else " (S0 not checked)"
            print(safe(f"round {r['round']}: re-run; the record matches{earlier}{note}{caveat}"))
    if failed:
        print_findings(failed)
        return 1
    return strict_end(unchecked) if strict else 0


def strict_end(unchecked: list) -> int:
    """``--strict``: exit 1 when any round was not re-run or S0 was not checked; such a result is not verified."""
    if not unchecked:
        return 0
    print_findings(unchecked)
    return refuse("--strict: not every query-plan round was re-run with S0 checked; not verified")


def _unicode() -> str:
    import unicodedata
    return unicodedata.unidata_version


if __name__ == "__main__":
    sys.exit(main())
