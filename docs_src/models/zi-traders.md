# Zero-intelligence traders

## The question

Traders in a continuous double auction post random prices. The only constraint is a no-loss rule: a buyer never bids
above its redemption value and a seller never asks below its cost. Can such traders still reach high allocative
efficiency, with prices near the competitive equilibrium? If they can, the market institution, not the traders' rationality,
accounts for most of the efficiency (Gode and Sunder 1993<!-- cite:gode1993allocative -->).

## How it works

The module is `baseagent/markets/zi_traders.py`.

**The market.** The model owns a `Market`, an order book with one standing bid and one standing ask. A new bid that
meets or crosses the standing ask trades at the ask; a new ask that meets or crosses the standing bid trades at the bid.
A trade fills both sides and clears the book. An order that does not cross replaces the standing one only if it
improves it. The market records prices and which traders were filled; it never learns a valuation.

**The schedule of values.** `make_schedule()` builds 20 buyers with values 200, 190, ..., 10 and 20 sellers with costs
10, 20, ..., 200. Its docstring gives the competitive equilibrium: quantity 10, price 105, and a maximum surplus of 1000
per period.

**The agent.** A `ZITrader` holds its role and its valuation as private state, and reaches the market only through a
`MarketHandle` bound to itself: post a bid or ask, read the best bid and ask prices, read the price ceiling, and check
whether it has been filled. It cannot read the book, other traders or their valuations.

**The agent's rule.** A trader that has already traded this period does nothing. If its standing order was filled by
someone else's order, it books the surplus. Otherwise a buyer bids a uniform random integer in `[1, value]`, and a
seller asks a uniform random integer in `[cost, ceiling]`, using its own `rng`.

**The schedule.** `RandomActivation`. A trading period repeats ticks, each activating every trader once in a random
order, until no trade has occurred for a set number of ticks and the book is empty, or a tick limit is reached.
`run_simulation(seed, periods)` runs that many periods and returns efficiency (realized over maximum surplus) and price
statistics.

## What each agent is granted

--8<-- "docs_src/models/_generated/zi-traders-grants.md"

## Parameters

--8<-- "docs_src/models/_generated/zi-traders-params.md"

## Run it

```python
--8<-- "docs_src/snippets/models/zi-traders.py"
```

Output (Python 3.11 and 3.12 print the same):

```text
CE price = 105.0, CE quantity = 10
efficiency = 0.9516
mean price (all trades) = 102.06
mean trades per period = 11.24
trader 0 holds: Endowment(market, rng)
```

The module also runs as a script: `python3 -m baseagent.markets.zi_traders`.

**Endo.js.** One command runs Schelling, Sugarscape and ZI traders on plain Node and writes their traces:

```bash
node ports/endojs/run.mjs
```

**Other ports.**

```bash
bash ports/c/run.sh                                                    # C: builds and runs three models
clang++ -std=c++17 -O2 -Wall -Wextra -I ports/cpp/include ports/cpp/src/zi_traders.cpp -o zi_traders
./zi_traders zi_traders.trace.json                                     # C++
cd ports/rust && cargo run --release --bin zi_traders -- zi_traders.trace.json 0 25   # Rust
julia --project=ports/julia ports/julia/models/zi_traders.jl           # Julia
```

The ports use their own random generators, so their numbers are not expected to match Python's bit for bit.

## Results you can check

From the run above (`run_simulation(seed=0, periods=25)`):

| Measure | Value |
|---|---|
| Competitive-equilibrium price | 105.0 |
| Competitive-equilibrium quantity | 10 |
| Allocative efficiency over 25 periods | 0.9516 |
| Mean price of all trades | 102.06 |
| Mean trades per period | 11.24 |

## Related

The [CDA market](cda-market.md) generalizes this model to other schedules, institutions and strategies. With the same
schedule, ZI-C traders and seed, its `harness` institution reproduces these transactions exactly.

## Source

Gode and Sunder (1993)<!-- cite:gode1993allocative -->.

[Open ZI traders in the explorer](../explorer/index.html#/models/zi)

## References

--8<-- "docs_src/models/_generated/zi-traders-references.md"
