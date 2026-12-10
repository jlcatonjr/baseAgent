# Script-prompt battery, RNG-tool arm: results (27 October 2026)

*Exploratory. Not part of Experiment 1, never pooled with it or used in its analysis (Jim's D9 ruling, 27 October 2026).
Records: this folder (`summary.json`, `runs.jsonl`, `calls.jsonl.gz`, `ledger.jsonl.gz`, `run_info.json`). The
tool-off arm's results are in `../2026-10-27-tool-off/RESULTS.md`; the setup is the same apart from the tool.*

## What changed from the tool-off arm

**The prompt.** It adds one sentence: "You may call the tool rng_randint(a, b). It runs trader.cap('rng').randint(a, b)
on this trader's random stream and returns the result." The code, the inputs and the reply format are as before.

**The tool.** `rng_randint(a, b)` runs the trader's own `rng` capability, the same MT19937 substream and method the
ZI-C rule uses, after the strict checks in `augment/backends/tool_chat.py` and `script_prompt.rng_tool`.

**The requests.** Two sealed requests per decision: S1 offers the tool, with `max_tokens` 48 (a recorded deviation
from the 8-token standard); S2 returns the tool's result for the final answer, with `max_tokens` 8.

**Run.** Same models, frozen profiles, world, seeds and sizes as the tool-off run. $2.55 of a $5 cap, over 17,582
decision and market calls (each up to two requests). No reply reported reasoning, and no run was interrupted. A live smoke test ($0.02, 120 decisions) confirmed
that both providers accept the exchange before the full run (`../2026-10-27-tool-on-smoke/`).

## Results

### Markets: ZI-C rule, model alone, model with the tool (same five seeds)

| | Mean efficiency | Efficiency by run | Mean absolute price error | Trades per run |
|---|---|---|---|---|
| ZI-C rule | 0.955 | 0.941, 0.950, 0.949, 0.963, 0.972 | 11.3 | 42.6 |
| gpt-4o-mini, no tool | 0.960 | | 11.3 | 38.6 |
| gpt-4o-mini, with tool | 0.963 | 0.966, 0.968, 0.961, 0.954, 0.967 | 12.1 | 39.6 |
| gemini-3.1-flash-lite, no tool | 0.867 | | 21.5 | 46.8 |
| gemini-3.1-flash-lite, with tool | 0.950 | 0.948, 0.957, 0.939, 0.969, 0.939 | 12.2 | 42.0 |

Exact two-sided Mann–Whitney tests on the five run efficiencies:

| | Model with tool vs ZI-C | Model with tool vs model alone |
|---|---|---|
| gpt-4o-mini | U = 18, p = 0.31 | U = 14, p = 0.84 |
| gemini-3.1-flash-lite | U = 8, p = 0.42 | U = 25, p = 0.008 |

- **With the tool, both models' markets are indistinguishable from the ZI-C rule's** at this size.
- **The tool changes gemini's markets:** efficiency rises from 0.867 to 0.950, the price error halves, and the number
  of trades falls back to ZI-C's level. gpt-4o-mini's markets were already close to ZI-C without the tool.

### How the models used the tool

| | gpt-4o-mini | gemini-3.1-flash-lite |
|---|---|---|
| Called it (market decisions) | Every time | 96% (314 answers without it) |
| Called it with the script's bounds, `(0, len(opts) - 1)` | Markets 93%. Decision states by menu length: under 8 items 100/100, 8–14 items 98/100, 15–20 items 21/80, 21 items 0/320 | Every call |
| Answered the price it drew (`opts[result]`) | Markets 97%; decision states 441 of 592 | Markets 97%; decision states 460 of 591 |

- **gpt-4o-mini miscounts long menus.** It usually passes `len(opts) - 2` when a menu has 15 or more items, so it
  never draws the top index there. On short menus it uses the script's bounds.
- **Both models sometimes return a different price from the one they drew.** In the decision states this happens about
  a quarter of the time; in the markets, 3%. The decision states include the full 21-item ZI-U menu for every trader,
  and the markets do not.

### Decisions: closer to the uniform draw than without the tool

| | Claimed surplus, ZI-C menu (ZI: about 26.5) | Losing quotes, ZI-U menu (uniform: about half) |
|---|---|---|
| gpt-4o-mini, no tool | 20.9 | 37% |
| gpt-4o-mini, with tool | 29.4 | 47% |
| gemini-3.1-flash-lite, no tool | 10.9 | 8% |
| gemini-3.1-flash-lite, with tool | 28.8 | 42% |

### Reliability

- **gpt-4o-mini:** 115 requests (8 in decisions, 107 in markets, 1.3% of market calls) failed with HTTP 400 "Provider
  returned error", always on the second request, after the draw. Each is recorded as a draw with no quote. The error
  bodies were truncated, so the cause is not identified.
- **gemini-3.1-flash-lite:** 4 market turns with no quote, all infrastructure failures: an HTTP 429 and an HTTP 503 on
  the first request, and an HTTP 503 and a 60-second timeout on the second request after the draw.
- There are no retries, as in the tool-off run.

## How far this goes

- **Exploratory and small:** one world, 5 market runs per model, 10 calls per decision state. The tests were not
  preregistered.
- **Not comparable with Experiment 1's LLM arms** (different prompt; those arms are unread under D9). The comparisons
  are with the ZI-C rule and the tool-off arm, on the same seeds.
- **What it suggests:** given the rule's own code and its own random stream, both models reproduce ZI-C's market
  outcomes. Without the stream, gemini does not: its departures from a uniform draw (quotes at its own value) cost
  efficiency. The remaining gaps (gpt-4o-mini's miscounted bounds on long menus, answers that differ from the draw,
  gpt-4o-mini's S2 failures) are measurable at the decision level and small at the market level here.
