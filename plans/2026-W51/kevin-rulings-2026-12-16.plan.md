# Carry out the PI's rulings of 16 December 2026 (Experiments 3 and 4)

The PI ruled on the four open points of the 16 December draft letter, which he read in the private repository:

1. Amendment 1 (both experiments use the Experiment 2 uniformity profiles, `max_tokens` 1024): approved.
2. Luna's `verbosity`: not sent, as in Experiment 2; recorded as an exception at the documented default.
3. `claude-haiku-5.5`: added to the standard on the proposed terms (each unaccepted parameter provider-set, with its
   documented source; a seed exception like Haiku 4.5's).
4. Experiment 4's Trader 0: keeps the 1-110 whole-number bid range, noted wherever Trader 0 is compared with a ZI-C
   buyer in the same slot.

He also asked whether Experiment 2's confirmatory resume has started and what it has spent.

## What the documentation check found (16 December)

Anthropic's documentation for Haiku 5.5 does not match the proposal's assumption that every unaccepted parameter has a
documented value equal to the standard's:

- `top_p` is documented as 0.99, and other values are refused. The manifest check accepts a provider-set value only
  if it equals the standard (1), so 0.99 is a deviation from untruncated sampling and needs a policy exception, as
  Gemini's `top_k` 64 did.
- `top_k` has no documented value; the documentation says only that it is not supported on these models.
- Thinking is adaptive and on by default (effort `medium`). OpenRouter does not document whether
  `reasoning: {enabled: false}` reaches Claude as disabled thinking, and OpenRouter's `verbosity` maps to Anthropic's
  effort.

Luna's `verbosity` default is documented: OpenAI's OpenAPI spec at commit 73e5f9e0 (the commit Luna's
provider-fixed rows already cite), schema `Verbosity`, `default: medium`. The manifest has no place for `verbosity`
(it is not one of the standard's parameters), so the exception is recorded in the experiments' deviation records.

## Operator decisions (Jim, 16 December, in the picker)

- Retire the 16 December draft (not sent, overtaken) and send a short reply instead.
- Carry out the rulings now.
- Haiku: run a small live probe on the local key (at most about 6 calls, under $0.05), put the three findings to the
  PI, and hold the Haiku re-pin until he answers. Luna, Gemma and Gemini proceed.

## Steps

See `kevin-rulings-2026-12-16.steps.csv`.
