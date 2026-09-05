# Conclusion and Executive Summary

Prepared by: Claude Code (ResearchTeam conclusion-expert / primary-producer, baseAgent)
Date: 2026-09-05 · Citation style: Chicago Author-Date (17th ed.)

---

## Executive summary

John Schuler asked whether AI can turn the AgenticCapital Lean code into mathematics he can read,
and whether that already exists in the repo. **Both halves have an answer.** It *does* exist — the
hand-written companion `Projects/AgenticCapital/docs/lean-companion.{tex,pdf}` states every theorem
in ordinary notation with the Lean names cited. What did **not** exist is a repeatable,
agent-driven, trust-governed way to produce such a reading for *any* Lean development. This project
supplies it.

The work has two products:

1. **A grounded research project** (`Projects/LeanProofNarration/`, this directory) surveying the
   field of formal↔informal translation and the Lean ecosystem's human-readable bridges.
2. **Agent documentation** (`agent-docs/`) — an operating contract for a Lean-narration agent plus
   a worked example applied to `ZITSinglePair.lean` — which is the concrete deliverable Schuler can
   use and reuse.

## What the survey established

- **Direction.** Schuler's request is *informalization* (formal → natural language), the reverse of
  the heavily studied *autoformalization* (Wu et al. 2022). Informalization is real but studied
  mostly as an *instrument* of the forward pipeline (back-translation in ProofNet, Azerbayev et al.
  2023; Mathlib-scale annotation in Herald, Gao et al. 2024), not as a standalone,
  human-trustable deliverable — which is exactly the use case here.
- **Core risk.** The field's through-line is that *fluent ≠ faithful*: a rendering can read
  beautifully and still assert the wrong theorem, and informal prose — unlike a formal statement —
  has no compiler to catch it. Draft-Sketch-Prove (Jiang et al. 2022) encodes the transferable
  principle: informal text guides, the kernel judges.
- **Existing bridges.** The Lean ecosystem already encodes meaning mechanically — systematic
  Mathlib naming (a name *is* a compressed faithful statement), author docstrings via `doc-gen4`,
  and above all `leanblueprint` (Massot), the proven pattern of prose linked to Lean declarations
  by name with a dependency graph. A good agent *composes* these under a faithfulness contract
  rather than replacing them with raw generation.

## What the agent contract does

The design (`03-…`) turns those lessons into six faithfulness gates — name-binding, no net-new
claims, preserve every hypothesis, carry the axiom envelope, attribute all exposition, and flag the
uncertain rather than guess — plus a three-register split (statement-narration / exposition /
foundational metadata) so invented motivation can never masquerade as a checked theorem. Output is
blueprint-shaped: every prose statement carries a `[Lean: name]` tag, giving a reader or
`@technical-validator` a one-step path to verify the prose against the code. The agent narrates
*statements and foundations*, not proofs (proof-narration is a harder, lower-trust task, explicitly
out of scope).

## The direct answer to Schuler

- **Yes**, AI can turn the Lean into readable math, and the way to do it *trustably* is the
  contract in `agent-docs/lean-informalization-agent.md`.
- **Yes, it was already in the repo** — `lean-companion.pdf` — and the worked example
  (`agent-docs/worked-example-ZITSinglePair.md`) reproduces that reading directly from
  `ZITSinglePair.lean` and cross-checks it against the companion, so the two now visibly agree.
- The new capability is that this can be re-run on the next wave (`ZITProfitWealth`,
  `ZITEntryCapacity`, `ZITCallAuction`) or any other Lean source, with the same paper trail from
  each sentence back to a kernel-checked declaration.

## Limits stated plainly

- The agent does not re-verify the Lean build (operator/CI, network-gated per AgenticCapital
  `STATUS.md`); it trusts the artifact's own `#print axioms` audit.
- It renders statements, not proof internals.
- Two literature entries (ProofNet, Draft-Sketch-Prove) are cited at abstract/search level; before
  any *compiled* deliverable, `@reference-manager` verifies them and no downstream figure is used
  beyond the level its source was read.

## Recommended next steps (not executed here)

1. Run the contract over the remaining three AgenticCapital waves to complete a full readable
   companion, agent-generated and cross-checked against `lean-companion.tex`.
2. Consider a `doc-gen4` build so the docstrings render as browsable HTML alongside the narration.
3. If durable, buildable output is wanted, target a Verso or `leanblueprint` artifact so the
   narration lives in a checked document rather than a static Markdown note.
