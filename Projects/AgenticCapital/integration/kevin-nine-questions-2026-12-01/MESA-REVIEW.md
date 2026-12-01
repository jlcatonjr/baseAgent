# The paper's claim about Mesa and Mesa-LLM, checked against their source

For Jim, then Kevin. 1 December 2026. Drafted by Claude (baseAgent) from a direct reading of Mesa's and Mesa-LLM's
source code. No code from either project was run. Not yet reviewed by the authors.

## 1. The claim

From the introduction of Kevin's draft (Jim's copy of 30 November), in the harness paragraph:

> Whereas Mesa-LLM integrates LLMs within Mesa's existing agent-based framework, baseAgent leads with requirement of
> capabilities. Mesa's agents can access the simulation. That provides a path of escape for LLMs exploiting
> privileges attributed to their tools. Any tool called by a Mesa agent can potentially act on the simulation if
> malicious code is injected.

## 2. What was read

| Source | Version read | Where |
|---|---|---|
| Mesa-LLM, latest release | tag `v0.3.2` (26 April 2026), commit `4d06248` | `github.com/projectmesa/mesa-llm` (redirects to `github.com/mesa/mesa-llm`) |
| Mesa-LLM, development branch | `main` at `27a1fd1` (4 November 2026), unreleased | same |
| Mesa | `main` at `35bfb12` (1 December 2026) | `github.com/projectmesa/mesa` |
| baseAgent | this repository's working tree | `baseagent/agent.py`, `baseagent/capability.py` |

**How the clones were handled.** Both projects were shallow-cloned into a scratch folder and read only. Line
references below are to those versions.

**Why both Mesa-LLM versions.** They differ on the very point at issue, so the paper has to say which one it
describes. The release is what a reader would install today.

**The threat model used.** This is what baseAgent is built to guard against, for an LLM-augmented agent:

- the LLM is treated as possibly adversarial;
- it must not gain authority it wasn't granted;
- it must not use the authority of the code that calls it (the confused deputy);
- and it should touch the simulation only through a narrow, mediated boundary.

## 3. Findings

### 3.1 Mesa-LLM never runs the LLM's output as code

- **No code-execution sink.** The package has no `eval`, `exec`, `compile`, `subprocess` or `os.system` anywhere. The
  one `pickle.load` (`recording/agent_analysis.py:48`) loads a saved recording file for offline analysis. Its input is
  not the LLM's.
- **How a tool call is handled** (`tools/tool_manager.py`, `_process_tool_call`, lines 272–365 on `main`; the same
  logic at `v0.3.2`):
  - The LLM can name only a tool already registered with the agent's tool manager. An unknown name is refused.
  - Its arguments are parsed as JSON, never evaluated.
  - Arguments are filtered to the tool function's own parameters, with simple type coercion.
  - The framework then sets the `agent` argument itself, after filtering. So the LLM cannot substitute a different
    agent. On `main`, actions also refuse any LLM-supplied value for a framework-injected argument
    (`actions/action_manager.py:1067`).

**Consequence for the claim.** "If malicious code is injected" describes the wrong attack. The LLM cannot inject code
through Mesa-LLM. What it can do is choose which tool runs, and with what arguments.

**Why the clause can't be rescued.** If malicious *code* did run inside the simulation's process, it could reach the
whole simulation under baseAgent's Python core too. baseAgent's own documentation says that in Python its least
authority is "discipline + trust, not a runtime boundary," and that reflection (`gc`, closures, module globals) can
reach past an agent's grants (`baseagent/capability.py`, lines 8–13). So the clause marks no difference between the
two frameworks.

### 3.2 Mesa agents hold the whole simulation, and Mesa-LLM's tools receive the agent

- **Mesa agents hold the simulation.** A Mesa agent keeps a reference to the whole model: `self.model = model`
  (`mesa/agent.py:84`). Through it, an agent can reach every other agent, the space and the random number generator.
  This is normal ABM design, and it is no flaw for agents whose code the modeller wrote. "Mesa's agents can access the
  simulation" is accurate.
- **Mesa-LLM agents are Mesa agents.** `LLMAgent` subclasses `mesa.Agent` (`llm_agent.py`, which imports
  `mesa.agent.Agent`). "Mesa-LLM integrates LLMs within Mesa's existing agent-based framework" is accurate.
- **Every tool that asks for the agent gets the agent.** If a tool declares an `agent` parameter, the framework passes
  it the whole `LLMAgent`, and with it `agent.model` (`tool_manager.py`, "automatic agent parameter injection"). So a
  tool's reach is bounded by what its author wrote, not by a grant.
  - The development branch calls its default tool sets "read-only" (`tools/defaults.py`). Nothing enforces that: a
    "read-only" tool that receives the agent can still change the simulation.

### 3.3 In the current release, every LLM agent gets world-changing tools by default

These facts are from `v0.3.2`, the latest release:

