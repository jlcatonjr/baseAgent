#!/usr/bin/env python3
"""Post-extraction TEXT-QUALITY assessment for the source corpus (retrieval surface #5) — QA Tier 1.

Scores every extracted page for likely accuracy and bands it CLEAN / SUSPECT / GARBAGE, so that
OCR (and any) extraction defects are visible BEFORE a chunk is quoted. Combines:
  - Tesseract per-page confidence (captured at OCR time by build_source_corpus.py), when present.
  - Dictionary-hit-rate against /usr/share/dict/words PLUS a project term-whitelist auto-built from the
    CLEAN born-digital text (so proper nouns / technical terms like "Hayek", "connectionism" are known).
  - Garbage heuristics: single-char-token ratio, mean token length, non-ASCII ratio, vowel-less-word
    ratio, long repeated-character runs.

BINDING PRINCIPLE — FLAG, NEVER REWRITE. This script does not modify the extracted text. Auto-correcting
OCR would edit the source of record (a fabrication vector). It only writes a parallel quality layer;
retrieval treats low-quality chunks as lower-confidence navigation and routes them to human review.

Output (committed; small, no body text):
  references/corpus/quality.jsonl          one row/page: {bibkey, page, method, chars, ocr_conf?,
                                            dict_hit, single_char, vowelless, nonascii, quality, band}
  references/corpus/quality-manifest.json   per-source aggregates + corpus band counts + calibration

Usage: python3 scripts/assess_extraction_quality.py <project> [--dict /usr/share/dict/words]
                                                    [--clean 0.75 --suspect 0.5 --whitelist-min 5]
Env: RT_ROOT
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_source_corpus import _resolve_project  # noqa: E402

WORD = re.compile(r"[A-Za-z][A-Za-z'\-]*")
VOWEL = re.compile(r"[aeiouyAEIOUY]")
RUN = re.compile(r"(.)\1{3,}")   # 4+ identical chars in a row (OCR noise, e.g. "lllll")

# Known clean-format twins (cross-format ground truth) for calibration; verify vs the OCR'd sibling.
CLEAN_TWINS = [
    ("ashby-principles-of-the-self-organizing-system", "ashby-principles-of-the-self-organizing-system"),
]


def _pages(path: Path):
    for line in path.read_text(encoding="utf-8").split("\n"):
        line = line.strip()
        if line:
            try:
                yield json.loads(line)
            except Exception:
                pass


def _tokens(text: str):
    return [w for w in WORD.findall(text)]


def _score_page(text, known, ocr_conf):
    toks = _tokens(text)
    if not toks:
        return dict(dict_hit=0.0, single_char=0.0, vowelless=0.0, nonascii=0.0,
                    mean_len=0.0, quality=0.0, tokens=0)
    low = [t.lower() for t in toks]
    hit = sum(1 for t in low if t in known) / len(low)
    single = sum(1 for t in toks if len(t) == 1) / len(toks)
    vowelless = sum(1 for t in toks if len(t) >= 4 and not VOWEL.search(t)) / len(toks)
    nonascii = sum(1 for c in text if ord(c) > 127) / max(len(text), 1)
    mean_len = sum(len(t) for t in toks) / len(toks)
    runs = len(RUN.findall(text)) / max(len(toks), 1)
    # composite: reward dict-hit + OCR confidence; penalize garbage signals. Clamp to [0,1].
    q = (0.55 * hit
         + 0.25 * (ocr_conf / 100.0 if ocr_conf is not None else hit)
         + 0.20 * max(0.0, 1.0 - (2.0 * single + 3.0 * vowelless + 5.0 * runs + max(0, 4 - mean_len) / 4)))
    return dict(dict_hit=round(hit, 3), single_char=round(single, 3), vowelless=round(vowelless, 3),
                nonascii=round(nonascii, 4), mean_len=round(mean_len, 2),
                quality=round(max(0.0, min(1.0, q)), 3), tokens=len(toks))


def _char_sim(a: str, b: str) -> float:
    """Cheap order-insensitive char-profile cosine — a rough OCR-vs-clean agreement signal (0-1)."""
    from collections import Counter
    ca, cb = Counter(a.lower()), Counter(b.lower())
    keys = set(ca) | set(cb)
    dot = sum(ca[k] * cb[k] for k in keys)
    na = sum(v * v for v in ca.values()) ** 0.5
    nb = sum(v * v for v in cb.values()) ** 0.5
    return round(dot / (na * nb), 3) if na and nb else 0.0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("project")
    ap.add_argument("--dict", default="/usr/share/dict/words")
    ap.add_argument("--clean", type=float, default=0.75)
    ap.add_argument("--suspect", type=float, default=0.5)
    ap.add_argument("--whitelist-min", type=int, default=5)
    args = ap.parse_args()

    proj = _resolve_project(args.project)
    corpus = proj / "references" / "corpus"
    textdir = corpus / "text"
    if not textdir.is_dir():
        sys.exit(f"no extracted text at {textdir}")

    dictwords = set()
    dp = Path(args.dict)
    if dp.exists():
        dictwords = {w.strip().lower() for w in dp.read_text(encoding="utf-8", errors="ignore").splitlines() if w.strip()}

    files = sorted(textdir.glob("*.jsonl"))

    # 1) auto term-whitelist from CLEAN born-digital pages (pymupdf/text/epub only, no OCR)
    freq = {}
    for f in files:
        for pg in _pages(f):
            if pg.get("method") in ("pymupdf", "text", "epub-html", "html", "docx"):
                for t in _tokens(pg.get("text", "")):
                    tl = t.lower()
                    freq[tl] = freq.get(tl, 0) + 1
    whitelist = {t for t, c in freq.items() if c >= args.whitelist_min}
    known = dictwords | whitelist

    # 2) score every page
    rows = []
    per_source = {}
    for f in files:
        bibkey = f.stem
        agg = {"pages": 0, "band": {"CLEAN": 0, "SUSPECT": 0, "GARBAGE": 0}, "q_sum": 0.0,
               "ocr_pages": 0, "conf_sum": 0.0}
        for pg in _pages(f):
            text = pg.get("text", "")
            conf = pg.get("ocr_conf")
            s = _score_page(text, known, conf)
            band = "CLEAN" if s["quality"] >= args.clean else ("SUSPECT" if s["quality"] >= args.suspect else "GARBAGE")
            row = {"bibkey": bibkey, "page": pg.get("page"), "method": pg.get("method"),
                   "chars": pg.get("chars", len(text)), "quality": s["quality"], "band": band,
                   "dict_hit": s["dict_hit"], "single_char": s["single_char"],
                   "vowelless": s["vowelless"], "nonascii": s["nonascii"]}
            if conf is not None:
                row["ocr_conf"] = conf
                agg["ocr_pages"] += 1
                agg["conf_sum"] += conf
            rows.append(row)
            agg["pages"] += 1
            agg["band"][band] += 1
            agg["q_sum"] += s["quality"]
        if agg["pages"]:
            per_source[bibkey] = {
                "pages": agg["pages"], "mean_quality": round(agg["q_sum"] / agg["pages"], 3),
                "bands": agg["band"],
                "mean_ocr_conf": round(agg["conf_sum"] / agg["ocr_pages"], 2) if agg["ocr_pages"] else None,
            }

    (corpus / "quality.jsonl").write_text(
        "\n".join(json.dumps(r, ensure_ascii=False) for r in rows), encoding="utf-8")

    # 3) clean-twin calibration (if both siblings present in text/)
    calib = []
    text_keys = {f.stem for f in files}
    for ocr_key, clean_key in CLEAN_TWINS:
        if ocr_key in text_keys:
            calib.append({"pair": ocr_key, "note": "add clean-format sibling key to compare"})

    band_tot = {"CLEAN": 0, "SUSPECT": 0, "GARBAGE": 0}
    for r in rows:
        band_tot[r["band"]] += 1
    manifest = {
        "artifact_type": "source-corpus-quality",
        "schema_version": "0.1",
        "project": proj.name,
        "principle": "FLAG, never rewrite. Quality is a navigation signal; the extracted text is unchanged.",
        "thresholds": {"clean": args.clean, "suspect": args.suspect, "whitelist_min": args.whitelist_min},
        "whitelist_terms": len(whitelist),
        "counts": {"pages_scored": len(rows), "sources": len(per_source), "bands": band_tot},
        "worst_sources": sorted(
            ({"bibkey": k, **v} for k, v in per_source.items()),
            key=lambda x: x["mean_quality"])[:15],
        "calibration": calib,
    }
    (corpus / "quality-manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")

    print(f"scored {len(rows)} pages across {len(per_source)} sources; whitelist={len(whitelist)} terms")
    print(f"bands: {band_tot}")
    print("lowest-quality sources:")
    for w in manifest["worst_sources"][:8]:
        print(f"  q={w['mean_quality']:.3f}  {w['bands']}  {w['bibkey'][:52]}")
    print(f"-> quality.jsonl + quality-manifest.json")


if __name__ == "__main__":
    main()
