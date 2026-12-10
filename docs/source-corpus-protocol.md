# Full-Text Source Corpus — Protocol (retrieval surface #5)

Agent documentation for building, maintaining, and querying a **per-project, page-anchored,
full-text semantic index** over a project's `sources/` tree. This is the operational realization of
the **dense/semantic layer** that `docs/literature-library-protocol.md` documents as a deferred STUB —
promoted here to a shipped surface, scoped to one project's actual source *body text* (not relevance
summaries, not code). Reusable across projects; each project builds and owns its own corpus.

This document is the single authoritative spec for surface #5. `docs/retrieval-surfaces.md` registers
it alongside the other four surfaces and owns the cross-surface disambiguation.

## The honest ceiling (read first — binding; do not soften)

Same anti-fabrication law as every other retrieval surface (see `docs/retrieval-surfaces.md` and
`docs/literature-library-protocol.md`):

- **Retrieval is NAVIGATION, not evidence.** A returned chunk is a pointer for a human/agent to open
  and verify against the page text *and the real source*. It is never a source relationship, never a
  citation, and **never anchors a claim**. "Absence of a chunk ≠ absence of a source."
- **Extraction ≠ verification.** ~17% of this corpus is OCR text (scanned facsimiles); OCR is noisy.
  Every source records its `extraction_method`; every quote lifted from a chunk **must** be checked
  against the source before it is used.
- **Vectors are computed by a REAL local embedder** (`fastembed`, ONNX, `BAAI/bge-small-en-v1.5` by
  default), **never model-authored** — an LLM-typed vector is fabrication. Offline & deterministic per
  input after the one-time model pull.
- **Ships UNVERIFIED.** A green `check_source_corpus_integrity.sh` certifies **structure, not truth**.
- **Not exhaustive.** The corpus is what is in `sources/` today; it is not a completeness proof.
- **Disjoint from surfaces #2 (code) and #4 (relevance summaries).** Different corpora, different
  questions. Do not merge them. This surface indexes *the source body text the team is reasoning about*.

## What the corpus is

Under `Projects/<project>/references/corpus/` (user-owned; the researchteam generator never touches it):

**Committed (compact, durable manifests + human-meaningful artifacts; no copyrighted body text):**
- `sources-manifest.jsonl` — Phase 0 inventory: one row/file `{rel, ext, size, sha256, folder,
  norm_title, pages, extract_verdict}`; the dedup + born-digital/scanned triage.
- `dedup-triage-report.md` — human-readable duplicate clusters + OCR-load estimate.
- `corpus-extract-manifest.json` — per-source extraction record `{bibkey, rel, sha256, aliases,
  status, extraction_method, pages, chars, mean_ocr_conf?, min_ocr_conf?}` + counts + ceiling banner.
- `quality-manifest.json` — QA Tier 1 aggregates: per-source mean quality + band counts + worst sources.
- `corpus-vector-manifest.json` — embedder id/dim, chunking params, counts, `chunks_sha256`, ceiling.
- `chunks.jsonl` — the page-anchor map: one row/chunk `{chunk_id, bibkey, page_start, page_end,
  char_start, char_end, n_words, text_sha256, quality?, quality_band?}` — **anchors + hashes only, NO
  body text** (regenerated on every re-embed). Although it is anchors-only, in baseAgent it is
  **gitignored by the upstream-managed `.gitignore`** (`**/references/corpus/chunks.jsonl`), alongside
  the bulky text/vectors; the committed, durable layer is the **manifests** (which carry `chunks_sha256`
  so a stale/absent chunk map is still detectable). Do not commit `chunks.jsonl` in a derived repo — the
  managed `.gitignore` re-ignores it on the next `researchteam update`.
- `../bibliography.bib` + `../bibliography-verification-report.md` + `../bibliography-signoff-worksheet.md`
  — the reconciled citations. (A `bibliography.draft.bib` seed convention is described elsewhere, but
  no `scripts/build_bibliography_draft.py` ships in this repo; seed drafts manually or via the upstream
  toolchain until such a script exists.)

**Gitignored (bulky/high-churn, machine-local, regenerable):**
- `text/<bibkey>.jsonl` — page-segmented extracted body text (`{bibkey, page, text, chars, method, ocr_conf?}`).
- `quality.jsonl` — QA Tier 1 per-page rows (`{bibkey, page, method, ocr_conf?, dict_hit, …, quality, band}`).
- `chunk-texts.jsonl` — chunk body text (`{chunk_id, text}`), for snippet display at query time.
- `vectors/vectors.npy` — float32 `[n_chunks, dim]`, L2-normalized; `vectors/vector-ids.json` aligns rows.

