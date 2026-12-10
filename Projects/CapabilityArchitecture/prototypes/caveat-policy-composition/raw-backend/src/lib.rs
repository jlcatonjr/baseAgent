// Throwaway raw-backend component for the caveat-policy-composition CONCEPT DEMO (06 Candidate 1).
//
// It EXPORTS the UNDERLYING, unattenuated `raw-model`: an `ask` with NO budget, NO revoke, and NO
// caveat token consulted. This is the authority the Capability-Manager gates behind a portable
// biscuit token. In the mediated wiring only the manager imports this; in the mis-wired negative
// control the consumer imports it directly (the token is never evaluated → enforcement lost). It is
// NOT a real model and authors no metalanguage or evaluator (guardrail HARD STOP) — `ask` returns a
// canned echo so the boundary behavior, not the "model," is what is observable. Carried over from A2
// unchanged (the raw authority does not depend on how the manager expresses policy).
//
// Bindings are generated OPERATOR-OOB by cargo-component from ../wit (world `raw-backend`). The
// module paths below follow cargo-component's generated `bindings` layout and are ILLUSTRATIVE;
// exact names depend on the wit-bindgen version (see run.sh notes).

#[allow(warnings)]
mod bindings;

use bindings::exports::baseagent_sketch::caveat_policy::raw_model::{
    Guest, GuestModel, Model, AskError,
};

/// The raw model handle. No state beyond identity — deliberately UNLIMITED authority.
struct RawModel;

impl GuestModel for RawModel {
    fn ask(&self, prompt: String) -> Result<String, AskError> {
        if prompt.is_empty() {
            return Err(AskError::Refused("empty prompt".to_string()));
        }
        // Canned "completion" — the point is that ask ALWAYS succeeds here (no budget, no revoke,
        // no caveat). All policy lives in the token evaluated at the MANAGER, not here.
        Ok(format!("[raw-model] completion for: {prompt}"))
    }
}

struct Component;

impl Guest for Component {
    type Model = RawModel;

    fn get() -> Model {
        Model::new(RawModel)
    }
}

bindings::export!(Component with_types_in bindings);
