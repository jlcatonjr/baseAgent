# Tooling and Field-Guide Landscape: The Bridges Between Lean and Readable Mathematics

Prepared by: Claude Code (ResearchTeam main-analysis-expert / primary-producer, baseAgent)
Date: 2026-09-05 · Citation style: Chicago Author-Date (17th ed.)
Status: Phase-2 draft. Tool facts are grounded in repositories/pages read this session (§6).

---

## 1. The claim of this phase

Before any LLM is invoked, the Lean ecosystem already encodes most of a development's *meaning* in
machine-readable, community-standardized ways. A narration agent that ignores them re-derives
(and risks corrupting) information that is sitting in the source for free. This phase inventories
those bridges and states what each one gives the agent.

## 2. The bridges, and what each delivers

### 2.1 Systematic naming — meaning is (largely) in the name

Mathlib's naming convention is a deliberate, dictionary-backed encoding: mathematical symbols map
to English words in the identifier, and the name *describes the conclusion*
(leanprover-community naming guide, read this session):

- Logic: `∨`→`or`, `∧`→`and`, `→`→`of`/`imp`, `¬`→`not`.
- Sets: `∈`→`mem`, `∪`→`union`, `∩`→`inter`.
- Algebra: `+`→`add`, `*`→`mul`, `^`→`pow`, `•`→`smul`.
- Order: `≤`→`le`, `<`→`lt`, `⊔`→`sup`, `⊓`→`inf`.

