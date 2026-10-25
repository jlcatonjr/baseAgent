// capability.mjs — the POLA heart of the Endo.js port (binds baseagent-abm.wit + doc 01 §2/§3).
//
// A capability is an unforgeable handle granting exactly one authority. In this port a capability is
// a HARDENED CLOSURE OBJECT: its private state (the grid, the field, the market, the RNG cursor) is
// captured in a closure variable and exposed only through the narrow methods the object publishes.
// No reflection in JavaScript can reach a closure variable, so — unlike the Python anchor, whose
// `__slots__` sealing `gc`/attribute access can still pierce (models/*.py "POLA leak ledger" #1) —
// the JS closure capture is a genuine encapsulation boundary for the capability's own state.
//
// An agent's authority is exactly its ENDOWMENT: a frozen name→capability map handed at
// construction. `get` on an un-endowed name THROWS (POLA-by-name: unreachable, not merely denied).
// There is no ambient registry and no `model` back-reference — capabilities flow strictly downward
// from the model (the authority root) to each agent.
//
// HONEST CEILING (doc 01 §2/§8): closure capture protects each capability's *own* internals, but the
// grant-only discipline across the whole realm (no prototype pollution, no ambient globals) is only
// a RUNTIME guarantee under SES lockdown() (core/harden.mjs). On the plain-node path it is
// discipline + closure capture, not the SES boundary. Plain agents are trusted modeler code.

import { maybeHarden } from "./harden.mjs";

// Marks (since 1.1). An AUGMENTATION is a capability that reaches a model (an LLM handle); a view that returns
// NEIGHBOUR OBJECTS is a LocaleView minted without `expose`. An endowment refuses to hold both, so a possibly adversarial
// holder never receives neighbour objects (as the Python core's Endowment does). A mark is a registry symbol own
// property, so it survives duplicated copies of this module (the explorer vendors one), and it must be set before
// the object is hardened. Anyone may mark anything: a mark can only ADD a refusal, never widen a grant. A wrapper of
// an augmentation (an attenuated or revocable handle) is a new object and must be marked again.
export const AUGMENTATION = Symbol.for("baseagent.augmentation");
export const NEIGHBOUR_OBJECTS = Symbol.for("baseagent.neighbour-objects");
const ownDescriptor = Object.getOwnPropertyDescriptor;   // captured at load: later patches cannot hide a mark
const defineProperty = Object.defineProperty;
const marked = (c, sym) => (typeof c === "object" || typeof c === "function") && c !== null && ownDescriptor(c, sym)?.value === true;
const mark = (c, sym, what) => {
  if (Object.isFrozen(c)) throw new TypeError(`mark ${what} before hardening it`);
  defineProperty(c, sym, { value: true });
  return c;
};
/** Mark `cap` as an augmentation (a model-reaching capability) before hardening it; returns `cap`. */
export const markAugmentation = (cap) => mark(cap, AUGMENTATION, "an augmentation");
export const isAugmentation = (cap) => marked(cap, AUGMENTATION);
/** Used by space.mjs: a view minted without `expose`, whose neighbours() returns agent objects. */
export const markNeighbourObjects = (view) => mark(view, NEIGHBOUR_OBJECTS, "a view");
export const returnsNeighbourObjects = (view) => marked(view, NEIGHBOUR_OBJECTS);

export class CapabilityError extends Error {
  constructor(message) {
    super(message);
    this.name = "CapabilityError";
  }
}

/**
 * Build an immutable endowment (an agent's entire "world" per baseagent-abm.wit).
 * `caps` is a plain object of name→capability. The returned handle is hardened and closes over a
 * private copy, so the caller cannot mutate the grant after the fact.
 */
export function makeEndowment(caps = {}) {
  const own = Object.freeze({ ...caps });
  if (Object.values(own).some(isAugmentation)) {
    const raw = Object.keys(own).filter((k) => returnsNeighbourObjects(own[k])).sort();
    if (raw.length) {
      throw new TypeError(`an endowment holding an augmentation cannot hold a LocaleView that returns neighbour objects ` +
        `(${raw.map((k) => `'${k}'`).join(", ")}); mint it with { expose: [...] }`);
    }
  }
  return maybeHarden({
    /** Fetch a granted capability by name; throw CapabilityError if not endowed (POLA-by-name). */
    get(name) {
      if (!Object.prototype.hasOwnProperty.call(own, name)) {
        const have = Object.keys(own).sort().join(", ") || "none";
        throw new CapabilityError(
          `agent is not endowed with capability '${name}' (has: ${have})`,
        );
      }
      return own[name];
    },
    has(name) {
      return Object.prototype.hasOwnProperty.call(own, name);
    },
    /** The granted capability names, sorted (for POLA assertions). */
    names() {
      return Object.keys(own).sort();
    },
    /** Monotonic augmentation grant (doc 01 §4): a NEW endowment = this ∪ more. Never mutates. Throws if `more`
     *  names a capability already held (a grant only adds; since 1.1). To swap one, use `replaced`. */
    augmented(more = {}) {
      const clash = Object.keys(more).filter((k) => Object.prototype.hasOwnProperty.call(own, k)).sort();
      if (clash.length) {
        throw new TypeError(`augmented() only adds capabilities; already endowed with ${clash.map((k) => `'${k}'`).join(", ")} (use replaced() to swap a capability)`);
      }
      return makeEndowment({ ...own, ...more });
    },
    /** Explicit swap of capabilities already held (e.g. an attenuated handle): a NEW endowment. Every name must
     *  already be held. It can narrow or widen, so it is the authority root's deliberate act. Since 1.1. */
    replaced(swap = {}) {
      const missing = Object.keys(swap).filter((k) => !Object.prototype.hasOwnProperty.call(own, k)).sort();
      if (missing.length) {
        throw new TypeError(`replaced() only swaps capabilities already held; not endowed with ${missing.map((k) => `'${k}'`).join(", ")} (use augmented() to add)`);
      }
      return makeEndowment({ ...own, ...swap });
    },
  });
}

/** A shared empty endowment for plain agents that need no granted capabilities. */
export const NO_ENDOWMENT = makeEndowment();
