# Glossary Notes and Editorial Revision Log (Companion Document)

> Moved out of the circulated manuscript (pp. 20–21 of the 1 December 2026 revised draft, per `[To be moved before circulation to a separate document, "Glossary notes for Jim and John."]`). Includes the tracked addition on p. 21, the four marginal comments from the draft, and a log of raw-merge typo and bibliographic cleanups applied during pipeline ingestion.

---

## 1. Proposed additions to Appendix A.1, for Jim and John to confirm

- **Institutions.** Rules that narrow what a trader can do, whoever enforces them: the market, the harness, the prompt, or the model (section 2). In this paper, they are the continuous double auction, which is held fixed, and two rules that vary across parameterizations: the no-loss rule and what the prompt shows each trader (the prompt tier). John: the appendix calls the auction “the institution” (pp. 15–16, 34). Under this entry, it would be “the auction mechanism” or “the market institution,” so that “institutions” can include the rules that vary.
- **Harness.** The software, built on `baseAgent`, that sits between each AI trader and the market. It renders the prompt, presents the menu (narrowed under the no-loss rule), sends the query to the model, checks the reply, and records the run. This keeps the harness (how the rules are applied) distinct from the institutions (the rules themselves).
- **AI agent.** Used in its general sense in the abstract and introduction (“how AI agents form prices”). In findings, a trader as configured in this paper (four LLMs and one decision model, Jev): a model accessed through a particular provider with specific request settings, acting through the harness. “The five agents” are the five configurations studied: GPT-4o-mini, Gemma 4 31B, Gemini 3.1 Flash Lite, Jev 1.13 and GPT-6-luna. Findings about agents are findings about these five, not about AI models in general. The coded benchmark traders are agents in the agent-based-model sense, but not AI agents. “Model” keeps its A.1 meaning: the LLM or decision model an agent consults.
- **Agentic market.** A market whose traders are AI agents. In this paper, each market is populated by one trader type at a time (Appendix A.5, p. 35), so “these agentic markets” in the abstract are the markets in which all the traders are one of the five agents.
- **Setting.** The main text’s word for a parameterization (A.1, p. 31): one market with one prompt tier, with the no-loss rule on or off. Each agent has five (Table 3). Distinct from an agent’s request settings (request profile, A.1, p. 31).
- **Comparison.** The main text’s word for a contrast (C1–C8; A.1, p. 32). Each agent has eight, fixed in advance (Table 4).
- **Dual simulation.** The introduction’s term for running the same markets with different types of trader: the same world and rules, populated in turn by zero-intelligence traders, other benchmarks, or one of the five agents. Each market holds one trader type at a time (A.5, p. 35).
- **Simulation.** The agent-based model as a whole: the market, its traders and its state. A.1 always calls it “the simulation,” never “the model,” because “model” means the LLM an agent consults (A.1, p. 32). Jim’s harness text called it “the model object”; the main text now says “the simulation.” In prose, we always call it “the simulation,” reserving “the model” for the LLM or decision model an agent consults; literal framework identifiers appear in code font (`Model`, `model.agents`, `agent.model`).
- **Terminology changes in the harness text, for Jim to confirm.** In the introduction’s harness paragraph and section 3.3, “model object” and “the model” (meaning the simulation) became “the simulation”; “the LLM model” became “the model”; “model performance” became “performance”; and “LLM-agents” became “LLM agents.” In section 3.3, “LLM agents” then became “AI agents” and “the LLM” became “the model,” because Jev is not a large language model. “In Experiment 1” was cut, since the paper does not number its experiments. The paragraph on future releases (the `_run` reference, the decision seam, WebAssembly and Endo.js) was cut from the main text; a present-tense version returns as a footnote. Jim confirmed all of these term changes.
- **Still undefined:** `strategic trader`, `replicative market`. They appear only in the research program, so they need no entry unless a finding rests on them.

---

## 2. Open Marginal Comments Preserved from the Draft

