# GA Breed and the Fixed Leontief Survival Rule — What They Do (with Pseudocode)

**Model:** Sugarscape-with-exchange as a distributed genetic algorithm (DGA).
**Source of record:** `models/sugarscape.py`, `models/sugarscape_agents.py`,
`models/sugarscape_genetics.py`. Ported identically to endo.js, C, C++, Rust, Julia.

> **Note (change history):** an earlier design made the *survival rule* a GA-evolved per-agent
> trait (`survival_rule="evolve"`, a boolean `subsist`). That option has been **removed**. Survival
> is now a single, fixed **Leontief** rule for every agent, and the "GA survival" checkbox is gone
> from the viz app. **GA Breed** remains the one GA-determined discrete strategy. This document
> describes the current design.

The model applies the three genetic-algorithm operators as follows:

| GA operator | Where it acts in this model |
|-------------|-----------------------------|
| **Selection** | Market exit — an agent that adapts poorly to the landscape depletes a good, dies in `pay_metabolism`, and is removed; a well-adapted agent instead crosses `can_reproduce` and copies itself. |
| **Crossover** | Herding — a live agent copies a fitter neighbor's *continuous* traits (`theta`, `gamma`, `delta`, herding bits). The GA-evolved discrete trait (`breed`) is deliberately excluded (see `_CROSSOVER_KEYS`). |
| **Mutation** | A per-trait flip/perturbation drawn at reproduction, at the agent's own heritable rate `mut_rate`. |

Survival itself is **not** an evolved trait: it is a fixed rule that every agent obeys identically,
described in §2.

---

## 1. GA Breed (`breeds="evolve"`)

### What it accomplishes

`breeds="evolve"` stops the modeler from choosing *how agents value trades* and lets the market
choose it. Two valuation strategies coexist: the **Optimizer** (values a trade by its
Cobb–Douglas marginal rate of substitution — a full utility calculation) and the **Basic** agent
(values by a single scalar reservation ratio `gamma` — a cheap heuristic). Instead of fixing the
population to one breed or to a hand-set percentage, `"evolve"` seeds the two breeds ~50/50, makes
`breed` a heritable trait that flips under mutation at each birth, and then lets differential
survival and reproduction move the mix. Because breed is **not** herded (it is absent from
`_CROSSOVER_KEYS`), a breed can only spread by *out-reproducing* the other, not by being imitated —
so the surviving breed mix is a genuine statement about which valuation rule pays off on the
landscape actually in play, and mutation guarantees the losing breed is continuously re-injected so
the market keeps re-testing the alternative rather than collapsing to a monoculture by chance.

### Pseudocode

```text
# ---- generation 0: seed the breed ~50/50 (models/sugarscape.py::_select_basic) ----
for each gen-0 agent:
    if breeds == "evolve":
        is_basic = (model_rng.random() < 0.5)      # Bernoulli(0.5): mixed start
    agent = BasicTwoGoodAgent(...) if is_basic else OptimizerTwoGoodAgent(...)
    if is_basic:
        agent.gamma = draw_gamma(model_rng)         # ln(gamma) ~ U(ln 0.5, ln 2)
        agent.delta = draw_delta(model_rng)

# ---- each tick ----
for each living agent a:
    a.move_and_harvest()          # breed does NOT change movement
    a.trade()                     # BREED EXPRESSES HERE: how a values a trade
        # Optimizer: reservation price = Cobb-Douglas MRS (full utility)
        # Basic:     reservation price = 1 / gamma      (scalar heuristic)
    a.pay_metabolism()            # SELECTION: Leontief depletion -> a.alive = False (see §2)

# crossover (herding) copies CONTINUOUS traits only; breed is excluded:
_CROSSOVER_KEYS = ("theta", "gamma", "delta", "mut_rate", "herder", "herd_metric")
# -> "breed" is NOT here: an agent can never herd its way into the other breed.

# ---- reproduction: breed is INHERITED + MUTATED at birth (make_child) ----
def make_child(parent, child_rng):
    child_is_basic = (parent.breed == "basic")
    if breed_mutation:                              # forced True when breeds == "evolve"
        child_is_basic = mutate_boolean(child_is_basic, parent.mut_rate, child_rng)
        # mutate_boolean(v, r, rng):  flip v with probability r, else keep v
    child = BasicTwoGoodAgent(...) if child_is_basic else OptimizerTwoGoodAgent(...)
    if child_is_basic:                             # a Basic child draws its own heuristic genes
        child.gamma = draw_gamma_from(parent)      # inherit + mutate
        child.delta = draw_delta_from(parent)
    return child

# ---- net effect over many ticks ----
# breed frequency(t+1) = breed frequency(t)
#     + (reproduction of that breed)      # selection UP
#     - (deaths of that breed)            # selection DOWN
#     +/- (mutation flips at births)      # keeps both breeds present
# The mix converges toward whichever valuation rule is fitter on THIS landscape,
# never fully losing the other (mutation re-supplies it).
```

---

## 2. Survival Rule — a single fixed Leontief rule (no GA)

### What it accomplishes

Survival is governed by **one rule, identical for every agent, that never evolves**. Each agent
holds two goods (sugar and spice) and pays a metabolic cost in each every tick. The rule is
**Leontief**: the two goods are strict complements for staying alive, so an agent dies the moment
**either** good goes below zero — no matter how much of the other it is holding. There is no
"subsistence" tolerance (surviving on a single good), no per-agent variation, and no knob to select
a different rule; the `survival_rule` parameter and the per-agent `subsist` trait have been removed
entirely. This keeps the survival semantics simple and unambiguous: an agent that cannot keep both
goods stocked is not viable, full stop. Selection pressure therefore comes from a fixed, transparent
criterion — the GA still shapes *breed* and the continuous genome, but the definition of "alive"
is a constant of the model rather than something the population negotiates. On the split
supply-chain map this is exactly why the two resource mountains are placed *on* the dividing line:
with both goods reachable within a step or two of every hilltop, a strict-complement (Leontief)
population persists without needing any survival-rule variety to rescue it.

### Pseudocode

```text
# ---- the ONLY survival rule (models/sugarscape_agents.py::pay_metabolism) ----
def pay_metabolism(a):
    a.good["sugar"] -= a.metabolism["sugar"]        # pay metabolic cost in BOTH goods
    a.good["spice"] -= a.metabolism["spice"]
    if a.good["sugar"] < 0 or a.good["spice"] < 0:  # LEONTIEF: die if EITHER good depletes
        a.alive = False                             # removed at end of tick (selection)
# No branch on any per-agent trait: every agent obeys this identical rule, every tick.
# There is no `subsist` field and no `survival_rule` option — Leontief is unconditional.

# ---- reproduction carries NO survival trait ----
def make_child(parent, child_rng):
    ...                                             # breed flip, theta, gamma/delta, herding flags
    return child                                    # nothing survival-related is inherited or mutated
```

---

## Parity note

Removing the survival GA did **not** change the canonical (default) runs. The seeding draw and the
birth-time mutation draw for the old `subsist` trait were both *gated* to fire only in the evolving
configuration, which the canonical run never used; deleting them leaves the canonical RNG draw order
untouched. This was verified across all five language ports: every canonical native trace fixture
(`c-dga`, `cpp-dga`, `rust-dga`, `julia-dga`) remained **byte-identical** after the change, and the
`viz/check_dga_native.mjs` deterministic gate plus emergent-band checks still pass. The `--split`
traces were regenerated (they no longer carry the `subsist_share` scalar), and the **GA Breed**
option — the one remaining GA-determined discrete trait — is unaffected.
