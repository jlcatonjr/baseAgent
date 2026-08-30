#!/usr/bin/env python3
"""QA Tier 2 — calibrate extraction quality against clean-format TWINS (ground truth).

For each (extracted_key, clean_key) pair, compare the extracted text (OCR/pymupdf) to a clean-format
sibling (EPUB/txt of the same work) and report a character-error-rate (CER) proxy + token agreement,
then check whether the Tier 1 `quality` score tracks the measured fidelity. DIAGNOSTIC ONLY — never
rewrites extracted text; the twins are different editions so CER is an UPPER BOUND on extraction error
(it includes edition/typesetting drift), not a pure OCR-error rate. 3 pairs = a spot-check, not a
statistical calibration.

Method (per the plan's revisions):
- Whole-doc, not page-aligned (EPUB spine "pages" != PDF pages).
- Token-level Jaccard + q-gram (char-trigram) cosine over the FULL normalized docs (cheap, O(n)).
- Exact normalized Levenshtein CER on a length-capped ALIGNED WINDOW (default 8000 chars) anchored at the
  best-matching offset, so it is O(cap^2) not O(n*m). Report the window used.

Usage: python3 scripts/calibrate_quality.py <project> [--cap 8000]
Env: RT_ROOT
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_source_corpus import _resolve_project  # noqa: E402

# (extracted_key, clean_key, label). Extracted = the OCR/pymupdf member; clean = EPUB/txt ground truth.
PAIRS = [
    ("hayek-the-sensory-order-2", "hayek-the-sensory-order", "Sensory Order (mixed-OCR PDF vs EPUB) [GOLD]"),
    ("ashby-principles-of-the-self-organizing-system-2", "ashby-principles-of-the-self-organizing-system", "Ashby (pymupdf PDF vs txt)"),
    ("crane-the-neuristor", "crane-the-neuristor-2", "Crane Neuristor (pymupdf PDF vs txt)"),
]

WS = re.compile(r"\s+")
NONWORD = re.compile(r"[^a-z0-9 ]+")
WORD = re.compile(r"[a-z0-9]+")


def _load_text(corpus: Path, key: str):
    p = corpus / "text" / f"{key}.jsonl"
    if not p.exists():
        return None, None
    parts, ocr_pages, tot_pages = [], 0, 0
    for line in p.read_text(encoding="utf-8").split("\n"):
        line = line.strip()
        if not line:
            continue
        r = json.loads(line)
        parts.append(r.get("text", ""))
        tot_pages += 1
        if r.get("method") == "tesseract-ocr":
            ocr_pages += 1
    return " ".join(parts), {"pages": tot_pages, "ocr_pages": ocr_pages}


def _norm(s: str) -> str:
    s = s.lower().replace("­", "").replace("-\n", "").replace("\n", " ")
    s = NONWORD.sub(" ", s)
    return WS.sub(" ", s).strip()


def _jaccard(a_tokens, b_tokens):
    A, B = set(a_tokens), set(b_tokens)
    return len(A & B) / len(A | B) if (A or B) else 0.0


def _qgram_cos(a: str, b: str, q=3):
    from collections import Counter
    ca = Counter(a[i:i+q] for i in range(len(a)-q+1))
    cb = Counter(b[i:i+q] for i in range(len(b)-q+1))
    keys = set(ca) | set(cb)
    dot = sum(ca[k]*cb[k] for k in keys)
    na = sum(v*v for v in ca.values())**0.5
    nb = sum(v*v for v in cb.values())**0.5
    return dot/(na*nb) if na and nb else 0.0


def _levenshtein(a: str, b: str) -> int:
    if a == b:
        return 0
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j-1] + 1, prev[j-1] + (ca != cb)))
        prev = cur
    return prev[-1]


def _windowed_cer(ext: str, clean: str, cap: int):
    """Anchor on a distinctive 40-char seed from clean found in ext, then Levenshtein on a cap-length window."""
    if len(clean) < 200 or len(ext) < 200:
        return None, 0
    seed = clean[len(clean)//3: len(clean)//3 + 40]
    off = ext.find(seed)
    if off < 0:
        # try a few seeds
        for frac in (0.2, 0.5, 0.6):
            seed = clean[int(len(clean)*frac): int(len(clean)*frac)+40]
            off = ext.find(seed)
            if off >= 0:
                break
    if off < 0:
        return None, 0   # no alignment anchor found (heavy divergence)
    cstart = clean.find(seed)
    ew = ext[off: off+cap]
    cw = clean[cstart: cstart+cap]
    dist = _levenshtein(ew, cw)
    return round(dist / max(len(cw), 1), 4), min(cap, len(cw))


def _mean_quality(corpus: Path, key: str):
    qp = corpus / "quality.jsonl"
    if not qp.exists():
        return None
    qs = [json.loads(l)["quality"] for l in qp.read_text(encoding="utf-8").split("\n")
          if l.strip() and json.loads(l)["bibkey"] == key]
    return round(sum(qs)/len(qs), 3) if qs else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("project")
    ap.add_argument("--cap", type=int, default=8000)
    args = ap.parse_args()
    proj = _resolve_project(args.project)
    corpus = proj / "references" / "corpus"

    results = []
    print(f"QA Tier 2 calibration — {proj.name}  (cap={args.cap} chars; CER = upper bound incl. edition drift)\n")
    for ext_key, clean_key, label in PAIRS:
        ext, exmeta = _load_text(corpus, ext_key)
        clean, _ = _load_text(corpus, clean_key)
        if ext is None or clean is None:
            print(f"  SKIP  {label}: missing ({ext_key if ext is None else clean_key})")
            continue
        ne, nc = _norm(ext), _norm(clean)
        jac = _jaccard(WORD.findall(ne), WORD.findall(nc))
        qcos = _qgram_cos(ne, nc)
        cer, win = _windowed_cer(ne, nc, args.cap)
        mq = _mean_quality(corpus, ext_key)
        row = {"pair": label, "ext_key": ext_key, "clean_key": clean_key,
               "ext_pages": exmeta["pages"], "ext_ocr_pages": exmeta["ocr_pages"],
               "token_jaccard": round(jac, 3), "qgram_cosine": round(qcos, 3),
               "windowed_cer": cer, "cer_window_chars": win, "tier1_mean_quality": mq}
        results.append(row)
        cer_s = f"{cer}" if cer is not None else "n/a(no anchor)"
        print(f"  {label}")
        print(f"     ext={ext_key} pages={exmeta['pages']} ocr_pages={exmeta['ocr_pages']}")
        print(f"     token_jaccard={jac:.3f}  qgram_cosine={qcos:.3f}  windowed_CER={cer_s}  "
              f"Tier1_quality={mq}\n")

    # persist into quality-manifest.json calibration field (diagnostic; text untouched)
    qm = corpus / "quality-manifest.json"
    if qm.exists():
        man = json.loads(qm.read_text(encoding="utf-8"))
        man["calibration"] = {"method": "clean-twin CER upper-bound; whole-doc jaccard/qgram + "
                              "windowed Levenshtein", "cap_chars": args.cap, "pairs": results,
                              "caveat": "3 pairs; twins are different editions; CER includes edition drift; "
                                        "diagnostic only; text never rewritten."}
        qm.write_text(json.dumps(man, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"-> recorded calibration in {qm.name}")


if __name__ == "__main__":
    main()
