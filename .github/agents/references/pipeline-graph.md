<!-- AGENTTEAMS:BEGIN content v=1 -->
# baseAgent — Agent Team Topology

> **Auto-generated.** Regenerated on every `build_team.py` run.
> Do not edit manually — changes will be overwritten.

---

## Team Topology Graph

![baseAgent agent team topology](pipeline-graph.svg)

The handoff-only control-flow backbone (agents-list edges omitted):

![baseAgent handoff backbone](pipeline-handoffs.svg)

---

## Node Legend

| Colour | Agent Type |
| --- | --- |
| <svg width="12" height="12"><rect width="12" height="12" fill="#e8e8ff" stroke="#6666cc"/></svg> Blue-lavender | Governance |
| <svg width="12" height="12"><rect width="12" height="12" fill="#e8ffe8" stroke="#66aa66"/></svg> Green | Domain |
| <svg width="12" height="12"><rect width="12" height="12" fill="#fff8e8" stroke="#ccaa44"/></svg> Yellow | Workstream Expert |
| <svg width="12" height="12"><rect width="12" height="12" fill="#ffe8e8" stroke="#cc6666"/></svg> Red-pink | Tool Specialist |

---

## Agent Roster

| Agent | Type | User-Invokable | Tools |
| --- | --- | --- | --- |
| `abm-methodology-expert` | workstream_expert | No | read, search |
| `adversarial` | governance | No | read, search |
| `agent-computation-expert` | workstream_expert | No | read, search |
| `agent-refactor` | governance | No | edit, search, agent |
| `agent-updater` | governance | No | edit, search, execute, agent |
| `architecture-specification-expert` | workstream_expert | No | read, search, agent |
| `axiom-auditor` | unknown | No | read, search, execute |
| `cleanup` | governance | No | edit, search, execute |
| `code-hygiene` | governance | No | read, search |
| `cohesion-repairer` | domain | No | read, edit |
| `conclusion-expert` | workstream_expert | No | read, search, agent |
| `conflict-auditor` | governance | No | read, search |
| `conflict-resolution` | governance | No | read, edit, search |
| `content-enricher` | domain | No | read, edit, search |
| `counterexample-hunter` | unknown | No | read, search, execute |
| `d3-expert` | workstream_expert | No | read, search |
| `data-exploration-expert` | workstream_expert | No | read, search |
| `devops-bloat` | unknown | No | read, search |
| `engine-advisor` | unknown | No | read, search |
| `fidelity-auditor` | unknown | No | read, search |
| `format-converter` | domain | No | read, edit, execute |
| `git-operations` | governance | No | read, search, execute |
| `harness-architect` | unknown | No | read, search |
| `interpretation-advisor` | unknown | No | read, search, agent |
| `lean-informalization` | unknown | No | read, search |
| `lean-prover` | unknown | No | read, search, execute |
| `literature-review-expert` | workstream_expert | No | read, search, agent |
| `logic-articulator` | unknown | No | read, search |
| `main-analysis-expert` | workstream_expert | No | read, search, agent |
| `module-doc-author` | domain | No | read, edit, search |
| `module-doc-validator` | domain | No | read, search |
| `navigator` | governance | No | read, search, execute |
| `orchestrator` | governance | No | read, edit, search, execute, todo, agent |
| `output-compiler` | domain | No | read, edit, execute |
| `post-production-auditor` | unknown | No | read, search, execute |
| `pr-manager` | unknown | No | read, search, execute |
| `pr-notifier` | unknown | No | read, search |
| `primary-producer` | domain | No | read, edit, search |
| `proof-strategist` | unknown | No | read, search |
| `quality-auditor` | domain | No | read, search |
| `reference-manager` | domain | No | read, edit, search |
| `repo-liaison` | governance | No | read, edit, search, execute, agent |
| `research-analyst` | unknown | No | read, edit, search, execute |
| `retrieval-integrator` | unknown | No | read, search, execute |
| `security` | governance | No | read, search |
| `statement-formalizer` | unknown | No | read, search, execute |
| `style-guardian` | domain | No | read, edit, search |
| `tactic-planner` | unknown | No | read, search |
| `team-builder` | governance | No | read, edit, search, execute, todo |
| `technical-validator` | domain | No | read, search |
| `tool-doc-researcher` | tool_specialist | No | read, search, retrieval |
| `tool-pandoc` | tool_specialist | No | read, edit, search, execute |
| `topic-scoping-expert` | workstream_expert | No | read, search, agent |
| `ux-designer` | unknown | No | read, search |
| `visual-designer` | domain | No | read, edit, search, execute |
| `wasm-wat-expert` | workstream_expert | No | read, edit, search, execute |
| `work-summarizer` | domain | No | read, edit, search, execute, agent |
| `workstream-expert` | workstream_expert | No | read, search, agent |
| `ztree-expert` | workstream_expert | No | read, edit, search, execute |

---

## Adjacency List

