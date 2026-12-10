<!-- AGENTTEAMS:BEGIN registry_header v=2 -->
# Adjacent Repository Registry — baseAgent

This file is the authoritative registry of repositories adjacent to **baseAgent** whose agent infrastructure may be affected by — or may affect — activity in this project.

Maintained by `@repo-liaison`. Every cross-repository update must be recorded here.

> **Path notation:** record repository paths with tilde (`~/`) notation (e.g. `~/repos/foo`), never absolute home-directory paths. The `@security` OPSEC rule flags home-directory prefixes in committed files, so an absolute path here becomes a standing scan finding.

> **Merge-safe:** This file uses AGENTTEAMS fencing on the header only. All content below the header (Active Entries, Coordination Log, Retired Entries) is user-authored and is preserved automatically on `--merge` runs.
<!-- AGENTTEAMS:END registry_header -->

<!-- AGENTTEAMS:BEGIN cross_orchestrator_coordination_log v=1 -->
## Cross-Orchestrator Coordination Log

Coordination requests exchanged with adjacent orchestrators are saved as individual artifacts in `references/cross-orchestrator-requests/`.

If you maintain a tabular log, store it in `adjacent-repos-coordination-log.csv`.
Append one row per coordination: `date,adjacent_repo,direction,outcome`

---
<!-- AGENTTEAMS:END cross_orchestrator_coordination_log -->

<!-- AGENTTEAMS:BEGIN retired_entries v=1 -->
## Retired Entries

Entries for repositories whose agent infrastructure no longer exists at the registered path, or whose relationship to this project has ended.

*No retired entries.*
<!-- AGENTTEAMS:END retired_entries -->

---

## Active Entries

<!-- Add one entry per adjacent repository. Format:

### <Repository Name>

| Field                | Value |
|----------------------|-------|
| **Local path**       | `N/A` |
| **Agent infra path** | `N/A` |
| **Relationship**     | Brief description of why this project interacts with it |
| **Registered**       | YYYY-MM-DD |
| **Orchestrator**     | `yes` / `no` — does this repo have its own orchestrator.agent.md? |

#### Changelog

| Date | Action | Files changed | Summary |
|------|--------|---------------|---------|

-->

### AgentTeamsModule (agentteams)

| Field                | Value |
|----------------------|-------|
| **Local path**       | `~/githubrepositories/agentteams` |
| **Agent infra path** | `~/githubrepositories/agentteams/.github/agents` |
| **Relationship**     | agentteams generates and maintains the agent team infrastructure (copilot-vscode + goose) consumed by baseAgent. baseAgent's Goose backend transport (`augment/backends/goose_adapter.py`) drives `goose run` headlessly — the same Goose CLI that agentteams generates recipes for and documents runtime patterns for. agentteams P1-1 (Goose macOS Seatbelt OS-confinement) was filed as a cross-orchestrator request by baseAgent and has been merged. |
| **Registered**       | 2026-08-29 |
| **Orchestrator**     | `yes` |

#### Changelog

> Log entries are stored in [`adjacent-repos-changelog.csv`](adjacent-repos-changelog.csv). Append one row per update: `date,repo_name,action,files_changed,summary`

### mathAgents (mathagents)

