Kevin,

Thanks for running the screens and the exploratory panel so quickly. We're happy to accept your proposal: keep
gpt-4o-mini, gemma-3-27b and Jev, add llama-3.3-70b-instruct, qwen3-30b-a3b-instruct-2507 and gemini-2.5-flash-lite,
and hold gpt-4.1-mini and gemma-3-12b in reserve, with no change to the prompts, parser or pass rule.

One caveat. The rule should not, as a rule, exclude thinking models that run under a structured-output fix, where the
endpoint constrains the answer to the legal option numbers. The battery suggests reasoning alone isn't enough:
gpt-5-nano, given 2,000 tokens but no constraint, reached only 0.874–0.936 on two seams (report #16 §4.1), below the
roughly 0.975 our screen requires. It also cost 9–126 times as much per decision as the other models. The constraint
is what would make such a model usable.

I'd register this as an exploratory condition with its own estimand, temperature 1 only, plus an unconstrained count
on the same panel, since the constrained screen alone would mostly test the token budget. It changes several spec
sections, so it needs your agreement.

I've written up an audit of the thinking-model claims against our battery:
[report #19](https://github.com/jlcatonjr/baseAgent/blob/main/Projects/LLMWorkflowReliabilityABM/19-thinking-outputs-and-the-experiment1-roster.md).
In brief:

- **No failure in the exploratory panel involved hidden thinking.** Haiku's 30 September preflight recorded none
  either. Haiku and mistral-small fail on visible step-by-step text cut off at 8 tokens, a different problem with a
  different fix. In the battery, a larger budget cured hidden reasoning (the 20 September canary), but under our
  strict parser it didn't cure llama-3.1-8b's visible openings (report #12). I'd say "visible reasoning" in the A8
  record.
- **The habit explains half the exploratory failures.** Four of the eight failing models opened with step-by-step
  text. The other four failed on format: out-of-range numbers, echoed option lines.
- **Gemini is the one thinking-model risk.** qwen3-14b's provider ignored reasoning-off on 30 September. I'd make
  gemini's reasoning-off a condition of entry, checked on every call, with gpt-4.1-mini as its fallback.
- **Pin the qwen slug exactly.** It must be the 2507 instruct build; the hybrid build would bring back qwen3-14b's
  problem.

I'll also add one per-call reasoning check and finer failure labels to the harness, for every model, in the same new
tag. With your screens now recorded, report #18 is due for release under its sealing terms. I'd like to release it
before spec v3.2 records the excluded models, if that suits you.

Report #19 quotes battery results; its header lists them for your A0 log. The three questions for you are in §9.

Best,
Jim
