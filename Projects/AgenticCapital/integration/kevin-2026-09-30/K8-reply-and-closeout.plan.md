# K8: Reply to Kevin and John, and close-out

- **Parent:** `00-metaplan.md` · **Status:** REVISED v3, current through K6-decisions R20 (v2 followed the
  `@adversarial`, `@conflict-auditor`, `@technical-validator` and `@security` reviews, 2026-09-30). K8a drafted
  and reviewed (`fec381c`, revised `7db14cb`); Jim sends it. The reply memo (§1) is not started
- **Source:** the whole letter; the P6 pattern (`../P6-closeout-and-handback.plan.md`).

## 0. K8a: the early memo

A short memo, `../memo-to-kevin-2026-09-30-early.md`: a **draft for Jim to send**. No agent sends anything. It
does not wait for K5. It:

1. Reports that v11 (which Kevin pushed) is merged as-is into `main`, with Kevin's authorship kept (local merge
   `7a22221`, pushed with the memo, R10).
2. Proposes the production/science seam for K9 (K-a to K-e, from K9 step 2), for Kevin's approval or edit.
3. Lists the provisional decisions so far (K6 §3; §4–§5, R1–R20) for Kevin's approval or edit, including the
   pre-registered science choices, labelled as provisional science decisions that Kevin reviews.
4. Asks for Kevin's exact round-6/7 reproduction inputs (K3 §4).
5. Asks whether the echoed key in Kevin's test was a real key (K3 security conditions).

| Step | Agent | Action | Outputs | Depends on |
|---|---|---|---|---|
| 0a | primary-producer | Draft the K8a memo from K6 §3–§5 and K9 step 2 | memo draft | K6 §4–§5 |
| 0b | `@technical-validator`, `@adversarial` | Check claims against disk; check that provisional decisions are not presented as settled | findings | 0a |
| 0c | orchestrator | Hand the memo to Jim | — | 0b |

K9 step 1 depends on K8a, not on the full K8 reply.

## 1. The reply memo

A new `../memo-to-kevin-and-john-2026-09-30.md`: a **final draft for Jim to review and send**. No agent sends
anything. It covers:

1. **Thanks and acknowledgements:** re-pin done, control identity, the cost labels, the `run_controls.py` fix,
   attribution (L1, L3–L5).
2. **Decisions** from K6, all provisional, for Kevin's approval or edit: item 7 (K6-D1), the
   unreported-provider rule (K6-D2; K2 measured 0 missing reports, so no cap is proposed now, R19), the Jev
   sentence (K6-D6), K6-D3a–D9, and R1–R20 (K6 §4–§5). Kevin's responses to the K8a memo are recorded here.
3. **What `harness-a12-v2` contains:**
   - The four source fixes (K3).
   - The parameter-uniformity mechanisms (K1): the deep freeze; the seal checked before every call;
     `params_digest` and `context_digest`; the manifest of variants with `provider_fixed` values, conformance
     checks and path coverage
     (the battery's default Node path is outside the guarantee); `assert_session`; Python↔Node strict-mode
     parity; the drift check with blocking and advisory fields.
   - The roster snapshots, the conformance table and the preflight strings table (K2).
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
| 5 | work-summarizer | Append to the daily summary for the close-out day (Rule 10) | summary | K1–K6 closed or parked (K9 closes out on its own; K7 is superseded) |
| 6 | `@conflict-auditor` | Final pass over the metaplan, K1–K9, the P0 addendum, both memos and the re-pin manifest (Rule 8) | findings | 5 |
| 7 | orchestrator | Hand the memo to Jim | — | 6 |

## 3. Acceptance

- The memo says "final draft for Jim to review and send" and was sent by no agent.
- Every factual claim in the memo is traced to a file, a commit or an evidence record.
- Decisions Jim has not made appear as open, not as settled.
