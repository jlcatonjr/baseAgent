"""The passage registry of a version 2 passage or work study (contract 13.6): its objects, their checks and their
bytes. This module writes nothing; ``survey-frame --registry <path>`` writes it, with the frame, in one guarded write.

- **One object per unit of the attribution file** (4.3), counted or not, and whether or not any evidence row names it.
- **Fields** exactly as the table of 13.6: every value from a file ``survey-frame`` already reads. ``work``,
  ``locator``, ``attribution_basis`` and ``attribution_note`` are left out when the attribution cell is empty;
  ``not_counted_reason`` is present exactly when ``counted`` is false. No optional field is written as ``null`` or
  ``""``.
- **Counted** means the passage is one of its cell's counted passages (4.7: a counted status, no
  ``unit.exclude_from_rollup`` value) and the cell is in the frame (not on the dropped list). The reason is the first
  that applies of 4.7's reasons 2 to 4: ``excluded-<attribute>-<value>``, ``attribution-<status>``,
  ``not-on-question``. Reason 1 (the tier) belongs to an evidence row and is not a passage reason.
- **Bytes** (rule 1.5): objects in ascending code-point order of ``passage_id``, each as canonical JSON (the manifest
  writer's: keys sorted, no white space, UTF-8, non-ASCII as itself) followed by one LF; no header, no timestamp, no
  hash of its own.
- **Checks** (the ``passage-registry-*`` ids of 13.6) run on the objects before anything is written. The builder meets
  them by construction; they exist so that a fault in the tool refuses rather than writes.
"""
from __future__ import annotations

from survey_cells import cell_id, passage_reason
from survey_codes import allowed_codes, coded_outcomes
from survey_core import Finding, canonical_json, q

SCHEMA_ID = "researchteam.passage-registry"
SCHEMA_VERSION = "1.0"
#: Required fields and their JSON types (13.6, the table's "Required: yes").
REQUIRED = {
    "schema": str, "schema_version": str, "passage_id": str, "unit_id": str, "person_id": str, "author_kind": str,
    "attribution": str, "passage_attributes": dict, "counted": bool, "codes": dict, "evidence_ids": list,
}
#: Optional fields, all strings: absent when there is no value, never ``null`` or ``""``.
OPTIONAL = ("work", "locator", "not_counted_reason", "attribution_basis", "attribution_note")
#: Optional fields copied from an attribution column: (field, column).
FROM_ATTRIBUTION = (("work", "work"), ("locator", "locator"), ("attribution_basis", "basis"),
                    ("attribution_note", "note"))


def build_registry(spec: dict, attribution: dict, evidence: list, final_rows: list, dropped: set,
                   author_of: dict) -> list:
    """The registry's objects, in ascending code-point order of ``passage_id``. *attribution* maps each unit to its
    attribution row; *evidence* is the evidence file's rows in file order; *final_rows* the current final file's rows;
    *dropped* the ids of the cells ``not-on-question`` left out; *author_of* each unit's author read through the
    overrides' merges (ruling D), as the frame reads it."""
    keys = [ls["key"] for ls in spec["unit"].get("passage_attributes", [])]
    outcomes = coded_outcomes(spec)
    finals: dict = {}
    for r in final_rows:
        if r["pass"] == "final" and r["outcome"] in outcomes:
            finals.setdefault(r["unit_id"], {}).setdefault(r["outcome"], r["code"])
    ids: dict = {}
    for r in evidence:
        ids.setdefault(r["unit_id"], []).append(r["id"])
    out = []
    for uid, att in attribution.items():
        cid = cell_id(spec, att, author_of.get(uid))
        why = passage_reason(spec, att, cid, dropped)
        obj = {
            "schema": SCHEMA_ID, "schema_version": SCHEMA_VERSION, "passage_id": uid, "unit_id": cid,
            "person_id": att["person_id"], "author_kind": att["author_kind"], "attribution": att["status"],
            "passage_attributes": {k: att[k] for k in keys}, "counted": why == "",
            "codes": {k: finals[uid][k] for k in outcomes if k in finals.get(uid, {})},
            "evidence_ids": list(ids.get(uid, [])),
        }
        if why:
            obj["not_counted_reason"] = why
        for name, column in FROM_ATTRIBUTION:
            if att.get(column, "") != "":
                obj[name] = att[column]
        out.append(obj)
    return sorted(out, key=lambda o: o["passage_id"])


