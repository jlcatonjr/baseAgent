#!/usr/bin/env python3
"""Chunk + embed the extracted SOURCE CORPUS (retrieval surface #5) with a LOCAL, OFFLINE embedder.

Phase 3 of the source-corpus pipeline (after build_source_corpus.py extraction). Produces a page-
anchored, semantically searchable index. The embedder is a REAL neural model (fastembed / ONNX,
`BAAI/bge-small-en-v1.5` by default) run locally — vectors are NEVER model-authored/hallucinated, and
after the one-time model pull the pipeline is offline and deterministic per input.

ANTI-FABRICATION CEILING (do not soften):
- Retrieval over this index is NAVIGATION, not evidence. A chunk is a pointer to open + verify against
  the page text and the real source; it never anchors a claim or a citation.
- Extraction != verification (some chunks are OCR text). "Absence of a chunk != absence of a source."
- A green build certifies STRUCTURE, not truth. Ships UNVERIFIED.

Commit/ignore split (mirrors the literature library — commit compact manifests, gitignore bulky rows):
  COMMITTED (durable, low-churn):
    references/corpus/corpus-vector-manifest.json   embedder id/dim, chunking params, counts, chunks_sha256
  GITIGNORED (bulky/high-churn, regenerable):
    references/corpus/chunks.jsonl          {chunk_id, bibkey, page_start, page_end, char_start,
                                             char_end, n_words, text_sha256, quality?, quality_band?}
    references/corpus/chunk-texts.jsonl     {chunk_id, text}    (source body text)
    references/corpus/vectors/vectors.npy   float32 [n_chunks, dim], L2-normalized
    references/corpus/vectors/vector-ids.json   chunk_id order aligned to rows

Usage:
  python3 scripts/embed_source_corpus.py <project> [--model BAAI/bge-small-en-v1.5]
                                         [--words 200 --overlap 30 --batch 128]
Env: RT_ROOT=<path>
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_source_corpus import _resolve_project  # noqa: E402

CEILING_BANNER = (
    "A green vector build certifies STRUCTURE, not truth. Semantic retrieval here is NAVIGATION, not "
    "evidence; a chunk never anchors a claim or citation and must be re-verified against the page text "
    "and the real source. Vectors are computed by a real local embedder, never model-authored. "
    "Extraction != verification (some chunks are OCR). Absence of a chunk != absence of a source."
)


def _sha(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def _pages_for(source_path: Path):
    pages = []
    # split on "\n" ONLY — never str.splitlines(), which also breaks on  / /\x85 that can
    # appear literally inside OCR/PDF text values (written under ensure_ascii=False), shredding records.
    for line in source_path.read_text(encoding="utf-8").split("\n"):
        line = line.strip()
        if line:
            r = json.loads(line)
            pages.append((r["page"], r.get("text", "")))
    return pages


def _chunk_source(bibkey: str, pages, words_per: int, overlap: int):
    """Concatenate pages with an offset->page map; window by words; map each chunk back to page span."""
    parts, offmap, cursor = [], [], 0   # offmap: list of (start_char, end_char, page)
    for page, text in pages:
        if not text:
            continue
        parts.append(text)
        offmap.append((cursor, cursor + len(text), page))
        cursor += len(text) + 1          # +1 for the join space
    full = " ".join(parts)
    if not full.strip():
        return []

    def page_at(ch):
        for a, b, pg in offmap:
            if a <= ch < b:
                return pg
        return offmap[-1][2] if offmap else 1

    # word tokenization with char offsets
    words, starts = [], []
    i, n = 0, len(full)
    while i < n:
        while i < n and full[i].isspace():
            i += 1
        if i >= n:
            break
        s = i
        while i < n and not full[i].isspace():
            i += 1
        words.append(full[s:i])
        starts.append(s)

    chunks = []
    step = max(1, words_per - overlap)
    idx = 0
    while idx < len(words):
        w = words[idx: idx + words_per]
        if not w:
            break
        cs = starts[idx]
        ce = starts[idx + len(w) - 1] + len(w[-1])
        text = full[cs:ce]
        chunks.append({
            "chunk_id": f"{bibkey}::{idx:05d}",
            "bibkey": bibkey,
            "page_start": page_at(cs),
            "page_end": page_at(max(cs, ce - 1)),
            "char_start": cs,
            "char_end": ce,
            "n_words": len(w),
            "text": text,
            "text_sha256": _sha(text),
        })
        if idx + words_per >= len(words):
            break
        idx += step
    return chunks


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("project")
    ap.add_argument("--model", default="BAAI/bge-small-en-v1.5")
    ap.add_argument("--words", type=int, default=200)
    ap.add_argument("--overlap", type=int, default=30)
    ap.add_argument("--batch", type=int, default=128)
    ap.add_argument("--min-chars", type=int, default=40, help="drop chunks shorter than this")
    args = ap.parse_args()

    proj = _resolve_project(args.project)
    corpus = proj / "references" / "corpus"
    textdir = corpus / "text"
    if not textdir.is_dir():
        sys.exit(f"no extracted text at {textdir}; run build_source_corpus.py first")
    vecdir = corpus / "vectors"
    vecdir.mkdir(parents=True, exist_ok=True)

    # 1) chunk
    all_chunks = []
    sources = sorted(textdir.glob("*.jsonl"))
    for sp in sources:
        bibkey = sp.stem
        chunks = _chunk_source(bibkey, _pages_for(sp), args.words, args.overlap)
        chunks = [c for c in chunks if len(c["text"]) >= args.min_chars]
        all_chunks.extend(chunks)
    if not all_chunks:
        sys.exit("no chunks produced")
    print(f"chunked {len(sources)} sources -> {len(all_chunks)} chunks")

    # attach QA-Tier-1 quality band to each chunk (worst page it covers) if quality.jsonl exists.
    qpath = corpus / "quality.jsonl"
    if qpath.exists():
        qmap = {}
        for line in qpath.read_text(encoding="utf-8").split("\n"):
            line = line.strip()
            if line:
                q = json.loads(line)
                qmap[(q["bibkey"], q["page"])] = (q["quality"], q["band"])
        order = {"CLEAN": 2, "SUSPECT": 1, "GARBAGE": 0}
        for c in all_chunks:
            pages = [qmap.get((c["bibkey"], p)) for p in range(c["page_start"], c["page_end"] + 1)]
            pages = [x for x in pages if x]
            if pages:
                worst = min(pages, key=lambda x: order[x[1]])
                c["quality"] = worst[0]
                c["quality_band"] = worst[1]
        print(f"attached quality bands from quality.jsonl to {sum(1 for c in all_chunks if 'quality_band' in c)} chunks")

    # 2) embed (lazy import so chunking works without the model present)
    import numpy as np
    from fastembed import TextEmbedding
    model = TextEmbedding(model_name=args.model)
    texts = [c["text"] for c in all_chunks]
    vecs = []
    for i in range(0, len(texts), args.batch):
        batch = texts[i:i + args.batch]
        vecs.extend(model.embed(batch))
        print(f"  embedded {min(i+args.batch, len(texts))}/{len(texts)}", end="\r")
    arr = np.asarray(vecs, dtype="float32")
    norms = np.linalg.norm(arr, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    arr = arr / norms
    print(f"\nembedded matrix {arr.shape}")

    # 3) write committed metadata (no body text) + gitignored texts + vectors
    with (corpus / "chunks.jsonl").open("w", encoding="utf-8") as f:
        for c in all_chunks:
            meta = {k: c[k] for k in ("chunk_id", "bibkey", "page_start", "page_end",
                                      "char_start", "char_end", "n_words", "text_sha256")}
            if "quality_band" in c:
                meta["quality"] = c["quality"]
                meta["quality_band"] = c["quality_band"]
            f.write(json.dumps(meta, ensure_ascii=False) + "\n")
    with (corpus / "chunk-texts.jsonl").open("w", encoding="utf-8") as f:
        for c in all_chunks:
            f.write(json.dumps({"chunk_id": c["chunk_id"], "text": c["text"]}, ensure_ascii=False) + "\n")
    np.save(vecdir / "vectors.npy", arr)
    (vecdir / "vector-ids.json").write_text(
        json.dumps([c["chunk_id"] for c in all_chunks]), encoding="utf-8")

    dim = int(arr.shape[1])
    manifest = {
        "artifact_type": "source-corpus-vectors",
        "schema_version": "0.1",
        "project": proj.name,
        "embedder": {"library": "fastembed", "model_id": args.model, "dim": dim,
                     "normalized": True, "method": "dense-neural-local-offline"},
        "chunking": {"words_per_chunk": args.words, "overlap_words": args.overlap,
                     "min_chars": args.min_chars},
        "counts": {"sources": len(sources), "chunks": len(all_chunks)},
        "ceiling_banner": CEILING_BANNER,
        "chunks_sha256": _sha((corpus / "chunks.jsonl").read_text(encoding="utf-8")),
    }
    (corpus / "corpus-vector-manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"committed: chunks.jsonl ({len(all_chunks)}) + corpus-vector-manifest.json")
    print(f"gitignored: chunk-texts.jsonl + vectors/vectors.npy {arr.shape} + vector-ids.json")


if __name__ == "__main__":
    main()
