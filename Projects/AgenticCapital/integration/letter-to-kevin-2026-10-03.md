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

1. **Sampling settings the new endpoints don't offer** (Nebius: `min_p`; Google AI Studio and OpenAI: the penalties,
   `top_k` and `min_p`), each recorded per model as gpt-4o-mini's is. Also two new fp8 endpoints for A5. *We
   recommend: approve.*
2. **gemini's `top_k` is fixed at 64** by Google, against the standard of off. Either (a) admit gemini with the
   deviation recorded, or (b) use gpt-4.1-mini as the inexpensive frontier model. The cut could slightly favour
   gemini on the screen. *Your call; it is the biggest of the eight.*
3. **gemma-3-12b has only a bf16 endpoint,** and A5 requires fp8. *We recommend: drop it as a reserve.*
4. **A seed rule for 32-bit providers:** the same per-call hash with the top bit cleared, used by the new profiles
   only. *We recommend: approve, and register it in v3.2 (A5).*
5. **A new halt, `reasoning-breach`.** Any sign of reasoning on a chat reply stops that model's directory. The reply
   never reaches the market, so counts are unchanged. Jev, earlier cohorts and your offline fixtures are exempt.
   *We recommend: approve, and register it in v3.2 (A5, A12).*
6. **All four new providers recorded as reporting reasoning tokens.** This is fail-closed: a missing count halts.
   *We recommend: approve.*
7. **Five places where the build departs from report #19 §6** (listed in the request). The main one: the request side
   keeps the existing manifest rule, so no request changes. *We recommend: approve as listed.*
8. **Screen failure labels,** a descriptive file written beside each screen result. It never changes counts or the
   pass rule. *We recommend: approve.*

**After your answers,** we apply them, re-pin with a fresh security review, and run the live preflight at both
temperatures (under $0.10). Then we merge, tag `harness-a12-v3` and send the re-pin document, and you can switch over
to v13 as you planned.

Best,
Jim
