# Getting started

## Install

baseAgent requires Python 3.11 or later and has **no runtime dependencies** (standard library only). It is not on PyPI.
Install from a checkout:

```bash
git clone https://github.com/jlcatonjr/baseAgent.git
cd baseAgent
python3 -m venv .venv && . .venv/bin/activate
pip install -e .            # or: pip install -e ".[dev]" to run the tests
```

or a signed release tag:

```bash
pip install "git+https://github.com/jlcatonjr/baseAgent.git@v1.0.1"
```

!!! note "Private for now"
    The repository is private, so both commands need collaborator access until it is made public.

The install provides two packages: `baseagent` (the core, the markets and Experiment 1's production layer) and
`augment` (the optional LLM tier).

## A first model

A model owns the world and endows each agent. The agent below is granted two capabilities, a view of its grid
neighbourhood and a random-number stream, and holds no reference to the model or the grid.

Note what `locale.neighbours()` returns: the neighbouring **agent objects** themselves, which is how this agent can
add to a neighbour's `wealth`. Each of those objects carries its own endowment, so authority can pass from agent to
agent this way. That is acceptable for plain agents, which are trusted code, but a model that needs a narrower view
grants a narrower capability, as the Schelling model's *census* does (see [Concepts](concepts.md#space)).

```python
--8<-- "docs_src/snippets/first_model.py"
```

Output:

```text
ticks: 20
max wealth by tick: [1, 3, 4, 5, 5, 5, 5, 5, 6, 5, 4, 4, 6, 6, 5, 6, 5, 5, 5, 5, 5]
total wealth conserved: True
```

`run(n)` records every collector once at tick 0 and once after each tick, so each series has `n + 1` values.

## What the agent cannot do

`cap(name)` raises for any capability the agent was not granted:

```python
--8<-- "docs_src/snippets/capability_error.py"
```

```text
Endowment(rng)
CapabilityError: agent is not endowed with capability 'model' (has: rng)
('model', 'rng') ('rng',)
```

[Try this in the browser](explorer/index.html#/endowment): the explorer runs the same logic on the Endo.js core.

## Next

- [Concepts](concepts.md) explains each piece of the model above.
- [The augmented tier](augmented-tier.md) adds an LLM capability to an agent.
- The [API reference](api-reference/index.md) lists every public name.
