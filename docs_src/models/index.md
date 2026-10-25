# Models

baseAgent ships six models. Each is a plain agent-based model built on the public core: the model owns the world (a
grid, a resource field, an order book or a firm registry) and endows each agent with a narrow capability onto it plus a
private random stream. No agent holds a reference to the model.

| Model | Question it asks | Agents, and what each is granted | Where it runs | Explorer |
|---|---|---|---|---|
| [Schelling segregation](schelling.md) | Does a mild preference for same-kind neighbours produce strong segregation? | `SchellingAgent`: `census` (neighbour kind counts, nearby empty cells, move) and `rng` | Python; Endo.js; C, C++, Rust, Julia | [Models: schelling](../explorer/index.html#/models/schelling) |
| [Sugarscape](sugarscape.md) | Does a population seeded above what the landscape supports fall to a plateau, with unequal wealth? | `SugarAgent`: `sugar` (look, move and harvest within its vision) and `rng` | Python; Endo.js; C, C++, Rust, Julia | [Models: sugarscape](../explorer/index.html#/models/sugarscape) |
| [Sugarscape with exchange (DGA)](sugarscape-exchange.md) | With two goods, bilateral trade and reproduction, what prices and traits does the market select? | `TwoGoodSugarAgent` / `BasicTwoGoodAgent`: `resource` (two-good look, move, harvest) and `rng`; the market stays with the model | Python; Endo.js; C, C++, Rust, Julia | [Models: dga](../explorer/index.html#/models/dga) |
| [Zero-intelligence traders](zi-traders.md) | Can traders who post random, budget-constrained prices reach high allocative efficiency? | `ZITrader`: `market` (post, best bid and ask, own fill) and `rng`; its valuation is private state | Python; Endo.js; C, C++, Rust, Julia | [Models: zi](../explorer/index.html#/models/zi) |
| [CDA market](cda-market.md) | How do efficiency and prices change with the institution and the trading strategy? | `ZITrader` or `CDATrader`: `market` and `rng`; ZIP and GD traders also get `feed`; an information treatment may add views | Python; the v15 market in Endo.js, C, C++, Rust, Julia | none |
| [Axtell firms](axtell-firms.md) | Do firms form, grow and decline when output has increasing returns and is shared equally? | `AxtellAgent`: `firm` (candidate firms, their aggregate conditions, commit) and `rng` | Python; Endo.js; C, C++, Rust, Julia | [Models: axtell](../explorer/index.html#/models/axtell) |

The CDA market has no view in the explorer.

## What every model page has

1. The question the model asks.
2. How it works: the agent's rule and the schedule, taken from the model's code.
3. What each agent is granted (a table generated from the code).
4. Parameters (a table generated from the constructor).
5. How to run it: a Python example with its real output, and the commands for the other ports.
6. Results you can check, with the exact settings that produced them.
7. The source of the model.

## Optional LLM agents

Schelling, Sugarscape, ZI traders, the CDA market and Axtell firms each have an opt-in LLM agent class. It holds one more
capability, `model`, granted by a capability manager. With `llm_agents` set and no backend, each model refuses to run
rather than run plain agents in their place; the CDA market's `llm_access="external"` mode is the exception, because
there the authority root that built the model grants the handles. The examples on these pages use plain agents only.
