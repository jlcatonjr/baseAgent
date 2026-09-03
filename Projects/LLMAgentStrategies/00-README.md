# LLMAgentStrategies — families of LLM-agent strategies and paths into baseAgent's canonical models

Prepared by: Claude Code (researchteam literature-review-expert / primary-producer role, baseAgent)
Date: 2026-09-01
Citation style: Chicago Author-Date (17th edition)
Scope: (1) a review of why baseAgent's current LLM-agent tier is thin; (2) an arXiv-grounded taxonomy
of the *families of strategies* that LLM agents and agent-with-LLM-harness designs make testable; and
(3) concrete, POLA-safe integration paths for the three canonical models (Schelling, Sugarscape,
ZI-traders).

---

## Why this Project exists (the operator's prompt)

Last night's live and deterministic testing of the LLM-agent tier was **underwhelming in usage**. This
Project explains *why* (the LLM was wired in at its thinnest possible altitude), surveys — expansively,
from recent arXiv work — what richer integrations the field has demonstrated, and recommends the best
paths to bring those into our own models without breaking the capability-security boundary that is
baseAgent's reason for existing.

---

## Verification status (read first — binding)

- **Fact verification: PASS (source existence + attribution).** Every load-bearing external source was
  resolved on **2026-09-01** against its **arXiv abstract page** (`arxiv.org/abs/<id>`), with the
  Gode–Sunder (1993) zero-intelligence paper confirmed via the **CrossRef REST API** (DOI
  `10.1086/261868`). Each entry is stamped `ARXIV-VERIFIED` or `XREF-VERIFIED` in
  `references/bibliography.bib`, with the venue where the abstract page states one (ACL, NeurIPS,
  ICLR, *Science Advances*, ICML position track).
- **The governing discipline (carried from every baseAgent review): well-formed is not resolved.** A
  resolving arXiv id establishes that a paper *exists and says roughly what its abstract claims* —
  never that it supports the *specific* claim a citation attaches to it. Numeric results quoted from a
  paper's abstract (e.g. GovSim's "<54% survival," the conventions paper's tipping points) are
  attributed at abstract altitude and labelled as the paper's *reported* finding, not independently
  reproduced here.
- **The empirical spine is our own, and it is honest about its limits.** The three headline results
  this Project builds on — Schelling *positive*, Sugarscape *null*, ZI-traders *negative* — are
  baseAgent's own deterministic-oracle + tiny-live-LLM experiments from 2026-08-31
  (`tmp/by-week/2026-W36/llm-input-richness-findings.md`, cited as *[INTERNAL]*), not claims imported
  from the literature. Their caveats (oracle ≠ real model; Arm-2 under-powered) are carried forward
  verbatim, not sanded off.
- **Source-type labels:** *[PRIMARY]* = peer-reviewed paper; *[PREPRINT]* = arXiv preprint with no
  peer-reviewed venue confirmed this session; *[SURVEY]* = survey/review/position; *[SOFTWARE-PAPER]*
  = a paper describing a released library; *[INTERNAL]* = baseAgent document (path is source of
  record).

---

## Document map

| File | Purpose |
|------|---------|
| `00-README.md` | This file — scope, verification banner, doc map, headline diagnosis. |
| `01-strategy-families-review.md` | The arXiv-grounded review: why our tier is thin, and a taxonomy of thirteen strategy families across four groups (single-call policy → stateful harness → multi-agent society → framework patterns), each tied to its literature and to which canonical model it fits. |
| `02-canonical-model-integration-paths.md` | The integration plan: per-model (Schelling / Sugarscape / ZI-traders) seams, a five-stage roadmap, the trust-boundary invariant that must survive every stage, and the instrumentation (degradation guard) that makes each model a controlled experiment. |
| `references/bibliography.bib` | Chicago author-date bibliography; per-entry verification stamp. |

---

## Related projects (reconciliation R1)

This Project studies *how an LLM plugs into* baseAgent's canonical models and *how to falsify* that it
helped. Two sibling projects study the **market itself as an evolutionary process** and share objects with
this one — see `Projects/RECONCILIATION-AgenticCapital-LLMAgentStrategies.md` for the full overlap analysis
and `Projects/GLOSSARY-market-and-llm-experiments.md` for shared terms:

- **`Projects/AgenticCapital/`** — a machine-checked (Lean) ZIT *call-auction with entry/exit*. It supplies
  a theory-derived **null** (the carrying-capacity ceiling) and calibration drills for the ZI model that
  feed this Project's S4 protocol (`04-…`). ⚠️ Two cautions the glossary fixes: (1) its market is a **call
  auction with an evolutionary layer**, *not* the CDA `models/zi_traders.py` this Project's §2.3 targets;
  (2) its ceiling is a **theory-null**, *not* S4's gate-3b **informed control** — a real non-LLM smart
  trader for that slot is still owed.
- **`Projects/DistributedGeneticAlgorithms/`** — the same evolutionary-market idea by *simulation* on
  Sugarscape (`models/sugarscape*.py`); the S1/S3/S10/S2 tiers this Project defines are built there.

## Headline diagnosis (one paragraph)

baseAgent's LLM tier currently uses the LLM as an **index-picker**: the model enumerates a legal option
set (Schelling's empty cells, Sugarscape's move candidates, a ZI-trader's no-loss price range) and the
LLM returns one integer index, fail-closing to the deterministic rule on any bad answer
(`augment/llm_choice.py`, *[INTERNAL]*). That design is correct and secure — it is exactly the
capability-bounded seam baseAgent is built to enforce — but it exercises none of what makes LLM agents
interesting in the literature: **memory, reflection, planning, persona-heterogeneity, communication,
negotiation, or learning-without-weights** (Park et al. 2023; Shinn et al. 2023; Piatti et al. 2024).
Worse, our own testing showed that even where richer *input* is available (Schelling), a cheap live
model failed to *utilize* it — richer prompts doubled the fail-closed fallback rate (baseAgent 2026,
*[INTERNAL]*). The path forward is therefore not simply "more state in the prompt" — that same testing
warns richer prompts on a cheap model *raise* the failure rate — but **raising the altitude of the
*decision*** the LLM is asked to make (personas, memory, reflection, planning), *together with* the two
conditions that make a raised decision usable: constrained/structured output and a model capable enough
to use it. Throughout, the model — not the LLM — remains the authority on the final action's legality
(Invariant I of `02-canonical-model-integration-paths.md` §1).
