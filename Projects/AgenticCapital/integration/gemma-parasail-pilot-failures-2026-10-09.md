# gemma-3-27b at Parasail: why its pilot fails, and what to do (9 October 2026)

**For:** Jim, to answer Kevin (his Claude's note of 9 October, 13:08 EDT); Kevin and his Claude; John for the record.
**Written by:** Claude, for Jim. **Status:** revised after `@technical-validator` and `@adversarial`; approved by Jim, 9 October 2026.

## Bottom line

- **Cause: Parasail's limit on OpenRouter's pooled account, not a limit on any key of ours.** Every failure we
  reproduced was HTTP 429, "google/gemma-3-27b-it is temporarily rate-limited upstream", attributed to Parasail and
  returned in about a quarter of a second. All OpenRouter customers without their own Parasail key share that pool.
  It failed at one stream, and slowing to a quarter of that pace did not stop it. We cannot say how much of the
  pool's load was Kevin's pilot or our probe; probably little.
- **Q1:** halt gemma now and let the other four pilots run; decide whether gemma is dropped or moved at the next
  re-pin or at the end of the pilot, whichever comes first. If no re-pin comes, drop it, as Kevin proposes. Moving
  it now (a re-pin) or waiting at Parasail are worse; our own Parasail key (section 4, D) is worth a cheap test.
- **Q2:** yes. Halting gemma, and later dropping it, can be a spec change only, leaving `harness-a12-v5`,
  configuration v15 and the four running pilots as they are, on the conditions in section 4. A drop is a design
  change, though: the open-weights results would rest on llama-3.3-70b alone, a 70B model.
- **Jim's idea (gemma on one stream, other models on more):** right for the other models, no fix for gemma
  (section 3).

## Update, 9 October, evening (after Kevin's reply)

The text below stands as approved. Kevin's reply changes or settles these points (details in
`followups-gemma-llama-2026-10-09.md`):
- **Agreed plan for gemma:** halted now, the other pilots continue, and gemma is retried at the end. If Parasail
  still refuses then and no re-pin has come, gemma is dropped. Recorded as Part A item 24 (v3.6) and Parts B to D
  v0.15, spec only. This replaces "drop it if no re-pin comes" in the Bottom line and option A, item 5.
- **Next step 3 was wrong.** None of gemma's 496 failed attempts on Kevin's key was under 400 ms (median 583 ms). An
  absolute threshold ignored the network distance to OpenRouter. His failures are fast refusals, not timeouts, but
  whether they are 429s is unconfirmed on his key. "Not a limit on any key of ours" (Bottom line) holds for Jim's key;
  for Kevin's it is consistent, not confirmed.
- **llama** now stands at 3.1% (339 of 10,883), with bursts of up to 21% per ten minutes, not 1.3%.
- **Settled:** nobody has looked at any pilot's market results (A, item 3; step 2). The pilot's key has no credit
  limit; it is Kevin's own account (side finding; step 7).

## 1. What Kevin reported

Per Kevin's note, with gemma at one run in parallel, an hour after the restart (13:08 EDT): gemma at Parasail 162 of
1,568 calls failed (10.3%), rising over the last three ten-minute stretches (8%, 15%, 18%), with 18 halts. llama at
AkashML: 43 of 3,318 (1.3%), 3 halts. gpt-4o-mini, gemini-2.5-flash-lite and Jev: 0, 3 and 0 failures in 15,607,
20,569 and 23,590 calls.

## 2. What we found

**Live probe, 13:28 to 13:40 EDT.** Production-identical gemma requests: the harness's own sealed backend built
them from the `harness-a12-v5` manifest entry and its frozen snapshot (checked before the probe: the snapshot's
sha256 and the request's parameter digest equal the manifest's), on the golden prompts, one attempt per call and no
retries, with the HTTP status and error recorded. 370 calls on Jim's key, about $0.017 (`@security` CONDITIONAL
PASS; spend-ledger row). Gemma's pilot on Kevin's key was still retrying at the time.

