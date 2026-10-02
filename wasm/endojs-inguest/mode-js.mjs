// wasm/endojs-inguest/mode-js.mjs — the js-guest MODE (substrate key 'js-guest', plan A3): plain JavaScript in
// StarlingMonkey, no SES. An agent's decision is a closure over its own decider handle. Not a confinement result:
// every agent's code shares one mutable realm (the closure hides the handle from other agents only by language
// discipline, doc 05 §F2).
export const MODE = "js";
export const made = { compartments: 0 };   // never incremented: no compartments in this mode (probe.mjs reads it)
export function makeAgentDecide(_aid, handle) {
  return (n, req, rule) => handle.ask(n, req, rule);
}
