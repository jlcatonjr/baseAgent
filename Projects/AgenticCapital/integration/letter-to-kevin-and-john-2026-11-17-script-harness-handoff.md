**Subject:** Experiment 2's agent harness is on `main`, and the design decisions that are yours

Kevin, John,

The framework part of Experiment 2 is done and on `main` (commit `47c19c58`, 17 November). I'm handing it to you
with the design decisions that are Kevin's, in the attached memo.

## What is on `main`

- **The script harness** (`augment/script/`). An LLM-augmented agent no longer gets hand-written prose. It gets its
  decision rule's own source code, extracted from the code that runs; the values that code reads at that moment; the
  payoff code where the model defines one; and the answers the code may return. That is a *script card*. Every reply
  is checked against the card's legal set, and an unusable reply is never replaced by the rule's draw.
- **Five seams,** each a standard ABM decision rule with its card:
  - `cda.zi`: the ZI-C / ZI-U quote under `kevin_cda`, the core of Experiment 2;
  - `zi.quote`: the `ZIMarketModel` template, with `ZITrader._settle`;
  - `schelling.relocate`, `sugarscape.rule_m` and `axtell.firm`.
- **The plain models stay the base.** A plain run, or a prose LLM run, never imports the harness. The Python ZI
  traders and CDA (`baseagent/markets/zi_traders.py`, `baseagent/markets/cda/`) and the C, C++, Rust, Julia,
  Endo.js and Wasm ports are unchanged in behaviour. CI checks that a trader following the `cda.zi` card reproduces
  each port's run.
- **Docs:** the guide `docs_src/guides/script-harness.md` and the contract `docs/specs/script-card.spec.md`. The
  guide's card, seam reference and example are imported from the repository and tested, so they can't drift from the
  code. `Projects/AgenticCapital/integration/agent-script-harness-2026-11-16/EXPERIMENT2_HARNESS.md` lists what the
  framework provides for Experiment 2 and what registration still decides.

The harness is marked experimental: its names may change until `STABILITY.md` lists them as public. It is on `main`
only, in no release yet; v1.1.0 predates it.

## Trying it (offline: no model call, no key, no spend)

In your baseAgent checkout, with Python 3.11 or later. If you set up `.venv` for the results app, activate it and
skip the `venv` line:

```bash
git switch main && git pull
python3.11 -m venv .venv && . .venv/bin/activate
pip install -e .
python -m augment.script list                          # the five seams and their template hashes
python -m augment.script render cda.zi zic_buyer_33    # the card a ZI-C buyer with value 33 sees
python docs_src/snippets/guides/script_mode.py         # a market in script mode with an offline stand-in model
python -m augment.script check                         # every card against its golden file
```

The third command prints a card hash, then `562 0`: 562 decisions read from the cards, and no unusable replies. To
run the harness tests too: `pip install pytest`, then `python -m pytest tests/test_script_seams.py`.

## What it shows, and what it doesn't

A test model that runs the card's code on the card's inputs reproduces the plain ZI-C and ZI-U runs exactly under
`kevin_cda`. So the code and inputs on the card are sufficient and correct. That says nothing about how a real model
reads the wording, or how well it reads code; under a script arm, that is part of what is measured.

Three limits:

- Script mode is refused where the card wouldn't show the code that runs: `CDAMarketModel(institution="harness")`
  and two-good Sugarscape.
- `axtell.firm`'s script mode is Python only: the ports aren't draw-identical to Python there.
- Aligned draws (common random numbers) are tested per decision, not yet over whole runs.

## The decisions that are yours, Kevin

The attached memo (`memo-to-kevin-2026-11-17-experiment2-decisions.md`) sets out 19 science decisions (items X1–X20)
and 3 engineering ones of mine, for information. No option is recommended for the science
items, and nothing is decided for you by default. One line per item id is enough; "defer" with a reason is a valid
answer. There's no deadline.

What waits on your answers:

- the Experiment 2 identity pins (P02);
- the production driver (P03);
- the tool arm (P11), which runs only if X4a registers one.

The pin machinery is built and reviewed, and goes to `main` with the next promotion. No paid run happens before
registration, the D26 approval and my go.

Two of your 27 October decisions carry over: the reply is a price checked against the menu, and Experiment 1 keeps
the prose design. Experiment 1's pins, tag and code identity are unchanged; a check that compares them with the v20
and v22 release wheels passes. Script-prompt runs are never pooled with prose-prompt runs.

John: nothing is needed from you; this is for the record, and comments on the analysis items (X13–X17) are welcome.

None of this was written from Experiment 1's LLM-arm results, and no results file was read.

If a command doesn't run, send me the last few lines it printed.

Best,
Jim
