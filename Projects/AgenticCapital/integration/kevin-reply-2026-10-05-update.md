# Kevin's answers to the update letter of 4 October, 5 October 2026

**Source:** Kevin Vallier, after the Monday meeting of 5 October with Jim and John. Written by Kevin's Claude at
Kevin's request and reviewed by Kevin before it was pushed. It answers the four requests at the end of
`message-to-kevin-2026-10-04-update.md` (as of `da4d57a`) and the approval asked for in commit `59147bb`.

## Answers

1. **§1, AC-G1b:** no objection. Kevin agreed to option (b) by email on 4 October (11:14 PM EDT), so there's no need
   to wait for Thursday: please tag `harness-a12-v3` when your remaining work allows. Spec v3.2 will record the
   absent-sampler rule, gemini's two recorded deviations (`top_k` = 64 and the undocumented penalties), the
   retirement of R18, and that this rule replaces R11 of 30 September.
2. **§2, the Lean version:** (b), stay on v4.32.1 for now. Keep the lakefile change: commit `59147bb` is approved.
3. **§3, the proof checks:** keep them on. No access is needed: Kevin's GitHub account (`selfreferencing`) already
   has access to mathAgents. Full pipeline: none of the existing theorems for now; use it for new results when we
   add them. The CI gate workflow: fine to enable as an advisory check that doesn't block merging.
4. **Branches:** please delete the 11 merged `agentic-capital-*` branches.

## Also agreed at the meeting

- John approves the Experiment 1 spec today, then starts writing up the method paper.
- Jim monitors the results of our simulation runs and the OpenRouter account.
- The simulation doesn't start today: Jim first finishes the rest of his pre-simulation work.
