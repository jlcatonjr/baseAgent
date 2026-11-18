# AgenticCapital — status & governance (artifact of record)

**Date:** 2026-09-03 · Added per reconciliation **R5** (`Projects/LLMAgentStrategies/docs/reconciliation/R5-governance-report.md`).

## Artifact of record
The **Lean sources** in `lean/` are the artifact of record. Every claim in `HARNESS_ALIGNMENT.md`,
`lean/README.md`, and `docs/lean-companion.{tex,pdf}` cites a **named, machine-checked theorem**; the code,
not the prose or the PDF, is the source of truth.

## Build provenance (pinned)
- **Toolchain:** pinned in `lean/lean-toolchain` + `lean/lakefile.toml`; **Lean and Mathlib v4.34.1** (Mathlib `d13f23b`),
  since Kevin's D9 decision of 2026-10-06. It was v4.32.1 until then; the per-module manifests record their own toolchain.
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
Verified and in `references/bibliography.bib` (2026-09-29): Smith (1982; https://doi.org/10.1111/j.1465-7295.1982.tb01149.x), Gode & Sunder (1993), Gjerstad &
Dickhaut (1998; https://doi.org/10.1006/game.1997.0576). Still **`@reference-manager`-pending**, and to be verified and added before appearing in any
compiled deliverable: Cliff & Bruten (ZIP, 1997) and Smith (1962, convergence coefficient α).

## Integration with baseAgent (2026-09-29)
Kevin's Experiment 1 is merged. The harness items (tag `harness-a12-v1`), `models/cda/` (Kevin's CDA,
strategies and a call market), the Hayek information treatments and the WASM `cda`/`call` worlds are on
`main`. The plans, evidence pointers and open decisions are in `integration/`. Start at
`integration/00-metaplan.md`; the open decisions are in `integration/P0-decisions-packet.md`.

## Related projects
`Projects/RECONCILIATION-AgenticCapital-LLMAgentStrategies.md` (overlap analysis),
`Projects/GLOSSARY-market-and-llm-experiments.md` (shared terms + the R2 institution decision),
`Projects/DistributedGeneticAlgorithms/` (the simulated counterpart).
Statistics methods: `Statistics/AGENTICSTATS.md` (the agenticStats package, via the `stats` extra).
