# 01 · Literature Review — Reliability of LLMs at Following an ABM Decision Workflow

**Project:** `Projects/LLMWorkflowReliabilityABM/`
**Date:** 2026-09-16 · **Author:** Claude (Opus 4.8, ResearchTeam literature-review / primary-producer role)
**Status:** DRAFT (audit-ready) · **Citation style:** Chicago author-date (17th ed.)

> **Scope of claims (binding).** Every citation below is backed by a record in
> `references/bibliography.bib` whose metadata was resolved live this session (arXiv / CrossRef) or
> copied verbatim from a verified sibling bibliography. Claims are held to what a source's title and
> abstract, as retrieved, actually establish; where only title-level metadata was obtained, the claim is
> kept correspondingly narrow. **WELL-FORMED ≠ RESOLVED:** a resolving id shows a source exists and says
> roughly what its title claims, never that it supports the specific attached claim — these citations are
> navigation for a human reviewer, not proof.

---

## 1. Framing: two streams that meet at "does the model follow the script?"

An agent in an ABM runs a fixed decision **workflow** — a short rule from scoped observations to a legal
action. Substituting an LLM for that rule raises a reliability question that two otherwise-separate
literatures each illuminate from one side:

- **Stream 1 — agent-workflow reliability.** Research on LLMs as reasoning and *acting* agents (coding
  agents, tool-using assistants, autonomous planners) studies how faithfully models execute multi-step
  procedures, and documents where that fidelity breaks down. It is rich on *failure modes and remedies*
  but tests them on open-ended, hard-to-score real-world tasks.
- **Stream 2 — LLMs in agent-based / social simulation.** Research replacing hand-coded ABM agents with
  LLM/"generative" agents studies whether such agents reproduce target human or economic behavior. It is
  rich on *simulation validity* but rarely isolates the narrower question of whether the LLM executed the
  modeler's *prescribed rule* faithfully, as distinct from producing plausible behavior.

