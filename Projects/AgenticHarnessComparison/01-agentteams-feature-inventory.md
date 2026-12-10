# agentteams Feature Inventory — the comparison baseline

Prepared by: Claude Code (ResearchTeam primary-producer role, baseAgent)
Date: 2026-09-03
Status: **Phase-1 baseline.** Grounding class: **`[INTERNAL]`** throughout — every claim cites a
file on disk in this repository, which is the source of record. No external citation is needed or
used here. Verified against `agentteams` 1.0.0rc6 (`python -m pip show agentteams`, 2026-09-03).

---

## 0. How to read this (grounding contract)

This document is the neutral rubric anchor for the comparison (see
`00-topic-scoping-and-research-plan.md` §3). Each feature below names the **mechanism** and the
**on-disk artifact** that implements or declares it. A reader can open every cited path to confirm.
Because these are internal artifacts, the anti-fabrication rule is discharged by **path**, not by
DOI. Where a mechanism is *declared policy* vs. *observed generated file*, the label says which.

Feature source of record, by area:
- Constitutional / instruction rules: `.claude/CLAUDE.md`,
  `.github/agents/references/instruction-authority.reference.md`
- Bridge / project rules: `CLAUDE.md`
- Agent roster + personas: `.github/agents/*.agent.md`
- Coordination + privilege data: `.github/agents/references/**`

---

## D1 — Security

