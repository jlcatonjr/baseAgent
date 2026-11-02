# Opus, Haiku and GPT Luna: what we know, what blocks a paid run, and your decisions (2026-11-02)

For Kevin. Facts are taken from the files named in each row; nothing here was measured today, and no model was called.

## In short

- **None of the three can run in a paid run today.**
  - **Haiku 4.5** is registered in the uniformity manifest, but was excluded at the screens of 2 October, with 216 and
    217 unusable replies in 240 (temperature 1 and 0). It opens nearly every reply with visible reasoning, which the
    8-token reply limit cuts off before the number.
  - **Opus and GPT Luna** aren't in the manifest at all, and the conformance gate refuses a model that isn't.
- **Adding a model is a framework release,** as it was for Gemma 4 (configuration v19, baseAgent 0.2.6) and Gemini 3.1
  (v17, v18 and v20, on 0.2.4, 0.2.5 and 0.2.7). The manifest is part of the code identity, so new entries mean a new 0.2.x wheel, a
  new configuration, the model's own environment and approval, screens from scratch, its own comparator block, and a
  `@security` clearance.
- **The registration excludes thinking models.** Experiment 1's Part A, item 17, says "Thinking models are not part
  of Experiment 1". Opus 5.5 and gpt-6-luna are both reasoning-capable. Gemini 3.1 entered with reasoning off,
  checked on every call, and that reading of "reasoning off" was accepted by you as PI on 21 October. Whether the same
  holds for Opus or Luna is for you and John to rule before they could join Experiment 1.
- **A cheap test first.** A capped probe on Experiment 1's prompts would show whether Opus and Luna can answer with a
  bare option number in 8 tokens. Run it before anyone builds a release.
- **Five decisions are yours** (the last section).

## What the repository knows about each model

| | Haiku 4.5 | Opus | GPT Luna |
|---|---|---|---|
| Catalogue entries (OpenRouter, 29 Sep) | `anthropic/claude-haiku-4.5` | `anthropic/claude-opus-5.5`, `claude-opus-5`, `claude-opus-4.8` and earlier | `openai/gpt-6-luna`, `gpt-6-luna-pro`, `gpt-5.6-luna` |
| Price per million tokens, in / out (29 Sep) | $1 / $5 | opus-5.5: $4 / $20; opus-5 and 4.8: $5 / $25 | gpt-6-luna and luna-pro: $0.10 / $0.50; gpt-5.6-luna: $0.20 / $1.20 |
| Sampling parameters | At Amazon Bedrock the core profile sends `top_p` 1 alone (Haiku rejects temperature with `top_p`); temperature zero is the R20 carve-out. Bedrock takes no seed | The catalogue lists `temperature` for opus-5.5, but no `top_p`, `top_k` or `seed`, so Haiku's `top_p`-only profile can't be reused. Anthropic's API reference, as recorded in K2, says models released after Opus 4.6 reject any temperature other than 1.0 and accept only `top_p` ≥ 0.99; K10 left this unverified, because no roster model was affected | The catalogue lists no `temperature` or `top_p` (it lists `seed`). The v2.7 spec lists gpt-6-luna among the OpenAI reasoning models that accept no temperature, so the provider fixes the sampling |
| Reasoning | Can be switched off (Round 5 adjudication). At the screens of 2 October every receipt reported zero reasoning tokens, yet the replies opened with visible step-by-step text | The catalogue lists `reasoning` and `reasoning_effort`; whether it can be switched off fully isn't recorded | Can be switched off (Round 5 adjudication) |
| Behaviour on Experiment 1's prompts | Failed the screens of 2 October: visible reasoning, cut off by the 8-token limit | No screen or probe on record | No screen on Experiment 1's prompts on record. Jim measured gpt-5.6-luna's latency at 3 to 6 seconds a call on 21 September |
| Status | In the manifest (core and t0); excluded since 2 October (A8) | Not in the manifest | Not in the manifest |