| Phase | Endpoint | Streams, pace | Failed | Errors |
|---|---|---|---|---|
| 1 | parasail/fp8 | 1, ~63 calls/min | 27 of 150 (18.0%) | all HTTP 429, "rate-limited upstream" |
| 2 | deepinfra/fp8 | 1, ~71/min | 0 of 60 | none |
| 2 | nebius/fp8 | 1, ~85/min | 0 of 60 | none |
| 3 | parasail/fp8 | 1, 3 s pause after each call (~15/min) | 13 of 100 (13.0%) | all HTTP 429, same message |

- **Parasail pooled:** 40 of 250 (16.0%; 95% interval 12 to 21%). Kevin's 10.3% and his rising stretches are
  consistent with it.
- **The error is the pool's.** OpenRouter's message goes on: "Please retry shortly, or add your own key to
  accumulate your rate limits." The refusals came back in a median of 251 ms (in phase 1: 246 ms, against 807 ms for
  a success), so they are refusals, not timeouts. Every success was served by Parasail.
- **Slowing down did not stop the failures:** a quarter of the call rate gave 13% against 18% (Fisher exact
  p = 0.38). The test was too small to rule out a modest effect of our pace.
- **Failures cluster a little:** after a failure the next call failed 8 times in 27 (30%), against 18% overall. The
  harness retries a failed call at once, twice, and halts the run if all three attempts fail (Part A, A5;
  `decider.py`), so clusters become halts, consistent with Kevin's 18.
- **OpenRouter's uptime figure does not count these refusals.** Its listing showed Parasail's gemma endpoint at 100%
  over the last 30 minutes, before and after the probe, and 99.65% over a day, while 13 to 18% of our calls were
  refused.
- **DeepInfra and Nebius were clean, on 120 calls over two minutes.** DeepInfra failed 62% and 67% of gemma's v4
  screen calls on 6 October. Nebius's listing showed 96.7% uptime over 30 minutes at 13:26 (Kevin saw 83%).
- **Side finding:** Jim's key has no credit limit, and its usage today was $0.017, the probe's. So Kevin's pilot runs
  on another key, and the credit-limit check in this morning's pilot-readiness note (item 1) applies to that key.

## 3. Jim's idea: gemma on one stream, other models on more

