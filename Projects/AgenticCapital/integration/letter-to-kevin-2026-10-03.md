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

**Subject:** Progress on your 2 October decisions, and eight decisions before `harness-a12-v3`

*Draft for Jim to send. It reports progress since Kevin's reply of 2 October and presents the approval request
(`harness-a12-v3-approval-request.md`, same folder) in brief. For Kevin's A0 log: it mentions a small conformance
probe of the new models, but quotes no new result about Experiment 1's prompts.*

Hi Kevin (cc John),

Thanks for your reply. Everything you agreed to is either done or built and waiting on your answers below.

**Done**
- **Report #18 is released,** as you asked, before spec v3.2 records the excluded models. It comes with a note for
  your A0 log.
- **Report #19 is updated (v3).** Its new §11 records your decisions, and your reply is saved verbatim beside it
  (`19b`). §11 also notes report #18's bearing on R1: on the nearest analogue to your screen, llama's failures were
  mostly format slips. It is in agreement with your screens in direction only.
- **The structured-output idea is written up as future work** (report #20), so spec v3.2 has something to point to.
  It is a design only, with no runs. It also keeps any such study off your roster's models while Experiment 1 runs.

**Built, and waiting on you: `harness-a12-v3`**
- **Where it is:** the code is on branch [`ac-harness-a12-v3`](https://github.com/jlcatonjr/baseAgent/tree/ac-harness-a12-v3). It merges into `main` after your answers. The
  probe evidence cited below is already on `main`, in `experiments/harness/evidence/manifest_preflight_2026-10-02_*`.
- **What it contains:**
  - the new roster's entries: llama-3.3-70b, qwen3-30b-a3b-instruct-2507, gemini-2.5-flash-lite, and gpt-4.1-mini as
    the reserve;
  - your R5 items: `finish_reason` on every chat reply that reports one, a per-call reasoning check, and finer
    failure labels for screens.
- **Nothing in Experiment 1 changes.** The prompts, the parser and the pass rule stay as they are.
- **The conformance probe ($0.0012 in all):**
  - llama, qwen and gpt-4.1-mini answered cleanly, with no reasoning. qwen's model string is exactly the 2507
    instruct build.
  - gemini at first failed every call. Our per-call seeds go up to 2³², and Google evidently accepts seeds only
    below 2³¹. With seeds below that, it answered cleanly with reasoning off.
  - A control with reasoning switched on reported 406 reasoning tokens, so the new check is shown to fire.

**Eight decisions before we tag it** (details and evidence in `harness-a12-v3-approval-request.md`; a word each is
enough):

The table is also attached as a spreadsheet (`harness-a12-v3-decisions.csv`). Where a decision would carve out an
exception to the uniform standard, the table also gives a standard-compliant option. A5 already allows a setting an endpoint doesn't offer, provided its fixed value is known (documented or
reported) and equals the standard; otherwise the provider is not used. The compliant options follow that rule.

<!-- BEGIN decisions table: generated from harness-a12-v3-decisions.csv by render_decisions_table.py; edit the CSV, not this -->

| # | Decision | Brief description | Carve-out? | Standard-compliant option | Our recommendation |
|---|---|---|---|---|---|
| 1 | Sampling settings the new endpoints don't offer | Nebius lacks `min_p`. Google AI Studio and OpenAI (gpt-4.1-mini) lack both penalties, `top_k` and `min_p`. A5 also gains two new fp8 endpoints (`deepinfra/turbo`, `nebius/fp8`); that is not a carve-out. | Yes, if recorded as policy exceptions | Record each as a provider-fixed value, documented and equal to the standard (A5's own rule), and drop any provider whose value can't be documented. **OpenAI:** penalties default to 0 (documented); it applies no top-k or min-p truncation at all, which equals "off" in effect, as for gpt-4o-mini. **Nebius:** qwen stays only if Nebius documents `min_p` as off. No qwen endpoint offers `min_p`, so otherwise qwen is dropped and gemma-3-27b fills the open-weights slot. | The compliant option |
| 2 | gemini's fixed `top_k` | Google fixes gemini's `top_k` at 64; the standard is off. The cut could slightly favour gemini on the screen (untested). | Yes | (b) Use gpt-4.1-mini as the inexpensive frontier model, under the OpenAI route in row 1. No documented value can make 64 equal "off". The cost: no Google closed model. | Your call. (b) is the standard-compliant option; (a), admitting gemini with the deviation recorded, keeps the roster we agreed |
| 3 | gemma-3-12b reserve | Its only endpoint is bf16, and A5 requires fp8. | Yes, if kept | Drop it as a reserve. No screened open model has an fp8 endpoint with every setting, other than those already on the roster. | Drop it (compliant) |
| 4 | Seed rule for 32-bit providers | The same per-call seed hash with the top bit cleared, because Google evidently rejects seeds of 2³¹ or more. | Yes, if only the new profiles use it | Use the int31 rule for every chat model, gpt-4o-mini and gemma-3-27b included, so seeding is uniform. Every model is re-screened under v3 anyway. If gemini is dropped (row 2), keeping the old rule everywhere is also uniform. | Uniform int31 for all chat models (compliant); register in v3.2 (A5) |
| 5 | New `reasoning-breach` halt | Any sign of reasoning on a chat reply stops that model's directory. The reply never reaches the market, so counts are unchanged. Jev (a declared non-chat condition) and cohorts made before v3 are outside it by definition. | Offline fixture cohorts are exempt | Check fixture cohorts too. Your test fixtures' scripted replies would then carry `reasoning_present: false` and `reasoning_tokens: 0`. | Approve; register in v3.2 (A5, A12). Fixture checking is your choice: it costs a small fixture update but makes the check uniform |
| 6 | Reasoning-token reporting | All four new providers are recorded as reporting reasoning tokens. This is fail-closed: a missing count halts. | No | — | Approve |
| 7 | Departures from report #19 §6 | Five, listed in the request. The main one: the request side keeps the existing manifest rule, so requests don't change. That rule's only exception route (an approved `not_sendable_reason`) is used by no model on the v3 roster. | No | — | Approve as listed |
| 8 | Screen failure labels | A descriptive file written beside each screen result. It never changes counts or the pass rule. | No | — | Approve |

<!-- END decisions table -->

**If you take every standard-compliant option, the roster is:**
- gpt-4o-mini, gemma-3-27b and Jev, as now;
- llama-3.3-70b;
- qwen, provided Nebius documents `min_p` as off;
- gpt-4.1-mini as the inexpensive frontier model.

There would be no gemini and no gemma-3-12b, and every chat model would run under one seed rule and one halt.

**After your answers,** we apply them, re-pin with a fresh security review, and run the live preflight at both
temperatures (under $0.10). Then we merge, tag `harness-a12-v3` and send the re-pin document, and you can switch over
to v13 as you planned.

Best,
Jim
