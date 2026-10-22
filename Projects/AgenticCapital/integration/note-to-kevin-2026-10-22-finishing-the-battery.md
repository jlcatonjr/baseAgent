# Note to Kevin, 22 October 2026: finishing Experiment 1's battery (gemini-3.1-flash-lite, and Gemma 4's endpoint)

Kevin,

Thank you, and congratulations on gpt-4o-mini and jev-1.13: both are complete, within budget. Here is what I recommend
for the rest.

## 1. gemini-3.1-flash-lite (v18, cohort 2): carry on as planned

Run the plan, `approve`, then the confirmatory runs, robustness, finer grid and reversed menu. Then run
`run_controls02.py --final` under v18, and `analyze`. Its reversed-menu result will probably carry the same
absolute-path block; commit it as a redacted copy under the same rule.

## 2. Gemma 4: move it to DeepInfra's fp8 endpoint (`deepinfra/fp8`). Don't use your own key at Crusoe

On my account this morning, under the runner's exact Gemma request (evidence:
`gemma4-endpoint-probe-2026-10-22.json` on this branch):

| Endpoint | Calls | Refused (HTTP 429) | Longest refusal streak | Reasoning tokens > 0, or reasoning fields |
|---|---|---|---|---|
| crusoe/bf16 (current) | 596 over 20 min | **117 (19.6%)**, in waves (47, 25, 12, 33 per 5 min) | 9 in a row | 0 |
| deepinfra/fp8 | 586 over 20 min | **0** | 0 | 0 |

That matches your screen's 18 of 80. Crusoe's pool is under load for this model, the same pattern gemini-2.5-flash-lite
showed. Every answered reply at both endpoints was clean under the harness's own reasoning test, and every reply was
usable.

**Why not your own key at Crusoe:**
- **Support:** OpenRouter doesn't document Crusoe as a bring-your-own-key provider.
- **Fallback:** by default it falls back to its shared pool, the one that's failing, when your key is rate-limited.
- **Cost:** OpenRouter would then report only its 5% fee as the call's cost, so the runner's allocation and 2e check
  would undercount.

So yes, it would need a harness change and a new cohort, and still might not cure the refusals.

**Why DeepInfra fp8 is the better change:**
- **Precision:** fp8 is the precision Part A's R2 rule sets for open-weights models. Crusoe's bf16 was admitted only
  under a named exception, so Gemma would then conform to the standard rather than be an exception to it.
- **Parameters:** DeepInfra accepts all eight standard parameters, so no deviation needs recording.

This changes your roster decision of 13 October, which named crusoe/bf16, so it's your call as PI.

**What it takes,** the same path we used for gemini:
- baseAgent 0.2.6, with Gemma's manifest entry at `deepinfra/fp8` and a fresh endpoint snapshot;
- configuration v19, for Gemma only, in its own environment with its own approval;
- a setup script for you;
- Gemma's screens from scratch in a new cohort. Its stopped screen (80 calls, $0.01) stays in the record.

Nothing else is touched. gemini continues on v18, and the finished models stay on v16.

If you agree, I'll build 0.2.6 and v19 straight away and send the setup script as before.

## 3. After the last paid run

- the one results PR from `exp1/t51-results` to `main`;
- the final analyses;
- checklist step 15, the close-out.

Best,
Jim
