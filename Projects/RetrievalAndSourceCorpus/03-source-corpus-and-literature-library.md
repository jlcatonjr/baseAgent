# 03 — Source Corpus and Literature Library

**Project:** Retrieval & Source Corpus (P3)
**Component:** Source Corpus (#5) and Literature Library (#4)
**Author:** Claude (Opus 4.8, ResearchTeam primary-producer role)
**Date:** 2026-09-07
**Evidence basis:** `[INTERNAL]` — every claim cites a baseAgent file (and line) verified on disk
this session; CorpusSmokeTest manifests are promoted as end-to-end evidence. No retrieval hit is used
as evidence.

---

## 1. Surface #5 — the full-text source corpus

`docs/source-corpus-protocol.md` is "the single authoritative spec for surface #5"
`[INTERNAL: docs/source-corpus-protocol.md:9-10]`: a per-project, page-anchored, full-text semantic
index over a project's `sources/` tree — "the operational realization of the dense/semantic layer
that `docs/literature-library-protocol.md` documents as a deferred STUB — promoted here to a shipped
surface" `[INTERNAL: docs/source-corpus-protocol.md:2-7]`.

### 1.1 The honest ceiling

Read first and binding `[INTERNAL: docs/source-corpus-protocol.md:12-30]`: retrieval is navigation,
not evidence (a returned chunk "is never a source relationship, never a citation, and never anchors a
claim"); extraction ≠ verification ("~17% of this corpus is OCR text … every quote lifted from a
chunk must be checked against the source"); vectors are computed by a **real local embedder**
(`fastembed`, ONNX, `BAAI/bge-small-en-v1.5` by default), "never model-authored — an LLM-typed vector
is fabrication"; ships UNVERIFIED (a green integrity check "certifies structure, not truth"); not
exhaustive; disjoint from surfaces #2 and #4.

### 1.2 Committed vs gitignored layout

The corpus lives under `Projects/<project>/references/corpus/` and is "user-owned; the researchteam
generator never touches it" `[INTERNAL: docs/source-corpus-protocol.md:33]`. The deliberate split
`[INTERNAL: docs/source-corpus-protocol.md:35-64]`: **committed** are the compact, durable manifests
+ the page-anchor map `chunks.jsonl` (one row/chunk `{chunk_id, bibkey, page_start, page_end,
char_start, char_end, n_words, text_sha256, quality?, quality_band?}` — "anchors + hashes only, NO
body text"); **gitignored** are the bulky/regenerable/copyright-sensitive layers (`text/<bibkey>.
jsonl`, `quality.jsonl`, `chunk-texts.jsonl`, `vectors/vectors.npy`). Committing body text "is
deliberately avoided (copyright + churn + size)" `[INTERNAL: docs/source-corpus-protocol.md:63-64]`.

### 1.3 The six-phase pipeline

`[INTERNAL: docs/source-corpus-protocol.md:66-96]`:

1. **Inventory & dedup (Phase 0)** — `build_source_corpus.py` reads `sources-manifest.jsonl`;
   exact-duplicate files (same sha256) are extracted once, later filenames recorded as `aliases`.
2. **Extract (Phase 1)** — `build_source_corpus.py <project> --ocr auto [--workers N]`: born-digital
   PDF → PyMuPDF; scanned/mixed → per-page render + Tesseract OCR (only pages below a char
   threshold); EPUB → spine; TXT/DOCX/HTML → direct. OCR captures per-page Tesseract confidence
   (`ocr_conf`) — "the single best OCR-quality signal." Resumable by sha256.
2b. **Assess quality (QA Tier 1)** — `assess_extraction_quality.py <project>` scores every page (OCR
   confidence + dict-hit + garbage heuristics) → band CLEAN/SUSPECT/GARBAGE; "FLAG, never rewrite:
   never edits the extracted text (auto-correction is a fabrication vector)"
   `[INTERNAL: docs/source-corpus-protocol.md:82-83]`.
3. **Reconcile bibliography (Phase 2)** — `@reference-manager` maps each provisional `bibkey` to a
   canonical `.bib` key; "Phase 2 is where anti-fabrication citation rules apply"
   `[INTERNAL: docs/source-corpus-protocol.md:84-87]`.
4. **Chunk + embed (Phase 3)** — `embed_source_corpus.py <project>`: page-aware word windows
   (default 200 words, 30 overlap) each mapped to a page span; embed with the local offline model.
5. **Query (Phase 4)** — `query_source_corpus.py <project> "<q>" -k 8 [--hybrid]` or the bridge
   `corpus-query`; dense cosine top-k with page anchors; `--hybrid` fuses a stdlib TF-IDF lexical
   pass via RRF.
6. **Gate (Phase 5)** — `check_source_corpus_integrity.sh <project>`. Blocking defects: stale chunks
   vs manifest, orphan chunk bibkeys, misaligned vector index, missing ceiling banner. Advisory:
   extraction errors, thin/OCR sources, absent vector store.

Dependencies are local and one-time (PyMuPDF, Tesseract+pytesseract+Pillow, fastembed pulling the
~130 MB model once); "No network is used at query time or in the extract path; the only fetch is the
one-time model pull" `[INTERNAL: docs/source-corpus-protocol.md:98-105]`.

### 1.4 CorpusSmokeTest — surface #5 is BUILT (on-disk evidence)

`Projects/CorpusSmokeTest/references/corpus/` is a real, complete corpus that demonstrates the
pipeline end-to-end. The manifests, verified on disk:

- **Extract manifest** `[INTERNAL: Projects/CorpusSmokeTest/references/corpus/corpus-extract-manifest.json:1-36]`:
  `artifact_type: source-corpus-extract`; one record `{bibkey: "sample", rel: "sample.txt",
  extraction_method: "text", pages: 1, chars: 2371}`; counts `sources_ok: 1, errors: 0,
  thin_flagged: 0`; tools present `{pymupdf, tesseract_ocr, bs4}`; and the ceiling banner "A green
  corpus build certifies STRUCTURE, not truth. Extraction != verification (OCR is noisy) … No text
  here is model-authored."
- **Quality manifest** `[INTERNAL: Projects/CorpusSmokeTest/references/corpus/quality-manifest.json:1-35]`:
  `artifact_type: source-corpus-quality`; principle "FLAG, never rewrite. Quality is a navigation
  signal; the extracted text is unchanged"; thresholds `{clean: 0.75, suspect: 0.5}`; one page scored
  CLEAN; worst source `sample` mean_quality **0.859**, `mean_ocr_conf: null` (born-digital text, not
  OCR).
- **Vector manifest** `[INTERNAL: Projects/CorpusSmokeTest/references/corpus/corpus-vector-manifest.json:1-23]`:
  `artifact_type: source-corpus-vectors`; embedder `{library: fastembed, model_id:
  "BAAI/bge-small-en-v1.5", dim: 384, normalized: true, method: "dense-neural-local-offline"}`;
  chunking `{words_per_chunk: 200, overlap_words: 30, min_chars: 40}`; counts `{sources: 1, chunks:
  3}`; a full navigation-not-evidence ceiling banner; and `chunks_sha256:
  8b2e65ed…371da73c`.
- **Page-anchor map** `[INTERNAL: Projects/CorpusSmokeTest/references/corpus/chunks.jsonl:1-3]`: three
  chunk rows over `bibkey "sample"`, page 1, each carrying `char_start/char_end`, `n_words`,
  a `text_sha256`, and `quality_band: "CLEAN"` — exactly the committed-anchors-only shape the protocol
  specifies (no body text in the committed row).

This confirms the *structure* — the real fastembed embedder ran, the manifests hash-link the chunk
map, and the anchors carry `text_sha256` traceability. Consistent with the protocol's own ceiling, a
green build here "certifies structure, not truth"; CorpusSmokeTest is a one-source smoke fixture (1
page, 2371 chars), evidence that the pipeline runs, **not** evidence about any subject-matter claim.

## 2. Surface #4 — the per-project vectorized literature library

`docs/literature-library-protocol.md` is the authoritative spec for surface #4
`[INTERNAL: docs/literature-library-protocol.md:5-6]`: a per-project, "vectorized library of the
literature the agents deem relevant while investigating."

### 2.1 What is vectorized, and the honesty about it

The load-bearing correction from the integration audit: the library vectorizes the **agents'
relevance text**, not the `.bib` records. The audit measured that real bibs "have almost no relevance
text" (`LaborMatchingMacroeconomics`: 25 entries, one `note`, zero abstracts) so vectorizing them
"collapses to title similarity, not a library" `[INTERNAL:
docs/literature-library-integration-plan.md:20-28]`. The fix: a **required** per-source
`relevance.summary` (the investigation output — why/how a source matters) is what gets vectorized
`[INTERNAL: docs/literature-library-protocol.md:38-45]`.

"Vectorized" is honestly labelled: "a real, LEXICAL TF-IDF layer for this base library … never call
*it* 'semantic search'" `[INTERNAL: docs/literature-library-protocol.md:21-25]`. A semantic/dense
layer over source body text "is no longer only a stub — it is standardized as retrieval surface #5,"
and adopting #5 "does not make this base library semantic; the two are disjoint surfaces"
`[INTERNAL: docs/literature-library-protocol.md:22-25]`.

### 2.2 The honest ceiling

`[INTERNAL: docs/literature-library-protocol.md:8-32]`: records ship `UNVERIFIED` ("no human
resolution performed"); vector similarity is navigation, not evidence; no self-attestation (the gate
rejects a record claiming `resolved`/`attested` in an autonomous run without a human
`LIBRARY_HUMAN_SIGNOFF=1`); acquisition is out-of-band — full text/abstracts "provisioned by a
separate, human-gated step — never an audit-time fetch"; and not exhaustive (the `coverage_statement`
disclaims completeness).

### 2.3 The build-out loop and its honest automation boundary

The library "builds out as the agents investigate" through a gate-enforced enrichment flag
`[INTERNAL: docs/literature-library-protocol.md:53-71]`: a source deemed relevant is added to the
`.bib`; `@reference-manager` authors a substantive `relevance.summary` in the agent's own words; a
first `build_literature_library.py` run *seeds* records from `.bib` notes stamped
`relevance.source: "seeded-from-bib-note"`, and "the gate flags every seeded/thin record
NEEDS-ENRICHMENT until an agent authors/confirms it. That flag is the loop"
`[INTERNAL: docs/literature-library-protocol.md:62-64]`.

The automation boundary is drawn honestly. The integration plan's R5 states that "'Automatic as
agents investigate' over-claimed": what is automatic is the **index (re)build** (a script/bridge/
closeout step over text already present, offline); the **relevance judgment + summary** are the
agents' investigation, gate-enforced, "not magic" `[INTERNAL:
docs/literature-library-integration-plan.md:47-51]`. There is "No pre-commit rebuild hook in this
cut" `[INTERNAL: docs/literature-library-integration-plan.md:50]`.

### 2.4 Storage design choices (churn- and aggregation-aware)

`term-vectors.jsonl` commits **raw term counts** per record; "IDF is computed at query time, so the
committed artifact is low-churn and a future shared-vocabulary re-fit (cross-project aggregation)
stays possible. Never commit global idf/postings" `[INTERNAL:
docs/literature-library-protocol.md:46-48]`. The audit's R4 explains why: a committed global IDF
"rewrites on every add" and per-project IDF "makes cross-project vectors incomparable"
`[INTERNAL: docs/literature-library-integration-plan.md:41-46]`. Consequently cross-project cosine
scores "are not comparable (per-project IDF) — by design"; aggregation is deferred but kept possible
`[INTERNAL: docs/literature-library-protocol.md:82-87]`. `source_db` is "populated only if an agent
supplies it explicitly; it is never inferred from a URL host" (audit R2: real URLs are
finding-aids/verification landings, not databases of origin) `[INTERNAL:
docs/literature-library-protocol.md:44-45]`, `[INTERNAL:
docs/literature-library-integration-plan.md:29-33]`.

### 2.5 BUILT status

The integration plan is stamped "IMPLEMENTED & VERIFIED 2026-07-08 (all acceptance criteria met —
§4; demonstrated on OrthodoxLLM `development-of-offices`)" `[INTERNAL:
docs/literature-library-integration-plan.md:9-11]`, with all §4 acceptance boxes checked, including
"Demonstrated on a real project" `[INTERNAL: docs/literature-library-integration-plan.md:190-192]`.
That demonstration is on a **sibling** researchRepositories project (OrthodoxLLM), not inside
baseAgent's own `Projects/` tree — so within baseAgent, surface #4's scripts and protocol are
present, but a baseAgent-local built `library/` was not among the files verified this session. The
managed gate is deliberately renamed `check_literature_library_integrity.sh` to avoid clobbering
OrthodoxLLM's instance-local `check_library_integrity.sh` `[INTERNAL:
docs/literature-library-integration-plan.md:58-61]`.

## 3. The quality gate for externally-retrieved information

When retrieval crosses out of the local indexes into the open web, a heavier discipline applies.
`.github/agents/references/external-retrieval-quality-gate.reference.md` is "the mandatory final
check before presenting any summary that relies on externally-retrieved information"
`[INTERNAL: .github/agents/references/external-retrieval-quality-gate.reference.md:4-8]`. It requires
that every externally-sourced claim carry, alongside its URL, **how that URL was obtained** — the
`python -m agentteams.research search` provenance line `backend=… cached=… query_used=… tried=…` on
stderr — because "a citation with no provenance cannot be audited"
`[INTERNAL: .github/agents/references/external-retrieval-quality-gate.reference.md:25-46]`. Three
fields change what a claim is worth: `backend` (not all index the same corpus), `cached` (may be up
to six hours stale — re-run with `AGENTTEAMS_RESEARCH_NO_CACHE=1` for time-sensitive claims),
`query_used` (a broadened query means weaker evidence). "An empty result set is not evidence of
absence" `[INTERNAL: .github/agents/references/external-retrieval-quality-gate.reference.md:48-49]`.

The gate itself is a loop `[INTERNAL:
.github/agents/references/external-retrieval-quality-gate.reference.md:56-89]`: hand the complete
draft to `@adversarial` (challenge each claim's sourcing — unsupported assertion dressed as fact, a
retrieval hit restated as proof, a link never confirmed to support the claim), then to
`@conflict-auditor` (against prior findings and internal contradictions); a finding on any claim
means "that claim is not ready to present" — revise and re-audit until clean. The escalation valve is
tracked **per claim by its stable underlying assertion, never by the URL** — because "a citation can
be swapped out between cycles while the real, unsupported assertion underneath it persists," and
after 3 consecutive failed cycles the claim is reported as an explicit unresolved escalated finding,
"never silently dropped, never asserted as true by default"
`[INTERNAL: .github/agents/references/external-retrieval-quality-gate.reference.md:71-86]`. A
scholarly-index hit "establishes that a work exists and where it was published … says nothing about
whether the work is correct, replicated, or un-retracted — retraction status is not checked"
`[INTERNAL: .github/agents/references/external-retrieval-quality-gate.reference.md:52-54]`.

This is the discipline this very project followed for its one search-verified citation
(`lewis2020rag`): metadata confirmed across independent indexes, fetch date recorded, and the entry
labelled VERIFIED-VIA-SEARCH rather than presented as a fully primary-fetched source.
