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
| `adversarial` | governance | Yes | read, search |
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
| `conflict-resolution` | governance | No | edit, search, read |
| `content-enricher` | domain | Yes | read, edit, search |
| `counterexample-hunter` | unknown | No | read, search, execute |
| `d3-expert` | workstream_expert | No | read, search |
| `data-exploration-expert` | workstream_expert | No | read, search |
| `engine-advisor` | unknown | No | read, search |
| `fidelity-auditor` | unknown | No | read, search |
| `format-converter` | domain | No | read, edit, execute |
| `git-operations` | governance | Yes | read, execute, search |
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
| `orchestrator` | governance | Yes | read, edit, search, execute, todo, agent |
| `output-compiler` | domain | No | read, edit, execute |
| `post-production-auditor` | unknown | No | read, search, execute |
| `primary-producer` | domain | No | read, edit, search |
| `proof-strategist` | unknown | No | read, search |
| `quality-auditor` | domain | No | read, search |
| `reference-manager` | domain | No | read, edit, search, retrieval |
| `repo-liaison` | governance | No | read, edit, search, execute, agent |
| `research-analyst` | unknown | Yes | read, edit, search, execute |
| `retrieval-integrator` | unknown | No | read, search, execute |
| `security` | governance | No | read, search |
| `statement-formalizer` | unknown | No | read, search, execute |
| `style-guardian` | domain | No | read, edit, search |
| `tactic-planner` | unknown | No | read, search |
| `team-builder` | governance | Yes | read, edit, search, execute, todo |
| `technical-validator` | domain | No | read, search |
| `tool-doc-researcher` | tool_specialist | No | read, search, retrieval |
| `tool-pandoc` | tool_specialist | No | read, edit, execute, search |
| `topic-scoping-expert` | workstream_expert | No | read, search, agent |
| `ux-designer` | unknown | No | read, search |
| `visual-designer` | domain | No | read, edit, execute, search |
| `wasm-wat-expert` | workstream_expert | No | read, search, edit, runCommands |
| `work-summarizer` | domain | Yes | read, search, execute, edit, agent |
| `ztree-expert` | workstream_expert | No | read, search, edit, runCommands |

---

## Adjacency List

