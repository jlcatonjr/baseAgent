// wasm/endojs-inguest/mode-ses.mjs — the endojs-guest MODE: SES lockdown() + ONE Compartment PER AGENT holding
// only that agent's decider facet (hardened). Substrate key 'endojs-guest' (plan A3) is earned only by the HOLDS
// verdict of experiments/battery/test_endojs_ses_holds.mjs. Scope of that verdict: HOLDS is demonstrated for code
// running INSIDE an agent's compartment (the probe's hostile source). In model runs each agent's compartment holds
// only the fixed FORWARDER below (no agent-authored code); the model and scheduler are trusted main-realm code
// (the start compartment), so in a model run the SES boundary is exercised, not tested against adversarial code.
//
// lockdown() runs at module top level, i.e. at Wizer pre-initialisation, and is captured in the snapshot: every
// module of the bundle that is evaluated after this one (the models, the core) runs in the locked realm, and
// ports/endojs/core/harden.mjs's maybeHarden() resolves to the real harden at call time. The entry imports this
// mode first (virtual:inguest-mode).
//
// Per agent (makeAgentCompartment): decider = harden({ ask }) — a facet whose `ask` closes over the agent's
// resource handle (the handle object itself is never endowed, so no jco internals are reachable or frozen); a
// fresh Compartment whose ONLY endowment is that facet; and the agent's decision function EVALUATED INSIDE it,
// capturing the facet at evaluation (rebinding the compartment's global `decider` later changes nothing). The
// model's per-agent decision call is that function. What this confines (W1, Layer 3 = SES in StarlingMonkey):
// code evaluated in an agent's compartment — no host globals, frozen shared intrinsics, no other agent's
// decider. What it does NOT: the model, scheduler and every agent's state still run in the start compartment
// (trusted model code); one instance holds every agent; the engine is SpiderMonkey-in-wasm under V8 (no Layer 4
// on node).
import "ses";

lockdown();

export const MODE = "endojs";
export const made = { compartments: 0 };   // read by probe.mjs (the seam.forAgent path builds one per agent)
const FORWARDER = "((d) => (n, req, rule) => d.ask(n, req, rule))(decider)";

export function makeAgentCompartment(aid, handle) {
  const decider = harden({ ask: (n, req, rule) => handle.ask(n, req, rule) });
  const compartment = new Compartment({ __options__: true, globals: { decider }, name: `agent-${aid}` });
  made.compartments++;
  return { compartment, decider, decide: compartment.evaluate(FORWARDER) };
}

export function makeAgentDecide(aid, handle) {
  return makeAgentCompartment(aid, handle).decide;
}