| Agent | Receives from | Hands off to |
| --- | --- | --- |
| `abm-methodology-expert` | — | — |
| `adversarial` | `logic-articulator`, `proof-strategist`, `statement-formalizer` | — |
| `agent-computation-expert` | — | — |
| `agent-refactor` | — | — |
| `agent-updater` | — | — |
| `architecture-specification-expert` | — | — |
| `axiom-auditor` | — | `lean-prover`, `orchestrator`, `statement-formalizer` |
| `cleanup` | — | — |
| `code-hygiene` | — | — |
| `cohesion-repairer` | — | — |
| `conclusion-expert` | — | — |
| `conflict-auditor` | — | — |
| `conflict-resolution` | — | — |
| `content-enricher` | — | — |
| `counterexample-hunter` | `lean-prover`, `proof-strategist` | `lean-prover`, `orchestrator` |
| `d3-expert` | — | — |
| `data-exploration-expert` | — | — |
| `devops-bloat` | — | — |
| `engine-advisor` | — | `orchestrator` |
| `fidelity-auditor` | — | `orchestrator`, `statement-formalizer` |
| `format-converter` | — | — |
| `git-operations` | — | — |
| `harness-architect` | — | — |
| `interpretation-advisor` | `statement-formalizer` | — |
| `lean-informalization` | — | — |
| `lean-prover` | `axiom-auditor`, `counterexample-hunter`, `tactic-planner` | `counterexample-hunter`, `orchestrator`, `statement-formalizer`, `tactic-planner` |
| `literature-review-expert` | — | — |
| `logic-articulator` | `proof-strategist`, `tactic-planner` | `adversarial`, `orchestrator`, `proof-strategist`, `tactic-planner` |
| `main-analysis-expert` | — | — |
| `module-doc-author` | — | — |
| `module-doc-validator` | — | — |
| `navigator` | — | — |
| `orchestrator` | `axiom-auditor`, `counterexample-hunter`, `engine-advisor`, `fidelity-auditor`, `lean-prover`, `logic-articulator`, `proof-strategist`, `statement-formalizer`, `tactic-planner` | — |
| `output-compiler` | — | — |
| `post-production-auditor` | — | — |
| `pr-manager` | — | — |
| `pr-notifier` | — | — |
| `primary-producer` | — | — |
| `proof-strategist` | `logic-articulator` | `adversarial`, `counterexample-hunter`, `logic-articulator`, `orchestrator`, `statement-formalizer`, `tactic-planner` |
| `quality-auditor` | — | — |
| `reference-manager` | — | — |
| `repo-liaison` | — | — |
| `research-analyst` | — | — |
| `retrieval-integrator` | — | — |
| `security` | — | — |
| `statement-formalizer` | `axiom-auditor`, `fidelity-auditor`, `lean-prover`, `proof-strategist` | `adversarial`, `interpretation-advisor`, `orchestrator` |
| `style-guardian` | — | — |
| `tactic-planner` | `lean-prover`, `logic-articulator`, `proof-strategist` | `lean-prover`, `logic-articulator`, `orchestrator` |
| `team-builder` | — | — |
| `technical-validator` | — | — |
| `tool-doc-researcher` | — | — |
| `tool-pandoc` | — | — |
| `topic-scoping-expert` | — | — |
| `ux-designer` | — | — |
| `visual-designer` | — | — |
| `wasm-wat-expert` | — | — |
| `work-summarizer` | — | — |
| `workstream-expert` | — | — |
| `ztree-expert` | — | — |

---

## Diagram Source

<details>
<summary>Mermaid &amp; DOT source for the topology diagram above</summary>