def check_registry(spec: dict, objects: list, evidence: list, where: str) -> list:
    """The checks of 13.6, on the objects as they would be written; *where* is the registry's path."""
    findings = []
    add = lambda rule, pid, msg: findings.append(Finding(rule, f"{where} passage {q(pid)}", msg))  # noqa: E731
    outcomes = coded_outcomes(spec)
    known = {r["id"] for r in evidence}
    seen = set()
    for obj in objects:
        pid = obj.get("passage_id", "") if isinstance(obj, dict) else ""
        if not isinstance(obj, dict):
            add("passage-registry-field", pid, "an object is not a JSON object")
            continue
        if not isinstance(pid, str):  # checked before any membership test: a list is not hashable
            add("passage-registry-field", repr(pid), "'passage_id' is not a str (13.6)")
            continue
        if pid in seen:
            add("passage-registry-duplicate", pid, "two objects with the same passage_id (13.6)")
        seen.add(pid)
        for name in sorted(set(obj) - set(REQUIRED) - set(OPTIONAL)):
            add("passage-registry-field", pid, f"an extra field {q(name)} (13.6)")
        for name, kind in REQUIRED.items():
            if name not in obj:
                add("passage-registry-field", pid, f"the required field {q(name)} is missing (13.6)")
            elif not isinstance(obj[name], kind) or (kind is not bool and isinstance(obj[name], bool)):
                add("passage-registry-field", pid, f"{q(name)} is not a {kind.__name__} (13.6)")
        for name in OPTIONAL:
            if name in obj and (not isinstance(obj[name], str) or obj[name] == ""):
                add("passage-registry-field", pid, f"{q(name)} is present but not a non-empty string; an optional "
                    "field with no value is left out (13.6)")
        if obj.get("schema") != SCHEMA_ID or obj.get("schema_version") != SCHEMA_VERSION:
            add("passage-registry-field", pid, f"schema and schema_version are {q(SCHEMA_ID)} and "
                f"{q(SCHEMA_VERSION)} (13.6)")
        for name in ("passage_attributes", "codes"):
            if isinstance(obj.get(name), dict) and not all(isinstance(v, str) for v in obj[name].values()):
                add("passage-registry-field", pid, f"a value in {q(name)} is not a string (13.6)")
        if isinstance(obj.get("evidence_ids"), list) and not all(isinstance(e, str) for e in obj["evidence_ids"]):
            add("passage-registry-field", pid, "an evidence id is not a string (13.6)")
        if obj.get("counted") is False and "not_counted_reason" not in obj:
            add("passage-registry-reason", pid, "counted is false and not_counted_reason is absent (13.6)")
        if obj.get("counted") is True and "not_counted_reason" in obj:
            add("passage-registry-reason", pid, "counted is true and not_counted_reason is present (13.6)")
        for key, code in (obj.get("codes") or {}).items() if isinstance(obj.get("codes"), dict) else ():
            if not isinstance(code, str):
                continue  # reported above as a value in codes that is not a string (passage-registry-field)
            if key not in outcomes or code not in allowed_codes(outcomes[key]):
                add("passage-registry-code", pid, f"code {q(code)} for {q(key)} is not a level code, an NA code or "
                    "the missing value of a coded outcome (13.6)")
        for eid in obj.get("evidence_ids") or [] if isinstance(obj.get("evidence_ids"), list) else []:
            if eid not in known:
                add("passage-registry-evidence", pid, f"evidence id {q(eid)} is not in the evidence file (13.6)")
    return findings


def registry_bytes(objects: list) -> bytes:
    """The registry as written: each object as canonical JSON, one LF after each, the last included (13.6)."""
    # canonical_json writes non-ASCII as itself, so a value may hold U+2028 or U+2029 unescaped: a reader must split
    # the registry on the byte \n (LF), never on Unicode line separators (str.splitlines splits on both).
    return b"".join(canonical_json(obj) for obj in sorted(objects, key=lambda o: o["passage_id"]))
