> **SUPERSEDED in part, 4 Oct 2026.** Kevin answered these decisions on 3 Oct (`kevin-reply-2026-10-03-ac-g1.md`).
> Jim then chose AC-G1b (b) after the documentation search (`jim-decision-2026-10-04-ac-g1b.md`). The notice to Kevin is §1 of
> `message-to-kevin-2026-10-04-update.md`; the combined email that first carried it was never sent. Several statements below are no longer current:
> - the claim that OpenAI applies no top-k or min-p truncation is withdrawn;
> - qwen stays under the absent-sampler rule;
> - R18 is retired;
> - every seeded model now uses int31;
> - fixtures are checked from v13;
> - the tag waits for Kevin's objection window.
>
> The current design is in `harness-a12-v3-repin.md`.

**Subject:** `harness-a12-v3`: the approval request before the tag (8 decisions)

*Draft for Jim to send. Prepared by baseagent-6d on 2 October from plan P3 (`tmp/by-week/2026-W40/ac-v3/`). The
code is on branch [`ac-harness-a12-v3`](https://github.com/jlcatonjr/baseAgent/tree/ac-harness-a12-v3) (not yet on `main`); the probe evidence is on `main`. This message contains no new LLM results about Experiment
1's prompts. It reports a small conformance probe of the new models, below, which belongs in your A0 log.*

Hi Kevin (cc John),

`harness-a12-v3` is built and tested. Before it is tagged, eight decisions need you. Each has a recommendation, and a
one-word answer per item is enough. Nothing changes the prompts, the parser or the pass rule.

## What the tag contains

- **The new roster's entries:** llama-3.3-70b-instruct (`deepinfra/turbo`, fp8), qwen3-30b-a3b-instruct-2507
  (`nebius/fp8`), gemini-2.5-flash-lite (`google-ai-studio`) and the reserve gpt-4.1-mini (`openai`), at core and t0,
  with frozen snapshots. gemma-3-27b, gpt-4o-mini and Jev are unchanged. The excluded models' entries stay, marked
  "excluded at the 2 Oct screens; A8 record pending".
- **Your R5 items:**
  - `finish_reason` (and the provider's own `native_finish_reason`) on every chat reply that reports one;
  - a per-call reasoning check;
  - finer failure labels for screens.
- **The conformance probe (2 October, $0.0012 in all):** 2 calls per new model at core, plus one "reasoning on"
  control for gemini.
  - llama, qwen and gpt-4.1-mini answered cleanly. Each reported 0 reasoning tokens and no reasoning content, with
    the expected provider. qwen's model string is exactly the 2507 instruct build (R3). These calls used the old seed
    rule; the live preflight after your answers covers the final profiles (item 4).
  - **gemini first failed every call** (HTTP 400, "Provider returned error"; Google's own text was not passed
    through). All three calls happened to draw seeds of 2³¹ or more: our per-call seeds range up to 2³² − 1, and
    Google's seed field is a signed 32-bit integer. Re-run with seeds below 2³¹, gemini answered cleanly with reasoning
    off (R2). The seeds are therefore the likely cause, though not a proven one.
  - **The control** (gemini with reasoning on) reported 406 reasoning tokens and reasoning content, so the check is
    shown to fire.
  - OpenRouter's generation stats, fetched afterwards at no cost, give the providers' own counts: 0 on all 8 roster
    calls and 406 on the control. The manifest notes are updated to match.
  - Evidence: `experiments/harness/evidence/manifest_preflight_2026-10-02_core_probe*`, on `main` and on the branch.

## The decisions

**1. Sampling settings the new endpoints don't offer.**

| Model and endpoint | Settings not offered |
|---|---|
| qwen at Nebius | `min_p` |
| gemini at Google AI Studio | both penalties, `top_k`, `min_p` |
| gpt-4.1-mini at OpenAI | both penalties, `top_k`, `min_p` |

Each is recorded as a policy exception for that model only, as gpt-4o-mini's R18 is. Separately, llama, qwen and
gpt-4.1-mini have no reasoning setting at their endpoints, so each carries a recorded "reasoning: none" entry, as the
current models do; these need your approval too.
*Standard-compliant option (recommended):* record each as a provider-fixed value, documented and equal to the
standard (A5's own rule), not as a policy exception, and drop any provider whose value can't be documented.
- **OpenAI:** penalties default to 0 (documented). OpenAI applies no top-k or min-p truncation, which equals "off" in
  effect, as for gpt-4o-mini.
- **Nebius:** qwen stays only if Nebius documents `min_p` as off. No qwen endpoint offers `min_p`, so otherwise qwen
  is dropped and gemma-3-27b fills the open-weights slot.

Two related points:
- A5's wording says the OpenAI exception covers "every OpenAI-hosted model", but the rule as built covers only the
  named model, so gpt-4.1-mini needs its own.
- A5 names only DeepInfra's fp8 endpoints. `deepinfra/turbo` (fp8) and `nebius/fp8` would be added.

**2. gemini's `top_k` is fixed at 64.**
- **The source:** Google documents it as "topK: 64 (fixed)" for Gemini 2.5 Flash-Lite (Vertex model page). The AI
  Studio page states no value, so we presume it is the same.
- **The conflict:** A5's standard is `top_k` off, so this is a real deviation from the untruncated policy (A2).
- **The effect:** on a menu of about 20 options it probably changes little. It trims the tail of prose tokens,
  though, so it could *lower* gemini's unusable count, favouring gemini on the screen. That is untested.
- **The choice:**
  - **(a)** admit gemini with the deviation recorded (A5, limitations), or
  - **(b)** use gpt-4.1-mini as the inexpensive frontier model. Note that this leaves no Google closed model.

*Standard-compliant option:* (b). No documented value can make 64 equal "off".
*Recommendation: your call.* (a) keeps the roster as agreed; (b) keeps the standard exact.

**3. gemma-3-12b (reserve) has no fp8 endpoint.** Its only endpoint is DeepInfra bf16, and A5 requires fp8.
*Recommendation (standard-compliant): drop it as a reserve.* Keeping it would need a declared precision exception.
It is not in the manifest.

**4. A seed rule for providers that take 32-bit seeds.**
- **The rule:** `call-identity-v1-int31` is the same per-call identity hash with the top bit cleared.
- **Who uses it:** as built, every new profile; the existing profiles keep their seeds. That leaves two seed rules
  in one roster.
- **Why it still meets A5:** A5's wording ("a seed per call, a hash of the run seed, the trader, the period and the
  call number") holds. The rule is recorded as equivalent in the manifest check.

*Standard-compliant option (recommended):* use the int31 rule for every chat model, gpt-4o-mini and gemma-3-27b
included, so seeding is uniform. Every model is re-screened under v3 anyway. If gemini is dropped (item 2), keeping
the old rule everywhere is also uniform. Register the rule in spec v3.2 (A5).

**5. A new halt, `reasoning-breach` (register in spec v3.2, A5 and A12).**
- **What trips it,** on any chat reply in a v3 cohort:
  - reasoning tokens above 0, or a token count that isn't a valid count;
  - reasoning content present;
  - the reasoning flag missing;
  - a missing token count from a provider that reports it.
- **What happens:**
  - The reply becomes an error receipt with its evidence kept. It never reaches the market, so usable and unusable
    counts are unchanged.
  - The model directory halts, under A5's rule that a provider which doesn't honour a setting is not used.
  - Re-admitting the profile in a later cohort is your ruling.
- **What it never touches:**
  - Jev;
  - cohorts made before v3;
  - offline fixture cohorts, so your v13 tests need no new fields.

Jev (a declared non-chat condition) and pre-v3 cohorts are outside the check by definition. The fixture exemption is
a carve-out.
*Standard-compliant option:* check fixture cohorts too. Your fixtures' scripted replies would then carry
`reasoning_present: false` and `reasoning_tokens: 0`.
*Recommendation: approve the halt.* Fixture checking is your choice: it costs a small fixture update but makes the
check uniform.

**6. Which providers report reasoning tokens.** All four new providers are recorded as reporting them, which is
fail-closed: a missing count halts. No provider is exempted, so nothing switches the check off.
*Recommendation: approve.*

**7. Where the build departs from report #19 §6, which you accepted as R5.** This list replaces report #19 §11 item 7,
which will be updated to match.
1. **The request side:** it keeps the existing manifest rule (approved `not_sendable_reason` stays the exception, as
   for haiku) instead of "deriving the request". No request changes.
2. **The authoritative usage field per provider:** a "reports / doesn't report" flag replaces it. All four are
   "reports" (item 6), so the earlier "missing count is tallied" departure does not arise.
3. **The qwen3-14b test fixture** is built from its recorded token counts, since no raw replies were kept.
4. **gemini's `top_k`** is a fallback trigger only if you choose (b) in item 2.
5. **A breach halts the model's directory,** not just the run.

*Recommendation: approve as listed.*

**8. Screen failure labels.** Each screen also writes `SCREEN_RESULT[.t0].labels.json`, a descriptive breakdown of the
unusable replies (for example `visible_reasoning_cut`, `out_of_range_grid_price`, `out_of_range_ambiguous`,
`echoed_option_line`).
- It can be rebuilt from the call record and checked against it. It never changes the count, the pass rule or
  `verify_screen`.
- The simulation may import the labeller if you want labels in runs too.

*Recommendation: approve.*

## After your answers

1. Apply your answers, replace the "pending" approvals, recompute the policy pin, and get a fresh `@security`
   review.
2. Run the live preflight at core and t0 (under $0.10).
3. Merge the branch, tag `harness-a12-v3`, and write the re-pin document (the v2 template: files, digests, steps
   for v13).

Then you switch over as planned: v13, the controls, the analysis lock, and screening every model.

Best,
Jim
