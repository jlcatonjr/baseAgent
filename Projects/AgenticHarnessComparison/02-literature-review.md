# Literature / Documentation Review: External Agentic Harnesses

Prepared by: Claude Code (ResearchTeam literature-review-expert / primary-producer roles, baseAgent)
Date: 2026-09-03
Citation style: Chicago Author-Date (17th edition); sources in `references/bibliography.bib`.
Status: **Phase-2 deliverable.** Every external mechanism below carries a source **fetched
2026-09-03**; source-verification dossiers with verbatim excerpts are the working record.

---

## 0. Verification status (read first — binding)

- **Fetch discipline.** Every claim about an external system was obtained by fetching **official
  documentation** (DOCS), one **peer-reviewed-adjacent preprint** (PRIMARY — MetaGPT), or an
  official **source repository** (labelled), on **2026-09-03**. Nothing here is from model memory.
- **Well-formed ≠ resolved.** A reachable docs page proves it exists and matches its title; the
  specific mechanism claim is the **verbatim excerpt** captured in the dossier and quoted below.
- **Source-type labels.** DOCS = official vendor docs; PRIMARY = arXiv paper; BLOG = vendor blog
  (never load-bearing alone). Most framework claims are DOCS — correct and disclosed, never dressed
  up as peer-reviewed.
- **UNVERIFIED is named, not guessed.** Items a fetch did not return are flagged in §8, not filled.
- **Redirect provenance (Anthropic).** Requested `docs.anthropic.com` / `docs.claude.com` URLs
  301/302/307-redirect to `code.claude.com/docs` and `platform.claude.com/docs`; those redirect
  targets are the current official docs and are the source of every Claude DOCS quote.

The comparison dimensions D1–D5 are defined in `00-topic-scoping-and-research-plan.md` §3; the
agentteams baseline they map against is `01-agentteams-feature-inventory.md`.

**Dimension-1 literature base (reuse, not redo).** The POLA / object-capability / agent-privilege
theory that underpins the security dimension is **not re-surveyed here**; it was established in
`Projects/SecurityPOLA/01-literature-review.md` [@securitypola_litreview_baseAgent], whose
bibliography carries the VERIFIED primary sources (Saltzer & Schroeder 1975; Miller 2006; OWASP
LLM Top 10; Macaroons/Biscuit). This review consumes that base and extends it to the *comparative*
question — which external harnesses enforce capability limits and how — rather than re-deriving the
principles.

---

## 1. OpenAI Agents SDK  *(equal-depth target — full D1–D5)*

Source: OpenAI Agents SDK docs, `openai.github.io/openai-agents-python` (DOCS, 2026-09-03)
[@openai_agents_sdk_docs]. Chosen as the anti-bias equal-depth competitor because it carries
explicit mechanisms under every dimension.

- **D1 Security — runtime-enforced guardrails + approval.** Input guardrails "run concurrently with
  the agent's execution" (default) or in a blocking mode that "runs and completes *before* the agent
  starts … preventing token consumption and tool execution"; a triggered tripwire raises
  `InputGuardrailTripwireTriggered` / `OutputGuardrailTripwireTriggered` and halts the run. **Tool
  guardrails** "wrap `FunctionTool` instances and let you validate or block calls to those tools
  before and after execution." Human-in-the-loop is a real pause/resume state machine: with
  `needs_approval`, "the run pauses and pending items appear in `result.interruptions`," resumed via
  `state.approve(...)` / `state.reject(...)`. This is **enforcement in code**, not advisory text.
- **D2 Division of labor.** An agent is "an LLM configured with instructions, tools, and optional
  runtime behavior such as handoffs, guardrails, and structured outputs." Specialization is by the
  **manager pattern** (`as_tool()`, the manager "retains control of the conversation") or by
  handoffs (peer agents that "take over the conversation").
- **D3 Structured coordination.** **Handoffs** "are represented as tools to the LLM" (a handoff to a
  refund agent becomes a `transfer_to_refund_agent` tool), customizable via `handoff()`,
  `input_type`, `on_handoff`, `input_filter`. The **Runner** executes the loop: each turn calls the
  LLM, ends on final output ("text output with the desired type, and there are no tool calls"),
  otherwise runs tool calls / applies handoffs and re-loops, bounded by `max_turns`. Docs give
  explicit **LLM-orchestration vs. code-orchestration** guidance.
