# Topic Scoping and Research Plan

**Project:** Axtell Firm-Formation Model — positioning literature review for a forthcoming
article on an agent-harness, multi-language, capability-secured, formally-grounded implementation.
**Deliverable class:** Selective, gap-arguing positioning review (not an exhaustive survey).
**Ground-truth corpus:** `references/bibliography.bib` (25 verified entries: 24 literature references + 1 formal-artifact reference for Schuler's development),
`agent-docs/results/axtell-emergent-findings.md` (model results),
`agent-docs/lean-informalization-axtell.md` (formal-foundations material),
`agent-docs/schuler-source/SPEC.md` and `SPEC_ADDENDUM_AXTELL.md` (model definition).

---

## 1. Motivation and framing

Robert Axtell's agent-based model of endogenous firm formation is one of the most-cited
demonstrations that heavy-tailed firm-size distributions and perpetual organizational churn can
emerge from local, boundedly-rational effort and mobility decisions rather than from an assumed
equilibrium. The forthcoming article documents a fresh implementation of that model with four
properties no prior implementation combines: it is (i) **multi-language** (a Python oracle validated
against ENDO.js / C / Rust ports), (ii) **object-capability-secured** under the principle of least
authority (POLA), (iii) **formally grounded** (a Lean 4 development that machine-checks the
continuous best-response and fixed-group-Nash layer), and (iv) **agent-harness-oriented** (a
capability-flag scaffold in which the original Axtell dynamics are recovered exactly when all
extensions are off).

This positioning review establishes what the surrounding literature does and does not already
provide, so the article can argue its contribution precisely rather than by assertion.

## 2. Research questions

- **RQ1 (mechanism & lineage).** What exactly does the Axtell firm model claim, on what primitives,
  and what is the verifiable publication status of its foundational statement?
- **RQ2 (empirical anchoring).** How does the model's headline output — a right-skewed firm-size
  distribution and free-riding-driven decline of large firms — relate to the empirical firm-size and
  firm-growth-rate distribution literature, and where does the bare baseline fail to reproduce a
  documented regularity?
- **RQ3 (successors & method).** How have later heterogeneous-agent macro models and agent-based
  modeling (ABM) methodology used the Axtell firm model, including as a benchmark for new
  computational techniques?
- **RQ4 (formal foundations).** What does a formal (Lean 4) treatment of the model actually prove,
  and — stated honestly — what does it leave unproved or make conditional?
- **RQ5 (the gap).** Taken together, what capability does the surrounding literature leave open that
  the forthcoming article fills?

## 3. Scope, inclusion, and exclusion criteria

**Included.** (a) Axtell's own statements of the firm model and directly adjacent firm-size work;
(b) the canonical firm-size / firm-growth distribution literature the model is measured against;
(c) heterogeneous-agent / complexity-macro successors and ABM-methodology papers that use the Axtell
firm model as a reference point; (d) the project's own Lean formalization as informalized in
`agent-docs/lean-informalization-axtell.md`.

**Inclusion rule (fail-closed, Constitutional Rule 5).** Only the verified keys in
`references/bibliography.bib` (24 literature references + the Schuler formal-artifact entry) may be cited. No citation is introduced that is not already verified
there. Model-behavior claims trace to `agent-docs/results/axtell-emergent-findings.md`; formal claims
trace to `agent-docs/lean-informalization-axtell.md` (cited as `schuler2026agenticaxtell`); model
definitions trace to the `schuler-source` SPEC files.

**Excluded.** Exhaustive coverage of industrial-organization firm theory; empirical panels not in the
corpus; any work whose Axtell relevance cannot be confirmed from its own reference list (e.g.
`jaraiz2025darwinian`, retained only with an explicit relevance caveat).

## 4. Factual-integrity constraints (honored throughout)

1. **Axtell's firm paper is a working paper, not a journal article.** "The Emergence of Firms in a
   Population of Agents" (`axtell1999emergence`) is a Santa Fe Institute / Brookings CSED working
   paper. No peer-reviewed journal publication of it is verified. Any claim that it "was later
   published" must be marked as unverifiable.
2. **The Lean proofs bind the continuous baseline only.** They constrain the continuous,
   deterministic best-response structure. The stochastic finite-population simulation and its
   emergent results are **not** machine-checked. Nonlinear fixed-group Nash existence in Lean is
   **conditional on an assumed Brouwer principle**, not discharged from Mathlib
   (`agent-docs/lean-informalization-axtell.md`; `schuler2026agenticaxtell`).
3. **An honest negative result.** The baseline reproduces the right-skewed firm-size distribution and
   free-riding, but does **not** reproduce the Stanley/Amaral size–variance growth scaling in the bare
   baseline (`agent-docs/results/axtell-emergent-findings.md`, §4).

## 5. The four workstreams

**Workstream A — The model and its working-paper lineage.** Reconstruct the Axtell firm mechanism
from the SPEC files and situate `axtell1999emergence` in the author's own trajectory: the empirical
Zipf finding for U.S. firm sizes (`axtell2001zipf`), the firm-size survey working paper
(`axtell2007firmsizes`), the large-scale U.S. private-sector model (`axtell2016selforganize`), the
labor-flow-network study (`guerrero2013laborflow`), and the founding ABM statement
(`epstein1996growing`). Deliverable: the mechanism exposition and lineage subsection of the review.

**Workstream B — Empirical firm-size and growth-rate distributions.** Assemble the yardstick against
which the model's outputs are read: skew-distribution generative accounts (`simon1955skew`,
`ijiri1977skew`), the Gibrat's-law reassessment (`sutton1997gibrat`), the size–variance growth
scaling results (`stanley1996scaling`, `amaral1997scaling1`, `buldyrev1997scaling2`), the
growth-rate-distribution characterization (`bottazzi2006explaining`), the power-law and
granular-fluctuations program (`gabaix1999zipf`, `gabaix2009powerlaws`, `gabaix2011granular`), and the
lognormal all-cities counterpoint (`eeckhout2004gibrat`). Deliverable: the empirical-anchoring
subsection, including the honest negative result on size–variance scaling.