```mermaid
flowchart LR
    classDef governance fill:#e8e8ff,stroke:#6666cc,color:#000
    classDef domain    fill:#e8ffe8,stroke:#66aa66,color:#000
    classDef workstream_expert fill:#fff8e8,stroke:#ccaa44,color:#000
    classDef tool_specialist   fill:#ffe8e8,stroke:#cc6666,color:#000
    classDef unknown   fill:#f5f5f5,stroke:#999,color:#000
    abm_methodology_expert["ABM Methodology Expert"]
    class abm_methodology_expert workstream_expert
    adversarial["adversarial"]
    class adversarial governance
    agent_computation_expert["Agent-Based Computation Expert"]
    class agent_computation_expert workstream_expert
    agent_refactor["agent-refactor"]
    class agent_refactor governance
    agent_updater["agent-updater"]
    class agent_updater governance
    architecture_specification_expert["Architecture and Object-Capability Specification Expert"]
    class architecture_specification_expert workstream_expert
    axiom_auditor["Axiom Auditor"]
    class axiom_auditor unknown
    cleanup["cleanup"]
    class cleanup governance
    code_hygiene["code-hygiene"]
    class code_hygiene governance
    cohesion_repairer["cohesion-repairer"]
    class cohesion_repairer domain
    conclusion_expert["Conclusion and Executive Summary Expert"]
    class conclusion_expert workstream_expert
    conflict_auditor["Conflict Auditor"]
    class conflict_auditor governance
    conflict_resolution["Conflict Resolution"]
    class conflict_resolution governance
    content_enricher["content-enricher"]
    class content_enricher domain
    counterexample_hunter["Counterexample Hunter"]
    class counterexample_hunter unknown
    d3_expert["D3 Expert"]
    class d3_expert workstream_expert
    data_exploration_expert["Data Exploration Expert"]
    class data_exploration_expert workstream_expert
    devops_bloat["DevOps Bloat"]
    class devops_bloat unknown
    engine_advisor["Engine Advisor"]
    class engine_advisor unknown
    fidelity_auditor["Fidelity Auditor"]
    class fidelity_auditor unknown
    format_converter["format-converter"]
    class format_converter domain
    git_operations["git-operations"]
    class git_operations governance
    harness_architect["Harness Architect"]
    class harness_architect unknown
    interpretation_advisor["interpretation-advisor"]
    class interpretation_advisor unknown
    lean_informalization["Lean Informalization"]
    class lean_informalization unknown
    lean_prover["Lean Prover"]
    class lean_prover unknown
    literature_review_expert["Literature Review Expert"]
    class literature_review_expert workstream_expert
    logic_articulator["Logic Articulator"]
    class logic_articulator unknown
    main_analysis_expert["Main Analysis Expert"]
    class main_analysis_expert workstream_expert
    module_doc_author["Module Doc Author"]
    class module_doc_author domain
    module_doc_validator["Module Doc Validator"]
    class module_doc_validator domain
    navigator["Navigator"]
    class navigator governance
    orchestrator["Orchestrator"]
    class orchestrator governance
    output_compiler["output-compiler"]
    class output_compiler domain
    post_production_auditor["Post-Production Auditor"]
    class post_production_auditor unknown
    pr_manager["PR Manager"]
    class pr_manager unknown
    pr_notifier["PR Notifier"]
    class pr_notifier unknown
    primary_producer["primary-producer"]
    class primary_producer domain
    proof_strategist["Proof Strategist"]
    class proof_strategist unknown
    quality_auditor["Quality Auditor"]
    class quality_auditor domain
    reference_manager["reference-manager"]
    class reference_manager domain
    repo_liaison["Repo Liaison"]
    class repo_liaison governance
    research_analyst["Research Analyst"]
    class research_analyst unknown
    retrieval_integrator["Retrieval Integrator"]
    class retrieval_integrator unknown
    security["Security"]
    class security governance
    statement_formalizer["Statement Formalizer"]
    class statement_formalizer unknown
    style_guardian["Style Guardian"]
    class style_guardian domain
    tactic_planner["Tactic Planner"]
    class tactic_planner unknown
    team_builder["team-builder"]
    class team_builder governance
    technical_validator["Technical Validator"]
    class technical_validator domain
    tool_doc_researcher["Tool Documentation Researcher"]
    class tool_doc_researcher tool_specialist
    tool_pandoc["tool-pandoc"]
    class tool_pandoc tool_specialist
    topic_scoping_expert["Topic Scoping and Research Plan Expert"]
    class topic_scoping_expert workstream_expert
    ux_designer["UX Designer"]
    class ux_designer unknown
    visual_designer["visual-designer"]
    class visual_designer domain
    wasm_wat_expert["WASM/WAT Expert"]
    class wasm_wat_expert workstream_expert
    work_summarizer["work-summarizer"]
    class work_summarizer domain
    workstream_expert["workstream-expert"]
    class workstream_expert workstream_expert
    ztree_expert["z-Tree Expert"]
    class ztree_expert workstream_expert
    axiom_auditor -->|"Kernel Findings to the Prover"| lean_prover
    axiom_auditor -->|"Return to Orchestrator"| orchestrator
    axiom_auditor -->|"Statement Findings to the Formalizer"| statement_formalizer
    axiom_auditor -.-> lean_prover
    axiom_auditor -.-> orchestrator
    axiom_auditor -.-> statement_formalizer
    counterexample_hunter -->|"Request a Lean Witness"| lean_prover
    counterexample_hunter -->|"Return to Orchestrator for G-CX"| orchestrator
    counterexample_hunter -.-> lean_prover
    counterexample_hunter -.-> orchestrator
    engine_advisor -->|"Return to Orchestrator"| orchestrator
    fidelity_auditor -->|"Return to Orchestrator"| orchestrator
    fidelity_auditor -->|"Report Drift to Drafter"| statement_formalizer
    fidelity_auditor -.-> orchestrator
    fidelity_auditor -.-> statement_formalizer
    lean_prover -->|"Suspect a Counterexample"| counterexample_hunter
    lean_prover -->|"Return to Orchestrator"| orchestrator
    lean_prover -->|"Statement Looks Wrong"| statement_formalizer
    lean_prover -->|"Ask for a New Plan"| tactic_planner
    lean_prover -.-> counterexample_hunter
    lean_prover -.-> orchestrator
    lean_prover -.-> statement_formalizer
    lean_prover -.-> tactic_planner
    logic_articulator -->|"Audit Derivations"| adversarial
    logic_articulator -->|"Return to Orchestrator"| orchestrator
    logic_articulator -->|"Report a Strategy Gap"| proof_strategist
    logic_articulator -->|"Hand to Tactic Planning"| tactic_planner
    logic_articulator -.-> adversarial
    logic_articulator -.-> orchestrator
    logic_articulator -.-> proof_strategist
    logic_articulator -.-> tactic_planner
    proof_strategist -->|"Adversarial Strategy Review"| adversarial
    proof_strategist -->|"Probe for Counterexamples"| counterexample_hunter
    proof_strategist -->|"Derive the Logical Spine"| logic_articulator
    proof_strategist -->|"Return to Orchestrator"| orchestrator
    proof_strategist -->|"Loop Back to Stage 1"| statement_formalizer
    proof_strategist -->|"Plan Tactics"| tactic_planner
    proof_strategist -.-> adversarial
    proof_strategist -.-> counterexample_hunter
    proof_strategist -.-> logic_articulator
    proof_strategist -.-> orchestrator
    proof_strategist -.-> statement_formalizer
    proof_strategist -.-> tactic_planner
    statement_formalizer -->|"Audit Hidden Hypotheses"| adversarial
    statement_formalizer -->|"Ask for Readings"| interpretation_advisor
    statement_formalizer -->|"Return to Orchestrator for G-FID"| orchestrator
    statement_formalizer -.-> adversarial
    statement_formalizer -.-> interpretation_advisor
    statement_formalizer -.-> orchestrator
    tactic_planner -->|"Hand to Lean Prover"| lean_prover
    tactic_planner -->|"Ask for a Derivation"| logic_articulator
    tactic_planner -->|"Return to Orchestrator"| orchestrator
    tactic_planner -.-> lean_prover
    tactic_planner -.-> logic_articulator
    tactic_planner -.-> orchestrator
```

