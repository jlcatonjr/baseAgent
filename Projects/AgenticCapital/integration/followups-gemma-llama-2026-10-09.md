# Experiment 1 pilot: follow-ups to Kevin's reply of 9 October (gemma, llama, the fallback)

**For:** Jim, as the reference for his letter to Kevin; Kevin and his Claude; John for the record.
**Written by:** Claude, for Jim, 9 October 2026 (evening). **Answers:** Kevin's Claude's reply to
`gemma-parasail-pilot-failures-2026-10-09.md`.

## Summary

| # | Task from Kevin's reply | Outcome |
|---|---|---|
| T1 | Our latency test for his key ("under about 400 ms") | **It failed.** His failures are fast refusals, not timeouts, but whether they are 429s stays unconfirmed on his key. The earlier report is corrected. |
| T2 | llama at AkashML "needs watching" | No probe of AkashML while llama runs. The arithmetic: the pilot passes 5% at the end only if the rest fails above about 5.3%; the near-term risk is one long burst. |
| T3 | Readiness of item 23's Cloudflare fallback | The HTTP-status change Jim promised is built and tested on a branch, not tagged. Cloudflare answered 60 of 60 calls. Funds: the fallback needs more than the shared balance. |
| T4 | "We try gemma again at the end" | A retry test proposed now, before any data, for item 24. |
| T5 | The pilot runs on Kevin's own account | The pilot-readiness note is corrected. |
| T6 | What the 5% rule counts | A definition proposed for item 24, before llama nears 5%. |

Kevin's own tasks, not taken up here: writing item 24 (v3.6) and Parts B to D v0.15; the C3 wording when the drop is
decided; watching the balance. We will review item 24 when it comes.

Spend tonight: about $0.010 (60 calls to Cloudflare, on Jim's key; `@security` PASS; spend-ledger row).

## T1. The latency test failed; what Kevin's data do show

- **The prediction failed.** We said failures under about 400 ms on Kevin's key would match the 429s we saw. His
  496 failed attempts have a median of 583 ms (10th percentile 533, 90th 833), none under 400 ms. An absolute
  threshold was the wrong test: it ignored the network distance between his machine and OpenRouter.
- **A fixed offset explains both of his medians.** His failures are 332 ms slower than ours (583 against 251, all
  our phases) and his successes 279 ms slower (1,086 against 807, our phase 1). On both machines a failure returns
  well before a success would. So his failures are fast refusals, not the harness's 60-second timeout.
- **What latency cannot show:** a 429 from a fast 5xx. The status is not in his call log, so the cause on his key is
  consistent with the pooled limit we saw on Jim's key but unconfirmed. Nothing waits on it. If the fallback's tag
  (T3) is in use when gemma is retried, its receipts will record the status.
- **The report is corrected** in a dated section (`gemma-parasail-pilot-failures-2026-10-09.md`, "Update, 9 October,
  evening"): the latency step, the agreed plan for gemma, llama's figures, and "not a limit on any key of ours",
  which holds for Jim's key only.

## T2. llama at AkashML

- **No probe of AkashML now.** Our calls would share OpenRouter's pool at AkashML with Kevin's running llama pilot,
  the only open-weights pilot left, and could add to the failures being measured. A few minutes of probing could not
  measure bursts that range from 0 to 21% per ten minutes anyway. If wanted, a probe can run after llama's pilot ends.
- **What it takes to pass 5% at the end,** counting failed attempts over all attempts (T6). Kevin's figures: 339 failed
  of 10,883, so 10,544 successful calls of the pilot's 78,799 (Part C, C1), leaving 68,255. (C1's 78,799 already
  includes a 5% allowance for retries; read as successes only, the pilot needs about 75,047 and the threshold below
  is about 5.6%. The 5.3% here is the more cautious figure.) If the remaining attempts
  fail at a rate r, the pilot ends above 5% only when 339 + f > 0.05 × (79,138 + f), with f = 68,255 × r / (1 − r):
  that is r above about 5.3%. Today's 3.1% average is below it.
- **The near-term risk is a long burst while the total is small.** At the pace of Kevin's first hour (about 3,300
  attempts an hour at one run in parallel), one hour at 21% would add about 700 failures: (339 + 700) of
  (10,883 + 3,300) is 7.3%, and Kevin's check at the next halt would stop llama. The same hour late in the pilot would
  not. OpenRouter's listing tonight showed AkashML at 100% over both 30 minutes and a day, so it gives no warning.
- **A small record gap:** llama runs at one run in parallel, where D1 and item 23 set 2. Item 23 asks for any change
  to be recorded with its reason.

## T3. The fallback, ready if llama trips

**(a) The HTTP status in the call log: built, tested, not tagged.** Item 23: "Jim would add the HTTP status of a
failed call to the call log in the same tag." It is on branch `feat/http-status-in-call-log` (draft PR #70, not
merged, not tagged), so a trip need not wait for it:
- `augment/backends/openrouter.py`: `BackendError` carries `http_status` on every API error.
- `augment/manager.py`: `AskError` gains an optional, host-side `status`, which `backend-unavailable` carries. It is
  not part of the WIT variant, so the other ports are unaffected.
- `experiments/agenticcapital_production/decider.py` and `calllog.py`: one helper, `decider.error_record`, builds the
  error receipt for both, adding `http_status` (an int in 100 to 599) when one is known. Receipts without one keep their old form, and the journal checks compare whole receipts, so resumption is
  unaffected.
