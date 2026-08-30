# Cross-Orchestrator Coordination Request — Execute P1-1 (Goose OS-Confinement)

- **From (requesting orchestrator):** baseAgent `@orchestrator` (via `@repo-liaison`)
- **To (adjacent orchestrator):** agentteams `@orchestrator` (`~/githubrepositories/agentteams/.github/agents/orchestrator.agent.md`)
- **Date:** 2026-08-27 (ISO week 2026-W35)
- **Direction:** baseAgent → agentteams
- **Protocol:** Repo-Liaison Protocol 3 (Orchestrator-to-Orchestrator Coordination)

## The change that triggered this request
baseAgent is building a POLA-enforcing agent-based-modeling framework whose **modeled agents run LLM + Goose harnesses** and must be OS-confined. Its Track-3 plan (`baseAgent/tmp/by-week/2026-W35/trackb-agent-confinement.plan.md`, Layer C) needs agentteams to emit an OS-enforced confinement boundary for the **goose** framework. Today agentteams emits **none** (`SANDBOX_CAPABLE_FRAMEWORKS = {"claude"}`), which is agentteams' own **open item P1-1** ("Non-Claude host write-enforcement", `references/plans/privilege-open-items.csv`).

## Specific impact on the adjacent project (agentteams)
Closing P1-1 is net-additive to agentteams: it gives `goose` a macOS-enforced boundary (Seatbelt) via Goose's own `GOOSE_SANDBOX`/`sandbox.sb` mechanism, while keeping Linux/Windows honestly fail-closed/advisory. It touches `host_features.py`, a new `frameworks/_goose_sandbox_emit.py`, `frameworks/goose.py`, `cli/artifacts.py`, a `--check-wiring` analog, docs, and tests (including flipping the pre-existing `tests/test_workspace_privilege_scoping.py:673` advisory assertion).

## Proposed resolution (already filed in the agentteams repo, conforming to your Rule 10)
- **Design/handoff:** `agentteams/references/plans/goose-os-confinement.handoff.report.md`
- **Execution plan + steps:** `agentteams/tmp/by-week/2026-W35/goose-os-confinement.plan.md` (+ `.steps.csv`)

Request: route this plan through **agentteams' own** governance — `@security` + `@adversarial` (design review, step 2), the framework-emitter owner (implementation, steps 3–7), `@technical-validator` (tests, step 8), `@conflict-auditor` (step 9) — and close P1-1. Produce the `goose-os-confinement.adversarial.md` and `.conflict-audit.md` siblings per your existing goose-plan convention.

## Constraints baseAgent's orchestrator has already imposed (honor these)
1. **Honest fail-closed:** macOS-only OS enforcement; Linux/Windows stay advisory/fail-closed with outside-in (container/seccomp/Landlock) guidance — never claim a boundary agentteams cannot emit.
2. **`deny network*` by default** in the emitted `sandbox.sb` (Seatbelt file-denies do not cover sockets); the LLM-endpoint exfil residual is documented, not claimed closed.
3. **Ship-an-example, never clobber** the operator's live `config.yaml`; detect the actual Goose build (CLI vs Desktop) and refuse to claim unverifiable enforcement.
4. **Additive + test-covered; do not weaken the Claude path or any existing security.**
5. **Isolation:** implement on a **feature branch** (from `main`), do **not** touch the two pre-existing uncommitted files (`references/adjacent-repos.md`, `references/security-decisions.log.csv`), do **not** push, do **not** merge to `main`. Leave the completed branch for human review/merge.

## Security posture (Repo-Liaison Invariant Core)
The Invariant Core treats every adjacent-repo write as security-clearance-equivalent. baseAgent's own decision-signing is not yet active (its `decision-signing-key` plan is pending), so this coordination does **not** carry a baseAgent-signed clearance. Instead the write is (a) **owned and governed by agentteams' own `@security`** (the correct authority per "respect the adjacent orchestrator"), and (b) **contained**: isolated branch, unmerged, unpushed, reversible, pending human review. The requesting side asserts no authority over agentteams' constitution.

## Blocking dependency (the reason for this request's urgency)
Per the operator's directive, **all agentteams work must complete before baseAgent's own planned Track-3 work proceeds.** baseAgent's `trackb-agent-confinement` Layer C consumes this emission; until P1-1 is complete (or explicitly deferred), baseAgent Track-3 is **BLOCKED**. Requesting completion, then a completion signal back to `@repo-liaison`.

## Requested response
ACCEPT / REJECT / REVISE, plus: branch name, test results, and any deviations from the filed plan. On completion, notify baseAgent `@repo-liaison` so it can update the registry and unblock Track-3.