- **D4 Other.** **Tracing** is "enabled by default," auto-wrapping LLM generations, tool calls,
  guardrails, and handoffs in spans feeding a "Traces dashboard." **Sessions** auto-persist
  conversation history (`SQLiteSession`). **Model-agnostic** via per-agent models plus LiteLLM /
  Any-LLM adapters.
- **D5 Its own first-class target.** Coordination and safety are **executable library code** — the
  Runner loop, guardrail functions, approval interruptions, tracing UI, provider-agnostic models —
  and the design philosophy is "few enough primitives to make it quick to learn," the opposite of a
  generated multi-file governance tree.

## 2. Claude Agent SDK & Claude Code subagents

Source: Anthropic docs, `code.claude.com/docs` (DOCS, 2026-09-03) [@claude_agent_sdk_docs]; sandbox
rationale from Anthropic engineering (BLOG) [@claude_code_sandboxing_blog].

- **D1 Security — the strongest runtime/OS enforcement surveyed.** A **six-step permission
  evaluation** runs on every tool call: **Hooks → Deny → Ask → Mode → Allow → `canUseTool`**. Deny
  rules block "even in `bypassPermissions` mode"; `allowed_tools` "does not constrain
  `bypassPermissions`." **Hooks are deterministic enforcement**: a `PreToolUse` hook can block, and
  "Exit 2 blocks whether or not you print JSON: even a JSON `permissionDecision` of `"allow"` can't
  override it." An **OS-level sandbox** enforces filesystem and network isolation "for every Bash
  command and its child processes" (macOS Seatbelt; Linux bubblewrap + a socat proxy), with
  **protected paths** that self-modification cannot lift ("an `allowWrite` entry … doesn't lift the
  protection"). The engineering blog reports sandboxing "reduces permission prompts by 84%" and
  motivates it by SSH-key exfiltration risk (BLOG — supporting, not load-bearing).
- **D2 Division of labor.** Subagents are Markdown files with front matter (`name`, `description`,
  `tools` allowlist, `disallowedTools` denylist, `model`, `permissionMode`, `maxTurns`, `isolation`,
  …). Capability is enforced by **omission**: "A tool you leave out isn't in the subagent's session
  at all." A defined resolution order governs model selection.
- **D3 Structured coordination.** The main agent delegates through the **Agent tool**; each subagent
  runs in **context isolation** ("only its final message returns to the parent"); **parallelization**
  is native; **depth / concurrency / spend caps** are runtime-enforced numeric ceilings
  (`CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH`, `…MAX_CONCURRENT_SUBAGENTS`, `maxBudgetUsd`). A
  **`Workflow` tool** moves large-scale orchestration into a script "the runtime executes outside
  the conversation context." Subagent output is **scanned for instruction-shaped patterns** before
  the parent reads it — a mechanical data/instruction boundary.
- **D4 Other.** First-class **MCP** integration (`mcp__server__tool` naming, explicit permission
  gating), sessions with resume/fork, and auto-loaded skills/commands/memory (`CLAUDE.md`).
- **D5 Its own first-class target.** Runtime- and OS-enforced controls a documentation generator
  structurally cannot provide: deny-beats-bypass, hooks-as-enforcement, an OS sandbox,
  unliftable protected paths, capability-by-tool-omission, bounded delegation, output neutralization.

## 3. LangGraph (LangChain)

Source: LangChain docs, `docs.langchain.com` (DOCS, 2026-09-03) [@langgraph_docs]; edgeless-routing
corroboration [@langgraph_command_blog] (BLOG).

- **D3 Structured coordination — its centre of gravity.** The **`StateGraph`** builder is primary
  ("cannot be used directly … You must first call `.compile()`"). A typed **state schema**
  (`TypedDict`/Pydantic) is "the input schema to all Nodes and Edges," with **reducers** via
  `Annotated`, unconditional `add_edge`, `add_conditional_edges` (a "routing function"), `START`/
  `END`, `Command` (update state + route in one step), and `Send` (map-reduce fan-out). This is the
  most fully verified dimension for any system here.
- **D1 Security — human-in-the-loop.** `interrupt()` "pause[s] graph execution at specific points
  and wait[s] for external input"; on interrupt LangGraph "saves the graph state … and waits
  indefinitely," resumed by `Command(resume=...)`. Static `interrupt_before`/`interrupt_after` act
  as approval gates. Platform **auth** (`@auth.authenticate`, `@auth.on` returning a resource-filter
  dict, JWT/RBAC) is wired via `langgraph.json`.
- **D2 Division of labor.** Agents are **nodes/subgraphs**; handoffs are a tool returning a
  `Command` that updates a state variable and routes, navigating the parent graph via
  `Command.PARENT`. A separate `langgraph-supervisor` library provides hierarchical supervision
  (PARTIAL — reference index only, see §8).
- **D4 Other — durable state.** **Checkpointers** persist thread-scoped state (Postgres/SQLite/
  InMemory savers), enabling "conversation continuity, human-in-the-loop, time travel, and fault
  tolerance"; **stores** hold long-term cross-thread memory; **streaming** exposes values/updates/
  messages/custom/debug modes.
- **D5 Its own first-class target.** "A low-level orchestration framework and runtime for … 
  long-running, stateful agents": durable execution that resumes "from where they left off,"
  human oversight "at any point," and mixing "deterministic, hand-coded steps with LLM-driven
  agentic steps in the same graph." Stateful, durable, controllable graph execution is the axis
  agentteams has no column for.

## 4. Microsoft AutoGen / AG2

Source: AutoGen docs, `microsoft.github.io/autogen` v0.2 and stable (DOCS, 2026-09-03)
[@autogen_docs]; AG2 fork [@ag2_repo] (official source repo, DOCS). **Fork note:** the ag2ai repo
self-describes as "AG2 (formerly AutoGen)"; Microsoft maintains distinct **v0.2** (conversation API)
and **stable/v0.4** (event-driven `Team`) trees. "Maintenance-mode" framing was BLOG-only —
excluded (§8).

- **D2 Division of labor.** v0.2 classes: `ConversableAgent` (generic conversers), `AssistantAgent`
  ("act as an AI assistant, using LLMs by default but not requiring human input or code execution"),
  `UserProxyAgent` ("a proxy agent for humans, soliciting human input … at each interaction turn").
- **D3 Structured coordination — emergent group chat.** A `GroupChat` "is orchestrated by a special
  agent type `GroupChatManager`," with speaker-selection strategies `round_robin` / `random` /
  `manual` / `auto` ("the default … selects agents using the Group Chat Manager's LLM"). Stable adds
  `RoundRobinGroupChat` and `SelectorGroupChat` **Teams**, which are "stateful and maintain the
  conversation history"; each agent "broadcasts its response to all other agents."
- **D1 Security.** `human_input_mode` = NEVER / TERMINATE / ALWAYS is a first-class dial; the
  `UserProxyAgent` auto-executes detected code blocks unless `code_execution_config=False`.
- **D5 Its own first-class target.** **Emergent, LLM-driven conversational coordination** among peer
  agents (`auto` speaker selection decides turn order at runtime; broadcast-to-all shared context) —
  the coordination substrate is the conversation itself, not a declarative routing table. AG2 adds an
  auditable transport: a "Hub that owns the registry, the write-ahead log, and the audit trail."

## 5. CrewAI

Source: CrewAI docs, `docs.crewai.com` (DOCS, 2026-09-03) [@crewai_docs].

- **D2 Division of labor — persona-first.** An agent is authored by natural-language identity:
  **role** ("the agent's function and expertise"), **goal** ("the individual objective that guides
  the agent's decision-making"), **backstory** ("context and personality … enriching interactions").
- **D3 Structured coordination.** A **Crew** is "a collaborative group of agents working together to
  achieve a set of tasks," with a swappable **`process`**: `sequential` (default) or `hierarchical`,
  the latter requiring a `manager_llm`/`manager_agent` that "allocates tasks … reviews outputs, and
  assesses task completion." **Tasks** carry description, responsible agent, and required tools.
- **D1 Security.** **Task guardrails** validate/transform outputs "before they are passed to the
  next task," function-based or LLM-based, with retry that "Defaults to 3"; native code execution is
  deprecated in favor of E2B/Modal sandboxes.
- **D4 Other.** A **unified LLM-analyzed `Memory`** ranks recall by "similarity, decay, and
  importance," organized in "a hierarchical tree of scopes."
- **D5 Its own first-class target.** Persona ergonomics (role/goal/backstory) and the Crew+process
  switch as the primary authoring surface — low-ceremony team assembly.

## 6. MetaGPT

Source: Hong et al. 2023, arXiv:2308.00352 (PRIMARY) [@metagpt_paper]; official repo
[@metagpt_repo] (DOCS). The only peer-reviewed-adjacent source in the set.

- **D2 Division of labor — SOP software roles.** Fixed roles mirror a software org: Product Manager
  ("formulating a detailed PRD"), Architect ("translates the requirements into system design
  components, such as File Lists, Data Structures, and Interface Definitions"), Project Manager
  ("undertakes task distribution"), Engineer, and QA Engineer ("formulates test cases").
- **D3 Structured coordination — assembly line + shared message pool.** MetaGPT "utilizes an
  assembly line paradigm to assign diverse roles"; a "shared message pool … allows all agents to
  exchange messages directly," and a publish–subscribe mechanism means "an agent activates its
  action only after receiving all its prerequisite dependencies." "`Code = SOP(Team)` is the core
  philosophy."
- **D4 Other — standardized artifacts.** Agents "generate structured outputs, such as high-quality
  requirements documents, design artifacts, flowcharts, and interface specifications."
- **D5 Its own first-class target.** Encoding **Standardized Operating Procedures into prompt
  sequences** to reduce cascading hallucination — a domain-specific, opinionated software-factory
  pipeline rather than a general governance layer.

## 7. GitHub Copilot agents

Source: VS Code docs `code.visualstudio.com` and GitHub docs `docs.github.com` (DOCS, 2026-09-03)
[@copilot_agents_docs].

- **D2 Division of labor.** **Custom agents** ("previously known as custom chat modes") are defined
  in a `.agent.md` file under `.github/agents`, with front-matter `description` / `tools` / `model`;
  the body "is prepended to the user chat prompt." *(Note the striking convergence: this is the same
  `.github/agents/*.agent.md` + front-matter shape agentteams targets as a Copilot adapter — see
  agentteams D4.4.)*
- **D3 Structured coordination.** A **cloud coding agent** can be assigned issues (assignee
  "Copilot") or triggered by `@copilot` on a PR; it "can work independently in the background," and
  "automates branch creation, commit message writing, and pushing."
- **D1 Security.** VS Code "asks for your approval before the agent runs actions that modify files,
  run commands, or access external resources," auto-approves a safe set and **blocks risky ones such
  as `rm` and `del`**, configurable via `chat.tools.terminal.autoApprove` allow/deny lists; sandboxed
  commands are auto-approved. A hard human-approval-**before-merge** mandate was not found (§8).

---

## 8. UNVERIFIED / caveats carried forward (must not become load-bearing in Phase 3)

- **OpenAI default-model string** returned by the models-page fetch reads like a summarizer artifact
  — excluded.
- **LangGraph durability modes** (exit/async/sync) and the explicit word "cyclic": obtained via
  WebSearch summary / inferred from `Command` edgeless-routing, not a clean full-page fetch —
  labelled PARTIAL. The `langgraph-supervisor` body was not opened (reference index only).
- **AutoGen stable `UserProxyAgent`** definition not returned by fetch (v0.2 verified); **AG2
  maintenance-mode** framing BLOG-only — excluded. AutoGen dedicated memory page not fetched.
- **CrewAI** dedicated Tools page not fetched (tool-use verified via agents/tasks pages).
- **MetaGPT ICLR 2024 venue** not confirmed on the fetched abstract page — cited as arXiv preprint;
  ICLR not relied upon.
- **Copilot** pre-merge human-approval mandate — UNVERIFIED, not asserted.

These are **sourcing limitations of this study**, not capability gaps of the systems (per the §6
methodology in the scoping doc).

## 9. What this review establishes for Phase 3

Every surveyed system has a verified mechanism under **at least one** D1–D4 dimension, so the
comparison is like-for-like, not strawman. The sharpest structural finding — carried into the
analysis — is the **enforced-vs-declared** axis: the runtime harnesses (Claude Agent SDK, OpenAI
Agents SDK) and stateful runtimes (LangGraph) **execute** their coordination and safety in code,
whereas agentteams' comparable controls are largely **declared** governance the host is asked to
honor (`01-agentteams-feature-inventory.md` gap G3). Phase 3 scores this honestly under the frozen
rubric, and credits each competitor's D5 axis that agentteams has no column for.