- Tests: `tests/test_http_status_receipts.py`, 17 passing; `@code-hygiene`'s conditions (one shared helper, the
  status kept through the backend's re-wrap, a range check, the docstring and `augment/README.md`) are met. The rest
  of the harness suite passes (2,326), except 70
  manifest and preflight tests. Those fail on `context_digest` alone: the backend module's sha256 is part of every
  model's context digest by design, so the digests must be recomputed when the tag is cut. The four files concerned
  pass 365 of 365 on `main`. The simulation's own tests (`test_pipeline.py`) run only against the declared pin, so they
  are part of Kevin's re-pin.
- At the tag: fresh snapshots, llama's manifest entry moved to `cloudflare/fp8` with `min_p` 0, digests recomputed,
  the policy pin, `@security`, then Kevin's re-pin, screens and redone pilots, as item 23 says.
- Not included: a pause between retries (the earlier report's option E). It changes how failures arise and are
  counted, so it is a separate decision for Kevin and Jim, not part of this tag by default.

**(b) Cloudflare tonight (informational, not a screen).** llama with the fallback's settings (the manifest's llama
profile plus `min_p` 0, which Cloudflare accepts; not a manifest entry yet), at `cloudflare/fp8`, one call at a time,
one attempt each: 0 of 60 failed, every reply served by Cloudflare, median 690 ms, from 16:57 to 16:58 EDT. Prices in the listing equal the frozen snapshot's ($0.293 and $2.253 per million). Stated before
it ran: a bad result would have changed nothing agreed. It is one minute of calls; the fallback's screens remain its
test.

**(c) Funds.** If the fallback triggers, the five allocations become $1,200 (C4), and every pilot is redone on top of
what the pilots have already spent. The account holds $1,054.96, shared with Kevin's other projects. So the fallback
would need a top-up first. A balance that runs out mid-run would show as failed calls, which the 5% rule would count
against the provider (the readiness note's item 1, in another form). Kevin's spend to date would settle the figure.

## T4. gemma's retry at the end: a test fixed now

Proposed for item 24, to be recorded before any further gemma call on Parasail:
- **When:** only if no re-pin has come (at a re-pin, the screens are gemma's test). After the last of the other
  pilots completes, in two windows fixed in advance, for example 10:00 and 22:00 EDT the next day.
- **What:** gemma's own pilot resumes at Parasail at one run in parallel, under the pinned harness, for 500 attempts
  in each window. No other tool, and no other time of day.
- **Pass:** failed attempts at most 5% of the 1,000 pooled (at most 50). Then gemma's pilot continues under the 5%
  rule as before. **Fail:** gemma is dropped, as agreed.
- **Why fixed now:** choosing the test, the time or the measure after seeing Parasail's numbers would be a forking
  path. For the same reason we ran no Parasail probe tonight.

## T5. The pilot runs on Kevin's account: the readiness note corrected

The pilot-readiness note of this morning assumed the pilot might run on Jim's account. It runs on Kevin's own key and
account. Its corrections (in a dated section of the note):
- **Item 1, the credit limit:** settled for the pilot's key, which has none. The risk returns as the shared balance
  (T3 c).
- **The balance:** the note said Jim would confirm that the balance covers the allocations. The balance is Kevin's;
  $1,054.96 covers $1,000 but not the fallback's $1,200.
- **Items 2 and 3, the cap of 20 and the zi rerun:** Jim's paid runs no longer share the pilot's key, but they can
  share OpenRouter's pools at a provider. While the pilot runs, Jim's sessions keep paid traffic off AkashML and
  Parasail (tonight's probe went to Cloudflare).
- **Item 4, the ledger:** no row for the pilot; Jim's ledger records only his own account.

## T6. What the 5% rule counts

The rule says "more than 5% infrastructure failures" without saying of what. Proposed for item 24, to be recorded
before llama nears the line:
- **Measure:** failed attempts over all attempts in a model's pilot. Every attempt is a settled receipt, and it is
  what Kevin already reports (496 of 5,240; 339 of 10,883).
- **Checks:** at every halt, as Kevin's Claude does now, and at the end of each model's pilot. Checking only at
  halts could miss failures that retries absorb.

## For the letter to Kevin

1. Our latency test was wrong; his data show fast refusals; the status stays unconfirmed on his key; nothing waits on it.
2. Please record in item 24: the retry test (T4), the 5% rule's measure and checks (T6), and the reason llama runs at
   one in parallel.
3. llama: the rest of its pilot passes unless it fails above about 5.3%; the risk is one long burst soon.
4. The fallback is ready on Jim's side: the HTTP-status change is built, not tagged; Cloudflare answered 60 of 60.
5. Funds: the fallback would need a top-up above $1,054.96, and his spend to date would settle how much.

## Evidence

- Cloudflare probe: `experiments/harness/evidence/llama-cloudflare-2026-10-09/` (per-call records, the probe script,
  the endpoint listing after the probe).
- gemma probe (earlier today): `experiments/harness/evidence/gemma-parasail-2026-10-09/`.
- Code: branch `feat/http-status-in-call-log`, draft PR #70.
- Spec references: Part A v3.5 (items 22 and 23, A5, A8), Parts B to D v0.14 (C1, C4, D1).
