# Amendment to Experiment 1: GPT-6 Luna added as a chat model (draft, 3 November 2026)

**Status:** DRAFT, for Kevin Vallier's acceptance in his entry of the v21 approval file (`plan/T5-1-APPROVED-v21.json`).
The decisions it records were taken on 3 November 2026: Kevin's proposal and agreement, John Schuler's agreement and
Jim Caton's acceptance (`integration/decisions-2026-11-03-gpt-6-luna-admission.md`). It takes effect with configuration
v21 (baseAgent 0.2.8), whose approval file names both. **Applies to:** `gpt-6-luna` only. Every other model keeps its own
configuration and results, unchanged.

## 1. What is added

OpenAI's `openai/gpt-6-luna`, through OpenRouter pinned to OpenAI's standard endpoint (`openai`) with no fallbacks, as a
chat model of Experiment 1. It runs under the registered prompts, parser, screens, decision rules, seed blocks and
frozen analysis, in its own environment, with its own approval and its own comparator block.

## 2. Why it is added

- **Currency.** The roster's closed chat models are gpt-4o-mini (2024) and gemini-3.1-flash-lite. GPT-6 Luna is
  OpenAI's current small model.
- **It answers the way the protocol needs.** Kevin's capped probe of 2 November 2026 sent the registered reliability
  screen's 240 prompts at the study's 8-token reply limit with reasoning effort `none`: 240 of 240 replies were bare
  option numbers, every one usable, none reporting reasoning, five output tokens each
  (`experiments/harness/evidence/gpt6luna_probes_2026-11-03.json` in baseAgent 0.2.8). Those checks ran outside the
  harness, on Kevin's own key, and motivated the choice; they are not the admission test. Luna is admitted only by the
  registered screen run through the harness in its own environment, from scratch.
- **Disclosure.** Luna was chosen after the first four models' results were seen. The reasons above are the model's
  currency and this format check, not those results, and it runs under the same frozen rules. The paper reports it as
  an added model, chosen after the first results, with these reasons. Luna's results enter version 1.0 of the paper
  (Jim Caton, 3 November 2026).

## 3. Thinking models (Part A, item 17)

Part A, item 17 says that thinking models are not part of Experiment 1. Luna can reason, but here it runs with reasoning
effort `none`, and the run-level reasoning rule (baseAgent 0.2.7; amendment `AMENDMENT-T5-1-reasoning-run-rule-draft.md`)
checks every reply: a screen halts on any reasoning reply, and a market run with one is set aside and rerun on the same
seed. That is the reading of "reasoning off" Kevin accepted for gemini-3.1-flash-lite on 21 October 2026. On it, Luna is
not a thinking model for Experiment 1's purposes (Kevin Vallier and John Schuler, 3 November 2026).

This is an operational definition: no reply reports reasoning, and none bills reasoning tokens. Five output tokens per
reply in Kevin's capped probe leave no room for billed hidden reasoning. Compute a provider neither reports nor bills
can't be excluded, and the paper says so.

## 4. Sampling: the temperature caveat

Luna's OpenAI endpoints take no `temperature`, `top_p`, `frequency_penalty` or `presence_penalty` (OpenRouter's endpoint
listing, frozen in baseAgent 0.2.8; Kevin's check of 3 November 2026, in which OpenRouter refused temperature 0 and 1
with `require_parameters` on). So:

- **Core.** Luna sends none of them. Each is recorded in the uniformity manifest as a `provider_fixed` value equal to
  the core standard: temperature 1, `top_p` 1 and both penalties 0 (OpenAI's documented defaults, its published OpenAPI
  specification), and `top_k` and `min_p` 0 (the absent-sampler rule, AC-G1b). The conformance gate admits the model on
  that basis only.
- **What is and isn't known.** The value recorded is OpenAI's documented default for the request parameter, not a
  measured property of Luna: an endpoint that refuses `temperature` may decode in its own way. Luna does sample: two
  default-temperature passes over the same 240 prompts (26 October and 2 November, different seeds and reply limits)
  gave the same answer on 125 (52%). Its effective sampling temperature is unverified, and the paper says so beside
  every comparison of Luna with the other chat models.
- **Seed.** Luna is sent the call-identity seed, as every seeded model is. OpenAI treats seeds as best effort, and
  Luna's same-seed reproducibility is untested, so no reproducibility claim is made for it.
- **Temperature zero.** Luna has no temperature-zero variant, so it runs no temperature-zero screen and no
  temperature-zero cells (`LS-B-t0`, `LT-B-t0`, `LL-B-t0`). Its contrasts are reported as not checked at temperature
  zero, as the decisions-only model's are.

## 5. Reporting

Luna is reported beside the other chat models, with:

1. the disclosure of section 2;
2. the temperature caveat of section 4, in the sampling description and in every table that shows the
   temperature-zero labels;
3. its reasoning set-asides per cohort, phase and cell, as section 4 of the reasoning-rule amendment requires;
4. the repeat agreement at the default temperature (section 4) beside the other core models' on the same prompts.

## 6. The endpoint and the model version

- **Endpoint.** OpenRouter's receipt names the provider ("OpenAI") but can't tell the pinned standard endpoint from
  OpenAI's `flex` (half price) and `fast` (double) tiers. It's the same model, so the science is unaffected. Costs are
  recorded per call and reconciled against the standard rate in the cost report after the screens (Jim Caton,
  3 November 2026).
- **Model version.** `openai/gpt-6-luna` is an alias, currently for the dated model `openai/gpt-6-luna-20260922`. The
  snapshot drift check run before each stage treats a change of that dated name as blocking: a stage doesn't start
  until Kevin decides, as PI, to wait, to end Luna's runs as incomplete, or to go ahead and record the new dated name as
  a departure (Jim Caton, 3 November 2026; integration/decisions-2026-11-03-kevin-autonomy-exp1.md).

## 7. What does not change

The prompts, parser, screens and pass rule, worlds, arms, cells, seed blocks, budgets per model, decision rules and the
frozen analysis (`analysis_v6.json`). The other models' configurations, environments, approvals and results.
