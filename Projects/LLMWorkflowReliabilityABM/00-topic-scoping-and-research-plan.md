# 00 · Topic Scoping and Research Plan — Reliability of LLMs at Following an Agent-Based-Model Decision Workflow

**Project:** `Projects/LLMWorkflowReliabilityABM/`
**Date:** 2026-09-16 · **Author:** Claude (Opus 4.8, ResearchTeam primary-producer role)
**Status:** DRAFT (audit-ready — foundations only) · **Plan of record:** `tmp/by-week/2026-W38/llm-workflow-reliability-foundations.plan.md` (+ `.steps.csv`)

---

## 1. Purpose and thesis

An agent in an agent-based model (ABM) executes a **fixed decision workflow**: a small, well-specified
rule that maps the agent's scoped observations to a legal action (move to the highest-payoff visible
site; post a price within a budget constraint; join the firm that maximizes utility). This project asks a
narrow, falsifiable question with broad implications:

> **When the ABM's decision rule is handed to a large language model (LLM) as a workflow to follow, how
> reliably does the model follow it — and what makes the difference between reliable and unreliable
> execution?**

The motivating observation is **internal preliminary evidence** produced in the baseAgent repository this
week (see §6; reported strictly as internal, not as published results). Across five canonical ABMs, an
LLM handed an agent's rule follows *comparison / selection* rules well but **collapses toward chance on a
rule that requires arithmetic** (a two-good Cobb-Douglas welfare comparison), and **recovers when the
arithmetic is moved into a deterministic tool** and the model is asked only to select over pre-computed
values. That pattern — *models are unreliable calculators but capable selectors* — is exactly what the
tool-use literature reports for language models in general (Schick et al. 2023). The project's thesis is
therefore that **LLM reliability inside an ABM workflow is governed less by the model's raw "intelligence"
than by how the workflow is decomposed** — specifically, by whether any required computation is delegated
to a tool rather than to the model's own token generation.

## 2. Why this matters

ABMs are increasingly populated by LLM-driven agents rather than fixed rules (Park et al. 2023; Horton,
Filippas, and Manning 2023; Li et al. 2023), at scales where each agent's decision is a separate model
call (Piao et al. 2025). If the substitution of an LLM for a hand-coded rule silently degrades how
faithfully agents execute their prescribed workflow, then the emergent, aggregate results such models are
built to produce (Schelling 1971; Epstein and Axtell 1996) may reflect the LLM's *execution failures*
rather than the *modeled mechanism*. Establishing when LLMs do and do not follow a prescribed agent
workflow is thus a prerequisite for trusting LLM-ABM results — and, symmetrically, a clean, mechanism-rich
testbed for the wider question of LLM **workflow reliability** that coding and autonomous-agent research
studies on messier real-world tasks (Jimenez et al. 2023; Liu et al. 2023; Mialon et al. 2023). The most
directly comparable *measurements* are the instruction/rule-following benchmarks — standardized
instruction-following (Zhou et al. 2023) and agents "follow[ing] domain-specific rules" (Yao et al. 2024)
— and the emerging question of how reliable LLM-driven *simulations* actually are (Huang et al. 2024).

## 3. Research questions

- **RQ1 (reliability profile).** For a fixed ABM decision rule handed to an LLM as a workflow, what is the
  rate of (a) *legal* actions and (b) *rule-consistent* actions, and how does it vary with model tier and
  with the arithmetic vs. comparison content of the rule?
- **RQ2 (tool decomposition).** Does moving a rule's arithmetic into a deterministic tool — so the model
  only selects over pre-computed quantities — recover rule-consistency, and by how much?
- **RQ3 (aggregate consequence).** When agents execute their workflow unreliably, how (if at all) does the
  ABM's emergent outcome deviate from the fixed-rule baseline, and can that deviation be attributed to
  execution failure rather than to a substantive behavioral change?

This foundations document scopes RQ1–RQ3 and the two literature streams that ground them; the empirical
answers are later components.

## 4. Scope

**In scope (this project, foundations phase).**
- The problem framing above and its two-stream literature review (component `01`).
- The verified bibliography (`references/bibliography.bib`).
- A method sketch (§5) referencing the existing baseAgent harness infrastructure as the instrument.

**Out of scope (named, deferred).**
- The full empirical study (calibrated runs, statistics, ablations) — a later component.
- Any claim that LLM-ABM results are valid or invalid in general; we scope to *workflow execution
  fidelity*, one necessary condition among several.
- Prompt-engineering optimization; we study the *decomposition* variable (tool vs. no-tool), not prompt
  tuning.

## 5. Method sketch (instrument already exists)

