# 05 — Conclusion and Executive Summary

**Project:** Retrieval & Source Corpus (P3)
**Component:** Conclusion and Executive Summary
**Author:** Claude (Opus 4.8, ResearchTeam primary-producer role)
**Date:** 2026-09-07

---

## Executive summary

baseAgent's retrieval & source-corpus subsystem is a family of **navigation surfaces** that let a
research agent find prior work, code, APIs, cited sources, and exact source passages fast — built on
a single, non-negotiable design law: **a retrieval hit is navigation, never evidence.** A candidate
returned by any surface is a pointer a human or agent must open and verify against the real source;
it never anchors a claim, a link, or a citation, and "absence of a candidate ≠ absence of a source"
`[INTERNAL: docs/retrieval-surfaces.md:114-121]`. This posture is the subsystem's whole identity: it
adopts the *navigation* value of retrieval-augmented generation while deliberately withholding RAG's
*grounding* step, so that retrieved text — a corpus chunk, an API docstring, a fetched news page —
stays inert DATA that cannot direct behavior (Constitutional C-4), which is the architectural answer
to indirect prompt injection (Greshake et al. 2023).

Five surfaces are enumerated and held disjoint by `docs/retrieval-surfaces.md`: (1) the **memory
index** over durable prose, present on disk with `vector_model_id: null` — a lexical TF-IDF baseline,
not neural search; (2) the **code index** (agentteams F-CODEIDX) over scripts and the external APIs
they import, sparse TF-IDF, gitignored cache, no third-party code execution; (3) the project
**retrieval-integrator** validation contract; (4) the **literature library** over agent-authored
relevance summaries, lexical, records shipping UNVERIFIED; and (5) the **source corpus**, a real
dense, page-anchored index over source body text, demonstrated end-to-end by the CorpusSmokeTest
manifests. An optional **on-the-fly** profile plus a **news-perspective** overlay handle answer-time
grounding from a tiered curated allowlist, epistemically walled off from the corpus-of-record path
and carrying a weaker "provenance is not correctness" label. A mandatory **external-retrieval quality
gate** routes every externally-sourced claim through an adversarial + conflict-audit loop, tracked
per underlying assertion, before it may be presented.

The subsystem's honesty about its own limits is its most distinctive property. It refuses to call the
lexical surfaces "semantic search"; it marks a dense layer over *code* as an unshipped stub; it draws
the automation boundary at "the index rebuild is scripted, the relevance judgment is the agents'
investigation"; and it consistently prefers query-time staleness over eager rebuild hooks. This
project documents all of that with path-grounded internal evidence, and marks the BUILT/PLANNED
boundary explicitly rather than presenting documented-but-unshipped layers as delivered.

## Synthesis

Three throughlines unify the components.