| Field                | Value |
|----------------------|-------|
| **Local path**       | `~/githubrepositories/mathAgents` |
| **Agent infra path** | `~/githubrepositories/mathAgents/.github/agents` |
| **Relationship**     | Upstream dependency. baseAgent installs the public `mathagents` package (the `proofs` extra, pinned to the peeled commit `274bceaa` of the signed tag `v1.1.0`, from `https://github.com/jlcatonjr/mathAgents.git` since #328, 11 Nov 2026; the private history is `jlcatonjr/mathAgents-private`) and runs its Lean gates against the `Projects/AgenticCapital` instance. Its nine pipeline agents are researchers (decision D39: no `edit`; four keep `execute` for checks; the orchestrator is the only writer), rendered by `mathagents sync --write` under Jim's signed decisions of 2026-10-05 and 2026-10-06 onto Copilot, Claude and Goose (`[agents] surfaces = ["claude", "goose"]`, D67, 2026-10-18; Goose generated but not operational). Codex is frozen for the nine: mathagents refuses a codex surface, the committed `.codex/agents/` files stay as they are, and the nine are not operational on Codex (D61, D67; deferred to 1.2.0); baseAgent keeps its own `interpretation-advisor` and `lean-informalization`. A harness fix goes upstream in mathAgents, never as a local patch. A collaborator switches it off per machine with `MATHAGENTS_ENABLED=0` in `.env`. Guide: `docs/mathagents-integration-startup.md`. |
| **Registered**       | 2026-10-05 |
| **Orchestrator**     | `yes` |

#### Changelog

> Log entries are stored in [`adjacent-repos-changelog.csv`](adjacent-repos-changelog.csv). Append one row per update: `date,repo_name,action,files_changed,summary`

### agenticStats (agenticstats)

| Field                | Value |
|----------------------|-------|
| **Local path**       | `~/githubrepositories/agenticStats` |
| **Agent infra path** | `~/githubrepositories/agenticStats/.github/agents` |
| **Relationship**     | Optional upstream dependency: the project's shared statistics methods, each with a stated validation status (method catalogue, the `agenticstats` Python package, practice standards, templates). Private repository `git@github.com:jlcatonjr/agenticStats.git`; John Schuler and Kevin Vallier are invited with Write access, and using it is optional. baseAgent installs it only through the opt-in `stats` extra, pinned to `v0.2.0-beta.1` (peeled `7a4dc22c`, a pre-release under its own `@security` clearance; first pinned at `58071879` in #395), kept out of the base install and every CI job; agenticStats is a first-party toolchain-group member since group sequence 3 (#414); S-10 vetting in `references/pin-evidence/2026-11-19-agenticstats-0.2.0b1.md`, constraints in `Projects/AgenticCapital/Statistics/stats-constraints.txt`. A method fix goes upstream as an agenticStats PR, with synthetic data only; no project data or Experiment 1 records go there. agenticStats records baseAgent as a consumer (its PR #3). Access guide: `docs/operator/agenticstats-access.md`; for John and Kevin: `Projects/AgenticCapital/Statistics/AGENTICSTATS.md`. |
| **Registered**       | 2026-11-18 |
| **Orchestrator**     | `yes` |

#### Changelog

> Log entries are stored in [`adjacent-repos-changelog.csv`](adjacent-repos-changelog.csv). Append one row per update: `date,repo_name,action,files_changed,summary`

### infrastructureManagement (infrastructure-management)

| Field                | Value |
|----------------------|-------|
| **Local path**       | `~/githubrepositories/infrastructureManagement` |
| **Agent infra path** | `~/githubrepositories/infrastructureManagement/.github/agents` |
| **Relationship**     | Peer infrastructure and cluster-operations repository (`jlcatonjr/infrastructureManagement`). Coordinates with baseAgent on shared runner-schema and cluster-execution contracts (e.g., `baseagent.agentteams-runner/v1` Phase 1 manifest/report schema and `baseagent/checks/_schema.py` fixture verification for post-v1.3.0 / `1.4.0.dev0`). Cross-repo coordination uses `agentteams`'s neutral Maildir bus (`~/.agentteams/bus/`) via the `agentteams-coord` MCP server; zero direct cross-repo writes (Rule S-2). |
| **Registered**       | 2026-12-07 |
| **Orchestrator**     | `yes` |

#### Changelog

> Log entries are stored in [`adjacent-repos-changelog.csv`](adjacent-repos-changelog.csv). Append one row per update: `date,repo_name,action,files_changed,summary`

---

## Cross-Orchestrator Coordination Log

Coordination requests exchanged with adjacent orchestrators are saved as individual artifacts in `.github/agents/references/cross-orchestrator-requests/`. Summarize completed coordinations here.

Full log: [`adjacent-repos-coordination-log.csv`](adjacent-repos-coordination-log.csv). Append one row per coordination: `date,adjacent_repo,direction,outcome`

*No coordination requests recorded yet.*

---

## Retired Entries

Entries for repositories whose agent infrastructure no longer exists at the registered path, or whose relationship to this project has ended.

*No retired entries.*
