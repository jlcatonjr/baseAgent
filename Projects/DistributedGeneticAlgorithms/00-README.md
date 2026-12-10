# Distributed Genetic Algorithms — Research Project (Scaffold)

**Status:** IN PROGRESS — audited offline, NOT yet compiled (2026-09-02). Literature review + formal
specification + bibliography (21 grounded entries). **Offline verification done:** mechanical
citation audit clean (`citation-audit DistributedGeneticAlgorithms` → 0 defects, WELL-FORMED); every
high-stakes quote corpus-verified verbatim (earlier 2-fold pass); page anchors corrected; internal
cross-references consistent. **Network-gated (NOT done — this sandbox has no egress):** live DOI/arXiv
re-resolution of the bibliography and the external-literature *novelty* positioning (see doc 03's
verification-status note) — a `@reference-manager` pass on a networked machine is required before the
project is "compile-ready." So this is audited-for-well-formedness, NOT released/compiled.
The reference implementation is complete through **Stage C3** — the Basic heuristic breed,
herding/crossover, and breed-switching by mutation — built and tested in `models/sugarscape.py` +
`models/sugarscape_agents.py` + `models/sugarscape_genetics.py`; the LLM-integration tiers (S4/S10/S3/
S1/S2) are in `augment/validity.py` + `models/sugarscape_control.py` + those files (see
`Projects/LLMAgentStrategies/`).
**Author:** Claude (Opus 4.8), on operator request.
**Relationship to code:** grounds and is grounded by the baseAgent Sugarscape *distributed-GA tier*
(`models/sugarscape.py` + `models/sugarscape_agents.py` + `models/sugarscape_genetics.py`, Stages
C1–C3) and its status review
(`Projects/ABMComputation/02-sugarscape-development-status.md`).

> ⚠️ **Anti-fabrication (Constitutional Rule 5).** This scaffold lists *seed* sources that physically
> exist in the research corpus (verifiable by filename), but assigns **no DOIs, pages, or claim
> attributions**. Turning it into a compiled deliverable requires the `@reference-manager` +
> `agentteams[research]` toolchain to verify every entry and the 2-fold citation/claim audit
> (`docs/citation-claim-audit-protocol.md`) before compilation. A clean audit means WELL-FORMED, not
> proof of support.

---

## Related projects (reconciliation R1)

The market-as-evolution idea studied here by *simulation* is treated by *machine-checked proof* in
`Projects/AgenticCapital/` (a ZIT call-auction with entry/exit; carrying capacity, Alchian selection) and
is the substrate for the LLM-integration + validity work in `Projects/LLMAgentStrategies/`. See
`Projects/RECONCILIATION-AgenticCapital-LLMAgentStrategies.md` and
`Projects/GLOSSARY-market-and-llm-experiments.md` for the shared terms (evolutionary layer, selection,
theory-null vs informed control).

---

## 1. Purpose

Develop a source-grounded research treatment of the **market process as a distributed genetic
algorithm** — the conception in Johnson, Caton, Miljkovic & Rayamajhee, *The Market Algorithm as
Distributed Genetic Algorithm* — and connect it to a running, POLA-clean reference implementation on
baseAgent.

The core claim under study: a competitive market, populated by boundedly-rational heuristic agents,
implements the three operators of a genetic algorithm **without any central optimizer**:

| GA operator | Market mechanism | Where in the model |
|-------------|------------------|--------------------|
| **Selection** | Market exit — firms that cannot cover consumption die | agent death on a negative good |
| **Mutation** | Trait deviation (rate `r`) during asexual firm reproduction | `mutate_continuous`, `_reproduce` |
| **Crossover** | **Herding** — copy traits of the fittest trade partner met (rate `k`) | Stage C2 (`_herd`, `apply_crossover`) |

