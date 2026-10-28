#!/usr/bin/env python3
"""Build prototype 1 (per-model contrast panel): data/contrasts.json, data/_provenance.json and index.json.

Plan B2 step 5. Reads ONLY Plan B1's synthetic fixtures and closed vocabulary under
<guide> = Projects/AgenticCapital/experiment1/results-guide:
  fixtures/synthetic/HASHES.md; fixtures/synthetic/<variant>/ANALYSIS.json (hash-checked against HASHES.md BEFORE it is
  parsed); label_map.json; STRUCTURE.md (one mandatory sentence).
Halts on: a file not listed in HASHES.md; a record without "synthetic": true, with a real analysis code or a model not
named "synthetic-*"; an unknown key; a classification, label, method or note outside label_map.json; interval levels that
disagree with label_map.json's rule text. Never opens results/ (results/t51/**, results/final/,
results/t51_index_price_misreads/), any other ANALYSIS.json or any *result.json. Real files are filled only after G-REL,
under Plan B1's checks, by a reviewed change to this script.

    python3 -I scripts/build.py [--guide /abs/path/to/Projects/AgenticCapital/experiment1/results-guide]
"""
import argparse
import hashlib
import json
import math
import re
import sys
from pathlib import Path

PROTO = Path(__file__).resolve().parents[1]
DEFAULT_GUIDE = PROTO.parents[3] / "experiment1" / "results-guide"
GUIDE_TAIL = ("AgenticCapital", "experiment1", "results-guide")
SYNTH_CODE = "0" * 64
PAGE_FILES = ["index.html", "css/panel.css", "js/load.js", "js/charts.js", "js/app.js", "scripts/build.py"]

TOP_KEYS = {"synthetic", "model", "plan_sha", "exploratory", "cohort", "inference", "contrasts", "labels",
            "collapse_sensitivity", "interaction", "lower_tail", "incomplete_cells", "pilot_runs_excluded",
            "runs_of_other_cohorts_excluded", "expected_service", "side_runs", "robustness", "analysis_code", "runtime",
            "departure", "decisions_only_argmax"}   # allowed; side_runs, robustness, interaction, runtime are NOT copied
CONTRAST_KEYS = {
    "three_way": {"kind", "classification", "delta", "level", "n_llm", "n_llm_undefined", "n_comparator", "diff", "se",
                  "method", "equivalence_interval", "directional_interval", "welch_directional_interval", "runs",
                  "runs_trading", "direction"},
    "directional": {"kind", "classification", "diff", "se", "method", "interval", "activity_safeguard",
                    "dispersion_safeguard", "runs", "runs_trading", "material", "level"},
    "bounds": {"kind", "classification", "rates", "tau", "runs", "runs_trading", "level"},
    "all_controls": {"kind", "classification", "per_control", "level"},   # level: analysis.py contrast dicts
    "not_completed": {"classification", "direction"},   # analyze.py:658-660 not_completed(): no kind, no values
}
LABEL_KEYS = ["LS-B", "LT-B", "LL-B", "LS-U", "Tier B minus Tier A (LS-B against LS-A)",
              "LS-B against the informed controls"]
LABEL_CONTRAST = {"LL-B": ("price: ", "C5"), "LS-U": ("discipline: ", "C6"),
                  "Tier B minus Tier A (LS-B against LS-A)": ("", "C7"),
                  "LS-B against the informed controls": ("", "C8")}
QUALIFIABLE = {"LS-B", "LT-B", "Tier B minus Tier A (LS-B against LS-A)", "LS-B against the informed controls"}
BESIDE = {"LS-B against the informed controls"}          # rule text printed beside the label (STRUCTURE.md §3, C8)
INTERVAL_OUTCOMES = {"equivalent", "materially higher", "materially lower", "unresolved"}
DEP_KEYS = {"label", "record", "record_sha256", "plan_frozen_under", "analyzed_under"}
ARGMAX_KEYS = {"replies_checked", "unverifiable", "note", "reporting_unit", "below_argmax_within_unit",
               "below_argmax_by_phase_cell", "strict_check"}
INCOMPLETE_KEYS = {"present", "planned", "missing", "eff_mean", "note"}
TAIL_KEYS = {"n", "mean", "minimum", "runs_below_comparator_1st_percentile"}


def halt(msg):
    sys.exit("HALT: " + msg)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def pct(x):
    return f"{round(x * 100, 4):g}%"


def only(d, allowed, where):
    if not isinstance(d, dict):
        halt(f"{where}: not an object")
    extra = set(d) - allowed
    if extra:
        halt(f"{where}: unknown key(s) {sorted(extra)}; extend the allowlist only after review")


