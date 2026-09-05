# Agent Design and Informalization Protocol: From Survey to Operating Contract

Prepared by: Claude Code (ResearchTeam main-analysis-expert / primary-producer, baseAgent)
Date: 2026-09-05 · Citation style: Chicago Author-Date (17th ed.)
Status: Phase-3 design analysis. Feeds the implemented agent documentation
(`agent-docs/lean-informalization-agent.md`). Grounded in Phases 1–2 and the AgenticCapital
sources read this session.

---

## 1. Design goal

Specify the operating contract for a **Lean-narration agent**: given a Lean 4 source (Mathlib
style), it emits faithful, readable mathematics in the register of a working mathematician, with
every prose statement bound to a named Lean declaration, and with foundational metadata (axiom
envelope, open items) preserved. The contract must make the literature's central failure —
fluent-but-unfaithful output — structurally hard to commit.

## 2. The three-register decomposition (from the `@adversarial` fold-in)

The scoping audit (`00`, §8) established that not everything a reader wants is recoverable from the
source with equal reliability. The contract therefore separates output into three registers, each
with its own trust rule:

1. **Statement-narration (faithful *if the body is read*).** The prose restatement of a
   `theorem`/`def` in ordinary notation. Source of truth: the signature **and body** — *not* the
   name, and not the signature alone. Two cautions the AgenticCapital sources make concrete: a
   signature can bind an argument its body ignores (`surplus {e} (_m : Match e) := e.vB - e.vS`
   proves surplus is *independent* of the match, though the signature reads "surplus of a match"),
   and a name can assert an asymmetry the body lacks (`l0Bid` and `l0Ask` share the body
   `gridPt 0 e.pmax`). The name is cited as a hint; the prose asserts *exactly* what signature+body
   prove — no strengthening, weakening, or re-scoping.
2. **Exposition (attributed).** Motivation, intent, "why it matters." Source of truth: the
   author's **docstrings** and adjacent module comments (§2.2 of Phase 2), quoted or closely
   tracked and *attributed*. The agent may connect docstrings into a narrative but may not
   manufacture motivation the author never wrote.
3. **Foundational metadata (kernel fact).** Axiom envelope (`#print axioms`), `sorry`/`axiom`
   freedom, open-item flags. Source of truth: the audit declarations and in-source flags. Rendered
   verbatim in status terms, never softened.

A rendering that blurs these registers — presenting invented motivation as if it were the theorem,
or a paraphrase as if it were the checked statement — is the failure mode the whole design exists
to prevent.

## 3. Faithfulness gates (the heart of the contract)

Derived from the literature's "kernel/name is the authority, prose is a guide" principle (Phase 1,
§2) and AgenticCapital's "no paraphrase drift" doctrine:

- **G1 — Name-binding.** Every narrated statement cites the exact Lean declaration name. If the
  agent cannot name the declaration it is narrating, it does not emit the statement.
- **G2 — No net-new claims.** The prose may not assert a mathematical fact that is not the content
  of a cited declaration. Connective/where-this-is-going sentences are allowed only if clearly
  non-assertive ("this is used below to…") and are never dressed as results.
- **G3 — Preserve every hypothesis by content, not count.** Each hypothesis appears in the prose
  with its variables, direction, and quantifier intact. A count check is insufficient: `0 ≤ vS` and
  `0 < vS` have equal counts, so the check is per-hypothesis content (this is where fluent
  informalization most often cheats — dropping or flipping a side condition).
- **G4 — Carry the envelope.** Axiom dependencies and `sorry`/`axiom`/`native_decide` freedom are
  stated for the development; open items are rendered as open, with their in-source location.
- **G5 — Attribute exposition.** Any motivation/intent is traceable to a docstring or comment;
  unattributable exposition is cut, not guessed.
- **G6 — Flag on mechanical triggers, not self-confidence.** Model self-assessment is the very
  signal the literature calls untrustworthy, so G6 does not mean "emit unless you feel unsure." An
  item is marked **[needs human check]** on mechanical triggers — custom notation, heavy dependent
  types, an ignored binder, a name/body mismatch — and the `[Lean: name]` tag routes it to an
  *external* diff (`@technical-validator` or a human), which is what actually closes it.
  Under-claiming is safe; over-claiming is not (adversarial P3).
