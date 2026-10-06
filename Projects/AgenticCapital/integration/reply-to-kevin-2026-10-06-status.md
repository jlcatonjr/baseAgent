**Subject:** Re: Experiment 1 status and questions (6 October): v14 and your report merged; move gemma and llama off DeepInfra (your approval needed); five models, qwen off the roster

*Draft for Jim to send. Strip this paragraph before sending.*
- *This answers `kevin-status-and-questions-2026-10-06.md` (`c786391`, merged in PR #27). Plan and audits:
  `tmp/by-week/2026-W41/kevin-status-2026-10-06-response.plan.md`.*
- *Kevin's email about the Lean version approves only that; it doesn't cover §2 or §3 below. Both are joint
  Kevin–Jim roster decisions (spec Parts B–D l.13), so they are put to him here as proposals.*
- *Endpoint figures in §2 come from OpenRouter's public endpoints API, fetched 2026-10-06 15:40Z (no key). They are
  not yet frozen as snapshots; v15 freezes them.*

Hi Kevin,

Thanks for putting everything in one report. That makes it much easier to answer. Here are my answers, in your
order.

**In brief:**
- **Q1, v14:** it was already merged (PR #22, 9:58 AM EDT, before your report's 11:11 time). Your report and the v4
  screen records are now merged too (PR #27).
- **Q2, DeepInfra:** I don't think it can carry gemma, and llama is marginal. I propose moving both, in one re-pin
  (`harness-a12-v5`, configuration v15), before the pilot. **This needs your approval.** No new deviation is involved:
  `min_p` falls under the absent-sampler rule.
- **Q3, qwen:** (a), five models. I also confirm that qwen's exclusion stands. I propose recording it as a roster
  change, and adding a contingency in case a re-screen fails.
- **Later, flagged receipts:** agreed that I reconcile them. I've written a tool for it.

## 1. v14 (Q1)

- **v14 was already merged.** `d66db3c` went into main by PR #22 at 9:58 AM EDT on 6 October (merge `2f9c1c6`), so
  §1 of your report was already out of date at its 11:11 time. Please add a one-line dated correction to the report,
  since it's the one current source.
- **Your report and the screens are merged too.** `c786391` went in by PR #27 (`0b39ea1`), after a path and secret
  scan. The screen files carry counts and labels only.
- **gemma's t0 result:** add it to the same branch as planned and I'll merge it. If you agree to §2, though, that
  screen becomes void at v15.

## 2. DeepInfra (Q2)

**I'd decide from what we've already seen, not from OpenRouter's activity records.** Our harness turns every HTTP
error into `backend-unavailable` and drops the status code, and I can't confirm that OpenRouter lists failed
upstream calls at all. More to the point, the record already answers the question:

- **4 October,** my preflight: DeepInfra answered gemma and llama with HTTP 429 "Provider returned error" at
  concurrency 1, even on retry.
  - A 429 relayed that way is DeepInfra's own limit on OpenRouter's traffic, not a limit on our account, so slowing
    down may not cure it.
- **5 October,** the v3 check screens: most of gemma's calls, and some of llama's, came back unavailable.
- **6 October,** the v4 screens:
  - gemma: 62% and 66% of calls failed, with every call failing from midnight to about 4:30 AM. That's
    availability, not rate limiting.
  - llama: 0% at core, but 10% at t0.

**Why the failure rate matters for the budget as well as the schedule:**
- In the harness ledger, a `backend-unavailable` failure settles at its **full reservation**. Only the harness's own
  denials settle at $0.
- So failures burn a model's allocation and can halt a run at its cap, even though OpenRouter likely doesn't bill
  them.
- C3 budgets a 5% retry allowance. gemma is at 60%+, llama at 10%.
- And OpenRouter's uptime figure is no guide: today it shows DeepInfra's gemma at 99.6% for the past day.

**Proposal (needs your approval): move both open-weights models in one re-pin, to two different providers.**

| Model | Now | Proposed | $ per million input / output | `min_p` |
|---|---|---|---|---|
| gemma-3-27b | DeepInfra fp8 | **Parasail fp8** | 0.08 / 0.45 (now 0.08 / 0.16) | not offered |
| llama-3.3-70b | DeepInfra turbo (fp8) | **AkashML fp8** | 0.20 / 0.52 (now 0.10 / 0.32) | not offered |

- **Why two providers:** one provider's outage can't take out both open-weights models.
- **Endpoints I considered and rejected:**
  - Nebius for gemma: it served qwen cleanly, but its gemma endpoint showed 55% uptime over 30 minutes (88%
    over a day) in our 30 September snapshot.
  - Cloudflare for llama: it's the one fp8 alternative that offers `min_p`, but it's marked degraded today, and its
    output price is $2.25.
- **`min_p`:** neither proposed endpoint lists `min_p`.
  - If their documented APIs have no such setting, the absent-sampler rule (Part A, AC-G1b) applies: it's taken as
    not applied, the standard's off, and recorded as a provider-fixed value, as for Nebius's qwen and Google's gemini.
    That is not a deviation. I'll check both providers' documentation before the tag.
  - The v15 profile drops `min_p` for these two models, as it already does for those cases.
- **Cost:**
  - gemma: hardly changes. Our calls are almost all input tokens, and the input price is the same.
  - llama: about doubles, from roughly $174 to roughly $340 at the protocol ceiling (from C2's figures). Its $150
    allocation would be recomputed by C4's rule from the $5,666 unallocated.
- **What v15 involves:**
  - I'll prepare the harness side: fresh endpoint snapshots, the two pins, the two provider-fixed `min_p` records, a
    `@security` review and the tag.
  - You then re-pin, re-run the controls, re-freeze the analysis, regenerate the comparator block, and re-screen
    every roster model (about $0.20).
  - The re-screens are the real test of the new endpoints. **I propose a written rule:** an endpoint with more than
    5% infrastructure failures in its v15 screen, or in the pilot, is reported to both of us before anything more
    runs on it.
- **If you'd rather move only gemma** and keep llama on DeepInfra with fewer runs in parallel, that works too. The
  risk is that a llama move after the pilot would void the pilot as well.

## 3. qwen (Q3)

**(a), run with five models.** gemma and llama still meet Part A's open-weights requirement. Option (b) would put a
closed model in the open-weights slot, at $650 instead of $150, as a roster change.

**qwen's exclusion stands, and I'd record it as a roster change, not only as a failed screen.** The spec says that at
a re-pin "every model is screened again", without qualification. If §2 leads to v15, that wording could be read as
bringing qwen back. Please:
- add a Part A item recording qwen's removal from the roster (screened 5, 4 and 9 unusable; the 6 October screen is
  the record);
- change "every model is screened again" to "every **roster** model is screened again" in Part A and Parts B–D.

**Contingency, registered before any re-screen.** If gemma or llama fails its v15 temperature-1 screen (a model that
fails only the temperature-0 screen still runs its core cells, B2 item 1):
- with one open-weights model left, we go ahead with it;
- with none left, we stop, and you and I choose a named alternate from the exploratory screens (not qwen) before
  anything runs.

John's approval of v3.4 and v0.13 follows.

## 4. Flagged receipts (later)

Agreed: I'll reconcile them, as the key holder. Rather than confirming each charge by hand, I've written
`experiments/harness/reconcile_r28.py` (it goes through `@security` review before it's merged). At the end of each
model's runs, I run it on the model's directory, and it:
- finds every receipt flagged `cost_unreported_r28`;
- looks up OpenRouter's charge for each one by its generation id (free);
- writes a report showing each one as within its reservation, above it, or not reconcilable.

Anything above or unreconciled blocks reporting until it's resolved with a reason. I sign the report.

One question for you: should a charge above its reservation also **stop further runs** of that model, or only be
reported (as B3 item 4 says now)? I'd keep it at "reported", since the live halt on a reported cost above the
reservation already covers the case where the cost is known.

## 5. What's left before the pilot

- From you:
  - your answers to §2 and §3;
- From me, if you agree to §2:
  - the v15 harness tag;
  - its `@security` review.
- From you, after the tag: the v15 re-pin and the re-screens.
- From John: approval of the spec.

On my side:
- c1 and c3 of the R28 review are now logged as met, and c2 stays open until results are reported.
- The reconciliation tool is written.
- I'll tell you when the v15 tag is ready.

Best,
Jim
