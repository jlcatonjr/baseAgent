# Writing a model

This guide builds a complete model step by step. It assumes you have run the [first model](../getting-started.md#a-first-model)
and read [Concepts](../concepts.md), which explains the pieces used here.

## The agent

Subclass [`Agent`](../api-reference/baseagent.md#agent). Call `super().__init__(aid, endowment)`, add the agent's state,
and implement `step()`. The base `step()` raises `NotImplementedError`, so every subclass that is scheduled must
override it.

Inside `step()`, the agent reaches the world only through `self.cap(name)`. Read and write its own state directly; reach
anything else through a capability the model granted.

## The model

Subclass [`Model`](../api-reference/baseagent.md#model) and call `super().__init__(seed=..., scheduler=...)`. Without a
scheduler, the model uses `RandomActivation`. In the constructor:

1. Build the world the model owns, such as a `Grid`.
2. Create each agent with no endowment, and place it on the grid.
3. Mint its capabilities, for example a `LocaleView` with `grid.locale_for(agent, ...)`, and wrap them in the narrow
   capability the agent needs.
4. Assign `agent.endowment = self.endow(...)`, then `self.add(agent)`.

The agent is placed before its view is used because a `LocaleView` reads the agent's position from the grid on every
call. Give each agent its own randomness with `self.rng_substream(key)`, never the model's `self.rng`. Designing the
capability in step 3 is the subject of [Designing capabilities](designing-capabilities.md).

## Schedulers

The model's `step()` hands the population and the model's RNG to the scheduler, then advances the tick counter.

| Scheduler | What one tick does |
|---|---|
| `RandomActivation` | Shuffles a copy of the population with the model's RNG and calls each agent's `step()`. |
| `SimultaneousActivation` | Calls every agent's `step()` in population order, then every agent's `advance()`. An agent without `advance()` is skipped in the second phase. |

Under `RandomActivation`, an agent that acts later in a tick sees the changes made by agents that acted earlier.
Under `SimultaneousActivation`, an agent that only *stages* its change in `step()` and commits it in `advance()`
decides from the previous tick's state. `SimultaneousActivation` does not draw from the model's RNG; `RandomActivation`
draws once per tick for the shuffle.

## Collect, data, run

- `collect(name, fn)` registers a metric. `fn` receives the model and returns one value.
- `run(n)` records every metric once before the first tick, then advances `n` ticks, recording after each. Each series
  therefore has `n + 1` values. `run` returns the model, so `Model(...).run(n)` chains.
- `step()` advances one tick and records after it, without the tick-0 baseline.
- `data(name)` returns the recorded series as a list.

## A complete model

Every cell of a 10 by 10 torus holds a voter with opinion 0 or 1. Each tick, a voter adopts the strict majority of its
eight neighbours' opinions and keeps its own on a tie. Its only capability is `poll`: a count of its neighbours'
opinions, from a view minted with `move_radius=0` (it may perceive but never move) and `expose=("opinion",)`.

`Voter` stages its new opinion in `step()` and commits it in `advance()`, the shape `SimultaneousActivation` expects.
`SequentialVoter` commits at once, for `RandomActivation`, which never calls `advance()`.

```python
--8<-- "docs_src/snippets/guides/majority_model.py"
```

Output:

```text
RandomActivation       ones by tick: [55, 72, 77, 79, 82, 84, 86]
SimultaneousActivation ones by tick: [55, 67, 80, 94, 99, 100, 100]
voter 0 holds: Endowment(poll)
```

Both runs start from the same 55 voters with opinion 1, because the opinions are drawn from the model's RNG during
construction, before any tick. After that they differ only in the scheduler. In this run, with this seed, the
simultaneous regime reaches consensus at tick 5; the sequential one has not by tick 6.

## Next

- [Designing capabilities](designing-capabilities.md): what to put in an endowment, and what to leave out.
- [Reproducibility](reproducibility.md): seeds, substreams and traces.
