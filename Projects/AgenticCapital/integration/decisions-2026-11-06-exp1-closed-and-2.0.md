# Decisions, 6 November 2026: Experiment 1 v1.0 closed; baseAgent 2.0.0

**Decided by:** James Caton, in session on 6 November 2026, chosen from options unless quoted. **Kevin Vallier's
answers:** two emails of 6 November 2026, stated by Jim in session.

**Exposure:** written from plans, PR metadata and configurations. No outcome is quoted.

## Experiment 1

1. **Closed.** Luna is the last model (Kevin). His results PR #314 (`4161ff98`) and his v1.0 PRs #272 (`b9770052`),
   #273 (`cb8ff8d3`) and #257 (`f137334f`) are on `main`. #257 merged on Kevin's word, without Jim's content review
   (Jim). `@security` cleared the three merges (`exp1-kevin-prs-257-272-273`, 15:25Z), before they were made at
   15:27Z.
2. **Done, for the rules that wait on it.** Experiment 1 counts as done for #283's toolchain adoption and `dev/main`'s
   merge-back (the `exp1-done-jim-approved` label). Each still needs its own reviews.
3. **Retrievable.** Jim: "make sure that we can retrieve the experiment 1 setting for duplication. That is a major
   concern for our branch management." `experiment1/REPRODUCING-v1.0.md` maps every configuration to its signed tag,
   commit and wheel, all checked against GitHub on 6 November 2026. The signed anchor tag `exp1-v1.0` goes on this
   record's merge commit, before the alignment merge. The refs it lists are never deleted.

## baseAgent 2.0.0

4. **Merge the alignment branch.** Kevin agreed (email, 6 November 2026), and Jim decided. The branch reaches `main`
   before `dev/main`. Kevin's approving review on the PR's exact head commit is still required.
5. **Version and timing.** Jim's ruling D-4 holds: 2.0.0. Jim then asked for the release "ASAP, today would be best".
   The v1.1.0 finals of agentteams, researchteam and mathAgents aren't out yet, so 2.0.0 takes D-4's fallback: tag it
   on the current pins, and move the toolchain in 2.1.0.
6. **The breaking changes promised for 2.0.** These are facets by default from `LocaleView.neighbours()`, and removing
   the legacy import aliases. Jim first chose both. Then it came out that both edit files inside Experiment 1's
   simulation identity (`baseagent/space.py`, `baseagent/_alias.py`), and would push the tag past today. Jim answered
   "Proceed", with the retrieval condition in decision 3. The orchestrator read that as the recommended option: release
   2.0.0 today, and move both changes to 3.0 by amending STABILITY and the CHANGELOG, which extends the deprecation
   rather than breaking it. **Jim can correct this reading.** If he does, the tag waits for the changes.
7. **Labels in the merge PR.** `__version__` becomes `2.0.0.dev0`, the unreleased 1.1 entries become 2.0's, and
   `docs/release-policy.md` gains its 2.x rule (fallback wording: agentteams 1.0.x and 1.1.x).
8. **Going public: a readiness review, not a decision.** Jim intends to make baseAgent public as soon as possible. A
   readiness review starts now. Jim alone flips the visibility, after the review and a `@security` clearance.
