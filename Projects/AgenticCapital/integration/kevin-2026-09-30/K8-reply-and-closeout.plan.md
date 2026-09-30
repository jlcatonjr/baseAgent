# K8: Reply to Kevin and John, and close-out

- **Parent:** `00-metaplan.md` · **Status:** REVISED v2 (after `@adversarial`, `@conflict-auditor`, `@technical-validator` and `@security` reviews, 2026-09-30)
- **Source:** the whole letter; the P6 pattern (`../P6-closeout-and-handback.plan.md`).

## 1. The reply memo

A new `../memo-to-kevin-and-john-2026-09-30.md`: a **final draft for Jim to review and send**. No agent sends
anything. It covers:

1. **Thanks and acknowledgements:** re-pin done, control identity, the cost labels, the `run_controls.py` fix,
   attribution (L1, L3–L5).
2. **Decisions** from K6: item 7 (K6-D1), the unreported-provider rule (K6-D2, with any condition decided
   after K2's missing-report measurement), the Jev sentence (K6-D6). The pre-tag answers (D3a, D4, D7, D8, D9)
   were already obtained through the K6 query and are confirmed here.
3. **What `harness-a12-v2` contains:**
   - The four source fixes (K3).
   - The parameter-uniformity mechanisms (K1): the deep freeze; the seal checked before every call;
     `params_digest` and `context_digest`; the manifest of variants with declared deviations and path coverage
     (the battery's default Node path is outside the guarantee); `assert_session`; Python↔Node strict-mode
     parity; the drift check with blocking and advisory fields.
   - The four snapshots and the strings table (K2).
   - The pin and the sha256 manifest (K5).
4. **Offers, not requirements:**
   - bind plans and journals to `params_digest`, and call `assert_session` in the coordinator and every worker
     (Kevin's round-7 "plan made before a model change" finding);
   - call `check_receipt()` instead of the boundary copy;
   - rely on `usage_invalid` and `endpoint_tariff()` instead of reading the raw response;
   - run the drift check before each screen.
5. **Changes Kevin must accept** (from the K5 manifest): the behaviour on invalid input only (K6-D9).

## 2. Steps

| Step | Agent | Action | Outputs | Depends on |
|---|---|---|---|---|
| 1 | primary-producer | Draft the memo from the K6 decisions and the K5 manifest | memo draft | K5, K6 |
| 2 | `@technical-validator` | Check every claim in the memo against disk: tag, hashes, tests, evidence, strings | findings | 1 |
| 3 | `@adversarial` | Check that offers stay offers and nothing presumes Kevin's agreement | findings | 1 |
| 4 | orchestrator | Update `Projects/AgenticCapital/STATUS.md` to point at this folder | status | 1 |
| 5 | work-summarizer | Append to the daily summary for the close-out day (Rule 10) | summary | K1–K6 closed or parked (K7 closes out on its own) |
| 6 | `@conflict-auditor` | Final pass over the metaplan, K1–K8, the P0 addendum, the memo and the re-pin manifest (Rule 8) | findings | 5 |
| 7 | orchestrator | Hand the memo to Jim | — | 6 |

## 3. Acceptance

- The memo says "final draft for Jim to review and send" and was sent by no agent.
- Every factual claim in the memo is traced to a file, a commit or an evidence record.
- Decisions Jim has not made appear as open, not as settled.
