#!/usr/bin/env python3
"""Query the full-text SOURCE CORPUS (retrieval surface #5) — NAVIGATION ONLY.

Semantic (dense) top-k over the local embedded corpus, with page anchors, plus an optional hybrid
lexical fusion (reciprocal-rank fusion with a stdlib TF-IDF pass over chunk texts). Results are
CANDIDATES for a human/agent to open and verify — never evidence, never a citation anchor.
"absence of a candidate != absence of a source." Extraction != verification (some chunks are OCR).

Usage:
  python3 scripts/query_source_corpus.py <project> "<query text>" [-k 8] [--hybrid] [--json]
Env: RT_ROOT=<path>
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_source_corpus import _resolve_project  # noqa: E402

CEILING = ("NAVIGATION ONLY — candidates to OPEN and VERIFY against the page text and the real source. "
           "Not evidence, never a citation anchor. Some chunks are OCR (extraction != verification). "
           "Absence of a candidate != absence of a source.")
_WORD = re.compile(r"[A-Za-z][A-Za-z0-9\-]+")


def _load(corpus: Path):
    meta = {}
    for line in (corpus / "chunks.jsonl").read_text(encoding="utf-8").split("\n"):
        line = line.strip()
        if line:
            m = json.loads(line)
            meta[m["chunk_id"]] = m
    texts = {}
    tp = corpus / "chunk-texts.jsonl"
    if tp.exists():
        for line in tp.read_text(encoding="utf-8").split("\n"):
            line = line.strip()
            if line:
                r = json.loads(line)
                texts[r["chunk_id"]] = r["text"]
    return meta, texts


def _dense(corpus: Path, query: str, model_id: str):
    import numpy as np
    from fastembed import TextEmbedding
    ids = json.loads((corpus / "vectors" / "vector-ids.json").read_text())
    arr = np.load(corpus / "vectors" / "vectors.npy")
    m = TextEmbedding(model_name=model_id)
    q = np.asarray(list(m.embed([query]))[0], dtype="float32")
    q = q / (np.linalg.norm(q) or 1.0)
    scores = arr @ q
    order = scores.argsort()[::-1]
    return [(ids[i], float(scores[i])) for i in order]


def _lexical(texts: dict, query: str):
    docs = {cid: _WORD.findall(t.lower()) for cid, t in texts.items()}
    n = len(docs) or 1
    df = {}
    for toks in docs.values():
        for t in set(toks):
            df[t] = df.get(t, 0) + 1
    idf = {t: math.log((1 + n) / (1 + d)) + 1.0 for t, d in df.items()}
    q = _WORD.findall(query.lower())
    scored = []
    for cid, toks in docs.items():
        if not toks:
            continue
        tf = {}
        for t in toks:
            tf[t] = tf.get(t, 0) + 1
        s = sum((tf.get(t, 0) / len(toks)) * idf.get(t, 0.0) for t in set(q))
        if s > 0:
            scored.append((cid, s))
    scored.sort(key=lambda x: -x[1])
    return scored


def _rrf(rank_lists, k=60):
    fused = {}
    for rl in rank_lists:
        for rank, (cid, _score) in enumerate(rl):
            fused[cid] = fused.get(cid, 0.0) + 1.0 / (k + rank + 1)
    return sorted(fused.items(), key=lambda x: -x[1])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("project")
    ap.add_argument("query")
    ap.add_argument("-k", type=int, default=8)
    ap.add_argument("--hybrid", action="store_true")
    ap.add_argument("--min-quality", type=float, default=0.0,
                    help="drop candidate chunks whose QA quality is below this (0-1); SUSPECT/GARBAGE flagged")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    proj = _resolve_project(args.project)

    # Every hit is an instruction to open a source page, so the file has to exist.
    # Oversized sources live as parts under sources/.chunks/; reassemble any that are
    # missing. Present files cost one stat, so this is safe on every query.
    srcdir = proj / "sources"
    if srcdir.is_dir():
        from source_chunks import ensure_sources
        ensure_sources(srcdir, verbose=True)

    corpus = proj / "references" / "corpus"
    vm = corpus / "corpus-vector-manifest.json"
    if not vm.exists():
        sys.exit(f"no vector index at {vm}; run embed_source_corpus.py first")
    model_id = json.loads(vm.read_text())["embedder"]["model_id"]
    meta, texts = _load(corpus)

    dense = _dense(corpus, args.query, model_id)
    if args.hybrid and texts:
        lex = _lexical(texts, args.query)
        ranked = _rrf([dense[:200], lex[:200]])
        mode = "hybrid(dense+lexical RRF)"
    else:
        ranked = dense
        mode = "dense"

    results = []
    for cid, score in ranked:
        m = meta.get(cid, {})
        q = m.get("quality")
        if q is not None and q < args.min_quality:
            continue
        snip = (texts.get(cid, "") or "")[:280].replace("\n", " ")
        results.append({"chunk_id": cid, "bibkey": m.get("bibkey"),
                        "pages": f"{m.get('page_start')}-{m.get('page_end')}",
                        "score": round(score, 4), "quality": q,
                        "quality_band": m.get("quality_band"), "snippet": snip})
        if len(results) >= args.k:
            break

    if args.json:
        print(json.dumps({"ceiling": CEILING, "mode": mode, "query": args.query,
                          "results": results}, ensure_ascii=False, indent=2))
        return
    print(f"# CEILING: {CEILING}\n# mode={mode}  query={args.query!r}\n")
    for i, r in enumerate(results, 1):
        qb = r.get("quality_band")
        badge = f"  [{qb}]" if qb and qb != "CLEAN" else ""
        print(f"{i:>2}. [{r['score']}] {r['bibkey']}  p.{r['pages']}{badge}")
        print(f"     {r['snippet']}…\n")


if __name__ == "__main__":
    main()