The page anchors + per-chunk quality bands live in the committed `chunks.jsonl` (regenerable, but anchors
+ `text_sha256` only — no body text); the committed manifests carry the counts, hashes, and per-source
quality aggregates. **FLAG, never rewrite** — extracted text is never modified.

Committing body text is deliberately avoided (copyright + churn + size); the committed layer is anchors
and hashes, mirroring how surface #4 commits relevance summaries + raw term counts, never source text.

## Pipeline

1. **Inventory & dedup (Phase 0)** — `build_source_corpus.py` reads `sources-manifest.jsonl` hints;
   exact-duplicate files (same sha256) are extracted once, later filenames recorded as `aliases`.
2. **Extract (Phase 1)** — `python3 scripts/build_source_corpus.py <project> --ocr auto [--workers N]`
   - born-digital PDF → PyMuPDF; scanned/mixed PDF → per-page render + Tesseract OCR (pages below a
     char threshold only); EPUB → spine documents; TXT/DOCX/HTML → direct.
   - OCR uses `image_to_data`, capturing **per-page Tesseract confidence** (`ocr_conf`) — the single
     best OCR-quality signal. `--workers N` parallelizes OCR across pages (page-level pool) so a large
     scanned monograph is not the wall-clock bottleneck.
   - Resumable: a source whose `text/<bibkey>.jsonl` matches its sha256 is skipped, **unless** OCR is
     enabled and the cache still has pymupdf pages below the OCR threshold (catches mixed docs).
   - A file whose bytes start with `%PDF-` is treated as PDF regardless of extension.
2b. **Assess quality (QA Tier 1)** — `python3 scripts/assess_extraction_quality.py <project>`
   - Scores every page (OCR confidence + dict-hit against a project term-whitelist auto-built from the
     clean born-digital text + garbage heuristics) → band CLEAN/SUSPECT/GARBAGE in `quality.jsonl`.
   - **FLAG, never rewrite**: never edits the extracted text (auto-correction is a fabrication vector);
     it is a navigation signal that propagates to chunks and surfaces low-quality docs for re-OCR/review.
3. **Reconcile bibliography (Phase 2)** — `@reference-manager` maps each provisional `bibkey` (a slug
   from the filename) to a canonical `.bib` key and generates `references/bibliography.bib`. Provisional
   keys let Phases 1/3 proceed before the bib exists; Phase 2 is where anti-fabrication citation rules
   apply.
4. **Chunk + embed (Phase 3)** — `python3 scripts/embed_source_corpus.py <project>`
   - page-aware word windows (default 200 words, 30 overlap), each chunk mapped back to its page span.
   - embed with the local offline model; write committed `chunks.jsonl` + gitignored texts/vectors.
5. **Query (Phase 4)** — `python3 scripts/query_source_corpus.py <project> "<q>" -k 8 [--hybrid]`
   via `python3 scripts/query_source_corpus.py <project> "<q>"` (there is no `corpus-query` bridge subcommand).
   - dense cosine top-k with page anchors; `--hybrid` fuses a stdlib TF-IDF lexical pass via RRF.
6. **Gate (Phase 5)** — `bash scripts/check_source_corpus_integrity.sh <project>`. Blocking defects:
   stale chunks vs manifest, orphan chunk bibkeys, misaligned vector index, missing ceiling banner.
   Advisory: extraction errors, thin/OCR sources, absent (gitignored) vector store.

## Dependencies (local, one-time)

- **PyMuPDF** (`pip install pymupdf`) — PDF/text extraction.
- **Tesseract** (system: `brew install tesseract`) + **pytesseract** + **Pillow** — OCR for scanned PDFs.
- **fastembed** (`pip install fastembed`) — ONNX embedder; pulls `BAAI/bge-small-en-v1.5` once (~130 MB),
  then runs offline. **numpy** for the flat cosine index.

No network is used at query time or in the extract path; the only fetch is the one-time model pull.

## Relationship to the other surfaces

| Surface | Indexes | Answers |
|---|---|---|
| #4 literature library | agent **relevance summaries** (why a cited source matters) | "what did the team read about X, and why relevant?" |
| **#5 source corpus** | source **body text**, page-anchored | "where in the actual sources is a passage about X?" |

Surface #5 is the internal retrieval leg for citation/claim work. It complements,
never replaces, surface #4 — and neither is evidence until a human/agent verifies the underlying source.
