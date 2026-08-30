<!-- AGENTTEAMS:BEGIN registry_header v=1 -->
# Adjacent Repository Registry — ResearchTeam

This file is the authoritative registry of repositories adjacent to **ResearchTeam** whose agent infrastructure may be affected by — or may affect — activity in this project.

Maintained by `@repo-liaison`. Every cross-repository update must be recorded here.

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

| Date | Action | Files changed | Summary |
|------|--------|---------------|---------|
| 2026-08-27 | Cross-orchestrator request filed | `references/cross-orchestrator-requests/2026-W35-agentteams-goose-os-confinement.md` | baseAgent requested agentteams implement P1-1 (Goose macOS Seatbelt OS-confinement) for baseAgent's Track-3 Layer C confinement |
| 2026-08-29 | P1-1 completion confirmed | (agentteams: PR #154 merged) | agentteams merged `feat/security: P1-1 — macOS Seatbelt OS-confinement for the Goose framework`. `is_sandbox_capable('goose')` returns `True` on macOS. Adversarial + conflict-audit reviews completed. |

---

## Cross-Orchestrator Coordination Log

Coordination requests exchanged with adjacent orchestrators are saved as individual artifacts in `.github/agents/references/cross-orchestrator-requests/`. Summarize completed coordinations here.

| Date | Adjacent repo | Direction | Outcome |
|------|--------------|-----------|---------|

*No coordination requests recorded yet.*

---

## Retired Entries

Entries for repositories whose agent infrastructure no longer exists at the registered path, or whose relationship to this project has ended.

*No retired entries.*
