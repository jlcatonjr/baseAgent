# Script-prompt battery, tool-off arm: results (27 October 2026)

*Exploratory. Not part of Experiment 1, never pooled with it or used in its analysis (Jim's D9 ruling, 27 October 2026).
Records: this folder (`summary.json`, `runs.jsonl`, `calls.jsonl.gz`, `ledger.jsonl.gz`, `run_info.json`).*

## What was run

**The prompt.** The code a ZI trader runs to choose its quote (`ZIC.quote`, with its random draw unchanged), the
payoff function, the trader's role, value and menu, and the request "Reply with ONLY the price `quote(trader)`
returns: one of `trader.menu`." No persona, no market rules, no book. Examples are in `../../golden/`.

**The models.** gpt-4o-mini and gemini-3.1-flash-lite, each through baseAgent's sealed OpenRouter backend with its
frozen core profile from the uniformity manifest: provider pinned, temperature 1, `max_tokens` 8, reasoning off for
gemini, one seed per call.

**The world.** Experiment 1's symmetric world (15 buyers valued 110 down to 12, 15 sellers costing 10 up to 108, the
grid 10–110 in steps of 5). Competitive equilibrium: price 60, 8 units per period.

**Parts:**
- **Decisions:** every trader with its ZI-C menu and with the ZI-U menu, 10 calls each, giving 600 calls per model.
- **Markets:** 5 `kevin_cda` runs per model (seeds 910001–910005; 5 periods of up to 20 turns, quiescence 8). All 30
  traders are the model, on ZI-C menus.
- **Controls:** the ZI-C rule on the same 5 seeds.

**Spend and reliability.** $0.66 of the $5 cap, over 15,892 calls. Usable replies: 1,199 of 1,200 decisions, and
14,682 of 14,692 market calls (10 unusable, each recorded as no quote: 9 transport errors, 1 off-menu price). No reply, in either part, reported reasoning.

## Results

### Decisions: is the model's price a uniform draw from the menu?

With a ZI-C menu (it cannot lose), each model's claimed surplus per quote against the uniform draw's expectation:

| Model | Buyers: model vs ZI | Sellers: model vs ZI | Quotes within 5 of own value |
|---|---|---|---|
| gpt-4o-mini | 26.8 vs 26.5 | 14.9 vs 26.5 | 13% buyers, 17% sellers |
| gemini-3.1-flash-lite | 9.3 vs 26.5 | 12.5 vs 26.5 | 54% buyers, 51% sellers |

With the ZI-U menu (10–110 for everyone, so a quote can lose), the share of losing quotes against the uniform draw's
expectation, which is close to one half:

| Model | Buyers | Sellers | Claimed surplus (ZI ≈ 1) |
|---|---|---|---|
| gpt-4o-mini | 44% | 30% | 8.2 buyers, −5.1 sellers |
| gemini-3.1-flash-lite | 9% | 7% | 9.9 buyers, 15.2 sellers |

Neither model draws uniformly. Their replies cluster on a few prices (`summary.json`). The two models depart from the
uniform draw in different ways:

- **gemini-3.1-flash-lite** mostly avoids losing prices even when the menu offers them. With a no-loss menu it quotes
  at or next to its own value about half the time, which claims little surplus.
- **gpt-4o-mini** is close to the uniform draw for buyers with a no-loss menu. On the unconstrained menu it often
  quotes at a loss, more often than gemini but less often than a uniform draw would.

### Markets: efficiency and prices against the ZI-C rule on the same seeds

| | Efficiency by run | Mean | Trades per run (mean) | Mean absolute price error |
|---|---|---|---|---|
| ZI-C rule | 0.941, 0.950, 0.949, 0.963, 0.972 | 0.955 | 42.6 | 11.3 |
| gpt-4o-mini | 0.959, 0.959, 0.967, 0.986, 0.930 | 0.960 | 38.6 | 11.3 |
| gemini-3.1-flash-lite | 0.848, 0.888, 0.827, 0.905, 0.869 | 0.867 | 46.8 | 21.5 |

- **gpt-4o-mini** markets are indistinguishable from the ZI-C rule's at this size: exact two-sided Mann–Whitney on the
  five run efficiencies, U = 15, p = 0.69.
- **gemini-3.1-flash-lite** markets are less efficient than every ZI-C control run: U = 0, p = 0.008, the smallest
  p-value possible with 5 runs against 5. They also make more trades than the 40 competitive units over 5 periods,
  and their prices sit further from the competitive price. That fits its decisions: quotes at or near own value let
  traders whose value or cost lies outside the competitive range trade, which costs efficiency.

## How far this goes

- **Exploratory and small:** one world, 5 market runs per model, 10 calls per decision state. The tests were not
  preregistered.
- **Not comparable with Experiment 1's LLM arms.** The prompt is different (no rules, no book, no Tier B
  consequences), and those arms are unread under D9. The comparison here is only with the ZI-C rule, run and drawn
  the same way.
- **The tool-off arm only.** The model was asked for the script's output with no random-number tool, so it could only
  imitate the draw. The RNG-tool arm (built and tested; `@security` PASS for one paid run, logged 27 October 2026 in the main
  checkout's `references/security-decisions.log.csv`, pending its log PR) was run the same day: see
  `../2026-10-27-tool-on/RESULTS.md`.
- **Temperature 1, frozen profiles, no reasoning:** the uniformity standard, not each model's best configuration.
- **No retries.** The 9 transport failures (timeouts and one connection reset) count as no quote. Experiment 1's
  decider retries infrastructure failures; this battery does not. At 9 in 14,692 market calls, the effect is negligible.
