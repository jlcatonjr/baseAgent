// agent.mjs — the base Agent: a standard OOP ABM object, POLA-endowed (binds doc 01 §2).
//
// An Agent is deliberately the same mental model as NetLogo/MASON/MESA/Repast/Agents.jl: an object
// with state and a step() the scheduler invokes each tick. What makes it POLA is that it reaches the
// world ONLY through its endowment — there is no `this.model` back-reference handing it ambient
// authority, and `cap(name)` THROWS for anything it was not granted. A plain agent holds no
// adversarial capability and runs on the fast native path; an LLM agent is *this same base* whose
// endowment additionally includes a model-access capability (doc 01 §4) — augmentation changes the
// endowment, not the class.

import { NO_ENDOWMENT } from "./capability.mjs";

export class Agent {
  /** @param {object} aid identity  @param {object} [endowment] grant-only capabilities */
  constructor(aid, endowment = NO_ENDOWMENT) {
    this.aid = aid;
    this.endowment = endowment;
  }

  /** Fetch a granted capability by name (throws CapabilityError if not endowed — POLA-by-name). */
  cap(name) {
    return this.endowment.get(name);
  }

  /** One activation. Override in subclasses; the base is an inert (valid) agent. */
  step() {
    throw new Error(`${this.constructor.name}.step() is not implemented`);
  }
}
