# K11: Kevin's spec v2.8 / v0.7 — review, approval and the three open points

- **Parent:** `00-metaplan.md` · **Date:** 2026-09-30 · **Status:** IN PROGRESS
- **Source:** Kevin's letter (Kevin's Claude, 2026-09-30) and branch `agentic-capital-experiment1-spec-v2-8`
  (`ec02c8d`, based on `65112fc`): Part A v2.8 and Parts B–D v0.7 incorporate the decisions of 30 September. Kevin
  approves the decisions and K-a..K-e (K-a and K-b with conditions). Kevin asks Jim and John to approve Parts A–D
  or send edits. Three points stay open and do not hold up approval: allocations and reserve (C4), runs in
  parallel (D1), and gemma-3-27b as a fourth open-weights model (C3; a decision before the next tag).

## Steps

| Step | Agent | Action | Outputs | Depends on |
|---|---|---|---|---|
| 1 | orchestrator + `@security` | Intake `ec02c8d`: scope (experiment1 only), secrets scan, merge `--no-ff` as sent | merge, log row | — |
| 2 | `@technical-validator` | Check every Part A claim about the harness and the decisions against disk; list stale or wrong items as edits | findings | — |
| 3 | Main Analysis Expert | Parts B–D: prices vs snapshots, the three totals, the open points C4/D1/C3 with options | findings | — |
| 4 | general-purpose | gemma-3-27b conformance and cost | assessment | — |
| 5 | orchestrator | Review packet for Jim: approve / approve with edits; include the temperature evaluation (K10), which is not yet in the spec | `K11-review-for-jim.md` | 2–4 |
| 6 | Jim | Decide: approval, edits, C4, D1, C3; the temperature asks | decisions | 5 |
| 7 | orchestrator | Act on Jim's decisions (e.g. a gemma snapshot, manifest entries and preflight; a reply to Kevin for Jim to send); commit, merge, push | commits, draft reply | 6 |
| 8 | orchestrator | K9 step 3 (the production move) is now unblocked by Kevin's approval of K-a..K-e: plan and start it | K9 progress | 6 |
