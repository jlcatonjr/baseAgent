# Plan: Lean version governance (report and agent reference)

**Date:** 2026-10-05 · **Requested by:** Jim · **Branch:** `docs/lean-version-governance`

## Request

1. A report on how the agentic infrastructure supports both Lean v4.34.1 (mathAgents' own pin) and v4.32.1
   (baseAgent's `Projects/AgenticCapital` instance).
2. Agent documentation: best practices that keep the Lean governance agents referring to the correct version.
3. Audit and revise both.
4. Commit, push and merge the documentation and this plan to GitHub.
5. **Added mid-session:** a reusable plan for bringing each further Lean version update under the governance
   agents and documentation (`docs/lean-version-update-integration.plan.md`).

## Outputs

| Output | Path |
|---|---|
| Report | `docs/lean-toolchain-dual-version.report.md` |
| Agent reference (best practices) | `.github/agents/references/lean-version-governance.reference.md` |
| Pointer, Claude rules | `.claude/CLAUDE.md`, "mathAgents proof pipeline" section (user-editable) |
| Pointer, `@lean-informalization` | the Project-Specific Notes of `.claude/agents/lean-informalization.md` and `.github/agents/lean-informalization.agent.md` (bespoke, user-editable) |
| Reusable update plan | `docs/lean-version-update-integration.plan.md` |
| Session plan, tracked copy | `docs/lean-version-governance.plan.md` (`tmp/` is gitignored, and committed plans live in `docs/`) |
| Upstream request | `references/handoffs/to-mathagents/2026-10-05-integration-followups.md`, a new H6 |
| Security record | `references/security-decisions.log.csv`, a row for the commit, push and merge |

## Constraints

- **The nine mathAgents-rendered agent files aren't edited.** `mathagents sync` and `doctor` treat any edit as a
  local change, and `doctor` runs in CI. The wrong version note in `@lean-prover` is filed upstream (H6).
- **Vendored instance files aren't edited** (`docs/charter/03-decisions.md`, `docs/kernel-gate.md`).
- **No Lean, lakefile, manifest or `pyproject.toml` change.** The toolchain decision is Kevin's (D9), and H5 records
  that the bump wasn't applied.
- **Every factual claim is checked against disk.** This means the pinned mathAgents commit `ec704b5` (read with
  `git show`, since the package isn't installed on this machine), the instance files, and the latest G-KERNEL
  report.
- `.github/agents/references/` is shared agent reference data. The new file isn't in agentteams'
  `build-log.json` `files_written`, so syncs leave it alone (like `adjacent-repos.md`).

## Review cadence

Rule 9 asks for an `@adversarial` and `@conflict-auditor` pass after each step. Steps 1 to 5 are drafting with
no outward effect, so they're reviewed together at step 6, in parallel with `@technical-validator` and
`@quality-auditor`. `@security` clears the outward steps (10 and 11) before they run. `@conflict-auditor` closes
the session (step 9), before the commit.

## Merge strategy

Feature branch, push, pull request, then a merge commit through `gh pr merge --merge`, with no force and no
history rewrite.

## Steps

Canonical copy: `tmp/by-week/2026-W41/lean-version-governance.steps.csv` (gitignored). This snapshot was taken at the final commit; the merge of PR #16 completes step 11.

```csv
step,agent,action,inputs,outputs,status,notes,depends_on
1,orchestrator,Write plan and steps CSV; create branch docs/lean-version-governance off main,user request,plan.md; steps.csv; branch,done,branch docs/lean-version-governance created off main 8bc8d17,
2,primary-producer,Draft the report on dual-version support (v4.34.1 harness / v4.32.1 instance),mathAgents ec704b5; instance lean/; reports/kernel/latest.json; docs/mathagents-integration-startup.md,docs/lean-toolchain-dual-version.report.md,done,,1
3,primary-producer,Draft the agent best-practice reference for Lean version governance,step 2 findings,.github/agents/references/lean-version-governance.reference.md,done,,2
4,primary-producer,Add pointers: .claude/CLAUDE.md mathAgents section; @lean-informalization Project-Specific Notes (both surfaces),step 3,3 edited files,done,user-editable regions only,3
5,primary-producer,File H6 upstream request (lean-prover version note; ship toolchain_bump; render version from instance),step 2 findings,followups handoff H6,done,local file only; not sent,2
5b,primary-producer,"New request (2026-10-05): reusable plan for integrating each further Lean version update into the governance agents and docs; version register in the reference",report §4-§6; upgrade guide §3; reference,docs/lean-version-update-integration.plan.md; register section in reference,done,added mid-session by Jim; audited with step 6 follow-up,3
6,technical-validator; adversarial; conflict-auditor; quality-auditor,Audit report + reference + pointers (facts vs disk; presuppositions; consistency; prose),steps 2-5,findings,done,"4 audits: technical-validator 0 ERROR 6 IMPRECISE; adversarial 3 HIGH 3 MED 2 LOW (ELAN_TOOLCHAIN override confirmed by test); conflict-auditor 0 blocking, 6 + 4 pre-existing; quality-auditor 15 edits",2;3;4;5
7,primary-producer,Revise per audit findings; re-check fixed claims,step 6 findings,revised files,done,all findings applied; pre-existing startup-guide + handoff stale lines fixed; re-audit of revision + new plan = step 7b,6
7b,technical-validator; adversarial,Re-audit revised docs and the new integration plan,revised files + docs/lean-version-update-integration.plan.md,findings,done,"round 2: validator 1 ERROR (statement_drift --lean-dir) + 4 IMPRECISE; adversarial 3 HIGH (gates after merge; no G-FID gate; Kevin gate) + 5 MED + 2 LOW; all applied",7
8,work-summarizer,Append this session to workSummaries/daily/2026-10-05.md,plan + steps,daily summary,done,written before the commit so it merges with the rest,7
9,conflict-auditor,Close-out consistency check over every changed file,all changed files,verdict,done,"CLEAR; 5 non-blocking items fixed (plan copy step refs; plan 4.5 table vs CSV; kind-C close-out before merge; handoff H4 Goose + pin line) + CLAUDE.md wording",8
10,security,Clear commit + push + PR merge; log verdict,diff,security-decisions.log.csv row,done,"CONDITIONAL PASS x2 (d141ef2; reconcile delta), conditions verified, logged",9
11,git-operations,Commit; push branch; open PR; merge (merge commit); sync local main,step 10 clearance,PR merged,done,"d141ef2 pushed; PR #16; merged with --merge after step 12",10
12,orchestrator; conflict-auditor; security,"origin/main moved to 4df2942 (d89eae2: orchestrator-mediated routing; Lean docs follow the pin via lean_docs). Merged main into the branch (no rebase); reconciled CLAUDE.md (one Lean block), reference (routing; lean_docs in R4), plan (dispatch; Phase 1 lean_docs/D38 check), report (§3 next upstream step); re-audit + re-clearance",4df2942; d141ef2,merge commit + reconcile commit,done,found after PR #16 opened,11
```
