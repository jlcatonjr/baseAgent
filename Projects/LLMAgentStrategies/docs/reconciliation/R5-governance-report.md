# R5 — Governance report (Lean proofs as artifact of record; record the R2 decision)

**Item:** R5 of `Projects/RECONCILIATION-AgenticCapital-LLMAgentStrategies.md`.
**Date:** 2026-09-03 · **Author:** Claude (Opus 4.8). **Status:** report → (audit) → plan.

## 1. Domain reviewed
- Governance tooling: `scripts/claude_researchteam_bridge.sh citation-audit <project>`,
  `docs/citation-claim-audit-protocol.md` (the 2-fold audit), `scripts/{append_signed_decision,
  verify_decision_signing,check_citation_integrity,branch_merged_audit}.*`.
- `Projects/AgenticCapital/lean/` — proofs (artifact of record), `*_MANIFEST.md` theorem inventories,
  `ZITAudit.lean` (`#print axioms` acceptance audit), pinned `lean-toolchain` + `lakefile.toml`.
- `Projects/DistributedGeneticAlgorithms/00-README.md` — the model for a "audited-for-well-formedness, NOT
  compiled; network-gated novelty pass owed" status banner.
- CLAUDE.md working rules: keep claims source-traceable; no fabricated references; the citation/claim audit
  is fail-closed before compilation; a clean audit = WELL-FORMED, not proof of non-fabrication.

## 2. Findings
- **F-R5.1 — The R2 decision has no recorded home.** The reconciliation report recommends recording the
  institution decision "where both projects can see it"; R1's glossary is the natural registry, but it
  currently states the *terms*, not the *decision*. Governance gap: a chosen institution (CDA now, Axis-2
  next, call-auction only-if) must be written as a dated decision, or the projects will re-litigate it.
- **F-R5.2 — AgenticCapital lacks a status banner and a build-provenance note.** Unlike DGA's explicit
  "audited-for-well-formedness / network-gated pass owed" banner, AgenticCapital has no top-of-project
  status line stating that the proofs are the artifact of record, the pinned toolchain, the axiom envelope
  (`{propext, Classical.choice, Quot.sound}`), and the **open items** (`count_optimality` open; attribution
  fence undischarged). These are stated inside `lean/README.md` but not surfaced as a governance banner.
- **F-R5.3 — "Keep the Lean proofs as artifact of record" implies a no-paraphrase-drift rule.** The risk is
  a future prose deliverable restating a theorem in a way that diverges from the Lean. Governance remedy: a
  short doctrine line ("theorem statements are cited from the Lean by name; prose must not restate a
  theorem's content as an independent claim") plus a re-`lake build`/`#print axioms` check before any
  compiled AgenticCapital deliverable — the proof analogue of the citation audit.
- **F-R5.4 — The reconciliation deliverables need the standard audit before any *compilation*.** The R2–R5
  reports, plans, and metaplan cite repo files, not external literature, so the mechanical citation-audit is
  low-stakes here; but any claim that imports external sources (e.g. GD/ZIP citations added for R3) must go
  through `@reference-manager` + the 2-fold audit before a compiled deliverable — and those are
  network-gated (this sandbox has no egress), i.e. operator-OOB.
- **F-R5.5 — No fabricated references introduced.** R3's proposed GD/ZIP controls name real, foundational
  strategies (Gjerstad & Dickhaut 1998; Cliff & Bruten 1997), but they are **not yet in any bibliography**;
  governance requires they be verified/added by `@reference-manager` before appearing in a compiled doc, not
  merely asserted in code comments. (R3 F-R3.6 also adds Smith's convergence coefficient α — Smith 1962 — as
  the discriminating metric; same bibliography-pending discipline applies.)
- **F-R5.6 — Placement governance for these reconciliation artifacts (per adversarial).** The R2–R5 reports
  and the forthcoming plans/metaplan sit under `Projects/LLMAgentStrategies/docs/reconciliation/` — i.e.
  *inside one of the two projects being reconciled*, which is the same visibility asymmetry F-R5.1 warns
  about, one level up. Resolution: this is acceptable **as working provenance** (the operator designated that
  folder), provided the *neutral, cross-project* artifacts stay top-level and are the cited source of record —
  the parent `Projects/RECONCILIATION-AgenticCapital-LLMAgentStrategies.md`, the
  `Projects/GLOSSARY-market-and-llm-experiments.md`, and the **R2 decision registry** (F-R5.1) all live at
  `Projects/` root, neutral to both. A `@navigator` placement check should confirm this split before
  compilation.
- **F-R5.7 — Rule-9 is satisfied at the master level (stated for the record).** This multi-step build owes a
  Rule-9 plan + step CSV; they exist at `tmp/by-week/2026-W36/reconciliation-rollout.{plan.md,steps.csv}`
  (the master artifact) — the per-item reports' "report → audit → plan" headers roll up to it. Governance
  note only; no gap.

## 3. Recommended remediation (feeds the R5 plan)
1. **Record the R2 decision** as a dated entry in a "Decisions" section of the top-level, neutral glossary
   (`Projects/GLOSSARY-market-and-llm-experiments.md`) once R2's audit settles it — the single source both
   projects cite (keeps the decision out of either project's silo, per F-R5.6).
2. **Add a governance/status banner to AgenticCapital** (top of `lean/README.md` or a new
   `AgenticCapital/STATUS.md`): artifact-of-record statement, pinned toolchain, axiom envelope, open items
   (`count_optimality`, attribution fence), and the no-paraphrase-drift doctrine.
3. **Adopt a proof-integrity check** analogous to the citation audit: before any compiled AgenticCapital
   deliverable, re-run `lake build` + `ZITAudit`'s `#print axioms` and confirm the envelope; record the
   result. (Build is heavy — `lake exe cache get` fetches GBs — so this is an operator/CI step, flagged OOB
   in this sandbox.)
4. **Bibliography discipline for R3's controls:** log GD/ZIP as `@reference-manager`-pending; do not cite
   them in a compiled deliverable until verified (network-gated, OOB).
5. **Standard closeouts:** Rule-8 conflict-auditor after each multi-file change; Rule-10 daily summary at
   session close; citation-audit before any project is marked compile-ready.
