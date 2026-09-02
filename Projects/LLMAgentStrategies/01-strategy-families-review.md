# Strategy Families for LLM Agents and Agents-with-LLM-Harness — an arXiv-grounded taxonomy

Prepared by: Claude Code (researchteam literature-review-expert / primary-producer role, baseAgent)
Date: 2026-09-01
Citation style: Chicago Author-Date (17th edition). Sources: `references/bibliography.bib`.

---

## 0. What this review is

The operator asked two things: *what families of strategies can be tested using LLM agents, and using
agents that carry an LLM harness* — and *why has our own usage of these agents been underwhelming*. This
review answers both together, because the answer to the second is the organizing principle of the first.

Two distinctions structure everything below.

- **LLM agent vs. agent-with-LLM-harness.** An *LLM agent* makes each decision with a single mediated
  model call and holds no state between calls (our current tier). An *agent-with-LLM-harness* carries
  machinery *around* the model — episodic memory, reflection, planning, tool-use, multi-turn dialogue —
  so its behavior is a trajectory, not a lookup. In baseAgent the harness is **Goose** (memory
  `baseagent-op6-backend-goose-ollama`, *[INTERNAL]*). The literature's most-cited results live on the
  harness side (Park et al. 2023; Shinn et al. 2023; Yao et al. 2022).
- **Availability vs. utilization.** Our 2026-08-31 testing established that richer input pays off only
  when (a) the decision's quality *depends* on the withheld value **and** (b) the model can *use* it —
  and a cheap model failed (b), with richer Schelling prompts *doubling* the fallback rate (baseAgent
  2026, *[INTERNAL]*). Every family below is therefore rated not only on what it *could* unlock but on
  whether a realistic model in our confined harness could actually realize it.

**Why our tier is thin, precisely.** The `request_choice` / `request_value` seam
(`augment/llm_choice.py`, *[INTERNAL]*) hands the LLM a *pre-solved* decision: the model has already
enumerated the legal, and often already near-optimal, options. The LLM chooses an index. This is Group A,
family F1 below — the floor of the taxonomy. Everything the field finds interesting requires climbing
out of it.

---

## 1. The taxonomy at a glance

Thirteen families in four groups, ordered by increasing agent altitude. The right two columns are the
load-bearing mapping: what each family *unlocks* that F1 cannot, and which canonical model it most
naturally lands in.

| # | Family | Group | Unlocks beyond index-picking | Best canonical fit |
|---|--------|-------|------------------------------|--------------------|
| F1 | Constrained choice / index selection | A. Single-call policy | (baseline) | all three (have it) |
| F2 | Persona / heterogeneity conditioning | A | behavioral diversity across a population | **Schelling** |
| F3 | One-shot strategic reasoning | A | payoff-aware, not rule-fixed, action | ZI-traders |
| F4 | Memory-augmented decision | B. Stateful harness | decisions that depend on history | Sugarscape / ZI |
| F5 | Reflection / verbal reinforcement | B | learning without weight updates | **ZI-traders** |
| F6 | Planning / lookahead / mental simulation | B | foresight over long-horizon consequences | **Sugarscape** |
| F7 | Communication / dialogue | C. Multi-agent society | coordination via natural-language messages | Sugarscape / ZI |
| F8 | Negotiation / bargaining | C | endogenous prices/terms, not sealed bids | ZI-traders |
| F9 | Emergent norms / conventions / collective bias | C | population-level convention + tipping | **Schelling** |
| F10 | Cooperation / commons / social dilemmas | C | sustainability vs. over-exploitation | **Sugarscape** |
| F11 | Game-Master-mediated GABM | D. Framework pattern | a referee LLM adjudicates a shared world | all three |
| F12 | Role-playing / orchestrated multi-agent | D | division of labor, structured protocols | (cross-model) |
| F13 | Tool-use / grounded-action harness | D | act–observe loops over external state | (the Goose seam itself) |

A cross-cutting **validity axis** (§7) sits above all of them: the field's own reviews warn that LLM
agents can *worsen* ABM's black-box and homogeneity problems (Larooij and Törnberg 2025; Wu et al. 2025).
Our null and negative results are early, honest instances of exactly that warning.

---

## 2. Group A — single-call policy (the floor, and its two safe climbs)

### F1 — Constrained choice / index selection (baseline; what we have)
The LLM selects from a model-enumerated legal set; illegal or unparseable answers fail closed to a
deterministic default. This is the correct *security* posture — the model owns legality — but it is also
the *lowest-agency* use of a model: no state, no reasoning surfaced, no interaction. Our three headline
results are all F1 results, and they already teach the field's central caution in miniature: on
Sugarscape the withheld value was decorative (null), and on ZI-traders a confident deterministic strategy
*underperformed* zero-intelligence (negative) — the Gode–Sunder (1993) insight that the market
institution, not the trader's cleverness, supplies allocative efficiency (baseAgent 2026, *[INTERNAL]*).