**Sources:**
- catalogue entries, prices and parameters: `experiment1/results/pricing/openrouter_models_20260929.json`;
- Haiku's profile and its screens: `experiments/harness/llm_uniformity.json` and spec Part A, item 16 and A8;
- the exclusion of thinking models: spec Part A, item 17;
- Gemini 3.1's reading of "reasoning off": its row in `experiment1/results/t51/README.md`;
- Luna's latency: `experiment1/spec/archive/EXPERIMENT_1_SPEC_PARTS_B_C_D_v0.6.md`, D1;
- the Opus note: `integration/kevin-2026-09-30/K2-conformance-table.md`, item a, and `K10-temperature-evaluation.md`, §2;
- Luna: spec template `experiment1/spec/v2_7_template.md`, Sampling, and `experiment1/redteam/ROUND5_ADJUDICATION.md`,
  Cost.

The catalogue is five weeks old. Refresh it before pricing, and check every parameter claim with a live probe before
registering a profile, as was done for Haiku (the K2 preflight of 30 September).

## What it would cost

Experiment 1's rule for the diagnostics share, as recorded in the gemini-3.1-flash-lite row of
`experiment1/results/t51/README.md`, applies Part C's volumes (42.8 million input tokens and 27,962 calls at 8 output
tokens) at the model's prices, plus half again. That rule gives Gemini 3.1's recorded $16.55. At the 29 September
prices it gives:

| Model | Diagnostics share | Main runs, if their token volume matched Gemini 3.1 cohort 3's ($139.89 at $0.25 per million input) |
|---|---:|---:|
| Haiku 4.5 | $65.88 | about $560 |
| Opus 5.5 | $263.51 | about $2,240 |
| Opus 5 | $329.39 | about $2,800 |
| gpt-6-luna | $6.59 | about $56 |
| gpt-5.6-luna | $13.24 | about $112 |

The main-run column scales Gemini's figure by the input price only. Calls with an 8-token reply are mostly input,
but each tokeniser counts the same prompt differently, so treat that column as an order of magnitude. Both columns
assume reasoning is fully off. Reasoning tokens are billed as output, so any reasoning would raise the cost by a
multiple, and the run-level reasoning rule would set those runs aside.

## What has to happen before a paid run

The Gemini 3.1 replacement is the worked example
(`integration/report-to-kevin-2026-10-21-gemini-replacement.md`, sections 4 and 5).

1. **A capped probe** of each candidate on Experiment 1's prompts, with the 8-token limit and reasoning off, in an
   environment separate from your T5-1 ones. This needs Jim's go (model, size and spend cap) and a `@security`
   clearance, since it uses an API key, a new environment and a metered endpoint.
2. **Manifest entries.** A core entry, and a t0 entry only where the model takes temperature 0. Each needs the endpoint
   snapshot, the profile, the policy exceptions and the pricing recipe.
3. **A framework release.** Cut from the v0.2.7 tag, as every Experiment 1 fix is (`zi-template-conformity-2026-10-27/BRANCH_PLAN.md`,
   section 2): reviewed, signed tag, wheel built offline, hash recorded.
4. **The model's own configuration** (v21 or later), environment, approval file and results folder.
5. **Its own comparator block** (`run_controls02.py --final`) under its own `code_sha`.
6. **Screens from scratch:** core, and t0 where it exists. Earlier screens don't transfer.
7. **A `@security` clearance** for the new operator scope. Per the T5-1 index, any change to configuration, code,
   wheel or roster voids the current one.

## Your decisions

1. **The exact models and provider routes.** "Opus" and "GPT Luna" each match several catalogue entries. The provider
   (for example, Anthropic or Amazon Bedrock for Opus) is part of the model's identity, as Gemma 4's two folders show.
2. **Which study the runs belong to:**
   - **Added to Experiment 1.** The registration is fixed, so you and John decide how added models are reported.
     Gemini 3.1 was reported as a replacement, under item 22. Item 17 excludes thinking models, so this option first
     needs your ruling that Opus or Luna with reasoning off isn't one.
   - **The next experiment,** prepared on `dev/agenticcapital-alignment`. The prompt and reply limit may change there,
     and screens don't transfer between prompt designs (`SCRIPT_PROMPT_PROPOSAL_2026-10-27.md`, section 4.4).
   - **Exploratory only.**
3. **Haiku.** Under the same prompt and 8-token limit it would be expected to fail again. Re-admitting it means
   changing one of the two, which is a design change.
4. **The temperature-zero cells.** Opus and Luna probably have no t0 variant. Like the decisions-only model, they
   would then run no t0 cell.
5. **Budget per model,** with Opus 5.5's input price four times Haiku's and 40 times gpt-6-luna's.
