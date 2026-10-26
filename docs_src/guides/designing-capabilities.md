# Designing capabilities

A capability is the agent's whole authority over some part of the world, so its methods are the design. This guide
shows four patterns the model can define, how to narrow one, and how to test that a capability refuses what it should.
[Concepts](../concepts.md#endowment-and-capabilities) defines the terms.

## Start from what the agent decides

Subclass [`Capability`](../api-reference/baseagent.md#capability), give it `__slots__` and private fields, and expose
one method per thing the agent needs to do. The base class has no methods: a capability grants exactly what its own
methods expose. In Python, private fields are discipline, not a boundary; see
[the honest ceiling](../concepts.md#the-honest-ceiling).

## The census pattern: counts, not neighbours

`LocaleView.tally(name)` returns `{value: count}` over the neighbours in reach. No neighbour object or facet leaves the
view. `name` must be an attribute the view was minted to expose, and each value must be immutable plain data. It is the
Python form of the WIT `census` function, which returns `(same, other)` counts.

The Schelling model's `NeighbourCensus` is built this way: `same_other_counts()` calls `tally("kind")` and returns two
integers (`models/schelling.py`).

## Neighbour facets

When the agent needs to tell neighbours apart, for example to pay one, mint the view with `expose=(...)`.
`neighbours()` then returns read-only `Neighbour` facets carrying `aid` and the named attributes, copied at the call.
Each name must be a public identifier; a property or other descriptor on the agent class is refused. Use `expose=()`
for facets that carry only `aid`. [Concepts](../concepts.md#what-the-agent-learns-about-its-neighbours) gives the rules.

## Movement: `move_radius`

`locale_for(agent, radius, move_radius=...)` fixes perception and movement separately. `move_radius` defaults to
`radius`, and `0` grants perception without movement. `empty_cells()` reaches `max(radius, move_radius)`, and
`move_to(cell)` accepts the current cell or an empty cell within `move_radius`. A capability that wraps the view
inherits these bounds without checking them itself.

## A ledger: pay by id, through the model

Two agents' balances change when one pays the other, and no agent may write another's state. So the model keeps the
balances and hands each agent a function bound to that payer, which takes the payee's id. The model validates the
amount and the payee there. [Getting started](../getting-started.md#a-first-model) uses this pattern with one unit per
payment; the `Wallet` below takes an amount.

## Attenuation

To narrow a capability, wrap it in one with fewer methods, and have the authority root swap it in with
`endowment.replaced(name=...)`. `replaced` accepts only names the endowment already holds; `augmented` only adds names
and refuses one already held. For an LLM handle, `ModelAccess.attenuate(...)` adds caveats; see
[Adding an LLM](adding-an-llm.md).

## A worked example

`Census` wraps a facet view minted with `radius=1, move_radius=2, expose=("kind",)`. `Wallet` holds two functions the
model bound to one payer. `CountsOnly` is the attenuated census. The `refused` helper runs a call that must raise.

```python
--8<-- "docs_src/snippets/guides/narrow_capabilities.py"
```

Output:

```text
same, other: (1, 1)
pay 3 to agent 3: True balances: {0: 7, 1: 10, 2: 10, 3: 13}
pay 50: False
ValueError: cell (6, 6) is outside this view's move radius 2
ValueError: tally('wealth'): this view exposes ('aid', 'kind'); mint it with expose=('wealth',)
AttributeError: 'Neighbour' object has no attribute 'endowment'
ValueError: refused payment -5 to 1
attenuated: (1, 1) AttributeError: 'CountsOnly' object has no attribute 'move_to'
CapabilityError: agent is not endowed with capability 'grid' (has: census, wallet)
```

On an 8 by 8 torus, `(6, 6)` is three cells from `(1, 1)` on each axis, beyond the move radius of 2. The test reaches
`census._locale` directly; test code is the modeller's, and an agent's step should never do this.

## What a capability must not hand out

- **The grid.** It belongs to the model; an agent gets a view bound to its own position.
- **Neighbour objects.** A view minted without `expose` returns them, and their `endowment` is a public attribute.
  That path is deprecated in 1.1 and refused in an endowment that also holds an augmentation.
- **The model, or the model's RNG.** An agent has no model back-reference, and draws randomness from its own
  `rng_substream`.
- **The trace.** Recording the run is the model's job; no agent holds a `Trace`.
- **Mutable objects or capabilities in return values.** A facet refuses them, so that nothing of a neighbour's
  authority reaches the agent; return plain values from your own capabilities for the same reason.

## Testing a refusal

Test each bound the capability is meant to enforce, and assert on the message so the test fails if a different error
is raised. The repository's tests use `pytest.raises`, for example in `tests/test_space_reach.py`:

```python
with pytest.raises(ValueError, match="perception radius 100 is outside"):
    call(100)
```

`pytest.ini` turns the deprecation warning of the object-returning `neighbours()` into an error, so no caller in the
repository can depend on it. Run your own snippets and tests with `-W error::DeprecationWarning` for the same effect.
