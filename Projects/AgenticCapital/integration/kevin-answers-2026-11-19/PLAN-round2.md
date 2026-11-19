# Kevin's second reply (19 November 2026): record, clear the reasoning pilot, letter on the state of the model

*v1 · 2026-11-19 · follows `kevin-answers-2026-11-19` (merged as #405, `f8f6ce06`)*

## 1. Inputs

- **Jim's caveat** (email, 06:15): asking for strategic behaviour moves away from the baseline measure.
- **Kevin's reply** (email, 08:25):
  - X21 `choose`, agreed. The baseline stays as the plain ZI-C and ZI-U rule arms, and the two card types in the
    pilot give a small look at the code reading.
  - X22: D26 approval for the plan with the choose cards. That is five `cda.zi` fixtures plus their `choose`
    versions; effort none, low and medium; 50 calls each; caps 64, 4,096 and 4,096; a worst case of about $1.79;
    cap $5.
  - Q1: he adopts the criterion, so X4b is **aligned**.
  - Q2: the neutral variant changes identifiers and prose, as the prototype does.
  - Q3: X16 is two-sided.
  - Q4: X12's intent is met.
  - Q5: X6 is deferred, with a reason: report Luna's score per item type beside the baseline, and set a pass rule
    when models are added.
  - Q6: the reversed twin is confirmed.
  - The ZI-U finding is accepted.
  - He asks which release: 1.1.2 or v1.2.0.
- **Jim (in session):**
  - Kevin approves including both the baseline and the strategic cards.
  - Complete the round, audit it, and write a letter on the state of the model saying that (1) he can continue
    pilots and (2) he can proceed with the next experiment once 1.2.0 is pinned.
  - The release is v1.2.0. No document in the repository says 1.1.2.

## 2. What "complete this round" needs

1. **Records.** `decisions.csv`: X4b, X6, X7, X12, X16, X20, X21 and X22, and Jim's go on X22. The go comes from
   his instruction that Kevin can continue conducting pilots, and is recorded as such. Both emails are kept
   verbatim.
2. **Retire the `hole` seams.** Kevin has read them and nobody chose them. The `code` seams stay as the comparison
   card. Remove the three `hole` seams, their goldens and their test branches; regenerate the seam page, the API
   site and the DAGs; update the spec table.
3. **Registration draft.** Close X4b (aligned) and X16 (two-sided); record X6's deferral and X7's scope. Record the
   code comparison as pilot-only: Kevin names it as a pilot comparison, so it does not become registered cells.
   The letter states this reading, so he can correct it.
4. **X22 cleared to run, so that Kevin can run it.** The live gate needs:
   - an approval file on `origin/main`, byte-identical in the checkout Kevin runs from;
   - an `@security` live-spend row on `origin/main` that names X22 and the plan's sha256, with PASS, or
     CONDITIONAL PASS with its conditions verified.

   So:
   - `@security` verifies the earlier row's two fixes and reviews the live spend;
   - the approval file `Projects/AgenticCapital/experiment2/approvals/X22-reasoning-pilot.json` names Jim's go,
     Kevin's D26, cap $5, the plan's sha256 (the dry run with `--seam cda.zi.choose`, on the merged code) and the
     row;
   - a records PR to `main` adds the approval and the security rows;
   - a sync PR then brings `main` into `dev/main`.
5. **Letter** (`integration/kevin-answers-2026-11-19/letter-to-kevin-2026-11-19-state-of-the-model.md`): the answers
   as recorded; the release is v1.2.0; what exists now; how he runs X22; what is still to build before the
   confirmatory experiment (the P03 production driver, the frozen pins, the battery's paid run at the X18 setting
   chosen after X22); then (1) and (2).
6. **Audit.** `@adversarial` and `@conflict-auditor` review the diff and the letter; `@security` reviews the live
   spend.

## 3. Order (PRs)

- **PR A → `dev/main`:** records, the `hole` retirement, the draft, the plan copy, both emails. Merge with a merge
  commit after green CI on the exact head.
- Then the plan's sha256 is computed on `dev/main`'s head, and `@security` writes its live-spend review.
- **PR B → `main`:** the approval file, the security rows, the letter and the daily summary. Merge after green CI.
- **PR C:** sync `main` → `dev/main`, with the security log merged append-only.

## 4. Not in scope

- Running X22: Kevin runs it.
- The battery's paid runner, which comes after X22 has fixed the X18 setting.
- The P03 driver.
- The release itself.
- Sending email: Gmail is not authorised in this session, so the letter is a file for Jim to send.
- D9: no Experiment 1 LLM-arm results.

## 5. Risks

- **Card drift.** The plan's sha256 binds the card hashes and the backend's digest. If `dev/main` changes those files
  before Kevin runs, the gate refuses the run and a new approval is needed. The letter says so.
- **Security log conflicts.** Rows appended on both `main` and `dev/main` conflict at each sync. They are resolved
  as a union, append-only.
