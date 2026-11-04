# Decisions, 3 November 2026: Luna's temperature key (baseAgent 0.2.9, configuration v22)

**Decided by:** James Caton, in session on 3 November 2026: "Proceed with Option A as long as this is acceptable for our
pin for Experiment 1." The pin condition was checked and holds (`report-2026-11-03-luna-temperature-key.md`).
Jim confirmed this record in session on 3 November 2026, chosen from options.
**Whether Luna runs under v22 is Kevin Vallier's decision as PI.** He decided to run it, and confirmed that nothing is running
or in flight (stated by Jim in session; Kevin's email of 3 November 2026). **Clearance:** `@security`, scope
`luna-0.2.9-v22-2026-11-03` (`references/security-decisions.log.csv`). Kevin's paid runs need their own row.

**Exposure:** written from code, configuration and the manifest. No results file, journal or call log was read.

## The decisions

1. **The fix.** Luna's manifest profile states `"temperature": null`. The request and digests are unchanged.
2. **The release.** baseAgent 0.2.9, cut from signed tag `v0.2.8`. Jim signs it. Configuration v22 binds it, for
   `gpt-6-luna` only. v16 to v21 and their approvals don't change.
3. **The analysis code.** Luna stays under the registered analysis, `881628d9`, on a new branch
   `exp1/t51-luna-v22-registered-analysis` that is never merged. The earlier branch stays as it is.
4. **The approval.** v22 needs its own `plan/T5-1-APPROVED-v22.json`. Jim's advance approval in the v21 file doesn't carry
   over. No agent writes the file: Kevin writes his own basis, and Jim's entry rests on his own check of the four values.
5. **The v21 cohort.** It is withdrawn by `new-cohort`, kept in `cohort1/`, and disclosed. The v22 screen governs and
   isn't repeated for a preferred result.

## What this supersedes

Only for this fix, and only if Kevin goes ahead:

| Earlier text | Now |
|---|---|
| `decisions-2026-11-03-kevin-autonomy-exp1.md`, decision 1: a change to code, configuration, wheel or roster is outside the campaign, and Luna ends as incomplete | This one fix may proceed as v22. Any other such change still ends Luna as incomplete |
| The same record and `note-to-kevin-2026-11-03-v21-on-your-own.md`: `main` stays still | `main` moves for this fix, by the PRs named below, after Kevin is told and confirms that no work is in flight. Otherwise it stays still |
| `note-to-kevin-2026-11-03-v21-on-your-own.md`, point 4: `--final` under v21 | `--final` runs under v22 |
| `note-to-kevin-2026-11-03-luna-registered-analysis.md`: its cautions | They apply to that branch. `note-to-kevin-2026-11-03-v22-luna.md` governs the v22 branch |
| `@security` scope `exp1-luna-registered-analysis`, condition (1): four values unchanged | Holds for v21. v22 has its own values |

Everything else in those records stands: Kevin decides every stop and all spending, keeps the reports until the end, and
does the close-out.

## Two departures to record

- **The release's base.** `BRANCH_PLAN.md` says a v0.2.x fix is cut from the `v0.2.7` tag. 0.2.9 is cut from `v0.2.8`, because
  0.2.7 doesn't contain Luna.
- **`main` moved outside this list.** PR #299, an analytics change from another session, merged on 4 November 2026 while the
  merge-forward's CI was running. It touches no Experiment 1 path, no manifest or policy pin, and nothing under
  `baseagent/production` or `augment/backends`. The merge-forward was re-merged and its CI re-run. Jim then asked that session
  to hold merges until v22 lands.

## What moves `main`

In this order, after 0.2.9 is signed:
1. the merge-forward of `v0.2.9`, which Jim merges;
2. v22: the configuration, runner and planner lists, setup script, tests and these records;
3. Kevin's approval PR, with only `plan/T5-1-APPROVED-v22.json`, if he goes ahead;
4. Kevin's results PR, at the close-out.

After step 2, the session pushes the branch `exp1/t51-luna-v22-registered-analysis` (`main` plus the registered analysis
files) and tells Kevin it's ready. The branch has no PR.
