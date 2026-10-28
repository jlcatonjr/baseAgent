#!/usr/bin/env python3
"""Build prototype 2 (tiered results view): data/tiers.json, data/_provenance.json and index.json.

Plan B2, prototype 2. Reads ONLY Plan B1's synthetic fixtures and closed vocabulary under
<guide> = Projects/AgenticCapital/experiment1/results-guide:
  fixtures/synthetic/HASHES.md; fixtures/synthetic/<variant>/ANALYSIS.json (hash-checked against HASHES.md BEFORE it is
  parsed); label_map.json; and, from experiment1/spec/, the registered spec (hash-checked against label_map.json's
  derived_from.spec_sha256) for one sentence: the interaction's three-way reading (spec:1354-1357).
Every key in a fixture must be in KEY_TIER (the fixed key -> tier map) and in the per-object allowlists below; any other
key halts the build. A key added to the fixtures is shown only after a reviewed change to these allowlists.
Halts on: a file not listed in HASHES.md; a record without "synthetic": true, with a real analysis code or a model not
named "synthetic-*"; an unmapped or unknown key; a string outside label_map.json. Never opens results/ (results/t51/**,
results/final/, results/t51_index_price_misreads/), any other ANALYSIS.json or any *result.json.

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
SPEC_REL = ("spec", "EXPERIMENT_1_SPEC_PART_A_CONTENT.md")
SYNTH_CODE = "0" * 64
PAGE_FILES = ["index.html", "css/tiers.css", "js/load.js", "js/app.js", "scripts/build.py"]
CIDS = [f"C{i}" for i in range(1, 9)]

# The five bands, top to bottom. The order is fixed here and checked by the e2e test; Confirmatory cannot be hidden.
TIERS = [
    {"id": "confirmatory", "title": "Confirmatory", "optional": False,
     "scope": "The registered family: each contrast's classification and the cell labels built from them."},
    {"id": "t0", "title": "Temperature zero (qualifies the confirmatory family; not counted in it)", "optional": True,
     "scope": "Temperature-zero robustness labels. They qualify the confirmatory results and are never part of them."},
    {"id": "diagnostics", "title": "Diagnostics", "optional": True,
     "scope": "Small prespecified diagnostics, reported whatever they show (spec :755-776)."},
    {"id": "side", "title": "Side runs", "optional": True,
     "scope": "The finer grid and the extension cells, each with its own note."},
    {"id": "descriptive", "title": "Descriptive", "optional": True,
     "scope": "Registered but outside the family: the institution interaction and the lower tail."},
]
TIER_IDS = [t["id"] for t in TIERS]

# Fixed key -> tier map. "identity" is the model header above the bands; "not rendered" is kept out of the page.
# A top-level key, or a second-level key under robustness / side_runs, that is not here halts the build.
KEY_TIER = {
    "synthetic": "identity", "model": "identity", "plan_sha": "identity", "cohort": "identity",
    "analysis_code": "identity", "exploratory": "identity", "expected_service": "identity", "inference": "identity",
    "pilot_runs_excluded": "identity", "runs_of_other_cohorts_excluded": "identity", "incomplete_cells": "identity",
    "departure": "identity", "decisions_only_argmax": "identity", "runtime": "not rendered",
    "contrasts": "confirmatory", "labels": "confirmatory", "collapse_sensitivity": "confirmatory",
    "robustness.labels": "t0", "robustness.note": "t0", "robustness.t0_classifications": "t0",
    "robustness.cells": "t0", "robustness.t0_screen": "t0",
    "side_runs.finer_grid": "side", "side_runs.extensions": "side", "side_runs.robustness": "side",
    "side_runs.note": "side",
    "interaction": "descriptive", "lower_tail": "descriptive",
}
NESTED_TIER = {"robustness", "side_runs"}     # tier is decided one level down

CONTRAST_KEYS = {
    "three_way": {"kind", "classification", "delta", "level", "n_llm", "n_llm_undefined", "n_comparator", "diff", "se",
                  "method", "equivalence_interval", "directional_interval", "welch_directional_interval", "runs",
                  "runs_trading", "direction"},
    "directional": {"kind", "classification", "diff", "se", "method", "interval", "activity_safeguard",
                    "dispersion_safeguard", "runs", "runs_trading", "material", "level"},
    "bounds": {"kind", "classification", "rates", "tau", "runs", "runs_trading", "level"},
    "all_controls": {"kind", "classification", "per_control", "level"},
    # an incomplete contrast is emitted without a kind (analyze.py:658-683): its classification only
    None: {"classification", "direction"},
}
# allowlist update, 2026-10-28: "level" added to directional / bounds / all_controls after Plan B1's build_synthetic.py
# extension (C5 analysis.py:206-235, C6 :238-262, C8 :265-286); the kindless incomplete contrast added at the same time.
LABEL_KEYS = ["LS-B", "LT-B", "LL-B", "LS-U", "Tier B minus Tier A (LS-B against LS-A)",
              "LS-B against the informed controls"]
LABEL_COLS = {"LS-B": ["C1", "C2"], "LT-B": ["C3", "C4"], "LL-B": ["C5"], "LS-U": ["C6"],
              "Tier B minus Tier A (LS-B against LS-A)": ["C7"], "LS-B against the informed controls": ["C8"]}
LABEL_CONTRAST = {"LL-B": ("price: ", "C5"), "LS-U": ("discipline: ", "C6"),
                  "Tier B minus Tier A (LS-B against LS-A)": ("", "C7"),
                  "LS-B against the informed controls": ("", "C8")}
QUALIFIABLE = {"LS-B", "LT-B", "Tier B minus Tier A (LS-B against LS-A)", "LS-B against the informed controls"}
SENS_OF = {"LS-B": "C1", "LT-B": "C3", "Tier B minus Tier A (LS-B against LS-A)": "C7",
           "LS-B against the informed controls": "C8"}
SENS_KEYS = {"tipping_share", "probability_unseen", "sensitive"}
ROBUSTNESS_KEYS = {"labels", "note", "t0_classifications", "cells", "t0_screen"}
T0_SCREEN_KEYS = {"outcome", "passed", "unusable", "prompts", "cutoff", "reason"}
T0_CELL_KEYS = {"runs", "required", "declared"}
T0_CELLS = {"LS-B-t0", "LT-B-t0", "LL-B-t0"}
SIDE_KEYS = {"finer_grid", "extensions", "robustness", "note"}
FINER_KEYS = {"status", "runs", "planned", "d_spacing_5", "d_spacing_1", "agree", "note"}
EXT_KEYS = {"runs", "planned", "eff_mean", "abs_err_mean", "trading_share", "note"}
SIDE_ROB_KEYS = {"runs", "planned", "note"}
INTERACTION_KEYS = {"estimate", "ci95", "note"}
TAIL_KEYS = {"n", "mean", "minimum", "runs_below_comparator_1st_percentile"}
INCOMPLETE_KEYS = {"present", "planned", "missing", "eff_mean", "note"}
DEP_KEYS = {"label", "record", "record_sha256", "plan_frozen_under", "analyzed_under"}
ARGMAX_KEYS = {"replies_checked", "unverifiable", "note", "reporting_unit", "below_argmax_within_unit",
               "below_argmax_by_phase_cell", "strict_check"}
CODE_TEXT = "(code text; no spec sentence)"
# Plain labels for the record fields shown to readers. The raw key stays in the detail panel and the table's key column.
FIELD_LABELS = {
    "outcome": "outcome", "passed": "passed", "unusable": "unusable replies", "prompts": "prompts", "cutoff": "cutoff",
    "reason": "reason", "runs": "runs", "required": "runs required", "declared": "declared", "planned": "runs planned",
    "d_spacing_5": "difference at grid spacing 5", "d_spacing_1": "difference at grid spacing 1",
    "agree": "the two spacings agree", "eff_mean": "mean efficiency", "abs_err_mean": "mean absolute price error",
    "trading_share": "share of runs that traded", "estimate": "estimate", "ci95": "95% interval", "n": "runs",
    "mean": "mean", "minimum": "minimum",
    "runs_below_comparator_1st_percentile": "runs below the comparator's 1st percentile",
}


def pct(v):
    return f"{v * 100:.6g}%"


def denom_of(cid, c, cls, rule_text, where):
    """One denominator line for a confirmatory classification cell, from its own contrast record only."""
    kind = c.get("kind")
    d = {}
    if c.get("n_llm") is not None:
        d["llm_runs"] = c["n_llm"]
        if c.get("n_llm_undefined") is not None:
            d["llm_runs_undefined"] = c["n_llm_undefined"]
    elif c.get("runs") is not None:
        d["llm_runs"] = c["runs"]
    if c.get("n_comparator") is not None:
        d["comparator_runs"] = c["n_comparator"]
    if c.get("runs_trading") is not None and c.get("runs") is not None:
        d["runs_trading"], d["runs"] = c["runs_trading"], c["runs"]
    lv = c.get("level")
    if cls.startswith("not completed"):
        reads = "no interval: the contrast was not analysed confirmatorily"
    elif cls.startswith("unassessable"):
        reads = "no interval: the contrast is unassessable"
    elif kind == "three_way":
        eq, dr = pct(1 - 2 * lv), pct(1 - lv)
        if cls == "equivalent":
            reads = f"the {eq} equivalence interval"
        elif cls in ("materially higher", "materially lower"):
            reads = f"the {dr} directional interval"
        elif cls == "unresolved":
            reads = f"both intervals ({eq} equivalence and {dr} directional)"
        else:
            halt(f"{where}: cannot tell which interval the rule for {cls!r} reads")
        if cls in ("equivalent", "materially higher") and (eq if cls == "equivalent" else dr) not in rule_text:
            halt(f"{where}: the level derived from contrasts.{cid}.level is not in the rule text")
    elif kind == "directional":
        reads = f"the {pct(1 - lv)} interval of the difference"
        if cls == "adds materially" and pct(1 - lv) not in rule_text:
            halt(f"{where}: the level derived from contrasts.{cid}.level is not in the rule text")
    elif kind == "bounds":
        reads = "the LLM's upper bounds against ZI-U's lower bounds"
    elif kind == "all_controls":
        reads = "each informed control's own interval"
    else:
        halt(f"{where}: no denominator rule for kind {kind!r}")
    d["reads"] = reads
    return d
DIAG_PLACEHOLDER = ("Reversed-menu diagnostic (spec :757-771): no source in ANALYSIS.json yet. Its output comes from "
                    "sim/diagnostics.py, a source still to be named (results guide STRUCTURE.md section 7).")


def halt(msg):
    sys.exit("HALT: " + msg)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def only(d, allowed, where):
    if not isinstance(d, dict):
        halt(f"{where}: not an object")
    extra = set(d) - allowed
    if extra:
        halt(f"{where}: unknown key(s) {sorted(extra)}; extend the allowlist in scripts/build.py only after review")


def safe_file(p, root):
    if p.is_symlink() or not p.is_file():
        halt(f"{p}: not a regular file")
    r = p.resolve()
    if root not in r.parents:
        halt(f"{p}: outside {root}")
    if "results" in r.parts:
        halt(f"{p}: a results/ path is never read here")
    return r


def tier_of(path):
    """The fixed key -> tier map; halts on an unmapped key."""
    k = path[0] if path[0] not in NESTED_TIER else ".".join(path[:2])
    if k not in KEY_TIER:
        halt(f"key {'.'.join(path)!r} has no tier in KEY_TIER; map it in scripts/build.py only after review")
    return KEY_TIER[k]


def match(entries, text, cid=None):
    for e in entries:
        if cid and cid not in e.get("applies_to", [cid]):
            continue
        if e.get("string") == text:
            return e
        p = e.get("pattern")
        if p and "<" not in p and re.fullmatch(p, text):
            return e
    return None


def rule_of(e):
    r = {k: e.get(src) for k, src in (("text", "spec_rule_text"), ("spec_ref", "spec_ref"),
                                      ("emitted_by", "emitted_by"), ("open_for_kevin", "open_for_kevin"),
                                      ("note", "note"))}
    return r


def item(key, text, tier, rule, **kw):
    if not isinstance(text, str) or not text:
        halt(f"{key}: not a non-empty string")
    return {"kind": "string", "key": key, "text": text, "tier": tier, "rule": rule,
            "code_text": not ((rule or {}).get("text") or (rule or {}).get("spec_ref")), **kw}


def fields_item(label, tier, fields, key):
    """A counts record: numbers shown as-is, strings verbatim with their key."""
    out = []
    for name, v, k in fields:
        if v is None:
            continue
        field, name = name, FIELD_LABELS.get(name, name)
        if isinstance(v, bool):
            out.append({"name": name, "field": field, "value": "yes" if v else "no"})
        elif num(v):
            out.append({"name": name, "field": field, "value": v})
        elif isinstance(v, list) and len(v) == 2 and all(num(x) for x in v):
            out.append({"name": name, "field": field, "value": v})
        elif isinstance(v, str):
            out.append({"name": name, "field": field, "text": v, "key": k})
        else:
            halt(f"{k}: unexpected value {v!r}")
    return {"kind": "fields", "label": label, "tier": tier, "key": key, "fields": out}


def main():
    ap = argparse.ArgumentParser(description="Build prototype 2 from Plan B1's synthetic fixtures only.")
    ap.add_argument("--guide", default=str(DEFAULT_GUIDE))
    guide = Path(ap.parse_args().guide).resolve()
    if guide.parts[-3:] != GUIDE_TAIL:
        halt(f"--guide must end in {'/'.join(GUIDE_TAIL)}: {guide}")
    exp1 = guide.parent
    fx = guide / "fixtures" / "synthetic"
    reads = {}

    def read(p, root):
        r = safe_file(p, root)
        b = r.read_bytes()
        reads["Projects/AgenticCapital/experiment1/" + r.relative_to(exp1).as_posix()] = sha(b)
        return b

    lm = json.loads(read(guide / "label_map.json", guide))
    if lm.get("schema") != "results-guide-label-map/v1":
        halt("label_map.json: unexpected schema")
    spec_b = read(exp1.joinpath(*SPEC_REL), exp1 / "spec")
    if sha(spec_b) != lm["derived_from"]["spec_sha256"]:
        halt("the spec's sha256 differs from label_map.json derived_from.spec_sha256; line references do not hold")
    spec_lines = spec_b.decode().splitlines()
    window = " ".join(spec_lines[1353:1357])          # spec :1354-1357 (1-based)
    m = re.search(r"A negative value means .*? or both\.", re.sub(r"\s+", " ", window))
    if not m:
        halt("spec :1354-1357: the interaction's three-way reading sentence was not found")
    reading = {"text": m.group(0), "spec_ref": "spec:1354-1357"}

    hashes = {}
    for line in read(fx / "HASHES.md", fx).decode().splitlines():
        cells = [c.strip().strip("`") for c in line.strip().strip("|").split("|")]
        if len(cells) == 4 and re.fullmatch(r"[0-9a-f]{64}", cells[3]):
            hashes[cells[3]] = cells[0]
    if not hashes:
        halt("HASHES.md lists no fixture")

    CC = lm["contrast_classifications"]
    Q = lm["qualifier"]["string"]
    cells, ctx = [], None
    for e in lm["cell_labels"]:
        if e["key"] != "same":
            ctx = e["key"]
        cells.append((ctx, e))
    other = lm["contrast_other_strings"]
    side = lm["side_and_descriptive_strings"]
    dos = lm["decisions_only_strings"]
    RL = lm["robustness_labels"]
    c7dir = next(e for e in other if e.get("key") == "contrasts.C7.direction")
    kinds = next(e["values"] for e in other if e.get("key") == "contrasts.*.kind")

    def side_entry(key, text):
        for e in side:
            if e.get("key") == key and (e.get("string") == text or text in e.get("values", [])):
                return e
        return None

    def side_rule(key, text, where):
        e = side_entry(key, text)
        if not e:
            halt(f"{where}: {text!r} not in label_map.json for {key}")
        return rule_of(e)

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
        for k, v in doc.items():                  # every key must have a tier
            if k in NESTED_TIER:
                only(v, ROBUSTNESS_KEYS if k == "robustness" else SIDE_KEYS, f"{d.name} {k}")
                for k2 in v:
                    tier_of([k, k2])
            else:
                tier_of([k])
        raw.append((d.name, h, doc))
    raw.sort(key=lambda t: t[2]["model"])

    models = []
    for variant, h, doc in raw:
        W = f"{variant}"
        verb = {}

        def put(it):
            if it["kind"] == "string":
                verb[it["key"]] = it["text"]
            elif it["kind"] == "fields":
                for f in it["fields"]:
                    if "key" in f:
                        verb[f["key"]] = f["text"]
            return it

        # ---- confirmatory
        cs = doc.get("contrasts")
        only(cs, set(CIDS), f"{W} contrasts")
        cls_cells, dir_items = [], {}
        for cid in CIDS:
            c = cs.get(cid)
            if c is None:
                halt(f"{W} contrasts.{cid} missing")
            kind = c.get("kind") if isinstance(c, dict) else "?"
            if (kind is not None and kind not in kinds) or kind not in CONTRAST_KEYS:
                halt(f"{W} contrasts.{cid}: kind {kind!r} not in label_map.json")
            only(c, CONTRAST_KEYS[kind], f"{W} contrasts.{cid}")
            cls = c.get("classification")
            if not isinstance(cls, str) or cls.endswith(Q):
                halt(f"{W} contrasts.{cid}: missing or qualified classification")
            e = match(CC, cls, cid)
            if not e:
                halt(f"{W} contrasts.{cid}.classification {cls!r} not in label_map.json for {cid}")
            its = [put(item(f"contrasts.{cid}.classification", cls, "confirmatory", rule_of(e)))]
            if "direction" in c:
                if c["direction"] != c7dir["string"]:
                    halt(f"{W} contrasts.{cid}.direction not in label_map.json")
                its.append(put(item(f"contrasts.{cid}.direction", c["direction"], "confirmatory", rule_of(c7dir))))
            cls_cells.append({"cols": [cid], "items": its,
                              "denom": denom_of(cid, c, cls, e.get("spec_rule_text") or "", f"{W} contrasts.{cid}")})
        sens = doc.get("collapse_sensitivity") or {}
        only(sens, {"C1", "C3", "C7", "C8"}, f"{W} collapse_sensitivity")
        lab = doc.get("labels")
        only(lab, set(LABEL_KEYS), f"{W} labels")
        lab_cells = []
        for key in LABEL_KEYS:
            if key not in lab:
                halt(f"{W}: labels[{key!r}] missing")
            text = lab[key]
            base = text
            if text.endswith(Q):
                if key not in QUALIFIABLE:
                    halt(f"{W}: qualifier on labels[{key!r}] (label_map.json: never)")
                base = text[: -len(Q)]
            entries = [e for cx, e in cells if f"labels['{key}']" in cx]
            if not entries:
                halt(f"label_map.json has no cell_labels entry for {key!r}")
            inner = None
            if key in LABEL_CONTRAST:
                prefix, cid = LABEL_CONTRAST[key]
                if not base.startswith(prefix):
                    halt(f"{W} labels[{key!r}] lacks the prefix {prefix!r}")
                inner = match(CC, base[len(prefix):], cid)
                if not inner:
                    halt(f"{W} labels[{key!r}] {text!r}: {cid} classification not in label_map.json")
                head = entries[0]
            else:
                head = match(entries, base)
                if not head:
                    halt(f"{W} labels[{key!r}] {text!r} is not in label_map.json")
            extra = {"cell": key, "inner_rule": rule_of(inner) if inner else None}
            s = sens.get(SENS_OF.get(key, ""))
            if s is not None:
                sub = {k: v for k, v in s.items() if k in SENS_KEYS}
                if key == "Tier B minus Tier A (LS-B against LS-A)":
                    only(s, {"LS-B", "LS-A", "sensitive"}, f"{W} collapse_sensitivity.C7")
                    arms = [a for a in ("LS-B", "LS-A") if a in s]
                    for arm in arms:
                        only(s[arm], SENS_KEYS, f"{W} collapse_sensitivity.C7.{arm}")
                    sub = {"sensitive": s.get("sensitive"), **{f"{arm} {k}": s[arm].get(k) for arm in arms
                                                               for k in ("tipping_share", "probability_unseen")}}
                else:
                    only(s, SENS_KEYS, f"{W} collapse_sensitivity.{SENS_OF[key]}")
                extra["sensitivity"] = {"key": f"collapse_sensitivity.{SENS_OF[key]}", **sub}
            if key == "LS-B against the informed controls":
                extra["beside"] = head.get("spec_rule_text")
            lab_cells.append({"cols": LABEL_COLS[key],
                              "items": [put(item(f"labels.{key}", text, "confirmatory", rule_of(head), **extra))]})
        confirm = {"tier": "confirmatory", "title_item": None,
                   "rows": [{"name": "Classification", "cells": cls_cells},
                            {"name": "Cell label", "cells": lab_cells}]}

        # ---- T=0
        rob = doc.get("robustness") or {}
        t0_rows, t0_title = [], None
        if "note" in rob:
            t0_title = put(item("robustness.note", rob["note"], "t0",
                                side_rule("robustness.note", rob["note"], f"{W} robustness.note")))
        rl = rob.get("labels")
        if rl is not None:
            only(rl, set(CIDS), f"{W} robustness.labels")
            row = []
            for cid in CIDS:
                if cid not in rl:
                    row.append({"cols": [cid], "items": [], "empty": "No temperature-zero label for this contrast in this file."})
                    continue
                e = match(RL, rl[cid])
                if not e or (e.get("applies_to") and cid not in e["applies_to"]):
                    halt(f"{W} robustness.labels.{cid} {rl[cid]!r} not in label_map.json")
                row.append({"cols": [cid], "items": [put(item(f"robustness.labels.{cid}", rl[cid], "t0", rule_of(e)))]})
            t0_rows.append({"name": "Temperature-zero label", "cells": row})
        t0c = rob.get("t0_classifications")
        if t0c == {}:
            t0_rows.append({"name": "Temperature-zero classification (description)",
                            "cells": [{"cols": CIDS, "items": [],
                                       "empty": "This file records no temperature-zero classification."}]})
        elif t0c is not None:
            only(t0c, set(CIDS), f"{W} robustness.t0_classifications")
            row = []
            for cid in CIDS:
                c = t0c.get(cid)
                if c is None:
                    row.append({"cols": [cid], "items": [], "empty": "No temperature-zero classification."})
                    continue
                kind = c.get("kind") if isinstance(c, dict) else None
                if kind not in CONTRAST_KEYS:
                    halt(f"{W} robustness.t0_classifications.{cid}: kind {kind!r}")
                only(c, CONTRAST_KEYS[kind], f"{W} robustness.t0_classifications.{cid}")
                e = match(CC, c.get("classification", ""), cid)
                if not e:
                    halt(f"{W} robustness.t0_classifications.{cid}.classification not in label_map.json")
                row.append({"cols": [cid], "items": [put(item(f"robustness.t0_classifications.{cid}.classification",
                                                               c["classification"], "t0", rule_of(e)))]})
            t0_rows.append({"name": "Temperature-zero classification (description)", "cells": row})
        scr = rob.get("t0_screen")
        if scr is not None:
            only(scr, T0_SCREEN_KEYS, f"{W} robustness.t0_screen")
            outs = next(e["values"] for e in side if e.get("key") == "robustness.t0_screen.outcome")
            if scr.get("outcome") is not None and not isinstance(scr["outcome"], str):
                halt(f"{W} robustness.t0_screen.outcome: not a string")
            if scr.get("outcome") not in outs and "<other or null>" not in outs:
                halt(f"{W} robustness.t0_screen.outcome not in label_map.json")
            fi = fields_item("Temperature-zero screen", "t0",
                             [(k, scr.get(k), f"robustness.t0_screen.{k}")
                              for k in ("outcome", "passed", "unusable", "prompts", "cutoff", "reason")],
                             "robustness.t0_screen")
            t0_rows.append({"name": "Temperature-zero screen", "cells": [{"cols": CIDS, "items": [put(fi)]}]})
        else:
            t0_rows.append({"name": "Temperature-zero screen", "cells": [{"cols": CIDS, "items": [],
                                                              "empty": "This file records no temperature-zero screen."}]})
        t0cells = rob.get("cells")
        if t0cells == {}:
            t0_rows.append({"name": "Temperature-zero cells", "cells": [{"cols": CIDS, "items": [],
                                                             "empty": "This file records no temperature-zero cell."}]})
        elif t0cells is not None:
            only(t0cells, T0_CELLS, f"{W} robustness.cells")
            its = []
            for cell in sorted(t0cells):
                only(t0cells[cell], T0_CELL_KEYS, f"{W} robustness.cells.{cell}")
                its.append(put(fields_item(cell, "t0", [(k, t0cells[cell].get(k), f"robustness.cells.{cell}.{k}")
                                                        for k in ("runs", "required", "declared")],
                                           f"robustness.cells.{cell}")))
            t0_rows.append({"name": "Temperature-zero cells", "cells": [{"cols": CIDS, "items": its}]})
        t0 = {"tier": "t0", "title_item": t0_title, "rows": t0_rows}

        # ---- diagnostics
        diag = {"tier": "diagnostics", "title_item": None,
                "rows": [{"name": "Reversed menu", "cells": [{"cols": CIDS, "items": [],
                                                              "placeholder": DIAG_PLACEHOLDER}]}]}

        # ---- side runs
        sr = doc.get("side_runs") or {}
        s_title, s_rows = None, []
        if "note" in sr:
            s_title = put(item("side_runs.note", sr["note"], "side",
                               side_rule("side_runs.note", sr["note"], f"{W} side_runs.note")))
        fg = sr.get("finer_grid")
        if fg is not None:
            only(fg, FINER_KEYS, f"{W} side_runs.finer_grid")
            its = []
            if "status" in fg:
                its.append(put(item("side_runs.finer_grid.status", fg["status"], "side",
                                    side_rule("side_runs.finer_grid.status", fg["status"], W))))
            fields = [(k, fg.get(k), f"side_runs.finer_grid.{k}")
                      for k in ("runs", "planned", "d_spacing_5", "d_spacing_1", "agree")]
            if any(v is not None for _, v, _ in fields):
                its.append(put(fields_item("Finer grid (LL-B at spacing 1)", "side", fields, "side_runs.finer_grid")))
            if "note" in fg:
                its.append(put(item("side_runs.finer_grid.note", fg["note"], "side",
                                    side_rule("side_runs.finer_grid.note", fg["note"], W))))
            s_rows.append({"name": "Finer grid", "cells": [{"cols": CIDS, "items": its}]})
        for part, keys, label in (("extensions", EXT_KEYS, "Extension cells"),
                                  ("robustness", SIDE_ROB_KEYS, "Robustness cells (counts only)")):
            v = sr.get(part)
            if v is None:
                continue
            if not isinstance(v, dict):
                halt(f"{W} side_runs.{part}: not an object")
            its = []
            for cell in sorted(v):
                only(v[cell], keys, f"{W} side_runs.{part}.{cell}")
                its.append(put(fields_item(cell, "side", [(k, v[cell].get(k), f"side_runs.{part}.{cell}.{k}")
                                                          for k in sorted(keys - {"note"})],
                                           f"side_runs.{part}.{cell}")))
                if "note" in v[cell]:
                    its.append(put(item(f"side_runs.{part}.{cell}.note", v[cell]["note"], "side",
                                        side_rule(f"side_runs.{part}.<cell>.note", v[cell]["note"], W))))
            cell = {"cols": CIDS, "items": its}
            if not its:
                cell["empty"] = f"This file records no {label.lower()}."
            s_rows.append({"name": label, "cells": [cell]})
        side_band = {"tier": "side", "title_item": s_title, "rows": s_rows}

        # ---- descriptive
        ia = doc.get("interaction")
        d_rows = []
        icell = {"cols": CIDS, "items": [], "reading": reading}
        if ia is None:
            icell["empty"] = "This file records no interaction estimate."
        else:
            only(ia, INTERACTION_KEYS, f"{W} interaction")
            icell["items"].append(put(fields_item("Institution interaction", "descriptive",
                                                  [("estimate", ia.get("estimate"), "interaction.estimate"),
                                                   ("95% interval", ia.get("ci95"), "interaction.ci95")],
                                                  "interaction")))
            if "note" in ia:
                icell["items"].append(put(item("interaction.note", ia["note"], "descriptive",
                                               side_rule("interaction.note", ia["note"], W))))
        d_rows.append({"name": "Institution interaction", "cells": [icell]})
        its = []
        for cell, v in sorted((doc.get("lower_tail") or {}).items()):
            only(v, TAIL_KEYS, f"{W} lower_tail.{cell}")
            its.append(put(fields_item(f"Lower tail, {cell}", "descriptive",
                                       [(k, v.get(k), f"lower_tail.{cell}.{k}")
                                        for k in ("n", "mean", "minimum", "runs_below_comparator_1st_percentile")],
                                       f"lower_tail.{cell}")))
        tcell = {"cols": CIDS, "items": its}
        if not its:
            tcell["empty"] = "This file records no lower tail."
        d_rows.append({"name": "Lower tail", "cells": [tcell]})
        desc = {"tier": "descriptive", "title_item": None, "rows": d_rows}

        # ---- identity header (outside the bands)
        if doc["inference"] != lm["approximate_sentence"]["string"]:
            halt(f"{W}: inference differs from label_map.json's approximate sentence")
        verb["inference"] = doc["inference"]
        inc = []
        notes = next(e["values"] for e in side if e.get("key") == "incomplete_cells.<cell>.note")
        for cell, v in sorted((doc.get("incomplete_cells") or {}).items()):
            only(v, INCOMPLETE_KEYS, f"{W} incomplete_cells.{cell}")
            if v.get("note") not in notes:
                halt(f"{W} incomplete_cells.{cell}.note not in label_map.json")
            miss = v.get("missing")
            if isinstance(miss, list):
                if not all(isinstance(x, int) for x in miss):
                    halt(f"{W} incomplete_cells.{cell}.missing: not a list of run ids")
                miss = len(miss)
            inc.append({"cell": cell, **{k: v.get(k) for k in ("present", "planned", "eff_mean")}, "missing": miss,
                        "note": v["note"], "key": f"incomplete_cells.{cell}.note"})
            verb[f"incomplete_cells.{cell}.note"] = v["note"]
        do = None
        dep, arg = doc.get("departure"), doc.get("decisions_only_argmax")
        if dep is not None or arg is not None:
            do = {"label_text": next(e["string"] for e in dos if e["key"] == "[text]"), "departure": None,
                  "argmax": None}
            if dep is not None:
                only(dep, DEP_KEYS, f"{W} departure")
                if dep.get("label") != next(e["string"] for e in dos if e["key"] == "departure.label"):
                    halt(f"{W} departure.label not in label_map.json")
                do["departure"] = {"label": dep["label"], "record": dep.get("record")}
                verb["departure.label"] = dep["label"]
            if arg is not None:
                only(arg, ARGMAX_KEYS, f"{W} decisions_only_argmax")
                note, sc = arg.get("note"), arg.get("strict_check")
                okn = {e["string"] for e in dos if e["key"] == "decisions_only_argmax.note"}
                pats = [e["pattern"] for e in dos if e["key"].startswith("decisions_only_argmax.note (")]
                if note is not None and note not in okn and not any(re.fullmatch(p, note) for p in pats):
                    halt(f"{W} decisions_only_argmax.note not in label_map.json")
                svals = next(e["values"] for e in dos if e["key"] == "decisions_only_argmax.strict_check")
                if sc is not None and not any(sc == v or (v.startswith("^") and re.fullmatch(v, sc)) for v in svals):
                    halt(f"{W} decisions_only_argmax.strict_check not in label_map.json")
                do["argmax"] = {k: arg.get(k) for k in ("replies_checked", "unverifiable", "strict_check", "note")}
                if note is not None:
                    verb["decisions_only_argmax.note"] = note
                if sc is not None:
                    verb["decisions_only_argmax.strict_check"] = sc
        models.append({
            "model": doc["model"], "fixture": variant, "sha256": h, "synthetic": True, "cohort": doc.get("cohort"),
            "plan_sha": doc["plan_sha"], "analysis_code": doc["analysis_code"], "exploratory": doc.get("exploratory"),
            "expected_service": doc.get("expected_service"), "inference": doc["inference"],
            "pilot_runs_excluded": doc.get("pilot_runs_excluded"),
            "runs_of_other_cohorts_excluded": doc.get("runs_of_other_cohorts_excluded"),
            "incomplete_cells": inc, "decisions_only": do,
            "bands": [confirm, t0, diag, side_band, desc], "verbatim": verb})

    for mo in models:
        if [b["tier"] for b in mo["bands"]] != TIER_IDS:
            halt(f"{mo['model']}: band order differs from TIERS")

    src = "Projects/" + "/".join(GUIDE_TAIL) + "/fixtures/synthetic"
    data = {"schema": "tiers/v1", "synthetic": True,
            "banner": "Synthetic data: Plan B1 fixtures, values invented; not Experiment 1 results",
            "tiers": TIERS, "contrast_ids": CIDS, "code_text_marker": CODE_TEXT,
            "key_tier_map": KEY_TIER, "qualifier": Q, "approximate_sentence": lm["approximate_sentence"]["string"],
            "models": models}

    def write(rel, obj):
        p = PROTO / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(obj, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")

    write("data/tiers.json", data)
    write("data/_provenance.json", {"built_by": "scripts/build.py", "build_sha256": sha(Path(__file__).read_bytes()),
                                    "inputs": reads, "fixture_source": src,
                                    "exposure": "synthetic fixtures only; each hash-checked against HASHES.md; the "
                                                "spec hash-checked against label_map.json"})
    for f in PAGE_FILES:
        if not (PROTO / f).is_file():
            halt(f"{f} missing: write the page files before building the index")

    def entry(rel, **kw):
        return {"file": rel, "sha256": sha((PROTO / rel).read_bytes()), **kw}

    write("index.json", {
        "schema": "explorer-index/v1", "page": "index.html",
        "regenerate": "python3 -I scripts/build.py --guide <abs path to Projects/AgenticCapital/experiment1/results-guide>",
        "datasets": [entry("data/tiers.json", owner="Plan B1 synthetic fixtures (values invented)",
                           unit="model x tier x contrast column",
                           rows={mo["model"]: len(mo["verbatim"]) for mo in models},
                           sources=[{"path": p, "sha256": s} for p, s in reads.items()],
                           whitelist="KEY_TIER and the *_KEYS allowlists in scripts/build.py"),
                     entry("data/_provenance.json", owner="scripts/build.py", unit="build record")],
        "reports": [],
        "scripts": [entry(f) for f in PAGE_FILES]})
    print(f"wrote data/tiers.json ({len(models)} models), data/_provenance.json, index.json")


if __name__ == "__main__":
    main()
