// index.mjs — the frozen public core of the Endo.js port. Models import ONLY from here.
//
// Mirrors the Python anchor's `baseagent/__init__.py` surface: base Agent, the capability/endowment
// ocap model, schedulers, the model authority-root, the grid + scoped locale capability, RNG
// capabilities, and the trace builder. Model-specific capabilities (census, sugar-view, market
// handle) live in each model file — never here — so sibling model builders never conflict.

export { Agent } from "./agent.mjs";
export { CapabilityError, makeEndowment, NO_ENDOWMENT, markAugmentation, isAugmentation } from "./capability.mjs";
export { Scheduler, RandomActivation, SimultaneousActivation } from "./scheduler.mjs";
export { Model } from "./model.mjs";
export { Grid, makeLocaleView } from "./space.mjs";
export { makeRNGStream, deriveSeed } from "./rng.mjs";
export { Trace } from "./trace.mjs";
export { maybeHarden, sesActive } from "./harden.mjs";