- **Comment `[a]` (§1, end of "institutions all the way down" paragraph):** *"Unclear"*
- **Comment `[b]` (§2, end of North/Denzau paragraph — attached to the trailing sentences deleted in the tracked-change revision):** *"Vague and repetitive"* (addressed by the tracked deletion on p. 5).
- **Comment `[c]` (§2, final paragraph, on "If so, results from naked or isolated agent behavior will be less illuminating than people think."):** *"what is naked behavior? metaphor confuses more than it illuminates."*
- **Comment `[d]` (§2, final paragraph, on "We study markets populated by one agent at a time, against coded benchmarks, through a unique harness."):** *"Opaque"*

---

## 3. Raw-Merge Typo & Bibliographic Cleanups Applied

1. **Abstract (p. 1):** `"For each period In a symmetric market"` → `"For each period in a symmetric market"`
2. **§1 (p. 2):** `"step it's agents using model.agents"` → `"step its agents using model.agents"`; removed space before comma (`"object ,"` → `"object,"`).
3. **Footnote 1 (p. 2):** `"the all objects in the simulation"` → `"all objects in the simulation"`.
4. **§1 (p. 3):** `"round about process"` → `"roundabout process"`.
5. **§2 (p. 4):** `"The market serve as"` → `"The market serves as"`; `"there behavior converged upon expected from neoclassical rational agents"` → `"their behavior converged upon that expected from neoclassical rational agents"`; `"trading partners harness"` → `"trading partners, harness"`; `"behavior manifest as"` → `"behavior manifests as"`; `"market competitions not only substitutes"` → `"market competition not only substitutes"`.
6. **§2 (p. 6):** `"binding the agent form rules"` → `"binding the agent from rules"`; `"forgranted"` → `"for granted"`; `"in manner where"` → `"in a manner where"`; `"vulnerabilities. the Gemma"` → `"vulnerabilities. Gemma"`; `"institutionsIn"` → `"institutions,"`; `"Godel 1931; Turing 1936; Church 1937; Neumann 1966 43, 53-57"` → `"Gödel 1931; Turing 1936; Church 1936; von Neumann 1966, 43, 53–57"` (matching the 1936 Church *JSL* note supplied in the bibliography).
7. **New bibliography entries normalized to Chicago Author-Date:**
   - `chian, A. (1950)` → `Alchian, Armen A. 1950. “Uncertainty, Evolution, and Economic Theory.” Journal of Political Economy 58 (3): 211–221. https://doi.org/10.1086/256940.`
   - `Becker, G. (1962)` (`"Jouranl"` typo fixed) → `Becker, Gary S. 1962. “Irrational Behavior and Economic Theory.” Journal of Political Economy 70 (1): 1–13. https://www.jstor.org/stable/1827018.`
   - `Church, A. (1936)` → `Church, Alonzo. 1936. “A Note on the Entscheidungsproblem.” Journal of Symbolic Logic 1 (1): 40–41. https://doi.org/10.2307/2269326.`
   - `Gödel, K. (1931)` → `Gödel, Kurt. 1931. “Über formal unentscheidbare Sätze der Principia Mathematica und verwandter Systeme I.” Monatshefte für Mathematik und Physik 38: 173–198. https://doi.org/10.1007/BF01700692.`
   - `Turing, A. (1936)` (corrected journal/volume/pages to match Turing's actual paper and supplied DOI `10.1112/plms/s2-42.1.230`; `"Journal of Mathematics 58, 345-363"` was Church's 1936 *American Journal of Mathematics* paper) → `Turing, Alan M. 1936. “On Computable Numbers, with an Application to the Entscheidungsproblem.” Proceedings of the London Mathematical Society, ser. 2, 42 (1): 230–265. https://doi.org/10.1112/plms/s2-42.1.230.`
   - `9.95 Neumann, J. (1966)` (stray `9.95` prefix removed) → `von Neumann, John. 1966. Theory of Self-Reproducing Automata. Edited by Arthur W. Burks. Urbana: University of Illinois Press.`
