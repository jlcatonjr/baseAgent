# Provider documentation behind the harness-a12-v5 provider_fixed rows (fetched 2026-10-06, about 17:18Z)

The `min_p` rows for gemma-3-27b-it at parasail/fp8 and llama-3.3-70b-instruct at akashml/fp8 in
`experiments/harness/llm_uniformity.json` cite these pages. The excerpts below are verbatim. Each sha256 is of the
page body as fetched (public, unauthenticated, with `curl -sSL`). Pages change, so the excerpts are the record.

## Parasail: Parameters

- URL: https://docs.parasail.io/parasail-docs/api-reference/parameters.md (the Markdown form of
  https://docs.parasail.io/parasail-docs/api-reference/parameters)
- sha256: `03d67464a93c64d3dd7170e856b01b5a4e20564bc75c919900d7ad384a6a1093`
- Excerpts:
  > Parasail supports all parameters that vLLM supports. These parameters control the randomness, diversity, and length of model outputs.

  > ### `top_k` (default: -1, disabled)

  > * Since `top_k` is not in the OpenAI spec, pass it in the `extra_body` field.
- The page names no `min_p`. By its first sentence, vLLM's `min_p` is a Parasail setting. It is not absent, so the
  absent-sampler rule does not apply. The parasail/fp8 endpoint lists no `min_p` (the snapshot), so OpenRouter does
  not forward it, and vLLM's documented default applies (below).

## vLLM: SamplingParams

- URL: https://docs.vllm.ai/en/latest/api/vllm/sampling_params.html
- sha256: `64d175cd9d98cd787304d6aa053393ec0f2d97765bb2f4fd9f1d242d6c8873cc`
- Excerpts:
  > min_p : float = 0.0 """Represents the minimum probability for a token to be considered, relative to the probability of the most likely token. Must be in [0, 1]. Set to 0 to disable this."""

  > ... 0 (or -1) to consider all tokens.

  (The second excerpt is the end of the `top_k` docstring. The `top_k: 0` the profile sends is vLLM's "off".)
- The default 0.0 equals the standard's 0 (off), so the row is provider-fixed 0 on a documented-default basis.

## AkashML: Create chat completion

- URL: https://akashml.com/docs/api-reference/openai/post-v1-chat-completions
- sha256: `373e0d9e48fc72190a8977b1d13e371d019d84f6bc5b9ce73545f7ac7872917a`
- In the page text: `temperature`, `top_p`, `frequency_penalty`, `presence_penalty` and `seed` are present;
  `min_p` is absent, and so is `top_k`.
- `min_p`: the absent-sampler rule (AC-G1b) applies, so the row is provider-fixed 0.
- `top_k` is a note for review, not a row. The akashml/fp8 endpoint lists `top_k` (the snapshot), so the profile
  sends `top_k: 0` and OpenRouter forwards it. Either AkashML applies 0 or ignores a parameter it lacks. Both
  outcomes are the standard's off.