baseAgent provides a **minimal agent harness** across five ABMs (Sugarscape single-good and exchange,
Schelling, ZI-traders, Axtell firms): a per-agent seam that routes an agent's decision through a
scaffold, with a placebo (rule-in-code) baseline that is byte-identical to the no-harness model, and a
documented **"math via tools"** contract (`augment/harness.py`, `[INTERNAL]`). The study replaces the
placebo's in-code rule with an LLM asked to follow that same rule, and measures legality and
rule-consistency against the deterministic rule the harness would apply — under two conditions: the model
computes any required arithmetic itself, versus a tool computes it and the model only selects. Model
access is provider-agnostic (this week's internal screen used OpenRouter-hosted low/mid-tier models). All
runs are seed-controlled; the placebo/parity gate distinguishes execution failures from rng effects.

## 6. Internal preliminary evidence (reported as internal, not as results of record)

A screen run this week over ~250 real decision contexts per rule (six low/mid-tier LLMs) found: legal-and
rule-consistent selection on single-attribute comparison rules (Sugarscape Rule-M, Axtell argmax) at
roughly 67–100% for capable mid-tier models, versus **collapse to ≈15–40% (against a ≈15% random-choice
baseline) on the Cobb-Douglas two-good welfare rule** when the model was asked to compute welfare —
**recovering to ≈64–96%** when a tool pre-computed the welfare and the model only selected. These are the
operator's own runs on this repository; they are the *motivation* for the project and will be reported as
internal, preliminary, and non-authoritative wherever cited, never as external or peer-reviewed findings.
They are consistent with, but do not substitute for, the external literature reviewed in `01`.

## 7. Contribution (intended)

A mechanism-level account — grounded in a controlled, fully-specified ABM workflow with a byte-identical
placebo control — of *when* an LLM reliably executes a prescribed agent rule, isolating **tool-based
decomposition of arithmetic** as a first-order determinant. This complements the external evidence that
(i) LLMs are unreliable at arithmetic but capable tool-users (Schick et al. 2023; Dziri et al. 2023) and
(ii) LLM-agent reliability degrades on complex multi-step tasks (Mialon et al. 2023; Xie, J., et al. 2024),
by supplying a clean, reproducible instrument where the workflow, the control, and the failure mode are
all explicit. (The external anchor for (ii) is that realistic multi-step agent tasks are demonstrably
challenging for current models — Mialon et al. 2023; Xie, J., et al. 2024 — not a specific transferred
success rate.)

## References

Full bibliographic records with source links are in `references/bibliography.bib`. Works cited above:

- Dziri, Nouha, et al. 2023. "Faith and Fate: Limits of Transformers on Compositionality." NeurIPS 2023 / arXiv:2305.18654. https://arxiv.org/abs/2305.18654
- Epstein, Joshua M., and Robert L. Axtell. 1996. *Growing Artificial Societies: Social Science from the Bottom Up*. MIT Press. https://direct.mit.edu/books/monograph/2503/Growing-Artificial-SocietiesSocial-Science-from
- Horton, John J., Apostolos Filippas, and Benjamin S. Manning. 2023. "Large Language Models as Simulated Economic Agents: What Can We Learn from Homo Silicus?" NBER WP 31122. https://doi.org/10.3386/w31122
- Huang, Yue, et al. 2024. "Social Science Meets LLMs: How Reliable Are Large Language Models in Social Simulations?" arXiv:2410.23426. https://arxiv.org/abs/2410.23426
- Jimenez, Carlos E., et al. 2023. "SWE-bench: Can Language Models Resolve Real-World GitHub Issues?" arXiv:2310.06770. https://arxiv.org/abs/2310.06770
- Li, Nian, et al. 2023. "EconAgent: Large Language Model-Empowered Agents for Simulating Macroeconomic Activities." arXiv:2310.10436. https://arxiv.org/abs/2310.10436
- Liu, Xiao, et al. 2023. "AgentBench: Evaluating LLMs as Agents." arXiv:2308.03688. https://arxiv.org/abs/2308.03688
- Mialon, Grégoire, et al. 2023. "GAIA: a benchmark for General AI Assistants." arXiv:2311.12983. https://arxiv.org/abs/2311.12983
- Park, Joon Sung, et al. 2023. "Generative Agents: Interactive Simulacra of Human Behavior." UIST 2023. https://doi.org/10.1145/3586183.3606763
- Piao, Jinghua, et al. 2025. "AgentSociety: Large-Scale Simulation of LLM-Driven Generative Agents." arXiv:2502.08691. https://arxiv.org/abs/2502.08691
- Schelling, Thomas C. 1971. "Dynamic Models of Segregation." *Journal of Mathematical Sociology* 1 (2): 143–186. https://doi.org/10.1080/0022250X.1971.9989794
- Yao, Shunyu, Noah Shinn, Pedram Razavi, and Karthik Narasimhan. 2024. "τ-bench: A Benchmark for Tool-Agent-User Interaction in Real-World Domains." arXiv:2406.12045. https://arxiv.org/abs/2406.12045
- Zhou, Jeffrey, et al. 2023. "Instruction-Following Evaluation for Large Language Models." arXiv:2311.07911. https://arxiv.org/abs/2311.07911
- Schick, Timo, et al. 2023. "Toolformer: Language Models Can Teach Themselves to Use Tools." NeurIPS 2023 / arXiv:2302.04761. https://arxiv.org/abs/2302.04761
- Xie, Jian, et al. 2024. "TravelPlanner: A Benchmark for Real-World Planning with Language Agents." arXiv:2402.01622. https://arxiv.org/abs/2402.01622
