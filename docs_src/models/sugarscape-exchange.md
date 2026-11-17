# Sugarscape with exchange (DGA)

## The question

Sugarscape's agents need two goods, sugar and spice, which grow on opposite corners of the landscape. Neighbours trade
one good for the other, agents that grow rich enough reproduce, and children inherit their parent's traits with
mutation. Read as a distributed genetic algorithm (DGA), the market is a search process: which prices emerge, and which
reproduction ratios, reservation targets and mutation rates does survival select?

## How it works

This is `SugarscapeModel` with `exchange=True` (`models/sugarscape.py`, agents and market in
`models/sugarscape_agents.py`). The examples here use the configuration the Endo.js port calls canonical:
`exchange=True, reproduction=True, herding=True, breeds="basic"`, with the default `decisions="rule"`.

**The world.** The model owns the grid, a two-good `SugarField` (sugar peaks north-east and south-west, spice peaks
north-west and south-east) and the `Market`. No agent holds the field or the market.

**The agent.** Each agent is endowed with a `ResourceView`: the `SugarView` reach (its own cell plus unoccupied cells on
the four rays within vision) reporting both goods, and `harvest_both()`. Two breeds exist:

- the Optimizer (`TwoGoodSugarAgent`) moves to the candidate that maximizes Cobb-Douglas welfare of its prospective
  holdings, weighted by its two metabolisms;
- the Basic (`BasicTwoGoodAgent`) moves by a CES valuation weighted by its heritable target ratio `gamma`.

Ties go to the nearest cell, then to the agent's `rng`. The agent's own `step()` only moves and harvests.

**The schedule.** Each tick the model:

1. regrows both goods (rule G);
2. activates every agent once in a random order: move and harvest;
3. runs the market: in a random order, each agent not yet traded this tick picks one untraded von Neumann neighbour.
   The pair trades unit by unit: one sugar for `price` spice, at the geometric mean of the two reservation prices, as
   long as that price lies strictly between them and both sides can pay. A Basic also stops at its target ratio;
4. herding: each herder copies traits from the fittest neighbour it has met, at the crossover rate;
5. charges metabolism in both goods. An agent dies if either good goes below zero;
6. removes the dead;
7. reproduction: an agent holding more than `theta` times its initial endowment of both goods, with an empty von
   Neumann cell, places a child there. The child gets half of each reproduction criterion, debited from the parent,
   and the parent's traits with mutation;
8. records the series, among them `population`, `average_price` (the geometric mean of the tick's trade prices),
   `births` and `mean_r` (the mean mutation rate).

Each child gets the same endowment as a first-generation agent: a `ResourceView` and its own `rng` substream.

## What each agent is granted

--8<-- "docs_src/models/_generated/sugarscape-exchange-grants.md"

## Parameters

--8<-- "docs_src/models/_generated/sugarscape-exchange-params.md"

## Run it

```python
--8<-- "docs_src/snippets/models/sugarscape-exchange.py"
```

Output (Python 3.11 and 3.12 print the same):

```text
population: tick 0 = 400, tick 150 = 1875
births: 14933
mean_r: tick 0 = 0.0626, tick 150 = 0.0366
geometric-mean price, last 15 ticks: 0.359
agent holds: Endowment(resource, rng)
```

**Endo.js.** The port is `ports/endojs/models/sugarscape_exchange.mjs`. It runs live in the browser viewer. Serve the
repository root and choose **Sugarscape + Exchange (DGA)** with **Endo.js (live)**:

```bash
python3 -m http.server        # in the repo root, then open http://localhost:8000/viz/
node viz/check_dga.mjs        # checks the Endo.js port against the Python source of record
```

**Other ports** (from `viz/docs/dga-integration.md`; each writes a trace):

```bash
clang -std=c11 -O2 -I ports/c ports/c/dga.c ports/c/core/ba_core.c ports/c/core/ba_trace.c -lm -o ports/c/build/dga && ports/c/build/dga
clang++ -std=c++17 -O2 -I ports/cpp/include ports/cpp/src/dga.cpp -o ports/cpp/build/dga && ports/cpp/build/dga
cargo build --release --offline --manifest-path ports/rust/Cargo.toml --bin dga && ports/rust/target/release/dga
bash ports/julia/install-julia.sh   # once
ports/julia/dga.sh
```

The ports use their own random generators, so they match Python in qualitative bands, not number for number.

## Results you can check

From the run above (`SugarscapeModel(n=400, seed=42, exchange=True, reproduction=True, breeds="basic",
herding=True).run(150)`, every other parameter at its default):

| Measure | Value |
|---|---|
| Population at tick 0 | 400 |
| Population at tick 150 | 1875 |
| Births over 150 ticks | 14933 |
| `mean_r` at tick 0 | 0.0626 |
| `mean_r` at tick 150 | 0.0366 |
| Geometric mean of `average_price` over ticks 136 to 150, skipping ticks without trades (spice per sugar) | 0.359 |

The price is not pinned to 1. The model treats it as an outcome of the market and of selection; the test suite checks
that it is stable across seeds, not that it takes a set value.

## Background

The design, the breed pseudocode and the experiments are in the
[repository](https://github.com/jlcatonjr/baseAgent)'s Distributed Genetic Algorithms project (`DistributedGeneticAlgorithms`).
<!-- source: Projects/DistributedGeneticAlgorithms/00-README.md -->

## Source

Epstein and Axtell (1996)<!-- cite:EpsteinAxtell1996 -->, chapter 4, for the two-good landscape and the welfare function.
The trade rule is adapted from the book's rule T: here each agent trades with one untraded neighbour, a fixed unit at a
time. The breeds, reproduction, mutation and herding, and the reading as a distributed genetic algorithm, are this
project's design (see Background).

[Open the DGA in the explorer](../explorer/index.html#/models/dga)

## References

--8<-- "docs_src/models/_generated/sugarscape-exchange-references.md"