**One ceiling, restated everywhere.** The shared anti-fabrication ceiling
`[INTERNAL: docs/retrieval-surfaces.md:114-121]` is not stated once and referenced — it is re-encoded
in each surface's own words (the code-index row `[INTERNAL: docs/retrieval-surfaces.md:50-69]`, the
corpus row `[INTERNAL: docs/retrieval-surfaces.md:101-112]`, the library protocol
`[INTERNAL: docs/literature-library-protocol.md:8-32]`, the on-the-fly profile
`[INTERNAL: docs/on-the-fly-retrieval-profile.md:13-26]`, the skills' Caveats, and the
retrieval-integrator's Invariant Core `[INTERNAL:
.github/agents/retrieval-integrator.agent.md:62-78]`). This redundancy is deliberate: a regenerated
bridge skill can lose researchteam's load-bearing clauses, so the durable doc carries them verbatim
(plan R4) `[INTERNAL: docs/code-index-integration-plan.md:95-102]`.

**Disjoint corpora, never merged.** The surface taxonomy exists to prevent conflation. Code (#2) and
literature (#4) are both TF-IDF but cover disjoint corpora; relevance summaries (#4) and source body
text (#5) both concern the literature but answer different questions
`[INTERNAL: docs/retrieval-surfaces.md:38-48]`. This is the same discipline that motivated renaming
`check_literature_library_integrity.sh` to avoid clobbering OrthodoxLLM's gate
`[INTERNAL: docs/literature-library-integration-plan.md:58-61]`.

**Retrieved content is data, out-of-band acquisition is law.** From the corpus protocol's
"acquisition … out-of-band, human, and out of scope" to the library's "never an audit-time fetch" to
the code index's "no third-party code execution," the subsystem keeps the *act of acquiring* separate
from the *act of an agent investigating*. The on-the-fly profile is the single, clearly-labelled
exception — it relaxes only the acquisition ceiling, and says so out loud
`[INTERNAL: docs/on-the-fly-retrieval-profile.md:8-11,24-26]`.

## BUILT vs PLANNED ledger (honest)

| Layer | Status | Evidence |
|-------|--------|----------|
| Memory index (#1) | **BUILT** | `.github/agents/references/memory-index.json` present, 22 docs, 5,429 postings, `vector_model_id: null` |
| `/recall` + `/code-recall` skills | **BUILT** | `.claude/skills/recall/SKILL.md`, `.claude/skills/code-recall/SKILL.md` present |
| Source corpus (#5) pipeline | **BUILT (demonstrated)** | CorpusSmokeTest manifests: extract (1 src, 2371 chars), quality (0.859 CLEAN), vectors (fastembed bge-small, 3 chunks, `chunks_sha256`), `chunks.jsonl` anchors |
| Literature library (#4) scripts + protocol | **BUILT; demonstrated on a sibling repo** | plan stamped IMPLEMENTED & VERIFIED 2026-07-08; demo on OrthodoxLLM `development-of-offices`, not a baseAgent-local `library/` `[INTERNAL: docs/literature-library-integration-plan.md:9-11,190-192]` |
| Code index (#2) feature F-CODEIDX | **BUILT upstream (consumed as dependency)** | handoff: shipped, audited, CI green; plan A1: flags exposed in `--help` `[INTERNAL: docs/code-index-integration-plan.md:27-30]` |
| Code index researchteam integration steps (S1–S10) | **PLAN-STAGE** | `docs/code-index-integration-plan.md` "cleared for execution"; handoff checklist unchecked `[INTERNAL: docs/code-api-vector-index-integration-handoff.md:163-171]` |
| On-the-fly allowlist + tiering | **BUILT** | `agentteams.research.reputable` `ReputableSourceAllowlist`, `tier_of(url)`, honest-empty `[INTERNAL: docs/on-the-fly-retrieval-profile.md:92-102]` |
| On-the-fly fetch → chunk → embed → query | **NOT BUILT** | "no implementation … as of this writing"; port from LingoFriend `b6579ad` `[INTERNAL: docs/on-the-fly-retrieval-profile.md:103-109]` |
| Dense/semantic layer over **code** | **NOT BUILT (stub)** | `[INTERNAL: docs/retrieval-surfaces.md:61-63]` |
| News-perspective overlay + `agentteams.research.news` primitives | **BUILT (primitives); judgment is agent-side** | `[INTERNAL: docs/news-perspective-protocol.md:87-106]` |
| External-retrieval quality gate | **BUILT (reference/discipline)** | `.github/agents/references/external-retrieval-quality-gate.reference.md` |
| Cross-project library aggregation | **DEFERRED (kept possible)** | raw term counts committed for a future re-fit `[INTERNAL: docs/literature-library-protocol.md:82-87]` |

## Open items and honest caveats

- **The retrieval contract lags the documented surfaces.** The generated
  `retrieval-integration.reference.md` declares mode `sparse-vector` with **no query entrypoints and
  no source-of-truth**, while `docs/retrieval-surfaces.md` documents five surfaces each with query
  commands `[INTERNAL: .github/agents/references/retrieval-integration.reference.md:1-30]`. This is a
  real repo state (the reference enumerates the retrieval-integrator's *validation* contract, not a
  surface inventory), and exactly the kind of mismatch the retrieval-integrator exists to flag.
- **`lewis2020rag` is VERIFIED-VIA-SEARCH, not primary-fetched** — arXiv/DOI fetch was network-blocked
  this session; confirm against arXiv 2005.11401 / NeurIPS 2020 before quoting beyond its thesis.
- **The literature library's baseAgent-local demonstration was not verified this session** — the
  IMPLEMENTED-&-VERIFIED evidence is on the sibling OrthodoxLLM project.
- **Not read this session:** the LingoFriend `b6579ad` reference implementation, and the on-disk
  `agentteams.research.*` module source (claims about them are copied from their baseAgent
  source-of-record docs, not independently verified against the installed package).

## Handoff

This project is left **audit-ready**. The 2-fold citation & claim audit
(`docs/citation-claim-audit-protocol.md`) — Layer 1 mechanical detector and Layer 2 doubled
adversarial/conflict pass — is owned by the orchestrator, which authors
`06-adversarial-conflict-audit.md`. Per the plan of record
(`tmp/by-week/2026-W37/missing-domain-projects.plan.md`), this project is COMPILE-READY only when
Layer 1 shows no DEFECT and Layer 2 has no unresolved CU/FU/AE; the residual UNVERIFIED items above
are listed explicitly for human resolution.
