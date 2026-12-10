# Axtell firms

## The question

Agents differ in how much they value income against leisure. A firm's output has increasing returns to its members'
total effort, and members share it equally. Does this produce firms that form, grow and decline, with a right-skewed
distribution of firm sizes, while effort in large firms falls through free-riding?

## How it works

`models/axtell_firms.py` ports the project's continuous-effort baseline of Axtell's model (`firmsAgents`, commit
`9ec1b58`); its docstring maps each function to the Julia file it follows.
<!-- source: firmsAgents is John Schuler's code -->

**The economics.** Output is `O(E) = a*E + b*E^beta`, shared equally among a firm's members. An agent with preference
`theta` and effort `e` has utility `U = (O(e + E_others) / N)^theta * (1 - e)^(1 - theta)`. Its optimal effort comes
from a golden-section search on `[0, 1]`, compared against the two endpoints.

**The world.** The model owns a `FirmRegistry`: every agent's record (firm, effort, `theta`, fixed neighbours) and the
next firm id. At the start each agent is a one-person firm, draws `theta` from U[0, 1] and a fixed set of distinct
random neighbours, and starts at the initial effort.

**The agent.** An `AxtellAgent` keeps `theta` as private state. It is endowed with a `FirmView` bound to itself:

- `candidate_firms()`: its current firm, each neighbour's firm, and one new startup;
- `conditions(candidate)`: the others' total effort and the resulting size, as numbers, not agent objects;
- `commit(candidate, effort)`: join that firm with that effort.

**The agent's rule.** For each candidate, compute the optimal effort and the utility it gives. Pick the candidate with
the highest utility; break ties within a tolerance with the agent's own `rng`. Commit to it.

**The schedule.** Not a per-tick scheduler. One period is a fixed number of activations (by default one per agent),
each picking an agent uniformly at random with replacement and applying its rule. The model then applies nine extension
operators from the upstream configuration; upstream and here they are inert, so every flag setting gives the baseline
trajectory. <!-- source: the upstream configuration is John Schuler's -->

## What each agent is granted

--8<-- "docs_src/models/_generated/axtell-firms-grants.md"

## Parameters

--8<-- "docs_src/models/_generated/axtell-firms-params.md"

## Run it

```python
--8<-- "docs_src/snippets/models/axtell-firms.py"
```

Output (Python 3.11 and 3.12 print the same):

```text
firms: start = 1000 singletons, end = 339
largest firm at end: 42
mean effort = 0.296, free-rider share = 0.524
ten largest firms: [42, 40, 25, 24, 17, 16, 15, 15, 13, 12]
agent 1 holds: Endowment(firm, rng)
```

The model also runs as a script, `python3 models/axtell_firms.py`, which also writes
`viz/samples/python-axtell.trace.json`.

**Endo.js.** The port is `ports/endojs/models/axtell_firms.mjs`. It also runs as a script:
`node ports/endojs/models/axtell_firms.mjs [outPath] [seed] [periods] [nMax]` (the usage line in the file).

**Other ports.**

```bash
clang++ -std=c++17 -O2 -Wall -Wextra -I ports/cpp/include ports/cpp/src/axtell_firms.cpp -o axtell_firms
./axtell_firms axtell_firms.trace.json                                 # C++
julia --project=ports/julia ports/julia/models/axtell_firms.jl         # Julia
```

C and Rust sources exist (`ports/c/axtell_firms.c`, `ports/rust/src/bin/axtell_firms.rs`). The C port has no README,
and the Rust README lists the file without a run line.

## Results you can check

From the run above (`run_simulation(seed=0, periods=40, n_max=1000)`, every other parameter at its default):

| Measure | Value |
|---|---|
| Firms at the start | 1000 (one per agent) |
| Firms after 40 periods | 339 |
| Largest firm after 40 periods | 42 members |
| Mean effort after 40 periods | 0.296 |
| Free-rider share (effort at most 0.05) after 40 periods | 0.524 |
| Ten largest firms after 40 periods | 42, 40, 25, 24, 17, 16, 15, 15, 13, 12 |

## Research material

This model has no formal citation here. The [repository](https://github.com/jlcatonjr/baseAgent)'s Axtell firm model project
(`AxtellFirmModel`) holds the literature review, the design notes for the port from the upstream code, and the cross-port results.
<!-- source: Projects/SpecificABMModelResearchProjects/AxtellFirmModel/ -->

[Open Axtell firms in the explorer](../explorer/index.html#/models/axtell)