| Agent | Receives from | Hands off to |
| --- | --- | --- |
| `abm-methodology-expert` | `orchestrator` | — |
| `adversarial` | `agent-updater`, `architecture-specification-expert`, `conclusion-expert`, `interpretation-advisor`, `literature-review-expert`, `logic-articulator`, `main-analysis-expert`, `orchestrator`, `post-production-auditor`, `proof-strategist`, `research-analyst`, `retrieval-integrator`, `statement-formalizer`, `topic-scoping-expert`, `wasm-wat-expert`, `work-summarizer`, `ztree-expert` | `conflict-auditor`, `orchestrator` |
| `agent-computation-expert` | `orchestrator` | — |
| `agent-refactor` | `agent-updater`, `code-hygiene`, `orchestrator` | `conflict-auditor`, `orchestrator` |
| `agent-updater` | `conflict-auditor`, `conflict-resolution`, `git-operations`, `orchestrator`, `tool-doc-researcher` | `adversarial`, `agent-refactor`, `conflict-auditor`, `orchestrator` |
| `architecture-specification-expert` | — | `adversarial`, `orchestrator`, `primary-producer`, `reference-manager` |
| `axiom-auditor` | `orchestrator` | `lean-prover`, `orchestrator`, `statement-formalizer` |
| `cleanup` | `code-hygiene`, `orchestrator` | `orchestrator` |
| `code-hygiene` | `orchestrator` | `agent-refactor`, `cleanup`, `conflict-auditor`, `orchestrator`, `security` |
| `cohesion-repairer` | `orchestrator`, `primary-producer`, `quality-auditor` | `orchestrator`, `quality-auditor`, `style-guardian` |
| `conclusion-expert` | `orchestrator` | `adversarial`, `orchestrator`, `primary-producer`, `reference-manager` |
| `conflict-auditor` | `adversarial`, `agent-refactor`, `agent-updater`, `code-hygiene`, `interpretation-advisor`, `module-doc-author`, `module-doc-validator`, `orchestrator`, `post-production-auditor`, `primary-producer`, `reference-manager`, `repo-liaison`, `research-analyst`, `retrieval-integrator`, `technical-validator`, `work-summarizer` | `agent-updater`, `conflict-resolution`, `orchestrator`, `technical-validator` |
| `conflict-resolution` | `conflict-auditor`, `git-operations`, `orchestrator` | `agent-updater`, `orchestrator` |
| `content-enricher` | `interpretation-advisor` | `orchestrator`, `primary-producer`, `technical-validator` |
| `counterexample-hunter` | `lean-prover`, `orchestrator`, `proof-strategist` | `lean-prover`, `orchestrator` |
| `d3-expert` | `orchestrator` | — |
| `data-exploration-expert` | `orchestrator` | — |
| `engine-advisor` | `orchestrator` | `orchestrator` |
| `fidelity-auditor` | `orchestrator` | `orchestrator`, `statement-formalizer` |
| `format-converter` | `orchestrator`, `output-compiler`, `visual-designer` | `orchestrator`, `output-compiler`, `quality-auditor` |
| `git-operations` | `orchestrator` | `agent-updater`, `conflict-resolution`, `orchestrator`, `security` |
| `harness-architect` | `orchestrator` | — |
| `interpretation-advisor` | `orchestrator`, `statement-formalizer` | `adversarial`, `conflict-auditor`, `content-enricher`, `orchestrator`, `primary-producer`, `reference-manager`, `technical-validator` |
| `lean-informalization` | `orchestrator` | `orchestrator`, `reference-manager`, `technical-validator` |
| `lean-prover` | `axiom-auditor`, `counterexample-hunter`, `orchestrator`, `tactic-planner` | `counterexample-hunter`, `orchestrator`, `statement-formalizer`, `tactic-planner` |
| `literature-review-expert` | `orchestrator` | `adversarial`, `orchestrator`, `primary-producer`, `reference-manager` |
| `logic-articulator` | `orchestrator`, `proof-strategist`, `tactic-planner` | `adversarial`, `orchestrator`, `proof-strategist`, `tactic-planner` |
| `main-analysis-expert` | `orchestrator` | `adversarial`, `orchestrator`, `primary-producer`, `reference-manager` |
| `module-doc-author` | `module-doc-validator` | `conflict-auditor`, `module-doc-validator`, `orchestrator` |
| `module-doc-validator` | `module-doc-author` | `conflict-auditor`, `module-doc-author`, `orchestrator` |
| `navigator` | `orchestrator` | `orchestrator` |
| `orchestrator` | `adversarial`, `agent-refactor`, `agent-updater`, `architecture-specification-expert`, `axiom-auditor`, `cleanup`, `code-hygiene`, `cohesion-repairer`, `conclusion-expert`, `conflict-auditor`, `conflict-resolution`, `content-enricher`, `counterexample-hunter`, `engine-advisor`, `fidelity-auditor`, `format-converter`, `git-operations`, `interpretation-advisor`, `lean-informalization`, `lean-prover`, `literature-review-expert`, `logic-articulator`, `main-analysis-expert`, `module-doc-author`, `module-doc-validator`, `navigator`, `output-compiler`, `post-production-auditor`, `primary-producer`, `proof-strategist`, `quality-auditor`, `reference-manager`, `repo-liaison`, `research-analyst`, `retrieval-integrator`, `security`, `statement-formalizer`, `style-guardian`, `tactic-planner`, `technical-validator`, `tool-doc-researcher`, `tool-pandoc`, `topic-scoping-expert`, `visual-designer`, `wasm-wat-expert`, `work-summarizer`, `ztree-expert` | `abm-methodology-expert`, `adversarial`, `agent-computation-expert`, `agent-refactor`, `agent-updater`, `axiom-auditor`, `cleanup`, `code-hygiene`, `cohesion-repairer`, `conclusion-expert`, `conflict-auditor`, `conflict-resolution`, `counterexample-hunter`, `d3-expert`, `data-exploration-expert`, `engine-advisor`, `fidelity-auditor`, `format-converter`, `git-operations`, `harness-architect`, `interpretation-advisor`, `lean-informalization`, `lean-prover`, `literature-review-expert`, `logic-articulator`, `main-analysis-expert`, `navigator`, `output-compiler`, `primary-producer`, `proof-strategist`, `quality-auditor`, `reference-manager`, `repo-liaison`, `retrieval-integrator`, `security`, `statement-formalizer`, `style-guardian`, `tactic-planner`, `technical-validator`, `tool-doc-researcher`, `tool-pandoc`, `topic-scoping-expert`, `ux-designer`, `visual-designer`, `wasm-wat-expert`, `work-summarizer`, `ztree-expert` |
| `output-compiler` | `format-converter`, `orchestrator` | `format-converter`, `orchestrator`, `technical-validator` |
| `post-production-auditor` | — | `adversarial`, `conflict-auditor`, `orchestrator`, `security`, `technical-validator` |
| `primary-producer` | `architecture-specification-expert`, `conclusion-expert`, `content-enricher`, `interpretation-advisor`, `literature-review-expert`, `main-analysis-expert`, `orchestrator`, `quality-auditor`, `style-guardian`, `technical-validator`, `topic-scoping-expert` | `cohesion-repairer`, `conflict-auditor`, `orchestrator`, `quality-auditor`, `style-guardian` |
| `proof-strategist` | `logic-articulator`, `orchestrator` | `adversarial`, `counterexample-hunter`, `logic-articulator`, `orchestrator`, `statement-formalizer`, `tactic-planner` |
| `quality-auditor` | `cohesion-repairer`, `format-converter`, `orchestrator`, `primary-producer`, `visual-designer` | `cohesion-repairer`, `orchestrator`, `primary-producer`, `style-guardian` |
| `reference-manager` | `architecture-specification-expert`, `conclusion-expert`, `interpretation-advisor`, `lean-informalization`, `literature-review-expert`, `main-analysis-expert`, `orchestrator`, `technical-validator`, `topic-scoping-expert`, `wasm-wat-expert`, `ztree-expert` | `conflict-auditor`, `orchestrator` |
| `repo-liaison` | `orchestrator` | `conflict-auditor`, `orchestrator`, `security` |
| `research-analyst` | — | `adversarial`, `conflict-auditor`, `orchestrator`, `technical-validator` |
| `retrieval-integrator` | `orchestrator` | `adversarial`, `conflict-auditor`, `orchestrator`, `technical-validator` |
| `security` | `code-hygiene`, `git-operations`, `orchestrator`, `post-production-auditor`, `repo-liaison`, `tool-pandoc`, `ztree-expert` | `orchestrator` |
| `statement-formalizer` | `axiom-auditor`, `fidelity-auditor`, `lean-prover`, `orchestrator`, `proof-strategist` | `adversarial`, `interpretation-advisor`, `orchestrator` |
| `style-guardian` | `cohesion-repairer`, `orchestrator`, `primary-producer`, `quality-auditor` | `orchestrator`, `primary-producer` |
| `tactic-planner` | `lean-prover`, `logic-articulator`, `orchestrator`, `proof-strategist` | `lean-prover`, `logic-articulator`, `orchestrator` |
| `team-builder` | — | — |
| `technical-validator` | `conflict-auditor`, `content-enricher`, `interpretation-advisor`, `lean-informalization`, `orchestrator`, `output-compiler`, `post-production-auditor`, `research-analyst`, `retrieval-integrator`, `tool-pandoc`, `wasm-wat-expert`, `work-summarizer`, `ztree-expert` | `conflict-auditor`, `orchestrator`, `primary-producer`, `reference-manager` |
| `tool-doc-researcher` | `orchestrator` | `agent-updater`, `orchestrator` |
| `tool-pandoc` | `orchestrator` | `orchestrator`, `security`, `technical-validator` |
| `topic-scoping-expert` | `orchestrator` | `adversarial`, `orchestrator`, `primary-producer`, `reference-manager` |
| `ux-designer` | `orchestrator` | — |
| `visual-designer` | `orchestrator` | `format-converter`, `orchestrator`, `quality-auditor` |
| `wasm-wat-expert` | `orchestrator`, `ztree-expert` | `adversarial`, `orchestrator`, `reference-manager`, `technical-validator` |
| `work-summarizer` | `orchestrator` | `adversarial`, `conflict-auditor`, `orchestrator`, `technical-validator` |
| `ztree-expert` | `orchestrator` | `adversarial`, `orchestrator`, `reference-manager`, `security`, `technical-validator`, `wasm-wat-expert` |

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
    adversarial["Adversarial"]
    class adversarial governance
    agent_computation_expert["Agent-Based Computation Expert"]
    class agent_computation_expert workstream_expert
    agent_refactor["Agent Refactor"]
    class agent_refactor governance
    agent_updater["Agent Updater"]
    class agent_updater governance
    architecture_specification_expert["Architecture and Object-Capability Specification Expert"]
    class architecture_specification_expert workstream_expert
    axiom_auditor["Axiom Auditor"]
    class axiom_auditor unknown
    cleanup["Cleanup"]
    class cleanup governance
    code_hygiene["Code Hygiene"]
    class code_hygiene governance
    cohesion_repairer["Cohesion Repairer"]
    class cohesion_repairer domain
    conclusion_expert["Conclusion and Executive Summary Expert"]
    class conclusion_expert workstream_expert
    conflict_auditor["Conflict Auditor"]
    class conflict_auditor governance
    conflict_resolution["Conflict Resolution"]
    class conflict_resolution governance
    content_enricher["Content Enricher"]
    class content_enricher domain
    counterexample_hunter["Counterexample Hunter"]
    class counterexample_hunter unknown
    d3_expert["D3 Expert"]
    class d3_expert workstream_expert
    data_exploration_expert["Data Exploration Expert"]
    class data_exploration_expert workstream_expert
    engine_advisor["Engine Advisor"]
    class engine_advisor unknown
    fidelity_auditor["Fidelity Auditor"]
    class fidelity_auditor unknown
    format_converter["Format Converter"]
    class format_converter domain
    git_operations["Git Operations"]
    class git_operations governance
    harness_architect["Harness Architect"]
    class harness_architect unknown
    interpretation_advisor["Interpretation Advisor"]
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
    output_compiler["Output Compiler"]
    class output_compiler domain
    post_production_auditor["Post-Production Auditor"]
    class post_production_auditor unknown
    primary_producer["Primary Producer"]
    class primary_producer domain
    proof_strategist["Proof Strategist"]
    class proof_strategist unknown
    quality_auditor["Quality Auditor"]
    class quality_auditor domain
    reference_manager["Reference Manager"]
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
    team_builder["Team Builder"]
    class team_builder governance
    technical_validator["Technical Validator"]
    class technical_validator domain
    tool_doc_researcher["Tool Documentation Researcher"]
    class tool_doc_researcher tool_specialist
    tool_pandoc["CLI Tool Specialist"]
    class tool_pandoc tool_specialist
    topic_scoping_expert["Topic Scoping and Research Plan Expert"]
    class topic_scoping_expert workstream_expert
    ux_designer["UX Designer"]
    class ux_designer unknown
    visual_designer["Visual Designer"]
    class visual_designer domain
    wasm_wat_expert["WASM/WAT Expert"]
    class wasm_wat_expert workstream_expert
    work_summarizer["Work Summarizer"]
    class work_summarizer domain
    ztree_expert["z-Tree Expert"]
    class ztree_expert workstream_expert
    adversarial -->|"Audit for Conflicts"| conflict_auditor
    adversarial -->|"Return to Orchestrator"| orchestrator
    agent_refactor -->|"Run Conflict Audit"| conflict_auditor
    agent_refactor -->|"Return to Orchestrator"| orchestrator
    agent_refactor -.-> conflict_auditor
    agent_updater -->|"Run Adversarial Review"| adversarial
    agent_updater -->|"Refactor Agent Docs"| agent_refactor
    agent_updater -->|"Run Conflict Audit"| conflict_auditor
    agent_updater -->|"Return to Orchestrator"| orchestrator
    agent_updater -.-> agent_refactor
    agent_updater -.-> conflict_auditor
    architecture_specification_expert -->|"Vet Brief Before Drafting"| adversarial
    architecture_specification_expert -->|"Return to Orchestrator"| orchestrator
    architecture_specification_expert -->|"Send to Primary Producer"| primary_producer
    architecture_specification_expert -->|"Verify Citations"| reference_manager
    architecture_specification_expert -.-> adversarial
    architecture_specification_expert -.-> primary_producer
    architecture_specification_expert -.-> reference_manager
    axiom_auditor -->|"Kernel Findings to the Prover"| lean_prover
    axiom_auditor -->|"Return to Orchestrator"| orchestrator
    axiom_auditor -->|"Statement Findings to the Formalizer"| statement_formalizer
    axiom_auditor -.-> lean_prover
    axiom_auditor -.-> orchestrator
    axiom_auditor -.-> statement_formalizer
    cleanup -->|"Return to Orchestrator"| orchestrator
    code_hygiene -->|"Agent Refactor (Structural Violations)"| agent_refactor
    code_hygiene -->|"Cleanup Agent"| cleanup
    code_hygiene -->|"Log Conflict"| conflict_auditor
    code_hygiene -->|"Return to Orchestrator"| orchestrator
    code_hygiene -->|"Security Clearance (for Deletions)"| security
    cohesion_repairer -->|"Return to Orchestrator"| orchestrator
    cohesion_repairer -->|"Quality Re-Check"| quality_auditor
    cohesion_repairer -->|"Style Audit After Repairs"| style_guardian
    cohesion_repairer -.-> quality_auditor
    conclusion_expert -->|"Vet Brief Before Drafting"| adversarial
    conclusion_expert -->|"Return to Orchestrator"| orchestrator
    conclusion_expert -->|"Send to Primary Producer"| primary_producer
    conclusion_expert -->|"Verify Citations"| reference_manager
    conclusion_expert -.-> adversarial
    conclusion_expert -.-> primary_producer
    conclusion_expert -.-> reference_manager
    conflict_auditor -->|"Update Agent Docs"| agent_updater
    conflict_auditor -->|"Resolve Conflicts"| conflict_resolution
    conflict_auditor -->|"Return to Orchestrator"| orchestrator
    conflict_auditor -->|"Verify Source Drift"| technical_validator
    conflict_auditor -.-> agent_updater
    conflict_auditor -.-> conflict_resolution
    conflict_auditor -.-> technical_validator
    conflict_resolution -->|"Update Agent Docs"| agent_updater
    conflict_resolution -->|"Return to Orchestrator"| orchestrator
    content_enricher -->|"Return to Orchestrator"| orchestrator
    content_enricher -->|"Validate Enriched Content"| technical_validator
    content_enricher -.-> primary_producer
    content_enricher -.-> technical_validator
    counterexample_hunter -->|"Request a Lean Witness"| lean_prover
    counterexample_hunter -->|"Return to Orchestrator for G-CX"| orchestrator
    counterexample_hunter -.-> lean_prover
    counterexample_hunter -.-> orchestrator
    engine_advisor -->|"Return to Orchestrator"| orchestrator
    fidelity_auditor -->|"Return to Orchestrator"| orchestrator
    fidelity_auditor -->|"Report Drift to Drafter"| statement_formalizer
    fidelity_auditor -.-> orchestrator
    fidelity_auditor -.-> statement_formalizer
    format_converter -->|"Return to Orchestrator"| orchestrator
    format_converter -->|"Pass to Output Compiler"| output_compiler
    format_converter -->|"Quality Check After Conversion"| quality_auditor
    format_converter -.-> quality_auditor
    git_operations -->|"Update Agent Docs"| agent_updater
    git_operations -->|"Conflict Resolution"| conflict_resolution
    git_operations -->|"Return to Orchestrator"| orchestrator
    git_operations -->|"Security Review"| security
    interpretation_advisor -->|"Audit Selection Presuppositions"| adversarial
    interpretation_advisor -->|"Audit Interpretive Conflicts"| conflict_auditor
    interpretation_advisor -->|"Commission Methodology Guide"| content_enricher
    interpretation_advisor -->|"Return to Orchestrator"| orchestrator
    interpretation_advisor -->|"Commission Interpretive Map"| primary_producer
    interpretation_advisor -->|"Verify Citation Existence"| reference_manager
    interpretation_advisor -->|"Build Attribution Claim Ledger"| technical_validator
    interpretation_advisor -.-> adversarial
    interpretation_advisor -.-> conflict_auditor
    interpretation_advisor -.-> content_enricher
    interpretation_advisor -.-> orchestrator
    interpretation_advisor -.-> primary_producer
    interpretation_advisor -.-> reference_manager
    interpretation_advisor -.-> technical_validator
    lean_informalization -->|"Return to Orchestrator"| orchestrator
    lean_informalization -->|"Verify / add external citations"| reference_manager
    lean_informalization -->|"Verify narration against the code"| technical_validator
    lean_prover -->|"Suspect a Counterexample"| counterexample_hunter
    lean_prover -->|"Return to Orchestrator"| orchestrator
    lean_prover -->|"Statement Looks Wrong"| statement_formalizer
    lean_prover -->|"Ask for a New Plan"| tactic_planner
    lean_prover -.-> counterexample_hunter
    lean_prover -.-> orchestrator
    lean_prover -.-> statement_formalizer
    lean_prover -.-> tactic_planner
    literature_review_expert -->|"Vet Brief Before Drafting"| adversarial
    literature_review_expert -->|"Return to Orchestrator"| orchestrator
    literature_review_expert -->|"Send to Primary Producer"| primary_producer
    literature_review_expert -->|"Verify Citations"| reference_manager
    literature_review_expert -.-> adversarial
    literature_review_expert -.-> primary_producer
    literature_review_expert -.-> reference_manager
    logic_articulator -->|"Audit Derivations"| adversarial
    logic_articulator -->|"Return to Orchestrator"| orchestrator
    logic_articulator -->|"Report a Strategy Gap"| proof_strategist
    logic_articulator -->|"Hand to Tactic Planning"| tactic_planner
    logic_articulator -.-> adversarial
    logic_articulator -.-> orchestrator
    logic_articulator -.-> proof_strategist
    logic_articulator -.-> tactic_planner
    main_analysis_expert -->|"Vet Brief Before Drafting"| adversarial
    main_analysis_expert -->|"Return to Orchestrator"| orchestrator
    main_analysis_expert -->|"Send to Primary Producer"| primary_producer
    main_analysis_expert -->|"Verify Citations"| reference_manager
    main_analysis_expert -.-> adversarial
    main_analysis_expert -.-> primary_producer
    main_analysis_expert -.-> reference_manager
    module_doc_author -->|"Conflict Audit"| conflict_auditor
    module_doc_author -->|"Validate Documentation Accuracy"| module_doc_validator
    module_doc_author -->|"Return to Orchestrator"| orchestrator
    module_doc_author -.-> conflict_auditor
    module_doc_author -.-> module_doc_validator
    module_doc_validator -->|"Log Conflict"| conflict_auditor
    module_doc_validator -->|"Route Corrections to Module Doc Author"| module_doc_author
    module_doc_validator -->|"Return to Orchestrator"| orchestrator
    module_doc_validator -.-> conflict_auditor
    module_doc_validator -.-> module_doc_author
    navigator -->|"Return to Orchestrator"| orchestrator
    orchestrator -->|"Adversarial Review"| adversarial
    orchestrator -->|"Refactor Agent Docs"| agent_refactor
    orchestrator -->|"Update Agent Docs"| agent_updater
    orchestrator -->|"Clean Up Artifacts"| cleanup
    orchestrator -->|"Code Hygiene Audit"| code_hygiene
    orchestrator -->|"Repair Cohesion"| cohesion_repairer
    orchestrator -->|"Conflict Audit"| conflict_auditor
    orchestrator -->|"Resolve Conflicts"| conflict_resolution
    orchestrator -->|"Convert / Transform Output"| format_converter
    orchestrator -->|"Git Operations"| git_operations
    orchestrator -->|"Navigate Project"| navigator
    orchestrator -->|"Compile Final Output"| output_compiler
    orchestrator -->|"Produce / Revise Deliverable"| primary_producer
    orchestrator -->|"Audit Quality"| quality_auditor
    orchestrator -->|"Manage References / Dependencies"| reference_manager
    orchestrator -->|"Cross-Repository Liaison"| repo_liaison
    orchestrator -->|"Security Review"| security
    orchestrator -->|"Enforce Style / Standards"| style_guardian
    orchestrator -->|"Validate Technical Accuracy"| technical_validator
    orchestrator -->|"Generate / Revise Diagram"| visual_designer
    orchestrator -->|"Summarize Work Period"| work_summarizer
    orchestrator -.-> abm_methodology_expert
    orchestrator -.-> adversarial
    orchestrator -.-> agent_computation_expert
    orchestrator -.-> agent_refactor
    orchestrator -.-> agent_updater
    orchestrator -.-> axiom_auditor
    orchestrator -.-> cleanup
    orchestrator -.-> code_hygiene
    orchestrator -.-> cohesion_repairer
    orchestrator -.-> conclusion_expert
    orchestrator -.-> conflict_auditor
    orchestrator -.-> conflict_resolution
    orchestrator -.-> counterexample_hunter
    orchestrator -.-> d3_expert
    orchestrator -.-> data_exploration_expert
    orchestrator -.-> engine_advisor
    orchestrator -.-> fidelity_auditor
    orchestrator -.-> format_converter
    orchestrator -.-> harness_architect
    orchestrator -.-> interpretation_advisor
    orchestrator -.-> lean_informalization
    orchestrator -.-> lean_prover
    orchestrator -.-> literature_review_expert
    orchestrator -.-> logic_articulator
    orchestrator -.-> main_analysis_expert
    orchestrator -.-> navigator
    orchestrator -.-> output_compiler
    orchestrator -.-> primary_producer
    orchestrator -.-> proof_strategist
    orchestrator -.-> quality_auditor
    orchestrator -.-> reference_manager
    orchestrator -.-> repo_liaison
    orchestrator -.-> retrieval_integrator
    orchestrator -.-> security
    orchestrator -.-> statement_formalizer
    orchestrator -.-> tactic_planner
    orchestrator -.-> technical_validator
    orchestrator -.-> tool_doc_researcher
    orchestrator -.-> tool_pandoc
    orchestrator -.-> topic_scoping_expert
    orchestrator -.-> ux_designer
    orchestrator -.-> visual_designer
    orchestrator -.-> wasm_wat_expert
    orchestrator -.-> ztree_expert
    output_compiler -->|"Convert Missing Components"| format_converter
    output_compiler -->|"Return to Orchestrator"| orchestrator
    output_compiler -->|"Validate Technical Accuracy"| technical_validator
    output_compiler -.-> format_converter
    output_compiler -.-> technical_validator
    post_production_auditor -->|"Adversarial Review"| adversarial
    post_production_auditor -->|"Conflict Audit"| conflict_auditor
    post_production_auditor -->|"Return to Orchestrator"| orchestrator
    post_production_auditor -->|"Security Review"| security
    post_production_auditor -->|"Technical Validation"| technical_validator
    post_production_auditor -.-> adversarial
    post_production_auditor -.-> conflict_auditor
    post_production_auditor -.-> orchestrator
    post_production_auditor -.-> security
    post_production_auditor -.-> technical_validator
    primary_producer -->|"Cohesion Audit"| cohesion_repairer
    primary_producer -->|"Conflict Audit"| conflict_auditor
    primary_producer -->|"Return to Orchestrator"| orchestrator
    primary_producer -->|"Quality Audit"| quality_auditor
    primary_producer -->|"Style Audit"| style_guardian
    primary_producer -.-> cohesion_repairer
    primary_producer -.-> conflict_auditor
    primary_producer -.-> quality_auditor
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
    quality_auditor -->|"Route Cohesion Failures"| cohesion_repairer
    quality_auditor -->|"Return to Orchestrator"| orchestrator
    quality_auditor -->|"Route Corrections to Primary Producer"| primary_producer
    quality_auditor -->|"Route Style Issues"| style_guardian
    quality_auditor -.-> cohesion_repairer
    quality_auditor -.-> primary_producer
    reference_manager -->|"Run Conflict Audit"| conflict_auditor
    reference_manager -->|"Return to Orchestrator"| orchestrator
    reference_manager -.-> conflict_auditor
    repo_liaison -->|"Conflict Audit After Cross-Repo Change"| conflict_auditor
    repo_liaison -->|"Return to Orchestrator"| orchestrator
    repo_liaison -->|"Security Review for Cross-Repo Write"| security
    research_analyst -->|"Adversarial Review"| adversarial
    research_analyst -->|"Return to Orchestrator"| orchestrator
    research_analyst -->|"Technical Validation"| technical_validator
    research_analyst -.-> adversarial
    research_analyst -.-> conflict_auditor
    research_analyst -.-> technical_validator
    retrieval_integrator -->|"Adversarial Review"| adversarial
    retrieval_integrator -->|"Conflict Audit"| conflict_auditor
    retrieval_integrator -->|"Return to Orchestrator"| orchestrator
    retrieval_integrator -->|"Technical Validation"| technical_validator
    retrieval_integrator -.-> adversarial
    retrieval_integrator -.-> conflict_auditor
    retrieval_integrator -.-> technical_validator
    security -->|"Return to Orchestrator"| orchestrator
    statement_formalizer -->|"Audit Hidden Hypotheses"| adversarial
    statement_formalizer -->|"Ask for Readings"| interpretation_advisor
    statement_formalizer -->|"Return to Orchestrator for G-FID"| orchestrator
    statement_formalizer -.-> adversarial
    statement_formalizer -.-> interpretation_advisor
    statement_formalizer -.-> orchestrator
    style_guardian -->|"Return to Orchestrator"| orchestrator
    style_guardian -->|"Route Style Corrections"| primary_producer
    style_guardian -.-> primary_producer
    tactic_planner -->|"Hand to Lean Prover"| lean_prover
    tactic_planner -->|"Ask for a Derivation"| logic_articulator
    tactic_planner -->|"Return to Orchestrator"| orchestrator
    tactic_planner -.-> lean_prover
    tactic_planner -.-> logic_articulator
    tactic_planner -.-> orchestrator
    technical_validator -->|"Log Conflict"| conflict_auditor
    technical_validator -->|"Return to Orchestrator"| orchestrator
    technical_validator -->|"Route Corrections to Primary Producer"| primary_producer
    technical_validator -->|"Route Reference Issues"| reference_manager
    technical_validator -.-> conflict_auditor
    technical_validator -.-> primary_producer
    technical_validator -.-> reference_manager
    tool_doc_researcher -->|"Update Brief and Generated Docs"| agent_updater
    tool_doc_researcher -->|"Return to Orchestrator"| orchestrator
    tool_pandoc -->|"Return to Orchestrator"| orchestrator
    tool_pandoc -->|"Security Clearance for Config Change"| security
    tool_pandoc -->|"Validate Tool Output"| technical_validator
    tool_pandoc -.-> security
    tool_pandoc -.-> technical_validator
    topic_scoping_expert -->|"Vet Brief Before Drafting"| adversarial
    topic_scoping_expert -->|"Return to Orchestrator"| orchestrator
    topic_scoping_expert -->|"Send to Primary Producer"| primary_producer
    topic_scoping_expert -->|"Verify Citations"| reference_manager
    topic_scoping_expert -.-> adversarial
    topic_scoping_expert -.-> primary_producer
    topic_scoping_expert -.-> reference_manager
    visual_designer -->|"Convert Figure Format"| format_converter
    visual_designer -->|"Return to Orchestrator"| orchestrator
    visual_designer -->|"Quality Check Figure"| quality_auditor
    visual_designer -.-> format_converter
    visual_designer -.-> quality_auditor
    wasm_wat_expert -->|"Challenge a performance / partitioning presupposition"| adversarial
    wasm_wat_expert -->|"Return to Orchestrator"| orchestrator
    wasm_wat_expert -->|"Verify / add external citations"| reference_manager
    wasm_wat_expert -->|"Verify numbers/quotes against on-disk artifacts"| technical_validator
    work_summarizer -->|"Run Adversarial Audit"| adversarial
    work_summarizer -->|"Run Conflict Audit"| conflict_auditor
    work_summarizer -->|"Return to Orchestrator"| orchestrator
    work_summarizer -->|"Verify Summary Accuracy"| technical_validator
    work_summarizer -.-> adversarial
    work_summarizer -.-> conflict_auditor
    work_summarizer -.-> technical_validator
    ztree_expert -->|"Challenge a translation presupposition"| adversarial
    ztree_expert -->|"Return to Orchestrator"| orchestrator
    ztree_expert -->|"Verify / add external citations"| reference_manager
    ztree_expert -->|"Clear an authority-bearing feature"| security
    ztree_expert -->|"Verify identifiers, manual pins, and run outputs against disk"| technical_validator
    ztree_expert -->|"Runtime confinement of augmented subjects"| wasm_wat_expert
