#!/usr/bin/env python3
"""Build the full-text SOURCE CORPUS (retrieval surface #5) for a project's `sources/` tree.

This is the acquisition/extraction step for the project-scoped, page-anchored, full-text semantic
corpus. It is DISTINCT from the literature library (surface #4, lexical TF-IDF over agent relevance
summaries) — see docs/retrieval-surfaces.md. This script only EXTRACTS + segments text; chunking and
embedding are later phases.

ANTI-FABRICATION CEILING (do not soften — mirrors docs/literature-library-protocol.md):
- Extraction != verification. OCR text is noisy; every source records extraction_method + a quality
  signal (ocr_confidence / chars). A green run certifies STRUCTURE, not truth.
- The corpus is NAVIGATION, not evidence. Nothing here anchors a claim; quotes must be re-verified
  against the extracted page text (and ultimately the real source).
- Real extractor, deterministic per input. No model authors any text. No network.

Output (per-project, user-owned; text cache is GITIGNORED, large, regenerable):
  Projects/<project>/references/corpus/
    text/<bibkey>.jsonl         one JSON line per page: {bibkey, page, text, chars, method}
    corpus-extract-manifest.json  per-source extraction record + counts + ceiling banner

Design notes:
- Exact-duplicate files (same sha256) are extracted ONCE; later filenames are recorded as aliases.
- Page unit: PDF -> physical page; EPUB -> spine document; TXT/DOCX/HTML -> single logical page.
- Magic-byte sniff: a file whose bytes start with %PDF is treated as PDF regardless of extension
  (the corpus contains a PDF with a truncated, extension-less name).
- Resumable: a source whose text/<bibkey>.jsonl already exists and whose sha256 matches is skipped.

Usage:
  python3 scripts/build_source_corpus.py <project-name-or-path> [--ocr auto|off|force] [--limit N]
                                          [--only born-digital|scanned|mixed] [--reset]
Env:
  RT_ROOT=<path>   override repo root
  OCR_DPI=200      render DPI for OCR (default 200)
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import zipfile
from pathlib import Path

# --- optional deps: degrade gracefully, flagging what could not be done ---------------------------
try:
    import fitz  # PyMuPDF
    HAVE_FITZ = True
except Exception:
    HAVE_FITZ = False
try:
    import pytesseract
    from PIL import Image
    import io as _io
    HAVE_OCR = True
except Exception:
    HAVE_OCR = False
try:
    from bs4 import BeautifulSoup
    HAVE_BS4 = True
except Exception:
    HAVE_BS4 = False

INGEST_EXT = {"pdf", "epub", "txt", "docx", "html", "htm"}
# Derivative, non-scholarly analysis outputs shipped alongside sources (word-frequency / scatterplot
# exports) — not citable sources; exclude from the corpus. Confirmed by the bibliography audit.
EXCLUDE_RE = re.compile(r"(wordfrequenc|topwordfrequen|scatterplot|wordscatter)", re.IGNORECASE)
OCR_PAGE_MIN_CHARS = 100     # a PDF page below this (extracted) is a candidate for OCR
OCR_DPI = int(os.environ.get("OCR_DPI", "200"))
CEILING_BANNER = (
    "A green corpus build certifies STRUCTURE, not truth. Extraction != verification (OCR is noisy); "
    "this is a NAVIGATION layer, never evidence; quotes must be re-verified against the page text and "
    "the real source. No text here is model-authored."
)


def _root() -> Path:
    env = os.environ.get("RT_ROOT")
    if env:
        return Path(env).resolve()
    return Path(__file__).resolve().parent.parent


def _resolve_project(arg: str) -> Path:
    root = _root()
    p = Path(arg)
    if p.is_dir():
        return p.resolve()
    cand = root / "Projects" / arg
    if cand.is_dir():
        return cand.resolve()
    sys.exit(f"project not found: {arg} (looked in {root/'Projects'})")


def _sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def _slug(stem: str) -> str:
    s = re.sub(r"[^A-Za-z0-9]+", "-", stem).strip("-").lower()
    return re.sub(r"-{2,}", "-", s)[:80] or "untitled"


def _sniff_pdf(p: Path) -> bool:
    try:
        with open(p, "rb") as f:
            return f.read(5) == b"%PDF-"
    except Exception:
        return False


# --- per-format extractors: each yields (page_no, text, method, meta) ------------------------------
# meta is a dict of optional per-page QA signals (e.g. {"ocr_conf": 87.3}); {} when none apply.
def _ocr_page(page):
    """OCR one PDF page via image_to_data; return (text, mean_word_confidence 0-100 or None).
    Uses a single OCR pass (image_to_data) and reconstructs line-grouped text — capturing Tesseract's
    own word-confidence is the single best OCR-quality signal and is free from the pass we already run.
    """
    from pytesseract import Output
    pix = page.get_pixmap(dpi=OCR_DPI)
    img = Image.open(_io.BytesIO(pix.tobytes("png")))
    data = pytesseract.image_to_data(img, lang="eng", output_type=Output.DICT)
    lines, cur, cur_key, confs = [], [], None, []
    for j, word in enumerate(data["text"]):
        w = word.strip()
        conf = float(data["conf"][j])
        key = (data["block_num"][j], data["par_num"][j], data["line_num"][j])
        if cur_key is not None and key != cur_key and cur:
            lines.append(" ".join(cur)); cur = []
        cur_key = key
        if w:
            cur.append(w)
            if conf >= 0:
                confs.append(conf)
    if cur:
        lines.append(" ".join(cur))
    text = "\n".join(l for l in lines if l.strip()).strip()
    mean_conf = round(sum(confs) / len(confs), 2) if confs else None
    return text, mean_conf


def _ocr_range(args):
    """Module-level worker (picklable): open the PDF, OCR a list of 0-based page indices.
    Returns {page_index: (text, mean_conf)}. Re-opens the doc per worker to avoid pickling pages."""
    path_str, dpi, indices = args
    out = {}
    doc = fitz.open(path_str)
    for i in indices:
        try:
            out[i] = _ocr_page(doc[i])
        except Exception:
            out[i] = (None, None)
    doc.close()
    return out


def _extract_pdf(p: Path, ocr_mode: str, workers: int = 1):
    if not HAVE_FITZ:
        return None, "pymupdf-missing"
    doc = fitz.open(p)
    n = doc.page_count
    # Pass 1 (fast, main process): pymupdf text + decide which pages need OCR.
    base = []          # (text, method, meta)
    ocr_idx = []
    for i in range(n):
        txt = doc[i].get_text("text").strip()
        base.append([txt, "pymupdf", {}])
        if ocr_mode == "force" or (ocr_mode == "auto" and len(txt) < OCR_PAGE_MIN_CHARS):
            if HAVE_OCR:
                ocr_idx.append(i)
            elif len(txt) < OCR_PAGE_MIN_CHARS:
                base[i][1] = "ocr-deferred(no-tesseract)"
    # Pass 2: OCR the flagged pages (parallel across pages if workers>1).
    results = {}
    if ocr_idx:
        if workers > 1 and len(ocr_idx) > 1:
            doc.close()
            k = max(1, (len(ocr_idx) + workers - 1) // workers)
            batches = [(str(p), OCR_DPI, ocr_idx[j:j + k]) for j in range(0, len(ocr_idx), k)]
            from concurrent.futures import ProcessPoolExecutor
            with ProcessPoolExecutor(max_workers=workers) as ex:
                for part in ex.map(_ocr_range, batches):
                    results.update(part)
        else:
            for i in ocr_idx:
                try:
                    results[i] = _ocr_page(doc[i])
                except Exception:
                    results[i] = (None, None)
            doc.close()
    else:
        doc.close()
    # Merge: OCR wins only when it produced strictly more text than pymupdf.
    ocr_pages = 0
    for i in ocr_idx:
        otxt, conf = results.get(i, (None, None))
        if otxt and len(otxt) > len(base[i][0]):
            base[i] = [otxt, "tesseract-ocr", {"ocr_conf": conf}]
            ocr_pages += 1
    pages = [(i + 1, base[i][0], base[i][1], base[i][2]) for i in range(n)]
    return pages, ("ocr" if ocr_pages else "born-digital")


def _extract_epub(p: Path):
    # Read spine order directly from the zip; each content doc is one "page". No ebooklib dependency.
    pages = []
    try:
        z = zipfile.ZipFile(p)
    except Exception as e:
        return None, f"epub-open-error:{type(e).__name__}"
    html_names = [n for n in z.namelist() if n.lower().endswith((".xhtml", ".html", ".htm"))]
    html_names.sort()
    for i, name in enumerate(html_names):
        try:
            raw = z.read(name).decode("utf-8", "replace")
        except Exception:
            continue
        text = _html_to_text(raw)
        if text.strip():
            pages.append((i + 1, text, "epub-html", {}))
    z.close()
    return pages, "epub"


def _html_to_text(raw: str) -> str:
    if HAVE_BS4:
        soup = BeautifulSoup(raw, "lxml") if _has_lxml() else BeautifulSoup(raw, "html.parser")
        for t in soup(["script", "style"]):
            t.extract()
        return re.sub(r"\n{3,}", "\n\n", soup.get_text("\n")).strip()
    return re.sub(r"<[^>]+>", " ", raw)


def _has_lxml() -> bool:
    try:
        import lxml  # noqa
        return True
    except Exception:
        return False


def _extract_txt(p: Path):
    try:
        text = p.read_text(encoding="utf-8", errors="replace")
    except Exception as e:
        return None, f"txt-error:{type(e).__name__}"
    return [(1, text.strip(), "text", {})], "text"


def _extract_docx(p: Path):
    try:
        z = zipfile.ZipFile(p)
        xml = z.read("word/document.xml").decode("utf-8", "replace")
        z.close()
    except Exception as e:
        return None, f"docx-error:{type(e).__name__}"
    # strip tags but keep paragraph breaks
    xml = re.sub(r"</w:p>", "\n", xml)
    text = re.sub(r"<[^>]+>", "", xml)
    return [(1, re.sub(r"\n{3,}", "\n\n", text).strip(), "docx", {})], "docx"


def _extract_html(p: Path):
    try:
        raw = p.read_text(encoding="utf-8", errors="replace")
    except Exception as e:
        return None, f"html-error:{type(e).__name__}"
    return [(1, _html_to_text(raw), "html", {})], "html"


def _extract(p: Path, ext: str, ocr_mode: str, workers: int = 1):
    if ext == "pdf" or _sniff_pdf(p):
        return _extract_pdf(p, ocr_mode, workers)
    if ext == "epub":
        return _extract_epub(p)
    if ext in ("txt",):
        return _extract_txt(p)
    if ext == "docx":
        return _extract_docx(p)
    if ext in ("html", "htm"):
        return _extract_html(p)
    return None, f"unsupported:{ext}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("project")
    ap.add_argument("--ocr", choices=["auto", "off", "force"], default="auto")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--only", choices=["born-digital", "scanned", "mixed"], default="")
    ap.add_argument("--reset", action="store_true")
    ap.add_argument("--workers", type=int, default=1, help="parallel OCR workers (page-level)")
    args = ap.parse_args()

    proj = _resolve_project(args.project)
    srcdir = proj / "sources"
    if not srcdir.is_dir():
        sys.exit(f"no sources/ under {proj}")
    corpus = proj / "references" / "corpus"
    textdir = corpus / "text"
    textdir.mkdir(parents=True, exist_ok=True)

    # Oversized sources are stored as parts under sources/.chunks/ because GitHub
    # rejects any file over 100 MB. Reassemble anything missing before enumerating,
    # so a fresh clone builds the same corpus as the machine that chunked them.
    from source_chunks import ensure_sources, is_chunk_path
    ensure_sources(srcdir, verbose=True)

    # optional triage hints from Phase 0 manifest (born-digital vs scanned) for --only filtering
    verdict_by_rel = {}
    manifest0 = corpus / "sources-manifest.jsonl"
    if manifest0.exists():
        for line in manifest0.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line:
                r = json.loads(line)
                verdict_by_rel[r["rel"]] = r.get("extract_verdict", "")

    # rglob("*") matches dotted directories, so .chunks/ must be filtered explicitly —
    # otherwise 40 MB fragments are handed to the extractor as if they were documents.
    files = sorted(
        p for p in srcdir.rglob("*")
        if p.is_file() and p.name != ".DS_Store" and not is_chunk_path(p, srcdir)
    )
    records = []
    seen_hash = {}
    processed = 0
    for p in files:
        rel = str(p.relative_to(srcdir))
        ext = p.suffix.lower().lstrip(".")
        is_pdfish = ext == "pdf" or _sniff_pdf(p)
        if ext not in INGEST_EXT and not is_pdfish:
            continue
        if EXCLUDE_RE.search(p.name):
            continue
        if args.only:
            v = verdict_by_rel.get(rel, "")
            want = {"born-digital": "born-digital", "mixed": "mixed", "scanned": "scanned"}[args.only]
            if want not in v:
                continue
        digest = _sha256(p)
        if digest in seen_hash:
            seen_hash[digest]["aliases"].append(rel)
            continue

        bibkey = _slug(p.stem)
        # avoid slug collisions across distinct files
        n, base = 1, bibkey
        while any(r["bibkey"] == bibkey for r in records):
            n += 1
            bibkey = f"{base}-{n}"
        outp = textdir / f"{bibkey}.jsonl"

        rec = {"bibkey": bibkey, "rel": rel, "ext": ext if is_pdfish is False else "pdf",
               "sha256": digest, "aliases": []}
        seen_hash[digest] = rec

        ocr_mode = "off" if args.ocr == "off" else args.ocr
        if outp.exists() and not args.reset:
            # split on "\n" ONLY (not str.splitlines(): OCR/PDF text can contain literal  //\x85)
            existing = outp.read_text(encoding="utf-8").split("\n")
            if existing:
                first = json.loads(existing[0])
                if first.get("sha256") == digest:
                    cached_pages = [json.loads(l) for l in existing if l.strip()]
                    cached_chars = sum(len(pg.get("text", "")) for pg in cached_pages)
                    # A cached page is an OCR CANDIDATE if it was pymupdf-extracted (not yet OCR'd) and
                    # fell below the per-page threshold. Re-extract when OCR is enabled and any remain —
                    # this catches MIXED docs (total chars > 500 but individual scanned pages blank).
                    ocr_candidates = sum(1 for pg in cached_pages
                                         if pg.get("method") == "pymupdf"
                                         and len(pg.get("text", "")) < OCR_PAGE_MIN_CHARS)
                    if not (ocr_candidates and ocr_mode != "off"):
                        # Reconstruct the same provenance fields the fresh-extract ("ok") path writes,
                        # from the cached per-page records — a cache hit must not lose extraction_method/
                        # page_methods/OCR-confidence provenance (flag-never-rewrite applies to metadata too).
                        # Mirror _extract()'s exact doc-level method semantics (do not guess from page
                        # methods alone: e.g. EPUB pages are "epub-html" but the doc method is "epub").
                        page_methods = sorted({pg.get("method", "") for pg in cached_pages})
                        if rec["ext"] == "pdf":
                            doc_method = "ocr" if any(pg.get("method") == "tesseract-ocr" for pg in cached_pages) else "born-digital"
                        else:
                            doc_method = {"epub": "epub", "txt": "text", "docx": "docx",
                                         "html": "html", "htm": "html"}.get(rec["ext"], rec["ext"])
                        ocr_confs = [pg["ocr_conf"] for pg in cached_pages if pg.get("ocr_conf") is not None]
                        rec.update(status="cached", extraction_method=doc_method, page_methods=page_methods,
                                   pages=len(cached_pages), chars=cached_chars,
                                   avg_chars_per_page=round(cached_chars / max(len(cached_pages), 1), 1))
                        if ocr_confs:
                            rec["ocr_pages"] = len(ocr_confs)
                            rec["mean_ocr_conf"] = round(sum(ocr_confs) / len(ocr_confs), 2)
                            rec["min_ocr_conf"] = round(min(ocr_confs), 2)
                        records.append(rec)
                        continue
        try:
            pages, method = _extract(p, "pdf" if is_pdfish else ext, ocr_mode, args.workers)
        except Exception as e:
            # A single unreadable file must not abort a whole-corpus run. A zero-byte
            # "Lewis - Shackle.pdf" raised pymupdf.EmptyFileError straight through the
            # extractor and killed a 740-source pass at file 434. Record it and continue;
            # the manifest is where a broken source gets reported, not the traceback.
            pages, method = None, f"{type(e).__name__}: {e}"[:200]
        if pages is None:
            rec.update(status="error", detail=method, pages=0, chars=0)
            records.append(rec)
            print(f"  ERR  {rel}: {method}")
            continue

        lines = []
        total_chars = 0
        methods = set()
        ocr_confs = []
        for pageno, text, m, meta in pages:
            total_chars += len(text)
            methods.add(m)
            rec_pg = {"bibkey": bibkey, "page": pageno, "text": text,
                      "chars": len(text), "method": m, "sha256": digest}
            if meta.get("ocr_conf") is not None:
                rec_pg["ocr_conf"] = meta["ocr_conf"]
                ocr_confs.append(meta["ocr_conf"])
            lines.append(json.dumps(rec_pg, ensure_ascii=False))
        outp.write_text("\n".join(lines), encoding="utf-8")
        rec.update(status="ok", extraction_method=method, page_methods=sorted(methods),
                   pages=len(pages), chars=total_chars,
                   avg_chars_per_page=round(total_chars / max(len(pages), 1), 1))
        if ocr_confs:
            rec["ocr_pages"] = len(ocr_confs)
            rec["mean_ocr_conf"] = round(sum(ocr_confs) / len(ocr_confs), 2)
            rec["min_ocr_conf"] = round(min(ocr_confs), 2)
        records.append(rec)
        processed += 1
        flag = "" if total_chars > 500 else "  <-- THIN (verify)"
        print(f"  ok   {bibkey}  pages={len(pages):>4} chars={total_chars:>8} {method}{flag}")
        if args.limit and processed >= args.limit:
            print(f"-- limit {args.limit} reached --")
            break

    # write extraction manifest
    ok = [r for r in records if r.get("status") == "ok"]
    cached = [r for r in records if r.get("status") == "cached"]
    err = [r for r in records if r.get("status") == "error"]
    thin = [r for r in ok if r.get("chars", 0) <= 500]
    manifest = {
        "artifact_type": "source-corpus-extract",
        "schema_version": "0.1",
        "project": proj.name,
        "ceiling_banner": CEILING_BANNER,
        "counts": {"sources_ok": len(ok), "cached": len(cached), "errors": len(err),
                   "thin_flagged": len(thin), "total_records": len(records),
                   "exact_dup_aliases": sum(len(r["aliases"]) for r in records)},
        "tools": {"pymupdf": HAVE_FITZ, "tesseract_ocr": HAVE_OCR, "bs4": HAVE_BS4},
        "records": sorted(records, key=lambda r: r["bibkey"]),
    }
    (corpus / "corpus-extract-manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nsources_ok={len(ok)} cached={len(cached)} errors={len(err)} thin={len(thin)} "
          f"dup_aliases={manifest['counts']['exact_dup_aliases']}")
    print(f"manifest -> {corpus/'corpus-extract-manifest.json'}")
    if err:
        print("errors:")
        for r in err:
            print(f"   {r['rel']}: {r.get('detail')}")


if __name__ == "__main__":
    main()
