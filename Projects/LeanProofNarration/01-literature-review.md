# Literature Review: Autoformalization, Informalization, and the Faithfulness Problem

Prepared by: Claude Code (ResearchTeam literature-review-expert / primary-producer, baseAgent)
Date: 2026-09-05 · Citation style: Chicago Author-Date (17th ed.)
Status: Phase-1 draft. Every external claim is grounded in a source read this session; see §5 and
`references/bibliography.bib`. Where a claim rests on abstract/search-level reading rather than a
full-text pass, it is marked **[abstract-level]**.

---

## 1. The two directions, and which one Schuler is asking about

Formal mathematics research is dominated by **autoformalization** — translating natural-language
mathematics *into* a proof assistant — because that direction feeds two hungry consumers: neural
theorem provers (more formal data) and verification (more formalized theorems). Wu et al. (2022)
established the modern framing: large language models can translate a nontrivial share of
competition problems into formal specifications (about one quarter of the problems into
Isabelle/HOL in their study), and the autoformalized theorems, used as training data, raised a
neural prover's success rate on the miniF2F benchmark (Wu et al. 2022, abstract read this session).

Schuler's request is the **reverse** direction: he has the formal artifact and wants the
mathematics. In the literature this is called **informalization**, **autoinformalization**, or
**back-translation**. It is real and studied, but overwhelmingly as an *instrument of the forward
direction* rather than as a first-class deliverable:

- **Back-translation for data.** ProofNet (Azerbayev et al. 2023) introduced *distilled
  back-translation* as one of its two statement-autoformalization methods — i.e., generating
  informal statements from formal ones precisely to bootstrap the formal → informal → formal loop.
  ProofNet's 371 problems each pair a formal Lean statement with a natural-language statement and a
  natural-language proof, drawn from undergraduate analysis, algebra, and topology
  (Azerbayev et al. 2023, **[search-level]**).
- **Annotation at Mathlib scale.** Herald (Gao et al. 2024) builds a natural-language-annotated
  Lean 4 dataset by *translating the Mathlib4 corpus into natural language*, using a dual
  augmentation strategy (tactic-based and informal-based) over a Lean 4 analyzer. This is
  informalization applied at library scale; the resulting translator is then used for the forward
  task, reporting 93.2% Pass@128 on miniF2F-test statement formalization (Gao et al. 2024, abstract
  read this session).

The asymmetry matters for this project: because informalization is usually a *means*, its output
is evaluated by whether it helps the forward pipeline, **not** by whether a human can trust it as a
standalone statement of the mathematics. Schuler wants exactly the standalone, trustable rendering
— the use case the literature under-serves. That gap is the reason for an explicit agent contract
rather than an off-the-shelf model.

## 2. Why "just ask the model" is the wrong contract: the faithfulness problem

The through-line of the autoformalization literature is that fluent output and faithful output are
different things, and the gap is the hard part.

- **Sketches, not trust.** Jiang et al. (2022), *Draft, Sketch, and Prove* (DSP), maps informal
  proofs to formal proof *sketches* and then uses an automated prover to discharge the sub-goals —
  the informal layer *guides* search but the **kernel remains the arbiter of truth** (Jiang et al.
  2022, **[abstract-level]**). The design lesson generalizes to the reverse direction: informal
  text is a navigational aid, never the authority.
- **Evaluation is about faithfulness, not compilation.** Multiple 2024–2026 works in the retrieved
  set frame the open problem as *faithful* statement formalization and *reliable evaluation* —
  i.e., a formalization can compile and still mean the wrong thing, so "it type-checks" is not
  "it is correct" (retrieved titles on faithful NL→Lean statement formalization and reliable
  evaluation/benchmarks for statement autoformalization, **[search-level]**). The mirror-image risk
  for informalization is sharper still: informal prose has **no compiler at all**, so nothing
  mechanical catches an unfaithful rendering. The only defense is procedural.

For a formal → informal agent this yields a hard design principle: **the model may generate the
prose, but it may not be the judge of the prose's correctness.** The judge must be the formal
statement itself, cited by name, so a human (or a second checker) can compare the two. This is the
same discipline the AgenticCapital `STATUS.md` already imposes internally under the name "no
paraphrase drift."

## 3. Faithfulness has a positive residue the reader must keep visible

