# Comparative Analysis: agentteams vs. External Agentic Harnesses

Prepared by: Claude Code (ResearchTeam main-analysis-expert / primary-producer roles, baseAgent)
Date: 2026-09-03
Status: **Phase-3 deliverable.** Applies the **frozen rubric** from
`00-topic-scoping-and-research-plan.md` §4. agentteams cells cite
`01-agentteams-feature-inventory.md` (INTERNAL, path-grounded); external cells cite
`02-literature-review.md` and `references/bibliography.bib` (fetched 2026-09-03).

---

## 0. Rubric legend

Cell levels (frozen in §4, with the `@adversarial` enforced/declared split):

- **NE** = Native-Enforced — a first-class mechanism the runtime *enforces in code/OS*.
- **ND** = Native-Declared — first-class, but exists as instruction/convention with no runtime
  enforcement of its own (may be enforced by a *host* harness — noted as "ND→host" where so).
- **C** = Composable from the framework's primitives. **L** = Library-dependent (external add-on).
- **Ad** = Absent-by-design (a defensible omission). **Ag** = Absent-gap. **U** = Unverified.

**The load-bearing distinction (from the audit): agentteams is a different *kind* of system.** It is
a governance-and-artifact **generator** that emits Markdown personas, a constitution, reference data,
and some Python tooling, which then run **on top of a host harness** (Claude Code or GitHub Copilot —
`01-…-inventory.md` D4.4). The runtimes in this study (Claude Agent SDK, OpenAI Agents SDK, LangGraph)
are that execution substrate. So many agentteams controls are **ND that become enforced only because
the host harness enforces them** — e.g. its `tools:` capability declarations (D1.4) are enforced by
Claude Code's permission model, *the very system in §2 of the review*. This layering is the analysis's
central finding (§4) and the honest answer to "are you comparing a prose constitution to executed
code?" — largely, yes, and the map says so per cell.

---

## 1. Security (D1)

| Sub-mechanism | agentteams | OpenAI SDK | Claude SDK | LangGraph | AutoGen/AG2 | CrewAI | MetaGPT | Copilot |
|---|---|---|---|---|---|---|---|---|
| D1a Instruction-authority / injection stance | **ND** (C-1..C-4) | C (input guardrail) | NE (output scan) | Ag | Ag | Ag | Ag | Ag |
| D1b Per-agent tool-capability limit | ND→host | NE (tools list) | **NE** (omission) | C | C | C | C | NE (tools f.m.) |
| D1c Runtime permission gating / deny | ND→host | NE (guardrails) | **NE** (6-step, deny>bypass) | C (interrupt) | ND (`code_exec=False`) | NE (task guardrail) | Ag | NE (approve+deny) |
| D1d OS sandbox (fs/network) | **ND→host** (emits Seatbelt + Claude/Goose sandbox config; enforcement **U**) | Ag | **NE** (Seatbelt/bubblewrap) | Ag | Ag | L (E2B/Modal) | Ag | NE (sandbox mode) |
| D1e Human-in-the-loop approval | ND (waiver flow) | NE (interruptions) | NE (canUseTool) | **NE** (interrupt()) | NE (human_input_mode) | C | ND (SOP) | NE (approval dialog) |
| D1f Destructive clearance / decision signing | **NE** (enforce_decision_signing) + ND (C-5) | Ag | Ag (deny rules≈) | Ag | Ag | Ag | Ag | Ag |