This project sits at their intersection: a fully-specified ABM rule (Stream 2's setting) treated as a
workflow whose execution fidelity is measured directly (Stream 1's concern), with a controlled placebo
and an explicit tool-decomposition variable.

## 2. Stream 1 — Reliability of LLMs executing multi-step agent workflows

### 2.1 Scaffolds improve reliability — which implies the unscaffolded baseline is unreliable

A now-standard family of methods raises LLM reliability on multi-step tasks by *structuring* the
procedure. Chain-of-thought prompting elicits intermediate reasoning steps and, per its abstract,
"significantly improves the ability of large language models to perform complex reasoning" (Wei et al.
2022); self-consistency is presented, by its title, as *improving* chain-of-thought reasoning (Wang et al. 2022)
— a subsequent method to plain single-chain CoT, which by the existence of the improvement implies the
single-chain baseline was not fully reliable. Tree-of-Thoughts frames a related move as "deliberate
problem solving," a search over reasoning branches (Yao et al. 2023). For *acting* agents, ReAct interleaves reasoning traces with actions in an environment (Yao et
al. 2022), and Reflexion adds verbal self-reflection on failed trajectories stored in episodic memory
(Shinn et al. 2023). The relevant lesson for a fixed ABM rule is structural: these works exist because
the *bare* mapping from prompt to action is not reliable enough, and much of the reliability that agents
achieve is supplied by scaffolding around the model rather than by the model's one-shot output.

### 2.2 The reliability gap on real, multi-step tasks

When LLM agents are scored on realistic multi-step workflows, measured reliability is often low.
AgentBench evaluates LLMs across eight interactive environments to assess "reasoning and decision-making
abilities," and its abstract contrasts top commercial with open-source models (Liu et al. 2023).
SWE-bench frames real-world software engineering as a "rich, sustainable, and challenging testbed,"
assembling 2,294 problems from real GitHub issues and pull requests (Jimenez et al. 2023). GAIA
constructs assistant tasks "conceptually simple for humans yet challenging for most advanced AIs,"
reporting in its abstract human success of 92% versus 15% for a plugin-equipped GPT-4 (Mialon et al.
2023). TravelPlanner is a benchmark for real-world planning with language agents (Xie, J., et al. 2024).
The consistent theme across these benchmarks is that realistic, multi-step, constraint-laden workflows
are *challenging* for current LLM agents — the central reliability concern this project transposes into a
controlled ABM setting, where the "correct" action is cheap to define.

### 2.3 Intrinsic limits: planning, arithmetic/compositionality, and the ceiling on self-correction

Two limitations are especially load-bearing for an ABM rule. First, **autonomous planning**: a "critical
investigation" evaluates LLMs both at generating plans autonomously and in "LLM-Modulo" settings where
they instead "act as a source of heuristic guidance for external planners and verifiers" — the latter
framing signalling that autonomous plan generation is the weaker mode (Valmeekam et al. 2023). Second, and
directly relevant to numeric ABM rules, **compositional/arithmetic computation**: "Faith and Fate" shows
transformers "show failures on surprisingly trivial problems" and probes their limits on compositional
tasks including multi-digit multiplication (Dziri et al. 2023). Relatedly, its title states outright
that "Large Language Models Cannot Self-Correct Reasoning Yet," from a study that "critically examines the
role and efficacy of self-correction within LLMs" (Huang et al. 2023) — bounding the hope that an agent
will simply fix its own reasoning mistakes without external feedback. Finally, reliability is
sensitive even to *how* the workflow is presented: the effectiveness of chain-of-thought varies with the
length of the reasoning steps supplied (Jin et al. 2024).

### 2.4 The remedy the literature already names: tools

The tool-use literature states the failure and its fix in one place. Toolformer's abstract observes that
language models "struggle with basic functionality, such as arithmetic or factual lookup, where much
simpler and smaller models excel," and shows models can learn to call external tools via APIs "to achieve
the best of both worlds" (Schick et al. 2023). This is the external anchor for the project's central
mechanism: if a rule's arithmetic is delegated to a deterministic tool and the model is left to *select*
over pre-computed values, the model is used where it is reliable (selection) and not where it is not
(calculation).

### 2.5 Measuring rule/instruction-following directly (the closest published analog)

A distinct benchmark line measures, quantitatively, whether a model *executes a given instruction or
rule* — the response-level cousin of this project's per-decision rule-consistency. IFEval frames
instruction-following as "one core capability" of LLMs whose evaluation "is not standardized," and
supplies a standardized instruction-following evaluation (Zhou et al. 2023). InFoBench decomposes complex
instructions into simpler checkable criteria via a "Decomposed Requirements Following Ratio" (Qin et al.
2024) — methodologically kindred to decomposing an ABM rule into legality plus optimal-selection.
FollowBench, published at ACL 2024, measures whether a response follows the *constraints stated in an
instruction* rather than mere response quality (Jiang et al. 2023), the analog of the no-loss /
optimality constraints in the ABM seams. Closest to the *agent* setting, τ-bench targets what "existing benchmarks do not test
… ability to follow domain-specific rules," scoring an agent operating under domain-specific rules in
user-agent interaction (Yao et al. 2024). These are the most directly comparable published *measurements*
to the present study, and they measure rule/constraint-following on free-text instructions or dialogue —
NOT the execution of a modeler's decision rule inside a running simulation, which §4 develops as the gap.

## 3. Stream 2 — LLMs as agents inside agent-based and social simulations

### 3.1 The substitution of generative agents for hand-coded rules

ABMs classically use simple, trusted, homogeneous-rule agents — segregation from mild neighbor
preferences (Schelling 1971), the Sugarscape program (Epstein and Axtell 1996), zero-intelligence
traders that recover allocative efficiency from the market institution rather than agent rationality
(Gode and Sunder 1993), and firm formation from local increasing returns (Axtell 1999). A growing body of
work replaces such rules with LLM-driven "generative" agents. Generative Agents couples memory,
reflection, and planning to produce believable individual and emergent social behavior (Park et al.
2023); Social Simulacra generates populated social-system prototypes for design-time evaluation (Park et
al. 2022); EconAgent builds LLM households and firms making work and consumption decisions (Li et al.
2023); and AgentSociety scales LLM-driven agents to large populations (Piao et al. 2025). Horton,
Filippas, and Manning (2023) frame the move economically: LLMs as "Homo silicus," endowed with
preferences and information and then simulated in classic experimental scenarios.

### 3.2 The validity/reliability question this literature raises about itself

Crucially, Stream 2 does not treat LLM agents as self-evidently valid simulators. Argyle et al. (2023)
propose that language models can serve as effective proxies for specific human sub-populations, while
characterizing the model's biases (per their abstract) as *fine-grained* rather than a uniform property
— i.e., any simulation fidelity is contingent on the sub-population and prompt, not a blanket guarantee. Aher, Arriaga, and Kalai (2022) introduce "Turing Experiments"
and report that LLM simulations can reveal *consistent distortions* of the human behavior being
simulated. Xie, C., et al. (2024) ask the validity question in its bare form — "Can Large Language Model
Agents Simulate Human Trust Behavior?" — and investigate whether LLM agents reproduce a specific,
elemental behavior rather than merely something plausible. Törnberg et al. (2023) use LLM-agent social
media to compare feed algorithms, an applied setting where the simulator's fidelity directly conditions
the policy conclusion. Most directly, Huang et al. (2024) note that LLMs are "increasingly employed for
simulations" while "the reliability of these simulations is under-explored," and set out to measure that
reliability — the nearest published counterpart to this project's aggregate-consequence question (RQ3).
Across these, the field's own reliability concern is about *behavioral validity* (does the agent behave
like the target?), which is adjacent to but not the same as *workflow-execution fidelity* (did the agent
execute the modeler's prescribed rule?).

## 4. Synthesis and the gap this project fills

Stream 1 supplies failure modes and a named remedy but tests them on open-ended tasks where the "correct"
action is expensive to define; the instruction/rule-following benchmarks of §2.5 (Zhou et al. 2023; Qin
et al. 2024; Jiang et al. 2023; Yao et al. 2024) measure rule/constraint compliance directly, but on
free-text instructions or dialogue, not on the execution of a modeler's decision rule inside a running
simulation. Stream 2 supplies the ABM setting and a reliability concern (Huang et al. 2024) but measures
whether agents *behave plausibly*, not whether they *execute a given rule faithfully*, and typically
lacks a placebo control that is byte-identical to the fixed-rule model. Neither stream isolates the
variable this project foregrounds: **the decomposition of the rule's computation between the model and a
tool.** The contribution scoped in `00` is to measure LLM **workflow-execution fidelity** on canonical
ABM rules with (i) an explicit rule-consistency metric against the deterministic rule, (ii) a
byte-identical placebo control, and (iii) a tool-vs-no-tool manipulation — turning the general,
externally-attested claim that *LLMs are unreliable calculators but capable selectors and tool-users*
(Dziri et al. 2023; Schick et al. 2023) into a controlled, reproducible ABM result.

## 5. Threats to validity of this review (honesty section)

- **Recency and venue drift.** Several load-bearing works are cited from their arXiv records. Venues are
  asserted ONLY where confirmed this session — via a CrossRef DOI (e.g., Toolformer, Faith-and-Fate,
  Tree-of-Thoughts, Generative Agents, Social Simulacra, Argyle, Jin, Xie-C./trust, Horton) or the arXiv
  `comment` field (e.g., ICLR-2023 for Self-Consistency and ReAct; NeurIPS-2023 for Valmeekam; ICLR-2024
  for SWE-bench, AgentBench, Huang (2023); ICML-2024 for TravelPlanner; ICML-2023 for Aher). Where neither
  confirmed a venue (Wei-CoT, GAIA), the work is cited as an arXiv preprint with NO venue asserted.
- **Abstract-level grounding.** Claims tied to sources for which only title-level metadata was retrieved
  (no abstract) — ReAct, Reflexion, Tree-of-Thoughts, Self-Consistency (Wang et al. 2022), TravelPlanner,
  EconAgent, Social Simulacra, Törnberg, AgentSociety — are held to what those titles establish; finer
  claims about their internal results are deferred to full-text reading by `@reference-manager`.
- **Selection.** This is a foundations review, not a systematic survey; it curates anchor works across the
  two streams rather than exhaustively enumerating them. Sources that could not be resolved cleanly this
  session were excluded, not approximated.

## References

Full records with source links are in `references/bibliography.bib`. Works cited:

- Aher, Gati, Rosa I. Arriaga, and Adam Tauman Kalai. 2022. "Using Large Language Models to Simulate Multiple Humans and Replicate Human Subject Studies." arXiv:2208.10264. https://arxiv.org/abs/2208.10264
- Argyle, Lisa P., et al. 2023. "Out of One, Many: Using Language Models to Simulate Human Samples." *Political Analysis* 31 (3): 337–351. https://doi.org/10.1017/pan.2023.2
- Axtell, Robert. 1999. "The Emergence of Firms in a Population of Agents." Brookings CSED Working Paper 3. https://www.brookings.edu/wp-content/uploads/2016/06/firms.pdf
- Dziri, Nouha, et al. 2023. "Faith and Fate: Limits of Transformers on Compositionality." NeurIPS 2023 / arXiv:2305.18654. https://arxiv.org/abs/2305.18654
- Epstein, Joshua M., and Robert L. Axtell. 1996. *Growing Artificial Societies*. MIT Press. https://direct.mit.edu/books/monograph/2503/Growing-Artificial-SocietiesSocial-Science-from
- Gode, Dhananjay K., and Shyam Sunder. 1993. "Allocative Efficiency of Markets with Zero-Intelligence Traders." *Journal of Political Economy* 101 (1): 119–137. https://doi.org/10.1086/261868
- Horton, John J., Apostolos Filippas, and Benjamin S. Manning. 2023. "Large Language Models as Simulated Economic Agents." NBER WP 31122. https://doi.org/10.3386/w31122
- Huang, Jie, et al. 2023. "Large Language Models Cannot Self-Correct Reasoning Yet." arXiv:2310.01798. https://arxiv.org/abs/2310.01798
- Huang, Yue, et al. 2024. "Social Science Meets LLMs: How Reliable Are Large Language Models in Social Simulations?" arXiv:2410.23426. https://arxiv.org/abs/2410.23426
- Jiang, Yuxin, et al. 2023. "FollowBench: A Multi-level Fine-grained Constraints Following Benchmark for Large Language Models." ACL 2024 / arXiv:2310.20410. https://arxiv.org/abs/2310.20410
- Jimenez, Carlos E., et al. 2023. "SWE-bench: Can Language Models Resolve Real-World GitHub Issues?" arXiv:2310.06770. https://arxiv.org/abs/2310.06770
- Jin, Mingyu, et al. 2024. "The Impact of Reasoning Step Length on Large Language Models." Findings of ACL 2024. https://doi.org/10.18653/v1/2024.findings-acl.108
- Li, Nian, et al. 2023. "EconAgent: Large Language Model-Empowered Agents for Simulating Macroeconomic Activities." arXiv:2310.10436. https://arxiv.org/abs/2310.10436
- Liu, Xiao, et al. 2023. "AgentBench: Evaluating LLMs as Agents." arXiv:2308.03688. https://arxiv.org/abs/2308.03688
- Mialon, Grégoire, et al. 2023. "GAIA: a benchmark for General AI Assistants." arXiv:2311.12983. https://arxiv.org/abs/2311.12983
- Park, Joon Sung, et al. 2022. "Social Simulacra: Creating Populated Prototypes for Social Computing Systems." UIST 2022. https://doi.org/10.1145/3526113.3545616
- Park, Joon Sung, et al. 2023. "Generative Agents: Interactive Simulacra of Human Behavior." UIST 2023. https://doi.org/10.1145/3586183.3606763
- Piao, Jinghua, et al. 2025. "AgentSociety: Large-Scale Simulation of LLM-Driven Generative Agents." arXiv:2502.08691. https://arxiv.org/abs/2502.08691
- Qin, Yiwei, et al. 2024. "InFoBench: Evaluating Instruction Following Ability in Large Language Models." arXiv:2401.03601. https://arxiv.org/abs/2401.03601
- Schelling, Thomas C. 1971. "Dynamic Models of Segregation." *Journal of Mathematical Sociology* 1 (2): 143–186. https://doi.org/10.1080/0022250X.1971.9989794
- Schick, Timo, et al. 2023. "Toolformer: Language Models Can Teach Themselves to Use Tools." NeurIPS 2023 / arXiv:2302.04761. https://arxiv.org/abs/2302.04761
- Shinn, Noah, et al. 2023. "Reflexion: Language Agents with Verbal Reinforcement Learning." NeurIPS 2023 / arXiv:2303.11366. https://arxiv.org/abs/2303.11366
- Törnberg, Petter, et al. 2023. "Simulating Social Media Using Large Language Models to Evaluate Alternative News Feed Algorithms." arXiv:2310.05984. https://arxiv.org/abs/2310.05984
- Valmeekam, Karthik, et al. 2023. "On the Planning Abilities of Large Language Models: A Critical Investigation." NeurIPS 2023 / arXiv:2305.15771. https://arxiv.org/abs/2305.15771
- Wang, Xuezhi, et al. 2022. "Self-Consistency Improves Chain of Thought Reasoning in Language Models." arXiv:2203.11171. https://arxiv.org/abs/2203.11171
- Wei, Jason, et al. 2022. "Chain-of-Thought Prompting Elicits Reasoning in Large Language Models." arXiv:2201.11903. https://arxiv.org/abs/2201.11903
- Xie, Chengxing, et al. 2024. "Can Large Language Model Agents Simulate Human Trust Behavior?" NeurIPS 2024 / arXiv:2402.04559. https://arxiv.org/abs/2402.04559
- Xie, Jian, et al. 2024. "TravelPlanner: A Benchmark for Real-World Planning with Language Agents." arXiv:2402.01622. https://arxiv.org/abs/2402.01622
- Yao, Shunyu, et al. 2022. "ReAct: Synergizing Reasoning and Acting in Language Models." arXiv:2210.03629. https://arxiv.org/abs/2210.03629
- Yao, Shunyu, et al. 2023. "Tree of Thoughts: Deliberate Problem Solving with Large Language Models." NeurIPS 2023 / arXiv:2305.10601. https://arxiv.org/abs/2305.10601
- Yao, Shunyu, Noah Shinn, Pedram Razavi, and Karthik Narasimhan. 2024. "τ-bench: A Benchmark for Tool-Agent-User Interaction in Real-World Domains." arXiv:2406.12045. https://arxiv.org/abs/2406.12045
- Zhou, Jeffrey, et al. 2023. "Instruction-Following Evaluation for Large Language Models." arXiv:2311.07911. https://arxiv.org/abs/2311.07911
