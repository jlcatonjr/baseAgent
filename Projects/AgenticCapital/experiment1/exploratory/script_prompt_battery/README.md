# Script-prompt battery (exploratory)

The basic script prompt: the code a non-LLM trader runs to choose its quote (Experiment 1's ZI-C and ZI-U rule,
`ZIC.quote` in `baseagent/markets/cda/strategies.py`), with its draw unchanged, the inputs that code reads, and the payoff
function (`ZITrader._settle`). The model runs the script; the reply is the price it returns, checked against the menu
(`classify_price`). An optional RNG tool (`tool=True`) lets the model call `rng_randint(a, b)`, which runs the trader's
own `rng` capability exactly as the rule does (`rng_tool`).

- `script_prompt.py` renders a prompt from the installed source under three declared transformations (T1, T3, T4, asserted).
  `python3 -I script_prompt.py <repo root> --golden golden` regenerates the examples.
- `golden/` holds rendered prompts for symmetric-world traders (ZI-C buyers and sellers; a ZI-U buyer; one with the tool on).

**Status (27 October 2026): no model has been called.** This folder is not part of Experiment 1's registered design,
code identity or results, and its records are never pooled with Experiment 1's. Kevin's decision: Experiment 1 v1.0
keeps the prose design, and the script design is for the next experiment and the core market. The battery moves to the
alignment branch (`BRANCH_PLAN.md`). Jim's decisions: both gpt-4o-mini and gemini-3.1-flash-lite, the small size, a $5
cap. It is built and tested offline first; the paid run waits for Jim's go, with the D9 question (integration plan,
`PLAN.md:23`) put to him at that point. See `integration/zi-template-conformity-2026-10-27/CONFORMITY_PLAN.md`.

## D9 ruling (Jim, 27 October 2026, in session)

The script-prompt battery is new exploratory data outside Experiment 1's LLM-arm records. D9 does not cover it. It is
never pooled with Experiment 1 or used in its analysis.

## Runs

- `records/2026-10-27-tool-off/`: the tool-off arm, gpt-4o-mini and gemini-3.1-flash-lite (frozen core profiles),
  600 decision calls and 5 market runs per model, cap $5, on Jim's go of 27 October 2026.
