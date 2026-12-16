"""``survey-rollup <project> <final file> --out <path>`` (contract section 7, line 934; 4.2, lines 403-422; the
operator's decisions of 2026-11-25, D5 and D6): roll final codes of passage or work units up to their author, with a
provenance record beside the output. In a version 2 author study (13.13) it rolls up each registry person's own final
codes instead; in an author study of any other version it refuses (open point 2).

- The final file must be exactly what ``survey-finalize`` gives from the study's inputs, in every status (operator
  decision O3), and its record must exist and still match its inputs (``check_current``); in a draft study a record
  that does not match is reported and the stage runs (4.6, line 568). It lies inside the study's folder; so does the
  output, which is not a file the study declares. The record lists every file read (4.6, line 563).
- A passage attributed to a merged id counts for the person it was merged into, through the overrides file's recorded
  merges (step D ruling D, shared with the frame).
- Only ``final`` rows count, and only units whose attribution status is counted and which no
  ``unit.exclude_from_rollup`` value leaves out; NA codes and the missing value are skipped; each outcome's rule
  (``single-code``, ``mixed-if-conflict``, ``max-order``, ``any-present``) gives the cell, and a cell with nothing left
  gets the missing value; outcomes whose rollup is ``none``, or not from codes, are not in it.
- Columns: ``person_id``; each ``unit.rollup_by`` key; ``author_kind``; one per rolled-up outcome, with
  ``<outcome>__types`` beside it where ``unit.rollup_types`` is set. Rows: one per author and combination of
  ``rollup_by`` values, in code-point order of ``person_id``, then of those values.
- In a version 2 author study (13.13): one row per registry person and rolled-up outcome, from that person's single
  ``final`` row; a level code gives itself, an NA code, the missing value or no final row the missing value;
  ``counted_statuses`` and ``exclude_from_rollup`` do not apply; ``author_kind`` is ``person``. A person with no
  final row for any rolled-up outcome is not in the rollup, and the tool reports how many registry persons that is.
- An existing output is never appended to: identical bytes are "unchanged", anything else is refused.

Exit 0 when written (or unchanged), 1 when refused, 2 on a usage error. Not a refusing stage (D6).
"""
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
sys.dont_write_bytecode = True

from survey_core import SurveyUsageError, parse_args, print_findings, refuse, usage_exit  # noqa: E402
from survey_final import csv_bytes, locate_in_study, merged_persons, rollup_columns  # noqa: E402
from survey_finalize import load_final, overrides_bytes, study_rollup, write_output  # noqa: E402
from survey_provenance import gate_entries, make_record, record_bytes  # noqa: E402
from survey_spec import is_author_frame, load_study  # noqa: E402

PROG = "survey_rollup.py"
TOOL = "survey-rollup"
GATES = ("S5",)  # operator decision D6


def parse(argv: list) -> tuple:
    args = list(argv)
    if "--out" not in args or args.index("--out") == len(args) - 1:
        raise SurveyUsageError(f"usage: {PROG} [--root DIR] <project> <final file> --out <path>")
    i = args.index("--out")
    out = args[i + 1]
    del args[i:i + 2]
    root, project, extra = parse_args(args, PROG, ("final file",))
    return root, project, extra[0], out


def main(argv=None) -> int:
    try:
        root, project, final_arg, out_arg = parse(sys.argv[1:] if argv is None else argv)
        study = load_study(project, root)
    except SurveyUsageError as exc:
        return usage_exit(exc)
    if study.spec is None or not study.ok:
        print_findings(study.findings)
        return refuse(f"{study.spec_rel} is malformed; nothing was written")
    author = is_author_frame(study.spec)
    if study.spec["unit"]["kind"] not in ("passage", "work") and not author:
        return refuse("the rollup takes passage or work codes to their author (4.2); this is an author "
                      "study, whose rollup is defined in version 2 only (13.13)")
    out, errors = locate_in_study(study, out_arg, "output")
    if errors:
        print_findings(errors)
        return refuse("a path is not allowed; nothing was written")
    # The final file: current, and exactly what survey-finalize gives, every file read hashed and guarded (O3, S2).
    loaded, code = load_final(root, study, final_arg, [out.repo_rel])
    if loaded is None:
        return code
    # A merged id counts as the person it was merged into (operator ruling D), read from the overrides file's bytes
    # that load_final hashed: the file is among the record's inputs.
    persons, merge_findings = merged_persons(study, overrides_bytes(study, loaded))
    if merge_findings:
        print_findings(merge_findings)
        return refuse("the overrides file's merges cannot be read; nothing was written")
    rolled = study_rollup(study, loaded, persons)
    if rolled.findings:
        print_findings(rolled.findings)
        if author:
            return refuse("the registry cannot be read, or a final code is not one its outcome allows (13.13); "
                          "nothing was written")
        return refuse("an outcome's rule cannot give a value for a cell (4.2, lines 412-417), or merged ids disagree "
                      "on their author_kind; nothing was written")
    data = csv_bytes(rollup_columns(study.spec), rolled.rows)
    # The rollup rests on the evidence file through the final codes: it carries the count of legacy exceptions the
    # evidence was read with (4.1, line 366).
    record = record_bytes(make_record(study, out.repo_rel, TOOL, loaded.inputs, gate_entries(study, GATES), plugins=[],
                                      legacy_exceptions=loaded.exceptions))
    code = write_output(root, study, out.repo_rel, data, record, loaded.guards, TOOL)
    if code == 0 and author:
        print(f"rollup: {len(rolled.rows)} row(s); {rolled.left_out} registry person(s) left out, with no final row "
              "for any rolled-up outcome (13.13)")
    elif code == 0:
        print(f"rollup: {len(rolled.rows)} row(s); {rolled.left_out} author(s) left out, all of whose units were not "
              "counted or were excluded (4.2, lines 409-410)")
    return code


if __name__ == "__main__":
    sys.exit(main())