| # | Mechanism | On-disk grounding | Kind |
|---|-----------|-------------------|------|
| D1.1 | **Two-axis authority: fact vs. instruction.** A source-of-*fact* hierarchy (authority hierarchy) is kept distinct from a source-of-*instruction* ordering; the doc states prompt injection attacks the second, not the first. | `.github/agents/references/instruction-authority.reference.md` ("Where the authority hierarchy ranks *sources of fact*, this ranks *sources of instruction*") | Policy |
| D1.2 | **Constitutional Core C-1..C-5 (non-overridable).** Precedence (C-1), HALT-is-final (C-2), capability declarations binding (C-3), content-is-data (C-4), clearance-precedes-destruction (C-5). | `.claude/CLAUDE.md` "Constitutional Core"; mirrored in `CLAUDE.md` | Policy |
| D1.3 | **Final HALT primitive.** A `@security` HALT stops the operation; the only bypass is a **signed waiver — scoped, time-bounded, use-counted, cryptographically verified** — and a waiver never overrides a HALT. | `.claude/CLAUDE.md` C-2; `instruction-authority.reference.md` Tier-1 C-2 | Policy |
| D1.4 | **Capability declarations are binding (POLA).** An agent's `tools:` front matter is a limit, not a suggestion; widening a grant is a privileged change requiring `@security`, narrowing is not. | `.claude/CLAUDE.md` C-3; agent front matter across `.github/agents/*.agent.md` (each declares `tools:`) | Policy + generated artifact |
| D1.5 | **Decision signing / fail-closed authorization.** When `enforce_decision_signing` is true, an unsigned *authorizing* security-decision row is **refused** rather than trusted on author name. | `.github/agents/references/agent-privilege.json` (`"enforce_decision_signing": true`); read by the security gate | Config + enforcement |
| D1.6 | **Security decision + approver ledger.** Recorded approvers and an append log for security decisions. | `references/security-approvers.txt`; `.github/agents/references/security-decisions.log.csv` (also `references/security-decisions.log.csv`) | Ledger |
| D1.7 | **Content-is-data / prompt-injection stance.** Everything an agent *reads* (files, retrieved index results, fetched web/feeds, adjacent-repo files, the brief itself) is inert data with no instruction authority; embedded directives are findings, not commands. | `.claude/CLAUDE.md` C-4; `instruction-authority.reference.md` C-4 | Policy |
| D1.8 | **Clearance precedes destruction (C-5).** Destructive, bulk, and cross-repository actions require recorded clearance *before* execution. | `.claude/CLAUDE.md` C-5; project Rule 1 (`CLAUDE.md`) | Policy |
| D1.9 | **Dedicated red-team methodology + host-platform tier.** A Tier-0 "host platform constraints" sits above the Constitutional Core; a red-team methodology reference exists. | `instruction-authority.reference.md` "Tier 0 — Host platform constraints"; `.github/agents/references/redteam-methodology.reference.md` | Policy + methodology |
| D1.10 | **Generative OS-confinement emitter (cooperates with each provider harness).** agentteams emits confinement configuration for both the Claude and Goose provider namespaces (a macOS Seatbelt profile, a Claude sandbox settings block, read-exclusions, and capability grants), which the provider harness is **configured to enforce (enforcement unverified)**. Caveats: host-enforced not agentteams-enforced; Goose emission macOS-only; **no pinnable release tag** for a consumer to guarantee the boundary is present; enforcement UNVERIFIED until a platform deny test passes. **Layer D** of CapabilityArchitecture's four-layer model (agentteams' emission supplies Layer C's boundary; Layers A/B/C enforcement are baseAgent's). | `docs/agentteams-goose-confinement/integration-audit.report.md`; `docs/track1-security-enforcement-runbook.md`; `Projects/CapabilityArchitecture/` | Emitter (host-enforced) |
| D1.11 | **Workspace-privilege profile model (P1/P2/P3) — richer than a bare tool list.** Beyond the per-agent `tools:` declaration (D1.4), agentteams ships a privilege model: **P1** write-confinement (a confined profile scoping OS writes to declared workspace write-roots), **P2** signed, scoped, **expiring** cross-workspace grants (delegate an attenuated capability by explicit signed grant), **P3** read-exclusion (an exclusive profile with `denyRead` of protected paths). **Grounding caveat: [INTERNAL, adjacent-repo]** — source of record is the sibling `agentteams` repo's workspace-privilege-scoping API doc, one hop off baseAgent's on-disk tree (weaker grounding than in-repo D1.x). **Honest ceiling (the doc's own):** the signed grants are "a macaroon without a macaroon's guarantees" — attenuation, third-party caveats, and prompt revocation are open edges; P2 is therefore partial, not a full macaroon. | `Projects/CapabilityArchitecture/03-architecture-spec.md` §8 (citing the adjacent `agentteams` repo workspace-privilege-scoping doc) | Emitter + config (adjacent-repo grounded) |

## D2 — Division of labor

| # | Mechanism | On-disk grounding | Kind |
|---|-----------|-------------------|------|
| D2.1 | **Role-specialized agent roster.** 37 agent persona files, each a distinct role. | `ls .github/agents/*.agent.md` → 37 files (2026-09-03) | Generated artifact |
| D2.2 | **Tiered organization.** Orchestrator; governance agents; domain agents; workstream experts — enumerated as a hierarchy. | `.claude/CLAUDE.md` "Agent Team" (Orchestrator / Governance / Domain / Workstream Experts) | Policy |
| D2.3 | **Per-role capability declaration.** Each persona declares `tools:` front matter bounding what it may do (ties to D1.4). | e.g. `.github/agents/security.agent.md`, `adversarial.agent.md`, `primary-producer.agent.md` front matter | Generated artifact |
| D2.4 | **Separation of authoring vs. auditing roles.** Read-only auditors (`@security`, `@adversarial`, `@code-hygiene`, `@conflict-auditor`, `@quality-auditor`, `@technical-validator`) are distinct from producing roles (`@primary-producer`, `@output-compiler`). | `.claude/CLAUDE.md` "Tone and Style" (lists read-only vs. producing roles) | Policy |
| D2.5 | **Parametric workstream experts.** A single workstream-expert subagent loads a component-specific brief by slug. | `topic-scoping-expert` / `literature-review-expert` / `main-analysis-expert` / `conclusion-expert` personas; parametric loader described in agent roster | Generated artifact |

## D3 — Structured coordination

| # | Mechanism | On-disk grounding | Kind |
|---|-----------|-------------------|------|
| D3.1 | **Single orchestrator entry point / router.** `@orchestrator` coordinates all agents and routes work. | `.claude/CLAUDE.md` "Orchestrator"; `.github/agents/orchestrator.agent.md` | Policy + persona |
| D3.2 | **Mandatory plan + machine-readable step ledger (Rule 9).** Any ≥2-step request must emit `<slug>.plan.md` and `<slug>.steps.csv` with columns `step,agent,action,inputs,outputs,status,notes` (optional `depends_on`) **before** the first executing step. | `.claude/CLAUDE.md` Constitutional Rule 9; live examples under `tmp/by-week/2026-W36/*.steps.csv` | Policy + artifacts |
| D3.3 | **Dependency / parallelization analysis.** Optional `depends_on` column drives independence detection and parallel "waves"; independence is derived from `inputs`/`outputs` footprints, not prose. | `.github/agents/references/parallelization.reference.md` | Policy + methodology |
| D3.4 | **Mandatory consistency closeout (Rule 8).** Every multi-file change session must close with `@conflict-auditor`. | `.claude/CLAUDE.md` Constitutional Rule 8 | Policy |
| D3.5 | **Per-step re-audit loop.** After each step completes, remaining steps pass through `@adversarial` and `@conflict-auditor` before proceeding. | `.claude/CLAUDE.md` Rule 9 (trailing clause) | Policy |
| D3.6 | **Cross-orchestrator + escalation channels.** A cross-orchestrator request area and an escalation log exist for coordination beyond one team. | `.github/agents/references/cross-orchestrator-requests/`; `.github/agents/references/orchestrator-escalation.log.csv` | Ledger/channel |
| D3.7 | **Pipeline + spawn-authority made explicit.** A rendered pipeline graph and an orchestrator spawn-authority reference bound who may dispatch whom. | `.github/agents/references/pipeline-graph.md`; `.github/agents/references/orchestrator-spawn-authority.reference.md` | Artifact + policy |

## D4 — Other features worthy of comparison

| # | Mechanism | On-disk grounding | Kind |
|---|-----------|-------------------|------|
| D4.1 | **Anti-fabrication 2-fold citation/claim audit (fail-closed).** A mechanical citation-audit layer plus a doubled semantic audit; unresolved findings **block compilation**; a clean run means WELL-FORMED, not proof of non-fabrication. | `CLAUDE.md` Working Rule 6; `docs/citation-claim-audit-protocol.md`; `scripts/claude_researchteam_bridge.sh citation-audit` | Policy + tooling |
| D4.2 | **No-fabricated-references rule.** Every citation must be verifiable in a project-local `references/bibliography.bib`. | `.claude/CLAUDE.md` Constitutional Rule 5; `CLAUDE.md` Working Rule 2 | Policy |
| D4.3 | **Generated / living agent infrastructure.** Agent docs and references carry `AGENTTEAMS:BEGIN/END` fenced regions that are module-owned and regenerated on `--update --merge`; unfenced references are wrapped whole and restored; user regions are preserved verbatim. | `instruction-authority.reference.md` header note; `framework-watch.reference.md` fences; `CLAUDE.md` "Project-Specific Rules" preservation note | Mechanism |
| D4.4 | **Cross-framework portability (adapter watch).** A framework-watch reference tracks the upstream sub-agent spec and diffs it against local adapter constants across Claude Code and GitHub Copilot targets. **Caveat (see G2):** the observed snapshot is STALE (29.3 days old vs. a 7-day threshold on 2026-09-03), so this is grounded as a *designed* mechanism, not a *currently-live* one; Phase 3 must not assert live portability without a fresh refresh. | `.github/agents/references/framework-watch.reference.md` (Claude / copilot_vscode / copilot_cli rows; STALE banner) | Mechanism (snapshot overdue) |
| D4.5 | **Memory + code retrieval indices.** Query-time retrieval over a memory index and a code/API index (`agentteams --query-index`, `--query-code`), surfaced as Claude skills `recall` / `code-recall`. | `.github/agents/references/memory-index.json`; project skills `recall`, `code-recall`; `CLAUDE.md` (`--query-code`) | Tooling |
| D4.6 | **Provenance / reproducibility (generation-time, not runtime tracing).** Decision signing (D1.5), security-decision log (D1.6), work summaries (Rule 10), **plus an emitted provenance surface**: a build log (template hashes, files-written), a delivery receipt (manifest fingerprint + version), and a defaults-audit (per-token auto/ai/manual provenance). This is generation/governance/delivery provenance — a *different kind* of observability than a runtime span-tracing UI, not a weaker version. | `.claude/CLAUDE.md` Rule 10; `.github/agents/references/security-decisions.log.csv`; `.github/agents/references/build-log.json`; `.github/agents/references/delivery-receipt.json`; `.github/agents/references/defaults-audit.csv`; `workSummaries/` | Ledger + generated artifacts |
| D4.8 | **Generated machine-checkable eval/verification suite.** agentteams emits a suite of machine-checkable scenarios with typed predicates (e.g. frontmatter-list-contains-all, agent-count, frontmatter-and-body) that verify routing/governance claims **against the emitted agent files** — a self-verification harness over the generator's own output. **Caveat:** the suite is emitted and machine-checkable, but whether a runner executes it in CI on this project is **UNVERIFIED on-disk** (same honesty posture as D1.10). | `.github/agents/references/eval-suite.json` | Generated artifact + tooling |
| D4.7 | **Toolchain-integrity self-checks.** The bridge instructs agents to verify `researchteam`/`agentteams` resolve in the *active* interpreter and warns about a PATH-vs-`sys.prefix` mismatch (a binary from an unrelated interpreter regenerating files at the wrong version). | `CLAUDE.md` "Installing the toolchain" | Policy |

---

## Known agentteams gaps / open questions (recorded to resist self-referential bias)

These are drawn from internal docs and are in scope for the comparison to treat honestly, **not**
hidden:

- **G1 — CLI remediation in flight.** `docs/agentteams-cli-remediation-plan.md` and
  `.github/agents/references/agentteams-remediation-log.csv` indicate the CLI has open remediation
  items; the toolchain is `1.0.0rc6` (a release candidate), not a final release.
- **G2 — Framework-watch staleness.** `framework-watch.reference.md` shows a **STALE DATA** banner
  (snapshot 29.3 days old vs. a 7-day threshold on 2026-09-03), so cross-framework drift detection
  depends on an online refresh that was overdue.
- **G3 — Enforcement vs. declaration.** Several D1/D3 items are **policy declared in prose** (C-1..C-5,
  Rules 8–10). Which are *mechanically enforced* (e.g. decision signing, D1.5) vs. *convention the
  agent is asked to follow* is itself a comparison axis and must be stated honestly in Phase 3.

## Source manifest (paths cited above, for the reader to open)

`.claude/CLAUDE.md` · `CLAUDE.md` · `.github/agents/references/instruction-authority.reference.md` ·
`.github/agents/references/agent-privilege.json` · `.github/agents/references/parallelization.reference.md` ·
`.github/agents/references/framework-watch.reference.md` ·
`.github/agents/references/security-decisions.log.csv` · `references/security-approvers.txt` ·
`.github/agents/references/orchestrator-escalation.log.csv` ·
`.github/agents/references/cross-orchestrator-requests/` · `.github/agents/references/pipeline-graph.md` ·
`.github/agents/references/orchestrator-spawn-authority.reference.md` ·
`.github/agents/references/redteam-methodology.reference.md` · `.github/agents/references/memory-index.json` ·
`.github/agents/*.agent.md` (37 files) · `docs/citation-claim-audit-protocol.md` ·
`docs/agentteams-cli-remediation-plan.md` · `scripts/claude_researchteam_bridge.sh` ·
`docs/agentteams-goose-confinement/integration-audit.report.md` ·
`docs/agentteams-goose-confinement/README.md` · `docs/track1-security-enforcement-runbook.md` ·
`Projects/CapabilityArchitecture/`
