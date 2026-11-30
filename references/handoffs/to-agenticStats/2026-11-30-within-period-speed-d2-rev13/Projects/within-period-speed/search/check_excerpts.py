#!/usr/bin/env python3
"""Check D1b's archived excerpts against the saved abstract responses (W3 of agenticStats' audit of D1b revision 7).

For every lookup in 2026-11-29-abstract-lookups.json that keeps an "excerpt" (and any "further_excerpts"), this finds
the abstract in the saved response, checks that its SHA-256 is the recorded one, and checks that each excerpt is an
exact substring of it. As a control it also reports whether the NFKC-normalised excerpt is a substring (for an excerpt
holding a compatibility character, such as a ligature, an exact check must match where the normalised one does not).
It prints and writes only identifiers, hashes and booleans (including this script's own SHA-256): no publisher text.

How each abstract string is taken from its saved response (no whitespace is collapsed, no Unicode normalisation):
  arXiv export API (Atom XML)  the text of the entry's <summary> element as parsed by Python's xml.etree.ElementTree
                               (which decodes XML entities and, as XML requires, normalises line endings to \\n);
  CrossRef (crossref-abstracts.json)       the "abstract" string of the DOI's record, JSON escapes decoded;
  Semantic Scholar (s2-batch*.json)        the "abstract" string of the paper whose externalIds.DOI matches.
The saved responses hold publishers' abstracts, so they are in no repository; pass their folder as the argument.

Usage: python3 check_excerpts.py <saved-responses folder> [<lookups json>] [--out <result json>]
"""
import hashlib
import json
import sys
import time
import unicodedata
import xml.etree.ElementTree as ET
from pathlib import Path

ATOM = "{http://www.w3.org/2005/Atom}"


def sha(s):
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def abstracts(folder):
    out = {}
    for f in sorted(folder.glob("arxiv-*.xml")):
        entry = ET.parse(f).getroot().find(f"{ATOM}entry")
        out[f.stem[len("arxiv-"):]] = (entry.find(f"{ATOM}summary").text, f.name)
    cr = folder / "crossref-abstracts.json"
    if cr.exists():
        for doi, rec in json.loads(cr.read_text()).items():
            if isinstance(rec, dict) and rec.get("abstract"):
                out[doi.lower()] = (rec["abstract"], cr.name)
    for f in sorted(folder.glob("s2-*.json")):
        data = json.loads(f.read_text())
        if not isinstance(data, list):
            continue
        for p in data:
            if isinstance(p, dict) and p.get("abstract") and (p.get("externalIds") or {}).get("DOI"):
                out.setdefault("doi:" + p["externalIds"]["DOI"].lower(), (p["abstract"], f.name))
    return out


def key(lookup):
    i = lookup["id"]
    return ("doi:" + i[4:].lower()) if i.upper().startswith("DOI:") else i.lower()


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    out_path = sys.argv[sys.argv.index("--out") + 1] if "--out" in sys.argv else None
    if out_path in args:
        args.remove(out_path)
    folder = Path(args[0])
    lookups_path = Path(args[1]) if len(args) > 1 else Path(__file__).parent / "2026-11-29-abstract-lookups.json"
    found = abstracts(folder)
    rows = []
    for lk in json.loads(lookups_path.read_text())["lookups"]:
        if "excerpt" not in lk:
            continue
        ab, src = found.get(key(lk)) or found.get(lk["id"].lower()) or (None, None)
        ex = [lk["excerpt"]]
        fe = lk.get("further_excerpts") or []
        ex += [fe] if isinstance(fe, str) else list(fe)
        for n, e in enumerate(ex):
            rows.append({"id": lk["id"], "excerpt_index": n, "saved_file": src,
                         "abstract_found": ab is not None,
                         "abstract_sha256_matches": ab is not None and sha(ab) == lk["abstract_sha256"],
                         "exact_substring": ab is not None and e in ab,
                         "nfkc_differs": unicodedata.normalize("NFKC", e) != e,
                         "nfkc_substring": ab is not None and unicodedata.normalize("NFKC", e) in ab})
    ok = all(r["abstract_sha256_matches"] and r["exact_substring"] for r in rows)
    res = {"checked_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "excerpts": len(rows), "all_match": ok,
           "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
           "saved_files_sha256": {f.name: hashlib.sha256(f.read_bytes()).hexdigest()
                                  for f in sorted(folder.iterdir()) if f.is_file() and f.name != "SHA256SUMS"},
           "rows": rows}
    text = json.dumps(res, indent=1, ensure_ascii=False)
    if out_path:
        Path(out_path).write_text(text + "\n")
    print(json.dumps({k: res[k] for k in ("checked_utc", "excerpts", "all_match")}))
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
