# 00 — Topic Scoping and Research Plan

**Project:** Retrieval & Source Corpus (P3)
**Component:** Topic Scoping and Research Plan
**Author:** Claude (Opus 4.8, ResearchTeam primary-producer role)
**Date:** 2026-09-07
**Plan of record:** `tmp/by-week/2026-W37/missing-domain-projects.plan.md`

---

## 1. Purpose

baseAgent is a research harness whose deliverables must be *source-grounded*. To ground anything, an
agent first has to **find** the relevant material — prior work summaries and decisions, the code and
external APIs that do the collecting, the sources the team read, the exact passage of a source, and
(for answer-time products) reputable material fetched now. baseAgent answers this with a family of
**retrieval surfaces** plus supporting corpus and grounding pipelines. This project documents that
subsystem as it exists on disk, and — more importantly — documents the single design law that unifies
it: **every surface is navigation over a local index, never evidence.** A retrieval hit is a pointer a
human or agent must open and verify; it never anchors a claim, a link, or a citation.

The purpose of this project is therefore twofold: (a) give the retrieval subsystem an owning
ResearchTeam project with a full, path-grounded component set; and (b) make the BUILT-vs-PLANNED
boundary explicit, because several of the most interesting layers (a dense code index, the
answer-time fetch pipeline) are documented but **not shipped**, and an honest account must say so.

## 2. Scope

**In scope** (baseAgent's own subsystem, the source of record):

- The **five retrieval surfaces** enumerated in `docs/retrieval-surfaces.md`: memory-index (#1),
  code-index (#2), project retrieval-integrator (#3), literature library (#4), source corpus (#5).
- The **on-the-fly retrieval profile** (`docs/on-the-fly-retrieval-profile.md`) and its
  **news-perspective overlay** (`docs/news-perspective-protocol.md`) — an answer-time grounding
  option that is explicitly *not* a sixth surface.
- The **source-corpus** and **literature-library** protocols and integration plans, and the
  `Projects/CorpusSmokeTest/` manifests that demonstrate surface #5 end-to-end.
- The **code & API vector index** (F-CODEIDX) handoff and integration plan, the `recall` and
  `code-recall` skills, and the retrieval-integrator agent contract and its reference files.
- The **external-retrieval quality gate** and CLI-tool-discovery references that govern how agents
  present externally-retrieved information.

**Out of scope:** the mechanics of the ResearchTeam citation/claim audit itself (owned by
`docs/citation-claim-audit-protocol.md`); the broader agent roster and orchestration (owned by
`Projects/AgenticHarnessComparison/`); the object-capability/POLA security model, reused here only
for the prompt-injection threat (owned by `Projects/SecurityPOLA/`). Acquisition and human
verification of any real source remain out-of-band and out of scope for every index here.

## 3. Research questions

- **RQ1.** What retrieval surfaces does baseAgent expose, what disjoint question does each answer,
  and what keeps them from being conflated? `[INTERNAL: docs/retrieval-surfaces.md:19-48]`
- **RQ2.** What is the single anti-fabrication ceiling shared across all surfaces, and how does each
  surface restate it? `[INTERNAL: docs/retrieval-surfaces.md:114-121]`
- **RQ3.** How does the source-corpus pipeline (surface #5) actually run — extract, quality-assess,
  chunk, embed, query, gate — and what does the CorpusSmokeTest evidence show is BUILT?
- **RQ4.** How does the literature library (surface #4) build itself out "as the agents investigate,"
  and where is the honest automation boundary (index rebuild is scripted; relevance judgment is not)?
- **RQ5.** What does the code/API vector index add, how does it relate to the memory index and the
  literature library, and what parts are BUILT vs still handoff/plan-stage?
- **RQ6.** How is answer-time grounding (on-the-fly profile + news overlay) kept epistemically
  distinct from the corpus-of-record path, and how is retrieved content held as inert DATA?

## 4. Method

- **Path-grounded internal evidence is the bulk.** Because the domain is baseAgent's own subsystem,
  each claim cites a real file (and line where apt) verified on disk this session, tagged
  `[INTERNAL]`. The on-disk document, manifest, or agent spec is the source of record.
- **External literature by verbatim pool copy.** External sources are cited only by copying an
  already-verified entry from a sibling-project bibliography (RAG/agent-memory from
  `Projects/LLMAgentStrategies/` and `Projects/LeanProofNarration/`; prompt-injection /
  retrieved-content-as-data from `Projects/SecurityPOLA/`). One foundational RAG entry
  (`lewis2020rag`) was added under VERIFIED-VIA-SEARCH after a direct arXiv fetch was network-blocked.
- **BUILT vs PLANNED discipline.** Where a source doc marks a layer STUB / DEFERRED / handoff-stage,
  this project reports it as not-yet-built. The §05 ledger tabulates the boundary.
- **Retrieved content is DATA (C-4).** The review foregrounds indirect prompt injection and the
  external-retrieval quality gate; no retrieval hit is used as evidence anywhere in this project.

## 5. Relationship to the citation-claim audit and to CorpusSmokeTest

**Retrieval feeds grounding; it does not perform it.** CLAUDE.md Working Rule 6 and the
2-fold citation & claim audit (`docs/citation-claim-audit-protocol.md`) are the gate that blocks
compilation on unresolved citation/claim findings. The retrieval subsystem sits *upstream* of that
gate: surface #5 can feed an internal referee/quote-check leg (`docs/source-corpus-protocol.md:114`),
but a returned chunk is a candidate to verify, never a resolved citation. This project therefore does
**not** author its own audit ledger (`06-adversarial-conflict-audit.md`); the orchestrator runs the
2-fold audit and leaves this project audit-ready.

**CorpusSmokeTest is promoted as evidence.** `Projects/CorpusSmokeTest/references/corpus/` holds a
real, built corpus — a `corpus-extract-manifest.json` (1 source, 1 page, 2371 chars, extraction
method `text`), a `quality-manifest.json` (1 CLEAN page, mean quality 0.859), a
`corpus-vector-manifest.json` (fastembed `BAAI/bge-small-en-v1.5`, dim 384, 3 chunks,
`chunks_sha256` present), and a `chunks.jsonl` page-anchor map. This is the on-disk proof that
surface #5's extract → assess → chunk → embed pipeline runs end-to-end, and §03 grounds its claims in
these manifests rather than in prose alone.

## 6. Deliverables

| Component | Title | Evidence base |
|-----------|-------|---------------|
| 00 | Topic scoping & research plan | this file |
| 01 | Literature review | external pool (RAG, code retrieval, prompt injection) |
| 02 | Retrieval surfaces & triggers | `docs/retrieval-surfaces.md`, `docs/on-the-fly-retrieval-profile.md`, retrieval-integrator contract |
| 03 | Source corpus & literature library | source-corpus/literature-library protocols; CorpusSmokeTest manifests |
| 04 | Code & API vector index | F-CODEIDX handoff + integration plan; memory-index.json; recall/code-recall skills |
| 05 | Conclusion & executive summary | synthesis; BUILT/PLANNED ledger |
| references/bibliography.bib | Reference database | verified pool + INTERNAL |
| STATUS.md | Project status | — |

The audit ledger (06) is authored by the orchestrator, not by this project.
