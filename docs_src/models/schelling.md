# Schelling segregation

## The question

Agents of two kinds live on a grid. Each is content while the share of same-kind agents among its occupied neighbours
meets a threshold, and moves to a nearby empty cell otherwise. The question is whether a mild preference, a threshold
well below a majority, still sorts the whole population into strongly segregated clusters.

## How it works

The model (`models/schelling.py`) owns a toroidal `Grid`. It shuffles the cells, fills a share of them with agents and
assigns kinds. For each agent it mints a `LocaleView` with its perception radius, move radius and exposed attribute
(`kind`) fixed at mint, and wraps it in a `NeighbourCensus`. The agent receives the census, never the view.

The census answers only what the rule needs:

- `same_other_counts()` returns `(same, other)` integer counts. It calls the view's `tally("kind")`, so no neighbour
  object or facet reaches the agent.
- `empty_cells()` lists empty cells within the move radius.
- `move_to(cell)` moves the agent; the view refuses a cell outside its reach with `ValueError`.

**The agent's rule.** An agent with no occupied neighbours is content. Otherwise it is content when
`same / (same + other) >= threshold`. On its turn, an unhappy agent moves to a cell drawn at random, with its own `rng`,
from the census's empty cells. A happy agent does nothing.

**The schedule.** `RandomActivation`: every agent acts once per tick, in a fresh random order. After each tick the
model records two series: `segregation`, the mean same-kind share of occupied neighbours (agents with none are left
out), and `unhappy`, the number of unhappy agents. `run(n)` records tick 0 first, so each series has `n + 1` values.

## What each agent is granted

--8<-- "docs_src/models/_generated/schelling-grants.md"

## Parameters

--8<-- "docs_src/models/_generated/schelling-params.md"

## Run it

```python
--8<-- "docs_src/snippets/models/schelling.py"
```

Output (Python 3.11 and 3.12 print the same):

```text
agents: 720
segregation: tick 0 = 0.502, tick 40 = 0.907
unhappy:     tick 0 = 407, tick 40 = 0
agent 0 holds: Endowment(census, rng)
```

**Endo.js.** One command runs Schelling, Sugarscape and ZI traders on plain Node and writes their traces:

```bash
node ports/endojs/run.mjs
```

The Endo.js census also counts with `locale.tally("kind")` on a view minted with `expose: ["kind"]`.

**Other ports.**

```bash
bash ports/c/run.sh                                                    # C: builds and runs three models
clang++ -std=c++17 -O2 -Wall -Wextra -I ports/cpp/include ports/cpp/src/schelling.cpp -o schelling
./schelling schelling.trace.json                                       # C++
cd ports/rust && cargo run --release --bin schelling -- schelling.trace.json 42 60   # Rust
julia --project=ports/julia ports/julia/models/schelling.jl            # Julia
```

The ports use their own random generators, so their numbers are not expected to match Python's bit for bit.

## Results you can check

From the run above (`SchellingModel(width=30, height=30, seed=42).run(40)`, every other parameter at its default):

| Measure | Tick 0 | Tick 40 |
|---|---|---|
| `segregation` | 0.502 | 0.907 |
| `unhappy` | 407 | 0 |

The population is 720 agents.

## Limits

In Python the census is discipline, not a runtime boundary: the view sits in a private slot, which reflection can still
reach. The model file states this in its POLA leak ledger.

## Source

The question and the threshold rule follow Schelling (1971)<!-- cite:Schelling1971 -->. The torus, the random move
to an empty cell within a radius, and the schedule are this implementation's.

[Open Schelling in the explorer](../explorer/index.html#/models/schelling)

## References

--8<-- "docs_src/models/_generated/schelling-references.md"
