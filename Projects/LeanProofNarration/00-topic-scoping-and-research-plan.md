# Topic Scoping and Research Plan: Reading Lean as Mathematics — Informalization and a Lean-Narration Agent

Prepared by: Claude Code (ResearchTeam topic-scoping-expert / primary-producer roles, baseAgent)
Requested by: John Schuler (via James Caton), 2026-09-05
Citation style: Chicago Author-Date (17th edition)
Status: **Phase-0 scoping draft.** Binds later phases; itself subject to `@adversarial` and
`@conflict-auditor`. External-framework claims are grounded in sources read this session (§6).

---

## 0. Originating request

> "Can we have AI turn the Lean code into actual math that I can read? Or perhaps this is in the
> repo and I just can't see it."
> — John Schuler, on the AgenticCapital Lean 4 development (`Projects/AgenticCapital/lean/`)

Two facts frame the request:

1. **The math already exists in prose form, but manually.** `Projects/AgenticCapital/docs/
   lean-companion.tex` (compiled to `lean-companion.pdf`) states every theorem in ordinary
   notation with proof sketches. Schuler's second sentence — "perhaps this is in the repo and I
   just can't see it" — is *correct*: it is there, but discoverability and provenance are the
   problem, not existence.
2. **What is missing is the repeatable procedure.** The companion was hand-written for one
   development. There is no documented, agent-driven method to turn *any* Lean source in the org
   into faithful, readable mathematics on demand — and no contract governing how such a rendering
   stays honest to the code.

This project supplies that missing layer: a grounded survey of the field, then **agent
documentation** for a reusable "Lean → readable math" narration agent.

## 1. Research question

> **RQ.** What is the state of the art for translating formal Lean 4 developments into faithful,
> human-readable mathematics ("informalization"), what tooling and practitioner conventions
> already carry that load, and what operating contract must a Lean-narration *agent* satisfy so
> that its prose is trustworthy — i.e., provably tied to the code rather than a plausible-sounding
> drift away from it?

Three sub-questions structure the phases:

- **SQ1 (field).** How does the literature treat the two directions — *autoformalization*
  (NL → formal) and its reverse, *informalization* / *autoinformalization* (formal → NL) — and
  what is known about the reverse direction's central risk, unfaithful but fluent output? (Phase 1)
- **SQ2 (tooling).** Which existing tools and community conventions already bridge Lean to
  readable exposition — documentation generators, literate/blueprint systems, datasets,
  interaction toolkits, naming discipline — and what does each actually deliver? (Phase 2)
- **SQ3 (agent).** Given SQ1–SQ2, what is the operating contract, procedure, and failure-mode
  discipline for a Lean-narration agent, such that the AgenticCapital development (and future
  ones) can be read as mathematics without introducing claims the kernel never checked? (Phase 3)

## 2. Definitions (fix the terms before surveying)

- **Formal proof / development.** Machine-checked source in a proof assistant (here Lean 4 with
  Mathlib), where a statement is accepted only if the kernel validates it. The AgenticCapital
  sources are the reference instance.
- **Autoformalization.** Automatic translation *from* natural-language mathematics *to* a formal
  language (Wu et al. 2022). The dominant research direction, because it feeds theorem-prover
  training and verification.
- **Informalization** (also **autoinformalization**, **back-translation**). The reverse:
  automatic translation *from* formal source *to* natural-language mathematics. This is exactly
  Schuler's request. It is comparatively under-studied as a first-class task, though it appears as
  a *component* of autoformalization pipelines (e.g., back-translation for data augmentation,
  Azerbayev et al. 2023; Gao et al. 2024).
- **Faithfulness.** The property that the informal rendering asserts neither more nor less than
  the formal statement it claims to render. A fluent paraphrase that quietly strengthens,
  weakens, or re-scopes a theorem is *unfaithful*, and is the characteristic failure of
  generative informalization.
- **Narration agent (this project's deliverable).** An LLM-driven agent whose job is to emit
  faithful readable mathematics for a given Lean source, under an explicit contract that binds
  every prose claim to a named Lean declaration.
- **Paraphrase drift.** Restating a theorem's content as an independent prose claim that can
  diverge from the code as either changes. The AgenticCapital `STATUS.md` already names this as a
  doctrine to avoid; this project inherits and operationalizes that doctrine.

## 3. Why this is a research project and not a one-off script

The naive framing — "just prompt an LLM to explain the Lean file" — is precisely the thing the
literature warns against. The reverse direction is easy to do *fluently* and hard to do
*faithfully*: the model will happily produce confident mathematics that the kernel never endorsed.
So the deliverable is not a prompt; it is a **contract** grounded in what the field has learned
about autoformalization's faithfulness problem, and in the conventions (blueprints, naming, doc
generation) that the Lean community already uses to keep informal and formal layers aligned. That
grounding is a survey, hence a research project.

## 4. Scope

