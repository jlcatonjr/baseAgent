# AgenticCapital — status & governance (artifact of record)

**Date:** 2026-09-03 · Added per reconciliation **R5** (`Projects/LLMAgentStrategies/docs/reconciliation/R5-governance-report.md`).

## Artifact of record
The **Lean sources** in `lean/` are the artifact of record. Every claim in `HARNESS_ALIGNMENT.md`,
`lean/README.md`, and `docs/lean-companion.{tex,pdf}` cites a **named, machine-checked theorem**; the code,
not the prose or the PDF, is the source of truth.

## Build provenance (pinned)
- **Toolchain:** pinned in `lean/lean-toolchain` + `lean/lakefile.toml`; **Mathlib v4.32.1**.
- **Axiom envelope:** the accepted proofs sit within `{propext, Classical.choice, Quot.sound}` (two lemmas
  need only `{propext, Quot.sound}`; one is axiom-free). **No `sorry`, no `axiom` declarations, no
  `native_decide`, no `unsafe`.** ("No axiom" means no axiom *declarations* — not axiom-free.)
- **Acceptance audit:** `lean/AgenticCapital/ZITAudit.lean` runs `#print axioms` on the accepted results.

## Open items (stated, not hidden)
- **A2b `count_optimality`** — the universal greedy cardinality bound — is **open**, flagged in-source at
  its intended location (A2a + the three exchange lemmas are in place).
- **Attribution fence** — the concrete call-auction profit vector is *aggregate-faithful but not
  individually-faithful*; an **identity-preserving profit map is required before any selection-grain result**
  is built on `callAuction` (or mirrored by a harness). Every delivered theorem is aggregate-grain and
  unaffected.
- **A3 witness** is a *book-grain* example only (cost 7 admits no admissible ask in `{2,4,6}`).

## Doctrine — no paraphrase drift
Theorem statements are **cited from the Lean by name**; prose in any deliverable must not restate a
theorem's content as an independent claim that could drift from the code. Before any **compiled**
AgenticCapital deliverable, re-run the proof-integrity check: `cd lean && lake exe cache get && lake build
AgenticCapital`, then `ZITAudit`'s `#print axioms`, and confirm the envelope above. **(Operator/CI step —
the cache fetch downloads GBs; not runnable in the egress-restricted dev sandbox.)**

## Bibliography discipline
External strategies/metrics named for the harness work — Gjerstad & Dickhaut (1998), Cliff & Bruten
(ZIP, 1997), Smith (1962, convergence coefficient α) — are **`@reference-manager`-pending** and must be
verified/added before appearing in any compiled deliverable (network-gated; operator-OOB).

## Related projects
`Projects/RECONCILIATION-AgenticCapital-LLMAgentStrategies.md` (overlap analysis),
`Projects/GLOSSARY-market-and-llm-experiments.md` (shared terms + the R2 institution decision),
`Projects/DistributedGeneticAlgorithms/` (the simulated counterpart).