**Reading.** On *runtime-enforced* security, the **Claude Agent SDK is the strongest** (deny-beats-
bypass, hooks-as-enforcement, OS sandbox, unliftable protected paths — review §2), with OpenAI SDK,
CrewAI and Copilot each enforcing a subset. agentteams' distinctive security contributions are two
the runtimes lack — **one designed-but-declared, one actually-enforced**: (i) an
**instruction-authority ordering** and explicit
**content-is-data** injection stance (D1a — ND, a *designed* control most runtimes lack; Claude's
output-scan (NE) and the OpenAI SDK's pre-execution input guardrail (C) partially overlap it), and
(ii) **fail-closed decision signing** (D1f —
NE in its own gate: an unsigned authorizing row is refused). A third, distinctive contribution is
the **generative OS-confinement emitter** (D1d, D1.10): agentteams *emits* the sandbox boundary —
a macOS Seatbelt profile plus sandbox configuration for **both the Claude and Goose provider
namespaces** — that the provider harness is *configured* to enforce (enforcement unverified). This is
real "harness sandboxing that cooperates with each provider," and it is **cross-provider**, which no
runtime here offers (each enforces only its own). It is **ND→host** (agentteams generates; the host is
configured to enforce at runtime), with honest caveats: Goose emission is macOS-only (Linux uses
baseAgent's own outside-in boundary), it carries **no pinnable release tag** a consumer can guarantee,
and runtime enforcement is **UNVERIFIED** until a platform deny test passes. **Scope note (guards
against the inverse error):** confinement Layers A (Endo/SES compartment) and B (WASM/WASI substrate)
are **baseAgent / CapabilityArchitecture** runtime substrate, *not* agentteams-emitted — agentteams'
only slice of that four-layer model is Layer D (= D1.10); crediting agentteams with SES/WASM
confinement would be the inverse of the under-crediting error corrected here. Everything else in
agentteams' D1 is likewise **ND→host**: real only to the extent the host harness enforces it — gap
**G3** made precise, but "delegates the *enforcement*" is not the same as "provides no confinement."
One even-handedness note: decision signing (D1f) is scored **NE** because agentteams' own gate refuses
an unsigned authorizing row *in code* (verifiable by reading the gate) — a firmer enforcement basis
than the emitted OS boundary, though neither was independently deny-tested in this study.

## 2. Division of labor (D2)

| Sub-mechanism | agentteams | OpenAI SDK | Claude SDK | LangGraph | AutoGen/AG2 | CrewAI | MetaGPT | Copilot |
|---|---|---|---|---|---|---|---|---|
| D2a Roles as first-class artifacts | **ND** (37 persona files, host-run) | NE (Agent) | NE (subagent md) | C (nodes) | NE (agent classes) | NE (role/goal/backstory) | NE (SOP roles) | NE (.agent.md) |
| D2b Per-role capability declaration | **ND→host** (tools f.m.) | NE | NE | C | ND | C | ND (fixed) | NE |
| D2c Auditor / producer role separation | **ND** (read-only vs producing) | Ad | Ad | Ad | Ad | Ad | ND (QA role) | Ad |

**Reading.** Role specialization is where agentteams is **most peer-competitive** — 37 declared roles
in a governance hierarchy is richer than any competitor's default, and only agentteams and MetaGPT
ship a first-class **auditor/producer separation** (agentteams' read-only governance tier; MetaGPT's
QA role). But note the ceiling: agentteams **generates** the role files that a host harness then runs;
its per-role capability limit (D2b) is the *same* Claude/Copilot `tools:` front matter, enforced by
those hosts, not by agentteams.

## 3. Structured coordination (D3)

| Sub-mechanism | agentteams | OpenAI SDK | Claude SDK | LangGraph | AutoGen/AG2 | CrewAI | MetaGPT | Copilot |
|---|---|---|---|---|---|---|---|---|
| D3a Orchestrator / router | ND (@orchestrator) | NE (Runner/handoffs) | NE (Agent tool) | **NE** (StateGraph) | NE (GroupChatManager) | NE (Crew process) | NE (assembly line) | C (cloud agent) |
| D3b Mandatory plan + machine ledger (CSV) | **ND** (Rule 9; script-assisted) | Ag | Ag | Ag | Ag | Ag | ND (PRD/tasklist) | Ag |
| D3c Dependency / parallelization analysis | **ND** (depends_on) | C | NE (concurrent caps) | NE (Send/edges) | Ag | Ag | NE (prereq subscribe) | Ag |
| D3d Consistency closeout / audit gate | **ND** (Rule 8 @conflict-auditor) | Ag | Ag | Ag | Ag | ND (task guardrail) | ND (QA) | Ag |
| D3e Stateful / durable coordination | **ND (coord ledger) / Ag (exec-checkpoint)** | ND (Sessions) | NE (resume) | **NE** (checkpointers) | NE (stateful Teams) | ND (memory) | ND (msg pool) | C |

**Reading.** Two different notions of "coordination" separate here. The runtimes coordinate
**execution** (Runner loops, state graphs, group chats — all NE); agentteams coordinates the
**process/governance** around execution: a **mandatory plan + machine-readable step ledger** (D3b)
and a **consistency-closeout audit gate** (D3d) that **no surveyed competitor has as a first-class
mechanism**. That is agentteams' clearest coordination contribution. On **durable/stateful
coordination** (D3e) the honest score is **split** (correcting an earlier flat "Absent"): agentteams
*does* have a **durable, file-backed, resumable coordination ledger** — the plan steps-CSV with its
`pending→done` `status` lifecycle and the append-only `.coord.csv` that the parallelization reference
calls verbatim "the durable source of truth" (plus Rule-10 work summaries) — so **process/governance
state is ND, not Absent**. What *is* genuinely absent is **execution checkpointing** (resuming a
running agent's execution state mid-flight): agentteams has no equivalent of LangGraph's checkpointers
or Claude/OpenAI session-resume, so that sub-notion is **Absent-gap (Ag)**. (baseAgent's own SQLite/Lima-VM
persistence is *baseAgent*, not agentteams, and is excluded here — the same provenance line the sandbox
fix turned on.) LangGraph still owns *execution*-durable state.

## 4. Other features (D4)

| Sub-mechanism | agentteams | OpenAI SDK | Claude SDK | LangGraph | AutoGen/AG2 | CrewAI | MetaGPT | Copilot |
|---|---|---|---|---|---|---|---|---|
| D4a Anti-fabrication citation/claim audit | **NE**(mech)/**ND**(semantic), fail-closed | Ag | Ag | Ag | Ag | ND (guardrail≈) | Ag | Ag |
| D4b Generated / living infra (regen+preserve) | **NE** (AGENTTEAMS fences) | Ad | Ad | Ad | Ad | Ad | Ad | Ad |
| D4c Cross-framework portability (adapters) | **ND** (watch; stale G2) | ND (LiteLLM models) | Ag | Ag | Ag | Ag | Ag | Ag |
| D4d Memory / retrieval index | ND (query-index/code) | NE (Sessions) | NE (memory/MCP) | **NE** (stores/checkpoint) | ND | NE (unified Memory) | NE (msg pool) | C |
| D4e Provenance / observability | **NE** (decision+security logs) | NE (tracing UI) | NE (hooks/logs) | NE (streaming/debug) | ND (audit trail AG2) | ND | ND (artifacts) | C |

**Reading.** D4 holds agentteams' **most differentiated** features, none of which any competitor
offers as a first-class mechanism: the **2-fold anti-fabrication citation/claim audit** (D4a — the
reason this very report is source-gated) and the **generated/living agent infrastructure** with
regenerate-vs-preserve regions (D4b). Enforcement here is **mixed**, and the map says so: D4a's
*mechanical* citation check and D4b's regeneration are enforced by agentteams' own scripts (NE), but
D4a's *semantic* claim audit is a declared prose protocol carried out by an agent (ND) — this very
audit is that ND layer in action. CrewAI's LLM task-guardrail is the nearest neighbour to D4a and is
far weaker (output validation, not source verification). agentteams also emits a **machine-checkable
eval/verification suite** (D1.10-class capability, inventory D4.8) — typed predicates that check its
own emitted routing/governance against the agent files — which no competitor emits from a team spec
(enforcement-in-CI UNVERIFIED). On **portability** (D4c) agentteams is conceptually ahead — it targets
multiple host frameworks — but the claim is currently **stale** (G2: the framework-watch snapshot was
29 days overdue), so it scores ND, not NE, and Phase 4 must not assert live portability. On
**observability** (D4e), the earlier "coarse logs" framing is corrected: agentteams is a *generator*,
so its native observability is **generation/governance/delivery provenance** — fingerprinted delivery
receipts, template-hash build logs, the machine-checkable eval suite, and defaults-provenance audit —
a **different kind** of observability than the OpenAI SDK's runtime **span-level tracing UI**, not a
weaker version of it. The loss on *execution* span-tracing is real; the two are different axes.

## 5. D5 — each competitor's own axis (symmetry; agentteams scored honestly)

Per the anti-bias requirement, the axis each system treats as first-class **that agentteams has no
column for**, and where agentteams therefore scores **Absent/weak**:

| System | Its first-class axis (D5) | agentteams on that axis |
|---|---|---|
| OpenAI SDK | Runtime-enforced guardrail *code* + tracing UI + provider-agnostic models, minimal primitives | **Absent** (generates docs; model-agnosticism only via host) |
| Claude SDK | Runtime/OS-enforced permission + sandbox substrate | **Absent for runtime enforcement** (host executes it) — but agentteams *emits* the cooperating Claude/Goose sandbox config (D1.10), so not a passive consumer |
| LangGraph | Durable, stateful graph *execution*; resume-after-failure | **Absent-gap on execution checkpointing** (agentteams has a durable *coordination* ledger, D3e, but no execution-state checkpoint/resume) |
| AutoGen/AG2 | Emergent LLM-driven conversational coordination (auto speaker selection, broadcast) | **Absent** (a real loss; agentteams *claims* declarative routing is preferable, but that is its position, not a neutral virtue) |
| CrewAI | Persona ergonomics (role/goal/backstory) + one-line process switch | **Partial** (declares roles; no backstory/personality surface) |
| MetaGPT | SOP-encoded software factory with standardized artifacts | **Absent** (domain-general; does not provide a software-factory pipeline) |
| Copilot | Cloud background coding agent wired into issues/PRs | **Absent** (authoring layer, not an execution service) |

## 6. Overhead / ceremony (scored, per the audit — not assumed away)

agentteams imposes real, deliberate ceremony that leaner harnesses omit **by design**, not by
deficiency: 37 persona files to maintain; a **mandatory plan + steps-CSV on every ≥2-step request**
(Rule 9); per-step re-audit loops; a `@conflict-auditor` closeout (Rule 8); the citation audit before
compile. For a single-developer, low-latency coding task, OpenAI SDK / CrewAI's minimal-primitive
design is **preferable**, and their absence of a plan-ledger is **Absent-by-design**, not a gap. The
ceremony pays off only where agentteams targets — **source-grounded, audited, multi-agent research
deliverables** — exactly the workload that produced this report. A benchmark of latency/token cost
(explicitly out of scope, §8 of the scoping doc) would show the ceremony as a liability on the fast
path; this map cannot and does not claim otherwise.

## 7. Where agentteams is genuinely behind (gaps, stated plainly)

1. **No runtime/OS *enforcement* of its own (G3) — but it does generate the confinement.** Its
   security is a *declared* constitution, a decision-signing gate, **and a generative OS-confinement
   emitter** (D1.10) that produces the macOS Seatbelt + Claude/Goose sandbox config the host enforces.
   The hard *runtime* floor (deny-beats-bypass, the actual OS boundary, protected paths) is executed
   by the host harness, and the emitted Goose boundary is macOS-only, carries no pinnable release
   tag a consumer can guarantee, with enforcement still UNVERIFIED pending a deny test. So on *enforced-at-runtime* security agentteams depends on its
   host; but it is not a passive consumer — it **emits the cooperating boundary** across providers,
   which is itself a distinctive contribution the runtimes do not make.
2. **No *execution*-durable state (D3e), though coordination state is durable.** agentteams has a
   durable, resumable *coordination* ledger (steps-CSV status + the `.coord.csv` "durable source of
   truth"), but **no execution checkpointer/resume** for a running agent's mid-flight state; LangGraph
   and the Claude SDK lead decisively on that sub-axis.
3. **Portability is stale (G2, D4c).** The multi-framework watch was 29 days overdue; the live claim
   is currently unproven.
4. **No runtime *execution* tracing (D4e).** agentteams' observability is generation/governance/
   delivery provenance (build logs, delivery receipts, eval suite, defaults audit), not per-request
   execution spans; the OpenAI SDK's default span-tracing UI leads on the *runtime* axis (a different
   kind, not a strictly weaker version).
5. **Release-candidate maturity (G1).** Toolchain at `1.0.0rc6` with open CLI remediation items.

## 8. Where agentteams genuinely leads (enforcement level stated per item — not uniformly NE)

No surveyed competitor offers an equivalent to any of these; the enforcement caveat is explicit so
the lead is not overstated as runtime-enforced where it is declared.

1. **Anti-fabrication citation/claim audit, fail-closed (D4a)** — mechanical layer script-enforced
   (NE), semantic layer a declared agent protocol (ND). No competitor offers source verification as
   a first-class gate at either layer.
2. **Mandatory plan + machine-readable step ledger + consistency closeout (D3b/D3d)** — a *declared*
   process (ND), script-assisted; no runtime provides it natively, but it is convention, not a
   runtime-enforced floor.
3. **Instruction-authority ordering + content-is-data stance (D1a, ND)** and **fail-closed decision
   signing (D1f, NE)** — a prompt-injection-aware governance layer; only D1f is runtime-enforced.
4. **Generated/living multi-role infrastructure with regenerate-vs-preserve regions (D4b, NE by the
   emit/update tooling)** and a first-class **auditor/producer separation (D2c, ND)**.
5. **Cross-provider OS-confinement emitter (D1.10, ND→host)** — emits the Claude *and* Goose sandbox
   boundary the host enforces; no surveyed runtime is cross-provider (each enforces only its own).
   Caveats: macOS-only Goose, no pinnable tag, enforcement unverified.
6. **Machine-checkable eval/verification suite (D4.8)** — emitted typed predicates that check the
   generator's own routing/governance output; no competitor emits this from a team spec (CI
   enforcement unverified).

## 9. Synthesis (honest position)

agentteams and the runtime harnesses are **complementary layers, not substitutes**. The runtimes
answer *how an agent acts and how execution is enforced*; agentteams answers *how a team of agents is
declared, governed, and held to evidentiary standards* — and it is designed to **ride on top of** one
of those runtimes (Claude Code today), including by **emitting the OS-confinement boundary** the
runtime is *configured* to enforce (D1.10, enforcement unverified, macOS-only for Goose, no pinnable
tag), cooperating with each provider's harness (Claude and Goose) rather than merely inheriting a
sandbox. On its own axes — source-grounded auditing, planned/ledgered
multi-agent process, generated governance — it has **no first-class competitor** in this set. On the
runtimes' axes — enforced permissioning, OS sandboxing, durable stateful execution — it does not
compete and largely **inherits** those from its host. The strongest real-world configuration is
therefore **agentteams' governance layer over the Claude Agent SDK's enforced substrate**: the one
supplies the audited process and division of labor, the other the runtime floor agentteams cannot
enforce itself. That layered reading, not a winner, is the finding.

**Contingency on enforcement (folded from the `@adversarial` re-audit).** The claim "no first-class
competitor on its own axes" is a claim about **the existence of a comparable mechanism**, not about
enforcement strength. Corrected for the NE/ND split, agentteams' distinctive axes (D4a source audit,
D3b/D3d planned-and-audited process, D4b living infra, D2c auditor/producer split) are largely
**declared or script-assisted, not runtime-enforced** — so the honest statement is: *no surveyed
system offers these mechanisms at all, but agentteams offers them mostly as governance convention
rather than as an enforced runtime floor.* Strip the two genuinely enforced items (D1f decision
signing; D4a's mechanical layer; D4b regeneration) and the remainder is a disciplined **process
contract** that depends on agent compliance and a host harness — valuable, but not self-enforcing.
The layered configuration is what makes it enforceable in practice.

*(All external claims: DOCS/PRIMARY fetched 2026-09-03; UNVERIFIED items in `02-…` §8 are excluded
from every cell above — those cells read U or cite an alternative verified sub-mechanism.)*