- **The built-ins register on import.** Importing the package registers three built-in tools in a global registry
  (`mesa_llm/__init__.py:3` imports `tools/inbuilt_tools.py`). They are `move_one_step`, `teleport_to_location` and
  `speak_to` (`inbuilt_tools.py`, lines 67, 157 and 195).
- **Every agent starts with all of them.** Each agent's tool manager starts as a copy of that registry
  (`tool_manager.py:49`, `self.tools = dict(_GLOBAL_TOOL_REGISTRY)`; each `LLMAgent` builds one, `llm_agent.py:86`).
- **Every tool is offered to the LLM unless the modeller narrows it.** Reasoning offers all of them when no selection
  is passed (`get_all_tools_schema`, `tool_manager.py:70–79`; `reasoning/react.py:114`).
- **What that lets an LLM agent do, unless the modeller narrows its tools:**
  - **Move anywhere.** `teleport_to_location` moves the agent to any coordinates, whatever the model's own movement
    rules (`inbuilt_tools.py:157–192`).
  - **Write into any agent's memory.** `speak_to` writes a message into the memory of any agent in the model, chosen
    by id, with no limit of distance or relationship (`inbuilt_tools.py`, from line 195).
  - **Reach other agents' prompts.** The recipient's next reasoning prompt includes its communication history
    (`reasoning/react.py:57–62`).

**This is the authority problem baseAgent targets.** Authority is ambient, granted by default and not attenuated:

- An agent can act beyond the model's own rules.
- One LLM agent's text enters other LLM agents' prompts. A misled or adversarial agent can therefore steer others
  (prompt injection that spreads), and each of them acts through every tool it holds.
- No code needs to be injected for any of this.

**The pathway, and its limits (v0.3.2).**

1. **Prompt.** Each turn, an LLM agent's prompt holds its memory, its communication history and its observation
   (`reasoning/react.py:57–66`). The observation lists nearby agents' positions and their `internal_state` strings
   (`llm_agent.py`, around lines 250–270). In 0.3.2, `internal_state` is set by the modeller, and no built-in tool
   writes to it.
2. **Reply.** The reply names registered tools and gives their arguments, as data (§3.1).
3. **Tool.** A tool that declares an `agent` parameter is handed the agent, and so `agent.model` (§3.2).
4. **Defaults.** Every LLM agent holds `move_one_step`, `teleport_to_location` and `speak_to` unless the modeller
   narrows its tools (above).
5. **Spread.** `speak_to` writes into a recipient's memory, which enters that recipient's next prompt (step 1). This
   is the built-in channel by which one LLM's text reaches another LLM.

**Limits of the default pathway.**

- **What the built-ins can change.** Only the calling agent's own position, and other agents' memories. They can't
  remove agents, change payoffs or alter other agents beyond their memory.
- **Wider reach.** That needs a modeller-written tool. The framework doesn't narrow such a tool's authority to its
  purpose, because it can be handed the agent.
- **What starts it.** The text the pathway carries can start in one model's own errors or adversarial behaviour.
  Other external text enters only if a tool's result carries it back into memory; built-in tools don't.

**The development branch closes the default.** On `main`, tools and actions are opt-in. "`None` and `[]` expose no
tools" and no actions (`llm_agent.py:177–184`). The tool-set factories return empty sets (`tools/defaults.py`). The
built-ins (`actions/builtins.py`) are actions to be granted explicitly, and `teleport_to_location` now checks bounds
and occupancy. This is a least-privilege default. Three limits remain:

- It is not yet released.
- It is enforced by convention, not by a boundary (§3.2).
- A granted `speak_to` still reaches any agent in the model.

### 3.4 What baseAgent does differently, stated no more strongly than its code supports

- **No back-reference.** A baseAgent agent holds no reference to the simulation. It reaches the world only through
  the capabilities in its endowment (`baseagent/agent.py`, module docstring and `cap()`; `baseagent/capability.py`:
  "no global registry, no ambient `model` back-reference").
- **Grant-only.** An endowment changes only by an explicit grant of a new capability (`augmented`) or an explicit swap of one already held (`replaced`) (`capability.py`, lines 81–100).
- **The Python ceiling.** In Python this is a design discipline, not an enforced boundary (§3.1). baseAgent's stronger
  isolation for LLM agents (separate WebAssembly instances or processes, "Layers B/C") is described in its
  specifications as an operator step. It was not used in this paper.
- **What this paper actually relied on.** In Experiment 1 the model's reply could do one thing only: pick one option,
  by index, from a menu the harness computed. No tool was offered and nothing in the reply was run. That is the
  confinement that held here (draft §3.3).

## 4. Verdict on each sentence

