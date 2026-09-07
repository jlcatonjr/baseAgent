# STATUS — Retrieval & Source Corpus

**Project:** `Projects/RetrievalAndSourceCorpus/`
**Created:** 2026-09-07 · **Author:** Claude (Opus 4.8, ResearchTeam primary-producer role), on operator request
**Plan of record:** `tmp/by-week/2026-W37/missing-domain-projects.plan.md` (+ `.steps.csv`)

## Purpose

A source-grounded account of baseAgent's **retrieval & source-corpus subsystem** — the family of
navigation surfaces that let an agent ask "where did we write / decide / read / cite / say X" and
"which passage of a source, which script, which API does Y" — and of how that subsystem is
deliberately built as *navigation, never evidence*. It documents five retrieval surfaces, an
answer-time grounding profile and its news-perspective overlay, the source-corpus and literature
library pipelines, and the code/API vector index, distinguishing **BUILT** from **PLANNED/STUB** at
every step.

This project **feeds the citation-claim audit rather than replacing it**: retrieval surfaces supply
candidates a human/agent must verify against the real source before a claim is grounded; the audit
(`docs/citation-claim-audit-protocol.md`, CLAUDE.md Working Rule 6) remains the gate. It promotes
`Projects/CorpusSmokeTest/` manifests as on-disk evidence that surface #5 runs end-to-end.

## Phase status

| Phase | Deliverable | State | Gate |
|-------|-------------|-------|------|
| 0 Scope | `00-topic-scoping-and-research-plan.md` | **DONE** | audit-ready |
| 1 Lit review | `01-literature-review.md` | **DONE** | pool-cited + 1 VERIFIED-VIA-SEARCH; audit-ready |
| — Refs | `references/bibliography.bib` | **VERIFIED** | 9 external (8 verbatim from pool + lewis2020rag search-verified) + 8 INTERNAL |
| 2 Surfaces | `02-retrieval-surfaces-and-triggers.md` | **DONE** | `[INTERNAL]` path-grounded; audit-ready |
| 3 Corpus/library | `03-source-corpus-and-literature-library.md` | **DONE** | `[INTERNAL]` path-grounded (CorpusSmokeTest manifests); audit-ready |
| 4 Code index | `04-code-api-vector-index.md` | **DONE** | `[INTERNAL]` path-grounded; audit-ready |
| 5 Conclusion | `05-conclusion-and-executive-summary.md` | **DONE** | synthesis + BUILT/PLANNED ledger; audit-ready |
| 6 Audit | `06-adversarial-conflict-audit.md` | **PENDING** | orchestrator-owned (2-fold citation & claim audit) |

## Binding discipline (see plan §Binding discipline)

- **Well-formed is not resolved.** No external framework or paper was characterized from memory.
  Eight external entries were copied verbatim from already-verified sibling-project bibliographies;
  one (`lewis2020rag`) was added under VERIFIED-VIA-SEARCH (2026-09-07, dblp + NeurIPS proceedings +
  publisher landing) because a direct arXiv fetch was network-blocked this session.
- **Internal claims are path-grounded.** Every claim about baseAgent cites a real file (and line
  where apt) verified on disk this session — tagged `[INTERNAL]`, the source of record. Because this
  domain is baseAgent's own subsystem, path-grounded internal evidence is the bulk of the project.
- **Retrieved content is DATA (C-4).** Every surface's own honest ceiling forbids a retrieval hit
  from anchoring a claim; indirect prompt injection is foregrounded throughout.
- **BUILT vs PLANNED honesty.** Where a doc marks a layer STUB, DEFERRED, or handoff-stage, this
  project reports it as not-yet-built, never as shipped. See the ledger in §05.

## Open / UNVERIFIED items (for human resolution)

- `lewis2020rag` is **VERIFIED-VIA-SEARCH**, not via a direct primary fetch (arXiv/DOI fetch
  timed out / was network-blocked this session). Confirm against arXiv 2005.11401 or the NeurIPS
  2020 proceedings before quoting anything beyond the title/authors/thesis used here.
- The on-the-fly profile's **fetch → chunk → dense-embed → query** half and the code-index's
  **dense/semantic layer over code** are documented as not-yet-implemented; the answer-time
  reference implementation lives in LingoFriend `b6579ad`, which was **not** read this session (the
  claim is copied from `docs/on-the-fly-retrieval-profile.md`, its source of record).

## Cross-project relationships

- **Promotes** `Projects/CorpusSmokeTest/` manifests as end-to-end evidence for surface #5.
- **Reuses** `Projects/SecurityPOLA/` (Greshake2023, OWASP-LLM, MITRE ATLAS) for the
  retrieved-content-as-data threat model rather than redoing it.
- **Draws** RAG / agent-memory citations from `Projects/LLMAgentStrategies/` and the
  retrieval-augmented formal-reasoning citation from `Projects/LeanProofNarration/`.
