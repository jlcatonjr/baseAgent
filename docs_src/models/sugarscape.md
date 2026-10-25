# Sugarscape

## The question

Agents with different vision and metabolism move over a landscape of regrowing sugar, harvest it, and starve when their
stock runs out. Seeded above what the landscape can support, does the population fall to a stable level, and how
unequal is the wealth of those who survive?

## How it works

The model (`models/sugarscape.py`, with the agent layer in `models/sugarscape_agents.py`) owns two things no agent
holds: the occupancy `Grid` and the `SugarField`, the per-cell sugar values and capacities. The default landscape has
two sugar peaks with concentric capacity rings. Each agent draws its vision, metabolism and starting sugar at
construction.

Each agent is endowed with a `SugarView` bound to itself and its vision:

- `look()` returns the agent's own cell and every unoccupied cell on the north, south, east and west rays within its
  vision, each as `(cell, sugar, distance)`.
- `move_to(cell)` accepts only the current cell or a cell on those rays within vision; anything else raises
  `ValueError` (since 1.1).
- `harvest()` collects all the sugar on the agent's current cell.

**The agent's rule (rule M).** Pick the candidate with the most sugar; among those, the nearest; break any remaining tie
with the agent's own `rng`. Move there, harvest everything, then pay metabolism. An agent whose sugar falls below zero
marks itself dead.

**The schedule.** Each tick the model:

1. regrows every cell toward its capacity by `growback` (rule G);
2. activates every agent once in a random order (`RandomActivation`), each applying rule M;
3. removes the dead agents from the grid and the population;
4. records `population` and `total_sugar`.

## What each agent is granted

--8<-- "docs_src/models/_generated/sugarscape-grants.md"

## Parameters

--8<-- "docs_src/models/_generated/sugarscape-params.md"

## Run it

```python
--8<-- "docs_src/snippets/models/sugarscape.py"
```

Output (Python 3.11 and 3.12 print the same):

```text
population: tick 0 = 400, tick 150 = 235, minimum = 235
Gini of surviving sugar: 0.363
agent holds: Endowment(rng, sugar)
```

**Endo.js.** One command runs Schelling, Sugarscape and ZI traders on plain Node and writes their traces:

```bash
node ports/endojs/run.mjs
```

**Other ports.**

```bash
bash ports/c/run.sh                                                    # C: builds and runs three models
clang++ -std=c++17 -O2 -Wall -Wextra -I ports/cpp/include ports/cpp/src/sugarscape.cpp -o sugarscape
./sugarscape sugarscape.trace.json                                     # C++
cd ports/rust && cargo run --release --bin sugarscape -- sugarscape.trace.json 42 150   # Rust
julia --project=ports/julia ports/julia/models/sugarscape.jl           # Julia
```

The ports use their own random generators, so their numbers are not expected to match Python's bit for bit.

## Results you can check

From the run above (`SugarscapeModel(n=400, width=50, height=50, seed=42).run(150)`, every other parameter at its
default):

| Measure | Value |
|---|---|
| Population at tick 0 | 400 |
| Population at tick 150 | 235 |
| Lowest population over the run | 235 |
| Gini coefficient of surviving agents' sugar at tick 150 | 0.363 |

`gini` is the ordered-sample Gini coefficient in `models/sugarscape.py`.

## Two goods

The same model class runs the two-good version with trade and reproduction when `exchange=True`. That version has its
own page: [Sugarscape with exchange (DGA)](sugarscape-exchange.md).

## Source

Epstein and Axtell (1996)<!-- cite:EpsteinAxtell1996 -->.

**One departure from the book's rule M, as restated.** Izquierdo et al. (2009)<!-- cite:Izquierdo2009Markov -->,
restating the book's rule M, have an agent die when its sugar "is not greater than zero", that is, at zero or below.
Every baseAgent port lets an agent with exactly zero sugar live, and kills it only below zero (Python
`models/sugarscape_agents.py`, Endo.js `sugarscape.mjs`, C, C++, Rust and Julia alike), so the ports agree with each
other but not with that restatement. The ports keep `< 0` (the operator's decision of 2026-10-23). This page has not checked the rule against the book's own
text.

[Open Sugarscape in the explorer](../explorer/index.html#/models/sugarscape)

## References

--8<-- "docs_src/models/_generated/sugarscape-references.md"