```dot
digraph "baseAgent Agent Team" {
    rankdir=LR;
    node [fontname="Helvetica", fontsize=11, shape=box, style="rounded,filled"];
    edge [fontsize=9];
    "abm-methodology-expert" [label="ABM Methodology Expert", fillcolor="#fff8e8"];
    "adversarial" [label="adversarial", fillcolor="#e8e8ff"];
    "agent-computation-expert" [label="Agent-Based Computation Expert", fillcolor="#fff8e8"];
    "agent-refactor" [label="agent-refactor", fillcolor="#e8e8ff"];
    "agent-updater" [label="agent-updater", fillcolor="#e8e8ff"];
    "architecture-specification-expert" [label="Architecture and Object-Capability Specification Expert", fillcolor="#fff8e8"];
    "axiom-auditor" [label="Axiom Auditor", fillcolor="#f5f5f5"];
    "cleanup" [label="cleanup", fillcolor="#e8e8ff"];
    "code-hygiene" [label="code-hygiene", fillcolor="#e8e8ff"];
    "cohesion-repairer" [label="cohesion-repairer", fillcolor="#e8ffe8"];
    "conclusion-expert" [label="Conclusion and Executive Summary Expert", fillcolor="#fff8e8"];
    "conflict-auditor" [label="Conflict Auditor", fillcolor="#e8e8ff"];
    "conflict-resolution" [label="Conflict Resolution", fillcolor="#e8e8ff"];
    "content-enricher" [label="content-enricher", fillcolor="#e8ffe8"];
    "counterexample-hunter" [label="Counterexample Hunter", fillcolor="#f5f5f5"];
    "d3-expert" [label="D3 Expert", fillcolor="#fff8e8"];
    "data-exploration-expert" [label="Data Exploration Expert", fillcolor="#fff8e8"];
    "devops-bloat" [label="DevOps Bloat", fillcolor="#f5f5f5"];
    "engine-advisor" [label="Engine Advisor", fillcolor="#f5f5f5"];
    "fidelity-auditor" [label="Fidelity Auditor", fillcolor="#f5f5f5"];
    "format-converter" [label="format-converter", fillcolor="#e8ffe8"];
    "git-operations" [label="git-operations", fillcolor="#e8e8ff"];
    "harness-architect" [label="Harness Architect", fillcolor="#f5f5f5"];
    "interpretation-advisor" [label="interpretation-advisor", fillcolor="#f5f5f5"];
    "lean-informalization" [label="Lean Informalization", fillcolor="#f5f5f5"];
    "lean-prover" [label="Lean Prover", fillcolor="#f5f5f5"];
    "literature-review-expert" [label="Literature Review Expert", fillcolor="#fff8e8"];
    "logic-articulator" [label="Logic Articulator", fillcolor="#f5f5f5"];
    "main-analysis-expert" [label="Main Analysis Expert", fillcolor="#fff8e8"];
    "module-doc-author" [label="Module Doc Author", fillcolor="#e8ffe8"];
    "module-doc-validator" [label="Module Doc Validator", fillcolor="#e8ffe8"];
    "navigator" [label="Navigator", fillcolor="#e8e8ff"];
    "orchestrator" [label="Orchestrator", fillcolor="#e8e8ff"];
    "output-compiler" [label="output-compiler", fillcolor="#e8ffe8"];
    "post-production-auditor" [label="Post-Production Auditor", fillcolor="#f5f5f5"];
    "pr-manager" [label="PR Manager", fillcolor="#f5f5f5"];
    "pr-notifier" [label="PR Notifier", fillcolor="#f5f5f5"];
    "primary-producer" [label="primary-producer", fillcolor="#e8ffe8"];
    "proof-strategist" [label="Proof Strategist", fillcolor="#f5f5f5"];
    "quality-auditor" [label="Quality Auditor", fillcolor="#e8ffe8"];
    "reference-manager" [label="reference-manager", fillcolor="#e8ffe8"];
    "repo-liaison" [label="Repo Liaison", fillcolor="#e8e8ff"];
    "research-analyst" [label="Research Analyst", fillcolor="#f5f5f5"];
    "retrieval-integrator" [label="Retrieval Integrator", fillcolor="#f5f5f5"];
    "security" [label="Security", fillcolor="#e8e8ff"];
    "statement-formalizer" [label="Statement Formalizer", fillcolor="#f5f5f5"];
    "style-guardian" [label="Style Guardian", fillcolor="#e8ffe8"];
    "tactic-planner" [label="Tactic Planner", fillcolor="#f5f5f5"];
    "team-builder" [label="team-builder", fillcolor="#e8e8ff"];
    "technical-validator" [label="Technical Validator", fillcolor="#e8ffe8"];
    "tool-doc-researcher" [label="Tool Documentation Researcher", fillcolor="#ffe8e8"];
    "tool-pandoc" [label="tool-pandoc", fillcolor="#ffe8e8"];
    "topic-scoping-expert" [label="Topic Scoping and Research Plan Expert", fillcolor="#fff8e8"];
    "ux-designer" [label="UX Designer", fillcolor="#f5f5f5"];
    "visual-designer" [label="visual-designer", fillcolor="#e8ffe8"];
    "wasm-wat-expert" [label="WASM/WAT Expert", fillcolor="#fff8e8"];
    "work-summarizer" [label="work-summarizer", fillcolor="#e8ffe8"];
    "workstream-expert" [label="workstream-expert", fillcolor="#fff8e8"];
    "ztree-expert" [label="z-Tree Expert", fillcolor="#fff8e8"];
    "axiom-auditor" -> "lean-prover" [style=solid, label="Kernel Findings to the Prover"];
    "axiom-auditor" -> "orchestrator" [style=solid, label="Return to Orchestrator"];
    "axiom-auditor" -> "statement-formalizer" [style=solid, label="Statement Findings to the Formalizer"];
    "counterexample-hunter" -> "lean-prover" [style=solid, label="Request a Lean Witness"];
    "counterexample-hunter" -> "orchestrator" [style=solid, label="Return to Orchestrator for G-CX"];
    "engine-advisor" -> "orchestrator" [style=solid, label="Return to Orchestrator"];
    "fidelity-auditor" -> "orchestrator" [style=solid, label="Return to Orchestrator"];
    "fidelity-auditor" -> "statement-formalizer" [style=solid, label="Report Drift to Drafter"];
    "lean-prover" -> "counterexample-hunter" [style=solid, label="Suspect a Counterexample"];
    "lean-prover" -> "orchestrator" [style=solid, label="Return to Orchestrator"];
    "lean-prover" -> "statement-formalizer" [style=solid, label="Statement Looks Wrong"];
    "lean-prover" -> "tactic-planner" [style=solid, label="Ask for a New Plan"];
    "logic-articulator" -> "adversarial" [style=solid, label="Audit Derivations"];
    "logic-articulator" -> "orchestrator" [style=solid, label="Return to Orchestrator"];
    "logic-articulator" -> "proof-strategist" [style=solid, label="Report a Strategy Gap"];
    "logic-articulator" -> "tactic-planner" [style=solid, label="Hand to Tactic Planning"];
    "proof-strategist" -> "adversarial" [style=solid, label="Adversarial Strategy Review"];
    "proof-strategist" -> "counterexample-hunter" [style=solid, label="Probe for Counterexamples"];
    "proof-strategist" -> "logic-articulator" [style=solid, label="Derive the Logical Spine"];
    "proof-strategist" -> "orchestrator" [style=solid, label="Return to Orchestrator"];
    "proof-strategist" -> "statement-formalizer" [style=solid, label="Loop Back to Stage 1"];
    "proof-strategist" -> "tactic-planner" [style=solid, label="Plan Tactics"];
    "statement-formalizer" -> "adversarial" [style=solid, label="Audit Hidden Hypotheses"];
    "statement-formalizer" -> "interpretation-advisor" [style=solid, label="Ask for Readings"];
    "statement-formalizer" -> "orchestrator" [style=solid, label="Return to Orchestrator for G-FID"];
    "tactic-planner" -> "lean-prover" [style=solid, label="Hand to Lean Prover"];
    "tactic-planner" -> "logic-articulator" [style=solid, label="Ask for a Derivation"];
    "tactic-planner" -> "orchestrator" [style=solid, label="Return to Orchestrator"];
}
```

