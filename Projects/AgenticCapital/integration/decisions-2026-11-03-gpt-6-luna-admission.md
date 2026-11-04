# Decisions of 3 November 2026: GPT-6 Luna added to Experiment 1

**Record of approvals for framework 0.2.8 and configuration v21.** Jim Caton reported Kevin's and John's approvals in a
Claude Code session (baseagent-5c) on 3 November 2026 and gave his own there. Their words are quoted verbatim where
the session has them. The emails themselves aren't in the repository; Jim keeps them.

## What was proposed

Kevin Vallier (PI) proposed on 26 October 2026 (`kevin-proposal-2026-10-26-gpt-6-luna.md`, branch
`agentic-capital-exp1-luna-proposal`) that OpenAI's `openai/gpt-6-luna`, run with reasoning effort `"none"`, be added
to Experiment 1 as a chat model, under the same prompts, parser, screens, decision rules and frozen analysis as the
others. His email to Jim of 3 November 2026 restated it, with his capped probe of 2 November (240 of 240 replies usable
at the study's 8-token limit, no reasoning reported). His check of 3 November found that OpenRouter serves no Luna
endpoint that accepts `temperature`.

## The approvals

| Who | Channel and date | What | Words |
|---|---|---|---|
| Kevin Vallier (PI) | Email to Jim, 3 November 2026 | The addition; framework 0.2.8 and configuration v21; Luna runs at OpenAI's documented default temperature (1) as a provider-fixed value, with no temperature-zero cells | *"Agreed, with the temperature caveat. Please go ahead with 0.2.8 and v21, and tell me when you need my approval file."* |
| John Schuler | Email, reported by Jim on 3 November 2026 | That Luna with reasoning off is outside Part A item 17's exclusion of thinking models (the reading Kevin accepted for gemini-3.1-flash-lite on 21 October), and the addition | Reported by Jim: *"John agreed via email."* |
| Jim Caton | This session, 3 November 2026 | Every proposal of Kevin's; the provider-fixed rows and the policy re-pin they need (0.2.8) | *"I accept all of Kevin's proposals."* |

## What the decisions cover

The questions in Kevin's proposal of 26 October, as now decided:

1. **The harness.** Luna enters the uniformity manifest with reasoning sent as `{"effort": "none"}`, pinned to OpenAI's
   endpoint with no fallbacks, with a seed (`call-identity-v1-int31`). Framework 0.2.8, cut from the `v0.2.7` tag.
2. **Sampling.** Luna's OpenAI endpoint takes no `temperature`, `top_p` or penalties. Each is recorded as a
   `provider_fixed` value equal to the standard (temperature 1, `top_p` 1 and penalties 0, OpenAI's documented
   defaults; `top_k` and `min_p` 0, the absent-sampler rule of AC-G1b).
3. **Temperature zero.** Luna runs no temperature-zero cells. Its contrasts are reported as not checked at T=0.
4. **Registration and disclosure.** Luna was chosen after the four models' results were seen. The reasons are the
   model's currency and the format check, not those results, and it runs under the same frozen rules. It gets its own
   amendment, configuration (v21), approval file and integrity-record entry, as Gemma 4 31B and gemini-3.1-flash-lite
   did. The paper reports it as an added model chosen after the first results, with that reason.
5. **Item 17.** Luna with reasoning off, checked on every call by the run-level reasoning rule (0.2.7), is not a
   thinking model for Experiment 1's purposes (John and Kevin).

Jim's further decisions in the same session (3 November 2026, chosen from options put to him):

6. **Spend cap:** $150 for Luna's whole package (screens, comparator block, main runs, diagnostics), against an estimate
   of about $63 at OpenAI's standard price.
7. **Timing:** Luna runs before version 1.0 of the paper, which reports it as an added model.
8. **Endpoint:** OpenAI's standard endpoint (`openai`, $0.10 / $0.50 per million input / output tokens), the one Kevin
   probed; not `openai/flex`.
9. **Price tiers:** every Luna endpoint lists a higher tier for prompts over 272,000 tokens. 0.2.8 checks the tiers,
   prices every call at the base rate, and refuses any call whose prompt could reach the tier.
10. **The flex and fast tiers:** OpenRouter's receipt can't tell them from the standard endpoint. Record and reconcile:
    costs are recorded per call and checked against the standard rate in the cost report after the screens; no new halt.
11. **The model alias:** a change of the dated model behind `openai/gpt-6-luna` (now `openai/gpt-6-luna-20260922`) is
    blocking drift before each stage.

## What follows

- 0.2.8 on `release/0.2.8-luna`: reviewed, signed tag, offline wheel and recorded hash (Jim).
- v21 on `main`: configuration, runner option, results folder and Kevin's environment checklist.
- Kevin: the environment and preflight; then his approval file for v21 (the `@security` clearance for the operator
  scope is `exp1-luna-v21-execution`); then the bound preflight, the comparator block and the core screen. (Corrected
  3 November: the comparator block and screens come after the approval file, as in the hand-off note.) The rest of the
  campaign is Kevin's: `decisions-2026-11-03-kevin-autonomy-exp1.md`.

Plan: `tmp/by-week/2026-W45/luna-0.2.8-v21-2026-11-03.plan.md`.
