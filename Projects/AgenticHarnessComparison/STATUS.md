# STATUS — Agentic Harness Comparison

**Project:** `Projects/AgenticHarnessComparison/`
**Created:** 2026-09-03 · **Author:** Claude (Opus 4.8, ResearchTeam roles), on operator request
**Plan of record:** `tmp/by-week/2026-W36/agentic-harness-comparison.plan.md` (+ `.steps.csv`)

## Purpose

A source-grounded, feature-parity comparison of **agentteams** against external **agentic harnesses
and multi-agent systems**, along four dimensions:

1. **Security**
2. **Division of labor**
3. **Structured coordination**
4. **Other agentteams features worthy of comparison** (anti-fabrication audit; living/generated
   agent infrastructure; cross-framework portability; memory/code retrieval; provenance).

Plus a symmetry axis added after the `@adversarial` audit — **D5**, where each surveyed system
nominates ≥1 capability agentteams lacks a column for — so the comparison is not purely
agentteams-shaped. See `00-topic-scoping-and-research-plan.md` §3.

## Phase status

| Phase | Deliverable | State | Gate |
|-------|-------------|-------|------|
| 0 Scope | `00-topic-scoping-and-research-plan.md` | **DONE** | `@adversarial` ✔ (folded) + `@conflict-auditor` ✔ (clean) |
| 1 Baseline | `01-agentteams-feature-inventory.md` | **DONE** | `[INTERNAL]` path-grounded ✔ (incl. D1.10 emitter, D1.11 privilege, D4.8 eval-suite); conflict-auditor ✔ |
| — Refs | `references/bibliography.bib` | **VERIFIED** | 11 external entries fetched 2026-09-03; labels applied; `ag2_repo` relabelled DOCS |
| — Roadmap | `references/roadmap.md` | **DRAFT** | — |
| 2 Lit review | `02-literature-review.md` | **DONE — audit-passed** | 5 dossiers fetched; `@reference-manager` fail-closed (2 blockers fixed) |
| 3 Analysis | `03-comparative-analysis.md` | **DONE — audit-revised** | `@adversarial` re-audit folded (NE/ND re-score); citation audit passed |
| 4 Conclusion | `04-conclusion-and-executive-summary.md` | **DONE** | fail-closed compile gate cleared |
| 5 Combined stack | `05-baseagent-agentteams-combined-stack.md` | **DONE** | `@adversarial` (designed-posture caveats folded) + `@reference-manager` PASS |
| 6 Usage guide | `06-usage-decision-guide.md` | **DONE** | agentteams-alone vs baseAgent+agentteams decision framework; audits PASS |

## Binding discipline (see plan §3)

- **Well-formed is not resolved.** No external framework was characterized from memory; every
  external claim was verified against official docs fetched 2026-09-03 (or marked UNVERIFIED in
  `02-literature-review.md` §8 and excluded from load-bearing use).
- **Internal claims are path-grounded.** Every agentteams-feature claim cites a repo file on disk
  (`[INTERNAL]`, source of record).
- **Fail-closed compilation.** Unresolved citation/claim findings block compilation.

## Corrections log

- **2026-09-03 (operator-flagged).** The Phase-3/4 D1d "OS sandbox" finding wrongly scored agentteams
  as Absent/delegated. Corrected: agentteams ships a **generative OS-confinement emitter** (new
  inventory row **D1.10**) that emits sandbox config for the **Claude and Goose** provider namespaces,
  which the host harness enforces — with caveats (host-enforced, macOS-only Goose, no pinnable tag,
  enforcement-unverified). D1d re-scored **ND→host**. Re-audited by `@conflict-auditor` (PASS; no
  over-correction). Plan: `tmp/by-week/2026-W36/ahc-sandbox-correction.{plan.md,steps.csv}`.

## Cross-project relationships

- **Reuses** `Projects/SecurityPOLA/` (POLA / object-capability / agent-privilege literature) for
  Dimension 1 rather than redoing it.
- **References** `Projects/CapabilityArchitecture/` (confinement architecture spec); does not
  duplicate it.