```

```dot
digraph "baseAgent Agent Team" {
    rankdir=LR;
    node [fontname="Helvetica", fontsize=11, shape=box, style="rounded,filled"];
    edge [fontsize=9];
    "abm-methodology-expert" [label="ABM Methodology Expert", fillcolor="#fff8e8"];
    "adversarial" [label="Adversarial", fillcolor="#e8e8ff"];
    "agent-computation-expert" [label="Agent-Based Computation Expert", fillcolor="#fff8e8"];
    "agent-refactor" [label="Agent Refactor", fillcolor="#e8e8ff"];
    "agent-updater" [label="Agent Updater", fillcolor="#e8e8ff"];
    "architecture-specification-expert" [label="Architecture and Object-Capability Specification Expert", fillcolor="#fff8e8"];
    "axiom-auditor" [label="Axiom Auditor", fillcolor="#f5f5f5"];
    "cleanup" [label="Cleanup", fillcolor="#e8e8ff"];
    "code-hygiene" [label="Code Hygiene", fillcolor="#e8e8ff"];
    "cohesion-repairer" [label="Cohesion Repairer", fillcolor="#e8ffe8"];
    "conclusion-expert" [label="Conclusion and Executive Summary Expert", fillcolor="#fff8e8"];
    "conflict-auditor" [label="Conflict Auditor", fillcolor="#e8e8ff"];
    "conflict-resolution" [label="Conflict Resolution", fillcolor="#e8e8ff"];
    "content-enricher" [label="Content Enricher", fillcolor="#e8ffe8"];
    "counterexample-hunter" [label="Counterexample Hunter", fillcolor="#f5f5f5"];
    "d3-expert" [label="D3 Expert", fillcolor="#fff8e8"];
    "data-exploration-expert" [label="Data Exploration Expert", fillcolor="#fff8e8"];
    "engine-advisor" [label="Engine Advisor", fillcolor="#f5f5f5"];
    "fidelity-auditor" [label="Fidelity Auditor", fillcolor="#f5f5f5"];
    "format-converter" [label="Format Converter", fillcolor="#e8ffe8"];
    "git-operations" [label="Git Operations", fillcolor="#e8e8ff"];
    "harness-architect" [label="Harness Architect", fillcolor="#f5f5f5"];
    "interpretation-advisor" [label="Interpretation Advisor", fillcolor="#f5f5f5"];
    "lean-informalization" [label="Lean Informalization", fillcolor="#f5f5f5"];
    "lean-prover" [label="Lean Prover", fillcolor="#f5f5f5"];
    "literature-review-expert" [label="Literature Review Expert", fillcolor="#fff8e8"];
    "logic-articulator" [label="Logic Articulator", fillcolor="#f5f5f5"];
    "main-analysis-expert" [label="Main Analysis Expert", fillcolor="#fff8e8"];
    "module-doc-author" [label="Module Doc Author", fillcolor="#e8ffe8"];
    "module-doc-validator" [label="Module Doc Validator", fillcolor="#e8ffe8"];
    "navigator" [label="Navigator", fillcolor="#e8e8ff"];
    "orchestrator" [label="Orchestrator", fillcolor="#e8e8ff"];
    "output-compiler" [label="Output Compiler", fillcolor="#e8ffe8"];
    "post-production-auditor" [label="Post-Production Auditor", fillcolor="#f5f5f5"];
    "primary-producer" [label="Primary Producer", fillcolor="#e8ffe8"];
    "proof-strategist" [label="Proof Strategist", fillcolor="#f5f5f5"];
    "quality-auditor" [label="Quality Auditor", fillcolor="#e8ffe8"];
    "reference-manager" [label="Reference Manager", fillcolor="#e8ffe8"];
    "repo-liaison" [label="Repo Liaison", fillcolor="#e8e8ff"];
    "research-analyst" [label="Research Analyst", fillcolor="#f5f5f5"];
    "retrieval-integrator" [label="Retrieval Integrator", fillcolor="#f5f5f5"];
    "security" [label="Security", fillcolor="#e8e8ff"];
    "statement-formalizer" [label="Statement Formalizer", fillcolor="#f5f5f5"];
    "style-guardian" [label="Style Guardian", fillcolor="#e8ffe8"];
    "tactic-planner" [label="Tactic Planner", fillcolor="#f5f5f5"];
    "team-builder" [label="Team Builder", fillcolor="#e8e8ff"];
    "technical-validator" [label="Technical Validator", fillcolor="#e8ffe8"];
    "tool-doc-researcher" [label="Tool Documentation Researcher", fillcolor="#ffe8e8"];
    "tool-pandoc" [label="CLI Tool Specialist", fillcolor="#ffe8e8"];
    "topic-scoping-expert" [label="Topic Scoping and Research Plan Expert", fillcolor="#fff8e8"];
    "ux-designer" [label="UX Designer", fillcolor="#f5f5f5"];
    "visual-designer" [label="Visual Designer", fillcolor="#e8ffe8"];
    "wasm-wat-expert" [label="WASM/WAT Expert", fillcolor="#fff8e8"];
    "work-summarizer" [label="Work Summarizer", fillcolor="#e8ffe8"];
    "ztree-expert" [label="z-Tree Expert", fillcolor="#fff8e8"];
    "adversarial" -> "conflict-auditor" [style=solid, label="Audit for Conflicts"];
    "adversarial" -> "orchestrator" [style=solid, label="Return to Orchestrator"];
    "agent-refactor" -> "conflict-auditor" [style=solid, label="Run Conflict Audit"];
    "agent-refactor" -> "orchestrator" [style=solid, label="Return to Orchestrator"];
    "agent-updater" -> "adversarial" [style=solid, label="Run Adversarial Review"];
    "agent-updater" -> "agent-refactor" [style=solid, label="Refactor Agent Docs"];
    "agent-updater" -> "conflict-auditor" [style=solid, label="Run Conflict Audit"];
    "agent-updater" -> "orchestrator" [style=solid, label="Return to Orchestrator"];
    "architecture-specification-expert" -> "adversarial" [style=solid, label="Vet Brief Before Drafting"];
    "architecture-specification-expert" -> "orchestrator" [style=solid, label="Return to Orchestrator"];
    "architecture-specification-expert" -> "primary-producer" [style=solid, label="Send to Primary Producer"];
    "architecture-specification-expert" -> "reference-manager" [style=solid, label="Verify Citations"];
    "axiom-auditor" -> "lean-prover" [style=solid, label="Kernel Findings to the Prover"];
    "axiom-auditor" -> "orchestrator" [style=solid, label="Return to Orchestrator"];
    "axiom-auditor" -> "statement-formalizer" [style=solid, label="Statement Findings to the Formalizer"];
    "cleanup" -> "orchestrator" [style=solid, label="Return to Orchestrator"];
    "code-hygiene" -> "agent-refactor" [style=solid, label="Agent Refactor (Structural Violations)"];
    "code-hygiene" -> "cleanup" [style=solid, label="Cleanup Agent"];
    "code-hygiene" -> "conflict-auditor" [style=solid, label="Log Conflict"];
    "code-hygiene" -> "orchestrator" [style=solid, label="Return to Orchestrator"];
    "code-hygiene" -> "security" [style=solid, label="Security Clearance (for Deletions)"];
    "cohesion-repairer" -> "orchestrator" [style=solid, label="Return to Orchestrator"];
    "cohesion-repairer" -> "quality-auditor" [style=solid, label="Quality Re-Check"];
    "cohesion-repairer" -> "style-guardian" [style=solid, label="Style Audit After Repairs"];
    "conclusion-expert" -> "adversarial" [style=solid, label="Vet Brief Before Drafting"];
    "conclusion-expert" -> "orchestrator" [style=solid, label="Return to Orchestrator"];
    "conclusion-expert" -> "primary-producer" [style=solid, label="Send to Primary Producer"];
    "conclusion-expert" -> "reference-manager" [style=solid, label="Verify Citations"];
    "conflict-auditor" -> "agent-updater" [style=solid, label="Update Agent Docs"];
    "conflict-auditor" -> "conflict-resolution" [style=solid, label="Resolve Conflicts"];
    "conflict-auditor" -> "orchestrator" [style=solid, label="Return to Orchestrator"];
    "conflict-auditor" -> "technical-validator" [style=solid, label="Verify Source Drift"];
    "conflict-resolution" -> "agent-updater" [style=solid, label="Update Agent Docs"];
    "conflict-resolution" -> "orchestrator" [style=solid, label="Return to Orchestrator"];
    "content-enricher" -> "orchestrator" [style=solid, label="Return to Orchestrator"];
    "content-enricher" -> "technical-validator" [style=solid, label="Validate Enriched Content"];
    "content-enricher" -> "primary-producer" [style=dashed];
    "counterexample-hunter" -> "lean-prover" [style=solid, label="Request a Lean Witness"];
    "counterexample-hunter" -> "orchestrator" [style=solid, label="Return to Orchestrator for G-CX"];
    "engine-advisor" -> "orchestrator" [style=solid, label="Return to Orchestrator"];
    "fidelity-auditor" -> "orchestrator" [style=solid, label="Return to Orchestrator"];
    "fidelity-auditor" -> "statement-formalizer" [style=solid, label="Report Drift to Drafter"];
    "format-converter" -> "orchestrator" [style=solid, label="Return to Orchestrator"];
    "format-converter" -> "output-compiler" [style=solid, label="Pass to Output Compiler"];
    "format-converter" -> "quality-auditor" [style=solid, label="Quality Check After Conversion"];
    "git-operations" -> "agent-updater" [style=solid, label="Update Agent Docs"];
    "git-operations" -> "conflict-resolution" [style=solid, label="Conflict Resolution"];
    "git-operations" -> "orchestrator" [style=solid, label="Return to Orchestrator"];
    "git-operations" -> "security" [style=solid, label="Security Review"];
    "interpretation-advisor" -> "adversarial" [style=solid, label="Audit Selection Presuppositions"];
    "interpretation-advisor" -> "conflict-auditor" [style=solid, label="Audit Interpretive Conflicts"];
    "interpretation-advisor" -> "content-enricher" [style=solid, label="Commission Methodology Guide"];
    "interpretation-advisor" -> "orchestrator" [style=solid, label="Return to Orchestrator"];
    "interpretation-advisor" -> "primary-producer" [style=solid, label="Commission Interpretive Map"];
    "interpretation-advisor" -> "reference-manager" [style=solid, label="Verify Citation Existence"];
    "interpretation-advisor" -> "technical-validator" [style=solid, label="Build Attribution Claim Ledger"];
    "lean-informalization" -> "orchestrator" [style=solid, label="Return to Orchestrator"];
    "lean-informalization" -> "reference-manager" [style=solid, label="Verify / add external citations"];
    "lean-informalization" -> "technical-validator" [style=solid, label="Verify narration against the code"];
    "lean-prover" -> "counterexample-hunter" [style=solid, label="Suspect a Counterexample"];
    "lean-prover" -> "orchestrator" [style=solid, label="Return to Orchestrator"];
    "lean-prover" -> "statement-formalizer" [style=solid, label="Statement Looks Wrong"];
    "lean-prover" -> "tactic-planner" [style=solid, label="Ask for a New Plan"];
    "literature-review-expert" -> "adversarial" [style=solid, label="Vet Brief Before Drafting"];
    "literature-review-expert" -> "orchestrator" [style=solid, label="Return to Orchestrator"];
    "literature-review-expert" -> "primary-producer" [style=solid, label="Send to Primary Producer"];
    "literature-review-expert" -> "reference-manager" [style=solid, label="Verify Citations"];
    "logic-articulator" -> "adversarial" [style=solid, label="Audit Derivations"];
    "logic-articulator" -> "orchestrator" [style=solid, label="Return to Orchestrator"];
    "logic-articulator" -> "proof-strategist" [style=solid, label="Report a Strategy Gap"];
    "logic-articulator" -> "tactic-planner" [style=solid, label="Hand to Tactic Planning"];
    "main-analysis-expert" -> "adversarial" [style=solid, label="Vet Brief Before Drafting"];
    "main-analysis-expert" -> "orchestrator" [style=solid, label="Return to Orchestrator"];
    "main-analysis-expert" -> "primary-producer" [style=solid, label="Send to Primary Producer"];
    "main-analysis-expert" -> "reference-manager" [style=solid, label="Verify Citations"];
    "module-doc-author" -> "conflict-auditor" [style=solid, label="Conflict Audit"];
    "module-doc-author" -> "module-doc-validator" [style=solid, label="Validate Documentation Accuracy"];
    "module-doc-author" -> "orchestrator" [style=solid, label="Return to Orchestrator"];
    "module-doc-validator" -> "conflict-auditor" [style=solid, label="Log Conflict"];
    "module-doc-validator" -> "module-doc-author" [style=solid, label="Route Corrections to Module Doc Author"];
    "module-doc-validator" -> "orchestrator" [style=solid, label="Return to Orchestrator"];
    "navigator" -> "orchestrator" [style=solid, label="Return to Orchestrator"];
    "orchestrator" -> "adversarial" [style=solid, label="Adversarial Review"];
    "orchestrator" -> "agent-refactor" [style=solid, label="Refactor Agent Docs"];
    "orchestrator" -> "agent-updater" [style=solid, label="Update Agent Docs"];
    "orchestrator" -> "cleanup" [style=solid, label="Clean Up Artifacts"];
    "orchestrator" -> "code-hygiene" [style=solid, label="Code Hygiene Audit"];
    "orchestrator" -> "cohesion-repairer" [style=solid, label="Repair Cohesion"];
    "orchestrator" -> "conflict-auditor" [style=solid, label="Conflict Audit"];
    "orchestrator" -> "conflict-resolution" [style=solid, label="Resolve Conflicts"];
    "orchestrator" -> "format-converter" [style=solid, label="Convert / Transform Output"];
    "orchestrator" -> "git-operations" [style=solid, label="Git Operations"];
    "orchestrator" -> "navigator" [style=solid, label="Navigate Project"];
    "orchestrator" -> "output-compiler" [style=solid, label="Compile Final Output"];
    "orchestrator" -> "primary-producer" [style=solid, label="Produce / Revise Deliverable"];
    "orchestrator" -> "quality-auditor" [style=solid, label="Audit Quality"];
    "orchestrator" -> "reference-manager" [style=solid, label="Manage References / Dependencies"];
    "orchestrator" -> "repo-liaison" [style=solid, label="Cross-Repository Liaison"];
    "orchestrator" -> "security" [style=solid, label="Security Review"];
    "orchestrator" -> "style-guardian" [style=solid, label="Enforce Style / Standards"];
    "orchestrator" -> "technical-validator" [style=solid, label="Validate Technical Accuracy"];
    "orchestrator" -> "visual-designer" [style=solid, label="Generate / Revise Diagram"];
    "orchestrator" -> "work-summarizer" [style=solid, label="Summarize Work Period"];
    "orchestrator" -> "abm-methodology-expert" [style=dashed];
    "orchestrator" -> "agent-computation-expert" [style=dashed];
    "orchestrator" -> "axiom-auditor" [style=dashed];
    "orchestrator" -> "conclusion-expert" [style=dashed];
    "orchestrator" -> "counterexample-hunter" [style=dashed];
    "orchestrator" -> "d3-expert" [style=dashed];
    "orchestrator" -> "data-exploration-expert" [style=dashed];
    "orchestrator" -> "engine-advisor" [style=dashed];
    "orchestrator" -> "fidelity-auditor" [style=dashed];
    "orchestrator" -> "harness-architect" [style=dashed];
    "orchestrator" -> "interpretation-advisor" [style=dashed];
    "orchestrator" -> "lean-informalization" [style=dashed];
    "orchestrator" -> "lean-prover" [style=dashed];
    "orchestrator" -> "literature-review-expert" [style=dashed];
    "orchestrator" -> "logic-articulator" [style=dashed];
    "orchestrator" -> "main-analysis-expert" [style=dashed];
    "orchestrator" -> "proof-strategist" [style=dashed];
    "orchestrator" -> "retrieval-integrator" [style=dashed];
    "orchestrator" -> "statement-formalizer" [style=dashed];
    "orchestrator" -> "tactic-planner" [style=dashed];
    "orchestrator" -> "tool-doc-researcher" [style=dashed];
    "orchestrator" -> "tool-pandoc" [style=dashed];
    "orchestrator" -> "topic-scoping-expert" [style=dashed];
    "orchestrator" -> "ux-designer" [style=dashed];
    "orchestrator" -> "wasm-wat-expert" [style=dashed];
    "orchestrator" -> "ztree-expert" [style=dashed];
    "output-compiler" -> "format-converter" [style=solid, label="Convert Missing Components"];
    "output-compiler" -> "orchestrator" [style=solid, label="Return to Orchestrator"];
    "output-compiler" -> "technical-validator" [style=solid, label="Validate Technical Accuracy"];
    "post-production-auditor" -> "adversarial" [style=solid, label="Adversarial Review"];
    "post-production-auditor" -> "conflict-auditor" [style=solid, label="Conflict Audit"];
    "post-production-auditor" -> "orchestrator" [style=solid, label="Return to Orchestrator"];
    "post-production-auditor" -> "security" [style=solid, label="Security Review"];
    "post-production-auditor" -> "technical-validator" [style=solid, label="Technical Validation"];
    "primary-producer" -> "cohesion-repairer" [style=solid, label="Cohesion Audit"];
    "primary-producer" -> "conflict-auditor" [style=solid, label="Conflict Audit"];
    "primary-producer" -> "orchestrator" [style=solid, label="Return to Orchestrator"];
    "primary-producer" -> "quality-auditor" [style=solid, label="Quality Audit"];
    "primary-producer" -> "style-guardian" [style=solid, label="Style Audit"];
    "proof-strategist" -> "adversarial" [style=solid, label="Adversarial Strategy Review"];
    "proof-strategist" -> "counterexample-hunter" [style=solid, label="Probe for Counterexamples"];
    "proof-strategist" -> "logic-articulator" [style=solid, label="Derive the Logical Spine"];
    "proof-strategist" -> "orchestrator" [style=solid, label="Return to Orchestrator"];
    "proof-strategist" -> "statement-formalizer" [style=solid, label="Loop Back to Stage 1"];
    "proof-strategist" -> "tactic-planner" [style=solid, label="Plan Tactics"];
    "quality-auditor" -> "cohesion-repairer" [style=solid, label="Route Cohesion Failures"];
    "quality-auditor" -> "orchestrator" [style=solid, label="Return to Orchestrator"];
    "quality-auditor" -> "primary-producer" [style=solid, label="Route Corrections to Primary Producer"];
    "quality-auditor" -> "style-guardian" [style=solid, label="Route Style Issues"];
    "reference-manager" -> "conflict-auditor" [style=solid, label="Run Conflict Audit"];
    "reference-manager" -> "orchestrator" [style=solid, label="Return to Orchestrator"];
    "repo-liaison" -> "conflict-auditor" [style=solid, label="Conflict Audit After Cross-Repo Change"];
    "repo-liaison" -> "orchestrator" [style=solid, label="Return to Orchestrator"];
    "repo-liaison" -> "security" [style=solid, label="Security Review for Cross-Repo Write"];
    "research-analyst" -> "adversarial" [style=solid, label="Adversarial Review"];
    "research-analyst" -> "orchestrator" [style=solid, label="Return to Orchestrator"];
    "research-analyst" -> "technical-validator" [style=solid, label="Technical Validation"];
    "research-analyst" -> "conflict-auditor" [style=dashed];
    "retrieval-integrator" -> "adversarial" [style=solid, label="Adversarial Review"];
    "retrieval-integrator" -> "conflict-auditor" [style=solid, label="Conflict Audit"];
    "retrieval-integrator" -> "orchestrator" [style=solid, label="Return to Orchestrator"];
    "retrieval-integrator" -> "technical-validator" [style=solid, label="Technical Validation"];
    "security" -> "orchestrator" [style=solid, label="Return to Orchestrator"];
    "statement-formalizer" -> "adversarial" [style=solid, label="Audit Hidden Hypotheses"];
    "statement-formalizer" -> "interpretation-advisor" [style=solid, label="Ask for Readings"];
    "statement-formalizer" -> "orchestrator" [style=solid, label="Return to Orchestrator for G-FID"];
    "style-guardian" -> "orchestrator" [style=solid, label="Return to Orchestrator"];
    "style-guardian" -> "primary-producer" [style=solid, label="Route Style Corrections"];
    "tactic-planner" -> "lean-prover" [style=solid, label="Hand to Lean Prover"];
    "tactic-planner" -> "logic-articulator" [style=solid, label="Ask for a Derivation"];
    "tactic-planner" -> "orchestrator" [style=solid, label="Return to Orchestrator"];
    "technical-validator" -> "conflict-auditor" [style=solid, label="Log Conflict"];
    "technical-validator" -> "orchestrator" [style=solid, label="Return to Orchestrator"];
    "technical-validator" -> "primary-producer" [style=solid, label="Route Corrections to Primary Producer"];
    "technical-validator" -> "reference-manager" [style=solid, label="Route Reference Issues"];
    "tool-doc-researcher" -> "agent-updater" [style=solid, label="Update Brief and Generated Docs"];
    "tool-doc-researcher" -> "orchestrator" [style=solid, label="Return to Orchestrator"];
    "tool-pandoc" -> "orchestrator" [style=solid, label="Return to Orchestrator"];
    "tool-pandoc" -> "security" [style=solid, label="Security Clearance for Config Change"];
    "tool-pandoc" -> "technical-validator" [style=solid, label="Validate Tool Output"];
    "topic-scoping-expert" -> "adversarial" [style=solid, label="Vet Brief Before Drafting"];
    "topic-scoping-expert" -> "orchestrator" [style=solid, label="Return to Orchestrator"];
    "topic-scoping-expert" -> "primary-producer" [style=solid, label="Send to Primary Producer"];
    "topic-scoping-expert" -> "reference-manager" [style=solid, label="Verify Citations"];
    "visual-designer" -> "format-converter" [style=solid, label="Convert Figure Format"];
    "visual-designer" -> "orchestrator" [style=solid, label="Return to Orchestrator"];
    "visual-designer" -> "quality-auditor" [style=solid, label="Quality Check Figure"];
    "wasm-wat-expert" -> "adversarial" [style=solid, label="Challenge a performance / partitioning presupposition"];
    "wasm-wat-expert" -> "orchestrator" [style=solid, label="Return to Orchestrator"];
    "wasm-wat-expert" -> "reference-manager" [style=solid, label="Verify / add external citations"];
    "wasm-wat-expert" -> "technical-validator" [style=solid, label="Verify numbers/quotes against on-disk artifacts"];
    "work-summarizer" -> "adversarial" [style=solid, label="Run Adversarial Audit"];
    "work-summarizer" -> "conflict-auditor" [style=solid, label="Run Conflict Audit"];
    "work-summarizer" -> "orchestrator" [style=solid, label="Return to Orchestrator"];
    "work-summarizer" -> "technical-validator" [style=solid, label="Verify Summary Accuracy"];
    "ztree-expert" -> "adversarial" [style=solid, label="Challenge a translation presupposition"];
    "ztree-expert" -> "orchestrator" [style=solid, label="Return to Orchestrator"];
    "ztree-expert" -> "reference-manager" [style=solid, label="Verify / add external citations"];
    "ztree-expert" -> "security" [style=solid, label="Clear an authority-bearing feature"];
    "ztree-expert" -> "technical-validator" [style=solid, label="Verify identifiers, manual pins, and run outputs against disk"];
    "ztree-expert" -> "wasm-wat-expert" [style=solid, label="Runtime confinement of augmented subjects"];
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
      "display_name": "Adversarial",
      "agent_type": "governance",
      "user_invokable": true,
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
      "display_name": "Agent Refactor",
      "agent_type": "governance",
      "user_invokable": false,
      "tools": [
        "edit",
        "search",
        "agent"
      ]
    },
    "agent-updater": {
      "display_name": "Agent Updater",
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
      "display_name": "Cleanup",
      "agent_type": "governance",
      "user_invokable": false,
      "tools": [
        "edit",
        "search",
        "execute"
      ]
    },
    "code-hygiene": {
      "display_name": "Code Hygiene",
      "agent_type": "governance",
      "user_invokable": false,
      "tools": [
        "read",
        "search"
      ]
    },
    "cohesion-repairer": {
      "display_name": "Cohesion Repairer",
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
        "edit",
        "search",
        "read"
      ]
    },
    "content-enricher": {
      "display_name": "Content Enricher",
      "agent_type": "domain",
      "user_invokable": true,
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
      "display_name": "Format Converter",
      "agent_type": "domain",
      "user_invokable": false,
      "tools": [
        "read",
        "edit",
        "execute"
      ]
    },
    "git-operations": {
      "display_name": "Git Operations",
      "agent_type": "governance",
      "user_invokable": true,
      "tools": [
        "read",
        "execute",
        "search"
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
      "display_name": "Interpretation Advisor",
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
      "user_invokable": true,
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
      "display_name": "Output Compiler",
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
    "primary-producer": {
      "display_name": "Primary Producer",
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
      "display_name": "Reference Manager",
      "agent_type": "domain",
      "user_invokable": false,
      "tools": [
        "read",
        "edit",
        "search",
        "retrieval"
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
      "user_invokable": true,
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
      "display_name": "Team Builder",
      "agent_type": "governance",
      "user_invokable": true,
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
      "display_name": "CLI Tool Specialist",
      "agent_type": "tool_specialist",
      "user_invokable": false,
      "tools": [
        "read",
        "edit",
        "execute",
        "search"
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
      "display_name": "Visual Designer",
      "agent_type": "domain",
      "user_invokable": false,
      "tools": [
        "read",
        "edit",
        "execute",
        "search"
      ]
    },
    "wasm-wat-expert": {
      "display_name": "WASM/WAT Expert",
      "agent_type": "workstream_expert",
      "user_invokable": false,
      "tools": [
        "read",
        "search",
        "edit",
        "runCommands"
      ]
    },
    "work-summarizer": {
      "display_name": "Work Summarizer",
      "agent_type": "domain",
      "user_invokable": true,
      "tools": [
        "read",
        "search",
        "execute",
        "edit",
        "agent"
      ]
    },
    "ztree-expert": {
      "display_name": "z-Tree Expert",
      "agent_type": "workstream_expert",
      "user_invokable": false,
      "tools": [
        "read",
        "search",
        "edit",
        "runCommands"
      ]
    }
  },
  "edges": [
    {
      "source": "adversarial",
      "target": "conflict-auditor",
      "edge_type": "handoff",
      "label": "Audit for Conflicts"
    },
    {
      "source": "adversarial",
      "target": "orchestrator",
      "edge_type": "handoff",
      "label": "Return to Orchestrator"
    },
    {
      "source": "agent-refactor",
      "target": "conflict-auditor",
      "edge_type": "handoff",
      "label": "Run Conflict Audit"
    },
    {
      "source": "agent-refactor",
      "target": "orchestrator",
      "edge_type": "handoff",
      "label": "Return to Orchestrator"
    },
    {
      "source": "agent-refactor",
      "target": "conflict-auditor",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "agent-updater",
      "target": "adversarial",
      "edge_type": "handoff",
      "label": "Run Adversarial Review"
    },
    {
      "source": "agent-updater",
      "target": "agent-refactor",
      "edge_type": "handoff",
      "label": "Refactor Agent Docs"
    },
    {
      "source": "agent-updater",
      "target": "conflict-auditor",
      "edge_type": "handoff",
      "label": "Run Conflict Audit"
    },
    {
      "source": "agent-updater",
      "target": "orchestrator",
      "edge_type": "handoff",
      "label": "Return to Orchestrator"
    },
    {
      "source": "agent-updater",
      "target": "agent-refactor",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "agent-updater",
      "target": "conflict-auditor",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "architecture-specification-expert",
      "target": "adversarial",
      "edge_type": "handoff",
      "label": "Vet Brief Before Drafting"
    },
    {
      "source": "architecture-specification-expert",
      "target": "orchestrator",
      "edge_type": "handoff",
      "label": "Return to Orchestrator"
    },
    {
      "source": "architecture-specification-expert",
      "target": "primary-producer",
      "edge_type": "handoff",
      "label": "Send to Primary Producer"
    },
    {
      "source": "architecture-specification-expert",
      "target": "reference-manager",
      "edge_type": "handoff",
      "label": "Verify Citations"
    },
    {
      "source": "architecture-specification-expert",
      "target": "adversarial",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "architecture-specification-expert",
      "target": "primary-producer",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "architecture-specification-expert",
      "target": "reference-manager",
      "edge_type": "agents-list",
      "label": null
    },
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
      "source": "cleanup",
      "target": "orchestrator",
      "edge_type": "handoff",
      "label": "Return to Orchestrator"
    },
    {
      "source": "code-hygiene",
      "target": "agent-refactor",
      "edge_type": "handoff",
      "label": "Agent Refactor (Structural Violations)"
    },
    {
      "source": "code-hygiene",
      "target": "cleanup",
      "edge_type": "handoff",
      "label": "Cleanup Agent"
    },
    {
      "source": "code-hygiene",
      "target": "conflict-auditor",
      "edge_type": "handoff",
      "label": "Log Conflict"
    },
    {
      "source": "code-hygiene",
      "target": "orchestrator",
      "edge_type": "handoff",
      "label": "Return to Orchestrator"
    },
    {
      "source": "code-hygiene",
      "target": "security",
      "edge_type": "handoff",
      "label": "Security Clearance (for Deletions)"
    },
    {
      "source": "cohesion-repairer",
      "target": "orchestrator",
      "edge_type": "handoff",
      "label": "Return to Orchestrator"
    },
    {
      "source": "cohesion-repairer",
      "target": "quality-auditor",
      "edge_type": "handoff",
      "label": "Quality Re-Check"
    },
    {
      "source": "cohesion-repairer",
      "target": "style-guardian",
      "edge_type": "handoff",
      "label": "Style Audit After Repairs"
    },
    {
      "source": "cohesion-repairer",
      "target": "quality-auditor",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "conclusion-expert",
      "target": "adversarial",
      "edge_type": "handoff",
      "label": "Vet Brief Before Drafting"
    },
    {
      "source": "conclusion-expert",
      "target": "orchestrator",
      "edge_type": "handoff",
      "label": "Return to Orchestrator"
    },
    {
      "source": "conclusion-expert",
      "target": "primary-producer",
      "edge_type": "handoff",
      "label": "Send to Primary Producer"
    },
    {
      "source": "conclusion-expert",
      "target": "reference-manager",
      "edge_type": "handoff",
      "label": "Verify Citations"
    },
    {
      "source": "conclusion-expert",
      "target": "adversarial",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "conclusion-expert",
      "target": "primary-producer",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "conclusion-expert",
      "target": "reference-manager",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "conflict-auditor",
      "target": "agent-updater",
      "edge_type": "handoff",
      "label": "Update Agent Docs"
    },
    {
      "source": "conflict-auditor",
      "target": "conflict-resolution",
      "edge_type": "handoff",
      "label": "Resolve Conflicts"
    },
    {
      "source": "conflict-auditor",
      "target": "orchestrator",
      "edge_type": "handoff",
      "label": "Return to Orchestrator"
    },
    {
      "source": "conflict-auditor",
      "target": "technical-validator",
      "edge_type": "handoff",
      "label": "Verify Source Drift"
    },
    {
      "source": "conflict-auditor",
      "target": "agent-updater",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "conflict-auditor",
      "target": "conflict-resolution",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "conflict-auditor",
      "target": "technical-validator",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "conflict-resolution",
      "target": "agent-updater",
      "edge_type": "handoff",
      "label": "Update Agent Docs"
    },
    {
      "source": "conflict-resolution",
      "target": "orchestrator",
      "edge_type": "handoff",
      "label": "Return to Orchestrator"
    },
    {
      "source": "content-enricher",
      "target": "orchestrator",
      "edge_type": "handoff",
      "label": "Return to Orchestrator"
    },
    {
      "source": "content-enricher",
      "target": "technical-validator",
      "edge_type": "handoff",
      "label": "Validate Enriched Content"
    },
    {
      "source": "content-enricher",
      "target": "primary-producer",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "content-enricher",
      "target": "technical-validator",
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
      "source": "format-converter",
      "target": "orchestrator",
      "edge_type": "handoff",
      "label": "Return to Orchestrator"
    },
    {
      "source": "format-converter",
      "target": "output-compiler",
      "edge_type": "handoff",
      "label": "Pass to Output Compiler"
    },
    {
      "source": "format-converter",
      "target": "quality-auditor",
      "edge_type": "handoff",
      "label": "Quality Check After Conversion"
    },
    {
      "source": "format-converter",
      "target": "quality-auditor",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "git-operations",
      "target": "agent-updater",
      "edge_type": "handoff",
      "label": "Update Agent Docs"
    },
    {
      "source": "git-operations",
      "target": "conflict-resolution",
      "edge_type": "handoff",
      "label": "Conflict Resolution"
    },
    {
      "source": "git-operations",
      "target": "orchestrator",
      "edge_type": "handoff",
      "label": "Return to Orchestrator"
    },
    {
      "source": "git-operations",
      "target": "security",
      "edge_type": "handoff",
      "label": "Security Review"
    },
    {
      "source": "interpretation-advisor",
      "target": "adversarial",
      "edge_type": "handoff",
      "label": "Audit Selection Presuppositions"
    },
    {
      "source": "interpretation-advisor",
      "target": "conflict-auditor",
      "edge_type": "handoff",
      "label": "Audit Interpretive Conflicts"
    },
    {
      "source": "interpretation-advisor",
      "target": "content-enricher",
      "edge_type": "handoff",
      "label": "Commission Methodology Guide"
    },
    {
      "source": "interpretation-advisor",
      "target": "orchestrator",
      "edge_type": "handoff",
      "label": "Return to Orchestrator"
    },
    {
      "source": "interpretation-advisor",
      "target": "primary-producer",
      "edge_type": "handoff",
      "label": "Commission Interpretive Map"
    },
    {
      "source": "interpretation-advisor",
      "target": "reference-manager",
      "edge_type": "handoff",
      "label": "Verify Citation Existence"
    },
    {
      "source": "interpretation-advisor",
      "target": "technical-validator",
      "edge_type": "handoff",
      "label": "Build Attribution Claim Ledger"
    },
    {
      "source": "interpretation-advisor",
      "target": "adversarial",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "interpretation-advisor",
      "target": "conflict-auditor",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "interpretation-advisor",
      "target": "content-enricher",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "interpretation-advisor",
      "target": "orchestrator",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "interpretation-advisor",
      "target": "primary-producer",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "interpretation-advisor",
      "target": "reference-manager",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "interpretation-advisor",
      "target": "technical-validator",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "lean-informalization",
      "target": "orchestrator",
      "edge_type": "handoff",
      "label": "Return to Orchestrator"
    },
    {
      "source": "lean-informalization",
      "target": "reference-manager",
      "edge_type": "handoff",
      "label": "Verify / add external citations"
    },
    {
      "source": "lean-informalization",
      "target": "technical-validator",
      "edge_type": "handoff",
      "label": "Verify narration against the code"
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
      "source": "literature-review-expert",
      "target": "adversarial",
      "edge_type": "handoff",
      "label": "Vet Brief Before Drafting"
    },
    {
      "source": "literature-review-expert",
      "target": "orchestrator",
      "edge_type": "handoff",
      "label": "Return to Orchestrator"
    },
    {
      "source": "literature-review-expert",
      "target": "primary-producer",
      "edge_type": "handoff",
      "label": "Send to Primary Producer"
    },
    {
      "source": "literature-review-expert",
      "target": "reference-manager",
      "edge_type": "handoff",
      "label": "Verify Citations"
    },
    {
      "source": "literature-review-expert",
      "target": "adversarial",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "literature-review-expert",
      "target": "primary-producer",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "literature-review-expert",
      "target": "reference-manager",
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
      "source": "main-analysis-expert",
      "target": "adversarial",
      "edge_type": "handoff",
      "label": "Vet Brief Before Drafting"
    },
    {
      "source": "main-analysis-expert",
      "target": "orchestrator",
      "edge_type": "handoff",
      "label": "Return to Orchestrator"
    },
    {
      "source": "main-analysis-expert",
      "target": "primary-producer",
      "edge_type": "handoff",
      "label": "Send to Primary Producer"
    },
    {
      "source": "main-analysis-expert",
      "target": "reference-manager",
      "edge_type": "handoff",
      "label": "Verify Citations"
    },
    {
      "source": "main-analysis-expert",
      "target": "adversarial",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "main-analysis-expert",
      "target": "primary-producer",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "main-analysis-expert",
      "target": "reference-manager",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "module-doc-author",
      "target": "conflict-auditor",
      "edge_type": "handoff",
      "label": "Conflict Audit"
    },
    {
      "source": "module-doc-author",
      "target": "module-doc-validator",
      "edge_type": "handoff",
      "label": "Validate Documentation Accuracy"
    },
    {
      "source": "module-doc-author",
      "target": "orchestrator",
      "edge_type": "handoff",
      "label": "Return to Orchestrator"
    },
    {
      "source": "module-doc-author",
      "target": "conflict-auditor",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "module-doc-author",
      "target": "module-doc-validator",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "module-doc-validator",
      "target": "conflict-auditor",
      "edge_type": "handoff",
      "label": "Log Conflict"
    },
    {
      "source": "module-doc-validator",
      "target": "module-doc-author",
      "edge_type": "handoff",
      "label": "Route Corrections to Module Doc Author"
    },
    {
      "source": "module-doc-validator",
      "target": "orchestrator",
      "edge_type": "handoff",
      "label": "Return to Orchestrator"
    },
    {
      "source": "module-doc-validator",
      "target": "conflict-auditor",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "module-doc-validator",
      "target": "module-doc-author",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "navigator",
      "target": "orchestrator",
      "edge_type": "handoff",
      "label": "Return to Orchestrator"
    },
    {
      "source": "orchestrator",
      "target": "adversarial",
      "edge_type": "handoff",
      "label": "Adversarial Review"
    },
    {
      "source": "orchestrator",
      "target": "agent-refactor",
      "edge_type": "handoff",
      "label": "Refactor Agent Docs"
    },
    {
      "source": "orchestrator",
      "target": "agent-updater",
      "edge_type": "handoff",
      "label": "Update Agent Docs"
    },
    {
      "source": "orchestrator",
      "target": "cleanup",
      "edge_type": "handoff",
      "label": "Clean Up Artifacts"
    },
    {
      "source": "orchestrator",
      "target": "code-hygiene",
      "edge_type": "handoff",
      "label": "Code Hygiene Audit"
    },
    {
      "source": "orchestrator",
      "target": "cohesion-repairer",
      "edge_type": "handoff",
      "label": "Repair Cohesion"
    },
    {
      "source": "orchestrator",
      "target": "conflict-auditor",
      "edge_type": "handoff",
      "label": "Conflict Audit"
    },
    {
      "source": "orchestrator",
      "target": "conflict-resolution",
      "edge_type": "handoff",
      "label": "Resolve Conflicts"
    },
    {
      "source": "orchestrator",
      "target": "format-converter",
      "edge_type": "handoff",
      "label": "Convert / Transform Output"
    },
    {
      "source": "orchestrator",
      "target": "git-operations",
      "edge_type": "handoff",
      "label": "Git Operations"
    },
    {
      "source": "orchestrator",
      "target": "navigator",
      "edge_type": "handoff",
      "label": "Navigate Project"
    },
    {
      "source": "orchestrator",
      "target": "output-compiler",
      "edge_type": "handoff",
      "label": "Compile Final Output"
    },
    {
      "source": "orchestrator",
      "target": "primary-producer",
      "edge_type": "handoff",
      "label": "Produce / Revise Deliverable"
    },
    {
      "source": "orchestrator",
      "target": "quality-auditor",
      "edge_type": "handoff",
      "label": "Audit Quality"
    },
    {
      "source": "orchestrator",
      "target": "reference-manager",
      "edge_type": "handoff",
      "label": "Manage References / Dependencies"
    },
    {
      "source": "orchestrator",
      "target": "repo-liaison",
      "edge_type": "handoff",
      "label": "Cross-Repository Liaison"
    },
    {
      "source": "orchestrator",
      "target": "security",
      "edge_type": "handoff",
      "label": "Security Review"
    },
    {
      "source": "orchestrator",
      "target": "style-guardian",
      "edge_type": "handoff",
      "label": "Enforce Style / Standards"
    },
    {
      "source": "orchestrator",
      "target": "technical-validator",
      "edge_type": "handoff",
      "label": "Validate Technical Accuracy"
    },
    {
      "source": "orchestrator",
      "target": "visual-designer",
      "edge_type": "handoff",
      "label": "Generate / Revise Diagram"
    },
    {
      "source": "orchestrator",
      "target": "work-summarizer",
      "edge_type": "handoff",
      "label": "Summarize Work Period"
    },
    {
      "source": "orchestrator",
      "target": "abm-methodology-expert",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "orchestrator",
      "target": "adversarial",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "orchestrator",
      "target": "agent-computation-expert",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "orchestrator",
      "target": "agent-refactor",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "orchestrator",
      "target": "agent-updater",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "orchestrator",
      "target": "axiom-auditor",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "orchestrator",
      "target": "cleanup",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "orchestrator",
      "target": "code-hygiene",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "orchestrator",
      "target": "cohesion-repairer",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "orchestrator",
      "target": "conclusion-expert",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "orchestrator",
      "target": "conflict-auditor",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "orchestrator",
      "target": "conflict-resolution",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "orchestrator",
      "target": "counterexample-hunter",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "orchestrator",
      "target": "d3-expert",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "orchestrator",
      "target": "data-exploration-expert",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "orchestrator",
      "target": "engine-advisor",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "orchestrator",
      "target": "fidelity-auditor",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "orchestrator",
      "target": "format-converter",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "orchestrator",
      "target": "harness-architect",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "orchestrator",
      "target": "interpretation-advisor",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "orchestrator",
      "target": "lean-informalization",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "orchestrator",
      "target": "lean-prover",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "orchestrator",
      "target": "literature-review-expert",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "orchestrator",
      "target": "logic-articulator",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "orchestrator",
      "target": "main-analysis-expert",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "orchestrator",
      "target": "navigator",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "orchestrator",
      "target": "output-compiler",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "orchestrator",
      "target": "primary-producer",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "orchestrator",
      "target": "proof-strategist",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "orchestrator",
      "target": "quality-auditor",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "orchestrator",
      "target": "reference-manager",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "orchestrator",
      "target": "repo-liaison",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "orchestrator",
      "target": "retrieval-integrator",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "orchestrator",
      "target": "security",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "orchestrator",
      "target": "statement-formalizer",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "orchestrator",
      "target": "tactic-planner",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "orchestrator",
      "target": "technical-validator",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "orchestrator",
      "target": "tool-doc-researcher",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "orchestrator",
      "target": "tool-pandoc",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "orchestrator",
      "target": "topic-scoping-expert",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "orchestrator",
      "target": "ux-designer",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "orchestrator",
      "target": "visual-designer",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "orchestrator",
      "target": "wasm-wat-expert",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "orchestrator",
      "target": "ztree-expert",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "output-compiler",
      "target": "format-converter",
      "edge_type": "handoff",
      "label": "Convert Missing Components"
    },
    {
      "source": "output-compiler",
      "target": "orchestrator",
      "edge_type": "handoff",
      "label": "Return to Orchestrator"
    },
    {
      "source": "output-compiler",
      "target": "technical-validator",
      "edge_type": "handoff",
      "label": "Validate Technical Accuracy"
    },
    {
      "source": "output-compiler",
      "target": "format-converter",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "output-compiler",
      "target": "technical-validator",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "post-production-auditor",
      "target": "adversarial",
      "edge_type": "handoff",
      "label": "Adversarial Review"
    },
    {
      "source": "post-production-auditor",
      "target": "conflict-auditor",
      "edge_type": "handoff",
      "label": "Conflict Audit"
    },
    {
      "source": "post-production-auditor",
      "target": "orchestrator",
      "edge_type": "handoff",
      "label": "Return to Orchestrator"
    },
    {
      "source": "post-production-auditor",
      "target": "security",
      "edge_type": "handoff",
      "label": "Security Review"
    },
    {
      "source": "post-production-auditor",
      "target": "technical-validator",
      "edge_type": "handoff",
      "label": "Technical Validation"
    },
    {
      "source": "post-production-auditor",
      "target": "adversarial",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "post-production-auditor",
      "target": "conflict-auditor",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "post-production-auditor",
      "target": "orchestrator",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "post-production-auditor",
      "target": "security",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "post-production-auditor",
      "target": "technical-validator",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "primary-producer",
      "target": "cohesion-repairer",
      "edge_type": "handoff",
      "label": "Cohesion Audit"
    },
    {
      "source": "primary-producer",
      "target": "conflict-auditor",
      "edge_type": "handoff",
      "label": "Conflict Audit"
    },
    {
      "source": "primary-producer",
      "target": "orchestrator",
      "edge_type": "handoff",
      "label": "Return to Orchestrator"
    },
    {
      "source": "primary-producer",
      "target": "quality-auditor",
      "edge_type": "handoff",
      "label": "Quality Audit"
    },
    {
      "source": "primary-producer",
      "target": "style-guardian",
      "edge_type": "handoff",
      "label": "Style Audit"
    },
    {
      "source": "primary-producer",
      "target": "cohesion-repairer",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "primary-producer",
      "target": "conflict-auditor",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "primary-producer",
      "target": "quality-auditor",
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
      "source": "quality-auditor",
      "target": "cohesion-repairer",
      "edge_type": "handoff",
      "label": "Route Cohesion Failures"
    },
    {
      "source": "quality-auditor",
      "target": "orchestrator",
      "edge_type": "handoff",
      "label": "Return to Orchestrator"
    },
    {
      "source": "quality-auditor",
      "target": "primary-producer",
      "edge_type": "handoff",
      "label": "Route Corrections to Primary Producer"
    },
    {
      "source": "quality-auditor",
      "target": "style-guardian",
      "edge_type": "handoff",
      "label": "Route Style Issues"
    },
    {
      "source": "quality-auditor",
      "target": "cohesion-repairer",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "quality-auditor",
      "target": "primary-producer",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "reference-manager",
      "target": "conflict-auditor",
      "edge_type": "handoff",
      "label": "Run Conflict Audit"
    },
    {
      "source": "reference-manager",
      "target": "orchestrator",
      "edge_type": "handoff",
      "label": "Return to Orchestrator"
    },
    {
      "source": "reference-manager",
      "target": "conflict-auditor",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "repo-liaison",
      "target": "conflict-auditor",
      "edge_type": "handoff",
      "label": "Conflict Audit After Cross-Repo Change"
    },
    {
      "source": "repo-liaison",
      "target": "orchestrator",
      "edge_type": "handoff",
      "label": "Return to Orchestrator"
    },
    {
      "source": "repo-liaison",
      "target": "security",
      "edge_type": "handoff",
      "label": "Security Review for Cross-Repo Write"
    },
    {
      "source": "research-analyst",
      "target": "adversarial",
      "edge_type": "handoff",
      "label": "Adversarial Review"
    },
    {
      "source": "research-analyst",
      "target": "orchestrator",
      "edge_type": "handoff",
      "label": "Return to Orchestrator"
    },
    {
      "source": "research-analyst",
      "target": "technical-validator",
      "edge_type": "handoff",
      "label": "Technical Validation"
    },
    {
      "source": "research-analyst",
      "target": "adversarial",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "research-analyst",
      "target": "conflict-auditor",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "research-analyst",
      "target": "technical-validator",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "retrieval-integrator",
      "target": "adversarial",
      "edge_type": "handoff",
      "label": "Adversarial Review"
    },
    {
      "source": "retrieval-integrator",
      "target": "conflict-auditor",
      "edge_type": "handoff",
      "label": "Conflict Audit"
    },
    {
      "source": "retrieval-integrator",
      "target": "orchestrator",
      "edge_type": "handoff",
      "label": "Return to Orchestrator"
    },
    {
      "source": "retrieval-integrator",
      "target": "technical-validator",
      "edge_type": "handoff",
      "label": "Technical Validation"
    },
    {
      "source": "retrieval-integrator",
      "target": "adversarial",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "retrieval-integrator",
      "target": "conflict-auditor",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "retrieval-integrator",
      "target": "technical-validator",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "security",
      "target": "orchestrator",
      "edge_type": "handoff",
      "label": "Return to Orchestrator"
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
      "source": "style-guardian",
      "target": "orchestrator",
      "edge_type": "handoff",
      "label": "Return to Orchestrator"
    },
    {
      "source": "style-guardian",
      "target": "primary-producer",
      "edge_type": "handoff",
      "label": "Route Style Corrections"
    },
    {
      "source": "style-guardian",
      "target": "primary-producer",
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
    },
    {
      "source": "technical-validator",
      "target": "conflict-auditor",
      "edge_type": "handoff",
      "label": "Log Conflict"
    },
    {
      "source": "technical-validator",
      "target": "orchestrator",
      "edge_type": "handoff",
      "label": "Return to Orchestrator"
    },
    {
      "source": "technical-validator",
      "target": "primary-producer",
      "edge_type": "handoff",
      "label": "Route Corrections to Primary Producer"
    },
    {
      "source": "technical-validator",
      "target": "reference-manager",
      "edge_type": "handoff",
      "label": "Route Reference Issues"
    },
    {
      "source": "technical-validator",
      "target": "conflict-auditor",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "technical-validator",
      "target": "primary-producer",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "technical-validator",
      "target": "reference-manager",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "tool-doc-researcher",
      "target": "agent-updater",
      "edge_type": "handoff",
      "label": "Update Brief and Generated Docs"
    },
    {
      "source": "tool-doc-researcher",
      "target": "orchestrator",
      "edge_type": "handoff",
      "label": "Return to Orchestrator"
    },
    {
      "source": "tool-pandoc",
      "target": "orchestrator",
      "edge_type": "handoff",
      "label": "Return to Orchestrator"
    },
    {
      "source": "tool-pandoc",
      "target": "security",
      "edge_type": "handoff",
      "label": "Security Clearance for Config Change"
    },
    {
      "source": "tool-pandoc",
      "target": "technical-validator",
      "edge_type": "handoff",
      "label": "Validate Tool Output"
    },
    {
      "source": "tool-pandoc",
      "target": "security",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "tool-pandoc",
      "target": "technical-validator",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "topic-scoping-expert",
      "target": "adversarial",
      "edge_type": "handoff",
      "label": "Vet Brief Before Drafting"
    },
    {
      "source": "topic-scoping-expert",
      "target": "orchestrator",
      "edge_type": "handoff",
      "label": "Return to Orchestrator"
    },
    {
      "source": "topic-scoping-expert",
      "target": "primary-producer",
      "edge_type": "handoff",
      "label": "Send to Primary Producer"
    },
    {
      "source": "topic-scoping-expert",
      "target": "reference-manager",
      "edge_type": "handoff",
      "label": "Verify Citations"
    },
    {
      "source": "topic-scoping-expert",
      "target": "adversarial",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "topic-scoping-expert",
      "target": "primary-producer",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "topic-scoping-expert",
      "target": "reference-manager",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "visual-designer",
      "target": "format-converter",
      "edge_type": "handoff",
      "label": "Convert Figure Format"
    },
    {
      "source": "visual-designer",
      "target": "orchestrator",
      "edge_type": "handoff",
      "label": "Return to Orchestrator"
    },
    {
      "source": "visual-designer",
      "target": "quality-auditor",
      "edge_type": "handoff",
      "label": "Quality Check Figure"
    },
    {
      "source": "visual-designer",
      "target": "format-converter",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "visual-designer",
      "target": "quality-auditor",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "wasm-wat-expert",
      "target": "adversarial",
      "edge_type": "handoff",
      "label": "Challenge a performance / partitioning presupposition"
    },
    {
      "source": "wasm-wat-expert",
      "target": "orchestrator",
      "edge_type": "handoff",
      "label": "Return to Orchestrator"
    },
    {
      "source": "wasm-wat-expert",
      "target": "reference-manager",
      "edge_type": "handoff",
      "label": "Verify / add external citations"
    },
    {
      "source": "wasm-wat-expert",
      "target": "technical-validator",
      "edge_type": "handoff",
      "label": "Verify numbers/quotes against on-disk artifacts"
    },
    {
      "source": "work-summarizer",
      "target": "adversarial",
      "edge_type": "handoff",
      "label": "Run Adversarial Audit"
    },
    {
      "source": "work-summarizer",
      "target": "conflict-auditor",
      "edge_type": "handoff",
      "label": "Run Conflict Audit"
    },
    {
      "source": "work-summarizer",
      "target": "orchestrator",
      "edge_type": "handoff",
      "label": "Return to Orchestrator"
    },
    {
      "source": "work-summarizer",
      "target": "technical-validator",
      "edge_type": "handoff",
      "label": "Verify Summary Accuracy"
    },
    {
      "source": "work-summarizer",
      "target": "adversarial",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "work-summarizer",
      "target": "conflict-auditor",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "work-summarizer",
      "target": "technical-validator",
      "edge_type": "agents-list",
      "label": null
    },
    {
      "source": "ztree-expert",
      "target": "adversarial",
      "edge_type": "handoff",
      "label": "Challenge a translation presupposition"
    },
    {
      "source": "ztree-expert",
      "target": "orchestrator",
      "edge_type": "handoff",
      "label": "Return to Orchestrator"
    },
    {
      "source": "ztree-expert",
      "target": "reference-manager",
      "edge_type": "handoff",
      "label": "Verify / add external citations"
    },
    {
      "source": "ztree-expert",
      "target": "security",
      "edge_type": "handoff",
      "label": "Clear an authority-bearing feature"
    },
    {
      "source": "ztree-expert",
      "target": "technical-validator",
      "edge_type": "handoff",
      "label": "Verify identifiers, manual pins, and run outputs against disk"
    },
    {
      "source": "ztree-expert",
      "target": "wasm-wat-expert",
      "edge_type": "handoff",
      "label": "Runtime confinement of augmented subjects"
    }
  ],
  "adjacency": {
    "abm-methodology-expert": [],
    "adversarial": [
      "conflict-auditor",
      "orchestrator"
    ],
    "agent-computation-expert": [],
    "agent-refactor": [
      "conflict-auditor",
      "orchestrator"
    ],
    "agent-updater": [
      "adversarial",
      "agent-refactor",
      "conflict-auditor",
      "orchestrator"
    ],
    "architecture-specification-expert": [
      "adversarial",
      "orchestrator",
      "primary-producer",
      "reference-manager"
    ],
    "axiom-auditor": [
      "lean-prover",
      "orchestrator",
      "statement-formalizer"
    ],
    "cleanup": [
      "orchestrator"
    ],
    "code-hygiene": [
      "agent-refactor",
      "cleanup",
      "conflict-auditor",
      "orchestrator",
      "security"
    ],
    "cohesion-repairer": [
      "orchestrator",
      "quality-auditor",
      "style-guardian"
    ],
    "conclusion-expert": [
      "adversarial",
      "orchestrator",
      "primary-producer",
      "reference-manager"
    ],
    "conflict-auditor": [
      "agent-updater",
      "conflict-resolution",
      "orchestrator",
      "technical-validator"
    ],
    "conflict-resolution": [
      "agent-updater",
      "orchestrator"
    ],
    "content-enricher": [
      "orchestrator",
      "primary-producer",
      "technical-validator"
    ],
    "counterexample-hunter": [
      "lean-prover",
      "orchestrator"
    ],
    "d3-expert": [],
    "data-exploration-expert": [],
    "engine-advisor": [
      "orchestrator"
    ],
    "fidelity-auditor": [
      "orchestrator",
      "statement-formalizer"
    ],
    "format-converter": [
      "orchestrator",
      "output-compiler",
      "quality-auditor"
    ],
    "git-operations": [
      "agent-updater",
      "conflict-resolution",
      "orchestrator",
      "security"
    ],
    "harness-architect": [],
    "interpretation-advisor": [
      "adversarial",
      "conflict-auditor",
      "content-enricher",
      "orchestrator",
      "primary-producer",
      "reference-manager",
      "technical-validator"
    ],
    "lean-informalization": [
      "orchestrator",
      "reference-manager",
      "technical-validator"
    ],
    "lean-prover": [
      "counterexample-hunter",
      "orchestrator",
      "statement-formalizer",
      "tactic-planner"
    ],
    "literature-review-expert": [
      "adversarial",
      "orchestrator",
      "primary-producer",
      "reference-manager"
    ],
    "logic-articulator": [
      "adversarial",
      "orchestrator",
      "proof-strategist",
      "tactic-planner"
    ],
    "main-analysis-expert": [
      "adversarial",
      "orchestrator",
      "primary-producer",
      "reference-manager"
    ],
    "module-doc-author": [
      "conflict-auditor",
      "module-doc-validator",
      "orchestrator"
    ],
    "module-doc-validator": [
      "conflict-auditor",
      "module-doc-author",
      "orchestrator"
    ],
    "navigator": [
      "orchestrator"
    ],
    "orchestrator": [
      "abm-methodology-expert",
      "adversarial",
      "agent-computation-expert",
      "agent-refactor",
      "agent-updater",
      "axiom-auditor",
      "cleanup",
      "code-hygiene",
      "cohesion-repairer",
      "conclusion-expert",
      "conflict-auditor",
      "conflict-resolution",
      "counterexample-hunter",
      "d3-expert",
      "data-exploration-expert",
      "engine-advisor",
      "fidelity-auditor",
      "format-converter",
      "git-operations",
      "harness-architect",
      "interpretation-advisor",
      "lean-informalization",
      "lean-prover",
      "literature-review-expert",
      "logic-articulator",
      "main-analysis-expert",
      "navigator",
      "output-compiler",
      "primary-producer",
      "proof-strategist",
      "quality-auditor",
      "reference-manager",
      "repo-liaison",
      "retrieval-integrator",
      "security",
      "statement-formalizer",
      "style-guardian",
      "tactic-planner",
      "technical-validator",
      "tool-doc-researcher",
      "tool-pandoc",
      "topic-scoping-expert",
      "ux-designer",
      "visual-designer",
      "wasm-wat-expert",
      "work-summarizer",
      "ztree-expert"
    ],
    "output-compiler": [
      "format-converter",
      "orchestrator",
      "technical-validator"
    ],
    "post-production-auditor": [
      "adversarial",
      "conflict-auditor",
      "orchestrator",
      "security",
      "technical-validator"
    ],
    "primary-producer": [
      "cohesion-repairer",
      "conflict-auditor",
      "orchestrator",
      "quality-auditor",
      "style-guardian"
    ],
    "proof-strategist": [
      "adversarial",
      "counterexample-hunter",
      "logic-articulator",
      "orchestrator",
      "statement-formalizer",
      "tactic-planner"
    ],
    "quality-auditor": [
      "cohesion-repairer",
      "orchestrator",
      "primary-producer",
      "style-guardian"
    ],
    "reference-manager": [
      "conflict-auditor",
      "orchestrator"
    ],
    "repo-liaison": [
      "conflict-auditor",
      "orchestrator",
      "security"
    ],
    "research-analyst": [
      "adversarial",
      "conflict-auditor",
      "orchestrator",
      "technical-validator"
    ],
    "retrieval-integrator": [
      "adversarial",
      "conflict-auditor",
      "orchestrator",
      "technical-validator"
    ],
    "security": [
      "orchestrator"
    ],
    "statement-formalizer": [
      "adversarial",
      "interpretation-advisor",
      "orchestrator"
    ],
    "style-guardian": [
      "orchestrator",
      "primary-producer"
    ],
    "tactic-planner": [
      "lean-prover",
      "logic-articulator",
      "orchestrator"
    ],
    "team-builder": [],
    "technical-validator": [
      "conflict-auditor",
      "orchestrator",
      "primary-producer",
      "reference-manager"
    ],
    "tool-doc-researcher": [
      "agent-updater",
      "orchestrator"
    ],
    "tool-pandoc": [
      "orchestrator",
      "security",
      "technical-validator"
    ],
    "topic-scoping-expert": [
      "adversarial",
      "orchestrator",
      "primary-producer",
      "reference-manager"
    ],
    "ux-designer": [],
    "visual-designer": [
      "format-converter",
      "orchestrator",
      "quality-auditor"
    ],
    "wasm-wat-expert": [
      "adversarial",
      "orchestrator",
      "reference-manager",
      "technical-validator"
    ],
    "work-summarizer": [
      "adversarial",
      "conflict-auditor",
      "orchestrator",
      "technical-validator"
    ],
    "ztree-expert": [
      "adversarial",
      "orchestrator",
      "reference-manager",
      "security",
      "technical-validator",
      "wasm-wat-expert"
    ]
  }
}
```
<!-- AGENTTEAMS:END content -->