</details>

---

## JSON Adjacency

```json
{
  "project_name": "baseAgent",
  "nodes": {
    "abm-methodology-expert": {
      "display_name": "ABM Methodology Expert",
      "agent_type": "workstream_expert",
      "user_invokable": false,
      "tools": [
        "read",
        "search"
      ]
    },
    "adversarial": {
      "display_name": "adversarial",
      "agent_type": "governance",
      "user_invokable": false,
      "tools": [
        "read",
        "search"
      ]
    },
    "agent-computation-expert": {
      "display_name": "Agent-Based Computation Expert",
      "agent_type": "workstream_expert",
      "user_invokable": false,
      "tools": [
        "read",
        "search"
      ]
    },
    "agent-refactor": {
      "display_name": "agent-refactor",
      "agent_type": "governance",
      "user_invokable": false,
      "tools": [
        "edit",
        "search",
        "agent"
      ]
    },
    "agent-updater": {
      "display_name": "agent-updater",
      "agent_type": "governance",
      "user_invokable": false,
      "tools": [
        "edit",
        "search",
        "execute",
        "agent"
      ]
    },
    "architecture-specification-expert": {
      "display_name": "Architecture and Object-Capability Specification Expert",
      "agent_type": "workstream_expert",
      "user_invokable": false,
      "tools": [
        "read",
        "search",
        "agent"
      ]
    },
    "axiom-auditor": {
      "display_name": "Axiom Auditor",
      "agent_type": "unknown",
      "user_invokable": false,
      "tools": [
        "read",
        "search",
        "execute"
      ]
    },
    "cleanup": {
      "display_name": "cleanup",
      "agent_type": "governance",
      "user_invokable": false,
      "tools": [
        "edit",
        "search",
        "execute"
      ]
    },
    "code-hygiene": {
      "display_name": "code-hygiene",
      "agent_type": "governance",
      "user_invokable": false,
      "tools": [
        "read",
        "search"
      ]
    },
    "cohesion-repairer": {
      "display_name": "cohesion-repairer",
      "agent_type": "domain",
      "user_invokable": false,
      "tools": [
        "read",
        "edit"
      ]
    },
    "conclusion-expert": {
      "display_name": "Conclusion and Executive Summary Expert",
      "agent_type": "workstream_expert",
      "user_invokable": false,
      "tools": [
        "read",
        "search",
        "agent"
      ]
    },
    "conflict-auditor": {
      "display_name": "Conflict Auditor",
      "agent_type": "governance",
      "user_invokable": false,
      "tools": [
        "read",
        "search"
      ]
    },
    "conflict-resolution": {
      "display_name": "Conflict Resolution",
      "agent_type": "governance",
      "user_invokable": false,
      "tools": [
        "read",
        "edit",
        "search"
      ]
    },
    "content-enricher": {
      "display_name": "content-enricher",
      "agent_type": "domain",
      "user_invokable": false,
      "tools": [
        "read",
        "edit",
        "search"
      ]
    },
    "counterexample-hunter": {
      "display_name": "Counterexample Hunter",
      "agent_type": "unknown",
      "user_invokable": false,
      "tools": [
        "read",
        "search",
        "execute"
      ]
    },
    "d3-expert": {
      "display_name": "D3 Expert",
      "agent_type": "workstream_expert",
      "user_invokable": false,
      "tools": [
        "read",
        "search"
      ]
    },
    "data-exploration-expert": {
      "display_name": "Data Exploration Expert",
      "agent_type": "workstream_expert",
      "user_invokable": false,
      "tools": [
        "read",
        "search"
      ]
    },
    "devops-bloat": {
      "display_name": "DevOps Bloat",
      "agent_type": "unknown",
      "user_invokable": false,
      "tools": [
        "read",
        "search"
      ]
    },
    "engine-advisor": {
      "display_name": "Engine Advisor",
      "agent_type": "unknown",
      "user_invokable": false,
      "tools": [
        "read",
        "search"
      ]
    },
    "fidelity-auditor": {
      "display_name": "Fidelity Auditor",
      "agent_type": "unknown",
      "user_invokable": false,
      "tools": [
        "read",
        "search"
      ]
    },
    "format-converter": {
      "display_name": "format-converter",
      "agent_type": "domain",
      "user_invokable": false,
      "tools": [
        "read",
        "edit",
        "execute"
      ]
    },
    "git-operations": {
      "display_name": "git-operations",
      "agent_type": "governance",
      "user_invokable": false,
      "tools": [
        "read",
        "search",
        "execute"
      ]
    },
    "harness-architect": {
      "display_name": "Harness Architect",
      "agent_type": "unknown",
      "user_invokable": false,
      "tools": [
        "read",
        "search"
      ]
    },
    "interpretation-advisor": {
      "display_name": "interpretation-advisor",
      "agent_type": "unknown",
      "user_invokable": false,
      "tools": [
        "read",
        "search",
        "agent"
      ]
    },
    "lean-informalization": {
      "display_name": "Lean Informalization",
      "agent_type": "unknown",
      "user_invokable": false,
      "tools": [
        "read",
        "search"
      ]
    },
    "lean-prover": {
      "display_name": "Lean Prover",
      "agent_type": "unknown",
      "user_invokable": false,
      "tools": [
        "read",
        "search",
        "execute"
      ]
    },
    "literature-review-expert": {
      "display_name": "Literature Review Expert",
      "agent_type": "workstream_expert",
      "user_invokable": false,
      "tools": [
        "read",
        "search",
        "agent"
      ]
    },
    "logic-articulator": {
      "display_name": "Logic Articulator",
      "agent_type": "unknown",
      "user_invokable": false,
      "tools": [
        "read",
        "search"
      ]
    },
    "main-analysis-expert": {
      "display_name": "Main Analysis Expert",
      "agent_type": "workstream_expert",
      "user_invokable": false,
      "tools": [
        "read",
        "search",
        "agent"
      ]
    },
    "module-doc-author": {
      "display_name": "Module Doc Author",
      "agent_type": "domain",
      "user_invokable": false,
      "tools": [
        "read",
        "edit",
        "search"
      ]
    },
    "module-doc-validator": {
      "display_name": "Module Doc Validator",
      "agent_type": "domain",
      "user_invokable": false,
      "tools": [
        "read",
        "search"
      ]
    },
    "navigator": {
      "display_name": "Navigator",
      "agent_type": "governance",
      "user_invokable": false,
      "tools": [
        "read",
        "search",
        "execute"
      ]
    },
    "orchestrator": {
      "display_name": "Orchestrator",
      "agent_type": "governance",
      "user_invokable": false,
      "tools": [
        "read",
        "edit",
        "search",
        "execute",
        "todo",
        "agent"
      ]
    },
    "output-compiler": {
      "display_name": "output-compiler",
      "agent_type": "domain",
      "user_invokable": false,
      "tools": [
        "read",
        "edit",
        "execute"
      ]
    },
    "post-production-auditor": {
      "display_name": "Post-Production Auditor",
      "agent_type": "unknown",
      "user_invokable": false,
      "tools": [
        "read",
        "search",
        "execute"
      ]
    },
    "pr-manager": {
      "display_name": "PR Manager",
      "agent_type": "unknown",
      "user_invokable": false,
      "tools": [
        "read",
        "search",
        "execute"
      ]
    },
    "pr-notifier": {
      "display_name": "PR Notifier",
      "agent_type": "unknown",
      "user_invokable": false,
      "tools": [
        "read",
        "search"
      ]
    },
    "primary-producer": {
      "display_name": "primary-producer",
      "agent_type": "domain",
      "user_invokable": false,
      "tools": [
        "read",
        "edit",
        "search"
      ]
    },
    "proof-strategist": {
      "display_name": "Proof Strategist",
      "agent_type": "unknown",
      "user_invokable": false,
      "tools": [
        "read",
        "search"
      ]
    },
    "quality-auditor": {
      "display_name": "Quality Auditor",
      "agent_type": "domain",
      "user_invokable": false,
      "tools": [
        "read",
        "search"
      ]
    },
    "reference-manager": {
      "display_name": "reference-manager",
      "agent_type": "domain",
      "user_invokable": false,
      "tools": [
        "read",
        "edit",
        "search"
      ]
    },
    "repo-liaison": {
      "display_name": "Repo Liaison",
      "agent_type": "governance",
      "user_invokable": false,
      "tools": [
        "read",
        "edit",
        "search",
        "execute",
        "agent"
      ]
    },
    "research-analyst": {
      "display_name": "Research Analyst",
      "agent_type": "unknown",
      "user_invokable": false,
      "tools": [
        "read",
        "edit",
        "search",
        "execute"
      ]
    },
    "retrieval-integrator": {
      "display_name": "Retrieval Integrator",
      "agent_type": "unknown",
      "user_invokable": false,
      "tools": [
        "read",
        "search",
        "execute"
      ]
    },
    "security": {
      "display_name": "Security",
      "agent_type": "governance",
      "user_invokable": false,
      "tools": [
        "read",
        "search"
      ]
    },
    "statement-formalizer": {
      "display_name": "Statement Formalizer",
      "agent_type": "unknown",
      "user_invokable": false,
      "tools": [
        "read",
        "search",
        "execute"
      ]
    },
    "style-guardian": {
      "display_name": "Style Guardian",
      "agent_type": "domain",
      "user_invokable": false,
      "tools": [
        "read",
        "edit",
        "search"
      ]
    },
    "tactic-planner": {
      "display_name": "Tactic Planner",
      "agent_type": "unknown",
      "user_invokable": false,
      "tools": [
        "read",
        "search"
      ]
    },
    "team-builder": {
      "display_name": "team-builder",
      "agent_type": "governance",
      "user_invokable": false,
      "tools": [
        "read",
        "edit",
        "search",
        "execute",
        "todo"
      ]
    },
    "technical-validator": {
      "display_name": "Technical Validator",
      "agent_type": "domain",
      "user_invokable": false,
      "tools": [
        "read",
        "search"
      ]
    },
    "tool-doc-researcher": {
      "display_name": "Tool Documentation Researcher",
      "agent_type": "tool_specialist",
      "user_invokable": false,
      "tools": [
        "read",
        "search",
        "retrieval"
      ]
    },
    "tool-pandoc": {
      "display_name": "tool-pandoc",
      "agent_type": "tool_specialist",
      "user_invokable": false,
      "tools": [
        "read",
        "edit",
        "search",
        "execute"
      ]
    },
    "topic-scoping-expert": {
      "display_name": "Topic Scoping and Research Plan Expert",
      "agent_type": "workstream_expert",
      "user_invokable": false,
      "tools": [
        "read",
        "search",
        "agent"
      ]
    },
    "ux-designer": {
      "display_name": "UX Designer",
      "agent_type": "unknown",
      "user_invokable": false,
      "tools": [
        "read",
        "search"
      ]
    },
    "visual-designer": {
      "display_name": "visual-designer",
      "agent_type": "domain",
      "user_invokable": false,
      "tools": [
        "read",
        "edit",
        "search",
        "execute"
      ]
    },
    "wasm-wat-expert": {
      "display_name": "WASM/WAT Expert",
      "agent_type": "workstream_expert",
      "user_invokable": false,
      "tools": [
        "read",
        "edit",
        "search",
        "execute"
      ]
    },
    "work-summarizer": {
      "display_name": "work-summarizer",
      "agent_type": "domain",
      "user_invokable": false,
      "tools": [
        "read",
        "edit",
        "search",
        "execute",
        "agent"
      ]
    },
    "workstream-expert": {
      "display_name": "workstream-expert",
      "agent_type": "workstream_expert",
      "user_invokable": false,
      "tools": [
        "read",
        "search",
        "agent"
      ]
    },
    "ztree-expert": {
      "display_name": "z-Tree Expert",
      "agent_type": "workstream_expert",
      "user_invokable": false,
      "tools": [
        "read",
        "edit",
        "search",
        "execute"
      ]
    }
  },
  "edges": [
    {
      "source": "axiom-auditor",
      "target": "lean-prover",
      "edge_type": "handoff",
      "label": "Kernel Findings to the Prover"
    },
    {
      "source": "axiom-auditor",
      "target": "orchestrator",
      "edge_type": "handoff",
      "label": "Return to Orchestrator"
    },
    {
      "source": "axiom-auditor",
      "target": "statement-formalizer",
      "edge_type": "handoff",
      "label": "Statement Findings to the Formalizer"
    },
    {
      "source": "axiom-auditor",
      "target": "lean-prover",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "axiom-auditor",
      "target": "orchestrator",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "axiom-auditor",
      "target": "statement-formalizer",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "counterexample-hunter",
      "target": "lean-prover",
      "edge_type": "handoff",
      "label": "Request a Lean Witness"
    },
    {
      "source": "counterexample-hunter",
      "target": "orchestrator",
      "edge_type": "handoff",
      "label": "Return to Orchestrator for G-CX"
    },
    {
      "source": "counterexample-hunter",
      "target": "lean-prover",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "counterexample-hunter",
      "target": "orchestrator",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "engine-advisor",
      "target": "orchestrator",
      "edge_type": "handoff",
      "label": "Return to Orchestrator"
    },
    {
      "source": "fidelity-auditor",
      "target": "orchestrator",
      "edge_type": "handoff",
      "label": "Return to Orchestrator"
    },
    {
      "source": "fidelity-auditor",
      "target": "statement-formalizer",
      "edge_type": "handoff",
      "label": "Report Drift to Drafter"
    },
    {
      "source": "fidelity-auditor",
      "target": "orchestrator",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "fidelity-auditor",
      "target": "statement-formalizer",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "lean-prover",
      "target": "counterexample-hunter",
      "edge_type": "handoff",
      "label": "Suspect a Counterexample"
    },
    {
      "source": "lean-prover",
      "target": "orchestrator",
      "edge_type": "handoff",
      "label": "Return to Orchestrator"
    },
    {
      "source": "lean-prover",
      "target": "statement-formalizer",
      "edge_type": "handoff",
      "label": "Statement Looks Wrong"
    },
    {
      "source": "lean-prover",
      "target": "tactic-planner",
      "edge_type": "handoff",
      "label": "Ask for a New Plan"
    },
    {
      "source": "lean-prover",
      "target": "counterexample-hunter",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "lean-prover",
      "target": "orchestrator",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "lean-prover",
      "target": "statement-formalizer",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "lean-prover",
      "target": "tactic-planner",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "logic-articulator",
      "target": "adversarial",
      "edge_type": "handoff",
      "label": "Audit Derivations"
    },
    {
      "source": "logic-articulator",
      "target": "orchestrator",
      "edge_type": "handoff",
      "label": "Return to Orchestrator"
    },
    {
      "source": "logic-articulator",
      "target": "proof-strategist",
      "edge_type": "handoff",
      "label": "Report a Strategy Gap"
    },
    {
      "source": "logic-articulator",
      "target": "tactic-planner",
      "edge_type": "handoff",
      "label": "Hand to Tactic Planning"
    },
    {
      "source": "logic-articulator",
      "target": "adversarial",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "logic-articulator",
      "target": "orchestrator",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "logic-articulator",
      "target": "proof-strategist",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "logic-articulator",
      "target": "tactic-planner",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "proof-strategist",
      "target": "adversarial",
      "edge_type": "handoff",
      "label": "Adversarial Strategy Review"
    },
    {
      "source": "proof-strategist",
      "target": "counterexample-hunter",
      "edge_type": "handoff",
      "label": "Probe for Counterexamples"
    },
    {
      "source": "proof-strategist",
      "target": "logic-articulator",
      "edge_type": "handoff",
      "label": "Derive the Logical Spine"
    },
    {
      "source": "proof-strategist",
      "target": "orchestrator",
      "edge_type": "handoff",
      "label": "Return to Orchestrator"
    },
    {
      "source": "proof-strategist",
      "target": "statement-formalizer",
      "edge_type": "handoff",
      "label": "Loop Back to Stage 1"
    },
    {
      "source": "proof-strategist",
      "target": "tactic-planner",
      "edge_type": "handoff",
      "label": "Plan Tactics"
    },
    {
      "source": "proof-strategist",
      "target": "adversarial",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "proof-strategist",
      "target": "counterexample-hunter",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "proof-strategist",
      "target": "logic-articulator",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "proof-strategist",
      "target": "orchestrator",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "proof-strategist",
      "target": "statement-formalizer",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "proof-strategist",
      "target": "tactic-planner",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "statement-formalizer",
      "target": "adversarial",
      "edge_type": "handoff",
      "label": "Audit Hidden Hypotheses"
    },
    {
      "source": "statement-formalizer",
      "target": "interpretation-advisor",
      "edge_type": "handoff",
      "label": "Ask for Readings"
    },
    {
      "source": "statement-formalizer",
      "target": "orchestrator",
      "edge_type": "handoff",
      "label": "Return to Orchestrator for G-FID"
    },
    {
      "source": "statement-formalizer",
      "target": "adversarial",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "statement-formalizer",
      "target": "interpretation-advisor",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "statement-formalizer",
      "target": "orchestrator",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "tactic-planner",
      "target": "lean-prover",
      "edge_type": "handoff",
      "label": "Hand to Lean Prover"
    },
    {
      "source": "tactic-planner",
      "target": "logic-articulator",
      "edge_type": "handoff",
      "label": "Ask for a Derivation"
    },
    {
      "source": "tactic-planner",
      "target": "orchestrator",
      "edge_type": "handoff",
      "label": "Return to Orchestrator"
    },
    {
      "source": "tactic-planner",
      "target": "lean-prover",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "tactic-planner",
      "target": "logic-articulator",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "tactic-planner",
      "target": "orchestrator",
      "edge_type": "agents-list",
      "label": null
    }
  ],
  "adjacency": {
    "abm-methodology-expert": [],
    "adversarial": [],
    "agent-computation-expert": [],
    "agent-refactor": [],
    "agent-updater": [],
    "architecture-specification-expert": [],
    "axiom-auditor": [
      "lean-prover",
      "orchestrator",
      "statement-formalizer"
    ],
    "cleanup": [],
    "code-hygiene": [],
    "cohesion-repairer": [],
    "conclusion-expert": [],
    "conflict-auditor": [],
    "conflict-resolution": [],
    "content-enricher": [],
    "counterexample-hunter": [
      "lean-prover",
      "orchestrator"
    ],
    "d3-expert": [],
    "data-exploration-expert": [],
    "devops-bloat": [],
    "engine-advisor": [
      "orchestrator"
    ],
    "fidelity-auditor": [
      "orchestrator",
      "statement-formalizer"
    ],
    "format-converter": [],
    "git-operations": [],
    "harness-architect": [],
    "interpretation-advisor": [],
    "lean-informalization": [],
    "lean-prover": [
      "counterexample-hunter",
      "orchestrator",
      "statement-formalizer",
      "tactic-planner"
    ],
    "literature-review-expert": [],
    "logic-articulator": [
      "adversarial",
      "orchestrator",
      "proof-strategist",
      "tactic-planner"
    ],
    "main-analysis-expert": [],
    "module-doc-author": [],
    "module-doc-validator": [],
    "navigator": [],
    "orchestrator": [],
    "output-compiler": [],
    "post-production-auditor": [],
    "pr-manager": [],
    "pr-notifier": [],
    "primary-producer": [],
    "proof-strategist": [
      "adversarial",
      "counterexample-hunter",
      "logic-articulator",
      "orchestrator",
      "statement-formalizer",
      "tactic-planner"
    ],
    "quality-auditor": [],
    "reference-manager": [],
    "repo-liaison": [],
    "research-analyst": [],
    "retrieval-integrator": [],
    "security": [],
    "statement-formalizer": [
      "adversarial",
      "interpretation-advisor",
      "orchestrator"
    ],
    "style-guardian": [],
    "tactic-planner": [
      "lean-prover",
      "logic-articulator",
      "orchestrator"
    ],
    "team-builder": [],
    "technical-validator": [],
    "tool-doc-researcher": [],
    "tool-pandoc": [],
    "topic-scoping-expert": [],
    "ux-designer": [],
    "visual-designer": [],
    "wasm-wat-expert": [],
    "work-summarizer": [],
    "workstream-expert": [],
    "ztree-expert": []
  }
}
```
<!-- AGENTTEAMS:END content -->
