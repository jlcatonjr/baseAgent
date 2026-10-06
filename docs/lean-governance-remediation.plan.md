# Plan: remediate the three open items from Lean version governance (PR #16)

**Date:** 2026-10-05 · **Requested by:** Jim · **Branch:** `docs/lean-governance-remediation`

## Items

1. **Copilot agents can't see the Lean version rules.** Add a rule to the user-editable Constitutional Rules
   section of `.github/copilot-instructions.md`, outside every AGENTTEAMS fence. It points to
   `.github/agents/references/lean-version-governance.reference.md` and states the core rules: read the pin, the
   two version fields must match, stamp the pin, never change the toolchain, and `@orchestrator` mediates
   dispatch. The report's W3 row, recommendation 3, and the reference's "Reach" status are updated to match.
2. **`mathagents` isn't installed on the Mac.** Install baseAgent with the `proofs` extra into the repository's
   `.venv` (Python 3.12.7, gitignored), following startup guide §3. The researchteam venv isn't touched: it holds
   the researchteam/agentteams toolchain, not baseAgent. Verify with `mathagents status`, `mathagents doctor`
   and `which mathagents`. The report's §6 item 5 and the daily open items are updated.
3. **The feature branch `docs/lean-version-governance` is still on GitHub.** Delete it under branch-lifecycle
   rule 6 (Merged: its tip `4536384` is the second parent of `66f3d95` on `main`). Follow the §3 guards: delete
   the local ref with `git branch -d`, then the remote with `--force-with-lease`. Log an attempt row and an
   outcome row in `references/branch-deletions.log.csv` through agentteams' `append_ledger`, which keeps the hash
   chain. `@security` clears the deletion first (C-5). This remediation's own branch is deleted the same way after
   its merge.

## Order

Plan, Copilot rule, install (in parallel with the edit), audit, `@security` (commit, push, merge and both branch
deletions), commit and PR, merge, then branch deletions and the daily summary. The summary and deletion log are
committed on the remediation branch before the merge, except the outcome rows for the deletions that happen
after it. Those go in a follow-up commit to `main`, which the same clearance covers.

## Added mid-task

4. **A handoff to mathAgents.** It asks mathAgents to integrate the Lean-version features baseAgent built by hand,
   and is delivered into the mathAgents repository (steps 10 and 11). **Step 11 was HALTed by `@security`** (S-2:
   no agent writes to another repository), so Jim delivers it from his own terminal.

## Steps

Canonical copy: `tmp/by-week/2026-W41/lean-governance-remediation.steps.csv` (gitignored). This snapshot was taken at commit time. Steps 6 to 8 finish after the commit.

```csv
step,agent,action,inputs,outputs,status,notes,depends_on
1,orchestrator,Write plan + steps; create branch docs/lean-governance-remediation off main 66f3d95,request,plan; branch,done,,
2,primary-producer,Add Lean-version rule to copilot-instructions Constitutional Rules (user-editable); update report W3/rec 3/§6.5 and reference Reach,reference; CLAUDE.md block,edited docs,done,outside AGENTTEAMS fences,1
3,orchestrator,Install baseAgent[proofs] into repo .venv; verify mathagents status/doctor/which,pyproject.toml,installed env,done,operator-equivalent install; no repo files change,1
4,conflict-auditor; technical-validator,Audit the Copilot rule + doc updates against CLAUDE.md and disk,steps 2-3,findings,done,"2 HIGH 1 MED 3 LOW, all applied (addendum no longer claims deletion; rule 11 added to R10/W4 lists; handoffs prose-only caveat; P1-P3, R5, X.Y.0, on/off + DD-30)",2;3
5,security,Clear commit + push + PR merge + deletion of merged branches docs/lean-version-governance and docs/lean-governance-remediation,diff; branch audit,log row,done,C-5,4
6,git-operations,Commit; push; PR; merge --merge; ff main,clearance,merged PR,pending,no force,5
7,git-operations,Delete docs/lean-version-governance (local -d; remote --force-with-lease=4536384) with ledger rows,clearance,ledger rows,pending,rule 6 Merged,5
8,git-operations,Delete docs/lean-governance-remediation after merge (same guards) + commit ledger outcome to main,clearance; step 6,ledger rows; commit,pending,,6;7
9,work-summarizer,Daily summary update,all,summary,done,committed with step 6 (open items) and step 8 (outcome),2;3
10,repo-liaison,"New request: write a handoff for mathAgents to absorb the hand-built Lean-version features (reference rules, per-version plan gating, instruction-file blocks, version-text scan, lean_version check, P4 check, pin stamp, register, lean-informalization bullet)",reference; plans; rule 11; H6,baseAgent references/handoffs/to-mathagents/ handoff,done,added mid-task by Jim,8
11,security; git-operations,Deliver the handoff into mathAgents (its handoff inbox) on a branch + PR there; cross-repo action cleared first (C-5),step 10,mathAgents branch + PR,blocked,"HALT (S-2): agent cross-repo write; operator delivers",
```