Fitness is not an external objective function: it is emergent (survival + reproduction), and the
"landscape" is a dynamic, coevolving NK-style landscape whose structure is revealed only by running
the market (Kauffman & Levin's metaphor, generalized past a prestated `K`).

## 2. Research questions

1. **Fidelity.** Under what mapping is "the market is a genetic algorithm" a precise claim rather than
   a metaphor? Which GA guarantees (schema theorem, convergence) survive the move to a *distributed,
   coevolving, dynamic-landscape* setting, and which do not?
2. **Rationality gap.** How closely do heuristic ("Basic", reservation-ratio `γ`) agents approximate
   neoclassically-rational ("Optimizer", MRS) agents in aggregate efficiency, and at what cost in
   computation/time? (The paper reports Basics only modestly less productive.)
3. **Search vs. convergence.** How do the mutation rate `r` and herding/crossover jointly govern the
   explore/exploit balance, and does `r` self-regulate (rising during search, falling at convergence)?
4. **Macro interpretation.** Is capital growth with wealth-per-capital dynamics (TFP `A = Y/K`) a
   sound emergent fitness measure, and how does it relate to Solow-Swan with endogenous `A`?

## 3. Planned deliverables

- `01-literature-review.md` — evolutionary economics (Alchian; Nelson & Winter; Dosi), the market-
  process/knowledge tradition (Hayek; Bowles-Kirman-Sethi), GA/EA foundations (Holland; De Jong;
  genetic-algorithm surveys), NK landscapes (Kauffman & Levin; Kauffman & Johnsen), and ACE exchange
  baselines (Gode & Sunder; Axtell). With verified BibTeX in `references/bibliography.bib`.
- `02-formal-specification.md` — a precise statement of the operators, agent breeds (Optimizer/Basic),
  trade/price rules, reproduction rule `R_i = θ_i·ε_i`, mutation `eq.(4)`, and herding, cross-checked
  against the authors' reference implementation.
- `03-implementation-and-experiments.md` — the baseAgent Stage C1–C3 tier as the experimental vehicle;
  determinism, conservation, and the Optimizer-vs-Basic efficiency comparison.

## 4. Seed sources (corpus-present; metadata UNVERIFIED here)

Anchor: **Johnson, Caton, Miljkovic & Rayamajhee — *The Market Algorithm as Distributed Genetic
Algorithm*** (working paper; corpus text at
`researchRepositories/.../corpus/text/johnson-et-al-the-market-algorithm-as-genetic-algorithm.jsonl`).
Authors' reference model: `github.com/zacharyejohnson/Academics/tree/main/Sugarscape`.

Corpus PDFs relevant to the four themes (present in
`researchRepositories/SocialScienceHumanities/Projects/sources/`):

- **Evolutionary economics / selection:** *Alchian — Evolution, Uncertainty, and Economic Theory*;
  Nelson & Winter (evolutionary theory); *Dosi and Roventini*; Cimoli & Dosi.
- **Market process / knowledge:** *Bowles, Kirman & Sethi — Friedrich Hayek and the Market Algorithm*;
  *Hayek — Competition as a Discovery Procedure*; *Caton — Hayek and the Machines*.
- **GA / EA foundations:** *1985 — Genetic Algorithms and Their Applications*; *Booker, Goldberg &
  Holland — Classifier Systems and Genetic Algorithms*.
- **ACE exchange baselines:** *Axtell — EXCHANGE*; *Axtell — firms*; *Axtell et al. 1996*; Epstein &
  Axtell, *Growing Artificial Societies* (1996).

(Kauffman & Levin 1987; Kauffman & Johnsen 1991; Gode & Sunder 1993; De Jong 2006; Dopfer, Foster &
Potts 2004 are cited by the paper and are to be located/verified during the literature review.)

## 5. Next actions

1. `@reference-manager` + `agentteams[research]`: resolve and verify BibTeX for the seed set; build
   `references/bibliography.bib`.
2. `@literature-review-expert` → `@primary-producer`: draft `01-literature-review.md`.
3. Run the 2-fold citation/claim audit before any compile (Rule 6, fail-closed).