| Sentence | Verdict | Why |
|---|---|---|
| "Mesa-LLM integrates LLMs within Mesa's existing agent-based framework" | Accurate | `LLMAgent` subclasses `mesa.Agent`. |
| "baseAgent leads with requirement of capabilities" | Accurate in design; unclear wording | Agents reach the world only through granted capabilities. In Python that is discipline, not enforcement. |
| "Mesa's agents can access the simulation" | Accurate | `mesa/agent.py:84`. Normal ABM design; a concern only once an LLM steers what the agent does. |
| "That provides a path of escape for LLMs exploiting privileges attributed to their tools" | Overstated | The LLM can't escape the tool set or run code. The real point is narrower: the tools it may call receive the whole agent, and so the whole simulation, and in the current release every LLM agent gets world-changing tools by default. |
| "Any tool … can potentially act on the simulation if malicious code is injected" | Inaccurate | The LLM's output is never run as code (§3.1). The threat is malicious *text*: prompt injection that steers which tool runs and with what arguments. Injected code would defeat baseAgent's Python core too. |

## 5. Recommended replacement text

To replace the four sentences from "Whereas Mesa-LLM…" to "…if malicious code is injected":

> Mesa-LLM (Mesa Team 2026) adds LLM agents to Mesa (ter Hoeven et al. 2025). A Mesa agent holds a reference to the
> whole simulation, and any tool its LLM calls can be handed that agent. In Mesa-LLM's current release, every LLM agent
> is offered built-in tools by default, including tools that move it anywhere in space and that write messages into
> any other agent's memory, and so into that agent's next prompt. The LLM runs no code of its own, but its replies
> choose which tools run and with what arguments. So text that misleads one LLM agent, including text written by
> another, can move that agent anywhere and carry the text on to other agents' prompts; and any tool the modeller adds
> can be handed the agent, and through it the whole simulation. baseAgent starts from the other end: by design,
> an agent has no reference to the simulation and holds only the capabilities granted to it. In our experiments, a model's
> reply could do one thing only: choose one option from a menu the harness computed.

Suggested footnote, so that the comparison isn't dated by Mesa-LLM's next release:

> We describe Mesa-LLM 0.3.2, its latest release when we wrote. Its development version makes tools and actions
> opt-in, with none granted by default. A tool granted to an agent can still be handed the agent, and through it the
> simulation.

**Why this wording.**

- **Each sentence is pinned to code read above.** The default tools are in §3.3. The "handed that agent" point is in
  §3.2. "Runs no code of its own" is in §3.1.
- **The attack named is the one the code permits.** Prompt injection, spreading through `speak_to` into other agents'
  prompts, replaces code injection.
- **The contrast is limited to what baseAgent's code shows.** It speaks of design ("starts from the other end"), not an
  enforced boundary. It rests the paper's own security claim on what Experiment 1 actually did: an index into a
  computed menu.
- **"Can be handed," not "is handed."** Only tools that declare an `agent` parameter receive it.
- **The footnote** keeps the comparison fair to Mesa-LLM's own progress.

**Kevin may want it shorter.** If so, the minimum fix is to:

- cut "if malicious code is injected";
- replace "path of escape" with "the tools an LLM calls can be handed the whole simulation";
- keep the version footnote.

## 6. References (verified 1 December 2026)

Verified on 1 December 2026 (Crossref and PyPI) and entered in `references/bibliography.bib` as `terHoeven2025Mesa3` and
`MesaTeam2026MesaLLM` (`FOLLOWUPS.md` §2).

- **Mesa.** ter Hoeven, Ewout, Jan Kwakkel, Vincent Hess, Thomas Pike, Boyu Wang, rht, and Jackie Kazil. 2025. "Mesa
  3: Agent-based modeling with Python in 2025." *Journal of Open Source Software* 10 (107): 7668.
  https://doi.org/10.21105/joss.07668.
  - Source: Mesa's `CITATION.cff`, its "preferred-citation", confirmed against Crossref, whose capitalization of the
    title is used.
- **Mesa-LLM.** Mesa Team. 2026. *Mesa-LLM: Generative Agent-Based Modeling with Large Language Models Empowered
  Agents*. Version 0.3.2, released 26 April 2026. MIT License. https://github.com/mesa/mesa-llm.
  - Source: the package's `pyproject.toml` at tag `v0.3.2`, and PyPI (uploaded 2026-04-26). PyPI's author field is
    empty; "Mesa Team" is the maintainers' name. The project has no citation file, so it is cited as software.

## 7. Limits of this review

- **Version.** It covers Mesa-LLM `v0.3.2` and `main` of 4 November 2026; later commits may change §3.3.
- **Code only.** Nothing was run. The findings rest on reading the source, not on a demonstration.
- **The LLM's own provider.** Mesa-LLM calls models through LiteLLM. Whether a model provider could act beyond the
  reply was outside scope.
- **Mesa only.** The replacement text speaks of Mesa only. Whether other ABM frameworks give agents a reference to the
  simulation was not checked, so the text doesn't say "most frameworks."
