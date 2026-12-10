// Throwaway MIS-WIRED consumer — the NEGATIVE CONTROL for the caveat-policy-composition CONCEPT DEMO
// (06 Candidate 1; carries A2's control and 05 §3 COMPOSITION residual into the token world).
//
// This JS (componentize-js) component imports the RAW, underlying capability DIRECTLY (world
// `consumer-miswired` -> import `raw-model`). The Capability-Manager — and therefore the entire
// biscuit token EVALUATION — is ABSENT from this wiring. There is no token, no authorizer, no
// revocation check: the consumer asks without limit. The strongest caveat token in the world binds
// NOTHING if the evaluator is not on the path (06 §4 "complete mediation still required": the policy
// layer does NOT remove the mis-wire residual — a caveat only binds if the manager is the sole path).
//
// The lesson: policy-as-DATA + evaluator reduces the cross-language burden, but it PRESUPPOSES
// complete mediation. PASS for the whole prototype REQUIRES this control to show enforcement LOST
// while the mediated wiring shows attenuation + revocation HELD. Authors no metalanguage (guardrail).
//
// Built OPERATOR-OOB by jco/componentize-js from ../wit (world `consumer-miswired`). Nothing runs
// in-session (Seatbelt). Import specifiers/idioms are jco-version-specific — illustrative.

import { get } from 'baseagent-sketch:caveat-policy/raw-model';

export const run = () => {
  const m = get(); // DIRECT raw handle — no manager, no token evaluated

  // Fire far more calls than the attenuated cap (`< 3`) and past any revocation. All should succeed:
  // nothing on this path consults a biscuit token, so no check and no revoked-set is ever evaluated.
  let successes = 0;
  for (let i = 0; i < 100; i++) {
    try {
      m.ask(`unbounded call ${i}`); // jco throws only on the raw backend's own err (never here)
      successes += 1;
    } catch (_e) {
      // not expected — the raw model has no caveat, budget, or revoke
    }
  }

  // The raw resource carries NO caveat, NO `revoke`, NO `call-count`: enforcement is structurally
  // absent on this wiring. For the NEGATIVE CONTROL, true == "enforcement lost as expected."
  return successes === 100;
};
