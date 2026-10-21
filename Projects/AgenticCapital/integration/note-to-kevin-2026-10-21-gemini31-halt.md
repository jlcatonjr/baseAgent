# Note to Kevin, 21 October 2026: gemini-3.1-flash-lite's reasoning halt

Hi Kevin,

Thank you, and your Claude, for stopping cleanly and for the receipt's metadata. You were right to stop. The halt is
the harness working as designed, and part of the cause is my mistake.

## What happened

The backend's reasoning test is fail-closed. A reply counts as reasoning if `reasoning`, `reasoning_content` or
`reasoning_details` is non-empty, whatever the token count. My probe of 1,159 calls checked `reasoning_tokens` and the
`reasoning` field, but not `reasoning_details`. So "reasoning off held" overstated what it showed. I should have scored
it with the harness's own test.

Your Claude's guess fits the evidence. Gemini 3.x attaches an opaque "thought signature" to its replies, and OpenRouter
passes it on as a `reasoning_details` entry of type `reasoning.encrypted`, even with 0 reasoning tokens. For
gemini-2.5-flash-lite with reasoning off, Google AI Studio returned no `reasoning_details` at all; with reasoning on it
returned readable `reasoning.text`. That's in the 2 October preflight evidence.

## One check, please (two calls, about $0.0003, counted in Part C)

`scripts/kevin-gemini31-reasoning-fields.py` on this branch. Run it in the v17 worktree, with your key exported in that
shell:

```bash
.venv-exp1-v17/bin/python -I <path to>/kevin-gemini31-reasoning-fields.py
```

It sends the runner's exact request body, once at temperature 1 and once at 0. It prints only the **shape** of the
reasoning fields (each `reasoning_details` entry's `type` and `format`, and the names and lengths of its other keys),
`reasoning_tokens`, and the harness's own verdict. It never prints a field's contents, the reply text or the key.
Please send me its output.

## The fix, if the check confirms it

baseAgent 0.2.5 is ready on a branch. It changes one rule: a reply is **not** reasoning when **all** of these hold:
- `reasoning_tokens` is reported, and is exactly 0;
- `reasoning` and `reasoning_content` are empty;
- every `reasoning_details` entry is a `reasoning.encrypted` signature, with no text or summary;
- the content has no `<think`.

Such replies are marked `reasoning_signature_only: true` in every receipt, so each one is on the record. Everything
else still halts as before: any reasoning tokens, an unreported count, readable reasoning, or a summary.

**This is a reading of Part A's entry condition ("reasoning off") that I'd like you, as PI, to accept or reject:** 0
reasoning tokens and no reasoning text count as reasoning off, even though Gemini 3.x returns a signature.

If you accept, the path is the same as for 0.2.4:
- I tag and publish 0.2.5;
- configuration v18 pins it;
- you rebuild the second environment from a new setup script;
- a new approval file, under my advance approval as before;
- a recorded resolution of the halt, and a new cohort (cohort 2) for gemini-3.1-flash-lite.

Cohort 1's record, the one halted call at $0.0001165, stays as it is.

Until then, nothing more runs on gemini-3.1-flash-lite. gpt-4o-mini is unaffected.

Best,
Jim