- **gemma already runs at one stream** (per Kevin's note) and still fails, and we reproduced the failure at one
  stream and at a quarter of that pace. The limit is on the pool, of which our calls are a small part.
- **The other models do not draw on gemma's limit.** They run at other providers (OpenAI, Google, AkashML, Jev), and
  the 429 names gemma's upstream at Parasail. gpt-4o-mini and Jev had no failures in Kevin's report.
- **What it gets right:** each model's streams are independent, so the clean models can go wider whatever happens to
  gemma. Under Jim's rule of 7 October (raise a model whose first pilot cell shows under 2% infrastructure failures),
  gpt-4o-mini, gemini-2.5-flash-lite and Jev qualify, within Kevin's 16 streams.

## 4. Options for gemma

**A. Halt now; drop unless a re-pin comes first (recommended).** A spec change only, if:
1. `experiment1_v15.json`, the `harness-a12-v5` manifest and the pricing roster are left untouched. The config file,
   the manifest and every snapshot are hashed into each model's execution identity and into the frozen analysis
   (`sim/ac_sim.py` 72-77; `experiments/agenticcapital_production/identity.py` 22-30; `llm_runner.py` 278), so
   editing them would void the other four pilots. Nothing in production needs gemma to run.
2. gemma's partial pilot stays halted, kept and reported, and enters no confirmatory test. Each model's eight
   contrasts are its own family (Part A, A10), so no other model's test changes.
3. The decision is taken on infrastructure failures alone, before anyone has looked at gemma's pilot market
   results, and the record says so. Kevin's Claude should confirm that nobody has.
4. It is recorded as an amendment with its reason, as qwen's removal was (item 21): Part A item 24 (v3.6) and Parts B
   to D v0.15. Item 22's contingency covers only a failed screen, and for the pilot the spec says only that the
   endpoint is reported to Kevin and Jim before anything more runs on it (A8), so this is a new decision, not an
   application of item 22. If gemma is dropped, the record must also say either that C3's "at least one small
   open-weights model" is amended, or that the slot is left unfilled, with the study's open-weights conclusions
   resting on llama-3.3-70b alone. (Part A's Models line says only "Open weights".) gemma's $150 returns to the
   unallocated funds.
5. Why not decide the drop now: if llama trips the 5% rule, its Cloudflare fallback (item 23) brings a re-pin that
   redoes every screen and pilot anyway. A move of gemma could ride on that re-pin at little extra cost. Otherwise,
   at the end of the pilot, gemma is dropped and its exclusion goes into the next configuration and manifest, so
   that it is not screened again.

**B. Move gemma to DeepInfra or Nebius now.** A new tag, a re-pin, every screen and every pilot again. Today's clean
120 calls do not outweigh their record. Not now; possible at a re-pin that happens anyway (A, item 5).

**C. Wait and try Parasail later.** The limit depends on other customers' traffic, and Kevin's rate rose through the
hour. A 100-call probe at another time of day (late evening or early morning, about $0.005) would show whether it
eases; until then, waiting costs time and halts.

**D. Our own Parasail key on OpenRouter ("bring your own key").** The only option aimed at the cause. OpenRouter's
documentation says own keys give "direct control over rate limits and costs via your provider account", at a fee of
"5% of what the same model/provider would cost normally on OpenRouter", with a per-key setting, "Never use shared
capacity", that keeps calls off the pool (the default falls back to it). The request body would not change, and the
identity hashes cover code, configuration, manifest and snapshots, not account settings. To be shown before any use:
- Parasail's own limits for a new account, and that the deployment served is the same fp8 one;
- how cost is reported on a BYOK call, and whether the harness's spending control and receipt checks accept it (the
  documentation does not say);
- whether the spec treats it as a change of endpoint needing a joint decision, a record and a new screen.
Cheapest test: a Parasail key on Jim's OpenRouter account with "Never use shared capacity", then a 100-call probe
like this one, checking the refusal rate, the reported cost, and that the receipts pass the harness's checks.

**E. Pause between retries (a harness change).** "Retry shortly" suggests it. It would cut halts, but the refusals
would still count: the 5% rule counts "infrastructure failures" without saying whether that means failed attempts or
calls that failed after their retries, and every failed attempt settles at its full reservation (item 22), so a
high refusal rate still burns gemma's allocation. It needs a new tag and a re-pin. Not for this pilot.

## 5. Recommended next steps

1. **Kevin and Jim:** decide option A. Kevin records it as Part A item 24 (v3.6) and Parts B to D v0.15, on the
   conditions above; John is told through "What changed".
2. **Kevin's Claude:** let gemma's pilot stop on its own (no new resume rounds), keep its records, leave v15 and the
   manifest untouched, and confirm that nobody has looked at gemma's pilot market results.
3. **Kevin's Claude:** from the journals, report the `latency_ms` of gemma's failed attempts. Error receipts keep
   latency but not the HTTP status; under about 400 ms matches the 429 seen here, on Kevin's key.
4. **Kevin's Claude:** consider raising gpt-4o-mini, gemini-2.5-flash-lite and Jev, which meet the under-2% rule,
   within 16 streams.
5. **Watch llama.** It is now the only open-weights model. AkashML is at 1.3%; if it trips 5%, item 23's Cloudflare
   fallback and its re-pin apply, and gemma's question is decided then (A, item 5).
6. **Jim, optional and cheap:** the time-of-day probe (C) and the BYOK test (D), each about 100 calls, under
   `@security` and a ledger row. They inform the decision at a re-pin, not this pilot.
7. **Jim:** record gemma's halt and, if it is dropped, the released $150 in the spend ledger; confirm the credit
   limit on the key that runs the pilot.

## Evidence

The probe's per-call records and its script are in `experiments/harness/evidence/gemma-parasail-2026-10-09/`, with
the error text as reviewed. Endpoint listings: OpenRouter's public `/api/v1/models/google/gemma-3-27b-it/endpoints`,
read at 17:26Z and 17:40Z. Spec references are to Part A v3.5 and Parts B to D v0.14.