Formal developments carry metadata that ordinary math prose usually suppresses, and which is part
of "the actual math" for a development like AgenticCapital:

- **Axiom envelope.** What a Lean proof depends on (`propext`, `Classical.choice`, `Quot.sound`,
  or nothing) is a real mathematical fact about the proof's foundations; the AgenticCapital audit
  (`ZITAudit.lean`) reports exactly this. A faithful narration states it rather than dropping it.
- **Open items.** A development often ships with named results *flagged open* (AgenticCapital's
  `count_optimality`). A faithful narration must render the open status, not launder it into a
  completed theorem.
- **Definitional scaffolding.** Lean statements lean on definitions (`gridPt`, `surplus`, `FSDom`)
  whose meaning must be stated for the theorem to be readable at all. Herald's tactic-based +
  informal-based dual strategy exists precisely because a bare statement is often unreadable
  without its surrounding definitional context (Gao et al. 2024).

So faithful informalization is not "compress the code into English." It is "state the definitions,
state each theorem in ordinary notation, cite the Lean name, and carry the foundational metadata,
adding no claim the kernel did not check."

## 4. What the research direction implies for a *reading* agent (as opposed to a proving agent)

The bulk of the tooling literature (LeanDojo: Yang et al. 2023; premise retrieval; ReProver) is
built to help models *prove*. A reading agent inherits two things from it and discards the rest:

1. **Programmatic access to structure is available.** LeanDojo extracts ASTs, proof states, and
   premise annotations from Lean and Mathlib (98,734 theorems in its benchmark) and enables
   programmatic interaction (Yang et al. 2023, abstract read this session). A narration agent does
   not need the proving machinery, but it benefits from the same idea: parse the *declarations,
   signatures, and docstrings* rather than treating the file as opaque text — the structure is
   what makes faithful, per-declaration narration possible.
2. **Names are systematic hints, to be confirmed against the body.** Because Lean names follow a
   convention (see the field guide, Phase 2), a name is a strong *prior* on a declaration's meaning
   — but it is not itself checked by the kernel, and it can mislead (in the AgenticCapital sources,
   `l0Bid` and `l0Ask` share one body despite the asymmetric names). So a name is a hint requiring
   body-level confirmation, not a guaranteed statement; what makes narration cheap is that the
   *signature and body* are locally readable, with the name as a cross-check.

## 5. Sources and reading level (honesty about verification)

| Source | Read this session | Level |
|--------|-------------------|-------|
| Wu et al. 2022, Autoformalization with LLMs (arXiv:2205.12615) | yes (WebFetch abstract) | abstract |
| Yang et al. 2023, LeanDojo (arXiv:2306.15626) | yes (WebFetch abstract) | abstract |
| Gao et al. 2024, Herald (arXiv:2410.10878) | yes (WebFetch abstract) | abstract |
| Azerbayev et al. 2023, ProofNet (arXiv:2302.12433) | search-summary | abstract/search |
| Jiang et al. 2022, Draft Sketch and Prove (arXiv:2210.12283) | search-summary | abstract/search |

**Verification caveat (Rule 5).** Abstract-level and search-level claims above are marked as such;
none is presented as a full-text finding. Before any *compiled* deliverable built on this review,
`@reference-manager` must confirm the two search-level entries against their abstracts, and any
quantitative figure repeated downstream must be traced to the abstract that supports it. No figure
in this review is invented: each is attributed to a source read to at least the level shown.

## 6. Synthesis → what Phase 2 and Phase 3 must supply

- The reverse direction is real but *evaluated for the wrong purpose* (helping forward pipelines),
  so we cannot borrow an evaluation of "is this readable and trustworthy for a human." We must
  specify that standard ourselves (Phase 3 contract).
- The dominant, transferable lesson is **the kernel/name is the authority, the prose is a guide** —
  never invert that. (Phase 3 faithfulness gates.)
- Faithful narration must carry definitions, axiom envelopes, and open-item status as first-class
  content, not omit them. (Phase 3 output template.)
- The Lean ecosystem already has *non-LLM* bridges — doc generators, blueprints, naming discipline
  — that encode much of the meaning mechanically and cheaply; a good agent *stands on* these rather
  than replacing them. (Phase 2.)
