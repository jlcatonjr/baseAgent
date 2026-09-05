# LeanProofNarration — status & governance

**Date:** 2026-09-05 · Requested by John Schuler (via James Caton).
**Plan:** `tmp/by-week/2026-W36/lean-proof-narration.{plan.md,steps.csv}`.

## Purpose
Grounded survey of formal→informal translation ("informalization") for Lean 4, plus **agent
documentation** for a reusable Lean-narration agent that turns Lean sources into faithful,
readable mathematics. Direct response to Schuler's question about the AgenticCapital Lean.

## Deliverables (this project)
- `00-topic-scoping-and-research-plan.md` — scope, RQ, definitions, adversarial fold-in.
- `01-literature-review.md` — autoformalization ↔ informalization; the faithfulness problem.
- `02-tooling-and-field-guide-landscape.md` — doc-gen4, leanblueprint, LeanDojo, Verso, naming.
- `03-agent-design-and-informalization-protocol.md` — the operating contract (gates G1–G6).
- `04-conclusion-and-executive-summary.md` — executive summary + direct answer.
- `references/bibliography.bib`, this `STATUS.md`.
- `agent-docs/lean-informalization-agent.md` — the implemented agent documentation.
- `agent-docs/worked-example-ZITSinglePair.md` — contract applied; cross-checked vs companion.

## Evidence discipline (Rule 5)
- Sources cited only at the level actually read this session. `.bib` stamps: VERIFIED-ABSTRACT (3
  entries: Wu 2022, Yang 2023 LeanDojo, Gao 2024 Herald), SEARCH-LEVEL (2 entries: Azerbayev 2023
  ProofNet, Jiang 2022 DSP — `@reference-manager`-pending full read), TOOL-PAGE (leanblueprint,
  doc-gen4, Verso, Mathlib naming).
- The `agentteams[research]` runtime extra is NOT installed in the active interpreter
  (`python -c "import agentteams.research"` fails); survey used WebSearch/WebFetch directly.
- **Before any compiled deliverable:** run `bash scripts/claude_researchteam_bridge.sh
  citation-audit LeanProofNarration`; `@reference-manager` confirms the two SEARCH-LEVEL entries;
  the doubled semantic audit (`docs/citation-claim-audit-protocol.md`) clears.

## Doctrine inherited from AgenticCapital
- **No paraphrase drift.** Every narrated statement cites a named Lean declaration; prose must not
  restate a theorem as an independent claim that could drift from the code. This project
  *operationalizes* that doctrine as gates G1–G6 (`03-…`).
- **Kernel/name is the authority, prose is a guide** (from the autoformalization literature).

## Open items (stated, not hidden)
- The worked example covers `ZITSinglePair.lean` only; the other three waves
  (`ZITProfitWealth`, `ZITEntryCapacity`, `ZITCallAuction`) are not yet narrated by the agent.
- The agent narrates statements + foundations, **not** proof internals (out of scope).
- Two references at SEARCH-LEVEL pending `@reference-manager` confirmation.
- No Lean build was run (network/compute-gated; operator/CI per AgenticCapital `STATUS.md`); the
  narration trusts that project's `#print axioms` audit.

## Related projects
- `Projects/AgenticCapital/` — the Lean development being narrated; `docs/lean-companion.tex` is
  the hand-authored ground truth the worked example is checked against.