**Workstream C — Successors and ABM methodology using Axtell as a benchmark.** Cover the
heterogeneous-interacting-agent macro program (`delligatti2005newapproach`,
`delligatti2006creditnetwork`), the Schumpeter-meeting-Keynes evolutionary-growth model
(`dosi2010schumpeter`), the ABM-methodology framing (`tesfatsion2006ace`, `arthur1999complexity`), and
— most directly — automatic differentiation of ABMs, which explicitly benchmarks on Axtell's firm
model (`querabofarull2025autodiff`). Note the `jaraiz2025darwinian` relevance caveat. Deliverable: the
successors-and-methodology subsection.

**Workstream D — The Lean formal-foundations strand.** Embed the informalization's key results —
best-response existence, linear closed-form and small-group Nash via Banach contraction, the
conditional-Brouwer nonlinear existence step, the linear-instability (free-riding) results, and the
exact semantic-recovery theorems — each carried with its honesty caveat. Deliverable: the Formal
Foundations (Lean) subsection, sourced from `agent-docs/lean-informalization-axtell.md`
(`schuler2026agenticaxtell`).

## 6. Authority-source plan

Every entry in `references/bibliography.bib` was verified against an authoritative source before use,
consistent with the project authority hierarchy: CrossRef DOI confirmation for journal articles
(`gabaix1999zipf`, `stanley1996scaling`, `bottazzi2006explaining`, and others); Science/PubMed
indexing for `axtell2001zipf`; SSRN posted-content DOI for `axtell2007firmsizes`; RePEc + JSTOR for
`sutton1997gibrat`; arXiv abstracts for the 2025 preprints (`querabofarull2025autodiff`,
`jaraiz2025darwinian`); library-catalogue verification for the books (`ijiri1977skew`,
`epstein1996growing`); author-hosted PDF plus Semantic Scholar for `axtell2016selforganize`; and
direct raw-file retrieval at a pinned commit for the formal artifact (`schuler2026agenticaxtell`). No
source outside this verified set is admitted. Where verification could not establish a claim
(notably any journal publication of `axtell1999emergence`), the review states the limitation rather
than asserting the claim.

## 7. Deliverables and sequencing

1. `00-topic-scoping-and-research-plan.md` (this document).
2. `01-literature-review.md` — the primary deliverable; four-stratum positioning review closing with
   the gap argument and a Chicago References section.
3. `02-article-outline.md` — thesis, section skeleton, and the placement of the model results and the
   Lean semantic-contract map.

Downstream handoffs: `@technical-validator` (verify `[Lean: name]` tags and the working-paper status
claim), `@reference-manager` (any future citation additions), `@conflict-auditor` (post-session
consistency), and `@work-summarizer` on plan completion.
