// Throwaway Capability-Manager component for the cross-language attenuation prototype
// (05 §4 target 2). THIS is the 05 §F5 enforcement SITE: it IMPORTS the raw, unattenuated model
// and EXPORTS an ATTENUATED facet (budget + call-time revoke). The attenuation/revocation policy
// lives HERE, as imperative code in the exporter's own language (JS) — and is enforced against a
// consumer written in a DIFFERENT language (Rust) purely through the WIT boundary. That is the
// language-neutral enforcement claim of F5, made observable.
//
// It is NOT a baseAgent reference implementation and authors no policy metalanguage (guardrail
// HARD STOP; 05 §3 DESIGN-GAP: the enforcement SITE is named, the policy is still imperative code).
// Per 05 §3 SCOPE: revoke denies FUTURE calls; it does not reclaim a handle mid-hold.
//
// Built OPERATOR-OOB by jco/componentize-js against ../wit (world `manager`). Import/export module
// specifiers and the result-marshalling idiom below follow jco conventions and are version-specific
// (see run.sh notes) — this is an ILLUSTRATIVE sketch, not a pinned contract.

// The sole raw import. In the MEDIATED composition this is wired to the raw-backend's export; the
// manager holds the ONLY reference to it. The mis-wired negative control hands the raw import to
// the CONSUMER instead, bypassing this file entirely (see README + run.sh).
import { get } from 'baseagent-sketch:capability-manager/raw-model';

// jco represents `result<string, ask-error>`: return the ok string on success; throw on the err
// path. The thrown value carries the ask-error variant. (Idiom is jco-version-specific.)
class Model {
  constructor(budget) {
    this._budget = budget >>> 0; // u32 initial budget
    this._revoked = false;
    this._raw = get(); // acquire the underlying handle — held ONLY by the manager
  }

  // ENFORCEMENT: revoked? -> deny. budget exhausted? -> deny. else spend one and delegate.
  ask(prompt) {
    if (this._revoked) {
      throw { tag: 'refused', val: 'revoked' }; // call-time denial (05 §3 SCOPE)
    }
    if (this._budget === 0) {
      throw { tag: 'refused', val: 'budget-exhausted' };
    }
    this._budget -= 1;
    return this._raw.ask(prompt); // forward to the underlying capability (may itself throw)
  }

  remainingBudget() {
    return this._budget >>> 0;
  }

  revoke() {
    this._revoked = true; // future ask() calls now deny; a borrow already in flight is untouched
  }
}

// The world exports interface `attenuated-model`: the resource class `Model` plus the free
// function `mint`. jco keys the export by the interface's JS name.
export const attenuatedModel = {
  Model,
  mint(budget) {
    return new Model(budget);
  },
};