### F2 — Persona / heterogeneity conditioning
Condition each agent's single call on a demographic or psychographic backstory, so a *population* behaves
heterogeneously rather than as one "average persona." This is the "silicon sampling" line: Argyle et al.
(2022) show GPT-3 conditioned on backstories reproduces sub-population response patterns ("algorithmic
fidelity"). The critical counter-current is load-bearing and must be stated: Wu et al. (2025) argue LLM
outputs collapse toward an average persona that *limits* behavioral diversity, and persona prompting can
even *degrade* survey alignment. **Utilization rating: high value, real risk** — F2 is the single
highest-ROI climb for us (it directly attacks Schelling's whole point, agent heterogeneity) but it must
be validated against the homogeneity failure mode, not assumed.

### F3 — One-shot strategic reasoning
The LLM reasons about a payoff structure rather than following a fixed rule. Akata et al. (2023) find LLMs
play self-interested games (iterated Prisoner's Dilemma family) well but are sub-optimal at coordination
(Battle of the Sexes) — i.e., strategic competence is *game-shaped*, not uniform. For us this is the
honest framing of the ZI negative result: asking a model to "be a smart trader" is asking for F3, and F3
does not reliably beat a well-designed institution.

---

## 3. Group B — stateful single-agent harness (memory, reflection, planning)

This is where "agent-with-LLM-harness" begins, and where the most-cited architectures live.

### F4 — Memory-augmented decision
An episodic record of past observations and outcomes conditions the next decision. The foundational
architecture is Park et al. (2023): a memory stream, synthesized over time into higher-level reflections,
retrieved dynamically to plan. EconAgent (Li et al. 2023) puts the same memory-plus-reflection module
behind macroeconomic work/consumption decisions and reports *more realistic* aggregate phenomena than
rule-based agents. Memory is the prerequisite for any decision whose quality depends on history — which
is exactly the decision class our current models *lack* (harvest is memoryless; a ZI bid ignores prior
periods).

### F5 — Reflection / verbal reinforcement (learning without weights)
The agent reflects on its own failures in natural language and revises a textual policy across trials —
Reflexion's "verbal reinforcement learning" (Shinn et al. 2023), built atop the reason-and-act loop of
ReAct (Yao et al. 2022). This is the family that could, in principle, let a trader *learn to beat*
zero-intelligence across periods rather than being handed a static strategy. It is the natural answer to
our ZI negative result: don't hand the agent greed, give it a memory of losses and let it adjust.

### F6 — Planning / lookahead / mental simulation
The agent simulates long-horizon consequences before acting. The sharpest empirical result here is a
*failure*: Piatti et al. (2024, GovSim) **interpret** LLM agents' collapse of a shared resource as an
inability to *mentally simulate* the long-term effect of greedy actions — a mechanistic reading the
authors offer, not an independently established causal fact — and report that prompting agents to
consider the *universalization* of their action materially improves survival. Planning is the family
Sugarscape most needs, because Sugarscape's interesting decisions (migrate now toward distant sugar under
metabolism risk; spend vs. hoard) are precisely foresight decisions.

---

## 4. Group C — multi-agent society (where emergence lives)

### F7 — Communication / dialogue
Agents exchange natural-language messages that change one another's behavior. GovSim quantifies the
stakes: *without* inter-agent communication, agents over-use the shared resource by 22% (Piatti et al.
2024). Communication is also the substrate of the orchestration frameworks — CAMEL's role-play dialogue
(Li et al. 2023) and AutoGen's multi-agent conversation (Wu et al. 2023).

### F8 — Negotiation / bargaining
A special, economically-loaded case of F7: agents negotiate prices or terms in language, bilaterally or
in many-to-many markets. This is an active 2024–2026 benchmark frontier (negotiation-game workflows,
buyer–seller and multi-buyer bargaining). For ZI-traders it marks the boundary where the *institution*
changes: a sealed-bid double auction becomes an open bargaining protocol, and the Gode–Sunder efficiency
guarantee no longer applies for free.

### F9 — Emergent norms / conventions / collective bias
In a controlled naming-game setting, Ashery et al. (2025, *Science Advances*) demonstrate that a
population of LLM agents can spontaneously settle a shared convention, exhibit a collective bias *absent
in any individual agent*, and show tipping points where a committed minority flips the majority; the El
Farol study (Takata et al. 2025) reports LLM agents coordinating in a human-like, socially-influenced way
rather than by formal rationality. These are single-study results in specific settings — evidence that
such dynamics *can* arise, not that they are established general properties of LLM populations. This
family is nonetheless the deep reframe of
**Schelling**: segregation is itself an emergent convention, and an LLM-agent Schelling model can ask
*which* conventions (and tipping points) appear when tolerance is reasoned about in language rather than
fixed as a threshold θ.

### F10 — Cooperation / commons / social dilemmas
Whether a society of agents sustains or exhausts a shared resource — GovSim again (Piatti et al. 2024):
all but the strongest models fail to reach a sustainable equilibrium (highest survival <54%, as reported
in the abstract). This is the society-level face of **Sugarscape**: the sugar field is a commons, and an
LLM-agent Sugarscape can test the same cooperate-or-collapse question our rule-M agents cannot pose.

---

## 5. Group D — framework / harness patterns (how the above get built)

### F11 — Game-Master-mediated GABM
A dedicated referee LLM ("Game Master") adjudicates a shared, grounded world and translates agent
intentions into legal state changes — the Concordia design (Vezhnevets et al. 2023). This pattern is
strikingly aligned with baseAgent: **our model *is* the Game Master.** The model already owns legality
(it enumerates the option set); Concordia formalizes exactly that separation between a narrating/adjudicating
authority and language-driven agents. García Navarro et al. (2024) give a protocol for designing reliable
GABM experiments on top of it.

### F12 — Role-playing / orchestrated multi-agent systems
Role prompts plus an orchestration protocol (CAMEL's inception prompting, Li et al. 2023; AutoGen's
conversational orchestration, Wu et al. 2023) coordinate specialized agents. Less central to our
single-population ABMs, but relevant if a model's agents take *differentiated roles* (buyers vs. sellers
that negotiate, F8).

### F13 — Tool-use / grounded-action harness
The ReAct act–observe loop (Yao et al. 2022) is the archetype: the agent interleaves reasoning with
actions against external state. This *is* the Goose seam — Goose is a full agentic (tool-using) harness,
which is why baseAgent's capability sandbox (`serve/deploy/confine-run.sh`) is load-bearing whenever an
agent is given a harness rather than a single call (memory `baseagent-agnostic-sandbox-from-agentteams`,
*[INTERNAL]*). F13 is the axis on which "agents with LLM harness" is a *security* question, not only a
capability one.

---

## 6. Reading the families against our three results

Our own experiments are not a footnote to the literature; they are three clean data points on its central
tension.

- **Schelling = positive (information-limited).** The decision's quality depends on withheld social
  counts (availability holds), so F2/F9 have real headroom here — *if* utilization can be made reliable.
- **Sugarscape = null (decision-limited).** No amount of richer F1 input helps a memoryless,
  distance-independent harvest. Only *changing the decision* — F4 memory, F6 planning, F10 cooperation —
  can make the LLM matter. The null is a diagnosis, not a defect.
- **ZI-traders = negative (institution-dominated).** Two *hand-coded* greedy strategies underperformed
  zero-intelligence in a continuous double auction (Gode–Sunder 1993, scoped to that institution and
  these supply/demand schedules) — *an LLM* underperforming ZI is extrapolated, not yet tested. This
  makes ZI-traders our **strictest control arm**: a cheap falsification instrument. F4/F5 (memory +
  reflection) are the families best positioned to *attempt* to beat the null, but no cited result shows
  an LLM beating a zero-intelligence double-auction control, so the base-rate expectation is
  non-improvement — they must prove it against the ZI control, not merely run.

---

## 7. The validity axis (binding caution, not an afterthought)

The field is actively self-critical, and baseAgent's anti-fabrication culture requires foregrounding it.
Larooij and Törnberg (2025) argue LLMs may *exacerbate* rather than resolve ABM's long-standing problems,
because black-box agents obscure the causal mechanism that makes an ABM explanatory. Wu et al. (2025)
locate a hard boundary in the "average persona" homogeneity of LLM outputs. The surveys (Gao et al. 2023;
Mou et al. 2024) and the balanced position of Vanhée et al. (2025) frame LLM-ABM as promising but
unsettled across perception, alignment, action generation, and evaluation. García Navarro et al. (2024)
respond with an experimental-design discipline for GABM.

The operative consequence for us: **every family above must be adopted as a controlled experiment with a
deterministic control arm, never as a capability to switch on.** baseAgent is unusually well-positioned
to honor this — our fail-closed default *is* the control arm, and our `fallback_rate` / `assert_llm_ran`
telemetry is the hook for a degradation guard. That guard (developed in
`02-canonical-model-integration-paths.md` §4) turns performance regressions from a vibe into a measured,
per-tick verdict — but it is *necessary, not sufficient*: it watches a scalar metric and cannot see the
mechanistic/homogeneity failures Larooij and Törnberg (2025) and Wu et al. (2025) warn about, so it is
paired there with a standing mechanism-validity check, not trusted alone.
