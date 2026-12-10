// model.mjs — the base Model: owns the world and endows the agents (the authority root, doc 01 §2).
//
// The Model holds the population, the scheduler, the RNG, and any shared world (grid, market). It is
// the AUTHORITY ROOT: it constructs each agent and grants it exactly the capabilities that agent
// needs — capabilities flow DOWN from the model to the agents, never sideways or ambiently. An agent
// never holds the model.

import { RandomActivation } from "./scheduler.mjs";
import { makeEndowment } from "./capability.mjs";
import { makeRNGStream, deriveSeed } from "./rng.mjs";

export class Model {
  constructor(seed = 0, scheduler = null) {
    this.seed = seed;
    this.rng = makeRNGStream(seed >>> 0); // the model's own shared stream (cell shuffles, order)
    this.scheduler = scheduler ?? new RandomActivation();
    this.agents = [];
    this.ticks = 0;
    this._collectors = new Map(); // name -> { fn, series }
  }

  add(agent) {
    this.agents.push(agent);
    return agent;
  }

  /** Build an endowment for an agent — the model decides what each agent gets (POLA grant point). */
  endow(caps) {
    return makeEndowment(caps);
  }

  /** A reproducible private RNG capability derived from the model seed + a stable key (doc 01 §3). */
  rngSubstream(keyVal) {
    return makeRNGStream(deriveSeed(this.seed, keyVal));
  }

  collect(name, fn) {
    this._collectors.set(name, { fn, series: [] });
  }

  _record() {
    for (const c of this._collectors.values()) c.series.push(c.fn(this));
  }

  /** Record a tick-0 baseline sample of every collector (call once before manual stepping). */
  recordBaseline() {
    this._record();
  }

  data(name) {
    return this._collectors.get(name).series;
  }

  step() {
    this.scheduler.step(this.agents, this.rng);
    this.ticks += 1;
    this._record();
  }

  run(steps) {
    this._record(); // tick 0 baseline
    for (let i = 0; i < steps; i++) this.step();
    return this;
  }
}