Hypotheses are appended with `of` in order: `A → B → C` becomes `C_of_A_of_B`; directional variants
are disambiguated (`add_le_add_left` vs `add_le_add_right`). The community "relies on descriptive
names rather than formal docstrings for encoding mathematical content" (naming guide, read this
session). **Consequence for the agent:** a Mathlib-style name is a high-quality *cross-check* on
prose — if the narration of `surplusNonNeg` does not say "surplus is nonnegative," the narration is
wrong — but it is a hint, not an authority. The kernel never checks names, and a name can mislead:
in the AgenticCapital sources `l0Bid` and `l0Ask` carry asymmetric names but share the body
`gridPt 0 e.pmax`. So the agent uses the name to *catch* prose errors, and the signature+body to
*fix* the content (this is why Phase 3's gate G7 puts body over name). Most names in the
development do read as their content — `valuationChain`, `realizedSurplusNonNeg`, `FSD_inverted`,
`l0NegWitness` — which is what makes the cross-check useful.

### 2.2 Docstrings and `doc-gen4` — the author's own prose, rendered

`doc-gen4` (leanprover) generates HTML documentation "in the same style as the mathlib
documentation"; its only requirement is that the target library builds, and it emits a browsable
`doc/index.html` (doc-gen4 README, read this session). It surfaces the `/-- … -/` docstrings the
author already wrote next to each declaration. **Consequence for the agent:** docstrings are the
*author's own* informal intent and are the highest-trust source of exposition (as opposed to
statement-narration, which comes from the signature+body). The AgenticCapital sources are richly
commented (e.g., the *module header* of `ZITSinglePair.lean` — the `/-! … -/` block at lines 7–9,
not the `Match` docstring — states that "Settled L3 trades carry their own crossing and
admissibility evidence, so an uncertified settled trade cannot be constructed"). The agent should
*quote and attribute to the exact source* (module header vs a specific declaration's docstring are
different provenances), not paraphrase them into new claims — mis-attributing a header sentence to a
docstring is itself a G5 faithfulness error.

### 2.3 Blueprints (`leanblueprint`) — the reference design for formal/informal linkage

`leanblueprint` (Patrick Massot, 2020– ) is a plasTeX plugin that maintains a LaTeX "blueprint"
whose statements are explicitly linked to Lean declarations (leanblueprint repo, read this
session). Its macros are the crux:

- `\lean{decl}` — bind a LaTeX theorem/definition to a Lean declaration by name.
- `\leanok` — mark content as fully formalized.
- `\uses{labels}` — declare dependencies, which drive an auto-generated dependency graph whose
  nodes are color-coded by formalization status (green proved, blue in-progress, orange
  not-ready).

It underpins large efforts (Fermat's Last Theorem, Polynomial Freiman–Ruzsa, prime number theorem).
**Consequence for the agent:** leanblueprint is the *proven human-facing pattern* for exactly
Schuler's problem — mathematics in ordinary LaTeX, every statement carrying the Lean name that
certifies it, plus an explicit dependency structure. The narration agent's output template (Phase
3) is deliberately blueprint-shaped: statement in prose + `\lean`-style name citation + dependency
notes. The AgenticCapital `lean-companion.tex` is essentially a hand-authored blueprint-note; the
agent generalizes it.

### 2.4 Interaction / extraction toolkits (`LeanDojo`) — structure without the prover

`LeanDojo` (Yang et al. 2023) extracts ASTs and proof states from Lean/Mathlib and enables
programmatic interaction, with fine-grained premise annotations (Yang et al. 2023, abstract read
this session). A narration agent does not need the proving loop, but the *extraction* capability is
the mechanical backbone that lets it enumerate declarations, read signatures, and resolve premise
names rather than string-scraping the file.

### 2.5 Verso — Lean-native document authoring

Verso is a platform for writing documents, books, and websites *in Lean* (Verso, read this
session), so exposition and code can live in one checked artifact. **Consequence for the agent:**
Verso is the target worth aspiring to for *durable* output — narration that is itself part of a
buildable artifact — though this project's deliverable stops at Markdown/LaTeX-note grain.

### 2.6 Annotated datasets (`Herald`, `ProofNet`) — priors, not oracles

Herald (Gao et al. 2024) and ProofNet (Azerbayev et al. 2023) provide *examples* of formal↔informal
pairs. They are useful as **style priors** (what good informalization reads like) but are not a
substitute for per-declaration faithfulness on a specific development: neither has ever seen the
AgenticCapital sources, so their value here is register and phrasing, not content.

## 3. Comparative map — what to lean on, in order

| Bridge | Trust level for the agent | Gives | Fabrication risk |
|--------|---------------------------|-------|------------------|
| Signature + Mathlib naming | Highest (mechanical) | The precise statement | Very low — cross-checkable |
| Author docstrings (`doc-gen4`) | High (author's intent) | Motivation/exposition | Low if quoted, high if paraphrased |
| Blueprint linkage (`leanblueprint`) | Highest (pattern of record) | Prose ↔ name ↔ dependency | Low — name binds prose |
| `#print axioms` audit | Highest (kernel fact) | Foundational envelope | Very low |
| Extraction (`LeanDojo`) | Mechanical | Declaration enumeration/premises | N/A (structure only) |
| Datasets (Herald/ProofNet) | Style prior only | Register/phrasing | High if treated as content |
| Bare LLM generation | Lowest | Fluent draft | Highest — must be gated |

The ordering is the operating instruction for Phase 3: **prefer the mechanical/authored bridges;
use LLM generation only to phrase what those bridges already fix, never to supply content they do
not.**

## 4. What is genuinely missing (the project's niche)

None of these tools produces, on demand, a *faithful reading of an arbitrary in-repo Lean
development for a mathematician*, with a contract that forbids added claims. `doc-gen4` renders
docstrings but does not narrate statements into prose; `leanblueprint` requires an author to write
the prose by hand; datasets are static. The narration agent fills that gap by *composing* these
bridges under a faithfulness contract — which is Phase 3.

## 5. Note on the existing AgenticCapital artifact

`lean-companion.tex` already does, by hand, what §2.3 describes: prose statements with Lean names
cited beside each theorem, plus the axiom-envelope box. It is the existence proof that the pattern
works for this development, and the ground truth against which the agent's worked example (Phase 3
implementation) is checked. The agent's contribution is turning that one-off into a repeatable,
contract-governed procedure.

## 6. Sources read this session

- doc-gen4 (github.com/leanprover/doc-gen4, README) — read.
- leanblueprint (github.com/PatrickMassot/leanblueprint) — read.
- Mathlib naming conventions (leanprover-community.github.io/contribute/naming.html) — read.
- Verso (lean-lang.org / project pages) — read at description level.
- Yang et al. 2023, LeanDojo (arXiv:2306.15626) — abstract read.
- Gao et al. 2024, Herald (arXiv:2410.10878); Azerbayev et al. 2023, ProofNet (arXiv:2302.12433) —
  abstract/search level (see `01-literature-review.md` §5).
