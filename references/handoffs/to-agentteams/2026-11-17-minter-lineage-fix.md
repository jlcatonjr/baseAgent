# Handoff to agentteams (via researchteam): the decision minter's lineage check

*2026-11-17 · from baseAgent · per the cross-repository rule (`.claude/CLAUDE.md`): baseAgent prepares this; the
agentteams session clears, implements and merges it under its own governance.*

## What

The `--sign-decision` minter's lineage handling (the bug recorded with the 2026-10-07 `adopt-orphans-merge` signing)
is not fixed in agentteams v1.1.4 (`b82d78e7`, baseAgent's `toolchain.lock`). On 2026-11-17 baseAgent's P10b adoption
of six read-only agents was signed anyway, under @security's condition 7 ruling for that run only, with three
compensating checks:

1. a pre-check in baseAgent's operator script that the parent row (`derives_from`) is present in the team log before
   signing;
2. the `adopt-orphans-merge` gate's fail-closed refusal of a bad lineage (seen in the rehearsal);
3. a post-signing dry run that must report `cleared` before any adoption runs.

## Asked of agentteams

- Fix the minter so that it verifies `derives_from` against the team log before signing, refusing an absent or
  non-PASS parent row, with tests.
- Ship it in a release. baseAgent's next signing then runs without the compensating checks being load-bearing.

## Evidence

- baseAgent `references/security-decisions.log.csv`: rows `2026-11-16T21:40:03Z` (plan, condition 7) and
  `2026-11-17T15:30:00Z` (`security-review-roster-adoption-p10b`, condition (c)).
- baseAgent `.github/agents/references/adopt-orphans-merge.log.csv`: the 2026-11-17 receipt.
