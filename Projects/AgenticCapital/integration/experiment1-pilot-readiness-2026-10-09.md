# Experiment 1: pilot readiness, 9 October 2026

**For:** Kevin and his Claude, and Jim; John for the record. **Written by:** Claude, for Jim.
**Why this note:** the spec records the decisions. A few working facts that bear on the pilot live only in Jim's
session plans under `tmp/` (gitignored), so they would otherwise be lost. This note carries them. It adds no gate:
the pilot's gates are the spec's.

## Where things stand

- Part A v3.5 and Parts B to D v0.14 are on `main` (PR #65, `12c90b6`); configuration v15, the harness pin
  `harness-a12-v5` (`281a8de`) and the frozen analysis are unchanged. Since 8 October the pilot goes ahead alongside
  John's review (Part A item 23; B1 item 1).
- What remains, as in Kevin's note of 9 October: his top-up and his go. Jim confirms that the balance covers the
  allocations ($1,000, or $1,200 if the Cloudflare fallback is used; C4) with room for in-flight reservations
  (`reply-to-kevin-2026-10-07-v15-screens.md`, §4).

## Correction, 9 October, evening

The pilot runs on Kevin's own key and account, not Jim's (Kevin's reply of 9 October). So:
- **Where things stand:** the balance is Kevin's to confirm. It holds $1,054.96, shared with his other projects,
  which covers the allocations ($1,000) but not the Cloudflare fallback's $1,200.
- **Item 1:** the pilot's key has no credit limit, so the limit cannot stop it. A shared balance that runs out would
  have the same effect: refused calls counted as infrastructure failures.
- **Items 2 and 3:** Jim's paid runs do not share the pilot's key. They can still share OpenRouter's pools at a
  provider, so while the pilot runs Jim's sessions keep paid traffic off AkashML and Parasail.
- **Item 4:** no ledger row for the pilot; Jim's ledger covers his own account.
Details: `followups-gemma-llama-2026-10-09.md`, T5.

## Working facts not recorded elsewhere

1. **A key credit limit could stop the pilot and look like provider failures.** For the paid battery wave of
   3 October, `@security` required a provider-side credit limit on the OpenRouter key (security log, rows of
   2026-10-02T23:59:00Z and 2026-10-03T02:36:14Z), and Jim attested one of $80 at launch
   (the wave's launch log, gate G6; local and not in git). That wave recorded about $77. If the pilot runs on
   the same key and the limit is still there, its calls would be refused almost at once. The call log does not keep
   HTTP status (Part A item 23), so the refusals would read as infrastructure failures: they could halt runs and
   trip the 5% rule against a provider that is not at fault. A check worth doing before the go: read the key's
   limit, and if one is set, raise it to the key's current usage plus the allocations plus headroom, rather than
   remove it.
2. **Concurrent request streams on Jim's account.** On 2 October Jim's baseAgent sessions agreed to keep at most 20
   paid request streams in flight at once across all of them (`session-allocation.md`, rule 2). A D1 run and a
   battery cell are each one stream of calls made one after another, so they count alike. With all five pilots
   running together, D1 comes to at most 4 x 4 + 2 = 18. This binds Jim's scheduling, not the pilot.
3. **A battery rerun is pending.** Jim approved the battery's R1-min zi rerun on 7 October (120 cells, a $50 hard
   cap, 14 to 16 streams; the ledger, the wave file and the plan differ), and it has not run. Run alongside the
   pilot on the same account it would exceed 20, so Jim schedules it before or after the pilot, or withdraws it.
4. **Jim's spend ledger is local.** The cross-session ledger (`tmp/by-week/2026-W40/shared-spend-ledger.md`), where
   every paid run of Jim's sessions is announced before it starts, is not in git. Jim records the pilot there too
   (announced, running, done with the actual cost), so that his other sessions see it.
5. **No separate burst rule.** On 7 October a rule to halt a model on a burst of failures was considered and not
   added: Part A's infrastructure rule (A5) already halts a run when a call fails three times, and the 5% rule
   applies over each model's pilot.

## Already recorded elsewhere

- The fallback's cost (B-D C4) and what a re-pin voids (Part A item 23).
- Reconciling gemini's flagged receipts (`reconcile_r28.py`) comes before results are reported, not before the
  pilot: `harness-a12-v4-repin.md`, condition c2.
- The five known test failures on the merged tree (3 sklearn, 2 branch-relative analysis-identity):
  `workSummaries/daily/2026-10-07.md`.
