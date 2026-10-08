**From:** Jim, 7 October 2026. **Answers:** Kevin's email of 6 October (the switch to `harness-a12-v5`, the screens,
the 5% report for AkashML, and what is needed before the pilot).

Hi Kevin,

Thanks, and sorry for the slow reply; your email slipped past me yesterday. Congratulations on clean screens at v5.

**In brief:**
- **v15 is merged** (PR #54).
- **AkashML: agreed.** llama stays at AkashML with fewer runs in parallel, and the 5% rule applies again in the pilot.
  If it trips there, I propose Cloudflare fp8 as the pre-agreed fallback (§2). That needs your agreement.
- **Runs in parallel (D1):** 4 per model, 2 for llama, to start (§3).
- **Before the pilot:** six items, two of them already done (§4).

## 1. v15

v15 is merged into main by PR #54 (`1078bf3`), as you pushed it: `6e6640e` and `dc9761e`.
- The screen records are counts only.
- The 412 harness tests pass (400, plus the 12 of `test_reconcile_r28.py`).
- The two analysis-identity tests pass on main after the merge. They can't pass on a re-pin branch, because their
  merge-base lacks `experiment1_v15.json`.
- Thanks for moving the three `experiment1_v14.json` literals in `tests/test_manifest_preflight.py`. That was the
  follow-up on our side.

I checked the screen counts against `results/screens_20261006_v5/summary.json`, and they match your email.

## 2. AkashML and the 5% rule

**Agreed: llama stays at AkashML.**
- It runs with fewer runs in parallel (§3).
- The 5% rule applies again over its pilot.
- The bursts were brief, both screens finished with 0 unusable replies, and another move now would cost a tag and a
  round of screens.

Three facts to keep in view:
- **The screens run one call at a time.** So AkashML's 18 failures came at concurrency 1. They look like
  provider-side rejections, not a reaction to our rate.
  - Fewer runs in parallel limits our exposure in the pilot, but it may not prevent another burst.
  - A call that fails three times still halts its run (A8), so a burst stops a run rather than draining its
    allocation unseen.
- **We can't tell a 429 from a 5xx.** The harness records every such failure as `backend-unavailable` and drops the
  HTTP status. If we re-pin for any reason, I'd add status codes to the call log in the same tag. That change isn't
  worth a tag on its own.
- **A fallback re-pin re-screens every roster model** (Part A item 21). It would also redo any pilot already run under
  v5, since each model's execution identity covers the harness manifest.

**Proposed fallback, if AkashML trips the 5% rule in llama's pilot: Cloudflare fp8.** I asked whether we had an option
that sets every parameter value, rather than recording some as provider-fixed.
- **Every model is already fully documented.** Each of the eight standard parameters is either sent or covered by a
  documented provider-fixed row; `check_manifest` refuses anything else.
- **Two fp8 endpoints for llama accept all eight parameters,** so every value would be sent:
  - DeepInfra turbo, which we left;
  - Cloudflare fp8, which I propose.
- **Cloudflare is a third provider,** so both open-weights models wouldn't sit at Parasail.
- **Its prices are $0.293 input and $2.253 output per million tokens.**
  - At twice ZI-C's spread, llama's campaign would cost about $309 (950.6 million input tokens, plus 1,706,684 calls ×
    8 output tokens, from C1 and C2).
  - C4's rule (× 1.5, rounded up to $50) makes llama's allocation **$500**, up from $300.
  - The extra $200 would come from the unallocated $5,666.
- **Uptime:** OpenRouter showed this endpoint degraded on 6 October and at 99.1% uptime on 7 October. As we've seen,
  that figure is no guide; its screens would be the test.

If you agree, the fallback goes into the spec before the pilot. I'd suggest v3.5, so that John reviews one version.

## 3. Runs in parallel (D1)

My setting, to start:
- **gpt-4o-mini, gemini-2.5-flash-lite, gemma-3-27b and Jev:** 4 runs in parallel.
- **llama-3.3-70b:** 2 runs in parallel.

A model goes higher only if the first cell of its pilot shows under 2% infrastructure failures. Please freeze these
values in each model's execution configuration (B1 item 5) before the pilot, and record any later change with its
reason.

At about 1 second per call, a pilot of 78,799 calls takes about 5½ hours at 4 runs and 11 hours at 2. The pilot
measures the real figure.

## 4. What we need before the official pilot

Done:
1. **v15 merged** (§1).
2. **The 5% report for AkashML settled** (§2), apart from your answer on the fallback.

Still to do:

3. **D1 frozen** in each model's execution configuration (§3).
4. **John's approval** of the version in force: v3.4 and v0.13, or v3.5 if the fallback is added. The spec still
   shows him asked on 5 October to review v3.2. Do you know where his review stands?
5. **The OpenRouter credit balance**, which I'll confirm covers the allocations ($1,000, or $1,200 with the
   fallback) with headroom for in-flight reservations.
6. **Your go.**

Also:
- **Not a gate:** reconciling gemini's flagged receipts (`reconcile_r28.py`) is required only before results are
  reported. A first run on gemini's screen directories would check the tool on real receipts, if you'd like to try
  it.

Best,
Jim
