// scheduler.mjs — capability-blind activation of agents (binds doc 01 §6).
//
// A scheduler decides the ORDER agents activate each tick. It is deliberately blind to what
// capabilities agents hold: a plain agent and an LLM-augmented agent are identical to it — objects
// with step(). One scheduler, mixed populations. Both regimes are O(n) per tick.

export class Scheduler {
  order(agents /*, rng */) {
    return agents;
  }
  step(agents, rng) {
    for (const a of this.order(agents, rng)) a.step();
  }
}

/** Activate every agent once per tick, in a fresh random order (MESA's default regime). */
export class RandomActivation extends Scheduler {
  order(agents, rng) {
    const shuffled = agents.slice();
    rng.shuffle(shuffled);
    return shuffled;
  }
}

/** Two-phase: every agent step()s (stages), then all advance() (commit). CA-style updates. */
export class SimultaneousActivation extends Scheduler {
  step(agents, rng) {
    for (const a of agents) a.step();
    for (const a of agents) if (typeof a.advance === "function") a.advance();
  }
}