**In scope**
- A grounded literature review of autoformalization ↔ informalization and the faithfulness problem.
- A tooling / field-guide landscape of the human-readable bridges in the Lean ecosystem.
- A design analysis yielding an agent operating contract, procedure, and failure-mode list.
- **Agent documentation** implementing that contract, plus one worked example applied to
  `ZITSinglePair.lean` that Schuler can read directly.

**Out of scope**
- Building or shipping an executable informalizer (model, service, or binary). The deliverable is
  *documentation + one worked example*, not a tool release.
- Re-verifying the AgenticCapital Lean build (network/compute-gated; operator-out-of-band per that
  project's `STATUS.md`).
- Autoformalization *into* Lean (the forward direction) except where it informs the reverse.

## 5. Phase plan and deliverables

| Phase | Deliverable | Expert / role |
|------|-------------|---------------|
| 0 | `00-topic-scoping-and-research-plan.md` (this file) | topic-scoping-expert |
| 1 | `01-literature-review.md` | literature-review-expert |
| 2 | `02-tooling-and-field-guide-landscape.md` | main-analysis-expert |
| 3 | `03-agent-design-and-informalization-protocol.md` | main-analysis-expert |
| 4 | `04-conclusion-and-executive-summary.md` | conclusion-expert |
| — | `references/bibliography.bib`, `STATUS.md` | reference-manager |
| impl | `agent-docs/lean-informalization-agent.md`, `agent-docs/worked-example-ZITSinglePair.md` | primary-producer |

## 6. Evidence base (read this session, not from memory)

The following sources were retrieved and read via WebFetch/WebSearch on 2026-09-05 and anchor the
survey. Full bibliographic detail and verification status are in `references/bibliography.bib`.

- Wu, Jiang, Li, Rabe, Staats, Jamnik, Szegedy (2022), *Autoformalization with Large Language
  Models*, arXiv:2205.12615 (NeurIPS 2022) — abstract read.
- Yang, Swope, Gu, Chalamala, Song, Yu, Godil, Prenger, Anandkumar (2023), *LeanDojo: Theorem
  Proving with Retrieval-Augmented Language Models*, arXiv:2306.15626 (NeurIPS 2023) — abstract read.
- Gao, Wang, Jiang, Gao, Qin, Xu, Dong (2024), *Herald: A Natural Language Annotated Lean 4
  Dataset*, arXiv:2410.10878 (ICLR 2025) — abstract read.
- Azerbayev, Piotrowski, et al. (2023), *ProofNet: Autoformalizing and Formally Proving
  Undergraduate-Level Mathematics*, arXiv:2302.12433 — abstract/search-level.
- Jiang, Welleck, Zhou, Li, Liu, Jamnik, Lacroix, Wu, Lample (2022), *Draft, Sketch, and Prove*,
  arXiv:2210.12283 (ICLR 2023) — abstract/search-level.
- leanblueprint (Patrick Massot, 2020– ) — repository read.
- doc-gen4 (leanprover) and Verso (Lean documentation platform) — repositories/pages read.
- Mathlib naming conventions (leanprover-community, contribute/naming.html) — page read.

## 7. Methodological risks and mitigations

1. **Fabricated references (Rule 5).** *Mitigation:* only sources actually retrieved this session
   are cited; each `.bib` entry carries a verification-status stamp; anything not read to the level
   claimed is flagged `@reference-manager`-pending.
2. **Over-claiming that informalization "solves" readability.** The literature says the reverse
   direction is under-evaluated and prone to fluent unfaithfulness. *Mitigation:* the agent
   contract is built around faithfulness gates, not around trusting model fluency (see `@adversarial`
   fold-in, §8).
3. **Self-referential convenience.** The AgenticCapital companion already exists; we must not
   present the agent as novel where it merely re-derives the companion. *Mitigation:* the worked
   example is explicitly cross-checked against `lean-companion.tex`, and agreement/deviation is
   reported, not hidden.

## 8. `@adversarial` fold-in (2026-09-05)

The scoping was passed through the presupposition critic. Findings folded here before Phase 1:

- **P1 — "AI turning Lean into math" presupposes the math is recoverable from the source alone.**
  It is not always: a Lean name + statement fixes *what* is claimed, but the *motivation* and the
  *why-it-matters* often live in docstrings, the blueprint, or the author's head. The agent
  contract must therefore distinguish **statement-narration** (recoverable, faithful by
  construction) from **exposition** (motivation/context, which may draw on docstrings and adjacent
  prose and must be marked as such, never fabricated). Adopted into SQ3 and the Phase-3 contract.
- **P2 — "readable" is reader-relative.** Schuler reads mathematics fluently; a general audience
  does not. The contract fixes the target register as *working-mathematician prose with Lean names
  cited beside each statement* (the register of the existing companion), not lay explanation.
- **P3 — the faithfulness risk is asymmetric.** A missing nuance is recoverable by reading the
  code; an *added* false claim is corrosive because it reads as authoritative. The contract
  therefore prioritizes "never assert what the kernel did not check" over completeness, and makes
  open items / axiom envelopes first-class output, mirroring AgenticCapital's "stated, not hidden"
  doctrine.

These are recorded here as binding constraints on Phases 1–3.
