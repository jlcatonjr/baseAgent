# Amendment to Experiment 1, Part A: the run-level reasoning rule (draft, 22 October 2026)

**Status:** DRAFT, for Kevin Vallier (PI) and James Caton. Kevin decided the rule on 22 October 2026, and Jim supports
it; this text records it in the specification. It takes effect with configuration v20 (baseAgent 0.2.7), whose approval
file names both. **Applies to:** gemini-3.1-flash-lite from its cohort 3 (v20). Every other model keeps the present rule
under its own configuration: gpt-4o-mini and jev-1.13 are complete on v16, and Gemma 4 31B runs on v19 (baseAgent 0.2.6),
as Kevin chose. A model can be moved to the rule by its own configuration and approval.

## 1. Why

gemini-3.1-flash-lite's lowest thinking level is "minimal", not off. In its v18 cohort-2 confirmatory runs, one reply
reported 2 reasoning tokens (run LT-B seed 510014, request 1764), in 117,213 attempts and after 79,430 pilot attempts with
none. Under the present rule that one reply halted the model directory. At that rate the remaining confirmatory runs
would very likely meet more such replies, so the model could not finish under the present rule.

## 2. The present text (Part A)

> **The reasoning check** (decided 3 October; in the harness from `harness-a12-v3`). Every chat reply records its
> finish reason and whether it carried reasoning. A reply that shows reasoning (reasoning present, reasoning tokens
> above zero, or a count its provider reports left unreported) never reaches the market, and it halts the model's
> directory (`reasoning-breach`); …

## 3. The amended text

> **The reasoning check** (decided 3 October; in the harness from `harness-a12-v3`; **the run-level rule decided
> 22 October 2026, in the harness from baseAgent 0.2.7**). Every chat reply records its finish reason and whether it
> carried reasoning. A reply that shows reasoning (reasoning present, reasoning tokens above zero, or a count its
> provider reports left unreported) never reaches the market.
>
> - **In a screen or a diagnostic record** it halts the model's directory (`reasoning-breach`), as before.
> - **In a market run** (pilot, confirmatory, robustness, finer grid, extensions) under a configuration pinned to
>   baseAgent 0.2.7 or later, it stops that run only:
>   - the run's journal is kept, set aside and marked as reasoning, and never published or analysed;
>   - the case is counted with its cohort, cell, phase and seed;
>   - a fresh run is made on the **same seed**, so the pre-registered seed list is unchanged.
> - **The cap:** the whole model directory halts (`reasoning-breach`) when a cell's set-aside runs, in one cohort and
>   phase, exceed **5%** of that cell's planned runs; the run that crosses the cap is counted and set aside first. A
>   cell's planned runs are its seeds in the stage's seed list (for the confirmatory runs, the approved plan's, passed
>   whole on every resume). A run made outside a stage, with no planned size known, halts the directory at its first
>   set-aside.
>
> Every analysed run is therefore free of reasoning throughout.

## 4. Reporting

1. **Counts.** The report states, per model, cohort, phase and cell, the number of runs set aside, beside the cell's
   planned runs. The tool `experiments/harness/t51_reasoning_set_asides.py` produces the counts from the model
   directory.
2. **Triggers.** For each set-aside run the same tool names the triggering call: its decision context (period, turn,
   trader, book type, number of options), its prompt, and the reported reasoning tokens. The report examines what
   triggers reasoning. The prompt text (the tool's `--prompts`) shows the market state of a live seed, so it stays on the
   operator's machine: only counts, contexts and hashes leave it.
3. **Sensitivity.** Setting aside whole runs selects runs on an event that may be related to the market's state, for
   example harder decisions. The confirmatory analysis is on the runs as defined above; a sensitivity analysis adds
   the set-aside runs' completed periods, so the selection's effect can be judged. At the rate observed (one reasoning reply in 117,213
   confirmatory attempts, across 71 published runs), the effect is expected to be small, and the report says how small.

## 5. gemini-3.1-flash-lite's cohort 2

The reasoning reply halted cohort 2 under the present rule. Its records stay in the record as cohort 2, including the
pilot (79,430 attempts, none reasoning) and the 71 published confirmatory runs ($30.36 recorded), and they are described, not analysed
confirmatorily. A plan is never shrunk or completed after the fact from another cohort's runs (Parts B to D). Cohort 3,
under v20, starts afresh: both screens, the pilot, a new prospective plan, then the confirmatory runs and the rest of
Part B.

## 6. Approval

- **Kevin Vallier, PI:** the rule, the same-seed rerun, the 5% cap, Gemma 4 staying on the present rule, and the reporting
  above (his reply of 22 October 2026).
- **James Caton:** supports the rule (22 October 2026), and approved Kevin's remaining work in advance.

The configuration v20 approval file (`plan/T5-1-APPROVED-v20.json`) binds the code that implements this rule.