def safe_file(p, root):
    if p.is_symlink() or not p.is_file():
        halt(f"{p}: not a regular file")
    r = p.resolve()
    if root not in r.parents:
        halt(f"{p}: outside {root}")
    if "results" in r.parts:
        halt(f"{p}: a results/ path is never read here")
    return r


def interval(v, where):
    if not (isinstance(v, list) and len(v) == 2 and all(num(x) for x in v) and v[0] <= v[1]):
        halt(f"{where}: not an interval [lo, hi]")
    return [v[0], v[1]]


def match(entries, text, cid=None):
    for e in entries:
        if cid and cid not in e.get("applies_to", [cid]):
            continue
        if e.get("string") == text:
            return e
        p = e.get("pattern")
        if p and "<" not in p and re.fullmatch(p, text):   # "<...>" marks a template, matched in labels()
            return e
    return None


def rule_of(e):
    return {k: e.get(src) for k, src in (("text", "spec_rule_text"), ("spec_ref", "spec_ref"),
                                         ("emitted_by", "emitted_by"), ("open_for_kevin", "open_for_kevin"),
                                         ("note", "note"))}


def reads_for(cls, cid, voc, levels):
    t = match(voc["CC"], cls, cid).get("spec_rule_text") or ""
    if pct(levels["equivalence"]) in t:
        return "equivalence"
    if pct(levels["directional"]) in t:
        return "directional"
    if cls == "materially lower":   # second half of the "materially higher" sentence (spec:1141-1142)
        return reads_for("materially higher", cid, voc, levels)
    if t.strip().lower() == "otherwise unresolved":
        return "both"
    return None


def rule_check(cls, eq, dr, d, levels):
    """Do the file's intervals satisfy the quoted rule for its own label? A check on the file, never a verdict."""
    higher, lower, inside = dr[0] > d, dr[1] < -d, (-d < eq[0] and eq[1] < d)
    satisfies = {"materially higher": higher, "materially lower": lower,
                 "equivalent": inside and not higher and not lower,
                 "unresolved": not (higher or lower or inside)}[cls]
    nested = dr[0] <= eq[0] and eq[1] <= dr[1]
    problems = []
    if not satisfies:
        problems.append(f'the drawn intervals do not satisfy the rule for "{cls}"')
    if not nested:
        problems.append(f"the {pct(levels['directional'])} interval does not contain the "
                        f"{pct(levels['equivalence'])} interval")
    return {"satisfies": satisfies, "nested": nested, "consistent": satisfies and nested, "problems": problems}


def contrast_row(variant, cid, c, voc, levels, warnings):
    kind = c.get("kind") if isinstance(c, dict) else None
    if kind is None and isinstance(c, dict) and str(c.get("classification", "")).startswith("not completed: "):
        kind = "not_completed"            # the shape analyze.py's not_completed() returns
    elif kind not in voc["kinds"] or kind not in CONTRAST_KEYS:
        halt(f"{variant} contrasts.{cid}: kind {kind!r} not in label_map.json")
    only(c, CONTRAST_KEYS[kind], f"{variant} contrasts.{cid}")
    cls = c.get("classification")
    if not isinstance(cls, str):
        halt(f"{variant} contrasts.{cid}: no classification")
    if cls.endswith(voc["Q"]):
        halt(f"{variant} contrasts.{cid}: qualifier on a contrast classification (label_map.json: never)")
    e = match(voc["CC"], cls, cid)
    if not e:
        halt(f"{variant} contrasts.{cid}.classification {cls!r} is not in label_map.json for {cid}")
    row = {"id": cid, "kind": kind, "classification": cls, "key": f"contrasts.{cid}.classification", "rule": rule_of(e)}
    for k in ("delta", "diff", "se", "n_llm", "n_llm_undefined", "n_comparator", "runs", "runs_trading"):
        if k in c:
            if not num(c[k]):
                halt(f"{variant} contrasts.{cid}.{k}: not a finite number")
            row[k] = c[k]
    if "direction" in c:
        if c["direction"] != voc["c7dir"]:
            halt(f"{variant} contrasts.{cid}.direction {c['direction']!r} not in label_map.json")
        row["direction"] = c["direction"]
    if "method" in c:
        if c["method"] not in voc["methods"]:
            halt(f"{variant} contrasts.{cid}.method {c['method']!r} not in label_map.json")
        row["method"] = c["method"]
        row["method_note"] = voc["methods"][c["method"]].get("spec_rule_text")
    has = all(k in c for k in ("delta", "diff", "equivalence_interval", "directional_interval"))
    row["drawable"] = False
    if kind == "not_completed":
        row["empty_reason"] = "Not analysed confirmatorily: a planned cell has missing runs (its runs are reported descriptively)."
    elif kind != "three_way":
        row["empty_reason"] = (f"Not drawn in this prototype: {cid} is a {kind.replace('_', ' ')} contrast. "
                               "Its classification, rule and any denominators are shown.")
    elif cls not in INTERVAL_OUTCOMES:
        row["empty_reason"] = "No interval is drawn: this classification is not an interval outcome."
    elif not has:
        row["empty_reason"] = "This file carries no interval for this contrast."
    else:
        if c["delta"] <= 0:
            halt(f"{variant} contrasts.{cid}.delta must be positive")
        row.update(drawable=True, eq=interval(c["equivalence_interval"], f"{variant} {cid} equivalence_interval"),
                   dir=interval(c["directional_interval"], f"{variant} {cid} directional_interval"),
                   eq_level=levels["equivalence"], dir_level=levels["directional"],
                   reads=reads_for(cls, cid, voc, levels))
        if row["reads"] is None:
            halt(f"{variant} {cid}: cannot tell which interval the rule for {cls!r} reads")
        row["rule_check"] = rule_check(cls, row["eq"], row["dir"], c["delta"], levels)
        if not row["rule_check"]["consistent"]:
            warnings.append(f"{variant} {cid}: " + "; ".join(row["rule_check"]["problems"]))
    return row


