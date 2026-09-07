# 06 — 2-Fold Citation & Claim Audit (doubled, adversarial) `[AUDIT]`

**Project:** `Projects/RetrievalAndSourceCorpus/` · **Auditor:** Claude (Opus 4.8, ResearchTeam
`@reference-manager` + `@technical-validator` + `@adversarial` + `@conflict-auditor` roles) ·
**Date:** 2026-09-07 · **Protocol:** `docs/citation-claim-audit-protocol.md`

**Binding ceiling:** *WELL-FORMED ≠ RESOLVED.* Detection + escalation, not certification. A special
risk here is the **BUILT-vs-PLANNED** boundary — a retrieval subsystem partly built, partly
stub/plan-stage — so Dimension B also asks: *does any component claim a capability is built when it is
a stub or a plan?*

Scope: `00`–`05` + `references/bibliography.bib`.

---

## Layer 1 — mechanical detector

- **Initial:** 6 `DEFECT[REFURL]` in `01`'s reference list (line-wrapped entries).
- **Remediation:** all 10 entries rewritten to single lines ending in their URL/DOI; `lewis2020rag`'s
  `[VERIFIED-VIA-SEARCH …]` parenthetical moved before the URL so the line still ends in the link.
  Only `01` carries a `## References` section (the other components are `[INTERNAL]` path-grounded).
- **Final:** `DEFECT: 0 | NEEDS-REVIEW: 9`. **GATE PASSED.**

## Layer 2 — Round 1 (baseline)

### Dimension A — citation integrity
- 9 external `.bib` keys: 8 confirmed **verbatim** in the pool (`SecurityPOLA`, `LLMAgentStrategies`,
  `LeanProofNarration`); 1 new — `lewis2020rag` (canonical RAG, arXiv 2005.11401), added under
  **VERIFIED-VIA-SEARCH 2026-09-07** (dblp + NeurIPS proceedings + Meta AI landing; direct arXiv fetch
  network-blocked), flagged UNVERIFIED-for-body in entry/STATUS/§05. 8 INTERNAL `baseagent_*` entries
  carry repo-path locators (no `[LINK]` defect). No entry invented.

### Dimension B — claim & BUILT/PLANNED integrity (spot-checked against disk)

| Claim (doc) | Cited locus | Disk check | Verdict |
|---|---|---|---|
| FIVE retrieval surfaces; 3 agentteams-visible, 4–5 researchteam-own (lit library, source corpus) (02) | `docs/retrieval-surfaces.md`:1–12 | exact | ✔ |
| `memory-index.json` carries vector runtime fields (02,04) | `.github/agents/references/memory-index.json` | `vector_runtime_mode`/`vector_model_id`/`vector_dim`/`index_build_id` present | ✔ |
| CorpusSmokeTest has extract/quality/vector manifests as on-disk proof (03) | `Projects/CorpusSmokeTest/references/corpus/*.json` | 3 manifests present | ✔ |
| On-the-fly profile is optional, "NOT the corpus-of-record," runs counter to the corpus design law (00,03) | `docs/on-the-fly-retrieval-profile.md`:1–10 | exact framing | ✔ |
| F-CODEIDX handoff + integration plan exist; integration steps plan-stage (04) | `docs/code-api-vector-index-integration-handoff.md`, `code-index-integration-plan.md` | both present | ✔ |
| External-retrieval quality gate exists (03) | `.github/agents/references/external-retrieval-quality-gate.reference.md` | present | ✔ |

**BUILT/PLANNED check:** `05` carries an explicit BUILT/PLANNED/NOT-BUILT ledger — source corpus #5
BUILT (CorpusSmokeTest proof); literature library built but demonstrated on a **sibling** repo, not
baseAgent-locally; F-CODEIDX consumed as an upstream dependency with researchteam integration steps
**plan-stage**; the on-the-fly fetch→embed→query half and the dense-over-code layer documented as
**stubs, NOT built**. No capability is claimed built beyond its evidence.

**C-4 discipline:** retrieved content is foregrounded as inert DATA / indirect-injection surface
throughout, with the quality gate and the news-perspective Reported/Contested attributed-and-dated
overlay cited.

## Layer 2 — Round 2 (adversarial)

**Premise:** *assume a stub or plan is dressed up as a shipped capability — find it.*

- **Attack 1 — "the retrieval system does RAG."** `00`/`01` state the opposite: baseAgent's indexes are
  **navigation-only** and deliberately do **not** auto-inject a retrieved passage as evidence
  (contrasted against `lewis2020rag`). No overclaim.
- **Attack 2 — literature library claimed running in baseAgent.** `05` flags it as demonstrated on the
  sibling repo, not baseAgent-local. Honest.
- **Attack 3 — `lewis2020rag` passed as primary-read.** Labeled VERIFIED-VIA-SEARCH, body not read.
  Honest.
- **Round 2 vs Round 1 diff:** convergence-clean.

---

## Residual `UNVERIFIED` (disclosed; non-load-bearing)
1. `lewis2020rag` — metadata VERIFIED-VIA-SEARCH; body not primary-fetched (network-blocked). Do not
   quote beyond its thesis without human confirmation.
2. Literature-library capability demonstrated on a sibling repo, not re-run in baseAgent this session.
3. On-the-fly fetch→embed→query and dense-over-code layers are documented stubs, NOT built.
4. LingoFriend `b6579ad` and installed `agentteams.research.*` module source not read this session;
   claims about them copied from their baseAgent source-of-record docs.

## Verdict
- **Layer 1:** PASS (0 DEFECT). **Layer 2:** no unresolved `CU`/`FU`/`AE`; convergence-clean; no
  stub/plan misrepresented as built.
- **Status: COMPILE-READY**, subject to the four disclosed `UNVERIFIED` residuals (none load-bearing).
