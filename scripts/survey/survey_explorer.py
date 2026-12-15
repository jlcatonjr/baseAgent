"""``survey-explorer <project> <final file> --rollup <rollup file> --out <dir>`` (contract section 9, lines 963-985;
section 10, step 5; section 7, lines 938-939): project a passage or work study's rows to the bibliography explorer's
input tables at explorer contract 1.2 (``templates/bibliography-explorer/CONTRACT.md``, sections 3 and 8), each
with a provenance record beside it (4.6). The 1.2 columns and ``passages.csv`` follow the operator's rulings of
2026-12-12 (section 9.1, rules 7 to 11) where those rule; the points marked "not ruled; the tool's choice" below are
this tool's own fail-closed choices, not rulings.

What it writes into ``--out`` (a folder inside the study's folder), and from what:

- ``evidence.csv``: one explorer row per survey evidence row, in file order (line 969). The first thirteen columns of
  4.1 are copied, then ``basis``, ``reporter`` and ``note`` as they are (lines 971-973); ``unit_id`` is dropped
  (line 968); a row's ``downgraded_from`` is appended to its ``audit`` as ``downgraded from: <value>`` (lines
  969-970). A ``person_id`` that the overrides file merged into another person is written as that person, as the
  rollup and the frame read it (operator ruling D, 2026-11-25): the registry holds no row for a merged id.
  Then ``attribution``, ``counted`` and ``not_counted_reason``: for a row on an attribution unit, the passage
  list's values (4.7, ``passage_reason``), the status mapped through ``attribution_map`` (ruled). Not ruled; the
  tool's choice: the ``attribution`` column is written only when ``explorer.json`` declares ``attribution_map``,
  and a person-level row (which the passage list does not list) leaves the three cells empty.
- ``persons.csv``: one row per registry row (lines 978-979): ``id`` and ``display_name`` from the registry; ``kind``
  the person's ``author_kind`` in the attribution file (4.3); ``period_id`` the explorer period whose ``label`` is the
  survey period's label (``periods.labels``), the period worked out by the frame's rule (4.7, lines 623-633) over the
  person's counted passages, or the explorer's one unestablished period when no year places the person.
  ``sort_name``, ``aliases``, ``period_year`` and ``year_basis`` are empty: the survey gives no value for them.
- ``codes.csv``: one row per rollup row and rolled-up outcome (lines 976-977), from the rollup file, which must be
  current and exactly what ``survey-rollup`` gives from the study's inputs. ``label`` is the outcome's label;
  ``value_label`` the level's label, or the code itself for the missing value and ``mixed``; ``established`` is
  ``false`` for the outcome's missing value only (line 977); ``evidence_ids`` the final rows' evidence behind the
  value (those whose code is the value; every level code's for ``mixed``), in the final file's order, each once;
  ``basis`` is empty (a rolled-up value has no single basis); ``split`` the row's ``unit.rollup_by`` values as
  ``key=value`` joined with ``;`` in declared order (empty without ``rollup_by``), and the evidence restricted to the
  passages with those values; ``rollup_rule`` the outcome's declared rollup rule, on every row. ``<outcome>__types``
  has no explorer column and is not carried.
- ``passages.csv``: the passage list of 4.7, as ``survey-frame`` builds it, its seven columns in its order, with
  ``person_id`` read through the merges and ``attribution`` mapped to the explorer's three values (ruled). Not
  ruled; the tool's choice: it is written only when ``explorer.json`` declares ``attribution_map``.

In a version 2 author study (13.13; section 9): ``persons.csv`` gives every registry person ``kind`` ``person`` and
the period worked out by 13.13's rule (the person's counted rows: ``work_date``, then ``life_dates``); ``codes.csv``
comes from the author study's rollup, each established value's evidence that of the person's own final row, its
``split`` empty; ``evidence.csv`` is projected as for any study. ``passages.csv`` is never written, even where
``explorer.json`` declares ``attribution_map``. Not ruled; the tool's choices: the map is not read in an author study
(there are no attribution statuses to map), so ``evidence.csv`` has no ``attribution`` column and its ``counted`` and
``not_counted_reason`` cells are empty, as for a person-level row; no frame is built (there is no passage list to
build with it); and a ``passages.csv`` or its record in ``--out`` is refused as stale (``explorer-passages-stale``).

``explorer.json`` is not written. It holds the explorer's vocabularies, labels and periods, which the survey contract
does not give, so it stays the project's file. It is read from ``--out`` (where the exporter reads it) and listed
among the inputs of every record. It is also where this tool takes its period ids from, and its
``attribution_map`` (``{study status: "secure" | "disputed" | "spurious"}``).

Refuses, and writes nothing, where the projection could only guess, or where the result would misstate a count:

- an author study of a version other than 2 (version 1 has no rollup or frame there, 4.2, 4.7;
  open point 2);
- an evidence format that is a plug-in, or an identity source this version does not load;
- the rollup file not current, or not what ``survey-rollup`` gives from the study's inputs (as ``load_final`` holds
  the final file);
- ``explorer.json`` missing or unreadable; a declared tier missing from its ``vocab.tiers``, or one whose
  ``establishes`` differs from whether the study counts it (``counted_tiers``): the explorer would then call a value
  established that the study does not count, or the reverse;
- a survey period label that names no explorer period, or more than one; an explorer period with that label whose
  years are not the survey's (a year equal to a cut begins the later period, 4.8); a person no year places when
  the explorer has no unestablished period;
- a registry person with no ``author_kind`` in the attribution file; a rollup person the registry does not hold;
- an evidence row the explorer must refuse that the survey allows: an empty ``value``, or neither ``source_id`` nor
  ``citation`` (explorer contract section 4);
- an established code with no evidence;
- an ``attribution_map`` that is not an object of the three values (``explorer-attribution-map``), one that does
  not map a declared status (``unit.attribution.statuses``) or a status the output would carry
  (``explorer-attribution-unmapped``), or one with a key that is not a declared status
  (``explorer-attribution-map-key``);
- a bucket table that cannot be read, or a frame that breaks its checks, with or without a map (not ruled; the
  tool's choice: the passage list is built with the frame);
- a passage whose ``person_id``, read through the merges, is not its evidence row's (``explorer-passage-person``;
  not ruled; the tool's choice);
- no ``attribution_map`` while ``passages.csv`` or its record is in ``--out`` (``explorer-passages-stale``; not
  ruled; the tool's choice): the user removes the stale file, the tool never deletes it;
- a split value containing ``;`` or ``=`` (``explorer-split-value``; not ruled; the tool's choice): the split
  string would be ambiguous.

The records list gate S5 (the stage rests on the final codes and the rollup, whose records list S5), every file
read and the legacy exceptions. An existing output is never appended to: identical bytes are "unchanged", anything
else is refused. Not a refusing stage: a gate's state is recorded, not enforced (as the rollup, D6).

Exit 0 when written (or unchanged), 1 when refused, 2 on a usage error.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
sys.dont_write_bytecode = True

from survey_cells import (  # noqa: E402
    PASSAGE_COLUMNS, build, cell_period, frame_outcomes, is_counted, person_period, quoted_csv,
)
from survey_core import (  # noqa: E402
    Finding, SurveyUsageError, fold_path, load_json_strict, parse_args, print_findings, q, read_capped, reason, refuse,
    safe, sha256_bytes, symlink_components, usage_exit,
)
from survey_evidence import COLUMNS as EVIDENCE_COLUMNS, REGISTRY_COLUMNS  # noqa: E402
from survey_final import authors, csv_bytes, locate_in_study, merged_persons, rollup_columns  # noqa: E402
from survey_finalize import load_final, overrides_bytes, study_rollup, write_outputs  # noqa: E402
from survey_frame import load_tables  # noqa: E402
from survey_identity import identity_refusals  # noqa: E402
from survey_provenance import (  # noqa: E402
    ABSENT, MAX_INPUT_BYTES, check_current, gate_entries, make_record, record_bytes, record_rel,
)
from survey_spec import is_author_frame, load_study  # noqa: E402
from survey_tables import rows_from_bytes  # noqa: E402

PROG = "survey_explorer.py"
TOOL = "survey-explorer"
ROLLUP_TOOL = "survey-rollup"
#: The gates every output's record lists: the stage rests on the final codes and the rollup (D6).
GATES = ("S5",)
#: Explorer contract 1.2, section 3: the input tables this tool writes, with their columns in the exporter's order.
EXPLORER_EVIDENCE = ("id", "person_id", "attribute_kind", "value", "tier", "source_id", "citation", "locator", "quote",
                     "url", "access", "via", "audit", "basis", "reporter", "note")
#: The 1.2 evidence columns (9.1, rule 11): ``attribution`` only with a map, the other two always.
ATTRIBUTION_COLUMN = ("attribution",)
COUNTED_COLUMNS = ("counted", "not_counted_reason")
EXPLORER_PERSONS = ("id", "kind", "display_name", "sort_name", "aliases", "period_id", "period_year", "year_basis")
EXPLORER_CODES = ("person_id", "key", "label", "value_label", "established", "basis", "evidence_ids", "split",
                  "rollup_rule")
#: The explorer's three attribution values (explorer contract 2.4) and the explorer.json key that maps a study's
#: statuses to them (operator ruling, 2026-12-12).
ATTRIBUTIONS = ("secure", "disputed", "spurious")
MAP_KEY = "attribution_map"
CONFIG = "explorer.json"
MIXED = "mixed"
DOWNGRADED = "downgraded from: "


def parse(argv: list) -> tuple:
    args = list(argv)
    usage = f"usage: {PROG} [--root DIR] <project> <final file> --rollup <rollup file> --out <dir>"
    found = {}
    for flag in ("--rollup", "--out"):
        if args.count(flag) != 1 or args.index(flag) == len(args) - 1:
            raise SurveyUsageError(usage)
        i = args.index(flag)
        found[flag] = args[i + 1]
        del args[i:i + 2]
    root, project, extra = parse_args(args, PROG, ("final file",))
    return root, project, extra[0], found["--rollup"], found["--out"]


# --------------------------------------------------------------------------- the projection (pure)
def project_evidence(evidence: list, persons: dict, passages: dict | None = None, amap: dict | None = None) -> tuple:
    """``(rows, findings)``: one explorer row per survey row, in file order (section 9, lines 967-975). *passages* maps
    an evidence id to its passage-list row (already projected by :func:`project_passages` when there is a map); a row
    it holds takes that row's ``counted`` and ``not_counted_reason``, and with *amap* its ``attribution`` (9.1, rule
    11). A row it does not hold (person-level) leaves the three empty."""
    passages = passages or {}
    rows, findings = [], []
    for n, r in evidence:
        where = f"evidence row {n} ({q(r['id'])})"
        if r["value"].strip() == "":
            findings.append(Finding("explorer-evidence-value", where, "the value is empty; the explorer requires one "
                                    "(explorer contract, section 4), and the projection fills nothing in"))
        if r["source_id"] == "" and r["citation"] == "":
            findings.append(Finding("explorer-evidence-source", where, "neither source_id nor citation is given; the "
                                    "explorer requires one (explorer contract, section 4)"))
        row = {c: r[c] for c in EXPLORER_EVIDENCE}
        row["person_id"] = persons.get(r["person_id"], r["person_id"])
        if r["downgraded_from"] != "":
            label = DOWNGRADED + r["downgraded_from"]
            row["audit"] = f"{r['audit']}; {label}" if r["audit"] != "" else label
        p = passages.get(r["id"])
        row["counted"] = p["counted"] if p else ""
        row["not_counted_reason"] = p["not_counted_reason"] if p else ""
        if amap is not None:
            row["attribution"] = p["attribution"] if p else ""
        rows.append(row)
    return rows, findings


def attribution_map(config: dict, where: str, statuses: list | None = None) -> tuple:
    """``(map or None, findings)``: ``explorer.json``'s ``attribution_map`` (9.1, rule 10), an object from a study
    status to one of the explorer's three values. None when the key is absent. With *statuses* (the study's declared
    ``unit.attribution.statuses``), the map must hold every one of them (the ruling: "the study's attribution
    statuses") and no key that is not one of them (a typo would otherwise pass unseen)."""
    if MAP_KEY not in config:
        return None, []
    amap = config[MAP_KEY]
    if not isinstance(amap, dict) or any(v not in ATTRIBUTIONS for v in amap.values()):
        return None, [Finding("explorer-attribution-map", where, f"{MAP_KEY} must be an object whose every value is "
                              f"one of {', '.join(ATTRIBUTIONS)}")]
    findings = []
    if statuses is not None:
        for status in statuses:
            if status not in amap:
                findings.append(Finding("explorer-attribution-unmapped", where, f"the declared status {q(status)} has "
                                        f"no entry in {MAP_KEY}; the projection does not guess its explorer value"))
        for key in amap:
            if key not in statuses:
                findings.append(Finding("explorer-attribution-map-key", where, f"{MAP_KEY} maps {q(key)}, which is "
                                        "not one of the study's declared statuses (unit.attribution.statuses)"))
    return (None if findings else amap), findings


def project_passages(passages: list, persons: dict, amap: dict, evidence_person: dict) -> tuple:
    """``(rows, findings)``: the passage list (4.7) for the explorer's ``passages.csv`` (9.1, rule 11): its seven
    columns as given, but ``person_id`` read through the merges as evidence is (rule 4) and ``attribution`` mapped
    through *amap*. *evidence_person* maps an evidence id to the person its explorer row names."""
    rows, findings = [], []
    for p in passages:
        where = f"passage {q(p['passage_id'])}, evidence {q(p['evidence_id'])}"
        status = p["attribution"]
        if status not in amap:
            findings.append(Finding("explorer-attribution-unmapped", where, f"the status {q(status)} has no entry in "
                                    f"explorer.json's {MAP_KEY}; the projection does not guess its explorer value"))
            continue
        person = persons.get(p["person_id"], p["person_id"])
        if evidence_person.get(p["evidence_id"]) != person:
            findings.append(Finding("explorer-passage-person", where, f"the passage's author {q(person)} is not the "
                                    "person its evidence row names; the explorer refuses that (explorer contract 2.7)"))
            continue
        rows.append(dict(p, person_id=person, attribution=amap[status]))
    return rows, findings


def explorer_periods(spec: dict, config: dict, where: str) -> tuple:
    """``({survey period number: explorer period id}, unestablished id or None, findings)``. Each survey period is
    the explorer period with the same label; its years must be the survey's (4.8: period ``i`` runs from cut ``i-1``
    to the year before cut ``i``)."""
    cuts, labels = spec["periods"]["cuts"], spec["periods"]["labels"]
    periods = config.get("periods") if isinstance(config.get("periods"), list) else []
    periods = [p for p in periods if isinstance(p, dict)]
    out, findings = {}, []
    for i, label in enumerate(labels, start=1):
        named = [p for p in periods if p.get("label") == label and p.get("established") is True]
        if len(named) != 1:
            findings.append(Finding("explorer-period", where, f"the survey period {q(label)} names "
                                    f"{'no' if not named else 'more than one'} established explorer period by its "
                                    "label; the projection does not guess which"))
            continue
        p = named[0]
        start = cuts[i - 2] if i > 1 else None
        end = cuts[i - 1] - 1 if i <= len(cuts) else None
        if p.get("start_year") != start or p.get("end_year") != end:
            findings.append(Finding("explorer-period-years", where, f"the explorer period {q(p.get('id'))} runs "
                                    f"{p.get('start_year')} to {p.get('end_year')}; the survey's {q(label)} runs "
                                    f"{start} to {end} (4.8)"))
            continue
        out[i] = p.get("id")
    loose = [p.get("id") for p in periods if p.get("established") is False]
    return out, (loose[0] if len(loose) == 1 else None), findings


def check_tiers(spec: dict, config: dict, where: str) -> list:
    """Each declared tier is in ``vocab.tiers``, and ``establishes`` there is whether the study counts it."""
    vocab = config.get("vocab") if isinstance(config.get("vocab"), dict) else {}
    tiers = {t.get("id"): t for t in vocab.get("tiers", []) if isinstance(t, dict)} \
        if isinstance(vocab.get("tiers"), list) else {}
    counted = set(spec["evidence"]["counted_tiers"])
    findings = []
    for tier in spec["evidence"]["tiers"]:
        t = tiers.get(tier)
        if t is None:
            findings.append(Finding("explorer-tier", where, f"the study's tier {q(tier)} is not in vocab.tiers"))
        elif t.get("establishes") is not (tier in counted):
            verb = "counts" if tier in counted else "does not count"
            findings.append(Finding("explorer-tier-establishes", where, f"tier {q(tier)} has establishes "
                                    f"{t.get('establishes')!r}, but the study {verb} it; the explorer would misstate "
                                    "what is established"))
    return findings


def project_persons(spec: dict, registry: list, attribution: dict, evidence: list, persons: dict,
                    periods: dict, unplaced: str | None, author_of: dict, kind_of: dict) -> tuple:
    """``(rows, findings)``: one explorer person per registry row, in registry order. *author_of* and *kind_of* are
    what ``authors`` gives. In a version 2 author study (13.13) every person's kind is ``person``, and the period is
    13.13's, over the person's own rows."""
    author = is_author_frame(spec)
    findings = []
    counted_tiers = set(spec["evidence"]["counted_tiers"])
    person_of = lambda pid: persons.get(pid, pid)  # noqa: E731
    rows = []
    for n, r in registry:
        pid = r["person_id"]
        where = f"registry row {n} ({q(pid)})"
        kind = "person" if author else kind_of.get(pid)
        if kind is None:
            findings.append(Finding("explorer-person-kind", where, "the person has no author_kind in the attribution "
                                    "file (4.3); the explorer needs a kind, and the projection does not supply one"))
            continue
        if author:
            number = person_period(spec, pid, evidence, counted_tiers, person_of)
        else:
            passages = {u for u, a in attribution.items() if author_of[u] == pid and is_counted(spec, a)}
            number = cell_period(spec, pid, passages, evidence, counted_tiers, person_of)
        period = periods.get(number) if number else unplaced
        if period is None:
            if number:
                continue  # the period itself was refused (explorer_periods)
            findings.append(Finding("explorer-period-unplaced", where, "no year places the person and the explorer has "
                                    "no single unestablished period"))
            continue
        rows.append({"id": pid, "kind": kind, "display_name": r["display_name"], "sort_name": "", "aliases": "",
                     "period_id": period, "period_year": "", "year_basis": ""})
    return rows, findings


def project_codes(spec: dict, rollup: list, final_rows: list, attribution: dict, author_of: dict,
                  known: set) -> tuple:
    """``(rows, findings)``: one explorer code per rollup row and rolled-up outcome (section 9, lines 976-977).
    *author_of* is what ``authors`` gives. With ``unit.rollup_by``, a rollup row is one split: its ``split`` is
    ``key=value`` per key, joined with ``;`` in declared order, and its evidence is that of the person's counted
    passages with those values (9.1, rules 7 and 9). ``rollup_rule`` is the outcome's rule on every row (rule 8).
    In a version 2 author study (13.13) a final row's unit is its person, and every final row counts."""
    author = is_author_frame(spec)
    outcomes = frame_outcomes(spec)
    keys = spec["unit"].get("rollup_by", [])
    behind: dict = {}  # (person, split values, outcome) -> [(code, evidence ids)] in final-file order
    for r in final_rows:
        if r["pass"] != "final" or r["outcome"] not in outcomes:
            continue
        if author:
            person, values = r["unit_id"], ()
        else:
            a = attribution.get(r["unit_id"])
            if a is None or not is_counted(spec, a):
                continue
            person, values = author_of[r["unit_id"]], tuple(a[k] for k in keys)
        behind.setdefault((person, values, r["outcome"]), []).append(
            (r["code"], [e for e in r["evidence_ids"].split(";") if e != ""]))
    rows, findings = [], []
    for r in rollup:
        pid = r["person_id"]
        if pid not in known:
            findings.append(Finding("explorer-code-person", f"rollup person {q(pid)}", "the registry does not hold "
                                    "this person"))
            continue
        values = tuple(r[k] for k in keys)
        bad = [v for v in values if ";" in v or "=" in v]
        if bad:
            # Not ruled by the operator; the tool's fail-closed choice: the split string could not be read back.
            findings.append(Finding("explorer-split-value", f"rollup person {q(pid)}", f"the split value(s) "
                                    f"{', '.join(map(q, bad))} contain ';' or '=', which the split string uses to "
                                    "join key=value pairs; the split would be ambiguous"))
            continue
        split = ";".join(f"{k}={v}" for k, v in zip(keys, values))
        for key, o in outcomes.items():
            value = r[key]
            missing = o.get("missing", "NE")
            labels = {lv["code"]: lv["label"] for lv in o["levels"]}
            skipped = set(o.get("na_codes", [])) | {missing}  # the codes the rollup itself sets aside (roll_up)
            established = value != missing
            ids: list = []
            if established:
                for code, evs in behind.get((pid, values, key), []):
                    if code == value or (value == MIXED and code not in skipped):
                        ids += [e for e in evs if e not in ids]
                if not ids:
                    findings.append(Finding("explorer-code-evidence", f"person {q(pid)}"
                                            f"{', split ' + q(split) if split else ''}, outcome {q(key)}",
                                            f"the value {q(value)} has no evidence behind it"))
                    continue
            rows.append({"person_id": pid, "key": key, "label": o["label"], "value_label": labels.get(value, value),
                         "established": "true" if established else "false", "basis": "",
                         "evidence_ids": ";".join(ids), "split": split, "rollup_rule": o["rollup"]})
    return rows, findings


# --------------------------------------------------------------------------- the command
def read_input(root: Path, rel: str) -> tuple:
    """``(bytes or None, error)``: a file the stage reads beside the final codes."""
    path = root.joinpath(*rel.split("/"))
    if not os.path.lexists(path):
        return None, f"{q(rel)} does not exist"
    try:
        data = read_capped(path, MAX_INPUT_BYTES)
    except OSError as exc:
        return None, f"{q(rel)} cannot be read: {reason(exc)}"
    if data is None:
        return None, f"{q(rel)} is larger than {MAX_INPUT_BYTES} bytes"
    return data, ""


def _load_verified_rollup(root: Path, study, loaded, rollup_rel: str, rollup_rec: str) -> tuple:
    """Load and verify the rollup file and its provenance record. Returns ``(rollup_data, rec_data, persons, rolled, code)``."""
    spec = study.spec
    rollup_data, error = read_input(root, rollup_rel)
    if rollup_data is None:
        return None, None, None, None, refuse(f"{error}; run survey-rollup first; nothing was written")
    rec_data = None
    if os.path.lexists(root.joinpath(*rollup_rec.split("/"))):
        rec_data, error = read_input(root, rollup_rec)
        if rec_data is None:
            return None, None, None, None, refuse(f"{error}; nothing was written")
    persons, merge_findings = merged_persons(study, overrides_bytes(study, loaded))
    if merge_findings:
        print_findings(merge_findings)
        return None, None, None, None, refuse("the overrides file's merges cannot be read; nothing was written")
    rolled = study_rollup(study, loaded, persons)
    if rolled.findings or csv_bytes(rollup_columns(spec), rolled.rows) != rollup_data:
        print_findings(rolled.findings)
        return None, None, None, None, refuse(
            f"{q(rollup_rel)} is not what survey-rollup gives from the study's inputs: run survey-rollup "
            "again; nothing was written"
        )
    current = check_current(root, rollup_rec, expect_tool=ROLLUP_TOOL, expect_schema_version=spec["schema_version"])
    if not current.built:
        for why in current.reasons:
            print(safe(f"note: {why}"))
        if spec["status"] != "draft":
            return None, None, None, None, refuse(
                f"{q(rollup_rel)} is not a current output of survey-rollup; run it again first (4.6, lines "
                "566-567); nothing was written"
            )
        print(safe(f"reported: the record of {q(rollup_rel)} does not match its inputs; a draft study runs the stage "
                   "all the same (4.6, line 568)"))
    return rollup_data, rec_data, persons, rolled, 0


def _load_explorer_config(root: Path, spec: dict, config_rel: str, passages_rel: str) -> tuple:
    """Load ``explorer.json``, check stale ``passages.csv`` when unmapped, and validate tiers/periods.
    Returns ``(config_data, amap, periods, unplaced, findings, code)``. In a version 2 author study the map is not
    read (13.13: ``passages.csv`` is never written there), so *amap* is None and a ``passages.csv`` is stale."""
    config_data, error = read_input(root, config_rel)
    if config_data is None:
        return None, None, None, None, [], refuse(
            f"{error}: the projection reads the project's explorer.json (vocabularies and periods) from the "
            "output folder; nothing was written"
        )
    config, errs = load_json_strict(config_data, config_rel)
    if errs or not isinstance(config, dict):
        print_findings(errs)
        return None, None, None, None, [], refuse(f"{q(config_rel)} is not a JSON object; nothing was written")
    author = is_author_frame(spec)
    declared = (spec["unit"].get("attribution") or {}).get("statuses")
    amap, findings = attribution_map(config, config_rel, declared) if not author else (None, [])
    if MAP_KEY not in config or author:
        # Not ruled by the operator; the tool's choice: a passages.csv left from a run with a map would be read by
        # the exporter beside tables that no longer match it. The user removes it; the tool never deletes it.
        stale = [rel for rel in (passages_rel, record_rel(passages_rel))
                 if os.path.lexists(root.joinpath(*rel.split("/")))]
        if stale:
            why = "this is an author study (13.13)" if author else f"explorer.json declares no {MAP_KEY}"
            print_findings([Finding("explorer-passages-stale", rel, f"{why}, so this run writes no passages.csv; the "
                                    "stale file must be removed by the user (the tool never deletes it)")
                            for rel in stale])
            return None, None, None, None, [], refuse(
                "a passages.csv or its record from an earlier run is in the output folder; remove it first; "
                "nothing was written"
            )
    findings += check_tiers(spec, config, config_rel)
    periods, unplaced, period_findings = explorer_periods(spec, config, config_rel)
    findings += period_findings
    return config_data, amap, periods, unplaced, findings, 0


def main(argv=None) -> int:
    try:
        root, project, final_arg, rollup_arg, out_arg = parse(sys.argv[1:] if argv is None else argv)
        study = load_study(project, root)
    except SurveyUsageError as exc:
        return usage_exit(exc)
    if study.spec is None or not study.ok:
        print_findings(study.findings)
        return refuse(f"{study.spec_rel} is malformed; nothing was written")
    spec = study.spec
    author = is_author_frame(spec)
    if spec["unit"]["kind"] not in ("passage", "work") and not author:
        return refuse("the projection reads the rollup, which version 1 has for passage and work studies only (4.2); "
                      "this is an author study, whose rollup is defined in version 2 only (13.13); nothing "
                      "was written")
    if spec["evidence"]["format"] != "survey-evidence-0":
        return refuse("the evidence is in a plug-in format, which this version does not project; nothing was written")
    stops = identity_refusals(study)
    if stops:
        print_findings(stops)
        return refuse("the identity source is one this version does not load; nothing was written")
    folder, errors = locate_in_study(study, out_arg, "output")
    rollup_rp, r_errors = locate_in_study(study, rollup_arg, "rollup-file")
    if errors or r_errors:
        print_findings(errors + r_errors)
        return refuse("a path is not allowed; nothing was written")
    out_rels = [f"{folder.repo_rel}/{name}" for name in ("persons.csv", "evidence.csv", "codes.csv", "passages.csv")]
    config_rel = f"{folder.repo_rel}/{CONFIG}"
    rollup_rel, rollup_rec = rollup_rp.repo_rel, record_rel(rollup_rp.repo_rel)
    if fold_path(rollup_rel) in {fold_path(p) for p in out_rels + [config_rel]}:
        return refuse(f"the rollup file {q(rollup_rel)} would be an output or explorer.json; nothing was written")
    for rel in (rollup_rec, config_rel):
        links = symlink_components(root, rel)
        if links:
            return refuse(f"a component of {q(rel)} is a symbolic link ({', '.join(map(q, links))}); nothing was "
                          "written")
    loaded, code = load_final(root, study, final_arg, out_rels + [rollup_rel])
    if loaded is None:
        return code
    rollup_data, rec_data, persons, rolled, code = _load_verified_rollup(root, study, loaded, rollup_rel, rollup_rec)
    if code != 0:
        return code
    config_data, amap, periods, unplaced, findings, code = _load_explorer_config(root, spec, config_rel, out_rels[3])
    if code != 0:
        return code
    # The rows, parsed from the bytes load_final hashed.
    ev_rel = study.paths["/evidence/file"].repo_rel
    reg_rp = study.paths.get("/identity/registry")
    evidence, _sha = rows_from_bytes(loaded.data.get(ev_rel, b""), ev_rel, EVIDENCE_COLUMNS, "columns")
    registry, _sha = rows_from_bytes(loaded.data.get(reg_rp.repo_rel, b"") if reg_rp else b"",
                                     reg_rp.repo_rel if reg_rp else "registry", REGISTRY_COLUMNS, "registry-columns")
    if evidence.findings or registry.findings:
        print_findings(evidence.findings + registry.findings)
        return refuse("the evidence file or the registry cannot be read; nothing was written")
    # The passage list, built with the frame exactly as survey-frame builds it (4.7; 9.1, rule 11). An author study
    # has none (13.13), and no frame is built for it.
    built_passages: list = []
    if not author:
        tables, table_findings = load_tables(study, loaded.data)
        if table_findings:
            print_findings(table_findings)
            return refuse("a bucket table cannot be read, and the passage list is built with the frame; nothing was "
                          "written")
        built = build(spec, loaded.rows, loaded.attribution, [r for _n, r in evidence.rows], tables, persons)
        if built.findings:
            print_findings(built.findings)
            return refuse("a cell breaks the frame's checks (4.7), and the passage list is built with the frame; "
                          "nothing was written")
        built_passages = built.passages
    evidence_person = {r["id"]: persons.get(r["person_id"], r["person_id"]) for _n, r in evidence.rows}
    passage_rows, pa_findings = [], []
    if amap is not None:
        passage_rows, pa_findings = project_passages(built_passages, persons, amap, evidence_person)
    by_evidence = {p["evidence_id"]: p for p in (passage_rows if amap is not None else built_passages)}
    author_of, kind_of, a_findings = authors(loaded.attribution, persons)
    ev_rows, ev_findings = project_evidence(evidence.rows, persons, by_evidence, amap)
    person_rows, p_findings = project_persons(spec, registry.rows, loaded.attribution, [r for _n, r in evidence.rows],
                                              persons, periods, unplaced, author_of, kind_of)
    code_rows, c_findings = project_codes(spec, rolled.rows, loaded.rows, loaded.attribution, author_of,
                                          {r["person_id"] for _n, r in registry.rows})
    findings += pa_findings + ev_findings + a_findings + p_findings + c_findings
    if findings:
        print_findings(findings)
        return refuse("the rows cannot be projected to explorer contract 1.2 without a guess; nothing was written")
    inputs = list(loaded.inputs) + [(rollup_rel, sha256_bytes(rollup_data)),
                                    (rollup_rec, sha256_bytes(rec_data) if rec_data is not None else ABSENT),
                                    (config_rel, sha256_bytes(config_data))]
    guards = dict(loaded.guards)
    guards[rollup_rel] = sha256_bytes(rollup_data)
    guards[rollup_rec] = sha256_bytes(rec_data) if rec_data is not None else None
    guards[config_rel] = sha256_bytes(config_data)
    gates = gate_entries(study, GATES)
    ev_columns = EXPLORER_EVIDENCE + (ATTRIBUTION_COLUMN if amap is not None else ()) + COUNTED_COLUMNS
    outputs = [(out_rels[0], quoted_csv(EXPLORER_PERSONS, person_rows)),
               (out_rels[1], quoted_csv(ev_columns, ev_rows)),
               (out_rels[2], quoted_csv(EXPLORER_CODES, code_rows))]
    if amap is not None:
        outputs.append((out_rels[3], quoted_csv(PASSAGE_COLUMNS, passage_rows)))
    items = [(rel, data, record_bytes(make_record(study, rel, TOOL, inputs, gates, plugins=[],
                                                  legacy_exceptions=loaded.exceptions))) for rel, data in outputs]
    code = write_outputs(root, study, items, guards, TOOL)
    if code == 0:
        passages_note = f", {len(passage_rows)} passage(s)" if amap is not None else ""
        print(safe(f"explorer tables (contract 1.2): {len(person_rows)} person(s), {len(ev_rows)} evidence row(s), "
                   f"{len(code_rows)} code(s){passages_note}"))
    return code


if __name__ == "__main__":
    sys.exit(main())