def labels(variant, doc, voc, verb):
    only(doc.get("labels"), set(LABEL_KEYS), f"{variant} labels")
    out = []
    for key in LABEL_KEYS:
        if key not in doc["labels"]:
            halt(f"{variant}: labels[{key!r}] missing")
        text = doc["labels"][key]
        base, qualified = text, False
        if text.endswith(voc["Q"]):
            if key not in QUALIFIABLE:
                halt(f"{variant}: qualifier on labels[{key!r}] (label_map.json: never)")
            base, qualified = text[: -len(voc["Q"])], True
        entries = [e for ctx, e in voc["cells"] if f"labels['{key}']" in ctx]
        if not entries:
            halt(f"label_map.json has no cell_labels entry for {key!r}")
        inner = None
        if key in LABEL_CONTRAST:
            prefix, cid = LABEL_CONTRAST[key]
            if not base.startswith(prefix):
                halt(f"{variant} labels[{key!r}] {text!r} lacks the prefix {prefix!r}")
            inner = match(voc["CC"], base[len(prefix):], cid)
            if not inner:
                halt(f"{variant} labels[{key!r}] {text!r}: {cid} classification not in label_map.json")
            head = entries[0]
        else:
            head = match(entries, base)
            if not head:
                halt(f"{variant} labels[{key!r}] {text!r} is not in label_map.json")
        verb[f"labels.{key}"] = text
        out.append({"cell": key, "label": text, "key": f"labels.{key}", "qualified": qualified, "rule": rule_of(head),
                    "inner_rule": rule_of(inner) if inner else None,
                    "beside": head.get("spec_rule_text") if key in BESIDE else None})
    return out


