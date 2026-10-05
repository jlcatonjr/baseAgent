# Jim's decision AC-G1b (option (b)), 4 October 2026

**Record kept for `@security` condition 1 of the step-13d re-pin review.** It records the operator's decisions as
given in a Claude Code session (baseagent-6d) on 4 October 2026. The words are Jim Caton's, verbatim.

## Context
Kevin's AC-G1 answers (`kevin-reply-2026-10-03-ac-g1.md`, 3 Oct) asked that any provider whose value for a
non-sendable setting can't be documented be dropped, and that he be told before the tag if Google does not document
gemini's penalties and `min_p`. The documentation search (`note-to-kevin-2026-10-03-documentation.md`) found:
- OpenAI `top_k` and `min_p` undocumented;
- Nebius `min_p` undocumented;
- Google penalties and `min_p` undocumented.

Three options were set out:
- **(a) strict;**
- **(b)** absent-sampler counts as off, and gemini's penalties are a recorded deviation;
- **(c)** absent-sampler counts as off, and gemini is dropped.

## Jim's words, in order
1. Asked whether the choice must be Kevin's: *"Does this choice reallly need to be made by Kevin, or are we able to
   make the choice and let him know?"*
   - The answer given: Jim may choose, with notice and an objection window. Everything up to the tag (the manifest,
     **the re-pin**, the preflight, the merge) proceeds; the tag waits.
2. *"Okay, walk me through the choices. Provide a summary table indicating the benefit and the cost sof each
   decision"*. The table was provided.
3. **Decision:** *"proceed with b"*.

## What the decision covers
- **The absent-sampler rule:** where a provider's documented API has no such setting, the sampler is taken as not
  applied, which is the standard's "off". This covers OpenAI `top_k` and `min_p` (gpt-4o-mini and gpt-4.1-mini, which
  retires gpt-4o-mini's R18 exception) and `min_p` at Nebius (qwen) and Google (gemini).
- **gemini's frequency and presence penalties,** undocumented at Google AI Studio, are recorded as a deviation, as
  its `top_k` = 64 is.
- **The rest of the work proceeds up to the tag,** including the policy re-pin. The pin is provisional until Kevin's
  objection window closes.

## Notice to Kevin
`note-to-kevin-2026-10-03-documentation.md` (main `c1252ae`, wording `4872608`), a draft for Jim to send. The window
closes at the end of Tuesday 6 October 2026, or later if the note is sent later; the window runs from the send.
**Update (4 Oct, late):** neither that note nor the combined email that replaced it was sent. The notice is §1 of
`message-to-kevin-2026-10-04-update.md`. Its window now closes at the end of Thursday 8 October 2026; it runs from
the send.
**Sent:** not emailed. Kevin read the update letter in the repository (as of `da4d57a`).
**Outcome (5 Oct):** Kevin answered in `kevin-reply-2026-10-05-update.md` (`b312a57`), item 1. He has no objection to
(b), which he had already agreed to by email on 4 October (11:14 PM EDT), and he asks for the tag when ready. This
closes the window early. Jim approved the tag (AC-G3) on 5 October 2026, in a Claude Code session. In Jim's words:
*"Approve, tag now"*.