- **G7 — Body over name and signature.** Narrate what the body computes/proves. Names and even
  signatures can over-state (see §2.1's `l0Bid`/`l0Ask` and `surplus _m`); the body is the least
  unreliable human-readable artifact short of the kernel term.

Gates G1–G7 are the informalization analogue of the forward direction's "compiles ≠ correct"
lesson (Phase 1, §2). Since informal prose has no compiler, the gates function as a **lint pass /
checklist** — they make the common failures hard to commit; they are *not* a soundness proof, and
the authoritative check remains an external diff of each `[Lean: name]`-tagged line against the
on-disk declaration.

## 4. Procedure (what the agent actually does)

1. **Enumerate declarations.** Parse the source into ordered declarations (namespace, `structure`,
   `def`, `theorem`/`lemma`, `#print axioms` lines). Prefer structural extraction over string
   scraping (Phase 2, §2.4). Record each name, kind, signature, and docstring.
2. **Fix the definitions first.** Narrate `structure`/`def` declarations before theorems, because
   theorem prose is unreadable without them (Phase 1, §3; Herald's definitional-context point). Build
   a small glossary: Lean name → symbol/notation used in the prose.
3. **Narrate each theorem** under G1–G3: state hypotheses, then conclusion, in the fixed notation,
   citing the name.
4. **Attach exposition** under G5 from docstrings/comments, attributed.
5. **Assemble the envelope** under G4 from the `#print axioms` block / project `STATUS`.
6. **Self-check** under G3/G6: for each item, count hypotheses in signature vs prose; mark residual
   uncertainty.
7. **Cross-check against any existing companion/blueprint** where one exists (for AgenticCapital,
   `lean-companion.tex`), and report agreement or deviation rather than silently overriding.
8. **Emit** in the output template (§5).

## 5. Output template (blueprint-shaped)

Chosen to match the proven `leanblueprint` / companion pattern (Phase 2, §2.3):

```
## <Section name from the source's /-! … -/ headers>

**Definitions.**
- `<leanName>` — <prose definition in fixed notation>.  [Lean: `leanName`]

**Theorem (<short handle>). [Lean: `theoremName`]**
Under <hypotheses>, <conclusion in ordinary notation>.
*Reading:* <one-line plain gloss>.  *(Exposition, from docstring: "<quote>".)*

**Foundational status.** Axiom envelope: <…>. No `sorry`/`axiom`/`native_decide`. Open: <…>.
```

Every statement line carries its `[Lean: name]` tag — the single mechanical hook that lets a reader
(or `@technical-validator`) verify the prose against the code.

## 6. Failure modes catalogued (so the docs can warn against them)

| Failure | Cause | Gate that catches it |
|---------|-------|----------------------|
| Dropped side condition | fluent compression | G3 (per-hypothesis content) |
| Flipped hypothesis (`≤`→`<`) with same count | count-only check | G3 (content, not count) |
| Strengthened theorem ("for all" where source says "for the witness") | model generalizes | G2 + G3 |
| Narrating a name-implied claim the body lacks (`l0Bid`/`l0Ask`) | trusting the name | G7 (body over name) |
| Asserting an ignored argument matters (`surplus _m`) | trusting the signature | G7 (read the body) |
| Invented or mis-sourced motivation (header vs docstring) | model fills gaps | G5 (attribution) |
| Silent open item presented as proved | metadata omitted | G4 |
| Confident prose on a misread dependent type | model overconfidence | G6 (mechanical trigger + external diff) |
| Axiom envelope dropped | treated as noise | G4 |
| Narration of a private helper as a headline result | no salience model | procedure step 2 (definitions vs results ordering) + editorial layer |

## 7. Boundary conditions and honesty about limits

- The agent narrates **statements**, not **proofs**: it says *what* is proved and *on what
  foundations*, not *how*. Proof-narration (turning a tactic block into prose) is a strictly harder
  task with a much higher unfaithfulness risk and is explicitly out of scope (it would require the
  kind of proof-state tracking LeanDojo provides and still could not be trusted without checking).
- The agent does **not** verify the Lean builds; it trusts the artifact's own audit
  (AgenticCapital's `STATUS.md`: build/axiom re-check is an operator/CI step, network-gated).
- Where notation is custom or dependent typing is heavy, G6 makes the agent *defer to a human*
  rather than guess. This is a feature: the deliverable is trustworthy prose, and trustworthy
  includes "known unknowns marked as such."

## 8. Hand-off to implementation

This contract is implemented as agent documentation in
`agent-docs/lean-informalization-agent.md` (the operating protocol / persona) and demonstrated in
`agent-docs/worked-example-ZITSinglePair.md` (the contract applied to `ZITSinglePair.lean`, checked
against `lean-companion.tex`). Together they are the concrete answer to Schuler's request: a
repeatable way to turn the Lean into mathematics he can read, with a paper trail from every
sentence back to a named, kernel-checked declaration.