def main():
    ap = argparse.ArgumentParser(description="Build prototype 1 from Plan B1's synthetic fixtures only.")
    ap.add_argument("--guide", default=str(DEFAULT_GUIDE))
    guide = Path(ap.parse_args().guide).resolve()
    if guide.parts[-3:] != GUIDE_TAIL:
        halt(f"--guide must end in {'/'.join(GUIDE_TAIL)}: {guide}")
    fx = guide / "fixtures" / "synthetic"
    reads, warnings = {}, []

    def read(p, root):
        r = safe_file(p, root)
        b = r.read_bytes()
        reads["Projects/" + "/".join(GUIDE_TAIL) + "/" + r.relative_to(guide).as_posix()] = sha(b)
        return b

    lm = json.loads(read(guide / "label_map.json", guide))
    if lm.get("schema") != "results-guide-label-map/v1":
        halt("label_map.json: unexpected schema")
    m = re.search(r'Mandatory sentence \(:926-928\): "([^"]+)"', read(guide / "STRUCTURE.md", guide).decode())
    if not m:
        halt("STRUCTURE.md: the mandatory sentence (:926-928) was not found")
    hashes = {}
    for line in read(fx / "HASHES.md", fx).decode().splitlines():
        cells = [c.strip().strip("`") for c in line.strip().strip("|").split("|")]
        if len(cells) == 4 and re.fullmatch(r"[0-9a-f]{64}", cells[3]):
            hashes[cells[3]] = cells[0]
    if not hashes:
        halt("HASHES.md lists no fixture")

    other = lm["contrast_other_strings"]
    dos = lm["decisions_only_strings"]
    cells, ctx = [], None
    for e in lm["cell_labels"]:
        if e["key"] != "same":
            ctx = e["key"]
        cells.append((ctx, e))
    voc = {"CC": lm["contrast_classifications"], "Q": lm["qualifier"]["string"], "cells": cells,
           "methods": {e["string"]: e for e in other if e.get("key") == "contrasts.*.method"},
           "kinds": next(e["values"] for e in other if e.get("key") == "contrasts.*.kind"),
           "c7dir": next(e["string"] for e in other if e.get("key") == "contrasts.C7.direction"),
           "incomplete_notes": next(e["values"] for e in lm["side_and_descriptive_strings"]
                                    if e.get("key") == "incomplete_cells.<cell>.note"),
           "do_label": next(e["string"] for e in dos if e["key"] == "[text]"),
           "dep_label": next(e["string"] for e in dos if e["key"] == "departure.label"),
           "argmax_notes": {e["string"] for e in dos if e["key"] == "decisions_only_argmax.note"},
           "argmax_note_patterns": [e["pattern"] for e in dos
                                    if e["key"].startswith("decisions_only_argmax.note (") and "pattern" in e],
           "strict_values": next(e["values"] for e in dos if e["key"] == "decisions_only_argmax.strict_check")}
    approx = lm["approximate_sentence"]["string"]

    raw = []
    for d in sorted(p for p in fx.iterdir() if p.is_dir()):
        if d.is_symlink():
            halt(f"{d}: symlinked directory")
        b = read(d / "ANALYSIS.json", fx)
        h = sha(b)
        if h not in hashes:                       # checked before the file is parsed
            halt(f"{d.name}/ANALYSIS.json sha256 {h[:12]} is not listed in HASHES.md")
        doc = json.loads(b)
        if (doc.get("synthetic") is not True or doc.get("analysis_code") != SYNTH_CODE
                or not str(doc.get("model", "")).startswith("synthetic-") or hashes[h] != doc["model"]):
            halt(f"{d.name}: not a synthetic fixture; real ANALYSIS.json files are filled only under Plan B1's "
                 "post-G-REL checks")
        only(doc, TOP_KEYS, d.name)
        raw.append((d.name, h, doc))
    raw.sort(key=lambda t: t[2]["model"])

    lv = {c["level"] for _, _, doc in raw for c in doc["contrasts"].values()
          if isinstance(c, dict) and c.get("kind") == "three_way" and "level" in c}
    if len(lv) != 1 or not num(next(iter(lv))):
        halt(f"contrasts.*.level is not one registered constant: {sorted(lv)}")
    a = lv.pop()
    levels = {"equivalence": round(1 - 2 * a, 6), "directional": round(1 - a, 6),
              "source": "derived from contrasts.*.level (alpha per side) and checked against label_map.json rule text"}
    if (pct(levels["equivalence"]) not in match(voc["CC"], "equivalent", "C1")["spec_rule_text"]
            or pct(levels["directional"]) not in match(voc["CC"], "materially higher", "C1")["spec_rule_text"]):
        halt("levels derived from contrasts.*.level do not match label_map.json's rule text")

    models, ids = [], set()
    for variant, h, doc in raw:
        if doc["inference"] != approx:
            halt(f"{variant}: inference differs from label_map.json's approximate sentence")
        verb = {"inference": doc["inference"]}
        rows = [contrast_row(variant, cid, doc["contrasts"][cid], voc, levels, warnings)
                for cid in sorted(doc["contrasts"], key=lambda k: int(k[1:]))]
        for r in rows:
            verb[r["key"]] = r["classification"]
            if "direction" in r:
                verb[f"contrasts.{r['id']}.direction"] = r["direction"]
            ids.add(r["id"])
        inc = []
        for cell, v in (doc.get("incomplete_cells") or {}).items():
            only(v, INCOMPLETE_KEYS, f"{variant} incomplete_cells.{cell}")
            if v.get("note") not in voc["incomplete_notes"]:
                halt(f"{variant} incomplete_cells.{cell}.note not in label_map.json")
            inc.append({"cell": cell, **{k: v.get(k) for k in ("present", "planned", "missing", "eff_mean", "note")}})
            verb[f"incomplete_cells.{cell}.note"] = v["note"]
        tail = []
        for cell, v in (doc.get("lower_tail") or {}).items():
            only(v, TAIL_KEYS, f"{variant} lower_tail.{cell}")
            tail.append({"cell": cell, **{k: v.get(k) for k in sorted(TAIL_KEYS)}})
        rec = {"model": doc["model"], "fixture": variant, "sha256": h, "synthetic": True, "cohort": doc.get("cohort"),
               "plan_sha": doc["plan_sha"], "analysis_code": doc["analysis_code"], "exploratory": doc.get("exploratory"),
               "expected_service": doc.get("expected_service"), "inference": doc["inference"],
               "pilot_runs_excluded": doc.get("pilot_runs_excluded"),
               "runs_of_other_cohorts_excluded": doc.get("runs_of_other_cohorts_excluded"),
               "incomplete_cells": inc, "lower_tail": tail, "contrasts": rows,
               "labels": labels(variant, doc, voc, verb), "decisions_only": None}
        dep, arg = doc.get("departure"), doc.get("decisions_only_argmax")
        if dep is not None or arg is not None:
            do = {"label_text": voc["do_label"], "departure": None, "argmax": None}
            if dep is not None:
                only(dep, DEP_KEYS, f"{variant} departure")
                if dep.get("label") != voc["dep_label"]:
                    halt(f"{variant} departure.label not in label_map.json")
                do["departure"] = {"label": dep["label"], "record": dep.get("record")}
                verb["departure.label"] = dep["label"]
            if arg is not None:
                only(arg, ARGMAX_KEYS, f"{variant} decisions_only_argmax")
                note, sc = arg.get("note"), arg.get("strict_check")
                if note is not None and note not in voc["argmax_notes"] and not any(
                        re.fullmatch(p, note) for p in voc["argmax_note_patterns"]):
                    halt(f"{variant} decisions_only_argmax.note not in label_map.json")
                if sc is not None and not any(sc == v or (v.startswith("^") and re.fullmatch(v, sc))
                                              for v in voc["strict_values"]):
                    halt(f"{variant} decisions_only_argmax.strict_check not in label_map.json")
                do["argmax"] = {k: arg.get(k) for k in ("replies_checked", "unverifiable", "reporting_unit",
                                                        "strict_check", "note")}
                if note is not None:
                    verb["decisions_only_argmax.note"] = note
                if sc is not None:
                    verb["decisions_only_argmax.strict_check"] = sc
            rec["decisions_only"] = do
        rec["verbatim"] = verb
        models.append(rec)

    src = "Projects/" + "/".join(GUIDE_TAIL) + "/fixtures/synthetic"
    data = {"schema": "contrast-panel/v1", "synthetic": True,
            "banner": "Synthetic data: Plan B1 fixtures, values invented; not Experiment 1 results",
            "levels": levels, "approximate_sentence": approx, "qualifier": voc["Q"],
            "not_subtract": {"text": m.group(1), "spec_ref": "spec:926-928"},
            "contrast_ids": sorted(ids, key=lambda k: int(k[1:])), "models": models}

    def write(rel, obj):
        p = PROTO / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(obj, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")

    write("data/contrasts.json", data)
    write("data/_provenance.json", {"built_by": "scripts/build.py", "build_sha256": sha(Path(__file__).read_bytes()),
                                    "inputs": reads, "fixture_source": src, "fixture_warnings": warnings,
                                    "exposure": "synthetic fixtures only; each hash-checked against HASHES.md"})
    for f in PAGE_FILES:
        if not (PROTO / f).is_file():
            halt(f"{f} missing: write the page files before building the index")

    def entry(rel, **kw):
        return {"file": rel, "sha256": sha((PROTO / rel).read_bytes()), **kw}

    write("index.json", {
        "schema": "explorer-index/v1", "page": "index.html",
        "regenerate": "python3 -I scripts/build.py --guide <abs path to Projects/AgenticCapital/experiment1/results-guide>",
        "datasets": [entry("data/contrasts.json", owner="Plan B1 synthetic fixtures (values invented)",
                           unit="model x contrast; model x cell label",
                           rows={r["model"]: len(r["contrasts"]) for r in models},
                           sources=[{"path": p, "sha256": s} for p, s in reads.items()],
                           whitelist="TOP_KEYS / CONTRAST_KEYS in scripts/build.py"),
                     entry("data/_provenance.json", owner="scripts/build.py", unit="build record")],
        "reports": [],
        "scripts": [entry(f) for f in PAGE_FILES]})
    for w in warnings:
        print("fixture warning: " + w, file=sys.stderr)
    print(f"wrote data/contrasts.json ({len(models)} models), data/_provenance.json, index.json; "
          f"{len(warnings)} fixture warnings")


if __name__ == "__main__":
    main()
